"""12 dec 2026 (Mathieu : « Il ne faut absolument pas que ca arrive quand l'application est sortie. C'est capital. ») : le
serveur montait a 4,0 Go sur 4,1 en une journee parce que deux processus vivaient pour toujours en gardant leur memoire.
Maintenant (recyclage.py) : les taches de fond roulent dans un processus a part que le maitre relance, et ce processus comme
celui qui repond aux clients se remplacent au-dessus de leur plafond. Ici : les regles, le superviseur, et un vrai gunicorn."""
import json, os, signal, socket, subprocess, sys, tempfile, threading, time, urllib.request
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ICI)
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
for k in [k for k in os.environ if k.startswith("LR_RECYCLE") or k.startswith("LR_TACHES_") or k.startswith("LR_WORKER_")]:
    del os.environ[k]
import comptes
comptes.DONNEES = os.environ["LOCKERROOM_DONNEES"]
import recyclage as R

# 1. les plafonds : rien avant 10 minutes de vie, rien sous le plafond doux, « dur » tout de suite
assert R.SEUILS == {"taches": (1300, 1700), "worker": (1400, 1750)} and R.AGE_MIN_S == 600 and R.ENTRE_DOUX_S == 7200
D = R.decision
assert D("taches", 1650, 0.5, 300, None, True) is None                      # trop jeune : il finit de se rechauffer
assert D("taches", 1250, 0.6, 3600, None, True) is None                     # sous le plafond
assert D("taches", 1350, 0.6, 3600, None, True)[0] == "doux"                # au-dessus, moment calme : il se remplace
assert D("taches", 1350, 0.6, 3600, None, False)[0] == "attendre"           # au-dessus, mais il travaille : on attend
assert D("taches", 1350, 0.6, 3600, 1800, True) is None                     # deja remplace il y a 30 min : pas de boucle
assert D("taches", 1350, 0.6, 3600, 7300, True)[0] == "doux"
assert D("worker", 1760, 0.6, 3600, 60, False)[0] == "dur"                  # plafond dur : meme occupe, meme remplace tantot
assert D("worker", 950, 0.93, 3600, None, False)[0] == "dur"                # urgence : serveur a 93 %, ce processus est gros
assert D("worker", 950, 0.93, 3600, None, False, enfant=True) is None       # ... sauf si c'est un enfant qui passe
assert D("worker", 700, 0.95, 3600, None, True) is None                     # petit processus : le remplacer ne rendrait rien
assert D("worker", None, 0.95, 3600, None, True) is None
# la somme au pire tient dans le serveur : maitre (250) + les deux plafonds durs < 4 096 Mo, avec de la marge
assert 250 + R.SEUILS["taches"][1] + R.SEUILS["worker"][1] <= 3700

# 2. « qui travaille ? » : une boucle qui dort dans server.py est au repos ; un fil entre dans un module de l'app travaille
def _cadre(*fichiers):
    """Un faux cadre d'appel : le plus profond en premier."""
    class C: pass
    class F: pass
    f = None
    for ch in reversed(fichiers):
        g = F(); g.f_code = C(); g.f_code.co_filename = ch; g.f_back = f; f = g
    return f
lib = "/usr/lib/python3/threading.py"
cadres = {1: _cadre(lib, os.path.join(ICI, "server.py")),                                 # time.sleep dans _watch_boucle
          2: _cadre(lib, os.path.join(ICI, "reseau.py"), os.path.join(ICI, "server.py")), # _ebay_auto en plein appel a eBay
          3: _cadre(lib, "/x/site-packages/gunicorn/workers/gthread.py"),                 # un fil de gunicorn qui attend
          4: _cadre(lib, os.path.join(ICI, "enfant.py")),                                 # surveille un enfant en cours
          5: _cadre(os.path.join(ICI, "recyclage.py"))}
assert R.occupes(cadres, {2: "ebay", 4: "enfant-valeurs"}, moi=5) == ["ebay", "enfant-valeurs"]
assert R.occupes({1: cadres[1], 3: cadres[3]}, {}) == []

# 3. le carnet sur le disque : le processus suivant sait quand le precedent a ete remplace
assert R.depuis_doux("taches") is None
R.noter("taches", "doux", "1350 Mo", 1350)
R.noter("worker", "dur", "1750 Mo", 1750)
assert 0 <= R.depuis_doux("taches") < 5 and R.depuis_doux("worker") is None     # un « dur » ne retarde pas le prochain
assert [e["role"] for e in R.lire()["journal"]] == ["taches", "worker"]

# 3b. 16 dec 2026 (p223) : « fais de la place ». Le Score SlabCoach ne reapprenait plus (1 539 Mo libres la nuit, il en faut
#     1 700) : un calcul de la nuit qui manque de place la demande, et les processus se remplacent a leur moment calme.
PL = {"pour": "score"}
assert D("taches", 900, 0.6, 3600, None, True, place=PL)[0] == "place"       # sous son plafond doux, mais la place est demandee
assert D("taches", 900, 0.6, 3600, None, False, place=PL)[0] == "attendre"   # ... jamais en plein travail
assert D("taches", 900, 0.6, 3600, 60, True, place=PL)[0] == "place"         # un « doux » recent ne l'empeche pas
assert D("worker", 650, 0.6, 3600, None, True, place=PL) is None             # petit : il ne rendrait presque rien
assert D("worker", 900, 0.6, 300, None, True, place=PL) is None              # neuf : il finit de se rechauffer
assert D("worker", 1760, 0.6, 3600, None, False, place=PL)[0] == "dur" and D("taches", 900, 0.6, 3600, None, True) is None
T = time.time()
assert R.place_demandee("taches", T) is None and R.place_pour("score", T) is False
assert R.faire_place("score", 1539.4, T) is True
p = R.lire()["place"]
assert p["pour"] == "score" and p["libre_mo"] == 1539 and p["jusqua"] == T + 1800
assert R.place_demandee("taches", T + 30)["pour"] == "score"
assert R.place_demandee("worker", T + 30) is None, "1re demande : le processus des taches seulement (un worker neuf est froid)"
assert R.place_pour("score", T + 60) and not R.place_pour("site", T + 60)
assert R.faire_place("score", 1500, T + 300) is True and R.lire()["place"]["le"] == T, "moins de 10 min : on lui laisse le temps"
assert R.place_demandee("taches", T + 1900) is None and not R.place_pour("score", T + 1900), "une demande vaut 30 minutes"
R.noter("taches", "place", "900 Mo", 900)                                     # le processus des taches s'est remplace pour elle
assert R.place_demandee("taches", T + 60) is None, "jamais deux fois de suite"
# une heure plus tard ca n'a pas suffi : la demande s'etend au worker ; une 3e fois : l'appelant note son refus
assert R.faire_place("score", 1500, T + 3600) is True and R.lire()["place"]["worker"] is True
assert R.place_demandee("worker", T + 3620)["pour"] == "score" and R.place_demandee("taches", T + 3620) is None
assert R.faire_place("score", 1500, T + 3900) is True, "moins de 10 min"
assert R.faire_place("score", 1500, T + 7200) is False, "les deux ont ete demandes et ca n'a pas suffi"
assert R.faire_place("site", 1600, T + 3600 + 3 * 3600 + 5) is True and R.lire()["place"]["pour"] == "site" and R.lire()["place"]["worker"] is False
assert R.place_demandee("taches", T + 3 * 3600 + 20 + 3600) is not None, "3 heures plus tard, une nouvelle demande compte de nouveau"
_d = R.lire(); _d["repli"] = True; R._ecrire(_d)
assert R.faire_place("score", 1000, T + 9 * 3600) is False, "les taches dans le maitre : rien a remplacer"
_d = R.lire(); _d.pop("repli"); _d.pop("place"); _d["journal"] = [e for e in _d["journal"] if e["genre"] != "place"]; _d["taches"] = _d["journal"][0]; R._ecrire(_d)

# 4. le superviseur (dans le maitre) : il relance le processus quand il sort ; s'il ne tient pas, les taches reviennent ici
if sys.platform.startswith("linux"):
    assert R.separe()
    os.environ["LR_TACHES_SEPAREES"] = "0"
    assert not R.separe()
    del os.environ["LR_TACHES_SEPAREES"]
    marque = os.path.join(comptes.DONNEES, "vies.txt")
    cmd = [sys.executable, "-c", f"import os; open({marque!r}, 'a').write(os.environ.get('LR_PROCESSUS', '?') + chr(10))"]
    replis = []
    R.superviser(lambda: replis.append(1), commande=cmd, pause_s=0.05, courte_s=0.0)       # courte_s=0 : jamais « trop court »
    t0 = time.time()
    while time.time() - t0 < 20 and (not os.path.exists(marque) or len(open(marque).read().split()) < 4):
        time.sleep(0.05)
    vies = open(marque).read().split()
    assert len(vies) >= 4 and set(vies) == {"taches"} and not replis, (vies, replis)       # relance a chaque sortie
    # ... un processus qui meurt tout de suite, 3 fois de suite : repli (les taches dans le serveur, comme avant), une fois
    replis2 = []
    f = R.superviser(lambda: replis2.append(1), commande=[sys.executable, "-c", "raise SystemExit(1)"], pause_s=0.01, courte_s=60.0)
    f.join(timeout=20)
    assert replis2 == [1] and not f.is_alive() and R.ETAT["repli"] and R.lire().get("repli")
    R.ETAT["repli"] = False

    # 5. le processus des taches : il sort si le maitre est parti, et au plafond (le maitre le relance)
    R.VERIF_S = 0.05
    sorties = []
    R.boucle_taches(parent=-1, sortir=lambda: sorties.append("orphelin"))
    assert sorties == ["orphelin"]
    R.rss_mo, R.niveau, R.enfant_en_cours = (lambda: 1800), (lambda: 0.5), (lambda: False)
    R.AGE_MIN_S = 0
    R.boucle_taches(parent=os.getppid(), sortir=lambda: sorties.append("plafond"))
    assert sorties[-1] == "plafond" and R.lire()["taches"]["genre"] == "dur"

    # 6. le worker : il attend que personne n'utilise l'app (plafond doux), ne coupe pas une requete (plafond dur)
    d = R.lire(); d.pop("repli", None); d.pop("worker", None); R._ecrire(d)
    R.rss_mo = lambda: 1500
    R.CALME_API_S = 0.3
    _vrai_occupes = R.occupes
    R.occupes = lambda *a, **k: []                                       # (ici le fil principal du test « travaille » toujours)
    vol, derniere, quitte = [1], [time.time()], []
    f = R.surveiller_worker(lambda: vol[0], lambda: derniere[0], quitter=lambda: quitte.append(time.time()))
    time.sleep(0.6)
    assert not quitte                                                    # une requete en cours : il attend
    vol[0] = 0
    derniere[0] = time.time()
    f.join(timeout=10)
    assert quitte and quitte[0] - derniere[0] >= 0.3 and R.lire()["worker"]["genre"] == "doux"
    # ... personne dans l'app mais un fil de fond travaille sans arret : on attend PATIENCE_S, pas plus
    R.occupes = _vrai_occupes
    d = R.lire(); d.pop("worker", None); R._ecrire(d)
    R.PATIENCE_S = 0.5
    quitte3, t0 = [], time.time()
    f = R.surveiller_worker(lambda: 0, lambda: 0.0, quitter=lambda: quitte3.append(time.time()))
    f.join(timeout=10)
    assert quitte3 and quitte3[0] - t0 >= 0.5, quitte3
    # 6b. 16 dec 2026 (p223) : sous leur plafond doux, les deux processus se remplacent quand un calcul de la nuit demande de la
    #     place, a leur moment calme, et une seule fois par demande
    d = R.lire(); d.pop("worker", None); d.pop("place", None); d["journal"] = []; R._ecrire(d)
    R.rss_mo = lambda: 900
    R.occupes = lambda *a, **k: []
    quitte4 = []
    f = R.surveiller_worker(lambda: 0, lambda: 0.0, quitter=lambda: quitte4.append(1))
    time.sleep(0.6)
    assert not quitte4, "900 Mo, sous le plafond doux : il reste"
    assert R.faire_place("score", 1539) is True
    sorties.clear()
    R.boucle_taches(parent=os.getppid(), sortir=lambda: sorties.append("place"))
    assert sorties == ["place"] and R.lire()["taches"]["genre"] == "place" and "place demandee pour score" in R.lire()["taches"]["raison"]
    time.sleep(0.5)
    assert not quitte4, "1re demande : le worker reste (il serait froid pour le premier client du matin)"
    _d = R.lire(); _d["place"]["le"] -= 3600; R._ecrire(_d)                # une heure plus tard, ca n'a pas suffi
    assert R.faire_place("score", 1500) is True and R.lire()["place"]["worker"] is True
    f.join(timeout=10)
    assert quitte4 and R.lire()["worker"]["genre"] == "place"
    quitte5 = []
    R.surveiller_worker(lambda: 0, lambda: 0.0, quitter=lambda: quitte5.append(1))
    time.sleep(0.8)
    assert not quitte5, "le worker neuf ne se remplace pas une 2e fois pour la meme demande"
    R.occupes = _vrai_occupes
    # ... les taches roulent dans le maitre (repli) : le worker ne se remplace pas (une copie d'un maitre qui travaille)
    d = R.lire(); d["repli"] = time.time(); d.pop("worker", None); R._ecrire(d)
    quitte2 = []
    R.surveiller_worker(lambda: 0, lambda: 0.0, quitter=lambda: quitte2.append(1))
    time.sleep(0.8)
    assert not quitte2
    # ... hors de gunicorn (le PC, les tests) ou LR_TACHES_SEPAREES=0 : aucune surveillance
    assert R.surveiller_worker(lambda: 0, lambda: 0.0) is None

    # 7. un vrai gunicorn : le worker qui se remplace finit la requete en cours, et le suivant repond (aucune requete perdue)
    try:
        import gunicorn  # noqa: F401
        vrai = True
    except ImportError:
        vrai = False
    if vrai:
        rep = tempfile.mkdtemp()
        open(os.path.join(rep, "mini.py"), "w").write(f'''
import os, sys, threading, time
sys.path.insert(0, {ICI!r})
from flask import Flask
import recyclage
app = Flask(__name__)
@app.route("/pid")
def pid(): return str(os.getpid())
@app.route("/lent")
def lent():
    time.sleep(3); return "fini " + str(os.getpid())
@app.route("/remplace")
def remplace():
    threading.Thread(target=recyclage._quitter_worker, daemon=True).start(); return "ok"
''')
        s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
        env = dict(os.environ, PYTHONPATH=rep, LR_RECYCLE_SORTIE_S="15")
        g = subprocess.Popen([sys.executable, "-m", "gunicorn", "-w", "1", "--threads", "4", "--graceful-timeout", "30", "--preload",
                              "-b", f"127.0.0.1:{port}", "mini:app"], cwd=rep, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            def lire_url(ch, delai=20):
                return urllib.request.urlopen(f"http://127.0.0.1:{port}{ch}", timeout=delai).read().decode()
            t0, p1 = time.time(), None
            while time.time() - t0 < 20 and p1 is None:
                try:
                    p1 = lire_url("/pid", 2)
                except Exception:
                    time.sleep(0.2)
            assert p1, "gunicorn ne demarre pas"
            lent = []
            fl = threading.Thread(target=lambda: lent.append(lire_url("/lent")))
            fl.start()
            time.sleep(0.5)
            assert lire_url("/remplace") == "ok"
            t1 = time.time()
            p2 = lire_url("/pid")                               # arrive pendant le remplacement : attend, n'est pas refusee
            fl.join(timeout=20)
            assert lent == ["fini " + p1], lent                 # la requete en cours a ete servie au complet par l'ancien
            assert p2 != p1 and time.time() - t1 < 12, (p1, p2, time.time() - t1)
            print(f"OK vrai gunicorn : worker {p1} -> {p2} en {time.time() - t1:.1f} s, requete en cours servie")
        finally:
            g.send_signal(signal.SIGTERM)
            try:
                g.wait(timeout=20)
            except subprocess.TimeoutExpired:
                g.kill()

# 8. le serveur : les taches a part seulement sur le serveur heberge ; la derniere requete de l'app est notee
src = open(os.path.join(ICI, "server.py"), encoding="utf-8").read()
assert "_recyclage.superviser(demarrer_taches)" in src and "_DERNIERE_API[0] = time.time()" in src
assert "recyclage.surveiller_worker(lambda: len(_EN_VOL), lambda: _DERNIERE_API[0])" in src
tf = open(os.path.join(ICI, "taches_fond.py"), encoding="utf-8").read()
assert "server.demarrer_taches()" in tf and "recyclage.boucle_taches(parent)" in tf and 'os.environ["LR_PROCESSUS"] = "taches"' in tf
print("OK recyclage")
