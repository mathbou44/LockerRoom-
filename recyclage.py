"""
SLABCOACH - aucun processus du serveur ne garde sa memoire pour toujours (12 dec 2026).

Mathieu : « Il ne faut absolument pas que ca arrive quand l'application est sortie. [...] C'est capital. »

Le constat (Render, 11-12 dec) : le serveur demarre a 2,3 Go, monte a 4,0 Go sur 4,1 en 20 heures et y reste ; a ce niveau
chaque lecture de fichier attend le disque, le Radar prend 5 minutes (deals_liste : 69 s dans vendues._archives0). Deux
processus vivent tant que le serveur vit, et Python ne rend presque rien au systeme (voir enfant.py) :
  - le MAITRE de gunicorn, ou roulaient toutes les taches de fond : 297 Mo au depart, 1 065 Mo apres une heure, 1 808 Mo
    apres une journee ;
  - le WORKER, qui repond aux clients : 611 Mo, puis 1 877 Mo apres une journee.
Sortir un gros calcul dans un enfant (enfant.py) regle CE calcul ; le prochain qu'on n'a pas vu remplit la memoire pareil.

Le remede, pour de bon : plus aucun processus qui grossit n'est eternel.
  1. Les taches de fond ne roulent plus dans le maitre de gunicorn : il lance `python taches_fond.py`, un processus a part
     (les memes fils, le meme code : les deux se parlaient deja seulement par le disque). Le maitre ne fait plus rien : il ne
     grossit plus. Si le processus des taches s'arrete, le maitre le relance.
  2. Le processus des taches se remplace lui-meme quand il depasse son plafond : il sort, le maitre en lance un neuf. Aucun
     client ne le voit (il ne repond a personne).
  3. Le worker se remplace quand il depasse le sien : il finit les requetes en cours, sort, et gunicorn en demarre un neuf
     (copie du maitre, qui est petit et sans fils). Les requetes qui arrivent pendant ces 2-3 secondes attendent dans la
     file, aucune n'est refusee. Il choisit un moment ou personne n'utilise l'app (aucune requete depuis 3 minutes), sauf au
     plafond dur.
Deux plafonds par processus : « doux » (on attend un moment calme, au plus un remplacement aux 2 heures) et « dur » (tout de
suite). Et une urgence : serveur a 92 % et plus sans enfant en cours -> le processus de plus de 900 Mo se remplace.

LR_TACHES_SEPAREES=0 : tout comme avant (les taches dans le maitre, aucun remplacement). Si le processus a part ne tient pas
(3 arrets de suite en moins de 2 minutes), le maitre reprend les taches lui-meme, comme avant, et le dit dans le journal.
Windows / le PC de Mathieu : rien ne change.
"""
import json
import os
import signal
import subprocess
import sys
import threading
import time

ICI = os.path.dirname(os.path.abspath(__file__))


def _nb(nom, defaut):
    try:
        return float(os.environ.get(nom) or defaut)
    except ValueError:
        return float(defaut)


# Mesures du 11-12 dec : les taches ~1 050 Mo une heure apres le depart (archives des ventes, modele, catalogue), le worker
# entre 1 000 et 1 300 Mo sans les tendances (pas encore mesure : d'ou son plafond doux un peu plus haut). Un enfant prend
# jusqu'a 950 Mo et ne part qu'avec 1 100 Mo libres. Au pire, avant qu'un remplacement passe : maitre 50 + taches 1 700 +
# worker 1 750 = 3 500 Mo sur 4 096.
SEUILS = {"taches": (_nb("LR_TACHES_DOUX_MO", 1300), _nb("LR_TACHES_DUR_MO", 1700)),
          "worker": (_nb("LR_WORKER_DOUX_MO", 1400), _nb("LR_WORKER_DUR_MO", 1750))}
URGENCE_PCT = _nb("LR_RECYCLE_URGENCE", 0.92)
URGENCE_MO = _nb("LR_RECYCLE_URGENCE_MO", 900)
AGE_MIN_S = _nb("LR_RECYCLE_AGE_S", 600)          # un processus neuf finit de se rechauffer avant d'etre juge
ENTRE_DOUX_S = _nb("LR_RECYCLE_ENTRE_S", 7200)    # au plus un remplacement « doux » aux 2 heures par processus
CALME_API_S = _nb("LR_RECYCLE_CALME_S", 180)      # personne dans l'app depuis 3 minutes
VERIF_S = _nb("LR_RECYCLE_VERIF_S", 20)
PATIENCE_S = _nb("LR_RECYCLE_PATIENCE_S", 600)    # calme cote clients mais un fil travaille encore : on attend au plus 10 min
SORTIE_MAX_S = _nb("LR_RECYCLE_SORTIE_S", 20)     # le worker qui sort : au plus 20 s pour finir les requetes en cours
ETAT = {"pid": None, "repli": False, "lances": 0}


def separe():
    return (os.environ.get("LR_TACHES_SEPAREES", "1") != "0" and sys.platform.startswith("linux")
            and os.environ.get("LR_DANS_ENFANT") != "1")


def dans_taches():
    return os.environ.get("LR_PROCESSUS") == "taches"


def rss_mo():
    try:
        with open("/proc/self/status") as f:
            return next(int(l.split()[1]) // 1024 for l in f if l.startswith("VmRSS"))
    except (OSError, StopIteration, ValueError):
        return None


def niveau():
    """La part de la limite du serveur vraiment prise (0 a 1), ou None si on ne le sait pas."""
    try:
        import admin
        m = admin.memoire()
        pris, lim = m.get("reel_mo") or m.get("conteneur_mo"), m.get("limite_mo")
        return (pris / lim) if pris and lim else None
    except Exception:
        return None


def enfant_en_cours():
    """Un enfant (enfant.py) roule-t-il dans le serveur, lance par n'importe quel processus ? Sa memoire est passagere."""
    try:
        for p in os.listdir("/proc"):
            if p.isdigit():
                try:
                    with open(f"/proc/{p}/cmdline", "rb") as f:
                        if b"enfant.py" in f.read(600):
                            return True
                except OSError:
                    pass
    except OSError:
        pass
    return False


_AU_REPOS = ("server.py", "recyclage.py", "taches_fond.py")


def occupes(cadres, noms, moi=None):
    """Les fils qui travaillent (fonction pure : testee). Un fil est au repos quand il n'est dans aucun fichier de l'app
    (un fil de gunicorn qui attend) ou que sa fonction la plus profonde est dans server.py (les boucles de fond y dorment
    entre deux passes). Des qu'il est entre dans un module de l'app (deals, vendues, ebay_compte...), il travaille ; un fil
    qui surveille un enfant aussi."""
    r = []
    for tid, fr in cadres.items():
        if tid == moi:
            continue
        f = fr
        while f is not None:
            ch = f.f_code.co_filename
            if ch.startswith(ICI) and "site-packages" not in ch:
                if os.path.basename(ch) not in _AU_REPOS:
                    r.append(str(noms.get(tid, tid)))
                break
            f = f.f_back
    return r


def decision(role, rss, niv, age_s, depuis_doux_s, calme, enfant=False):
    """Faut-il remplacer ce processus ? (fonction pure : testee) -> None, ("dur", raison), ("doux", raison) : c'est le moment,
    ou ("attendre", raison) : plafond doux depasse, on attend un moment calme."""
    doux, dur = SEUILS[role]
    if rss is None or age_s < AGE_MIN_S:
        return None
    if rss >= dur:
        return ("dur", f"{rss} Mo, plafond {dur:.0f}")
    if niv is not None and niv >= URGENCE_PCT and rss >= URGENCE_MO and not enfant:
        return ("dur", f"serveur a {niv * 100:.0f} %, ce processus {rss} Mo")
    if rss >= doux:
        if depuis_doux_s is not None and depuis_doux_s < ENTRE_DOUX_S:
            return None
        r = f"{rss} Mo, plafond doux {doux:.0f}"
        return ("doux", r) if calme else ("attendre", r)
    return None


# -- le carnet : qui a ete remplace, quand, pourquoi (sur le disque : les processus se succedent) ----------------------------
def _chemin():
    import comptes
    return os.path.join(comptes.DONNEES, "recyclages.json")


def lire():
    try:
        with open(_chemin(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire(d):
    try:
        ch = _chemin()
        tmp = f"{ch}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, ch)
    except OSError:
        pass


def noter(role, genre, raison, rss):
    d = lire()
    e = {"role": role, "genre": genre, "raison": raison, "mo": rss, "le": time.time(), "pid": os.getpid()}
    d[role] = e
    d["journal"] = ((d.get("journal") or []) + [e])[-40:]
    _ecrire(d)


def depuis_doux(role):
    e = lire().get(role) or {}
    return (time.time() - float(e.get("le") or 0)) if e.get("genre") == "doux" and e.get("le") else None


# -- 1. le maitre : lance le processus des taches, le relance quand il sort ----------------------------------------------------
def superviser(repli, commande=None, pause_s=2.0, courte_s=120.0):
    """`repli` : ce qu'on fait si le processus a part ne tient pas (les taches dans ce processus-ci, comme avant)."""
    def boucle():
        courts = 0
        while True:
            t0 = time.time()
            try:
                env = dict(os.environ, LR_PROCESSUS="taches")
                env["PYTHONPATH"] = ICI + os.pathsep + env.get("PYTHONPATH", "")
                p = subprocess.Popen(commande or [sys.executable, os.path.join(ICI, "taches_fond.py")], cwd=ICI, env=env)
                ETAT["pid"], ETAT["lances"] = p.pid, ETAT["lances"] + 1
                p.wait()
            except Exception as e:
                print("Taches de fond : lancement impossible : " + repr(e)[:160], flush=True)
            vie = time.time() - t0
            courts = courts + 1 if vie < courte_s else 0
            if courts >= 3:
                ETAT["repli"], ETAT["pid"] = True, None
                print("Taches de fond : le processus a part ne tient pas (3 arrets de suite en moins de "
                      f"{courte_s:.0f} s) : les taches roulent dans le serveur, comme avant", flush=True)
                d = lire()
                d["repli"] = time.time()
                _ecrire(d)
                try:
                    repli()
                except Exception as e:
                    print("Taches de fond : " + repr(e)[:200], flush=True)
                return
            if vie < courte_s:
                print(f"Taches de fond : le processus s'est arrete apres {vie:.0f} s, relance", flush=True)
            time.sleep(pause_s if vie >= courte_s else min(15.0, pause_s * 5))
    d = lire()
    if d.pop("repli", None):
        _ecrire(d)
    f = threading.Thread(target=boucle, daemon=True, name="taches-superviseur")
    f.start()
    return f


# -- 2. le processus des taches : se remplace lui-meme -------------------------------------------------------------------------
def priorite_taches():
    """Les taches passent apres les clients (priorite un peu plus basse) et, si la memoire manque malgre tout, le systeme
    arrete ce processus-ci (relance tout de suite par le maitre) avant celui qui repond aux clients."""
    try:
        os.nice(5)
    except OSError:
        pass
    try:
        with open("/proc/self/oom_score_adj", "w") as f:
            f.write("500")
    except OSError:
        pass


def _sortir(role, genre, raison, rss):
    noter(role, genre, raison, rss)
    print(f"Memoire : le processus {'des taches de fond' if role == 'taches' else 'qui repond aux clients'} se remplace "
          f"({raison} ; {'moment calme' if genre == 'doux' else 'tout de suite'})", flush=True)


def boucle_taches(parent, sortir=None):
    """Le fil principal de taches_fond.py : si le maitre est parti on sort ; au plafond de memoire on sort (il nous relance)."""
    sortir = sortir or (lambda: os._exit(0))
    debut, calmes, dernier = time.time(), 0, 0.0
    while True:
        time.sleep(min(2.0, VERIF_S))
        if os.getppid() != parent:
            print("Taches de fond : le serveur est parti, arret", flush=True)
            return sortir()
        if time.time() - dernier < VERIF_S:
            continue
        dernier = time.time()
        try:
            import enfant
            mien = bool(enfant._EN_COURS)
            occ = occupes(sys._current_frames(), {t.ident: t.name for t in threading.enumerate()}, moi=threading.get_ident())
            calmes = 0 if (occ or mien) else calmes + 1
            rss = rss_mo()
            d = decision("taches", rss, niveau(), time.time() - debut, depuis_doux("taches"), calmes >= 2,
                         enfant=mien or enfant_en_cours())
            if d and d[0] in ("dur", "doux"):
                _sortir("taches", d[0], d[1], rss)
                return sortir()
        except Exception as e:
            print("Memoire (taches) : " + repr(e)[:200], flush=True)


# -- 3. le worker : se remplace quand personne n'utilise l'app -----------------------------------------------------------------
def sous_gunicorn():
    return os.environ.get("SERVER_SOFTWARE", "").startswith("gunicorn")


def _quitter_worker():
    """gunicorn : le worker cesse d'accepter, finit les requetes en cours (au plus 30 s) et sort ; le maitre en lance un neuf."""
    os.kill(os.getpid(), signal.SIGTERM)
    time.sleep(SORTIE_MAX_S)
    os._exit(0)                                   # une requete qui ne finit pas ne retient pas le remplacement


def surveiller_worker(en_vol, derniere_api, quitter=None):
    """Lance par la premiere requete du worker (server._worker_assurer). `en_vol()` : les requetes de l'API en cours ;
    `derniere_api()` : l'heure de la derniere."""
    if not (separe() and (quitter or sous_gunicorn())):
        return None
    quitter = quitter or _quitter_worker

    def boucle():
        debut, calmes, patience = time.time(), 0, None
        while True:
            time.sleep(VERIF_S)
            try:
                if lire().get("repli"):           # les taches roulent dans le maitre : en faire une copie serait risque
                    continue
                import enfant
                mien = bool(enfant._EN_COURS)
                calme_api = en_vol() == 0 and time.time() - derniere_api() >= CALME_API_S
                occ = occupes(sys._current_frames(), {t.ident: t.name for t in threading.enumerate()}, moi=threading.get_ident())
                calmes = calmes + 1 if (calme_api and not occ and not mien) else 0
                if calme_api and patience is None:
                    patience = time.time()
                elif not calme_api:
                    patience = None
                calme = calmes >= 2 or (calme_api and patience is not None and time.time() - patience >= PATIENCE_S)
                rss = rss_mo()
                d = decision("worker", rss, niveau(), time.time() - debut, depuis_doux("worker"), calme,
                             enfant=mien or enfant_en_cours())
                if not d or d[0] == "attendre":
                    continue
                if d[0] == "dur":                 # tout de suite, mais sans couper une requete : on lui laisse une minute
                    t0 = time.time()
                    while en_vol() > 0 and time.time() - t0 < 60:
                        time.sleep(0.5)
                _sortir("worker", d[0], d[1], rss)
                return quitter()
            except Exception as e:
                print("Memoire (worker) : " + repr(e)[:200], flush=True)
    f = threading.Thread(target=boucle, daemon=True, name="memoire-worker")
    f.start()
    return f
