"""
SLABCOACH - la tendance d'une SORTE de carte (25 nov 2026).

Mathieu (capture des Tendances : « Au plus bas », « Au plus haut », par joueur) : « comme ca mais avec les sortes / paralleles » ;
« la progression de la moyenne du prix de vente de chacune des variantes » ; « l'integrer dans les tuiles du Radar : quelque chose
de clean, petit, style Apple ; et plus visible et comprehensible quand on clique sur la carte » ; « mis a jour aux 3 jours ».

La meme methode que la tendance d'un joueur (tendance_stats, expliquee a l'ecran), avec la SORTE a la place du joueur :
  1. ventes repetees : chaque carte exacte (un joueur, une sorte, raw et gradees a part) n'est comparee qu'a ELLE-MEME ; une sorte ne
     « monte » pas parce qu'une carte chere s'est vendue cette semaine ;
  2. les 30 derniers jours contre les 60 d'avant, medianes ; rendement logarithmique borne a x4 / div. 4 ;
  3. la moyenne des cartes de la sorte, ponderee par leur nombre de ventes ; retrecissement vers 0 (N / (N + 8)) ;
  4. test de Mann-Whitney sur les prix normalises : une hausse ou une baisse n'est « confirmee » que si p < 0,10 ;
  5. une sorte ne compte que si elle a assez de cartes differentes et de ventes (CARTES_MIN, VENTES_MIN) : sinon rien.
La courbe : l'indice de la sorte par semaine sur les 90 jours compares ; 100 = le niveau des 60 jours d'avant (chaque vente est
divisee par la mediane de SA carte dans ces 60 jours) : la courbe et le pourcentage racontent la meme chose, et une sorte dont la
courbe recente contredit le pourcentage n'est PAS annoncee (garde-fou « coherent »). JAMAIS un prix :
ce module ne rend que des pourcentages et un indice (le public ne voit aucune valeur tiree des ventes).
"""
import json
import math
import os
import re
import statistics
import threading
import time
from datetime import datetime, timedelta

JOURS_RECENT = 30
JOURS_AVANT = 60
JOURS_LUS = 130                  # la courbe : ~18 semaines
CARTES_MIN = 3                   # cartes differentes mesurees dans la sorte (27 nov 2026 : 5 -> 3, voir cartes_des_titres : la rangee dit
                                 # toujours « N ventes · K cartes », et une hausse ou une baisse n'est ecrite que si le test la confirme)
VENTES_MIN = 40                  # ventes dans les deux periodes
SEMAINE_MIN = 12                 # ventes dans la fenetre glissante de 3 semaines pour un point de la courbe
PCT_MIN = 5                      # sous 5 % : « stable »
AUX_JOURS = 3                    # refait aux 3 jours (comme le score appris)
N_LISTE = 30
# 25 nov 2026 (Mathieu : « j'espere que le trend des types de carte est associe aux joueurs ? ») : mesure sur les ventes : dans les
# Young Guns, 117 joueurs en baisse, 70 en hausse, 37 stables (Fowler +83 %, Cole Hutson -29 %) : la sorte « tous joueurs » ne dit
# rien de LA carte d'un joueur. La mesure principale devient donc la carte = un joueur + une sorte ; la sorte reste a cote.
CARTE_VENTES_MIN = 12            # ventes de la carte dans les deux periodes
CARTE_PERIODE_MIN = 4            # au moins 4 ventes dans chacune des deux periodes
CARTE_SEMAINE_MIN = 4            # ventes dans la fenetre de 3 semaines pour un point de la courbe d'une carte
DISPERSION_MAX = 2.5             # q75 / q25 des prix d'avant : au-dela, la recherche melange plusieurs cartes : rien n'est annonce
N_LISTE_CARTES = 100             # 26 nov 2026 (« le top 100 pour les 2 ») : 25 -> 100 au plus ; seules les cartes CONFIRMEES y entrent
LISTE_VENTES_MIN = 20            # dans les listes « en hausse / en baisse » : une carte qui a au moins 20 ventes
# 25 nov 2026, 22 h 06 (Mathieu : « on se fout des paralleles sans valeur qui se vendent 20 $ et moins, a part les Young Guns ») :
# hors Young Guns, une carte ne compte que si elle se vend d'habitude 20 $ et plus (la mediane de ses ventes). Par la VALEUR et non
# par l'etiquette : un insert non numerote qui vaut cher (Tim Hortons, Fleer Ultra, un « case hit ») reste ; une numerotee a 8 $ sort.
PRIX_MIN_HORS_YG = 20.0
# 25 nov 2026, 22 h 07 (Mathieu : « double et triple verifie ; on n'a pas le droit a l'erreur ») : la verification sur le vrai chemin du
# serveur (export du 24 nov, 862 000 ventes) a montre trois choses, corrigees ici :
#   1. la meme vente est rangee sous plusieurs recherches (152 000 ventes sur 582 000 : « jacob fowler young guns », « jacob fowler
#      hockey »...) : les recherches d'une meme carte sont FONDUES et chaque vente (son numero) n'est comptee qu'UNE fois ;
#   2. une recherche sans annee peut ramener plusieurs saisons de la meme sorte : la saison se lit dans le titre de chaque vente, et
#      la carte ne compte que si SAISON_PART_MIN de ses ventes datees sont de la meme saison ;
#   3. « rookie auto », « auto », « psa 10 » ne nomment pas UNE carte (toutes les autos de recrue d'un joueur) : ecartees (_precise).
SAISON_PART_MIN = 0.90
SAISON_DATEES_MIN = 4
FRAIS_J = 10                     # la derniere vente lue de la carte a 10 jours ou moins (sinon « 30 derniers jours » serait faux)
PARTIEL_MAX = 0.02               # au plus 2 % des ventes de la fenetre pas encore triees, sinon on attend la passe suivante
ESSAI_S = 600                    # entre deux essais quand le tri des ventes n'est pas fini
COULEURS = {"gold", "red", "blue", "green", "silver", "black", "purple", "orange", "pink", "yellow", "white", "bronze", "emerald",
            "ruby", "sapphire", "violet", "rainbow", "teal", "aqua", "platinum", "copper", "magenta", "speckle"}
# Le nom d'un SET (ou d'un produit) seul ne nomme pas UNE carte : « bobby orr o-pee-chee » 1970-71, c'est sa carte de base, son
# etoile et ses trophees ; « connor mcdavid portfolio », quatre cartes. Il faut un nom de carte en plus du set (« young guns »,
# « dazzlers blue », « mvp gold script », « future watch ») : sinon la recherche est un panier, ecarte.
SETS = ("o-pee-chee platinum", "o-pee-chee", "opc platinum", "opc", "upper deck", "ud", "parkhurst", "topps", "score", "fleer ultra",
        "fleer", "ultra", "mvp", "artifacts", "ice", "spx", "sp game used", "game used", "sp authentic", "authentic", "sp",
        "black diamond", "portfolio", "allure", "synergy", "trilogy", "premier", "the cup", "cup", "ultimate collection", "ultimate",
        "stature", "credentials", "engrained", "chronology", "skybox", "metal universe", "bowman", "donruss", "pro set", "leaf",
        "pinnacle", "tim hortons", "series 1", "series 2", "extended", "be a player", "bap", "in the game", "itg", "pacific",
        "victory", "collector's choice", "select", "prizm", "chrome", "finest", "stadium club", "heritage", "clear cut", "platinum",
        "overtime", "compendium", "parkside", "team canada", "world juniors", "exquisite", "sp signature", "signature")
ATTRIBUTS = {"auto", "autograph", "autographs", "autographed", "signed", "patch", "rc", "rookie", "rookies", "numbered", "jersey",
             "relic", "base", "card", "cards", "hockey", "nhl", "ssp", "short", "print", "raw", "graded", "gem", "mint", "lot"}
P_CARTE = 0.01                   # LA carte d'un joueur : p < 0,01 (sur 200 cartes testees, 2 fausses alertes au plus, pas 20)
_PRECIS = {}
_ESSAI = {"le": 0.0}
_ETAT = {"en_cours": False}
_verrou = threading.Lock()
_MEM = {"mtime": None, "v": None, "idx": None}
_TITRES = {}

# des recherches qui ne sont pas une sorte : tout le joueur, une note seule, un mot seul qui ne dit pas quelle carte
PAS_SORTE = {"", "hockey", "nhl", "auto", "patch", "rc", "numbered", "population count", "gold", "red", "blue", "green", "silver", "black",
             "speckle", "rainbow", "card", "cards", "lot", "round draft", "team color", "relic", "jersey", "base", "insert", "parallel",
             "upper deck", "series 1", "series 2", "extended"}
_RE_NOTE_SEULE = re.compile(r"^(psa|bgs|sgc|cgc|ksa|gma|hga|tag|mnt|csg|beckett)( ?\d+(\.\d)?)?$")
_RE_NOTE = re.compile(r"\b(psa|bgs|sgc|cgc|ksa|gma|hga|tag|mnt|csg)\b ?(\d+(?:\.\d)?)?")
# l'ecriture a l'ecran (la cle est en minuscules, sans accents)
_ECRIT = (("young guns", "Young Guns"), ("o-pee-chee", "O-Pee-Chee"), ("rc auto", "Rookie Auto"), ("future watch", "Future Watch"),
          ("clear cut", "Clear Cut"), ("high gloss", "High Gloss"), ("black diamond", "Black Diamond"), ("game used", "SP Game Used"),
          ("ultimate collection", "Ultimate Collection"), ("metal universe", "Metal Universe"), ("tim hortons", "Tim Hortons"),
          ("the cup", "The Cup"), ("cup", "The Cup"), ("authentic", "SP Authentic"), ("spx", "SPx"), ("mvp", "MVP"), ("rc", "Rookie"),
          ("ud", "UD"), ("opc", "OPC"), ("ice", "Ice"), ("fw", "Future Watch"))


def _joueur_ok(j):
    return bool(j) and "/" not in j and not re.search(r"\d", j)


def cle_sorte(joueur, carte):
    """La sorte d'une carte : sa recherche sans le joueur ni l'annee (« ivan demidov young guns canvas » -> « young guns canvas »).
    None : pas une sorte (tout le joueur, une note seule, une equipe)."""
    import cartes_match
    t = cartes_match._norm(str(carte or ""))
    for w in cartes_match._norm(str(joueur or "")).split():
        t = re.sub(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", " ", t)
    t = re.sub(r"\b(19|20)\d\d(-\d\d(\d\d)?)?\b", " ", t)
    t = re.sub(r"#\s*\d+\b", " ", t)                    # le numero de la carte ; la numerotation (« /99 ») RESTE : une autre carte
    t = re.sub(r"/\s+(\d)", r"/\1", t)
    mots = t.split()
    # « clear cut clear cut auto » (le synonyme a double l'expression) : une seule fois
    out = []
    for i, w in enumerate(mots):
        if len(out) >= 2 and i + 1 < len(mots) and out[-2:] == [w, mots[i + 1]]:
            continue
        if out and out[-1] == w:
            continue
        out.append(w)
    for k in (2, 3):                                     # « a b a b » -> « a b »
        i = 0
        while i + 2 * k <= len(out):
            if out[i:i + k] == out[i + k:i + 2 * k]:
                del out[i + k:i + 2 * k]
            else:
                i += 1
    c = " ".join(out).strip()
    if c in PAS_SORTE or _RE_NOTE_SEULE.match(c) or len(c) > 48:
        return None
    try:                                                 # « young guns montreal canadiens », « york rangers » : une equipe
        import sports
        eq = {w for code in (getattr(sports, "_LNH", {}) or {}) for w in cartes_match._norm(" ".join(
            str(x) for x in (sports._LNH[code] if isinstance(sports._LNH[code], (list, tuple)) else [sports._LNH[code]]))).split() if len(w) >= 5}
        if any(w in eq for w in out):
            return None
    except Exception:
        pass
    return c


def libelle(cle):
    """Le nom a l'ecran (le meme en francais et en anglais : ce sont des noms de cartes)."""
    t = " " + str(cle or "") + " "
    t = _RE_NOTE.sub(lambda m: " " + m.group(1).upper() + ((" " + m.group(2)) if m.group(2) else "") + " ", t)
    pris = []
    for a, b in _ECRIT:
        t2 = re.sub(r"(?<![a-z0-9-])" + re.escape(a) + r"(?![a-z0-9-])", "\x00%d\x00" % len(pris), t)
        if t2 != t:
            pris.append(b)
            t = t2
    mots = [w if (w.isupper() or "\x00" in w) else w.capitalize() for w in t.split()]
    s = " ".join(mots)
    for i, b in enumerate(pris):
        s = s.replace("\x00%d\x00" % i, b)
    return s


def _jour(s):
    try:
        return datetime.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def _etalement(pts, av):
    """A quel point les prix d'une MEME semaine sont etales (q75 / q25 des ecarts a la mediane de la semaine). Une carte qui monte
    ou baisse garde des prix serres chaque semaine ; une recherche qui melange deux cartes, non. Pas assez de semaines pleines :
    l'etalement des 60 jours d'avant (q75 / q25)."""
    sem = {}
    for d, p in pts:
        sem.setdefault(d - timedelta(days=d.weekday()), []).append(math.log(p))
    res = []
    for l in sem.values():
        if len(l) >= 3:
            m = statistics.median(l)
            res += [x - m for x in l]
    if len(res) >= 8:
        q = statistics.quantiles(res, n=4)
        return math.exp(q[2] - q[0])
    if len(av) >= 4:
        q = statistics.quantiles(av, n=4)
        return q[2] / q[0] if q[0] > 0 else None
    return None


def mesure_carte(points, auj, lu=None, frais=None):
    """Une carte : ses 30 derniers jours contre les 60 d'avant. -> {lr, n_av, n_re, mediane, norm_av, norm_re} ou None.
    lu : la date de la derniere lecture de ses ventes ; sans elle, la date de sa derniere vente. Plus de FRAIS_J jours : rien."""
    import tendance_stats as ts
    pts = sorted((d, float(p)) for d, p in ((_jour(a), b) for a, b in points or [] if a and b) if d and p > 0)
    if len(pts) < 4:
        return None
    vu = max(pts[-1][0], _jour(lu) or pts[-1][0])
    if (auj - vu).days > (FRAIS_J if frais is None else frais):
        return None
    med = statistics.median(p for _d, p in pts)
    if med < ts.PRIX_MIN:
        return None
    d1, d2 = auj - timedelta(days=JOURS_RECENT), auj - timedelta(days=JOURS_RECENT + JOURS_AVANT)
    re_ = [p for d, p in pts if d >= d1]
    av = [p for d, p in pts if d2 <= d < d1]
    if len(re_) < 2 or len(av) < 2:
        return None                                      # pas de « premieres contre dernieres » ici : une sorte a assez de cartes
    a, b = statistics.median(av), statistics.median(re_)
    lr = max(-ts.BORNE_LR, min(ts.BORNE_LR, math.log(b / a)))
    lm = math.log(med)
    disp = _etalement([(d, p) for d, p in pts if d >= d2], av)
    return {"lr": lr, "disp": disp, "n_av": len(av), "n_re": len(re_), "mediane": med,
            "norm_av": [math.log(p) - lm for p in av], "norm_re": [math.log(p) - lm for p in re_],
            # la courbe : chaque vente des 90 jours compares, en ecart au niveau de SA carte dans les 60 jours d'avant
            # (0 = le niveau d'avant) : la courbe et le pourcentage racontent alors la meme chose
            "norm": [(d, math.log(p) - math.log(a)) for d, p in pts if d >= d2]}


def _agreger(mes, auj, semaine_min):
    """Plusieurs cartes exactes (chacune comparee a elle-meme) -> une mesure : le %, le test, la courbe, le garde-fou."""
    import tendance_stats as ts
    N = sum(m["n_av"] + m["n_re"] for m in mes)
    w = [m["n_av"] + m["n_re"] for m in mes]
    lr = sum(m["lr"] * x for m, x in zip(mes, w)) / sum(w)
    lr_s = lr * N / (N + ts.K_SHRINK)
    p = ts.mann_whitney_p([v for m in mes for v in m["norm_av"]], [v for m in mes for v in m["norm_re"]])
    pct = round(100 * (math.exp(lr_s) - 1))
    # la courbe : l'indice par semaine, 100 = le niveau des 60 jours d'avant (mediane des ecarts, chaque point = la semaine
    # et les deux d'avant : une courbe qui ne saute pas sur 5 ventes)
    lundi = lambda d: d - timedelta(days=d.weekday())
    sem = {}
    for m in mes:
        for d, v in m["norm"]:
            sem.setdefault(lundi(d), []).append(v)
    d1 = auj - timedelta(days=JOURS_RECENT)
    serie = []
    for s_ in sorted(sem):
        l = [v for k_ in (s_, s_ - timedelta(days=7), s_ - timedelta(days=14)) for v in sem.get(k_, ())]
        if len(l) >= semaine_min:
            serie.append([s_.strftime("%Y-%m-%d"), round(100 * math.exp(statistics.median(l)), 1)])
    if len(serie) < 2:
        serie = []
    rec = [v for s_, v in serie if _jour(s_) >= lundi(d1)]
    # garde-fou : la courbe des 30 derniers jours doit aller dans le meme sens que le pourcentage, sinon rien n'est annonce
    coherent = bool(rec) and (statistics.mean(rec) - 100) * pct > 0
    return {"pct": pct, "brut": round(100 * (math.exp(lr) - 1)), "p": round(p, 3) if p is not None else None, "n": N,
            "n_re": sum(m["n_re"] for m in mes), "serie": serie[-18:], "n_recents": len(rec), "d_rec": lundi(d1).strftime("%Y-%m-%d"),
            "coherent": coherent,
            "net": p is not None and p < ts.P_MAX and coherent}


def _sens(a, ok=True):
    confirme = bool(a["net"] and abs(a["pct"]) >= PCT_MIN and ok)
    return confirme, ("hausse" if a["pct"] >= PCT_MIN else "baisse" if a["pct"] <= -PCT_MIN else "stable") if confirme else "stable"


_CONNUS = {"t": None}


def _cle_joueur(j):
    """Le joueur, ecrit comme la liste des joueurs connus (valeurs + catalogue) ; None si ce n'est pas un joueur connu : une
    recherche « case hit serie select » ou « metal universe hobby box » donnait un « joueur » Case Hit et un Metal Universe Hobby.
    « Alexander Ovechkin » -> « alex ovechkin » (meme nom de famille, meme debut de prenom)."""
    import cartes_match
    jn = cartes_match._norm(j).strip()
    if not jn:
        return None
    if _CONNUS["t"] is None:
        _CONNUS["t"] = set(cartes_match._joueurs_connus())
    if jn in _CONNUS["t"]:
        return jn
    m = jn.split()
    f = (cartes_match._noms_famille() or {}).get(m[-1]) if len(m) >= 2 else None
    return f if f and f.split()[0][:3] == m[0][:3] else None


def _precise(joueur, k):
    """La sorte nomme-t-elle UNE carte ? « young guns », « young guns psa 10 », « dazzlers blue », « mvp gold script » : oui.
    « rookie auto » (toutes les autos de recrue du joueur), « gold auto », « psa 10 », « o-pee-chee », « sp authentic auto » (un
    set, sans le nom de la carte) : non, c'est un panier de cartes differentes."""
    if k in _PRECIS:
        return _PRECIS[k]
    t = " " + _RE_NOTE.sub(" ", k) + " "
    t = re.sub(r"/\s*\d+", " ", t)
    sans_set = t
    for nom in sorted(SETS, key=len, reverse=True):
        sans_set = sans_set.replace(" " + nom + " ", "  ")
    reste = [w for w in sans_set.split() if w not in ATTRIBUTS and not re.fullmatch(r"[\d.]+", w)]
    # un nom de carte (« young guns », « dazzlers ») ; ou un set ET une couleur (« mvp gold » : la parallele de sa carte de base)
    r = any(w not in COULEURS for w in reste) or (bool(reste) and sans_set != t)
    if len(_PRECIS) > 50000:
        _PRECIS.clear()
    _PRECIS[k] = r
    return r


_RE_NUMERO = re.compile(r"(\d{9,14})(?!.*\d{9,14})")


def _cartes_exactes(cartes):
    """Les entrees de base_ventes (une par RECHERCHE) -> {(joueur, sorte): ses ventes, une fois chacune, avec la saison lue dans le
    titre}. La meme vente arrive par plusieurs recherches (« jacob fowler young guns », « jacob fowler hockey ») : son numero la
    reconnait."""
    import cartes_match as cartes_m
    gr = {}
    for c in cartes or []:
        j = str(c.get("joueur") or "").strip()
        if not _joueur_ok(j) or (c.get("sport") or "hockey") != "hockey":
            continue
        k = cle_sorte(j, c.get("q") or c.get("carte"))
        jn = _cle_joueur(j)
        if not k or not jn or not _precise(j, k):
            continue
        nom = re.sub(r"(?<=-)[a-z]", lambda m_: m_.group(0).upper(), j.title() if j == j.lower() else j)      # « Brandsegg-Nygard »
        if cartes_m._norm(j).strip() != jn:
            nom = re.sub(r"(?<=-)[a-z]", lambda m_: m_.group(0).upper(), jn.title())                         # « Alex Ovechkin »
        nom = re.sub(r"\bMc([a-z])", lambda m_: "Mc" + m_.group(1).upper(), nom)       # 28 nov 2026 (audit) : « McDavid », pas « Mcdavid »
        g = gr.setdefault((jn, k), {"joueur": nom, "v": {}, "an_q": None, "detail": False, "lu": None, "qs": {}})
        if c.get("q"):                                   # ses recherches (pour la relecture : relire_si_besoin)
            g["qs"][str(c["q"])] = len(c.get("ventes") or c.get("points") or ())
        if c.get("annee") and re.search(r"\b(19|20)\d\d\b", str(c.get("q") or c.get("carte") or "")):
            g["an_q"] = int(c["annee"])                  # la recherche nomme sa saison
        if c.get("lu_le") and str(c["lu_le"]) > str(g["lu"] or ""):
            g["lu"] = str(c["lu_le"])
        ventes = c.get("ventes")
        if ventes is None:                               # sans le detail (essais) : pas de numero de vente ni de saison
            ventes = [[le, pr, None, None] for le, pr in c.get("points") or []]
        else:
            g["detail"] = True
        for i, (le, pr, cle, an) in enumerate(ventes):
            m = _RE_NUMERO.search(str(cle)) if cle else None
            key = (m.group(1) if m else str(cle)) if cle else (id(c), i)
            if key not in g["v"]:
                g["v"][key] = (le, pr, an)
    return gr


_RE_AN4 = re.compile(r"(?<!\d)((?:19|20)\d\d)(?!\d)")
_RE_AN2 = re.compile(r"(?<![\d#/])(\d\d)\s?[-/]\s?(\d\d)(?![\d/])")
_RE_LOT = re.compile(r"\s\+\s|\s&\s|\blots?\b|\b\d+\s?x\b|\bx\s?\d+\b|\b(you|u)\s?pick\b|\bpick from\b|\b(complete|team|your|full)\s+set\b|\b\d+\s?cards\b|\bcartes\b")


# Des cartes que cartes_match laisse passer sous la carte d'origine quand la recherche n'a pas d'annee : la « Young Guns Renewed »
# 2024-25 de Kaprizov (3 $) sous sa Young Guns 2020-21, les « tribute », les reimpressions. Si le mot est dans le titre et pas dans
# la recherche, c'est une AUTRE carte : la vente ne compte pas, et une annonce ne recoit pas la tendance.
AUTRES_CARTES = ("renewed", "tribute", "retrospective", "reprint", "reprints", "facsimile", "custom", "aceo", "novelty", "sticker")


def autre_carte(titre, recherche):
    """Le titre dit-il une autre carte que la recherche (une reedition, un lot) ?"""
    t = " " + re.sub(r"[^a-z0-9+&]+", " ", str(titre or "").lower()) + " "
    r = " " + str(recherche or "").lower() + " "
    return any((" " + w + " ") in t and (" " + w + " ") not in r for w in AUTRES_CARTES) or bool(_RE_LOT.search(str(titre or "").lower()))


def vente_detail(titre, recherche):
    """Pour base_ventes (detail) : la saison lue dans le titre d'une vente, ou False si la vente n'est pas la carte cherchee."""
    return False if autre_carte(titre, recherche) else saison_du_titre(titre)


def saison_du_titre(titre):
    """La saison ecrite dans un titre : « 2025-26 », « 2025 », « 2025/2026 » -> 2025 ; « 25/26 », « 25-26 » -> 2025 (cartes_match ne
    lit pas « 25/26 » : l'Elias Pettersson de 2025-26 passait pour celui de 2018-19). Rien d'ecrit : None."""
    t = str(titre or "").lower()
    m = _RE_AN4.search(t)
    if m:
        return int(m.group(1))
    for m in _RE_AN2.finditer(t):
        a, b = int(m.group(1)), int(m.group(2))
        if b == (a + 1) % 100:
            return 2000 + a if a < 50 else 1900 + a
    return None


def _saisons(g):
    """Les cartes exactes d'un groupe (joueur, sorte) : [(saison, ses ventes)]. Une recherche sans annee ramene parfois plusieurs
    saisons (les Dazzlers Blue de Celebrini : 2024-25, 2025-26, 2026-27 ; l'Elias Pettersson de 2018-19 et celui de 2025-26) : la
    saison se lit dans le titre de chaque vente. Une seule saison (SAISON_PART_MIN des ventes datees) : une carte, avec ses ventes
    sans annee ; les rares ventes d'une autre annee sont laissees de cote. Plusieurs saisons : une carte PAR saison, avec ses
    ventes datees seulement. Aucune tolerance « 2026 pour 2025-26 » : deux saisons voisines sont deux cartes."""
    v = list(g["v"].values())
    pt = lambda l: [(le, pr) for le, pr, _an in l]
    if not g["detail"]:
        return [(g["an_q"], pt(v))]
    ans = {}
    for _le, _pr, an in v:
        if an:
            ans[an] = ans.get(an, 0) + 1
    datees = sum(ans.values())
    if g["an_q"]:                                        # la recherche nomme sa saison
        y = g["an_q"]
        seule = datees and ans.get(y, 0) / datees >= SAISON_PART_MIN
        return [(y, pt([x for x in v if x[2] == y or (seule and not x[2])]))]
    if datees < SAISON_DATEES_MIN:
        return []                                        # saison inconnue : on ne peut pas dire que c'est UNE carte
    y = max(ans, key=lambda a: (ans[a], -a))
    if ans[y] / datees >= SAISON_PART_MIN:
        return [(y, pt([x for x in v if not x[2] or x[2] == y]))]
    return [(yy, pt([x for x in v if x[2] == yy])) for yy in sorted(ans) if ans[yy] >= SAISON_DATEES_MIN]


# 26 nov 2026 (Mathieu : « separer carte, separer joueur, mais aussi un mix des deux ; si un joueur est en baisse mais qu'une carte
# monte, c'est peut-etre le temps de vendre ; aucune erreur, sinon on perd toute notre credibilite ») : LA CARTE ET LE RESTE DU
# JOUEUR. « Le reste du joueur » = ses AUTRES cartes mesurees (memes garde-fous), agregees comme une sorte. JAMAIS la meme carte
# dans une autre note (Young Guns PSA 10 contre Young Guns) ni sous un autre nom (« upper deck young guns 201 ») : base_carte().
# Le reste « monte » ou « baisse » quand le mouvement est net et d'au moins CROISE_PCT %, sur CROISE_VENTES_MIN ventes au moins.
# Ce que disent 3 ans de ventes (export du 26 nov 2026, rejoue aux 14 jours du 1er janv. 2024 au 19 oct. 2026 ; scripts et
# resultats : outils/recherche/tendances_croisees/) :
#  - 1er essai (le reste = toutes les autres cles du joueur) : « une carte qui monte seule perd 5,3 % dans les 2 mois ». FAUX
#    SIGNAL : le « reste » etait souvent la MEME carte dans une autre note. En version stricte : -0,3 % [-6,3 ; +11,1], 13
#    joueurs : rien. Rien n'est ecrit la-dessus dans l'app.
#  - les deux cas imagines n'arrivent presque jamais : carte en hausse / reste en baisse : 7 mesures sur 1 770 ; carte en baisse /
#    reste en hausse : 11. Une carte et le reste du joueur bougent ensemble.
#  - carte ET reste en hausse : +6,2 % [-0,8 ; +9,4], mais 10 joueurs en hausse et 10 en baisse (Celebrini = 163 des 314 cas) :
#    PAS un signal.
#  - le SEUL fait qui tient, « joueur_baisse » : le reste du joueur baisse (au moins 20 ventes) et la carte ne monte pas -> le
#    mois suivant, la carte valait 5,0 % de moins (mediane ; intervalle a 95 % par joueur [-6,7 ; -2,1] ; 348 mesures, 77 cartes,
#    19 joueurs : 14 en baisse, 4 en hausse, 1 a zero ; sans les 5 joueurs les plus presents : -2,2 %, Bedard = 104 des 348). Le
#    2e mois : -7,2 % [-10,3 ; -3,0] (15 joueurs en baisse, 3 en hausse). Temoin (carte stable, reste neutre) : -1,9 % [-6,9 ; +2,1].
# L'ecran ecrit ce fait en JOUEURS (« chez 14 joueurs sur 19 »), sans grandeur (elle depend trop de Bedard), jamais « vends »,
# jamais un profit. Les chiffres viennent de CROISE_MESURE (envoyes par page()), pas de l'ecran.
CROISE_PCT = 5
CROISE_SEMAINE_MIN = 6
CROISE_VENTES_MIN = 20
N_LISTE_JOUEURS = 40
CROISE_MESURE = {"le": "2026-11-26", "du": "2024-01-01", "au": "2026-10-19", "mesures": 1258, "cartes": 160, "joueurs": 38,
                 "joueur_baisse": {"n": 348, "cartes": 77, "joueurs": 19, "jours": 30, "pct": -5.0, "ic95": [-6.7, -2.1],
                                   "baissent": 14, "montent": 4, "sans_top5": -2.2}}
_RE_NOTE_BASE = re.compile(r"\b(psa|bgs|sgc|cgc|ksa|hga|bccg|tag|gma|mnt|aca|isa|csg)\b(\s*\d+(\.5)?)?")


def base_carte(k):
    """La carte sans sa note ni sa marque : « young guns psa 10 » et « upper deck young guns 201 » -> « young guns »."""
    b = _RE_NOTE_BASE.sub(" ", str(k or ""))
    b = re.sub(r"\bupper deck\b|\bud\b|\bgraded\b|\braw\b|\b\d{1,3}\b", " ", b)
    return " ".join(b.split())


def croiser(pc, mes, auj):
    """Ajoute a chaque carte publiee « reste » (les AUTRES cartes du joueur : pct, sens, ventes, nombre de cartes) et « croix » :
    « joueur_baisse » quand le reste baisse et que la carte ne monte pas (le seul fait mesure), sinon None. Sans autre carte
    mesuree du joueur, ou avec moins de CROISE_VENTES_MIN ventes pour le reste : pas de « reste »."""
    parj = {}
    for _j, jn, k, m in mes:
        parj.setdefault(jn, []).append((k, m))
    for cle, x in pc.items():
        b = base_carte(x["sorte"])
        au = [m for k, m in parj.get(cle.split("|")[0], ()) if not (base_carte(k) == b and m.get("saison") == x.get("saison"))]
        if not au:
            continue
        a = _agreger(au, auj, CROISE_SEMAINE_MIN)
        if a["n"] < CROISE_VENTES_MIN:
            continue
        sj = ("hausse" if a["net"] and a["pct"] >= CROISE_PCT else "baisse" if a["net"] and a["pct"] <= -CROISE_PCT
              else "neutre" if abs(a["pct"]) < 2 * CROISE_PCT else "flou")
        x["reste"] = {"pct": a["pct"], "sens": sj, "n": a["n"], "n_cartes": len(au)}
        x["croix"] = "joueur_baisse" if sj == "baisse" and x["sens"] != "hausse" else None
    return pc


# 26 nov 2026 (Mathieu, capture de « ▼1 ●2 » : « c'est juste plus complique pour rien » ; puis « Oui A, ca doit etre comprehensible
# en 1 sec ») : « Joueur + cartes » = UN chiffre par joueur : toutes ses cartes mesurees, ensemble (chacune comparee a elle-meme, les
# 30 derniers jours contre les 60 d'avant), exactement les cartes qu'on voit en touchant le joueur. Le meme test que LA carte d'un
# joueur (p < 0,01 et la courbe dans le meme sens) : sans mouvement net, le joueur n'est dans aucune liste.
JOUEUR_CARTES_MIN = 2
JOUEUR_VENTES_MIN = 40               # comme une sorte
FORMAT = 3                           # 3 = avec les cartes lues dans les titres (27 nov) ; 2 = avec « joueurs » : un fichier d'avant est refait au prochain tour


def joueurs_ensemble(pc, mes, auj):
    """-> {cle du joueur: la mesure de toutes ses cartes PUBLIEES ensemble, « cartes » : leurs cles}."""
    parj = {}
    for j, jn, k, m in mes:
        cle = jn + "|" + k + ("|" + str(m["saison"]) if m.get("saison") else "")
        if cle in pc:
            g = parj.setdefault(jn, {"joueur": j, "mes": [], "cles": []})
            g["mes"].append(m)
            g["cles"].append(cle)
    out = {}
    for jn, g in parj.items():
        if len(g["mes"]) < JOUEUR_CARTES_MIN:
            continue
        a = _agreger(g["mes"], auj, CROISE_SEMAINE_MIN)
        if a["n"] < JOUEUR_VENTES_MIN:
            continue
        a["net"] = bool(a["net"] and a["p"] is not None and a["p"] < P_CARTE)
        confirme, sens = _sens(a)
        out[jn] = {"cle": "joueur:" + jn, "joueur": g["joueur"], "nom": g["joueur"], "pct": a["pct"], "brut": a["brut"], "p": a["p"],
                   "confirme": confirme, "n": a["n"], "n_re": a["n_re"], "n_cartes": len(g["mes"]), "serie": a["serie"],
                   "n_recents": a["n_recents"], "d_rec": a["d_rec"], "coherent": a["coherent"], "sens": sens,
                   "cartes": sorted(g["cles"], key=lambda c: -pc[c]["n"])}
    return out


def _mesures(cartes, auj):
    """Une mesure par carte EXACTE (un joueur, une sorte, une saison) qui passe tous les garde-fous -> [(joueur, cle du joueur,
    sorte, mesure)]. Sert a la carte du joueur et a la sorte tous joueurs."""
    out = []
    for (jn, k), g in _cartes_exactes(cartes).items():
        for saison, pts in _saisons(g):
            m = mesure_carte(pts, auj, g["lu"])
            if not m:
                continue
            if "young guns" not in k and m["mediane"] < PRIX_MIN_HORS_YG:
                continue
            # des prix tres etales dans une meme semaine : la recherche melange encore plusieurs cartes
            if m.get("disp") and m["disp"] > DISPERSION_MAX:
                continue
            m["saison"] = saison
            out.append((g["joueur"], jn, k, m))
    return out


def par_sorte(cartes, auj=None, mesures=None):
    """-> {cle: mesure de la sorte, TOUS joueurs} : la moyenne des cartes exactes de cette sorte, chacune comparee a elle-meme."""
    auj = auj or datetime.now()
    gr = {}
    for _j, jn, k, m in (mesures if mesures is not None else _mesures(cartes, auj)):
        g = gr.setdefault(k, {"mes": [], "joueurs": set()})
        g["mes"].append(m)
        g["joueurs"].add(jn)
    out = {}
    for k, g in gr.items():
        mes = g["mes"]
        if len(mes) < CARTES_MIN or sum(m["n_av"] + m["n_re"] for m in mes) < VENTES_MIN:
            continue
        a = _agreger(mes, auj, SEMAINE_MIN)
        confirme, sens = _sens(a)
        out[k] = {"cle": k, "nom": libelle(k), "pct": a["pct"], "p": a["p"], "confirme": confirme, "n": a["n"], "n_re": a["n_re"],
                  "n_cartes": len(mes), "n_joueurs": len(g["joueurs"]), "serie": a["serie"], "n_recents": a["n_recents"],
                  "d_rec": a["d_rec"], "coherent": a["coherent"], "sens": sens}
    return out


def par_carte(cartes, auj=None, mesures=None):
    """LA carte d'un joueur : un joueur + une sorte (« Jacob Fowler · Young Guns »). -> {« joueur|sorte »: mesure}.
    Il faut CARTE_VENTES_MIN ventes et CARTE_PERIODE_MIN dans chaque periode ; tous les garde-fous de _mesures ont passe."""
    auj = auj or datetime.now()
    out = {}
    for j, jn, k, m in (mesures if mesures is not None else _mesures(cartes, auj)):
        if m["n_av"] + m["n_re"] < CARTE_VENTES_MIN or m["n_av"] < CARTE_PERIODE_MIN or m["n_re"] < CARTE_PERIODE_MIN or not m.get("disp"):
            continue
        a = _agreger([m], auj, CARTE_SEMAINE_MIN)
        a["net"] = bool(a["net"] and a["p"] is not None and a["p"] < P_CARTE)
        confirme, sens = _sens(a)
        cle = jn + "|" + k + ("|" + str(m["saison"]) if m.get("saison") else "")
        out[cle] = {"cle": cle, "sorte": k, "joueur": j, "nom": libelle(k), "saison": m.get("saison"), "pct": a["pct"], "brut": a["brut"],
                    "p": a["p"], "confirme": confirme, "n": a["n"], "n_re": a["n_re"], "n_cartes": 1, "serie": a["serie"],
                    "n_recents": a["n_recents"], "d_rec": a["d_rec"], "coherent": a["coherent"], "disp": round(m["disp"], 2), "sens": sens}
    return out


# 26 nov 2026 (Mathieu : « oui » a 1 000 credits par mois) : RELIRE LES CARTES EXACTES. Une carte dont la derniere vente ou la
# derniere lecture a plus de FRAIS_J (10) jours sort des tendances : le 26 nov, 173 cartes passaient tous les garde-fous, 401 sans
# celui de la fraicheur (228 perdues, dont 101 publiables). a_relire() : les cartes qui passent les autres garde-fous et dont la
# fraicheur tombera avant le prochain calcul (plus de RELIRE_AGE_J jours) ; relire_si_besoin() (la boucle du serveur, chaque
# heure) relit leur recherche, une page = 1 credit CompSniper, RELIRE_PASSE au plus par heure, jamais plus de LR_RELIRE_MOIS
# (1 000) par mois, et toujours dans le budget du mois de historique. Environ 230 cartes x 3 ou 4 lectures par mois.
RELIRE_AGE_J = FRAIS_J - AUX_JOURS - 1
RELIRE_PASSE = 60
RELIRE_MOIS = 1000
RELIRE_RECALCUL_MIN = 10
_RELIRE = {"en_cours": False}


def a_relire(cartes, auj):
    """-> [[recherche, age en jours, ventes], ...] : les cartes a relire, les plus vendues d'abord (une recherche par carte)."""
    out = {}
    for (jn, k), g in _cartes_exactes(cartes).items():
        if not g.get("qs"):
            continue
        for saison, pts in _saisons(g):
            m = mesure_carte(pts, auj, g["lu"], frais=10 ** 6)
            if not m or ("young guns" not in k and m["mediane"] < PRIX_MIN_HORS_YG) or (m.get("disp") and m["disp"] > DISPERSION_MAX):
                continue
            ds = [d for d in (_jour(a) for a, _b in pts) if d]
            vu = max(max(ds), _jour(g["lu"]) or max(ds))
            age = (auj - vu).days
            if age <= RELIRE_AGE_J:
                continue
            q = max(g["qs"], key=lambda x: (g["qs"][x], x))
            n_ = m["n_av"] + m["n_re"]
            if q not in out or n_ > out[q][2]:
                out[q] = [q, age, n_]
    return sorted(out.values(), key=lambda x: (-x[2], x[0]))


def listes(cartes, auj=None, n=N_LISTE):
    auj = auj or datetime.now()
    mes = _mesures(cartes, auj)
    ps, pc = par_sorte(None, auj, mes), croiser(par_carte(None, auj, mes), mes, auj)
    gros = {k: x for k, x in pc.items() if x["n"] >= LISTE_VENTES_MIN}
    tri = lambda d, s, nb: sorted((x for x in d.values() if x["sens"] == s), key=lambda x: ((-x["pct"] if s == "hausse" else x["pct"]), x["p"] or 1))[:nb]
    pj = joueurs_ensemble(pc, mes, auj)
    return {"hausses": tri(ps, "hausse", n), "baisses": tri(ps, "baisse", n), "sortes": ps, "n_sortes": len(ps),
            "joueurs": pj, "joueurs_hausses": tri(pj, "hausse", N_LISTE_JOUEURS), "joueurs_baisses": tri(pj, "baisse", N_LISTE_JOUEURS), "format": FORMAT,
            "cartes": pc, "cartes_hausses": tri(gros, "hausse", N_LISTE_CARTES), "cartes_baisses": tri(gros, "baisse", N_LISTE_CARTES),
            "n_cartes": len(pc), "n_ventes": sum(m["n_av"] + m["n_re"] for _j, _jn, _k, m in mes), "jours": [JOURS_RECENT, JOURS_AVANT]}


def _chemin():
    import comptes
    return os.path.join(comptes.DONNEES, "tendance_sortes.json")


# 26 nov 2026, 21 h 26 (Mathieu, capture de l'onglet Cartes : « juste des Young Guns, ca fait boboche, on dirait qu'on bug ou on
# est incomplet » ; son « oui go » du 27 nov). MESURE (archives du 26 nov, 130 jours) : la mesure suivait la RECHERCHE qui a
# ramene chaque vente (« jacob fowler young guns ») : 172 cartes mesurees, dont 154 Young Guns ; hors Young Guns, 65 cartes
# seulement avaient assez de ventes dans les deux periodes, eparpillees (1 ou 2 par sorte). En rangeant chaque VENTE par son
# TITRE (le decodeur de la liste « A grader » : a_grader.classer) : 977 cartes mesurables, et de nouvelles sortes qui ont 5
# cartes et plus : Future Watch Auto (35 cartes), Ice Auto (12), Young Guns Canvas (132), Renewed (32), Outburst (28).
# On AJOUTE donc aux cartes des recherches les cartes lues dans les titres, seulement celles que les recherches n'ont pas deja.
# Refait sur la copie des archives (26 nov) : 172 -> 581 cartes mesurees ; sortes annoncees 2 -> 11 (dont Future Watch Auto /999,
# 64 cartes) et 19 avec CARTES_MIN = 3 (Credentials Debut Ticket Auto /199, Artifacts, O-Pee-Chee Platinum Rainbow Retro...) ;
# cartes dans les listes hausse / baisse : 50 -> 87, dont 17 hors Young Guns (Jacob Fowler Future Watch Auto /999...).
# Les cartes deja mesurees par leurs recherches ne changent pas : les titres n'ajoutent que ce qui manquait.
TITRES_PRIX_MIN = 12.0               # une vente de moins de 12 $ n'aide pas une carte qui doit valoir 20 $ (les Young Guns : toutes)
TITRES_VENTES_MIN = CARTE_VENTES_MIN


def cartes_des_titres(jours=JOURS_LUS, maint=None, respirer=None):
    """Les ventes de nos archives rangees par leur TITRE -> des entrees comme celles de base_ventes.cartes_toutes (une par carte :
    un joueur, une sorte, raw / PSA 10 / PSA 9 a part), avec le detail de chaque vente (date, prix, numero, saison lue dans le
    titre). Une carte numerotee garde sa numerotation dans son nom (« future watch auto /999 »). Aucun credit, aucun appel."""
    import a_grader
    import base_ventes
    auj = maint or datetime.now()
    d0 = (auj - timedelta(days=jours)).strftime("%Y-%m-%d")
    # UN JOUEUR A LA FOIS (ses recherches : « q » commence par son nom) : la memoire reste petite. Mesure (27 nov, copie des
    # archives) : tout lire d'un coup prenait 269 Mo de plus, sur un serveur deja a 3,4 Go sur 4.
    import cartes_match
    if _CONNUS["t"] is None:
        _CONNUS["t"] = set(cartes_match._joueurs_connus())
    joueurs = sorted(j for j in _CONNUS["t"] if len(j.split()) >= 2)
    out = []
    c = base_ventes._cx()
    try:
        for n_j, jn in enumerate(joueurs):
            if respirer:
                respirer(n_j)
            vus, gr, lu = set(), {}, ""
            for cle, titre, prix, le in c.execute("SELECT cle, titre, prix, le FROM ventes WHERE q >= ? AND q < ? AND le >= ? AND prix > 0", (jn, jn + "{", d0)):
                if cle in vus or not titre:
                    continue
                vus.add(cle)                                 # une vente arrive par plusieurs recherches : une fois
                le = str(le)[:10]
                if le > lu:
                    lu = le
                bas = titre.lower()
                if prix < TITRES_PRIX_MIN and "young guns" not in bas and " yg " not in " " + bas + " ":
                    continue
                try:
                    r = a_grader.classer(titre)
                except Exception:
                    r = None
                if not r:
                    continue
                (joueur, q, an, serie, _num), note = r
                if _cle_joueur(joueur) != jn:                # le titre nomme un AUTRE joueur que la recherche : pas ici
                    continue
                # la numerotation fait partie de la carte (la Future Watch Auto /999 n'est pas la /10) : elle reste dans le nom
                gr.setdefault((joueur, q + (f" /{serie}" if serie else ""), note), []).append((le, float(prix), str(cle), an))
            for (joueur, q, note), v in gr.items():
                if len(v) >= TITRES_VENTES_MIN:
                    out.append({"joueur": joueur, "q": q + ("" if note == "raw" else " psa " + note), "carte": q, "annee": None, "recrue": None,
                                "produit_id": None, "sport": "hockey", "ventes": v, "points": (), "lu_le": lu or None, "titres": True})
    finally:
        c.close()
    return out


def _cle_voisine(k):
    """« upper deck young guns canvas » et « young guns canvas » : la meme sorte (pour ne pas compter une carte deux fois)."""
    return re.sub(r"^(upper deck|ud) ", "", str(k or ""))


def ajouter_titres(cartes, des_titres):
    """Les cartes des recherches + celles lues dans les titres que les recherches n'ont PAS deja (le meme joueur, la meme sorte)."""
    deja = {(jn, _cle_voisine(k)) for (jn, k) in _cartes_exactes(cartes)}
    plus = []
    for c in des_titres or []:
        j = str(c.get("joueur") or "").strip()
        k = cle_sorte(j, c.get("q"))
        jn = _cle_joueur(j) if _joueur_ok(j) else None
        if k and jn and (jn, _cle_voisine(k)) not in deja:
            plus.append(c)
    return list(cartes) + plus


def calculer(maint=None):
    """Refait la mesure sur nos ventes (base_ventes), la garde. Aucun credit, aucun appel. Si trop de ventes de la fenetre ne sont
    pas encore triees (base_ventes en trie 15 000 par passe), RIEN n'est ecrit : {« partiel »: n} et on reessaie plus tard."""
    import base_ventes
    cartes = base_ventes.cartes_toutes(jours=JOURS_LUS, n_min=4, max_q=20000, detail=True)
    reste = int((getattr(base_ventes, "A_TRIER", None) or {}).get("n") or 0)
    lues = sum(len(c.get("points") or ()) for c in cartes)
    if reste > PARTIEL_MAX * max(1, lues + reste):
        return {"partiel": reste, "lues": lues}
    cartes = [c for c in cartes if (c.get("sport") or "hockey") == "hockey"]
    n_rech = len(cartes)
    recherches = cartes                                  # ce qui se relit (a_relire) : les VRAIES recherches, jamais une carte lue dans les titres
    try:                                                 # les cartes lues dans les titres (voir cartes_des_titres)
        t0 = time.time()
        cartes = ajouter_titres(cartes, cartes_des_titres(maint=maint, respirer=lambda _i: time.sleep(0.004)))
        print(f"Tendance des sortes : {len(cartes) - n_rech} cartes lues dans les titres, en plus des {n_rech} recherches ({time.time() - t0:.0f} s)", flush=True)
    except Exception as e:                               # jamais moins qu'avant : les recherches seules
        print("Tendance des sortes (titres) : " + repr(e)[:160], flush=True)
    r = listes(cartes, maint)
    r["a_relire"] = a_relire(recherches, maint or datetime.now())
    r["le"] = (maint or datetime.now()).isoformat(timespec="seconds")
    r["n_cartes_lues"] = len(cartes)
    ch = _chemin()
    try:
        with open(ch + ".tmp", "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False)
        os.replace(ch + ".tmp", ch)
    except OSError as e:
        print("Tendance des sortes : " + repr(e)[:160], flush=True)
    with _verrou:
        _MEM.update(mtime=None, v=None, idx=None)
        _TITRES.clear()
    return r


def lire():
    ch = _chemin()
    try:
        mt = os.path.getmtime(ch)
    except OSError:
        return {}
    with _verrou:
        if _MEM["v"] is not None and _MEM["mtime"] == mt:
            return _MEM["v"]
    try:
        with open(ch, encoding="utf-8") as f:
            v = json.load(f) or {}
    except (OSError, ValueError):
        v = {}
    with _verrou:
        _MEM.update(mtime=mt, v=v, idx=None)
        _TITRES.clear()
    return v


# 26 nov 2026 (journal Render, 10 h, apres le push : « 54 554 ventes encore a trier (184 498 lues) ») : le mega test a ajoute
# des dizaines de milliers de ventes ; une passe trie 15 000 ventes (base_ventes.NOUVELLES_MAX) et la boucle du serveur ne
# repasse qu'une fois par heure : les tendances des cartes auraient attendu 4 heures. Le fil de passe_si_besoin enchaine les
# passes (une pause entre deux : le serveur respire) jusqu'a ce que le tri soit fini, et s'arrete si une passe n'avance pas.
PASSES_MAX = 12
PAUSE_PASSE_S = 45
_PARTIEL = {"n": 0}


def calculer_si_besoin():
    """Refait aux 3 jours (ou la premiere fois) ; jamais deux calculs a la fois. Tant que le tri des ventes n'est pas fini, un
    essai aux 10 minutes au plus, et rien n'est publie."""
    _PARTIEL["n"] = 0
    try:
        age = time.time() - os.path.getmtime(_chemin())
    except OSError:
        age = None
    if age is not None and age < AUX_JOURS * 86400 and (lire() or {}).get("format") == FORMAT:
        return None
    with _verrou:
        if _ETAT["en_cours"] or time.time() - _ESSAI["le"] < ESSAI_S:
            return None
        _ETAT["en_cours"] = True
        _ESSAI["le"] = time.time()
    try:
        r = calculer()
        if r.get("partiel"):
            _PARTIEL["n"] = int(r["partiel"])
            print(f"Tendance des sortes : {r['partiel']} ventes encore a trier ({r['lues']} lues) : on attend la prochaine passe", flush=True)
            return None
        _ESSAI["le"] = 0.0
        print(f"Tendance des sortes : {r['n_cartes']} cartes mesurees ({len(r['cartes_hausses'])} en hausse, {len(r['cartes_baisses'])} en baisse "
              f"dans les listes), {r['n_sortes']} sortes mesurees ({r['n_cartes_lues']} recherches lues, {r['n_ventes']} ventes)", flush=True)
        return r
    finally:
        _ETAT["en_cours"] = False


def passe_si_besoin():
    """26 nov 2026 : la boucle du serveur (chaque heure, et quelques minutes apres chaque deploiement) lance le calcul dans SON fil.
    Le 26 au matin, accroche seulement a la FIN d'un tour du chasseur, il n'etait toujours pas parti une heure apres le push : un
    tour dure longtemps et chaque deploiement le coupe. Le chasseur l'appelle encore a la fin de son tour (sans effet si c'est frais
    ou deja en cours)."""
    try:
        age = time.time() - os.path.getmtime(_chemin())
    except OSError:
        age = None
    # 26 nov 2026, 15 h (journal apres le push : aucun « calcul lance ») : un fichier frais mais d'un ANCIEN format (sans « joueurs »,
    # listes coupees a 25) doit etre refait aussi : la condition etait dans calculer_si_besoin, pas ici, et le fil ne partait pas.
    frais = age is not None and age < AUX_JOURS * 86400 and (lire() or {}).get("format") == FORMAT
    if frais or _ETAT["en_cours"] or time.time() - _ESSAI["le"] < ESSAI_S:
        return None

    def tache():
        try:
            avant = None
            for _ in range(PASSES_MAX):
                if calculer_si_besoin() is not None or not _PARTIEL["n"]:
                    break                                   # publie, ou rien a faire
                if avant is not None and _PARTIEL["n"] >= avant:
                    break                                   # le tri n'avance pas : on reessaiera a la prochaine heure
                avant = _PARTIEL["n"]
                time.sleep(PAUSE_PASSE_S)
                _ESSAI["le"] = 0.0                          # la passe suivante part tout de suite (pas dans 10 minutes)
        except Exception as e:
            print("Tendance des sortes : " + repr(e)[:200], flush=True)
    threading.Thread(target=tache, daemon=True, name="tendance-sortes").start()
    return True


def _chemin_relire():
    import comptes
    return os.path.join(comptes.DONNEES, "tendance_relire.json")


def etat_relire():
    """{mois, n (credits de ce mois), faites {recherche: quand}, depuis_calcul}"""
    try:
        with open(_chemin_relire(), encoding="utf-8") as f:
            e = json.load(f) or {}
    except (OSError, ValueError):
        e = {}
    mois = datetime.now().strftime("%Y-%m")
    if e.get("mois") != mois:
        e = {"mois": mois, "n": 0, "faites": e.get("faites") or {}, "depuis_calcul": e.get("depuis_calcul") or 0}
    e.setdefault("faites", {})
    e.setdefault("depuis_calcul", 0)
    return e


def plafond_relire():
    try:
        return max(0, int(os.environ.get("LR_RELIRE_MOIS") or RELIRE_MOIS))
    except ValueError:
        return RELIRE_MOIS


def relire(max_n=RELIRE_PASSE):
    """Relit les recherches des cartes a relire (a_relire, garde avec les tendances). -> le nombre de credits depenses."""
    import historique
    L = (lire() or {}).get("a_relire") or []
    if not L or not historique.actif():
        return 0
    e, plafond, n, maint = etat_relire(), plafond_relire(), 0, time.time()
    reste = 0
    for q, _age, _n in L:
        if maint - (e["faites"].get(q) or 0) < RELIRE_AGE_J * 86400:
            continue                                     # deja relue
        if e["n"] >= plafond or n >= max_n:
            reste += 1
            continue
        if historique._cache(historique.cle_q(q), RELIRE_AGE_J * 86400) is not None:
            e["faites"][q] = maint                       # une autre tache vient de la lire : rien a payer
            continue
        _v, err = historique.rechercher(q, chasseur=True, principal=True, cache_s=RELIRE_AGE_J * 86400)
        if err:                                          # budget du mois, quota, panne : on s'arrete, la prochaine heure reessaiera
            reste += 1
            break
        e["faites"][q] = time.time()
        e["n"] += 1
        n += 1
        time.sleep(0.4)
    e["faites"] = {q: t_ for q, t_ in e["faites"].items() if maint - t_ < 40 * 86400}
    e["depuis_calcul"] += n
    # tout est relu : le calcul repart a la prochaine heure (sans attendre 3 jours), pour publier les cartes redevenues fraiches
    if not reste and e["depuis_calcul"] >= RELIRE_RECALCUL_MIN:
        try:
            vieux = time.time() - (AUX_JOURS + 1) * 86400
            os.utime(_chemin(), (vieux, vieux))
            e["depuis_calcul"] = 0
        except OSError:
            pass
    try:
        with open(_chemin_relire() + ".tmp", "w", encoding="utf-8") as f:
            json.dump(e, f, ensure_ascii=False)
        os.replace(_chemin_relire() + ".tmp", _chemin_relire())
    except OSError:
        pass
    if n:
        print(f"Tendance des cartes : {n} cartes relues ({e['n']} / {plafond} credits ce mois-ci, {reste} a venir)", flush=True)
    return n


def relire_si_besoin():
    """La boucle du serveur (chaque heure) : la relecture dans son fil, jamais deux a la fois."""
    if _RELIRE["en_cours"] or not ((lire() or {}).get("a_relire")):
        return None
    _RELIRE["en_cours"] = True

    def tache():
        try:
            relire()
        except Exception as e:
            print("Tendance des cartes (relecture) : " + repr(e)[:200], flush=True)
        finally:
            _RELIRE["en_cours"] = False
    threading.Thread(target=tache, daemon=True, name="tendance-relire").start()
    return True


def _saison_txt(y):
    return f"{int(y)}-{(int(y) + 1) % 100:02d}" if y else None


def public(x):
    """Ce qu'un ecran recoit d'une carte ou d'une sorte : jamais un prix. « net » : le mouvement est confirme par le test (p < 0,10)
    et la courbe va dans le meme sens ; sinon AUCUN pourcentage n'est envoye (un +108 % sur 5 cartes n'est pas un fait).
    « niveau » : « carte » (un joueur + une sorte + sa saison) ou « sorte » (tous joueurs).
    « pct » est l'estimation PRUDENTE (ramenee vers 0 quand il y a peu de ventes) ; « brut » : l'ecart des deux medianes, tel quel.
    « serie » : l'indice par semaine ; « jours » : le jour de chaque point depuis le premier (l'axe du temps du graphique)."""
    import tendance_stats as ts
    net = x.get("p") is not None and x["p"] < (P_CARTE if x.get("joueur") else ts.P_MAX) and x.get("coherent", True)
    se = x.get("serie") or []
    d0 = _jour(se[0][0]) if se else None
    r = {"cle": x["cle"], "nom": x["nom"], "pct": x["pct"] if net else None, "sens": x["sens"], "net": bool(net), "n": x["n"],
         "n_re": x.get("n_re"), "n_cartes": x["n_cartes"], "n_joueurs": x.get("n_joueurs"), "serie": [v for _s, v in se],
         "jours": [(_jour(s_) - d0).days for s_, _v in se] if d0 else [],
         "j_rec": (_jour(x["d_rec"]) - d0).days if d0 and x.get("d_rec") else None,
         "n_recents": x.get("n_recents"), "du": se[0][0] if se else None, "au": se[-1][0] if se else None,
         "niveau": "carte" if x.get("joueur") else "sorte"}
    if x.get("joueur"):
        r["joueur"] = x["joueur"]
        r["saison"] = _saison_txt(x.get("saison"))
        r["brut"] = x.get("brut") if net else None
        re_ = x.get("reste")
        if re_:                                  # le reste du joueur : un % seulement quand il est net (hausse ou baisse)
            r["reste"] = {"sens": re_["sens"], "pct": re_["pct"] if re_["sens"] in ("hausse", "baisse") else None, "n": re_["n"], "n_cartes": re_["n_cartes"]}
            r["croix"] = x.get("croix")
            if r["croix"] == "joueur_baisse":    # le fait mesure voyage avec la carte (la fenetre s'ouvre aussi du Radar)
                f = CROISE_MESURE["joueur_baisse"]
                r["fait"] = {"baissent": f["baissent"], "joueurs": f["joueurs"], "depuis": int(CROISE_MESURE["du"][:4]), "le": CROISE_MESURE["le"]}
    return r


def page():
    """Pour la page Tendances : les CARTES (un joueur + une sorte) en hausse et en baisse, et les sortes tous joueurs."""
    r = lire() or {}
    ps, pc = r.get("sortes") or {}, r.get("cartes") or {}
    if not ps and not pc:
        return None
    # « Joueur + cartes » : toutes les cartes mesurees d'un meme joueur, cote a cote (2 cartes au moins : notes comprises)
    pj = {}
    for x in pc.values():
        pj.setdefault(x["cle"].split("|")[0], []).append(x)
    gr = sorted((sorted(l, key=lambda x: -x["n"]) for l in pj.values() if len(l) >= 2), key=lambda l: -sum(x["n"] for x in l))[:N_LISTE_JOUEURS]
    def pub_j(x):                                # un joueur : son chiffre, et ses cartes une par une (pour la fenetre)
        d = public(x)
        d.update(niveau="joueur", n_cartes=x["n_cartes"], cartes=[public(pc[c]) for c in x.get("cartes") or [] if c in pc])
        d.pop("saison", None)
        return d
    return {"hausses": [public(x) for x in r.get("cartes_hausses") or []], "baisses": [public(x) for x in r.get("cartes_baisses") or []],
            "joueurs": ({"hausses": [pub_j(x) for x in r.get("joueurs_hausses") or []], "baisses": [pub_j(x) for x in r.get("joueurs_baisses") or []],
                         "n": len(r.get("joueurs") or {})} if r.get("format") == FORMAT else None),
            "par_joueur": [{"joueur": l[0]["joueur"], "n": sum(x["n"] for x in l), "cartes": [public(x) for x in l]} for l in gr],
            "croise_mesure": CROISE_MESURE,
            "toutes": [public(x) for x in sorted(ps.values(), key=lambda x: -x["n"])], "n_sortes": len(ps), "n_cartes": len(pc),
            "n_ventes": r.get("n_ventes"), "le": r.get("le"), "jours": r.get("jours") or [JOURS_RECENT, JOURS_AVANT]}


def _index_cartes(v):
    idx = {}
    for x in (v.get("cartes") or {}).values():
        idx.setdefault(x["cle"].split("|")[0], {}).setdefault(x["sorte"], []).append(x)
    return idx


def _de_saison(cartes, an_t):
    """Parmi les cartes mesurees d'un joueur et d'une sorte, celle de la saison de l'annonce, exactement. Annonce sans annee :
    seulement s'il n'y a qu'une carte. Une annonce d'une autre saison est une autre carte : rien."""
    if not an_t:
        return cartes[0] if len(cartes) == 1 else None
    for x in cartes:
        if not x.get("saison") or x["saison"] == an_t:
            return x
    return None


def de_titre(titre, joueur=None):
    """La tendance d'une annonce (son titre), ou None. D'abord LA carte du joueur (« Jacob Fowler · Young Guns 2025-26 ») ; sinon la
    sorte tous joueurs. Toujours la sorte la plus precise dont tous les mots sont dans le titre ET qui est bien la meme carte pour
    cartes_match (une Young Guns Exclusives n'est jamais jugee sur les Young Guns), de la meme saison."""
    v = lire() or {}
    ps = v.get("sortes") or {}
    if (not ps and not v.get("cartes")) or not titre:
        return None
    k0 = str(titre)[:200] + "|" + str(joueur or "")
    if k0 in _TITRES:
        return _TITRES[k0]
    res = None
    try:
        import cartes_match
        if joueur is None:
            joueur = (cartes_match.cible_titre(titre) or {}).get("joueur")
        if joueur:
            with _verrou:
                if _MEM.get("idx") is None:
                    _MEM["idx"] = _index_cartes(v)
                pj = _MEM["idx"].get(_cle_joueur(joueur) or "") or {}
            if _RE_LOT.search(str(titre).lower()):
                raise LookupError("lot")                 # « Young Guns + Dazzlers », « you pick » : pas UNE carte
            meme0 = lambda k: not autre_carte(titre, k)  # une « Young Guns Renewed » n'est pas la Young Guns
            tn = " " + cartes_match._norm(titre) + " "
            an_t = saison_du_titre(titre)
            dans = lambda k: all((" " + w + " ") in tn for w in k.split())
            ordre = lambda src: sorted((k for k in src if dans(k)), key=lambda k: (-len(k.split()), -len(k)))[:6]
            meme = lambda k: not cartes_match.raisons_refus(cartes_match.cible(f"{joueur} {k}"), titre)
            for k in ordre(pj):
                x = _de_saison(pj[k], an_t)
                if x and meme0(k) and meme(k):
                    res = public(x)
                    break
            if not res:
                for k in ordre(ps):
                    if meme0(k) and meme(k):
                        res = public(ps[k])
                        break
    except LookupError:
        res = None
    except Exception as e:
        print("Tendance des sortes (titre) : " + repr(e)[:120], flush=True)
    if len(_TITRES) > 20000:
        _TITRES.clear()
    _TITRES[k0] = res
    return res
