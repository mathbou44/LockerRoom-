"""
LOCKERROOM - « est-ce la MEME carte ? » (24 oct 2026).

Mathieu : « la section research value ne sort pas les bonnes annonces. elle doit auto learn ou
utiliser un meilleur modele. j'ai ecrit will smith young guns et ca me sort tout sauf ca.
attention aux paralleles, gradation, auto patch, serial, refractor etc. »

  1. decoder(texte) : annee, numero, numerotation /99, gradation (PSA 10...), auto, patch/relique,
     paralleles (Exclusives, Silver, Refractor...), recrue, lot / reproduction.
  2. correspond(carte_cherchee, titre) : une annonce ne compte que si elle a TOUT ce qui est demande
     et RIEN de plus qui change le prix (une Young Guns de base n'est pas une Exclusives /100,
     une PSA 10, une auto ou un lot).
  3. apprentissage partage : « pas la bonne carte » sur une annonce -> elle est ecartee pour cette
     recherche, et un mot qui revient souvent dans les annonces refusees devient un mot d'exclusion
     pour tout le monde (sauf si on le cherche).
Aucun appel reseau ici : tout est local et rapide.
"""
import json
import os
import re
import statistics
import threading
import unicodedata
from datetime import datetime

_verrou = threading.Lock()

# -- mots ---------------------------------------------------------------------------------------
SYNONYMES = [                       # forme courte -> forme longue (dans la recherche ET les titres)
    # 3 nov 2026 (Mathieu : une Topps Signature Class #102 Chrome Refractor comparee a une AUTO) : « Signature Class » est le
    # NOM du produit, pas un autographe ; le mot reste a part avant la regle signature -> auto
    (r"\bsignature class\b", "signatureclass"),
    # 4 nov 2026 (Mathieu : une The Cup Signature Materials comparee aux Rookie Auto Patch) : « Signature Materials »,
    # « Signature Patches », « Signature Swatches » sont des INSERTS a part (pas « auto + patch ») ; le nom reste entier
    # 13 nov 2026 (Mathieu : une Ice « Signature Swatches » Gauthier titree « The Cup Signatures Swatches » : comparee aux
    # The Cup, mise max 777 $) : « Signatures Swatches » (avec un s) est le meme insert, et cet insert est un insert d'ICE
    (r"\bthe cup\b(?=.*\bsignatures? swatch)", "ice"),
    (r"\bsignatures? materials?\b", "sigmaterials auto materials"), (r"\bsignatures? patch(es)?\b", "sigpatches auto patch"),
    (r"\bsignatures? swatch(es)?\b", "sigswatches auto swatch"),
    (r"\byg\b", "young guns"), (r"\bud\b", "upper deck"), (r"\bopc\b", "o-pee-chee"), (r"\bo pee chee\b", "o-pee-chee"),
    (r"(?<!#)\bspa\b(?!-)", "sp authentic"), (r"(?<!#)\bfw\b(?!-)", "future watch"),   # pas le code #FW-JD (r"\brr\b", "rated rookie"),
    (r"\bautograph(ed|s)?\b", "auto"), (r"\bsigned\b", "auto"), (r"\bsignature(s)?\b", "auto"), (r"\bautos\b", "auto"),
    (r"\brookie\b", "rc"), (r"\brookies\b", "rc"), (r"\bjsy\b", "jersey"), (r"\bmem\b", "relic"),
    (r"\bx-?fractor\b", "xfractor"), (r"\brefractors\b", "refractor"), (r"\bpatches\b", "patch"),
    (r"\bfirst\b", "1st"), (r"\bseries one\b", "series 1"), (r"\bseries two\b", "series 2"),
    # 17 nov 2026 (Mathieu : la Misa Metal Universe Blue PMG /50 estimee avec des cartes « similaires » d'une autre couleur alors
    # que ses vraies ventes existent) : PMG = Precious Metal Gems = « Precious Gems » ; « Skybox » souvent absent du titre
    (r"\bprecious metal gems?\b(\s+pmg\b)?", "precious metal gems"), (r"\bprecious gems?\b", "precious metal gems"),
    (r"\bpmg\b", "precious metal gems"), (r"\bskybox\s+(?=metal universe\b)", ""),
    (r"\bover[- ]?sized?\b", "oversized"),            # 25 nov 2026 : « oversize », « over-sized » : le grand format (voir PARALLELES)
]
_SYN_RE = [(re.compile(a), b) for a, b in SYNONYMES]
_RE_POE = re.compile(r"\bprogram(?:me)?s? of excellence\b|\bp\.?o\.?e\b")

# variantes qui changent le prix : une carte de base ne les a pas
PARALLELES = [
    "exclusives", "high gloss", "clear cut", "canvas", "outburst", "silver", "gold", "red", "blue", "green", "orange",
    "purple", "pink", "black", "platinum", "rainbow", "holo", "foil", "sparkle", "shimmer", "wave", "mojo",
    "cracked ice", "refractor", "xfractor", "superfractor", "atomic", "sepia", "retro", "deluxe", "spectrum", "violet",
    "aqua", "neon", "sapphire", "speckle", "lava", "tie dye", "camo", "disco", "hyper", "scope", "pulsar", "fast break",
    "choice", "flash", "velocity", "laser", "power", "prizm silver", "silver prizm", "printing plate", "blank back",
    "variation", "photo variation", "ssp", "short print", "die cut", "color", "dazzle", "glossy", "chrome",
    "french", "emerald", "ruby", "bronze", "copper", "mini", "acetate", "achievements", "rookie redemption",
    "artist proof", "premier", "jumbo", "fluorescent", "galactic", "nebula", "ice",
    "checklist",                 # 31 oct 2026 : la « Young Guns Checklist » Schaefer / Misa (15 $) n'est pas sa Young Guns (222 $)
    # 25 nov 2026 (les aubaines manquees, 1er essai sur nos ventes : une Schaefer Young Guns « Oversized » a 47 $ comptee comme
    # une aubaine contre sa Young Guns a 210 $ ; pareil Jack Hughes, Martone) : le grand format de boite est une AUTRE carte
    "oversized",
]
_PAR_TOK = [(p, re.findall(r"[a-z0-9]+", p)[0]) for p in PARALLELES]
# 19 nov 2026 (Mathieu, la Kucherov Allure 16-Bit « SSP » : « aucune vente trouvee », 130point en montre 8) : « SSP » et
# « short print » sont souvent un mot de vendeur pour un insert deja rare : ni exiges, ni refuses, ni cherches. Une vraie
# variante photo garde son mot « variation ».
PAR_SOUPLES = {"ssp", "short print"}   # 13 nov 2026 : (expression, son 1er mot)
# mots qui ressemblent a une variante mais sont le NOM d'un produit (le chercher les exige quand meme)
PRODUITS = ["prizm", "optic", "mosaic", "select", "chrome", "ice", "platinum", "black diamond", "retro", "sapphire",
            "premier", "artifacts", "heritage", "finest", "stadium club", "contenders", "national treasures", "immaculate"]
EXCLUS = [r"\blots?\b", r"\bx\s?[2-9]\b", r"\(\s*[2-9]\s*\)", r"\b[2-9]\s*cards?\b", r"you pick", r"pick your", r"\bchoose\b",
          r"\breprint\b", r"\brp\b",
          # 27 oct 2026 (revue) : toutes les facons d'ecrire une reproduction, et les lots qui ne disent pas « lot »
          r"\breprints\b", r"\bre-print", r"\brepros?\b", r"\breproductions?\b", r"\bunofficial\b", r"\baceo\b",
          r"\bbundle\b", r"\bqty\s*[2-9]\b", r"\bquantity\s*[2-9]\b", r"\bcustom\b", r"\bdigital\b", r"\bproxy\b", r"\bfacsimile\b", r"\bnovelty\b",
          r"\bart card\b", r"\b(case|box|team|player|random|pack) break\b", r"\bbreak (spot|slot)\b", r"\bhobby box\b",
          r"\bblaster\b", r"\bpacks\b", r"\bunopened\b", r"\bsealed\b", r"\bteam set\b", r"\bset of\b", r"\bmystery\b",
          r"\bcomplete set\b", r"\brandom (team|player)\b",
          # 25 oct 2026 - cartes a plusieurs joueurs vues dans les deals (« Young Guns Teamates Schaefer / Misa »)
          r"\btea?mm?ates?\b", r"\bduo\b", r"\bcombo\b", r"\btandem\b",       # pas « dual » / « triple » (Dual Jersey, Triple Threads)
          r"\b[2-9]\s?x\b", r"\bpair\b", r"\bboth cards\b", r"\brookie class\b", r"\bteam leaders?\b", r"\b\d+\s*card lot\b", r"\bpick (your|a) card\b", r"\byou pick\b", r"\bpyc\b"]
# noms d'equipes qui contiennent une couleur (« Red Wings » n'est pas une variante Red)
EQUIPES_COULEUR = ["red wings", "blue jackets", "blue jays", "red sox", "white sox", "green bay", "red devils", "golden knights",
                   "black hawks", "silver knights", "orange crush"]
PRODUITS_LONGS = ["black diamond", "stadium club", "national treasures", "young guns", "future watch", "sp authentic",
                  "rated rc", "color blast", "power play", "gold label", "red line"]
_EXCLUS_RE = [re.compile(x) for x in EXCLUS]
_EXCLUS_UN = re.compile("|".join(f"(?:{x})" for x in EXCLUS))     # 13 nov 2026 (vitesse) : une seule recherche au lieu de 49
_RE_COULEURS_PATCH = re.compile(r"\b(?:\d+|one|two|three|four|five|six|tri|dual|multi)[\s-]*colou?r(?:s|ed)?\b|\bcolou?r(?:s|ed)?\s+(?:patch|swatch|jersey|relic)")
# 13 nov 2026 : dans un produit, une numerotation dit sa couleur (Stature : les patch autos /35 sont VERTES) ; l'annonce qui ne
# nomme pas la couleur et la vente « Green /35 » sont la meme carte
COULEURS_SERIE = {"silver", "gold", "red", "blue", "green", "orange", "purple", "pink", "black", "emerald", "ruby", "sapphire",
                  "violet", "aqua", "bronze", "copper"}
_RE_ANNEE = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\s*(?:[-/]\s*(\d{2,4}))?\b|\b(\d{2})\s*-\s*(\d{2})\b")
_RE_GRADE = re.compile(r"\b(psa|bgs|sgc|cgc|tag|ksa|hga|beckett|bccg|csg|gma|isa|ags|mnt|aca)\s*-?\s*(gem\s*(?:mint|mt)?\s*|mint\s*|pristine\s*|black label\s*)?(10|9\.5|9|8\.5|8|7\.5|7|6|5|4|3|2|1)?\b")
_RE_SERIE = re.compile(r"(?:#\s*)?(?:\b\d{1,4}\s*)?/\s*0*(\d{1,4})\b|\b(\d{1,4})\s+of\s+(\d{1,4})\b|\b1\s*/\s*1\b|\bone of one\b")
_RE_NUM = re.compile(r"(?:#|\bno\.?\s*|\bcard\s*)\s*([a-z]{0,4}-?\d{1,4}[a-z]?)\b")
_RE_AUTO = re.compile(r"(?<!non )(?<!non-)(?<!no )(?<!not )\bauto\b|\bon card\b|\bsticker auto\b")
# 7 nov 2026 (Mathieu : « attention, les inscribed valent beaucoup plus », une Nazar Future Watch Auto « Inscribed » comparee
# aux Future Watch Auto ordinaires) : une inscription (date, surnom, statistique ecrite par le joueur) fait une autre carte
_RE_INSCR = re.compile(r"\binscri(bed|ption|ptions|be)\b|\binscr\b|\binsc\b")
# 19 nov 2026 (Mathieu, la Jack Hughes SP Authentic Signature Handles Auto « Inscribed » /10 : « aucune vente trouvee », 130point
# en montre 3) : une Signature Handles porte TOUJOURS une inscription (le @ du joueur) : le mot du vendeur ne fait pas une
# autre carte
_RE_INSCR_INNE = re.compile(r"\b(?:signature|auto) handles?\b")      # (« signature » devient « auto » a la normalisation)
_RE_PATCH = re.compile(r"\bpatch\b|\bpatch-?taculars?\b|(?<!new )\bjerseys?\b|\brelics?\b|\bgame (used|worn)\b|\bswatch(es)?\b|\brpa\b|\bmemorabilia\b|\bgu\b|\bfabrics?\b|\bmaterials?\b|\bstick\b")
_RE_RC = re.compile(r"\brc\b|\byoung guns\b|\brated rc\b|\b1st bowman\b|\bbowman 1st\b|\bfuture watch\b|\bcanvas rc\b")
VIDES = set("the a an of and with for in on card cards hockey nhl nba nfl mlb football basketball baseball new mint nm nmmt "
            "near ex excellent sharp clean look hot invest investment beautiful rare ssp sp lot free shipping ship ships "
            "canada usa us read description see photos pic pics pictures box".split())


_NORM = {}


def norm(t):
    """28 oct 2026 (vitesse) : garde en memoire (les memes titres reviennent sans cesse)."""
    if isinstance(t, str):
        r = _NORM.get(t)
        if r is None:
            if len(_NORM) > 80000:
                _NORM.clear()
            r = _NORM[t] = _norm(t)
        return r
    return _norm(t)


def _norm(t):
    # 17 nov 2026 (audit : « HAGENS🔥Young Guns » lu « Hagensyoung ») : un emoji ou un symbole separe les mots au lieu de les coller
    t = re.sub(r"[^\w\s'’&#/.\-]", " ", str(t or ""))
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    t = t.replace("&", " and ").replace("’", "'")
    t = re.sub(r"[^a-z0-9#/.\- ]+", " ", t)
    t = re.sub(r"(?<![a-z0-9])\.|\.(?![0-9])", " ", t)      # points isoles (garde 9.5)
    # 8 nov 2026 (une Poitras Future Watch « Inscribed 6/11/23 » /999 lue /23) : une date inscrite n'est pas une numerotation
    t = re.sub(r"(?<![\d/])\d{1,2}\s*/\s*\d{1,2}\s*/\s*(?:19|20)?\d{2}(?![\d/])", " ", t)
    for rx, rempl in _SYN_RE:
        t = rx.sub(rempl, t)
    # 21 nov 2026 (Mathieu : une Celebrini « YOUNG GUNS CANVAS POE » comparee aux Young Guns Canvas : « vaut 714 $ », mise max
    # 389 $, alors qu'elle se vend 60 a 100 $) : POE = Program of Excellence, un AUTRE insert Canvas (Equipe Canada junior), meme
    # quand le vendeur ecrit aussi « Young Guns ». Le titre garde « poe » et perd « young guns » : elle ne se compare qu'aux POE.
    # (Un lot « Young Guns, POE, Legends... pick from list » reste un lot : il est deja exclu ailleurs.)
    if _RE_POE.search(t):
        t = _RE_POE.sub(" poe ", t)
        t = re.sub(r"\bpoe\b(\s+poe\b)+", "poe", re.sub(r"\s+", " ", t))
        t = re.sub(r"\byoung guns\b", " ", t)
    return re.sub(r"\s+", " ", t).strip()


_RX_MOT = {}
_RE_TOK = re.compile(r"[a-z0-9]+")


def _a_mot(t, mot):
    # 26 oct 2026 : motifs gardes en memoire (le chasseur de deals juge des milliers d'annonces par heure)
    rx = _RX_MOT.get(mot)
    if rx is None:
        if len(_RX_MOT) > 20000:
            _RX_MOT.clear()
        rx = _RX_MOT[mot] = re.compile(r"(?<![a-z0-9])" + re.escape(mot) + r"(?![a-z0-9])")
    return rx.search(t) is not None


def _annee(t):
    m = _RE_ANNEE.search(t)
    if not m:
        return None
    if m.group(1):
        a = int(m.group(1))
        return a
    a = int(m.group(3))
    return 2000 + a if a < 50 else 1900 + a


def _vrai_grade(m):
    """1er nov 2026 (Mathieu : « dans les comps tu sors des gradees mais c'est une raw » : Beckett Sennecke Young Guns) :
    « Beckett » est aussi un PRENOM. Sans note juste apres (Beckett 9.5), « beckett », « tag », « isa »... ne disent pas
    qu'une carte est gradee ; « psa », « bgs », « sgc », « cgc » le disent toujours."""
    return bool(m.group(3)) or m.group(1) in ("psa", "bgs", "sgc", "cgc")


def grade_bas(g):
    """22 nov 2026 (Mathieu : « tout ce qui est gradé 8 et moins, traiter comme une raw pour le bid price et les comps, mais pas
    mettre des 9 ou des 10 » ; une Bouchard Young Guns ACA 8.5) : une note sous 9 vaut une brute."""
    try:
        return bool(g) and float(str(g.get("note") or "").replace(",", ".")) < 9
    except ValueError:
        return False


def _sans_grade(t):
    return _RE_GRADE.sub(lambda m: " " if _vrai_grade(m) else m.group(0), t)


# 13 nov 2026 (Mathieu : « pourquoi aussi haut le score ? » : « PSA 8 LOW POP /5 » lu comme une carte numerotee /5) : un
# « /5 » ou « 1 of 5 » juste apres « pop » est la population de gradation, pas un tirage
_RE_POP_AVANT = re.compile(r"\bpop(ulation|ulated)?\b[\s:#.\-]*(\d{1,4}\s*)?(of\s*)?$")


def _apres_pop(t, debut):
    return bool(_RE_POP_AVANT.search(t[max(0, debut - 16):debut]))


# 26 nov 2026 (Mathieu : « corrige » ; deux failles vues en verifiant les tendances des cartes, mesurees sur 1,97 M de ventes) :
#  1. un lot ecrit avec un « + » (« Young Guns + Dazzlers », « + Base YG », « + 3 Rookie Cards », « +more ») passait pour la carte
#     seule : son prix (deux cartes ou plus) gonflait les comps. _plus_lot(titre) -> les deux mots qui suivent le « + », ou None.
#     Pas un lot : la cote d'etat (« EX+ », « NM-MINT + Oilers » : le « + » suit un mot d'etat), un envoi ou un etui offert
#     (« + free shipping », « + holder »), un certificat (« + PSA Auto »), un compliment (« + Beauty »), les deux morceaux de la
#     meme carte (« Jersey + Stick », « Patch + Auto »), une ligue dans le nom du set (« Murakami + MLB »). Deux joueurs sur la meme
#     carte (« Celebrini + Will Smith ») : laisses aux regles des joueurs (raisons_refus regarde si le mot est dans la recherche).
#  2. sans annee dans la recherche, la SUITE d'un set (« Young Guns Renewed », « Young Guns Achievement ») passait pour le set
#     lui-meme : des milliers de ventes « Renewed » a 4 $ rangees avec de vraies Young Guns (Kaprizov, McDavid, Malkin...), et des
#     Renewed PSA 10 a 91-105 $ avec la Tkachuk YG PSA 10. Seulement quand la recherche nomme un set ou une variante : une
#     recherche qui ne nomme que le joueur (« anze kopitar »), une equipe ou une marque garde toutes ses cartes, comme avant.
_RE_PLUS = re.compile(r"(?<=\s)\+\s*([a-z0-9#'/\-]+)(?:\s+([a-z0-9#'/\-]+))?")
_RE_ETAT_PLUS = re.compile(r"(?:\b(?:mint|mt|nm|nrmt|ex|exmt|vg|vgex|good|gd|fair|fr|poor|pr|excellent|fine|gem)|[0-9]\s*\))\s*$")
_PLUS_BENIN = set("""free shipping ship shipped coupon coupons holder holders onetouch one-touch one touch toploader top-loader
    top loader sleeve sleeves case stand magnetic mag beauty beautiful centered centering sharp nice wow look rare hot fresh
    clean pop gem mint invest tracking tracked insurance protection protector penny psa bgs sgc cgc jsa coa dna beckett cert
    certified authenticated auth loa grade graded slab combined
    jersey stick patch auto autograph relic swatch memorabilia hockey mlb nba nfl nhl""".split())
# « Flashback », « Throwback », « Rewind » ne sont PAS ici : les legendes n'ont de « Young Guns » que la Flashback de 2001-02
# (« jaromir jagr young guns » = sa Flashback, 100 % de ses ventes) ; les refuser viderait la recherche.
# Le code de la carte le dit aussi quand le vendeur oublie le mot : #YGR-10 = Young Guns Renewed, #YGA-6 = Young Guns Achievement.
_RE_SUITE = re.compile(r"\b(renewed|renewd|achievements?|ygr-?\d{1,3}|yga-?\d{1,3})\b")
# les « sets » trop vagues pour dire quelle carte c'est : une marque, une serie (une recherche « mcdavid upper deck » reste large)
_SETS_VAGUES = {"upper deck", "panini", "topps", "bowman", "donruss", "fleer", "score", "leaf", "series 1", "series 2", "extended", "update"}


def _suite_absente(t, tc):
    """« renewed » ou « achievement » quand le titre (normalise) porte cette suite de set et que la recherche ne la nomme pas."""
    for m in _RE_SUITE.finditer(t):
        ren = m.group(1).startswith(("renew", "ygr"))
        if not re.search(r"\b(?:renew|ygr)" if ren else r"\b(?:achievement|yga)", tc):
            return "renewed" if ren else "achievement"
    return None


def _plus_lot(titre):
    """Les deux mots qui suivent un « + » de lot dans un titre (« Young Guns + Dazzlers » -> ("dazzlers", "")), sinon None."""
    t = str(titre or "").lower()
    if "+" not in t:
        return None
    for m in _RE_PLUS.finditer(t):
        w1, w2 = m.group(1).strip("-'/#"), (m.group(2) or "").strip("-'/#")
        if not w1 or w1 in _PLUS_BENIN or _RE_ETAT_PLUS.search(t[:m.start()]):
            continue
        return (w1, w2)
    return None


def decoder(texte):
    """Ce que dit un titre (ou une recherche) sur la carte."""
    t = norm(texte)
    g = next((m for m in _RE_GRADE.finditer(t) if _vrai_grade(m)), None)
    grade = None
    if g:
        grade = {"cie": "bgs" if g.group(1) == "beckett" else g.group(1), "note": g.group(3)}
    serie = None
    for m in _RE_SERIE.finditer(t):
        txt = m.group(0)
        if _apres_pop(t, m.start()):
            continue
        if re.match(r"\s*#?\s*(19|20)\d{2}\s*/", txt):         # « 2024/25 » : une saison, pas /25
            continue
        ms = re.match(r"\s*(\d{2})\s*/\s*0*(\d{2})\b", txt)
        if ms and est_saison(t, m.start(), m.end(), ms.group(1), ms.group(2)):   # « 24/25 » : une saison aussi
            continue
        if re.search(r"1\s*/\s*1\b|one of one", txt):
            serie = 1
            break
        n = m.group(1) or m.group(3)
        if n and int(n) > 0:
            serie = int(n)
            break
    t_sans_grade = _sans_grade(t)
    t_sans_serie = _RE_SERIE.sub(" ", t_sans_grade)
    num = None
    m = _RE_NUM.search(t_sans_serie)
    if m:
        num = m.group(1).lstrip("0") or "0"
    t_par = t
    for x in EQUIPES_COULEUR + PRODUITS_LONGS:
        t_par = t_par.replace(x, " ")
    # 13 nov 2026 (Mathieu : la Marleau Stature « 3 Color Patch Auto /35 » sans aucune vente, alors que 3 se sont vendues) : « 3
    # color patch », « two-color », « tri-color » decrivent la PATCH (ses couleurs), pas une parallele « Color »
    t_par = _RE_COULEURS_PATCH.sub(" ", t_par)
    par = set()
    # 13 nov 2026 (vitesse : 79 expressions cherchees une a une dans chaque titre) : seulement celles dont le 1er mot est
    # dans le titre (condition necessaire), puis la meme verification qu'avant
    mots_t = set(_RE_TOK.findall(t_par))
    for p, m0 in _PAR_TOK:
        if m0 in mots_t and _a_mot(t_par, p):
            par.add(p)
    if "prizm silver" in par or "silver prizm" in par:
        par -= {"prizm silver", "silver prizm"}
        par.add("silver")
    exclu = _EXCLUS_UN.search(t) is not None
    return {"texte": t, "annee": _annee(t), "num": num, "serie": serie, "grade": grade,
            "auto": bool(_RE_AUTO.search(t)), "patch": bool(_RE_PATCH.search(t)), "rc": bool(_RE_RC.search(t)),
            "inscr": bool(_RE_INSCR.search(t)) and not _RE_INSCR_INNE.search(t),
            "paralleles": par, "exclu": exclu, "plus": _plus_lot(texte)}


def _mots_requis(d):
    """Les mots de la recherche qui doivent etre dans le titre (joueur, produit, insert)."""
    t = d["texte"]
    t = _sans_grade(t)
    t = _RE_SERIE.sub(" ", t)
    t = _RE_NUM.sub(" ", t)
    t = _RE_ANNEE.sub(" ", t)
    for p in d["paralleles"]:
        if p not in PRODUITS:
            t = re.sub(r"(?<![a-z0-9])" + re.escape(p) + r"(?![a-z0-9])", " ", t)
    t = re.sub(r"\b(auto|patch|jersey|relic|rc|raw|ungraded|graded|numbered|serial|base|card|parallel)\b", " ", t)
    t = _RE_INSCR.sub(" ", t)                      # 7 nov 2026 : l'inscription se compare a part (inscribed = inscription)
    mots = [m for m in t.split() if m not in VIDES and len(m) > 1]
    return mots


def _produits_dans(t):
    return {p for p in PRODUITS if _a_mot(t, p)}


def cible(recherche):
    """Une recherche -> ce qu'on exige (et ce qu'on refuse) dans les annonces."""
    d = decoder(recherche)
    t = d["texte"]
    d["mots"] = _mots_requis(d)
    d["grade_bas"] = d["grade"] if grade_bas(d["grade"]) else None
    if d["grade_bas"]:                     # 22 nov 2026 : une note sous 9 = une brute (comps de brutes, jamais de 9 ni de 10)
        d["grade"] = None
    d["veut_grade"] = bool(d["grade"]) or (not d["grade_bas"] and bool(re.search(r"\bgraded\b|\bslab\b", t)))
    d["brute"] = bool(re.search(r"\braw\b|\bungraded\b", t))
    d["veut_serie"] = d["serie"] is not None or bool(re.search(r"\bnumbered\b|\bserial\b|#\s*d\b", t))
    d["base"] = bool(re.search(r"\bbase\b", t))
    d["produits"] = _produits_dans(t)
    # 26 nov 2026 : la recherche nomme-t-elle plus que le joueur (un set, un produit) ? (regle des suites de set, raisons_refus)
    mots_t = set(_RE_TOK.findall(t))
    d["carte_nommee"] = bool(d["paralleles"]) or any(m0 in mots_t and s_ not in _SETS_VAGUES and _a_mot(t, s_) for s_, m0 in _SETS_TOK)
    return d


_DEC = {}


def _decoder_memo(titre):
    """decoder() garde en memoire (lecture seule) : une vente est comparee a des centaines d'annonces par heure."""
    a = _DEC.get(titre)
    if a is None:
        if len(_DEC) > 60000:                # ~1 Ko chacun : 60 Mo au plus (serveur Standard, 2 Go)
            _DEC.clear()
        a = _DEC[titre] = decoder(titre)
    return a


# des produits vendus DANS un autre : leur nom peut etre dans le titre ou pas (Exquisite Collection est dans The Cup)
# 6 nov 2026 (Mathieu : une Dobes « Future Watch Auto /999 » sans « SP Authentic » : ses 5 ventes etaient refusees, la carte
# passait pour « sans comps » a -25 %) : Future Watch est l'insert des recrues de SP Authentic
IMPLIQUES = {"exquisite": {"cup"}, "watch": {"authentic"}}
MATIERE = ("patch", "patches", "jersey", "relic", "relics", "swatch", "swatches", "memorabilia", "rpa", "fabric", "material", "materials")


_RE_CODE_DIESE = re.compile(r"#\s?([A-Za-z]{2,5})-([A-Za-z0-9]{1,5})\b")
_RE_SP_GU = re.compile(r"\bsp\s+game\s+used\b")


def _code_diese(t):
    """« ... #AR-MM ... » -> « AR-MM » : un code de carte ecrit avec son diese (sans diese, « Pee-Chee » ou « Game-Used » y
    ressembleraient)."""
    m = _RE_CODE_DIESE.search(str(t or ""))
    return (m.group(1) + "-" + m.group(2)).upper() if m else None


def _sp_game_used(t):
    """« SP Game Used » nomme en toutes lettres (« SP » seul veut aussi dire « short print » : on n'en tire rien)."""
    return bool(_RE_SP_GU.search(norm(t or "")))


# 26 nov 2026 (Mathieu : « si ce sont de fausses valeurs, oui, il faut les enlever ») : une carte RAW vendue comme une future 10
# (« PSA 10 ? », « PSA 10 Contender », « Possible PSA 10 ») etait lue comme une PSA 10 et acceptee comme comparable d'une vraie
# PSA 10 (une Sennecke Young Guns « PSA 10 Contender » a 100 $, la vraie PSA 10 : 675 $). Elle est maintenant refusee quand on
# cherche une carte gradee. Mesure sur nos archives (52 544 ventes « PSA 10 / PSA 9 » de 120 jours) : 8 ventes touchees, toutes
# des raw. La regle est ETROITE expres : un « ? » n'importe ou dans le titre (« HOF? », « next MLB? »), « should be a 10 » (une
# vraie PSA 9 dont le vendeur trouve la note severe) ou « PSA 10 possible black label » (une vraie PSA 10) restent acceptees :
# une regle large aurait enleve 45 vraies cartes gradees. Elle n'ajoute que des refus.
_RE_ESPERE = re.compile(r"\b(psa|bgs|sgc|cgc)\s*(10|9\.5|9)\s*(\?|(candidate|contender|worthy|hopeful|quality|ready(?!\s+to\s+ship)|"
                        r"(potential|possible)(?!\s+(black|bgs|cross)))\b)"
                        r"|\b(possible|possibly|potential|potentially)\s+(psa|bgs|sgc|cgc|gem)\b"
                        r"|\b(ungraded|not\s+graded)\b", re.I)


def espere_note(titre):
    """Une raw qui espere une note (« PSA 10 ? », « PSA 10 contender ») : pas une carte gradee."""
    return bool(_RE_ESPERE.search(str(titre or "")))


def raisons_refus(c, titre, appris=None):
    """[] si l'annonce est la meme carte, sinon pourquoi pas (en mots simples)."""
    a = _decoder_memo(titre)
    t = a["texte"]
    r = []
    if a["exclu"] and not c["exclu"]:
        r.append("lot / pas une carte seule")
    # 26 nov 2026 : le lot ecrit avec « + » (voir _plus_lot) ; jamais quand la recherche est elle-meme un lot, ni quand le mot
    # qui suit le « + » est dans la recherche (deux joueurs sur la meme carte, un produit nomme)
    pl = a.get("plus")
    if pl and not r and not c["exclu"] and not c.get("plus") and not any(w and _a_mot(c["texte"], w) for w in pl) \
            and not _noms_dans(norm(" ".join(pl))):
        r.append("lot / pas une carte seule")
    # 26 nov 2026 : la suite d'un set que la recherche ne nomme pas (« Young Guns Renewed ») = une autre carte. Seulement pour une
    # recherche par mots qui nomme une carte ; les comparables d'une annonce (« ident ») ont deja leur regle plus bas.
    if c.get("carte_nommee") and "ident" not in c:
        ms = _suite_absente(t, c["texte"])
        if ms:
            r.append("autre carte (" + ms + ")")
    manque = [m for m in c["mots"] if not _a_mot(t, m)]
    # 30 oct 2026 : « Crosby » sans « Sidney » reste Crosby (le prenom manque souvent dans les titres de ventes)
    jp = (c.get("joueur") or "").split()
    if len(jp) >= 2 and _a_mot(t, jp[-1]) and _nom_unique(jp[-1], " ".join(jp)):
        manque = [m for m in manque if m not in jp[:-1]]
    for mot, parents in IMPLIQUES.items():         # « Future Watch » sans « SP Authentic » : la meme carte
        if _a_mot(c["texte"], mot) and _a_mot(t, mot):
            manque = [m for m in manque if m not in parents]
    # 29 nov 2026 (Mathieu, Dustin Wolf SP Authentic « Limited Auto Material » : eBay en montre 5 en 3 mois, le Comp rapide 1) :
    # les vendeurs ecrivent « Limited Patch Auto » ou « Auto Patch » pour la meme « Auto Material ». « material » est satisfait
    # par un mot de matiere (patch, jersey, relic, swatch...) ; « sans patch » reste verifie a part
    if any(m in ("material", "materials") for m in manque) and any(_a_mot(t, w) for w in MATIERE):
        manque = [m for m in manque if m not in ("material", "materials")]
    if manque:
        r.append("autre carte (" + " ".join(manque[:3]) + " absent)")
    if _a_mot(t, "poe") != _a_mot(c["texte"], "poe"):          # 21 nov 2026 : une POE ne se compare qu'a une POE
        r.append("Program of Excellence" if _a_mot(t, "poe") else "pas une Program of Excellence")
    # 24 oct 2026 - « Will Smith / Lekkerimaki checklist » n'est pas la Young Guns de Will Smith
    if _a_mot(t, "checklist") and not _a_mot(c["texte"], "checklist"):
        r.append("checklist")
    if c["mots"]:
        autres = [n for n in _noms_dans(t) if n.split()[-1] not in c["mots"]]      # meme nom de famille = meme joueur
        if not autres:      # 25 oct 2026 : « Geekie/ Will Smith », « Will Smith Lekkerimaki » : le nom de famille seul
            fam = _noms_famille()
            autres = [fam[w] for w in dict.fromkeys(t.split()) if w in fam and w not in c["mots"] and not _a_mot(c["texte"], w)]
        if autres:
            r.append("autre joueur (" + autres[0] + ")")
        elif "/" not in c["texte"] and not c.get("autres_joueurs") and _deux_noms(t):
            r.append("plusieurs joueurs")
    if c["annee"] and a["annee"] and a["annee"] != c["annee"]:
        r.append("autre année")
    if c["num"] and a["num"] and a["num"].replace("-", "") != c["num"].replace("-", ""):      # YGR10 = YGR-10
        r.append("autre numéro")
    # 23 nov 2026 (Mathieu, sa Misa « 2025-26 SP Hockey Rookie Authentics Patch RC #122 » a 55 $ dite « marche 10 $ » : 5 des 6
    # ventes retenues etaient des « SP Game Used - Authentic Rookies #AR-MM », un AUTRE produit et une AUTRE carte) :
    #  - une vente qui porte un code de carte (#AR-MM) n'est pas la carte #122, ni une carte d'un autre code ;
    #  - une vente « SP Game Used » n'est pas une carte d'un autre produit (et l'inverse), sauf si l'autre titre dit aussi
    #    « game used » (« Game Used Patch » est un type de carte, pas le produit).
    ca_, cc_ = _code_diese(titre), _code_diese(c.get("texte"))
    if "autre numéro" not in r and ca_ and ((c["num"] and not a["num"] and not cc_) or (cc_ and cc_ != ca_)):
        r.append("autre numéro")
    ga_, gc_ = _sp_game_used(titre), _sp_game_used(c.get("texte"))
    if ga_ != gc_ and "game used" not in norm((c.get("texte") if ga_ else titre) or ""):
        r.append("autre produit (sp game used)")
    # gradation
    if c["grade"]:
        if not a["grade"] or a["grade"]["cie"] != c["grade"]["cie"] or (c["grade"]["note"] and a["grade"]["note"] != c["grade"]["note"]):
            r.append("autre gradation")
        elif espere_note(titre):
            r.append("pas gradée (espère la note)")
    elif c["veut_grade"]:
        if not a["grade"] or espere_note(titre):
            r.append("pas gradée")
    elif a["grade"] and not grade_bas(a["grade"]):          # 22 nov 2026 : une vente sous 9 compte comme une brute
        r.append("gradée")
    # auto, patch
    # 16 nov 2026 (Luke Hughes Honorable Numbers « RPA ») : « RPA » sans « auto » ne tranche pas (Rookie Patch Auto, ou une
    # simple Rookie Patch) : une carte auto n'est pas refusee pour ca
    if c["auto"] != a["auto"] and not (c["auto"] and not a["auto"] and re.search(r"\brpa\b", t)):
        r.append("autographe" if a["auto"] else "sans autographe")
    if c["patch"] != a["patch"]:
        r.append("patch / relique" if a["patch"] else "sans patch")
    if c.get("inscr", False) != a.get("inscr", False):
        r.append("inscription" if a.get("inscr") else "sans inscription")
    # numerotation
    if c["serie"] is not None:
        if a["serie"] != c["serie"]:
            r.append("autre numérotation")
    elif c["veut_serie"]:
        if a["serie"] is None:
            r.append("pas numérotée")
    elif a["serie"] is not None:
        r.append("numérotée /" + str(a["serie"]))
    # paralleles : ceux demandes doivent y etre ; aucun autre (les noms de produits demandes ne comptent pas)
    voulus = set(c["paralleles"]) - PAR_SOUPLES
    en_trop = {p for p in a["paralleles"] - voulus - PAR_SOUPLES if p not in c["produits"]}
    if c["serie"] is not None and a["serie"] == c["serie"] and not (voulus & COULEURS_SERIE):
        en_trop -= COULEURS_SERIE                         # la meme numerotation : sa couleur va de soi
    absents = {p for p in voulus if p not in a["paralleles"] and p not in c["produits"]}
    if absents:
        r.append("pas la variante " + ", ".join(sorted(absents)))
    # 31 oct 2026 (Mathieu : une Bedard « 08-09 UD Retro » PSA 10 valait 908 $ = le prix de SA Young Guns de base) : le
    # produit nomme par la carte (Retro, Chrome, Prizm, Ice...) doit aussi etre dans la vente. Avant, seule la recherche
    # eBay l'exigeait ; le bassin de toutes les ventes connues, lui, donnait la Young Guns de base comme comparable
    manque_p = sorted(p for p in c.get("produits") or () if not _a_mot(t, p))
    if manque_p:
        r.append("pas le produit " + ", ".join(manque_p[:2]))
    if en_trop:
        r.append("variante " + ", ".join(sorted(en_trop)[:2]))
    # 26 oct 2026 : le meme produit / insert (comparables d'une annonce seulement : cible_titre)
    if "ident" in c and not r:
        ia, ma = identite(titre, " ".join([c.get("joueur") or ""] + list(c.get("autres_joueurs") or [])))
        autres_j = {w for n in _noms_dans(t) for w in n.split()}
        ia -= autres_j
        # 7 nov 2026 : « The Cup Exquisite Endorsements » = « Exquisite Endorsements » (Exquisite est dans The Cup)
        ci = c["ident"]
        for mot, parents in IMPLIQUES.items():
            if mot in ia and mot in ci:                  # dans les deux sens : le parent peut manquer d'un cote ou de l'autre
                ia, ci = ia - parents, ci - parents
        # 13 nov 2026 (Mathieu : la Lundell « Exquisite Endorsement Rookie Auto Patch /50 » : « No sale », alors que ses ventes
        # disent « Rookie Endorsements ») : le singulier et le pluriel du meme mot sont le meme mot
        sing = lambda w: w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w
        ia_s, ci_s = {sing(w) for w in ia}, {sing(w) for w in ci}
        en_plus = {w for w in ia if sing(w) not in ci_s}
        manque_i = {w for w in ci if sing(w) not in ia_s}
        # 4 nov 2026 (Mathieu : une Sennecke « Rookie Draft Outburst » comparee aux Young Guns Outburst) : certains mots
        # font toujours une autre carte ; ils ne peuvent pas manquer, meme quand le reste du titre correspond
        forts = (c["ident"] & MOTS_FORTS) - ia
        if re.search(r"draft(ed)?\s*picks?|overall|draft\s*day|draft\s*class|\b(1st|first|#?\s*1)\s*(round\s*)?draft", c.get("texte") or ""):
            forts.discard("draft")              # « #1 Draft Pick » : une description du joueur, pas le nom de la carte
        if en_plus:
            r.append("autre carte (" + " ".join(sorted(en_plus)[:3]) + ")")
        elif forts:
            r.append("autre carte (" + " ".join(sorted(forts)[:2]) + " absent)")
        elif len(manque_i) > max(len(ci) // 3, 1 if c.get("autres_joueurs") else 0):
            # 2 joueurs + le produit + la numerotation : la carte est deja reconnue ; un mot d'insert peut manquer
            r.append("autre carte (" + " ".join(sorted(manque_i)[:3]) + " absent)")
        elif c["marques"] and ma and not (c["marques"] & ma):
            r.append("autre marque")
    # appris : des mots que les utilisateurs ont refuses souvent
    if appris:
        mauvais = [m for m in appris if _a_mot(t, m) and not _a_mot(c["texte"], m)]
        if mauvais:
            r.append("écartée (" + mauvais[0] + ")")
    return r


def resume(c):
    """Ce que l'app a compris de la recherche, en pastilles."""
    p = []
    if c["mots"]:
        p.append(" ".join(m if m[:1].isdigit() else m.capitalize() for m in c["mots"]))
    if c["annee"]:
        p.append(str(c["annee"]))
    if c["num"]:
        p.append("#" + c["num"])
    p += sorted(x.title() for x in c["paralleles"] - c["produits"]) or (["Base"] if not (c["auto"] or c["patch"]) else [])
    if c["serie"]:
        p.append("/" + str(c["serie"]))
    if c["auto"]:
        p.append("Auto")
    if c["patch"]:
        p.append("Patch")
    if c.get("inscr"):
        p.append("Inscription")
    if c["grade"]:
        p.append((c["grade"]["cie"].upper() + " " + (c["grade"]["note"] or "")).strip())
    else:
        p.append("Gradée" if c["veut_grade"] else "Non gradée")
    return p


def requete_ebay(c):
    """La recherche envoyee a eBay : les mots qui comptent, sans le bruit. Annee, numero et /99 restent
    hors de la recherche (eBay exige TOUS les mots ; trop de vendeurs les ecrivent autrement) : le tri les verifie."""
    m = list(c["mots"])
    m += [w for w in c.get("q_plus") or [] if w not in m]
    # 4 nov 2026 : un insert « Signature ... » se cherche avec son vrai nom (sinon eBay rend surtout les Rookie Auto Patch)
    for k, q in (("sigmaterials", "signature materials"), ("sigpatches", "signature patches"), ("sigswatches", "signature swatches")):
        if k in (c.get("ident") or ()) and q not in m:
            m.append(q)
    if _RE_INSCR_INNE.search(c.get("texte") or "") and "handles" not in m:      # 19 nov 2026 : la Signature Handles par son nom
        m.append("handles")
    m += sorted(p for p in c["paralleles"] if p not in m and p not in PAR_SOUPLES)
    if c["auto"]:
        m.append("auto")
    # 7 nov 2026 (« Endorsements Relics ... Auto 30/50 » : la recherche ajoutait « patch », absent de la moitie des ventes) :
    # « patch » seulement si la carte le dit ; « relics », « jersey », « materials » restent verifies par le tri
    if c["patch"] and _a_mot(c["texte"], "patch"):
        m.append("patch")
    if c.get("inscr"):
        m.append("inscribed")
    if c["grade"]:
        m.append((c["grade"]["cie"] + " " + (c["grade"]["note"] or "")).strip())
    # 12 nov 2026 (Hasek Premier Focus Auto Gold : « ... focus auto gold auto ») : un mot ne revient jamais deux fois
    # 29 nov 2026 : « material » hors de la recherche (eBay exige tous les mots ; la moitie des vendeurs ecrivent « patch ») : le tri
    # le verifie (voir MATIERE dans raisons_refus)
    if c.get("patch"):
        m = [w for w in " ".join(m).split() if w not in ("material", "materials")]
    vus, mots = set(), []
    for w in " ".join(m).split():
        if w not in vus:
            vus.add(w)
            mots.append(w)
    return " ".join(mots)[:100]


# 27 oct 2026 (Mathieu : « pas de faux deals ni de faux prix ») ------------------------------------------------------
# numeros speciaux : 1/99, 99/99, 1/1 se vendent bien plus cher qu'une copie ordinaire -> jamais comparables d'une
# copie ordinaire ; carte abimee, douteuse ou contrefaite -> jamais un deal.
_RE_NUM_SERIE = re.compile(r"(?<![\d/])#?\s*0*(\d{1,4})\s*/\s*0*(\d{1,4})\b|\b0*(\d{1,4})\s+of\s+0*(\d{1,4})\b")
_RE_ABIMEE = re.compile(r"\b(creased?|creases|creasing|damaged?|dings?|dinged|bent|bend|stain(ed|s)?(?! glass)|water damage|poor( condition)?|"
                        r"scratch(ed|es)?|chipped|chipping|surface wear|edge wear|corner wear|soft corners?|"
                        r"miscut|off[- ]?cent(er|re)d?|as[- ]is|writing|written on|torn|tears?|trimmed|altered|fake|replica|"
                        r"counterfeit|filler|low grade|abimee?|pliee?|tachee?|"
                        # 25 nov 2026 (les aubaines manquees, 1er essai : une Hutson Young Guns « READ DESCRIPTION » a 50 $ contre 100 $) :
                        # le vendeur qui renvoie a sa description annonce un defaut
                        r"(read|see|voir|lire) (the |la )?desc(ription)?|flaw(s|ed)?)\b")


_RE_APRES_SAISON = re.compile(r"\s*(upper deck|ud\b|o-?pee|opc\b|sp\b|series|s[12]\b|tim hortons|parkhurst|mvp\b|ice\b|artifacts|"
                              r"black diamond|chronology|synergy|allure|credentials|premier|the cup|trilogy|clear cut|skybox|"
                              r"panini|topps|bowman|prizm|select|mosaic|donruss|hockey|nhl)")


def est_saison(t, debut, fin, a, b):
    """27 oct 2026 (revue) : « 24/25 Upper Deck » est une SAISON, pas un tirage /25 (sinon : faux deal).
    Deux nombres qui se suivent, au debut du titre ou devant une marque / un produit."""
    a, b = int(a), int(b)
    if b != (a + 1) % 100:
        return False
    return debut <= 2 or bool(_RE_APRES_SAISON.match(t[fin:]))


def numero_serie(titre):
    """(numero, tirage) d'une carte numerotee (« 12/99 », « 12 of 99 »), sinon None. Les saisons (2024/25) ne comptent pas."""
    t = norm(titre)
    for m in _RE_NUM_SERIE.finditer(t):
        n, d = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        n, d = int(n), int(d)
        if n >= 1900 or d >= 1900 or n < 1 or d < 1 or n > d or _apres_pop(t, m.start()):
            continue
        if m.group(1) and est_saison(t, m.start(), m.end(), n, d):
            continue
        return n, d
    return None


def serie_speciale(titre):
    """1/99 (premiere), 99/99 (derniere), 1/1 : un numero qui fait monter le prix."""
    ns = numero_serie(titre)
    return bool(ns and (ns[0] == 1 or ns[0] == ns[1]))


def abimee(titre):
    return bool(_RE_ABIMEE.search(norm(titre)))


def mediane_robuste(prix):
    """Mediane sans les prix aberrants (moins du tiers ou plus du triple de la mediane)."""
    p = sorted(x for x in prix if x and x > 0)
    if not p:
        return None, []
    m = statistics.median(p)
    garde = [x for x in p if m / 3 <= x <= m * 3]
    return (round(statistics.median(garde), 2) if garde else round(m, 2)), garde


# -- apprentissage partage -----------------------------------------------------------------------
def _chemin():
    import comptes
    return os.path.join(comptes.DONNEES, "apprentissage_comps.json")


def _lire():
    try:
        with open(_chemin(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d.setdefault("refus", {})
    d.setdefault("bons", {})
    d.setdefault("items", {})
    d.setdefault("oui", {})
    d.setdefault("votants", {})       # 27 oct 2026 : mot -> comptes distincts (empreintes) qui l'ont refuse
    d.setdefault("attente", {})       # annonce refusee par 1 seul compte : en attente d'un 2e avis
    d.setdefault("jour", {})          # votes du jour par compte (plafond)
    return d


VOTES_PAR_JOUR = 30
VOTANTS_MOT = 3                       # un mot devient exclu pour tous apres 3 comptes differents


_JOUEURS = {"t": None}


def _mots_joueurs():
    """Les mots des noms de joueurs connus : jamais appris comme mots d'exclusion."""
    if _JOUEURS["t"] is None:
        try:
            import valeurs
            d = valeurs._charger() or {}
            _JOUEURS["t"] = {m for j in (d.get("joueurs") or {}) for m in norm(j).split()}
        except Exception:
            _JOUEURS["t"] = set()
    return _JOUEURS["t"]


def signature(recherche):
    c = cible(recherche)
    return requete_ebay(c)


def apprendre(recherche, item_id, titre, bonne, votant=None, confiance=True):
    """L'utilisateur dit : cette annonce est (ou n'est pas) la carte cherchee.
    27 oct 2026 (revue) : en ligne, un seul compte ne peut pas fausser les prix de tout le monde : plafond de votes par jour,
    une annonce est ecartee pour tous au 2e compte, un mot au 3e. confiance=True (PC du vendeur, admin) : effet immediat."""
    import hashlib
    sig = signature(recherche)
    mots_q = set(norm(recherche).split())
    mots_t = {m for m in norm(titre).split() if len(m) > 2 and m not in VIDES and not m.isdigit() and m not in mots_q}
    qui = hashlib.sha256(str(votant or "local").encode()).hexdigest()[:10]
    with _verrou:
        d = _lire()
        jour = datetime.now().strftime("%Y-%m-%d")
        d["jour"] = {k: v for k, v in d["jour"].items() if k.startswith(jour)}
        if not confiance and d["jour"].get(jour + qui, 0) >= VOTES_PAR_JOUR:
            return {"ok": True, "plafond": True}
        d["jour"][jour + qui] = d["jour"].get(jour + qui, 0) + 1
        lst = d["items"].setdefault(sig, [])
        cle_att = sig + "|" + str(item_id)
        if not bonne and str(item_id) not in lst:
            att = d["attente"].setdefault(cle_att, [])
            if qui not in att:
                att.append(qui)
            if confiance or len(att) >= 2:
                lst.append(str(item_id))
                d["items"][sig] = lst[-200:]
                d["attente"].pop(cle_att, None)
            if len(d["attente"]) > 2000:
                d["attente"] = dict(list(d["attente"].items())[-1500:])
        elif bonne:
            # 3 nov 2026 (revue de securite) : « c'est la bonne carte » sert a tout le monde (l'annonce passe tous les
            # filtres) : il faut 2 comptes (ou l'admin), et seul l'admin annule un refus vote par d'autres
            att = d.setdefault("attente_oui", {}).setdefault(cle_att, [])
            if qui not in att:
                att.append(qui)
            if confiance or len(att) >= 2:
                if confiance and str(item_id) in lst:
                    lst.remove(str(item_id))
                oui = d["oui"].setdefault(sig, [])
                if str(item_id) not in oui and str(item_id) not in lst:
                    oui.append(str(item_id))
                    d["oui"][sig] = oui[-200:]
                d["attente_oui"].pop(cle_att, None)
            if len(d["attente_oui"]) > 2000:
                d["attente_oui"] = dict(list(d["attente_oui"].items())[-1500:])
        cpt = d["refus"] if not bonne else d["bons"]
        for m in mots_t:
            cpt[m] = cpt.get(m, 0) + 1
            if not bonne:
                v = d["votants"].setdefault(m, [])
                if qui not in v:
                    v.append("*" if confiance else qui)
                    d["votants"][m] = v[-20:]
        tmp = _chemin() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, _chemin())
    return {"ok": True}


def retirer_votant(votant):
    """3 nov 2026 (revue de securite) : le compte supprime : ses votes en attente et son empreinte sortent des listes."""
    import hashlib
    qui = hashlib.sha256(str(votant or "local").encode()).hexdigest()[:10]
    with _verrou:
        d = _lire()
        for cle in ("attente", "attente_oui", "votants"):
            for k, v in list((d.get(cle) or {}).items()):
                if isinstance(v, list) and qui in v:
                    v = [x for x in v if x != qui]
                    if v:
                        d[cle][k] = v
                    else:
                        d[cle].pop(k, None)
        d["jour"] = {k: v for k, v in (d.get("jour") or {}).items() if not k.endswith(qui)}
        tmp = _chemin() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, _chemin())


def appris(recherche=None):
    """(mots d'exclusion appris, annonces refusees pour cette recherche)."""
    d = _lire()
    joueurs = _mots_joueurs()
    def assez(m):                     # anciens mots (avant les votants) : comme avant ; sinon 3 comptes, ou un vote de confiance
        v = d["votants"].get(m)
        return v is None or "*" in v or len(set(v)) >= VOTANTS_MOT
    mots = [m for m, n in d["refus"].items() if n >= 5 and n >= 3 * d["bons"].get(m, 0) and m not in joueurs and assez(m)]
    refuses = set(d["items"].get(signature(recherche), [])) if recherche else set()
    oui = set(d["oui"].get(signature(recherche), [])) if recherche else set()
    return mots, refuses, oui


def filtrer(recherche, annonces, titre_de=lambda a: a.get("titre"), id_de=lambda a: a.get("item_id")):
    """(gardees, ecartees avec raison). Utilise partout : valeur, sante de l'inventaire, prix suggere."""
    c = cible(recherche)
    mots, refuses, oui = appris(recherche)
    gardees, ecartees = [], []
    for a in annonces:
        if str(id_de(a)) in oui:
            gardees.append(a)
            continue
        if str(id_de(a)) in refuses:
            ecartees.append({**a, "raison": "écartée par toi"})
            continue
        r = raisons_refus(c, titre_de(a) or "", mots)
        if r:
            ecartees.append({**a, "raison": r[0]})
        else:
            gardees.append(a)
    return c, gardees, ecartees


# -- a partir du titre d'une de NOS cartes (inventaire, annonce a creer) ---------------------------
SETS_CLES = ["young guns", "future watch", "sp authentic", "the cup", "ultimate collection", "ultimate rookies", "black diamond",
             "artifacts", "mvp", "synergy", "credentials", "trilogy", "chronology", "premier", "allure", "spx", "sp game used",
             "o-pee-chee platinum", "o-pee-chee", "ice", "extended", "series 1", "series 2", "prizm", "optic", "select", "mosaic",
             "chrome", "bowman", "topps", "donruss", "rated rc", "contenders", "national treasures", "immaculate", "finest",
             "heritage", "stadium club", "update", "fleer", "score", "leaf", "panini", "upper deck", "flawless", "spectra",
             "obsidian", "certified", "absolute", "phoenix", "revolution", "hoops", "dynasty", "noir", "luminance", "clear cut",
             "canvas", "exclusives", "high gloss", "outburst", "rookie redemption"]
_SETS_TOK = [(x, re.findall(r"[a-z0-9]+", x)[0]) for x in SETS_CLES]
GENERIQUES = set("""upper deck ud panini topps bowman donruss leaf fleer score o-pee-chee opc series extended young guns future
watch sp authentic cup ultimate collection rookies rookie rc black diamond artifacts mvp synergy credentials trilogy chronology
premier allure spx game used ice prizm optic select mosaic chrome rated contenders national treasures immaculate finest heritage
stadium club update hoops flawless spectra obsidian certified absolute phoenix revolution dynasty noir luminance card cards
auto patch jersey relic numbered parallel base insert sticker hockey nhl nba nfl mlb football basketball baseball sharks rangers
lot short print sp ssp variation retro french canvas exclusives gloss clear cut outburst redemption sealed graded raw psa bgs
sgc cgc gem mint near rookies 1st edition set team prospects prospect draft picks pick stars star legends legend
future signatures materials premium rookie debut signatureclass class""".split())
_JOUEURS_CONNUS = {"t": None}


def _joueurs_connus():
    """Noms complets connus (valeur des joueurs + checklists du catalogue), normalises, les plus longs d'abord."""
    if _JOUEURS_CONNUS["t"] is None:
        noms = set()
        try:
            import valeurs
            noms |= {norm(j) for j in ((valeurs._charger() or {}).get("joueurs") or {})}
        except Exception:
            pass
        try:
            import catalogue
            for p in catalogue.liste():
                try:
                    for c in catalogue.charger(p["id"]).get("cartes") or []:
                        for j in re.split(r"\s*/\s*", str(c.get("joueur") or "")):
                            if j.strip():
                                noms.add(norm(j))
                except Exception:
                    continue
        except Exception:
            pass
        # 31 oct 2026 (checklists O-Pee-Chee, Metal Universe : cartes d'equipe « San Jose Sharks ») : un nom fait seulement de
        # mots d'equipes (ville + surnom) n'est pas un joueur
        if _EQUIPES_MOTS["t"] is None:
            _EQUIPES_MOTS["t"] = _mots_equipes()
        eq = _EQUIPES_MOTS["t"]
        _JOUEURS_CONNUS["t"] = sorted((n for n in noms if len(n.split()) >= 2 and not (eq and set(n.split()) <= eq)), key=len, reverse=True)
    return _JOUEURS_CONNUS["t"]


# noms de famille qui sont aussi des mots de cartes (« Power Play », « Wood », « Price ») : jamais seuls
_FAM_AMBIGUS = set("""power wood price king gold black white brown green young rookie star best hunt march may day long little
bear love page rose stone bell hill park lee case box ford mason miller fox wolf snow frost glass bird hall""".split())
_FAM = {"t": None}


def _noms_famille():
    """{nom de famille : nom complet} des joueurs connus (noms distinctifs seulement)."""
    if _FAM["t"] is None:
        gen = GENERIQUES | VIDES | set(PARALLELES) | set(PRODUITS) | _FAM_AMBIGUS
        if _EQUIPES_MOTS["t"] is None:
            _EQUIPES_MOTS["t"] = _mots_equipes()
        gen |= _EQUIPES_MOTS["t"]
        out = {}
        prenoms = {n.split()[0] for n in _joueurs_connus()}          # « Connor » : prenom de Bedard, nom de Logan O'Connor
        for n in _joueurs_connus():
            f = n.split()[-1]
            if len(f) >= 4 and f.replace("-", "").isalpha() and f not in gen and f not in prenoms:   # 16 nov : Brandsegg-Nygard
                out.setdefault(f, n)
        _FAM["t"] = out
    return _FAM["t"]


_NOMS_N = {"t": None}


def _nom_unique(fam, complet):
    """30 oct 2026 : « Crosby » seul = Sidney Crosby (un seul Crosby connu) ; « Hughes » seul : Jack, Quinn ou Luke -> non."""
    if _NOMS_N["t"] is None:
        from collections import Counter
        _NOMS_N["t"] = Counter(n.split()[-1] for n in _joueurs_connus())
    return _noms_famille().get(fam) == complet and _NOMS_N["t"].get(fam, 0) == 1


_GEN_DEUX = {"s": None}


def _deux_noms(t):
    """« Celebrini / Will Smith » : deux noms separes par « / » (pas « auto/patch », « w/ », ni un /99)."""
    gen = _GEN_DEUX["s"]
    if gen is None:              # 28 oct 2026 (vitesse) : l'ensemble est construit une fois (avant : a chaque titre)
        gen = _GEN_DEUX["s"] = GENERIQUES | VIDES | set(PARALLELES) | set(PRODUITS) | {"auto", "autograph", "patch", "jersey", "relic", "rc", "rookie", "mem"}
    for g, d in re.findall(r"(?<![a-z])([a-z]{3,})\s*/\s*([a-z]{3,})(?![a-z])", t):
        if g not in gen and d not in gen:
            return True
    return False


# 31 oct 2026 : les surnoms d'equipes que les vendeurs ecrivent (« Sens », « Habs ») ne font pas une autre carte
SURNOMS_EQUIPES = set("""sens habs leafs bolts canes pens caps avs hawks isles nucks preds jackets yotes wings knights
oilers flames jets bruins sabres kings ducks sharks stars blues wild devils rangers flyers kraken canucks""".split())


def _mots_equipes():
    try:
        import sports
        out = set(SURNOMS_EQUIPES)
        for d in sports.SPORTS.values():
            for v in d["equipes"].values():
                nom = v[0] if isinstance(v, (list, tuple)) else str(v)
                out |= set(norm(nom).split())
        return out
    except Exception:
        return set()


_EQUIPES_MOTS = {"t": None}


_RE_NOMS = {"rx": None}


_NOMS_MEMO = {}


def _noms_dans(t):
    """Les joueurs connus nommes dans un titre (une seule expression pour tous : rapide)."""
    if _RE_NOMS["rx"] is None:
        noms = _joueurs_connus()
        _RE_NOMS["rx"] = re.compile(r"(?<![a-z0-9])(" + "|".join(re.escape(n) for n in noms) + r")(?![a-z0-9])") if noms else False
        _NOMS_MEMO.clear()
    r = _NOMS_MEMO.get(t)            # 28 oct 2026 (vitesse) : le meme titre revient des centaines de fois (deals, tendances)
    if r is None:
        if len(_NOMS_MEMO) > 60000:
            _NOMS_MEMO.clear()
        r = _NOMS_MEMO[t] = list(_RE_NOMS["rx"].findall(t)) if _RE_NOMS["rx"] else []
    return list(r)


def joueur_du_titre(titre, joueur=None):
    """Le joueur d'un titre : la fiche s'il est connu, sinon un nom connu, sinon les mots qui ne sont ni produit, ni equipe."""
    if joueur:
        return norm(joueur)
    t = norm(titre)
    # le nom connu le plus long du titre (une seule expression pour tous les noms : rapide)
    # 17 nov 2026 (audit : « Dylan Guenther Young Guns Utah Hockey Club » lu « Utah Hockey Club ») : une equipe n'est pas un joueur
    trouves = [n for n in _noms_dans(t) if not re.search(r"\b(?:hockey|club|team)\b", n)]
    if trouves:
        return max(trouves, key=len)
    # 16 nov 2026 (Mathieu : « pourquoi on l'a pas capte » : « Micheal Brandsegg-Nygard », prenom mal ecrit) : un nom de
    # famille connu et unique suffit (le prenom mal ecrit ou absent)
    fam = _noms_famille()
    toks = t.split()
    for i_, m in enumerate(toks):
        n = fam.get(m)
        if n and _nom_unique(m, n):
            # 16 nov 2026 (« Corban Knight » lu comme Spencer Knight) : un AUTRE prenom juste devant le nom de famille = un
            # autre joueur ; un prenom mal ecrit (« Micheal » pour Michael) passe encore (assez semblable)
            p_ = toks[i_ - 1] if i_ else ""
            if _EQUIPES_MOTS["t"] is None:
                _EQUIPES_MOTS["t"] = _mots_equipes()
            pas_prenom = GENERIQUES | VIDES | set(PARALLELES) | set(PRODUITS) | _MOTS_CARTE | _EQUIPES_MOTS["t"] | REMPLISSAGE | MARQUES
            if p_.isalpha() and len(p_) >= 3 and p_ not in pas_prenom:
                import difflib
                pr = n.split()[0]
                if p_ != pr and difflib.SequenceMatcher(None, p_, pr).ratio() < 0.7:
                    continue
            return n
    if _EQUIPES_MOTS["t"] is None:
        _EQUIPES_MOTS["t"] = _mots_equipes()
    gen = GENERIQUES | VIDES | _EQUIPES_MOTS["t"] | set(PARALLELES) | _MOTS_CARTE | {"rpa", "pick", "you", "list", "choose"}
    reste = re.sub(r"#\s*\S+|/\s*\d+|\b\d[\d\-./]*\b", " ", t).split()
    # 16 nov 2026 (Mathieu : « Finite » pris pour le joueur dans « SPX Finite Rookies Sampo Ranta ») : les suites de mots
    # qui ne sont ni produit ni equipe ; un prenom + nom (2-3 mots) passe avant un mot seul (souvent un nom d'insert)
    suites, out = [], []
    for m in reste:
        if m in gen or len(m) < 2 or not m.isalpha():
            if out:
                suites.append(out)
                out = []
            continue
        out.append(m)
    if out:
        suites.append(out)
    if not suites:
        return ""
    # un prenom connu en tete (« Super Scripts Liam Foudy » -> Liam Foudy) ; sinon la DERNIERE suite de 2-3 mots (l'insert
    # vient avant le joueur : « Finite Rookies Sampo Ranta ») ; sinon la premiere suite
    if _PRENOMS["t"] is None:
        _PRENOMS["t"] = {n.split()[0] for n in _joueurs_connus() if " " in n}
    coupes = []
    for x in suites:                               # « super scripts liam foudy » -> « super scripts » + « liam foudy »
        k = next((i for i, w in enumerate(x) if i > 0 and w in _PRENOMS["t"] and i < len(x) - 1), None)
        coupes += [x[:k], x[k:]] if k else [x]
    suites = coupes
    cand = [x for x in suites if 2 <= len(x) <= 3]
    s = next((x for x in cand if x[0] in _PRENOMS["t"]), None) or (cand[-1] if cand else suites[0])
    return " ".join(s[:3])


_PRENOMS = {"t": None}


# 26 oct 2026 (Mathieu : « pas du tout les memes cartes » : une National Hockey Card Day comparee a des Tim Hortons,
# une Metal Universe a des Copperheads et des Young Guns) : une annonce n'a comme comparables que les cartes du MEME
# produit / insert. On lit les mots qui disent QUELLE carte c'est (produit, insert, sous-ensemble) ; un comparable
# doit les avoir, et ne pas en avoir d'autres. Les marques (Upper Deck, Panini...) peuvent manquer d'un cote.
MARQUES = {"upper", "deck", "panini", "topps", "leaf", "fleer", "skybox", "donruss", "bowman", "score", "pinnacle", "pacific"}
REMPLISSAGE = set("""rc card cards prospect prospects nm mt nmmt gem invest investment hot fire rare look wow pc pr stash
nice great sharp clean centered condition pack fresh pulled ready pristine perfect beauty beautiful bonus
nhl hockey ungraded raw slab slabbed toploader top loader sleeve mint new shipping free ships ship fast read
description see photos pic pics picture pictures front back from of the and with for in on to by or a an vs
season year years rookie edition version rookies sports trading card's limited official licensed team lot
qty quantity single singles box goat future star stars legend legends superstar phenom young superb wild""".split())
REMPLISSAGE -= {"young"}
_MOTS_CARTE = {"auto", "patch", "jersey", "relic", "game", "used", "worn", "swatch", "rpa", "memorabilia", "gu", "fabric",
               "material", "materials", "stick", "numbered", "serial", "graded", "parallel", "base", "sp", "ssp", "short",
               "print", "variation", "insert", "on", "sticker"}


# 31 oct 2026 (Mathieu : « impossible, pas de comp » : Eichel YG BGS 9.5 « (TomBon) », Kaprizov YG PSA 10 « (MicMas) ») :
# le code du consignataire entre parentheses n'est pas la carte ; il entrait dans la recherche -> zero vente trouvee
_RE_CODE_VENDEUR = re.compile(r"\(\s*(?:[A-Z][a-z]+[A-Z][A-Za-z]*|[A-Z]{2,5}\d{0,3}|[A-Za-z]{2,4}\d{2,6})\s*\)")


def sans_code_vendeur(titre):
    return _RE_CODE_VENDEUR.sub(" ", str(titre or ""))


def identite(titre, joueur=""):
    """Les mots qui disent QUELLE carte c'est (produit, insert, sous-ensemble) -> (mots, marques)."""
    t = norm(sans_code_vendeur(titre))
    t = _sans_grade(t)
    t = _RE_SERIE.sub(" ", t)
    t = _RE_NUM.sub(" ", t)
    t = _RE_ANNEE.sub(" ", t)
    t = re.sub(r"(?<![a-z0-9])[a-z]{1,6}-?\d{1,4}[a-z]?(?![a-z0-9])", " ", t)     # numeros de carte sans # (NHCD-6, FW-12)
    # 30 oct 2026 (Mathieu : « je vois pas de prix suggere ») : les codes de carte en lettres (#BYA-DA, SS-AM) ne sont presque
    # jamais dans les titres des ventes : ils ne servent pas a dire quelle carte c'est (sinon aucune vente n'est gardee)
    t = re.sub(r"(?<![a-z0-9])[a-z]{2,4}-[a-z]{1,3}(?![a-z0-9])", " ", t)
    # 7 nov 2026 (Mathieu : « de comment no comp ? ce sont les memes cartes », McAvoy 4 Nations Net Cord /35) : un code qui
    # commence par un chiffre (#4NN-MC) et les facons d'ecrire « 4 Nations Face-Off » (Four Nations, Face Off, Faceoff)
    t = re.sub(r"(?<![a-z0-9])\d{1,2}[a-z]{1,4}-[a-z0-9]{1,4}(?![a-z0-9])", " ", t)
    t = re.sub(r"\bfour[\s-]+nations\b", "4 nations", t)
    t = re.sub(r"\bface[\s-]?off\b", " ", t)
    t = re.sub(r"\bseries\s*(one|two|1|2|i{1,2})?\b", " ", t)        # 30 oct 2026 : « Series 2 » = le produit, pas une autre carte
    t = _RE_INSCR.sub(" ", t)                      # 7 nov 2026 : l'inscription se compare a part (decoder « inscr »)
    for x in EQUIPES_COULEUR:
        t = t.replace(x, " ")
    if _EQUIPES_MOTS["t"] is None:
        _EQUIPES_MOTS["t"] = _mots_equipes()
    t = re.sub(r"\bpatch[\s-]+taculars?\b|\bpatchtacular\b", "patchtaculars", t)        # 31 oct 2026 : 3 facons de l'ecrire
    mots = [w.replace("-", "") if re.fullmatch(r"[a-z]{3,}-[a-z]{3,}", w.strip("-'")) else w for w in re.findall(r"[a-z][a-z'\-]*", t)]
    if len(str(titre or "")) >= 76 and mots:
        mots = mots[:-1]                               # titre eBay coupe a 80 caracteres : dernier mot peut-etre tronque
    jm = set(norm(joueur).split())
    par = set(" ".join(PARALLELES).split())
    out, marques = set(), set()
    for w in mots:
        w = w.strip("-'")
        if len(w) < 3 or w in jm or w in VIDES or w in REMPLISSAGE or w in _MOTS_CARTE or w in par or w in _EQUIPES_MOTS["t"]:
            continue
        if w in DESCRIPTIFS:
            continue
        (marques if w in MARQUES else out).add(w)
    return out, marques


# 4 nov 2026 : les mots d'insert qui ne manquent jamais dans une vente de la meme carte
# 17 dec 2026 (Mathieu : une Stutzle « Young Guns Tribute #T-81 » PSA 10 montree en deal a 137 $, la mediane de 4 ventes de sa
# Young Guns #482 de base) : une reedition ou un hommage n'est jamais la carte d'origine, ni l'inverse
MOTS_FORTS = {"draft", "beam", "tribute", "retrospective", "reprint", "renewed"}          # « Beam Team » : un insert, pas la carte de base (4 nov 2026, Jordan Stadium Club)

# 30 oct 2026 : les mots qui, apres le nom du set, font une AUTRE carte (Young Guns Renewed, Retro...) ; un mot descriptif
# (« Horizontal ») ne l'est pas : les vendeurs l'ecrivent rarement (Premier Horizontal Rookie Auto Patch = Premier RPA)
SUITES_SET = {"renewed", "retro", "throwback", "flashback", "rewind", "remastered", "reimagined", "outburst", "achievements"}
# mots du titre qui decrivent la carte sans en faire une autre (jamais exiges dans les ventes)
DESCRIPTIFS = {"horizontal", "vertical", "landscape", "portrait", "acetate", "jumbo", "oversized", "short", "print"}


# 13 nov 2026 (Mathieu : Savage titre « 2025-26 Upper Deck PREMIER Premium Patch Logan Cooley #BDB-CO /49 » ; la carte est une
# BLACK DIAMOND Premium Relic (ventes 22 a 38 $), mise max 72 $ : « je sais pas s'ils font expres, on doit contrer ca ») : le
# CODE de la carte (#BDB-CO) dit son produit. On apprend de nos ventes quel produit va avec chaque prefixe de code (BDB ->
# black diamond) ; un titre qui nomme un AUTRE produit est corrige avant d'etre juge.
PRODUITS_CODE = ["the cup", "ultimate collection", "black diamond", "sp authentic", "sp game used", "artifacts", "synergy",
                 "credentials", "trilogy", "chronology", "premier", "allure", "spx", "o-pee-chee platinum", "ice", "mvp",
                 "clear cut", "metal universe", "stature", "engrained", "parkhurst", "exquisite", "flagship"]
_RE_CODE = re.compile(r"#?\b([A-Za-z]{2,5})-([A-Za-z0-9]{1,5})\b")
_CODES = {"mt": None, "t": {}}


def _chemin_codes():
    import comptes
    import os
    return os.path.join(comptes.DONNEES, "codes_produits.json")


def codes_produits():
    import json
    import os
    try:
        p = _chemin_codes()
        mt = os.path.getmtime(p)
    except Exception:
        return _CODES["t"]
    if _CODES["mt"] != mt:
        try:
            with open(p, encoding="utf-8") as f:
                _CODES["t"] = (json.load(f) or {}).get("codes") or {}
        except (OSError, ValueError):
            _CODES["t"] = {}
        _CODES["mt"] = mt
    return _CODES["t"]


def produits_du_titre(titre):
    t = norm(titre or "")
    return [p for p in PRODUITS_CODE if _a_mot(t, p) and not any(p != q and p in q and _a_mot(t, q) for q in PRODUITS_CODE)]


def prefixe_code(titre):
    for m in _RE_CODE.finditer(str(titre or "")):
        pre = m.group(1).upper()
        if pre not in ("RC", "SP", "SSP", "PSA", "BGS", "SGC", "CGC", "UD", "OPC", "YG", "FW", "AU", "GU", "HOF", "NHL"):
            return pre
    return None


def apprendre_codes(titres, n_min=5, part_min=0.8):
    """[titres de ventes] -> {prefixe: {produit, n, part}} : le produit qui va avec chaque prefixe de code."""
    cpt = {}
    for t in titres:
        pre = prefixe_code(t)
        if not pre:
            continue
        ps = produits_du_titre(t)
        if len(ps) != 1:
            continue
        d = cpt.setdefault(pre, {})
        d[ps[0]] = d.get(ps[0], 0) + 1
    out = {}
    for pre, d in cpt.items():
        n = sum(d.values())
        p, k = max(d.items(), key=lambda kv: kv[1])
        if n >= n_min and k / n >= part_min:
            out[pre] = {"produit": p, "n": n, "part": round(k / n, 3)}
    return out


def corriger_produit(titre, table=None):
    """-> (titre corrige, note ou None). Le code dit « black diamond », le titre dit « premier » : le titre est corrige."""
    pre = prefixe_code(titre)
    if not pre:
        return titre, None
    e = (table if table is not None else codes_produits()).get(pre)
    if not e:
        return titre, None
    bon = e["produit"]
    ps = produits_du_titre(titre)
    if not ps or bon in ps:
        return titre, None
    faux = ps[0]
    t2 = re.sub(r"(?i)\b" + re.escape(faux).replace("\\ ", "\\s+") + r"\b", bon, str(titre), count=1)
    return (t2, f"{faux} -> {bon} (code #{pre})") if t2 != titre else (titre, None)


# 23 nov 2026 (Mathieu, O-Pee-Chee Platinum #BA-AK lue « Autographs » : « c'est une blue rainbow. Sert-toi du code BA ») : le
# code dit parfois le PARALLELE quand la carte ne l'ecrit pas. Table apprise de nos ventes par produit et par saison
# (outils/apprendre_codes_variantes.py -> codes_variantes.json) : BA = Blue Rainbow, RA = Red Rainbow en 2025-26 seulement.
_VAR = {"t": None}
_GENERIQUES = {"auto", "autos", "autograph", "autographs", "autographed", "base", "rookie", "rookies", "signature", "signatures",
               "parallel", "insert"}
_COULEURS = set("blue red gold green orange purple violet black emerald silver pink yellow teal white bronze copper".split())


def codes_variantes():
    if _VAR["t"] is None:
        import json
        import os
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "codes_variantes.json"), encoding="utf-8") as f:
                _VAR["t"] = {(c["produit"], c["prefixe"]): c for c in (json.load(f) or {}).get("codes") or []}
        except (OSError, ValueError, KeyError):
            _VAR["t"] = {}
    return _VAR["t"]


def variante_du_code(produit, numero, saison):
    """(« O-Pee-Chee Platinum », « BA-AK », « 2023-24 ») -> « Blue Rainbow », ou None si le code ne dit rien de sur."""
    m = re.match(r"\s*#?([A-Za-z]{2,5})-[A-Za-z0-9]{1,5}\s*$", str(numero or ""))
    if not m:
        return None
    ps = produits_du_titre(produit)
    if len(ps) != 1:
        return None
    e = codes_variantes().get((ps[0], m.group(1).upper()))
    an = re.search(r"(20\d\d)", str(saison or ""))
    if not e or not an:
        return None
    return e["variante"] if any(k.startswith(an.group(1)) for k in e.get("saisons") or {}) else None


def completer_par_code(champs, a_verifier=None):
    """La fiche lue sur la photo -> (fiche, a_verifier) : le parallele que le code donne. Un parallele vide ou generique
    (« Autographs ») est remplace ; une AUTRE couleur lue sur la carte n'est jamais ecrasee : le champ passe a verifier."""
    ch, av = dict(champs or {}), list(a_verifier or [])
    var = variante_du_code(" ".join(str(ch.get(k) or "") for k in ("marque", "set_nom")), ch.get("numero"), ch.get("annee"))
    if not var:
        return ch, av
    mots = re.findall(r"[a-z]+", norm(ch.get("parallele") or ""))
    if all(w in mots for w in var.lower().split()):
        return ch, av
    if all(w in _GENERIQUES for w in mots):
        if any(w.startswith("auto") or w.startswith("signature") for w in mots):
            ch["auto"] = True
        ch["parallele"] = var
        return ch, [x for x in av if x != "parallele"]
    if "parallele" not in av:                        # la carte dit autre chose (une autre couleur, un insert) : on le montre
        av.append("parallele")
    return ch, av


_CIB = {"le": 0.0, "d": {}}


def cible_titre(titre, joueur=None):
    """13 nov 2026 (vitesse : ~1 ms par titre, et le meme titre est relu des centaines de fois par tour : chasseur, Radar,
    fiches) : le resultat garde 10 minutes (les noms connus et les produits appris se mettent a jour plus lentement) ;
    chaque appel recoit sa propre copie (listes et ensembles copies)."""
    import time as _t
    maint = _t.time()
    if maint - _CIB["le"] > 600 or len(_CIB["d"]) > 8000:     # 14 nov 2026 : ~2,7 Ko par titre -> 22 Mo au plus
        _CIB["d"] = {}
        _CIB["le"] = maint
    k = (titre, joueur)
    r = _CIB["d"].get(k)
    if r is None:
        r = _CIB["d"][k] = _cible_titre(titre, joueur)
    return {x: (v.copy() if isinstance(v, (list, set, dict)) else v) for x, v in r.items()}


def _cible_titre(titre, joueur=None):
    """Notre carte (son titre) -> ce que les comparables doivent avoir."""
    titre, _corr = corriger_produit(titre)
    c = cible(titre)
    t = c["texte"]
    j = joueur_du_titre(titre, joueur)
    sets = []
    mots_t = set(_RE_TOK.findall(t))                      # 13 nov 2026 (vitesse) : le 1er mot d'abord
    for s_, m0 in _SETS_TOK:
        if m0 in mots_t and _a_mot(t, s_) and not any(s_ in x for x in sets) and s_ not in ("upper deck", "panini", "topps", "series 1", "series 2", "extended"):
            sets.append(s_)
        if len(sets) >= 2:
            break
    c["joueur"] = j
    # 31 oct 2026 (Mathieu : « pourquoi aucune valeur ? y'a 4-5 last sold » : Demidov / Fowler Dual Rookie Patch-Taculars /25) :
    # une carte a deux joueurs (ou plus). Avant, le 2e joueur faisait refuser TOUTES ses propres ventes (« autre joueur »).
    # Maintenant : le nom de famille de chaque joueur est exige dans la vente, et aucun ne compte comme « autre joueur »
    jm_ = set(j.split())
    autres_j = []
    for n in _noms_dans(t):
        if n.split()[-1] not in jm_ and n not in autres_j and n.split()[-1] not in {a.split()[-1] for a in autres_j}:
            autres_j.append(n)
    if not autres_j and "/" in re.sub(r"/\s*\d+", " ", t):              # « Demidov / Fowler » : le nom apres la barre
        fam = _noms_famille()
        for seg in re.split(r"\s*/\s*", re.sub(r"/\s*\d+", " ", t))[1:]:
            w = next((x for x in seg.split() if x in fam and x not in jm_), None)
            if w:
                autres_j.append(fam[w])
    c["autres_joueurs"] = autres_j[:3]
    c["ident"], c["marques"] = identite(titre, " ".join([j] + c["autres_joueurs"]))
    # 30 oct 2026 (Mathieu : « impossible qu'il n'y ait pas de comp » : Crosby Young Guns RENEWED) : le mot qui suit le set
    # (Renewed, Retro, Throwback...) fait partie de la carte : dans la recherche eBay ET obligatoire dans les ventes ;
    # sinon eBay renvoie surtout la vraie Young Guns 2005-06 et les Renewed se perdent
    suite = []
    for s_ in sets:
        m_ = re.search(r"\b" + re.escape(s_) + r"\s+([a-z]{4,})\b", t)
        if m_ and m_.group(1) in SUITES_SET and m_.group(1) in c["ident"] and m_.group(1) not in suite:
            suite.append(m_.group(1))
    c["mots"] = [m for m in (j.split() + [a.split()[-1] for a in c["autres_joueurs"]] + " ".join(sets).split() + suite) if m not in VIDES]
    # 31 oct 2026 (Mathieu : « valide les comps de toutes les cartes de Savage et Remi, on capte rien ») : un produit qu'on ne
    # connait pas par son nom (Tim Hortons NHL Signatures, SP Rookie Authentics, Debut Ticket Access...) donnait une recherche
    # « brady tkachuk auto » : eBay renvoyait les 200 dernieres autos de Tkachuk (The Cup, SPA...) et la bonne carte se
    # perdait -> « valeur a verifier ». Maintenant : sans set connu, les 2 premiers mots qui disent QUELLE carte c'est
    # entrent dans la recherche (pas dans les mots obligatoires : le tri garde sa tolerance d'un tiers)
    c["q_plus"] = []
    # 31 oct 2026 (Mathieu : « un auto-learn pour les cartes non reconnues ») : d'abord les noms de produits et d'inserts
    # appris tout seuls (catalogue, calendrier des sorties, annonces du chasseur : voir produits_appris.py)
    try:
        import produits_appris
        deja = set(c["mots"]) | set(j.split())
        for ph in produits_appris.dans(norm(sans_code_vendeur(titre)), exclure=deja):
            for w in ph.split():
                if w not in deja and w not in c["q_plus"] and w not in VIDES and len(c["q_plus"]) < 2:
                    c["q_plus"].append(w)
    except Exception:
        pass
    # sans nom appris : les mots du titre, SEULEMENT quand le produit est inconnu (un set connu suffit a la recherche :
    # un mot de plus pris au hasard du titre peut vider la recherche)
    if not c["q_plus"] and c["ident"] and not sets:
        ordre = norm(sans_code_vendeur(titre)).split()
        bons = [w for w in c["ident"] if w.isalpha() and len(w) >= 3 and w not in GENERIQUES and w not in c["mots"] and w in ordre]
        bons.sort(key=lambda w: ordre.index(w))
        c["q_plus"] = bons[:2]
    return c


def filtrer_carte(titre, annonces, joueur=None, exclure_id=None):
    """Comparables d'une de nos cartes : (cible, gardees, ecartees)."""
    c = cible_titre(titre, joueur)
    mots, _refuses, _oui = appris(None)
    gardees, ecartees = [], []
    for a in annonces:
        if exclure_id and str(a.get("item_id")) == str(exclure_id):
            continue
        r = raisons_refus(c, a.get("titre") or "", mots)
        (ecartees if r else gardees).append({**a, "raison": r[0]} if r else a)
    return c, gardees, ecartees


# 20 nov 2026 (revue du code) : une 1re version de est_carte (24 oct) et de _RE_CARTE etait ici ; la version du 18 nov (plus bas)
# la remplacait deja partout (meme nom, definie apres) : retiree pour qu'il n'y ait qu'une seule regle.


# 18 nov 2026 (Mathieu : « j'ai achete un cadre photo signe de Shayne Corson : ce n'est pas une carte ; eBay sert a acheter
# plusieurs choses ; importer seulement ce qui a trait aux cartes ») : un achat eBay est-il une CARTE ?
_RE_PAS_CARTE = re.compile(
    r"\b(?:framed|frame|cadre|encadr|photo(?:graph)?s?\b(?! ?variation)|8 ?x ?10|11 ?x ?14|16 ?x ?20|poster|print|lithograph|canvas print"
    r"|puck|rondelle|helmet|casque|stick|baton|jersey(?! ?(?:card|relic|patch|swatch|auto|#|/))|chandail|t-?shirt|hoodie|hat|cap|tuque"
    r"|bobblehead|figure|figurine|funko|mini helmet|plaque|ticket stub|billet|program|magazine|book|livre|dvd|video game"
    r"|toploaders?|top loaders?|sleeves?|penny sleeves|binder|cartable|storage box|card saver|one ?touch|magnetic holder|display case"
    r"|team bag|semi rigid|shipping supplies|bubble mailer)\b", re.I)
_RE_CARTE = re.compile(
    r"\b(?:card|cards|carte|rc|rookie|young guns|psa|bgs|sgc|cgc|beckett|auto|autograph|patch|relic|refractor|prizm|parallel"
    r"|upper deck|ud|o-pee-chee|opc|topps|panini|bowman|donruss|fleer|skybox|parkhurst|tim hortons|sp authentic|the cup"
    r"|future watch|canvas|exclusives|numbered|insert|base set|hobby box|blaster|break"
    r"|sp game used|spgu|game used|materials|artifacts|ice|mvp|black diamond|trilogy|premier|ultimate collection|chronology|synergy"
    r"|allure|credentials|stature|metal universe|select|chrome|optic|mosaic|national treasures|flawless|immaculate|leaf|score"
    r"|pinnacle|pacific|stadium club|spx|engrained|in the game|itg|stickers?|rpa|ssp)\b|#\s?\d|/\s?\d{1,4}\b", re.I)


# 20 nov 2026 (Mathieu : « faut pas importer des tables de cuisine et des chaudrons dans leurs cartes ») : ce qui entre TOUT SEUL
# dans l'inventaire de cartes : une carte a l'unite. Pas un objet signe, pas des fournitures, pas une boite scellee, un paquet,
# une caisse ni une place de break (ceux-la restent dans « Achetees », la personne decide).
_RE_SCELLE = re.compile(r"\b(?:hobby box|retail box|blaster|mega box|hanger|fat pack|value pack|sealed|scell[ée]e?|factory set|case break|"
                        r"break spot|random team|pick your team|pyt|spot|\bpacks?\b|boxes|box lot|tin|bundle|case)\b", re.I)


def est_carte_seule(titre):
    t = str(titre or "")
    return est_carte(t) and not _RE_SCELLE.search(t)


def est_carte(titre):
    """True si le titre d'un achat parle d'une carte (ou d'un produit de cartes : boite, break). Un objet signe (cadre, photo,
    rondelle, chandail) ou des fournitures (toploaders, sleeves) : False."""
    t = str(titre or "")
    if _RE_PAS_CARTE.search(t) and not re.search(r"\b(?:card|cards|carte)\b", t, re.I):
        return False
    if _RE_CARTE.search(t):
        return True
    n = " " + norm(t) + " "                      # un produit de cartes connu (SP Game Used, Artifacts, Select, Chrome...)
    return any(" " + p + " " in n for p in PRODUITS if len(p) >= 3) or bool(set(n.split()) & MARQUES)
