"""1er dec 2026 (Mathieu : « j'ai mis les Rangers, ca sort aucune carte ; Lafreniere ? Gabe Perreault ? ») : une equipe dans
« Mon radar » cherche en hockey seulement, et aussi les cartes qui valent la peine de ses joueurs (Young Guns, autos...)."""
import os, sys, tempfile
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ICI)
os.environ.setdefault("LOCKERROOM_DONNEES", tempfile.mkdtemp())
import lockerroom, ebay_compte
api = lockerroom.Api.__new__(lockerroom.Api)
api._joueurs_equipe = lambda ab, n=5: ["Artemi Panarin", "Igor Shesterkin", "Adam Fox", "Alexis Lafreniere", "Mika Zibanejad", "Gabe Perreault", "Will Cuylle", "Braden Schneider"][:n]
api._pays_radar = lambda: "CA"
appels = []
def faux(q, **k):
    appels.append((q, k.get("aspects"), k.get("encheres")))
    if "young guns" in q:
        return [{"item_id": "1", "titre": "2020-21 Upper Deck Young Guns Alexis Lafreniere #201 PSA 10", "prix_cad": 150, "port_cad": 0},
                {"item_id": "2", "titre": "2024 Upper Deck Young Guns Gabe Perreault rookie", "prix_cad": 40, "port_cad": 0}]
    return [{"item_id": "3", "titre": "2023 Upper Deck Panarin base #12 Rangers", "prix_cad": 2, "port_cad": 1}]
ebay_compte.rechercher = faux
eq = lockerroom.Api.equipe_fav("Rangers")
assert eq and eq["abrev"] == "NYR", eq
l = api._radar_annonces_equipe(eq, [], None, None, 60)
assert all(a == "Sport:{Ice Hockey}" for _, a, _ in appels), "hockey seulement (pas les Rangers du Texas)"
q2 = [q for q, _, _ in appels if "young guns" in q]
assert q2 and len(q2[0]) <= 100 and "lafreniere" in q2[0], q2
assert [x["item_id"] for x in l][:2] == ["1", "2"], "les Young Guns d'abord"
assert {x["joueur"] for x in l if x["item_id"] in ("1", "2")} == {"Alexis Lafreniere", "Gabe Perreault"}
print("RADAR EQUIPE OK", q2[0])
