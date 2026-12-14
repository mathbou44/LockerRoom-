"""13 dec 2026 (Mathieu, un soir de lot : « Mon admin est en bronze ?! », « ca dit 20 cartes mais j'avais 56 photos »,
« Your 20 prepared listings today are used », « l'entete cache le loading bar », « c'est excessivement long ») :
1. son compte admin, une fois son essai fini, tombait au forfait Gratuit avec toutes ses limites : un admin n'est jamais limite ;
2. le tri d'un gros lot revenait vide (reponse coupee) et se refaisait une 2e fois pour rien ;
3. l'ecran d'attente : la roue cachee sous l'en-tete, la barre vide pendant l'envoi, aucune idee du temps qui reste."""
import io, os, sys, tempfile, contextlib, json, re, subprocess
from datetime import datetime, timedelta
D = tempfile.mkdtemp()
os.environ.update(LOCKERROOM_DONNEES=D, LOCKERROOM_MULTI="1", LOCKERROOM_TACHES="0", LOCKERROOM_ADMINS="hallofcardz, Autre_Admin")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import comptes, forfaits, vision, lockerroom                      # noqa: E402

vieux = (datetime.now() - timedelta(days=40)).isoformat(timespec="seconds")
adm, _ = comptes.trouver_ou_creer("ebay-admin", "HallOfCardz", "production")        # connecte avec eBay : pseudo verifie
cli, _ = comptes.trouver_ou_creer("ebay-client", "bob", "production")
faux, _ = comptes.trouver_ou_creer("apple-x", "hallofcardz", "apple")                # un compte Apple qui se NOMME comme l'admin
for c in (adm, cli, faux):
    comptes.maj(c, cree_le=vieux)                                                   # l'essai de 14 jours est fini

# 1. le compte admin : Pro (offert), jamais « gratuit » ; un client et un imposteur : gratuits
assert forfaits.compte_admin(adm) and not forfaits.compte_admin(cli) and not forfaits.compte_admin(faux)
assert not forfaits.compte_admin(None)
e = forfaits.etat(adm)
assert e["pro"] and e["offert"] and not e["essai"] and not e["payant"] and e["admin_compte"], e
for c in (cli, faux):
    e = forfaits.etat(c)
    assert not e["pro"] and not e["offert"] and not e["admin_compte"], e
# ... la meme regle que la console (lockerroom.Api._est_admin_compte)
api = lockerroom.Api()
for c, attendu in ((adm, True), (cli, False), (faux, False)):
    comptes.activer(c)
    assert api._est_admin_compte() is attendu and forfaits.compte_admin(c) is attendu, c
# ... aucune limite du forfait gratuit : 20 annonces preparees par jour, 25 lectures de photos par mois
comptes.activer(adm)
for _ in range(forfaits.LIMITES["preparer_jour"] + 5):
    forfaits.verifier("preparer_jour")
    forfaits.compter("preparer_jour")
assert vision._limite_compte() is None and vision.statut()["reste"] is None
comptes.activer(cli)
assert vision._limite_compte() == vision.QUOTA_GRATUIT == 25
for _ in range(forfaits.LIMITES["preparer_jour"]):
    forfaits.verifier("preparer_jour")
    forfaits.compter("preparer_jour")
try:
    forfaits.verifier("preparer_jour")
    raise SystemExit("le client gratuit doit etre arrete a 20")
except forfaits.LimiteAtteinte:
    pass
# ... sans LOCKERROOM_ADMINS (le PC, un serveur mal regle) : personne n'est admin par defaut
os.environ["LOCKERROOM_ADMINS"] = ""
assert not forfaits.compte_admin(adm) and not forfaits.etat(adm)["pro"]
os.environ["LOCKERROOM_ADMINS"] = "hallofcardz"

# 2. le tri d'un gros lot : assez de place pour la reponse, et le journal dit quand elle revient incomplete
assert vision.TRI_JETONS_PHOTO >= 80 and vision.TRI_JETONS_BASE >= 400
import base64
png = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff" + b"x" * 5000).decode()
vus = {}
def faux_appel(corps, timeout=90):
    vus["max"] = corps["max_tokens"]
    return vus["rep"]
app0, dispo0 = vision._appeler, vision.disponible
vision.disponible, vision._appeler = (lambda: True), faux_appel
try:
    comptes.activer(adm)
    n = 56
    vus["rep"] = {"usage": {"output_tokens": 2440}, "stop_reason": "max_tokens", "content": [{"type": "tool_use", "input": {}}]}
    s = io.StringIO()
    with contextlib.redirect_stdout(s):
        assert vision.trier([png] * n) == []                          # coupee : rien d'utilisable...
    assert vus["max"] == vision.TRI_JETONS_BASE + vision.TRI_JETONS_PHOTO * n >= 45 * n + 600
    assert "Tri du lot : 0 photos classees sur 56" in s.getvalue() and "max_tokens" in s.getvalue(), s.getvalue()   # ... et on le sait
    vus["rep"] = {"usage": {"output_tokens": 300}, "stop_reason": "tool_use", "content": [{"type": "tool_use", "input": {"photos": [
        {"i": k + 1, "cote": "dos" if k % 2 == 0 else "devant", "carte": k // 2 + 1, "joueur": "X"} for k in range(n)]}}]}
    s = io.StringIO()
    with contextlib.redirect_stdout(s):
        t = vision.trier([png] * n)
    assert len(t) == n and "Tri du lot" not in s.getvalue()             # complete : rien dans le journal
finally:
    vision._appeler, vision.disponible = app0, dispo0

# 3. l'ecran : les fonctions du lot, executees pour de vrai (node)
h = open(os.path.join(RACINE, "source/src_app.html"), encoding="utf-8").read()
def fn(nom):
    m = re.search(r"\n(?:async )?function " + nom + r"\(.*?\n\}\n", h, re.S)
    assert m, nom
    return m.group(0)
js = "const tt = (a, b) => b; const LOT_PCT = {attente: 0, envoi: 12, srv: 30, photos: 28, lecture: 58, prix: 86}; let LOT = {};\n" + fn("lotPct") + fn("lotReste") + """
const l20 = (e) => Array.from({length: 20}, () => ({etat: e}));
const out = {};
out.attente = lotPct(l20('attente')); out.srv = lotPct(l20('srv')); out.fini = lotPct(l20('ok'));
out.mixte = lotPct([{etat: 'ok'}, {etat: 'srv'}, {etat: 'lecture'}, {etat: 'revoir'}]);
LOT = {t0: Date.now() - 60000}; out.r30 = lotReste(30); out.r10 = lotReste(10); out.r90 = lotReste(90);
LOT = {t0: Date.now() - 60000, fini: true}; out.rfini = lotReste(50);
LOT = {}; out.rsans = lotReste(50);
console.log(JSON.stringify(out));
"""
r = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30).stdout)
assert (r["attente"], r["srv"], r["fini"], r["mixte"]) == (0, 30, 100, 72), r      # la barre avance des que les photos sont envoyees
assert r["r30"] == "About 2 min left." and r["r90"] == "Less than a minute left.", r   # 60 s pour 30 % -> encore 140 s
assert r["r10"] == "" and r["rfini"] == "" and r["rsans"] == "", r                   # trop tot, fini, ou lot repris : on ne dit rien
# ... la roue cachee sous l'en-tete n'existe plus ; a sa place « Preparing · 12 / 56 » puis une barre qui bouge
cc = fn("compterCartes")
assert "pc-etat" not in cc and "ecranTri(minis.length, fichiers.length, false)" in cc and "ecranTri(fichiers.length, fichiers.length, true)" in cc
assert "TRI_RATE = {l: fichiers, minis}; return null;" in cc
et = fn("ecranTri")
assert "Preparing · ${fait} / ${n}" in et and "class=\"barre${ia ? ' va' : ''}\"" in et
assert ".barre.va i{" in h and "@keyframes barre-va" in h
# ... un tri rate ne se refait pas, et ses petites photos servent aux lignes du lot (plus de cases « 1, 2, 3 »)
ll = fn("lancerLot")
assert "let minisPos = TRI_RATE && TRI_RATE.l === fichiers ? TRI_RATE.minis : null; TRI_RATE = null;" in ll
assert "fichiers.length >= 2 && !minisPos" in ll and "minisPos[i * par]" in ll and "LOT.t0 = Date.now();" in ll
assert "lotPct(l)}%" in h and "lot-reste" in h
assert "After the blue check, your phone takes a few seconds to hand them over" in h
for f in ("ui/app.html",):                                           # la version minifiee servie aux clients
    a = open(os.path.join(RACINE, f), encoding="utf-8").read()
    assert "About ${Math.max(1" in a and "barre-va" in a and "After the blue check" in a and "SlabCoach is looking at your photos" not in a, f
print("OK admin jamais limite, tri du lot, ecran d'attente")
