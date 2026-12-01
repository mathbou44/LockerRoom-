"""1er dec 2026 (Mathieu : « offrir tout ce que [le concurrent] offre, en mieux » ; « Pro ») : le prix des boites hobby de
hockey dans les magasins canadiens (Shopify, /search/suggest.json). Le bon produit (saison, set le plus precis, une BOITE
hobby), une offre par magasin, les prix aberrants ecartes, le meilleur en stock d'abord ; Pro seulement."""
import os, sys, tempfile, json, time
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ICI)
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
import comptes
comptes.DONNEES = os.environ["LOCKERROOM_DONNEES"]
import boites_prix as bp

CAT = [{"id": "2025-26-ud-series-1", "nom": "2025-26 Upper Deck Series 1", "saison": "2025-26"},
       {"id": "2025-26-ud-series-2", "nom": "2025-26 Upper Deck Series 2", "saison": "2025-26"},
       {"id": "2025-26-o-pee-chee", "nom": "2025-26 O-Pee-Chee", "saison": "2025-26"},
       {"id": "2025-26-o-pee-chee-platinum", "nom": "2025-26 O-Pee-Chee Platinum", "saison": "2025-26"},
       {"id": "2025-26-spx", "nom": "2025-26 SPx", "saison": "2025-26"},
       {"id": "2026-27-ud-series-1", "nom": "2026-27 Upper Deck Series 1", "saison": "2026-27"}]
# 1. le bon produit
P = lambda t: bp.produit_de(t, CAT)
assert P("2025-26 Upper Deck Series 1 Hockey Hobby Box") == "2025-26-ud-series-1"
assert P("Upper Deck - 2025-2026 - Hockey - Series One - Hobby Box") == "2025-26-ud-series-1"
assert P("2025-26 Upper Deck Series 1 Hockey Hobby Case (12 boxes)") is None, "un case n'est pas une boite"
assert P("2025-26 Upper Deck Series 1 Hockey Hobby Pack") is None
assert P("2025-26 Upper Deck Series 1 Hockey Blaster Box") is None, "pas une hobby"
assert P("2025-26 Upper Deck Series 1 Holiday Hobby Tin") is None
assert P("2025-26 Upper Deck Series 1 Hobby Box PYT Break - Canadiens") is None, "une place de break"
assert P("2025-26 OPC Platinum Hockey Hobby Box") == "2025-26-o-pee-chee-platinum", "le set le plus precis"
assert P("2025-26 O-Pee-Chee Hockey Hobby Box") == "2025-26-o-pee-chee"
assert P("2025-26 Upper Deck SPX Hockey Hobby Box") == "2025-26-spx"
assert P("2024-25 Upper Deck Series 1 Hockey Hobby Box") is None, "pas la bonne saison"
assert P("2026-27 Upper Deck Series 1 Hockey Hobby Box") == "2026-27-ud-series-1"
assert bp.saison("25-26") == "2025-26" and bp.saison("2025-2026") == "2025-26" and bp.saison("2025-27") is None
# 2. une passe, magasins simules
REP = {
    "a": [{"title": "2025-26 Upper Deck Series 1 Hockey Hobby Box", "price_min": "150.00", "price_max": "150.00", "available": True, "url": "/products/s1?_pos=1", "handle": "s1"},
          {"title": "2025-26 Upper Deck Series 1 Hockey Hobby Case", "price_min": "1700.00", "price_max": "1700.00", "available": True, "url": "/products/s1c", "handle": "s1c"}],
    "b": [{"title": "2025-26 Upper Deck Series 1 Hobby Box", "price_min": "14.95", "price_max": "1799.00", "available": True, "url": "/products/s1-multi", "handle": "s1-multi"}],
    "c": [{"title": "2025-26 Upper Deck Series 1 Hockey Hobby Box", "price_min": "139.99", "price_max": "139.99", "available": False, "url": "/products/x", "handle": "x"},
          {"title": "2025-26 Upper Deck Series 1 Hockey Hobby Box (erreur)", "price_min": "16.00", "price_max": "16.00", "available": True, "url": "/products/y", "handle": "y"}],
    "d": [{"title": "2025-26 Upper Deck Series 1 Hockey Hobby Box", "price_min": "169.99", "price_max": "169.99", "available": True, "url": "https://ailleurs.com/products/z", "handle": "z"}],
}
VARIANTES = {"s1-multi": [{"title": "Pack", "price": "14.95"}, {"title": "Box", "price": "164.95"}, {"title": "Case", "price": "1799.00"}]}
appels = []
def faux_get(url):
    appels.append(url)
    m = url.split("//")[1].split(".")[0]
    if "/products/" in url and url.endswith(".json"):
        h = url.rsplit("/", 1)[1][:-5]
        return {"product": {"variants": VARIANTES.get(h, [])}}
    if "series" in url.lower() and "1" in url:
        return {"resources": {"results": {"products": REP.get(m, [])}}}
    return {"resources": {"results": {"products": []}}}
bp._get = faux_get
MAG = [{"id": k, "nom": k.upper(), "site": f"https://{k}.ca"} for k in "abcd"]
out = bp.rafraichir(CAT, MAG, pause=0)
l = out["2025-26-ud-series-1"]
assert [o["magasin"] for o in l] == ["a", "b", "c"], l           # d : le lien sortait du site du magasin -> ecarte
assert [o["prix"] for o in l] == [150.0, 164.95, 139.99], "en stock d'abord, puis le prix ; la variante Box lue dans la fiche"
assert all("16.0" != str(o["prix"]) for o in l), "le 16 $ (une erreur) est ecarte"
assert all(u.startswith("https://") for u in appels) and all("suggest.json" in u or u.endswith(".json") for u in appels)
r = bp.pour("2025-26-ud-series-1")
assert r["meilleur"]["magasin"] == "a" and r["n"] == 3 and r["n_dispo"] == 2 and r["mediane"] == 150.0
assert bp.pour("inconnu") is None
# 1er dec 2026 : les mots du set seuls (« series 1 hockey »), puis avec la saison ; 12 magasins
qs = {u.split("q=")[1].split("&")[0] for u in appels if "suggest.json" in u}
assert "series+1+hockey" in qs and "2025-26+series+1" in qs, qs
assert all("fields%5D=title" in u for u in appels if "suggest.json" in u)
assert len(bp.MAGASINS) >= 12
# l'historique : un point par jour (meilleur prix en stock, mediane) ; la tendance sur 30 jours
d = bp.lire(); h = d["historique"]["2025-26-ud-series-1"]
assert len(h) == 1 and h[0]["min"] == 150.0 and h[0]["med"] == 150.0, h
d["historique"]["2025-26-ud-series-1"] = [{"j": "2026-10-20", "min": 170, "med": 180, "n": 3}, {"j": "2026-11-15", "min": 160, "med": 170, "n": 3}, {"j": "2026-12-01", "min": 150, "med": 162, "n": 3}]
bp._ecrire(d)
t = bp.tendance("2025-26-ud-series-1")
assert t and t["depuis"] == "2026-10-20" and t["pct"] == -10.0 and len(t["points"]) == 3, t
assert bp.pour("2025-26-ud-series-1")["tendance"]["pct"] == -10.0
# une nouvelle version de la recherche (ou d'autres magasins) relance une passe tout de suite, meme avant 12 h
import threading as _th
lances = []
_vrai = _th.Thread
class _T:
    def __init__(self, target=None, **k): lances.append(target)
    def start(self): pass
bp.threading.Thread = _T
d = bp.lire(); d["version"] = bp.VERSION; d["magasins"] = [m["id"] for m in bp.MAGASINS]; d["le"] = time.time(); bp._ecrire(d)
assert bp.rafraichir_si_besoin() is False and not lances, "a jour : rien"
d["version"] = 1; bp._ecrire(d)
assert bp.rafraichir_si_besoin() is True and lances, "ancienne version : une passe tout de suite"
d["version"] = bp.VERSION; d["magasins"] = ["a"]; bp._ecrire(d)
assert bp.rafraichir_si_besoin() is True, "autre liste de magasins : une passe"
bp.threading.Thread = _vrai
# 3. Pro seulement
import lockerroom, forfaits
api = lockerroom.Api.__new__(lockerroom.Api)
api._est_admin = lambda reel=False: False
api.catalogue_liste = lambda: {"produits": [{"id": "2025-26-ud-series-1", "ouvrir": {"verdict": "garder"}}]}
forfaits.est_pro = lambda: False
g = api.boites_prix("2025-26-ud-series-1")
assert g.get("verrou") and g["n"] == 3 and "offres" not in g and "meilleur" not in g, "en Gratuit : seulement le nombre de magasins"
forfaits.est_pro = lambda: True
p = api.boites_prix("2025-26-ud-series-1")
assert p["meilleur"]["prix"] == 150.0 and p["ouvrir"]["verdict"] == "garder" and len(p["offres"]) == 3
src = open(os.path.join(ICI, "source", "src_app.html"), encoding="utf-8").read()
assert "prixBoiteMagasins(P.id, z);" in src and "feuillePro('boites')" in src
srv = open(os.path.join(ICI, "server.py"), encoding="utf-8").read()
assert "_bp_.rafraichir_si_besoin()" in srv
print("BOITES PRIX OK")
