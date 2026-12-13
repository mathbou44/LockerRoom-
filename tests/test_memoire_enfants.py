"""12 dec 2026 (Mathieu : « ca prend enormement trop de temps loader les deals... 5 minutes de 92 a 100 % » ; le serveur etait a
4,0 Go sur 4,1 depuis le matin, apres une journee de marche). Deux calculs de fond roulaient encore dans un fil du serveur et
gardaient leur memoire : les tendances du marche (une fois l'heure) et la liste « A grader ». Ils roulent dans un enfant."""
import json, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
import comptes
comptes.DONNEES = os.environ["LOCKERROOM_DONNEES"]
comptes.MULTI = False
import enfant, marche, a_grader, lockerroom

# 1. enfant.fil : le seuil de memoire propre a une passe (les tendances partent avec 500 Mo libres, pas 1 100)
libre = [800.0]
enfant._mo_libres = lambda: libre[0]
lances = []
class _P:
    pid, returncode = 1, 0
    def __init__(self, cmd, **k): lances.append(cmd[-3:-1])
    def wait(self, timeout=None): return 0
_vrai_popen, _vrai_actif = enfant.subprocess.Popen, enfant.actif
enfant.subprocess.Popen, enfant.actif = _P, (lambda: True)
finis = []
assert enfant.fil(lambda: None, "t1", "enfant", "tendances_enfant", fin=lambda: finis.append(1), mo_min=enfant.TENDANCES_MO) == "enfant"
for _ in range(50):
    if finis: break
    time.sleep(0.05)
assert finis == [1] and lances == [["enfant", "tendances_enfant"]], (finis, lances)       # 800 Mo libres : assez pour celle-ci
assert enfant.TENDANCES_MO == 500 and enfant.MO_LIBRES_MIN >= 1100
enfant.subprocess.Popen, enfant.actif = _vrai_popen, _vrai_actif

# 2. les tendances : l'enfant ecrit le fichier, le serveur le relit ; plus jamais marche.tendances() dans un fil du serveur
os.environ["LR_ENFANTS"] = "0"                      # ici : le repli sur un fil (meme chemin, meme fichier)
appels = []
marche.tendances = lambda: (appels.append(1), {"ok": True, "hausses": [{"nom": "x"}], "baisses": [], "plus_vendues": []})[1]
enfant.tendances_enfant()                           # ce que fait l'enfant
g = json.load(open(os.path.join(comptes.DONNEES, "tendances_cache.json"), encoding="utf-8"))
assert g["v"]["hausses"] == [{"nom": "x"}] and time.time() - g["le"] < 5 and appels == [1]
api = lockerroom.Api(os.path.join(comptes.DONNEES, "m.db"))
lockerroom.comps_permis = lambda a: True
lockerroom.Api._DEMARRE = time.time() - 3600
T = lockerroom.Api._TENDANCES
T.update(v=None, le=0.0, calcul=False, essai_le=0)
os.remove(os.path.join(comptes.DONNEES, "tendances_cache.json"))
r = api.tendances()
for _ in range(100):
    if not T.get("calcul"): break
    time.sleep(0.05)
assert T["v"] and T["v"]["hausses"] == [{"nom": "x"}] and T["le"] > 0 and not T["calcul"], T
assert api.tendances()["hausses"] == [{"nom": "x"}]
# un essai rate n'est pas retente avant 10 minutes ; la derniere version reste servie
marche.tendances = lambda: (_ for _ in ()).throw(RuntimeError("panne"))
T["le"] = time.time() - 4000
n0 = len(appels)
assert api.tendances()["hausses"] == [{"nom": "x"}]
for _ in range(100):
    if not T.get("calcul"): break
    time.sleep(0.05)
assert not T["calcul"] and time.time() - T["essai_le"] < 5
assert api.tendances()["hausses"] == [{"nom": "x"}] and not T.get("calcul")                 # pas relance tout de suite
_src = open(lockerroom.__file__, encoding="utf-8").read()
assert '_enf.fil(refaire, "tendances", "enfant", "tendances_enfant", fin=fini, mo_min=_enf.TENDANCES_MO)' in _src
assert 'name="tendances").start()' not in _src
print("OK tendances dans un enfant")

# 3. « A grader » : dans un enfant aussi ; l'enfant fait le calcul sur place
_srca = open(a_grader.__file__, encoding="utf-8").read()
assert 'enfant.fil(tache, "a-grader", __name__, "lancer", fin=lambda: ETAT.update(en_cours=False, texte=None))' in _srca
assert 'name="a-grader").start()' not in _srca
faits = []
a_grader.calculer = lambda: faits.append(1)
os.environ["LR_DANS_ENFANT"] = "1"
assert a_grader.lancer() == {"ok": True, "lancee": True} and faits == [1] and not a_grader.ETAT["en_cours"]
del os.environ["LR_DANS_ENFANT"]
assert a_grader.lancer()["ok"]
for _ in range(100):
    if len(faits) == 2 and not a_grader.ETAT["en_cours"]: break
    time.sleep(0.05)
assert faits == [1, 1] and not a_grader.ETAT["en_cours"]
print("OK a grader dans un enfant")
