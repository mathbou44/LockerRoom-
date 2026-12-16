"""5 dec 2026 (Mathieu : « est-ce que ca met notre app a jour automatiquement quand on a de nouvelles donnees ? ») : le test
publie du site se refait seul sur le serveur (auto_iq). Ce test verifie le GARDE-FOU (« le site ne doit jamais annoncer plus
que ce qui est mesure ») : rien n'est publie si la mesure est incomplete ou si un chiffre bouge trop ; le site lit le resultat
du serveur seulement s'il est valide (memes regles, memes pages, pas plus vieux que le depot), sinon le depot. Aucun reseau,
aucun vrai test lance (le calcul lui-meme est celui d'outils/tests_site.py)."""
import copy, json, os, re, sys, tempfile, subprocess
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ICI)
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
os.environ.pop("LR_SITE_TEST", None)
import comptes
comptes.DONNEES = os.environ["LOCKERROOM_DONNEES"]
from datetime import datetime, timedelta
import auto_iq, iq_publie, empreinte_iq

UI = os.path.join(ICI, "ui")
R = json.load(open(os.path.join(UI, "slabiq_tests.json"), encoding="utf-8"))
lire = lambda n, d=UI: open(os.path.join(d, n), encoding="utf-8").read()

# -- au depart : rien sur le serveur, tout vient du depot
assert auto_iq.valide() is False and auto_iq.fichier("slabiq_tests.json") == os.path.join(UI, "slabiq_tests.json")
assert auto_iq.fichier("site_tarifs.html") == os.path.join(UI, "site_tarifs.html"), "les autres pages : toujours le depot"
assert iq_publie.lire()["ventes_total"] == R["ventes_total"]

# -- le garde-fou
assert auto_iq.garde_fou(R, R) == [] and auto_iq.garde_fou(R, None) == []
def avec(f):
    n = copy.deepcopy(R); f(n); return n
plus = avec(lambda n: n.update(ventes_total=R["ventes_total"] + 25000, ventes=R["ventes"] + 6000, joueurs=R["joueurs"] + 12, accord=R["accord"] + 0.004))
assert auto_iq.garde_fou(plus, R) == [], "une semaine de ventes de plus, des chiffres qui bougent peu : on publie"
cas = {
    "moins de ventes": avec(lambda n: n.update(ventes_total=int(R["ventes_total"] * 0.9))),
    "beaucoup plus de ventes": avec(lambda n: n.update(ventes_total=R["ventes_total"] * 2)),
    "moins de joueurs": avec(lambda n: n.update(joueurs=int(R["joueurs"] * 0.5))),
    "accord bouge trop": avec(lambda n: n.update(accord=R["accord"] + 0.06)),
    "Radar Pro": avec(lambda n: n["pro"].update(reussi=R["pro"]["reussi"] + 0.12)),
    "se revend": avec(lambda n: n["pro"].update(revendue=R["pro"]["revendue"] - 0.12)),
    "A et A+ contre E": avec(lambda n: n.update(x_ahaut_e=R["x_ahaut_e"] + 4)),
    "doublons": avec(lambda n: n.update(doublons="estimes")),
    "ne fait pas mieux": avec(lambda n: n["pro"].update(reussi=n["hasard"]["reussi"] - 0.01)),
    "mesure incomplète": avec(lambda n: n.pop("pro")),
    "lettres incomplètes": avec(lambda n: n["lettres"].pop("E")),
}
for nom, n in cas.items():
    r = auto_iq.garde_fou(n, R)
    assert r, nom
    assert any(nom.split()[0].lower() in x.lower() or nom in x for x in r) or nom in ("Radar Pro", "se revend", "A et A+ contre E", "ne fait pas mieux"), (nom, r)
# jamais plus que la mesure : une hausse flatteuse est refusee comme une baisse
assert auto_iq.garde_fou(avec(lambda n: n["pro"].update(reussi=min(0.99, R["pro"]["reussi"] + 0.12))), R)

# -- publier : les pages du depot + le MEME code que la publication a la main (outils/site_iq.ecrire)
page = lire("site_slabiq.html")
dd = json.loads(re.search(r'<script type="application/json" id="defi-data">(.*?)</script>', page, re.S).group(1))
defi = {"pool": dd["pool"], "bandes": dd["bandes"], "stats": {**dd["stats"], "gagne": 0.995, "cartes": 320, "iq": 10.1, "hasard": 2.3}, "periode": [R["coupe"], R["revente_des"]]}
R2 = dict(plus, le=(datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d"), empreinte=empreinte_iq.empreinte(), sim=dict(R["sim"]))
avant = {n: lire(n) for n in auto_iq.FICHIERS}
auto_iq.publier(R2, defi)
assert {n: lire(n) for n in auto_iq.FICHIERS} == avant, "le depot (ui/) n'est jamais touche par le serveur"
P = auto_iq._publie()
assert auto_iq.valide() is True
assert auto_iq.fichier("site_slabiq.html") == os.path.join(P, "site_slabiq.html")
assert iq_publie.lire()["ventes_total"] == R2["ventes_total"], "le site, l'app et les descriptions lisent tous le resultat du serveur"
assert iq_publie.publics()["ventes"] == iq_publie.ventes_k(R2)
# les pages du serveur portent les nouveaux chiffres, et le comparatif est exactement celui du test (comme test_site_a_jour)
sys.path.insert(0, os.path.join(ICI, "outils"))
import site_iq
for n, cle in (("site_slabiq.html", "slabiq"), ("site_accueil.html", "accueil")):
    s = lire(n, P)
    assert re.search(r"<!--vs-->.*?<!--/vs-->", s, re.S).group(0) == site_iq.bloc_vs(R2, cle), n
    assert s != avant[n] and len(s) > 0.9 * len(avant[n])
assert iq_publie.ventes_k(R2) in lire("site_slabiq.html", P)
assert site_iq.UI == UI or os.path.basename(site_iq.UI) == "ui", "site_iq ecrit de nouveau dans ui/ apres la publication"
st = auto_iq.statut()
assert st["source"] == "serveur" and st["a_jour"] is True and st["publics"]["ventes_total"] == R2["ventes_total"]

# -- valide : les regles de SlabIQ ont change (autre empreinte) -> on revient au depot
def meta(**k):
    m = auto_iq.meta(); m.update(k)
    auto_iq._ecrire_json(os.path.join(P, "meta.json"), m)
    os.utime(os.path.join(P, "meta.json"), (1, auto_iq._MEMO["valide"][0] + 10 if auto_iq._MEMO["valide"][0] else 10))
bonne = auto_iq.meta()
meta(empreinte="autre")
assert auto_iq.valide() is False and iq_publie.lire()["ventes_total"] == R["ventes_total"]
# une page retouchee par un deploiement : la copie du serveur ne sert plus... puis est refaite sans refaire le test
meta(empreinte=bonne["empreinte"], sources="vieille")
assert auto_iq.valide() is False and auto_iq.fichier("site_accueil.html") == os.path.join(UI, "site_accueil.html")
assert auto_iq.republier_si_besoin() is True and auto_iq.valide() is True and auto_iq.meta()["sources"] == auto_iq._sources()
assert auto_iq.historique()[-1].get("republie") is True
# un test plus recent dans le depot (refait a la main, pousse) passe avant celui du serveur
meta(le="2020-01-01")
assert auto_iq.valide() is False
meta(le=R2["le"])
assert auto_iq.valide() is True
# l'interrupteur
os.environ["LR_SITE_TEST"] = "0"
auto_iq._MEMO["valide"] = (None, False)
assert auto_iq.valide() is False and auto_iq.fichier("slabiq_tests.json") == os.path.join(UI, "slabiq_tests.json") and auto_iq.tick() == {}
os.environ.pop("LR_SITE_TEST")
auto_iq._MEMO["valide"] = (None, False)

# -- tick : quand le test se lance
lances = []
class FauxPopen:
    def __init__(self, a, **k):
        lances.append(a)
vrai, subprocess.Popen = subprocess.Popen, FauxPopen
libre = [5000.0]
auto_iq._mo_libres = lambda: libre[0]
def tick(maint):
    lances.clear()
    for f in (auto_iq._verrou(),):
        try: os.remove(f)
        except OSError: pass
    return auto_iq.tick(maint), len(lances)
N = datetime(2026, 12, 6, 10, 5)
auto_iq._ecrire_json(auto_iq._hist_chemin(), {"essais": []})
assert tick(N.replace(hour=15))[1] == 0, "seulement la nuit"
r, n = tick(N)
assert n == 1 and r["lance"] == "oui" and lances[0][-1] == "lancer"
# deja fait cette semaine : rien ; une semaine plus tard : oui
auto_iq._hist_ajouter({"le": N.isoformat(), "ok": True})
assert tick(N + timedelta(days=3))[1] == 0 and tick(N + timedelta(days=7, minutes=1))[1] == 1
# pas assez de memoire. 16 dec 2026 (p223) : d'abord on DEMANDE la place (les processus se remplacent a leur moment calme),
# sans rien noter ; si ca n'a pas suffi a l'heure suivante, c'est note, et on reessaie (2 refus par nuit au plus)
import recyclage
libre[0] = 900.0
M = N + timedelta(days=7, minutes=1)
r, n = tick(M)
assert n == 0 and r["lance"] == "place demandee" and not [x for x in auto_iq.historique() if x.get("memoire")], r
assert recyclage.lire()["place"]["pour"] == "site" and recyclage.lire()["place"]["libre_mo"] == 900
r, n = tick(M.replace(hour=11))                                # une heure plus tard : la demande s'etend au worker
assert n == 0 and r["lance"] == "place demandee" and recyclage.lire()["place"]["worker"] is True
r, n = tick(M.replace(hour=11, minute=30))
assert n == 0 and r["lance"] == "memoire" and auto_iq.historique()[-1]["memoire"] is True
assert tick(M.replace(hour=11, minute=45))[1] == 0 and len([x for x in auto_iq.historique() if x.get("memoire")]) == 2
assert tick(M.replace(hour=11, minute=50))[0] == {} , "3e essai de la nuit : on attend"
st = auto_iq.statut()
assert st["bloque"] is True and st["bloque_memoire"] is True and st["dernier_ok_le"] == N.isoformat()
libre[0] = 5000.0
assert tick(M + timedelta(days=1))[1] == 1
# pendant que le Score SlabCoach reapprend : jamais deux gros calculs en meme temps
import score_appris
open(score_appris._verrou_fichier(), "w").write("1")
assert tick(M + timedelta(days=1))[1] == 0
os.remove(score_appris._verrou_fichier())
subprocess.Popen = vrai

# -- l'export des ventes du serveur : le meme format que l'export de l'admin (titre, prix, le, q, id)
import base_ventes, gzip
base_ventes.noter("mcdavid young guns", [{"titre": "2015-16 UD Young Guns\tConnor McDavid", "prix": 900.5, "le": "2026-11-01",
                                          "url": "https://www.ebay.com/itm/123456789012?hash=x"},
                                         {"titre": "Sans lien", "prix": 5, "le": "2026-11-02"}], sport="hockey")
dest = os.path.join(comptes.DONNEES, "v.tsv.gz")
assert auto_iq.exporter_ventes(dest, bloc=1) == 2
L = gzip.open(dest, "rt", encoding="utf-8").read().split("\n")
assert L[0] == "titre\tprix\tle\tq\tid" and L[1] == "2015-16 UD Young Guns Connor McDavid\t900.5\t2026-11-01\tmcdavid young guns\t123456789012", L[:3]
assert L[2].endswith("\tmcdavid young guns\t") and L[2].startswith("Sans lien\t5.0\t2026-11-02")
print("ok")
