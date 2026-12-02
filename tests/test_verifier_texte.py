"""1er dec 2026 (Mathieu : une carte vue sur Facebook Marketplace : « il rentre le nom du joueur, la carte, fait Enter, et voit les
annonces de la meme carte ; il dit c'est celle-la, il clique et voit ») : verifier le prix a partir d'un TEXTE."""
import os, re
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(R, "source", "src_app.html"), encoding="utf-8").read()
app = open(os.path.join(R, "ui", "app.html"), encoding="utf-8").read()
srv = open(os.path.join(R, "server.py"), encoding="utf-8").read()
lr = open(os.path.join(R, "lockerroom.py"), encoding="utf-8").read()
# le Radar : Entree ou la ligne sous la recherche
assert 'id="md-vp"' in src and "mq.onkeydown" in src and "verifierTexte(mq.value)" in src
# le Scanner : ecrire au lieu de photographier
assert 'id="cam-txt"' in src and "feuilleTexteVerifier()" in src
# « C'est celle-la » : re-verifie a partir de l'annonce choisie
assert "class=\"vx-celle\" data-verif=" in src and "texte = !id" in src
# le serveur : un appel eBay par recherche, au plafond des gestes couteux ; jamais de mediane ni de prix suggere
assert '"verifier_prix"}' in srv
m = re.search(r"def verifier_prix\(self.*?\n    def ", lr, re.S).group(0)
assert "mediane" not in m.split('"""', 2)[2]
# l'app compilee suit la source
assert "verifierTexte(" in app and "vx-celle" in app
# 1er dec (« Jake Oettinger Artifacts /65 » : 0 et 0) : les annonces PROCHES du meme joueur quand la meme exacte manque
assert 'out["proches"] = proches' in lr and "P.map(x => mini(x, 'verifier_proche'))" in src and 'class="vx-mt"' in src
import sys; sys.path.insert(0, R); os.environ.setdefault("LR_DONNEES", "/tmp/lr_vt_test"); os.makedirs(os.environ["LR_DONNEES"], exist_ok=True)
import lockerroom, ebay_compte
_R = [{"item_id": "1", "titre": "2023-24 Upper Deck Artifacts Jake Oettinger #45 Ruby /199", "prix_cad": 12, "port_cad": 3},
      {"item_id": "2", "titre": "Jake Oettinger 2022-23 Artifacts Base #12", "prix_cad": 2, "port_cad": 1},
      {"item_id": "3", "titre": "Jason Robertson Artifacts /65", "prix_cad": 9, "port_cad": 1}]
ebay_compte.rechercher = lambda q, **k: [] if k.get("encheres") else _R
r = lockerroom.Api().verifier_prix(None, "Jake oettinger artifacts /65")
assert not r["en_vente"] and [x["item_id"] for x in r["proches"]] == ["1", "2"], r
assert "proches" not in lockerroom.Api().verifier_prix("9", "Jake oettinger artifacts /65")       # une annonce precise : pas de proches
print("OK test_verifier_texte")
