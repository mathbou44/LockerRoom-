"""
SLABCOACH - le comparateur de prix des boites de hockey (1er dec 2026).

Mathieu : « offrir tout ce que [le concurrent] offre, mais en beaucoup mieux, et plus encore » ; « Pro ». Le prix d'une boite
hobby de hockey dans les magasins canadiens, le meilleur d'abord, avec le stock et le lien ; et ce qu'ils n'ont pas : si la boite
vaut la peine (le verdict « ouvrir ou garder scellee » de la section Breaks, deja la).

1. Les magasins : des boutiques canadiennes sur Shopify, qui publient leur recherche en JSON (/search/suggest.json : titre, prix,
   en stock, lien). Une recherche par produit du catalogue et par magasin, 2 fois par jour, une a la fois (une seconde entre
   deux appels) : rien de plus qu'un client qui cherche la boite sur leur site.
2. Le bon produit : la saison (2025-26), les mots du set (Series 1, SP Authentic...), une BOITE HOBBY (pas un case, un pack,
   une blaster, une tin ni une place de break). Le set le plus precis gagne (O-Pee-Chee Platinum n'est pas O-Pee-Chee).
3. Les prix des magasins (pas d'eBay) : la licence eBay ne s'applique pas ; reserve au Pro (Mathieu, 11 h 13). Un prix a moins de
   la moitie ou a plus du double de la mediane des magasins est ecarte (une erreur de fiche, un pack vendu seul).
"""
import json
import os
import re
import statistics
import threading
import time
import unicodedata
import urllib.parse
import urllib.request

import reseau

FRAICHEUR_S = 12 * 3600
# 1er dec 2026 (Mathieu, 12 h 48 : « encore juste 2 magasins ? ») : la passe de 12 h 12 avait l'ANCIENNE recherche et 8 magasins ; la
# suivante n'arrivait qu'aux 12 h. Une nouvelle version de la recherche ou de la liste des magasins relance une passe tout de suite.
VERSION = 2
PAUSE_S = 0.6
UA = "SlabCoach/1.0 (+https://slabcoach.com) prix des boites"

# des boutiques canadiennes (prix en $ CA) qui vendent les boites de hockey ; a completer
MAGASINS = [
    {"id": "gamebreakers", "nom": "Gamebreakers", "site": "https://gamebreakers.ca"},
    {"id": "hpw", "nom": "HPW Cards", "site": "https://hpwcards.com"},
    {"id": "cardboardmemories", "nom": "Cardboard Memories", "site": "https://www.cardboardmemories.ca"},
    {"id": "remi", "nom": "Rémi Card Trader", "site": "https://remicardtrader.ca"},
    {"id": "lapioche", "nom": "La Pioche", "site": "https://boutiquelapioche.com"},
    {"id": "shopville", "nom": "Shopville", "site": "https://myshopville.com"},
    {"id": "acgames", "nom": "AC Games", "site": "https://acgamesonline.com"},
    {"id": "wizardtower", "nom": "Wizard's Tower", "site": "https://store.wizardtower.com"},
    # 1er dec 2026 (Mathieu : « juste deux prix ? il y a probablement 20 boutiques ») : verifies (leur recherche repond en JSON)
    {"id": "miraj", "nom": "Miraj Trading", "site": "https://www.mirajtrading.com"},
    {"id": "401games", "nom": "401 Games", "site": "https://store.401games.ca"},
    {"id": "eastridge", "nom": "Eastridge Sports Cards", "site": "https://www.ersportscards.ca"},
    {"id": "wests", "nom": "West's Sports Cards", "site": "https://westssportscards.com"},
]

_ETAT = {"en_cours": False}
_MEM = {"t": 0.0, "d": None}
_verrou = threading.Lock()


def _chemin():
    import comptes
    return os.path.join(comptes.DONNEES, "boites_prix.json")


def lire():
    if _MEM["d"] is not None and time.time() - _MEM["t"] < 60:
        return _MEM["d"]
    try:
        with open(_chemin(), encoding="utf-8") as f:
            d = json.load(f) or {}
    except (OSError, ValueError):
        d = {}
    _MEM.update(t=time.time(), d=d)
    return d


def _ecrire(d):
    p = _chemin()
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(p + ".tmp", p)
    _MEM.update(t=time.time(), d=d)


# -- 2. le bon produit --------------------------------------------------------------------------------------------------------
_NOMBRES = {"one": "1", "two": "2", "three": "3", "i": "1", "ii": "2"}
_SYN_RE = [(re.compile(r"\bo\s*-?\s*pee\s*-?\s*chee\b"), "opeechee"), (re.compile(r"\bopc\b"), "opeechee"), (re.compile(r"\bsp\s*x\b"), "spx")]
_VIDES = {"upper", "deck", "ud", "skybox", "hockey", "nhl", "the"}
_PAS_UNE_BOITE = {"case", "cases", "pack", "packs", "blaster", "retail", "mega", "hanger", "jumbo", "tin", "tins", "fat", "value",
                  "break", "breaks", "spot", "spots", "inner", "master", "single", "singles", "set", "lot", "random", "team",
                  "personal", "pick", "your", "pyt", "rip", "holiday", "gravity", "feed", "display"}


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    for r_, b in _SYN_RE:
        s = r_.sub(b, s)
    s = re.sub(r"[^a-z0-9/]+", " ", s)
    return " ".join(_NOMBRES.get(m, m) for m in s.split())


def saison(s):
    """« 2025-26 », « 2025-2026 », « 25-26 » -> « 2025-26 » ; None."""
    m = re.search(r"\b(?:20)?(\d{2})\s*[-/]\s*(?:20)?(\d{2})\b", str(s or ""))
    if not m:
        return None
    a, b = int(m.group(1)), int(m.group(2))
    return f"20{a:02d}-{b:02d}" if b == (a + 1) % 100 else None


def mots_set(nom):
    """Les mots qui distinguent un set (sans la saison ni « Upper Deck »)."""
    n = re.sub(r"\b(?:20)?\d{2}\s*[-/]\s*(?:20)?\d{2}\b", " ", str(nom or ""))
    return [m for m in _norm(n).split() if m not in _VIDES]


def est_boite_hobby(titre):
    m = set(_norm(titre).split())
    return "hobby" in m and not (m & _PAS_UNE_BOITE)


def produit_de(titre, catalogue):
    """Le produit du catalogue (son id) qu'est ce titre de magasin, ou None. catalogue : [{id, nom, saison}]."""
    if not est_boite_hobby(titre):
        return None
    s = saison(titre)
    mt = set(_norm(re.sub(r"\b(?:20)?\d{2}\s*[-/]\s*(?:20)?\d{2}\b", " ", titre)).split())
    meil, n_meil = None, 0
    for p in catalogue:
        if s and saison(p.get("saison") or p.get("nom")) != s:
            continue
        ms = mots_set(p.get("nom"))
        if ms and all(m in mt for m in ms) and len(ms) > n_meil:
            meil, n_meil = p["id"], len(ms)
    return meil


# -- 1. les magasins -----------------------------------------------------------------------------------------------------------
def _get(url):
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": UA})
    try:
        with reseau.ouvrir(req, timeout=15) as r:
            return json.loads(r.read() or b"null")
    except Exception:
        return None


def _prix(x):
    try:
        v = float(str(x).replace(",", "."))
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def chercher(magasin, q):
    """Les produits que la recherche du magasin rend pour q : [{titre, prix, dispo, url}]."""
    u = magasin["site"] + "/search/suggest.json?" + urllib.parse.urlencode(
        {"q": q, "resources[type]": "product", "resources[limit]": 10, "resources[options][fields]": "title",
         "resources[options][unavailable_products]": "last"})
    d = _get(u)
    l = (((d or {}).get("resources") or {}).get("results") or {}).get("products") or []
    out = []
    for x in l:
        if not isinstance(x, dict):
            continue
        pmin, pmax = _prix(x.get("price_min") or x.get("price")), _prix(x.get("price_max") or x.get("price"))
        if pmin and pmax and abs(pmax - pmin) > 0.01:
            # plusieurs formats (pack, boite, case) dans une meme fiche : la variante « boite », lue dans la fiche du produit
            pmin = _prix_variante_boite(magasin, x.get("handle"))
            if not pmin:
                continue
        href = str(x.get("url") or "").split("?")[0]
        out.append({"titre": str(x.get("title") or "")[:160], "prix": round(pmin or pmax or 0, 2), "dispo": bool(x.get("available")),
                    "url": magasin["site"] + href if href.startswith("/") else href})
    return [o for o in out if o["prix"] and o["url"].startswith(magasin["site"])]


def _prix_variante_boite(magasin, handle):
    if not handle or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,200}", str(handle)):
        return None
    d = _get(magasin["site"] + "/products/" + handle + ".json")
    for v in (((d or {}).get("product") or {}).get("variants") or []):
        t = _norm(v.get("title"))
        if re.search(r"\b(box|boite)\b", t) and "case" not in t and "pack" not in t:
            return _prix(v.get("price"))
    return None


def rafraichir(catalogue=None, magasins=None, pause=PAUSE_S):
    """Une passe : chaque produit hobby du catalogue, chaque magasin. -> {pid: [offres]}."""
    if _ETAT["en_cours"]:
        return None
    _ETAT["en_cours"] = True
    try:
        if catalogue is None:
            import catalogue as _c
            catalogue = [{"id": p["id"], "nom": p.get("nom"), "saison": p.get("saison")} for p in _c.liste()]
        par = {}
        for m in (magasins or MAGASINS):
            vus = set()
            for p in catalogue:
                # 1er dec 2026 : la recherche des boutiques classe par pertinence et ne rend que 10 produits : « 2025-26 tableau
                # hobby » ramenait Series 2, Extended… et pas Tableau. Les mots du set SEULS (« tableau ») la trouvent en tete ;
                # une 2e recherche avec la saison departage les sets communs (« series 1 »).
                ms_, sa_ = mots_set(p.get("nom")), saison(p.get("saison") or p.get("nom")) or ""
                if not ms_:
                    continue
                for q in dict.fromkeys([" ".join(ms_ + ["hockey"]), (sa_ + " " + " ".join(ms_)).strip()]):
                    for o in chercher(m, q):
                        if o["url"] in vus:
                            continue
                        pid = produit_de(o["titre"], catalogue)
                        if not pid:
                            continue
                        vus.add(o["url"])
                        par.setdefault(pid, []).append({**o, "magasin": m["id"], "magasin_nom": m["nom"]})
                    if pause:
                        time.sleep(pause)
        out = {pid: _nettoyer(l) for pid, l in par.items()}
        # 1er dec 2026 (Mathieu : « savoir le trending des prix des boites ») : chaque jour, le meilleur prix en stock et la
        # mediane des magasins, gardes 400 jours : la tendance se lit ensuite (30 et 90 jours), sans aucun prix d'eBay
        ancien = lire()
        hist = dict(ancien.get("historique") or {})
        jour = time.strftime("%Y-%m-%d")
        for pid, l in out.items():
            if not l:
                continue
            dispo = [o["prix"] for o in l if o["dispo"]]
            h = [x for x in (hist.get(pid) or []) if x.get("j") != jour]
            h.append({"j": jour, "min": round(min(dispo or [o["prix"] for o in l]), 2), "med": round(statistics.median(o["prix"] for o in l), 2), "n": len(l)})
            hist[pid] = h[-400:]
        _ecrire({"le": time.time(), "produits": out, "magasins": [m["id"] for m in (magasins or MAGASINS)], "historique": hist,
                 "version": VERSION})
        return out
    finally:
        _ETAT["en_cours"] = False


def _nettoyer(l):
    """Une offre par magasin (la moins chere en stock), sans les prix aberrants (hors de la moitie au double de la mediane) :
    ecartes AVANT de choisir l'offre de chaque magasin (sinon une fiche a 16 $ en stock cachait la vraie boite epuisee)."""
    if len(l) >= 3:
        med0 = statistics.median(o["prix"] for o in l)
        l = [o for o in l if med0 / 2 <= o["prix"] <= med0 * 2]
    par_m = {}
    for o in l:
        k = o["magasin"]
        a = par_m.get(k)
        if a is None or (o["dispo"], -o["prix"]) > (a["dispo"], -a["prix"]):
            par_m[k] = o
    l = list(par_m.values())
    if len(l) >= 3:
        med = statistics.median(o["prix"] for o in l)
        l = [o for o in l if med / 2 <= o["prix"] <= med * 2]
    return sorted(l, key=lambda o: (not o["dispo"], o["prix"]))


def rafraichir_si_besoin():
    d = lire()
    a_jour = d.get("version") == VERSION and sorted(d.get("magasins") or []) == sorted(m["id"] for m in MAGASINS)
    if d.get("produits") is not None and a_jour and time.time() - d.get("le", 0) < FRAICHEUR_S:
        return False
    if _ETAT["en_cours"]:
        return False
    threading.Thread(target=rafraichir, daemon=True, name="boites-prix").start()
    return True


def tendance(pid, jours=30):
    """La mediane des magasins aujourd'hui contre il y a ~jours : {pct, depuis, points} ; None sans assez d'historique."""
    h = (lire().get("historique") or {}).get(pid) or []
    if len(h) < 2:
        return None
    import datetime as _dt
    fin = h[-1]
    lim = (_dt.date.fromisoformat(fin["j"]) - _dt.timedelta(days=jours)).isoformat()
    av = [x for x in h if x["j"] <= lim] or ([h[0]] if h[0]["j"] < fin["j"] else [])
    if not av or not av[-1].get("med"):
        return None
    a0 = av[-1]
    return {"pct": round(100 * (fin["med"] / a0["med"] - 1), 1), "depuis": a0["j"], "points": [[x["j"], x["med"], x["min"]] for x in h[-120:]]}


def pour(pid):
    """Les offres d'un produit : {offres, meilleur, mediane, n, le} ; None si aucune."""
    d = lire()
    l = (d.get("produits") or {}).get(pid) or []
    if not l:
        return None
    dispo = [o for o in l if o["dispo"]]
    med = statistics.median(o["prix"] for o in l)
    meil = (dispo or l)[0]
    return {"offres": l, "meilleur": meil, "mediane": round(med, 2), "n": len(l), "n_dispo": len(dispo),
            "sous_mediane": round(med - meil["prix"], 2) if meil["prix"] < med else 0, "le": d.get("le"), "tendance": tendance(pid)}
