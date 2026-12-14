"""12 dec 2026 (Mathieu : « j'aime beaucoup les 100 premiers [...] des beta testeurs pour rendre l'application impeccable » ;
« oui, on doit faire ca, puis on doit le publier ») : les 100 premiers comptes sont membres fondateurs : un numero de 1 a 100
et 6 mois de Pro au lieu de 14 jours, tout seul, a la premiere activite du compte."""
import os, sys, tempfile
from datetime import datetime, timedelta
D = tempfile.mkdtemp()
os.environ.update(LOCKERROOM_DONNEES=D, LOCKERROOM_MULTI="1", LOCKERROOM_TACHES="0")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import comptes, forfaits                                          # noqa: E402

assert (forfaits.FONDATEURS_MAX, forfaits.FONDATEURS_JOURS, forfaits.ESSAI_JOURS) == (100, 180, 14)

# 1. un compte neuf : numero 1, 180 jours de Pro (essai), une seule fois
a, _ = comptes.trouver_ou_creer("apple-1", "Alice", "apple")
assert forfaits.etat(a)["jours_restants"] == 14 and forfaits.etat(a)["fondateur"] is None      # avant : l'essai de 14 jours
assert forfaits.accueillir_fondateur(a) == 1
e = forfaits.etat(a)
assert e["fondateur"] == 1 and e["essai"] and e["pro"] and not e["payant"] and e["jours_restants"] == 180, e
assert e["fondateurs_max"] == 100
assert forfaits.accueillir_fondateur(a) is None and forfaits.etat(a)["jours_restants"] == 180   # jamais deux fois
b, _ = comptes.trouver_ou_creer("ebay-2", "bob", "production")
assert forfaits.accueillir_fondateur(b) == 2 and forfaits.fondateurs_places() == 98

# 2. pas un membre fondateur : le compte demo (l'equipe d'Apple), le bac a sable, un compte d'avant la sortie de l'app
d, _ = comptes.trouver_ou_creer("demo", "Demo", "demo")
s, _ = comptes.trouver_ou_creer("sb", "sb", "sandbox")
v, _ = comptes.trouver_ou_creer("vieux", "hallofcardz", "production")
comptes.maj(v, cree_le="2026-10-20T10:00:00")
for x in (d, s, v):
    assert forfaits.accueillir_fondateur(x) is None and forfaits.etat(x)["fondateur"] is None, x
assert forfaits.accueillir_fondateur(None) is None
# ... un compte cree depuis la sortie, avant ce changement, le devient a sa prochaine visite ; ses 6 mois comptent de sa creation
r, _ = comptes.trouver_ou_creer("apple-ipad", "iPad", "apple")
comptes.maj(r, cree_le=(datetime.now() - timedelta(days=10)).isoformat(timespec="seconds"))
assert forfaits.accueillir_fondateur(r) == 3 and forfaits.etat(r)["jours_restants"] == 170

# 3. un numero n'est jamais redonne, meme si le compte est supprime
comptes.supprimer(r)
c, _ = comptes.trouver_ou_creer("google-4", "Carl", "google")
assert forfaits.accueillir_fondateur(c) == 4

# 4. apres le 100e : plus de numero, l'essai normal de 14 jours ; c'est note, on ne recompte pas a chaque visite
import json
json.dump({"dernier": 100}, open(os.path.join(D, "fondateurs.json"), "w"))
z, _ = comptes.trouver_ou_creer("apple-101", "Zoe", "apple")
assert forfaits.accueillir_fondateur(z) is None
ez = forfaits.etat(z)
assert ez["fondateur"] is None and ez["jours_restants"] == 14 and comptes.info(z)["fondateur"] == 0 and forfaits.fondateurs_places() == 0

# 5. un abonne reste un abonne (le numero ne change rien a son forfait) ; l'admin voit le numero dans la fiche du compte
comptes.maj(a, forfait="pro", forfait_source="stripe")
e = forfaits.etat(a)
assert e["payant"] and not e["essai"] and e["fondateur"] == 1
import admin
assert "\"fondateur\": int(info.get(\"fondateur\") or 0) or None" in open(os.path.join(RACINE, "admin.py"), encoding="utf-8").read()

# 6. le serveur : a la premiere activite du compte (toutes les facons de se connecter passent par la)
src = open(os.path.join(RACINE, "server.py"), encoding="utf-8").read()
assert "if comptes.vu(cid):" in src and "_ff.accueillir_fondateur(cid)" in src
import time
n, _ = comptes.trouver_ou_creer("apple-neuf", "Neuf", "apple")
json.dump({"dernier": 4}, open(os.path.join(D, "fondateurs.json"), "w"))
comptes.maj(z, fondateur=None)
assert comptes.vu(n, maintenant=time.time()) and forfaits.accueillir_fondateur(n) == 5

# 7. l'ecran : l'insigne « Founder #17 », la phrase de la fenetre Pro, le mot de bienvenue ; rien ne change pour les autres
h = open(os.path.join(RACINE, "source/src_app.html"), encoding="utf-8").read()
assert "tt('Fondateur', 'Founder') + ' #' + f.fondateur" in h
assert h.count("texteEssai(f, ") == 5 and "if (!f.fondateur) return tt(fr, en);" in h          # la fonction + les 4 phrases de l'essai
assert "tt('Membre fondateur', 'Founding member'), c.fondateur" in h
for f in ("source/src_app.html", "ui/app.html"):                  # (ui/app.html est minifie : on y cherche les textes)
    h = open(os.path.join(RACINE, f), encoding="utf-8").read()
    assert "Founding member #${f.fondateur} of ${f.fondateurs_max" in h and ": Pro for ${j} more day" in h, f
    assert "6 months of Pro, on us. Tell us what to fix." in h and "6 mois de Pro offerts." in h, f
    assert h.count("texteEssai(") == 5 and ("'Founder')" in h or '"Founder")' in h), f

# 8. 13 dec 2026 (Mathieu, sur son Profil : « Mon admin est en bronze ?! ») : en vue admin, une pastille « Admin » et le niveau
# or, jamais « Bronze · Passer Pro » ; en vue « comme un Gratuit », l'admin voit toujours ce que ses clients voient
import json as _json, subprocess as _sp, re as _re
h = open(os.path.join(RACINE, "source/src_app.html"), encoding="utf-8").read()
m = _re.search(r"function htmlBadge\(compact\)\{.*?\n\}\n", h, _re.S)
assert m and "(f.local || (f.admin && f.vue === 'admin')) ? 'gold'" in h
js = "const NATIF = false; const NP = () => true; const tt = (a, b) => b; let S = {};\n" + m.group(0) + """
const cas = (f) => { S = {forfait: f}; return htmlBadge(false); };
console.log(JSON.stringify([
  cas({admin: true, vue: 'admin'}), cas({admin: true, vue: 'gratuit'}), cas({admin: false, vue: 'admin'}),
  cas({admin: true, vue: 'admin', payant: true}), cas({admin: false, vue: 'admin', essai: true, fondateur: 17, jours_restants: 170})]));
"""
r = _json.loads(_sp.run(["node", "-e", js], capture_output=True, text=True, timeout=30).stdout)
assert "ADMIN" in r[0] and "Go Pro" not in r[0] and "Bronze" not in r[0], r[0]
assert "Bronze" in r[1] and "Go Pro" in r[1] and "Bronze" in r[2], r
assert "ADMIN" in r[3] and "Founder #17" in r[4], r                     # (l'admin qui paie reste « Admin » en vue admin)
print("OK fondateurs")
