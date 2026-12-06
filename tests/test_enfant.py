"""5 dec 2026 (Mathieu : « 135 $ US par mois, c'est tres cher » -> on fait maigrir l'app) : les gros calculs de fond roulent
dans un processus enfant qui rend toute sa memoire en finissant (enfant.py), un seul a la fois. Ce test lance de VRAIS
enfants avec un petit module de travail ; aucun reseau."""
import os, sys, tempfile, time, json
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ICI)
D = tempfile.mkdtemp()
os.environ["LOCKERROOM_DONNEES"] = D
os.environ.pop("LR_DANS_ENFANT", None)
os.environ.pop("LR_ENFANTS", None)
import enfant

# un module de travail : sa « passe » ecrit qui l'a faite (le numero du processus) et prend un peu de memoire
with open(os.path.join(D, "faux_travail.py"), "w") as f:
    f.write('''
import os, json, time, enfant
D = os.environ["LOCKERROOM_DONNEES"]
ETAT = {"en_cours": False, "fins": 0}
def si_besoin(forcer=False, nom="a", dormir=0.0):
    if os.path.exists(os.path.join(D, nom + ".json")) and not forcer:
        return None
    ETAT["en_cours"] = True
    def tache():
        gros = [str(i) * 20 for i in range(400000)]            # ~40 Mo que le serveur ne doit jamais porter
        time.sleep(dormir)
        with open(os.path.join(D, nom + ".json"), "w") as f:
            json.dump({"pid": os.getpid(), "n": len(gros), "enfant": enfant.dans_enfant(), "le": time.time()}, f)
    def fin():
        ETAT["en_cours"] = False; ETAT["fins"] += 1
    return enfant.fil(tache, "faux-" + nom, __name__, "si_besoin", fin=fin, kwargs={"forcer": forcer, "nom": nom, "dormir": dormir})
''')
sys.path.insert(0, D)
os.environ["PYTHONPATH"] = D + os.pathsep + os.environ.get("PYTHONPATH", "")
import shutil
shutil.copyfile(os.path.join(D, "faux_travail.py"), os.path.join(D, "faux_travail2.py"))      # une AUTRE passe (un autre module)
import faux_travail as ft
import faux_travail2 as ft2
lire = lambda nom: json.load(open(os.path.join(D, nom + ".json")))
def attendre(cond, s=30):
    t0 = time.time()
    while not cond() and time.time() - t0 < s:
        time.sleep(0.05)
    assert cond(), "pas fini a temps"

if enfant.actif():
    enfant._mo_libres = lambda: 5000.0
    # 1. le travail se fait dans un AUTRE processus ; « fin » est appele dans le serveur
    assert ft.si_besoin() == "enfant"
    assert ft.si_besoin() == "deja", "la meme passe ne se lance pas deux fois"
    attendre(lambda: ft.ETAT["fins"] == 1)
    r = lire("a")
    assert r["pid"] != os.getpid() and r["enfant"] is True and r["n"] == 400000, r
    assert ft.ETAT["en_cours"] is False and enfant.JOURNAL[-1]["ok"] is True and enfant.JOURNAL[-1]["code"] == 0
    assert ft.si_besoin() is None, "deja fait : la decision reste dans le serveur (le fichier sur le disque)"
    # 2. un seul enfant a la fois : deux passes lourdes ne s'empilent jamais
    assert ft.si_besoin(nom="b", dormir=0.6) == "enfant" and ft2.si_besoin(nom="c", dormir=0.6) == "enfant"
    attendre(lambda: ft.ETAT["fins"] == 2 and ft2.ETAT["fins"] == 1)
    b, c = lire("b"), lire("c")
    assert abs(b["le"] - c["le"]) >= 0.55, ("l'un apres l'autre", b["le"], c["le"])
    # 3. « forcer » (le bouton de l'admin) arrive jusqu'a l'enfant
    avant = lire("a")["le"]
    assert ft.si_besoin(forcer=True) == "enfant"
    attendre(lambda: ft.ETAT["fins"] == 3)
    assert lire("a")["le"] > avant
    # 4. pas assez de memoire libre : l'enfant attend, puis abandonne (la prochaine passe reessaiera) ; rien n'est lance
    enfant._mo_libres = lambda: 100.0
    enfant.ATTENTE_MAX_S = 0
    os.remove(os.path.join(D, "b.json"))
    assert ft.si_besoin(nom="b") == "enfant"
    attendre(lambda: ft.ETAT["fins"] == 4)
    assert not os.path.exists(os.path.join(D, "b.json")) and "memoire" in enfant.JOURNAL[-1]["raison"] and ft.ETAT["en_cours"] is False
    enfant._mo_libres = lambda: 5000.0

# 5. l'interrupteur (et Windows) : un fil, comme avant, dans CE processus
os.environ["LR_ENFANTS"] = "0"
assert enfant.actif() is False
for n in ("a", "b"):
    try: os.remove(os.path.join(D, n + ".json"))
    except OSError: pass
assert ft.si_besoin() == "fil"
attendre(lambda: os.path.exists(os.path.join(D, "a.json")) and os.path.getsize(os.path.join(D, "a.json")) > 10)
time.sleep(0.1)
assert lire("a")["pid"] == os.getpid() and lire("a")["enfant"] is False
os.environ.pop("LR_ENFANTS")

# 6. dans l'enfant lui-meme : le travail se fait sur place (pas d'enfant d'enfant)
os.environ["LR_DANS_ENFANT"] = "1"
fait = []
assert enfant.fil(lambda: fait.append(1), "x", "m", "f") == "ici" and fait == [1]
os.environ.pop("LR_DANS_ENFANT")

# 7. les passes lourdes passent bien par enfant.fil (et plus par un fil du serveur)
for m in ("types_cartes", "marche_cles", "marche_joueurs", "cote_marche", "valeurs_maj"):
    s = open(os.path.join(ICI, m + ".py"), encoding="utf-8").read()
    assert "enfant.fil(" in s, m
# validation_iq.py et sets_cultes.py font partie de l'empreinte des regles de SlabIQ (empreinte_iq) : y toucher perimerait les
# tests publies du site ; les sets cultes passent par enfant.sets_cultes_si_besoin (la meme regle, le meme calcul)
for m in ("validation_iq", "sets_cultes"):
    assert "enfant" not in open(os.path.join(ICI, m + ".py"), encoding="utf-8").read(), m
assert "_enf_.sets_cultes_si_besoin()" in open(os.path.join(ICI, "server.py"), encoding="utf-8").read()
import sets_cultes
lances = []
sets_cultes._MEM.update(t=time.time(), d={"le": time.time() - 3600})
assert enfant.sets_cultes_si_besoin() is False, "fait il y a une heure : rien"
sets_cultes._MEM.update(t=time.time(), d={"le": time.time() - 8 * 86400})
os.environ["LR_DANS_ENFANT"] = "1"                    # comme dans l'enfant : le calcul part sur place
vrai, sets_cultes.recalculer = sets_cultes.recalculer, lambda: lances.append(1)
assert enfant.sets_cultes_si_besoin() is True and lances == [1]
sets_cultes.recalculer = vrai
os.environ.pop("LR_DANS_ENFANT")
import empreinte_iq
assert json.load(open(os.path.join(ICI, "ui", "slabiq_tests.json"), encoding="utf-8"))["empreinte"] == empreinte_iq.empreinte()
print("ok")
