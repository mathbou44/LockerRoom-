"""1er dec 2026 (Mathieu : « le loading arrete quand je sors de l'application ») : la baisse de prix en lot tourne sur le
SERVEUR (un fil) ; l'app lance puis lit l'avancement. Un lot par compte ; un autre compte ne voit pas ce lot ; ecriture eBay."""
import os, sys, tempfile, time
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ICI)
os.environ.setdefault("LOCKERROOM_DONNEES", tempfile.mkdtemp())
import lockerroom, comptes
a = lockerroom.Api.__new__(lockerroom.Api)
faits = []
def changer(iid, p):
    time.sleep(0.05); faits.append((iid, p))
    return {"ok": iid != "222", "erreur": None if iid != "222" else "Annonce terminee"}
a.ebay_changer_prix = changer
r = a.ebay_prix_lancer([{"item_number": "111", "prix": "27"}, {"item_number": "222", "prix": 9}, {"item_number": "333", "prix": "x"}, "nimporte"])
assert r["ok"] and r["n"] == 2 and r["id"], r
r2 = a.ebay_prix_lancer([{"item_number": "444", "prix": 5}])
assert r2.get("deja") and r2["id"] == r["id"], "un lot par compte a la fois"
for _ in range(100):
    s = a.ebay_prix_suivi(r["id"])
    if s["fini"]: break
    time.sleep(0.03)
assert s["fini"] and s["faits"] == 1 and s["refuses"] == 1 and s["refus"][0]["item_number"] == "222", s
assert faits == [("111", 27.0), ("222", 9.0)]
assert a.ebay_prix_suivi("inconnu").get("inconnu")
assert a.ebay_prix_lancer([])["ok"] is False
# un autre compte ne lit pas ce lot
lockerroom.Api._LOTS_PRIX[r["id"]]["qui"] = "quelquun-dautre"
assert a.ebay_prix_suivi(r["id"]).get("inconnu"), "le lot d'un autre compte"
srv = open(os.path.join(ICI, "server.py"), encoding="utf-8").read()
assert srv.count('"ebay_prix_lancer"') == 2, "ecriture eBay + geste lourd"
src = open(os.path.join(ICI, "source", "src_app.html"), encoding="utf-8").read()
assert "API.ebay_prix_lancer(items)" in src and "suivreLotPrix(ln.id" in src and "API.ebay_changer_prix(c.item_number, v1)" not in src
print("PRIX LOT SERVEUR OK")
