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
print("OK test_verifier_texte")
