"""4 dec 2026 (Mathieu : « pourquoi achetee il y a 14 jours ? » puis « y'a aucun moyen de voir passe 90 jours ? ») : eBay ne
rend les achats que sur 90 jours. La date d'achat s'ecrit a la main sur la carte (date_achat) et sert partout a la place de la
date d'ajout. Aucun reseau."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
import comptes
comptes.DONNEES = os.environ["LOCKERROOM_DONNEES"]
from datetime import datetime, timedelta
import lockerroom, ebay_compte, score_slab, vendues
ebay_compte.photo_heritee = lambda i: None
ebay_compte.statut = lambda *a, **k: {"connecte": False}
score_slab.annoter_lot = lambda items: [dict(x, score=60, pastilles_j=[]) for x in items] and items
vendues.memes_cache = lambda t, **k: {"mediane": None, "nb": 0}

api = lockerroom.Api(os.path.join(tempfile.mkdtemp(), "t.db"))
f = lockerroom._date_achat
assert f("2026-07-29") == "2026-07-29" and f(" 2026-07-29T10:00 ") == "2026-07-29"
assert f("") is None and f(None) is None
assert f("29/07/2026") is False and f("1970-01-01") is False
assert f((datetime.now() + timedelta(days=10)).strftime("%Y-%m-%d")) is False

cid = api.carte_sauver({"titre": "2025-26 SP Authentic Mikhail Sergachev Limited Auto Patch /100", "statut": "En stock", "cout": 49.15})["id"]
# sans date : la date d'ajout, marquee comme telle
x = next(k for k in api.achetees_tableau()["cartes"] if k.get("carte_id") == cid)
assert x["date_ajout"] is True and x["achete_le"] == datetime.now().strftime("%Y-%m-%d"), x

# la mauvaise date est refusee, rien ne change
r = api.carte_sauver({"id": cid, "date_achat": "2026-13-40"})
assert r["ok"] is False and "invalide" in r["erreur"]
assert not api.carte_lire(cid).get("date_achat")

# la vraie date : « Achetee il y a 128 jours », et « A mettre sur eBay » (plus de 90 jours)
vieux = (datetime.now() - timedelta(days=128)).strftime("%Y-%m-%d")
assert api.carte_sauver({"id": cid, "date_achat": vieux})["ok"]
api._ACH_PROP.clear()
x = next(k for k in api.achetees_tableau()["cartes"] if k.get("carte_id") == cid)
assert x["date_ajout"] is False and x["achete_le"] == vieux, x
l = {k["id"]: k for k in api.inventaire_liste({"statut": "En stock"})}
assert l[cid]["achete_le"] == vieux and l[cid]["a_afficher"] is True and l[cid]["date_ajout"] is False, l[cid]
assert l[cid]["date_achat"] == vieux

# une mise a jour partielle (le prix) ne l'efface pas ; vide = effacee
api.carte_sauver({"id": cid, "prix_demande": 120})
assert api.carte_lire(cid)["date_achat"] == vieux
api.carte_sauver({"id": cid, "date_achat": ""})
assert api.carte_lire(cid)["date_achat"] is None
print("ok")
