"""
SLABCOACH - les gros calculs de fond roulent dans un processus a part (5 dec 2026).

Mathieu : « 135 $ US par mois, ca commence a etre tres cher » -> on reste a 4 Go et on fait maigrir l'app.

Le constat (journaux Render du 5 dec) : le processus des taches de fond (le maitre de gunicorn) monte de 1,5 a 2,65 Go,
le serveur touche sa limite de 4 Go et Render le redemarre. Mesure sur une copie des archives (1,97 M de ventes) : lire un
an de ventes (`base_ventes.ventes_titres`) prend 650 Mo, les valeurs 870 Mo, la cote marche 300 Mo... et Python ne REND
presque rien au systeme quand le calcul est fini (627 Mo restent pris apres `ventes_titres`, meme le resultat efface). Le
processus garde donc pour toujours le plus gros calcul qu'il a fait, et deux calculs qui se croisent s'additionnent.

Le remede, sans toucher aux calculs : chaque « passe » lourde roulait dans un FIL du serveur ; elle roule maintenant dans
un processus enfant qui meurt a la fin : toute sa memoire revient au systeme. Un seul enfant a la fois (plus jamais deux
gros calculs empiles), seulement s'il reste assez de memoire libre, et le systeme arrete l'enfant avant l'app si la
memoire manque. Les resultats passaient deja par le disque (les fichiers que `lire()` relit) : rien d'autre ne change.

Dans un module :      enfant.fil(tache, "types-cartes", __name__, "passe_si_besoin", fin=...)
  - dans le serveur : lance `python enfant.py <module> <fonction>` ; l'enfant rappelle la meme fonction, qui arrive ici
    et execute `tache` sur place ; `fin()` est appele dans le serveur quand l'enfant a fini (ou n'a pas pu partir) ;
  - LR_ENFANTS=0, Windows, ou lancement impossible : un fil, comme avant.
"""
import json
import os
import subprocess
import sys
import threading
import time

ICI = os.path.dirname(os.path.abspath(__file__))
# Pics mesures le 5 dec (1,97 M de ventes) : types de cartes 937 Mo, joueurs cles 884, marche des joueurs 974, valeurs 872,
# sets cultes 664, cote marche 302. Sous 1 100 Mo libres, l'enfant attend (il serait arrete par le systeme en cours de route).
MO_LIBRES_MIN = float(os.environ.get("LR_ENFANT_MO", "1100"))
ATTENTE_MAX_S = int(os.environ.get("LR_ENFANT_ATTENTE_S", "1800"))  # ... au plus 30 minutes, puis on reessaie a la prochaine passe
DUREE_MAX_S = int(os.environ.get("LR_ENFANT_DUREE_S", "10800"))     # un enfant qui tourne encore apres 3 heures est arrete
_UN_A_LA_FOIS = threading.Lock()
_EN_COURS = set()
_EN_COURS_V = threading.Lock()
JOURNAL = []                                                         # les 30 derniers (pour l'admin et les tests)


def dans_enfant():
    return os.environ.get("LR_DANS_ENFANT") == "1"


def actif():
    return os.environ.get("LR_ENFANTS", "1") != "0" and sys.platform.startswith("linux")


def _mo_libres():
    try:
        import score_appris
        return score_appris._mo_libres()
    except Exception:
        return None


def _noter(e):
    JOURNAL.append(e)
    del JOURNAL[:-30]


def fil(tache, nom, module, fonction, fin=None, kwargs=None, mo_min=None):
    """Remplace `threading.Thread(target=tache, daemon=True, name=nom).start()`. -> "enfant", "fil", "ici" ou "deja".
    `mo_min` : la memoire libre qu'il faut a CETTE passe pour partir (MO_LIBRES_MIN sinon, le pic des plus grosses)."""
    if dans_enfant():                       # nous SOMMES l'enfant : le travail se fait ici, maintenant
        tache()
        return "ici"
    cle = (module, fonction)
    with _EN_COURS_V:
        if cle in _EN_COURS:                # deja lance (il attend peut-etre son tour) : pas de doublon
            return "deja"
        _EN_COURS.add(cle)

    def liberer():
        with _EN_COURS_V:
            _EN_COURS.discard(cle)

    if not actif():
        def comme_avant():
            try:
                tache()
            finally:
                liberer()
        threading.Thread(target=comme_avant, daemon=True, name=nom).start()
        return "fil"

    def surveiller():
        e = {"nom": nom, "module": module, "debut": time.time(), "ok": False}
        try:
            with _UN_A_LA_FOIS:
                t0 = time.time()
                while True:                 # assez de memoire libre pour partir ?
                    libre = _mo_libres()
                    if libre is None or libre >= (MO_LIBRES_MIN if mo_min is None else mo_min):
                        break
                    if time.time() - t0 > ATTENTE_MAX_S:
                        e["raison"] = f"memoire libre insuffisante ({int(libre)} Mo)"
                        print(f"Enfant {nom} : remis a plus tard, {e['raison']}", flush=True)
                        return
                    time.sleep(30)
                env = dict(os.environ, LR_DANS_ENFANT="1", LOCKERROOM_TACHES="0")
                env["PYTHONPATH"] = ICI + os.pathsep + env.get("PYTHONPATH", "")
                p = subprocess.Popen([sys.executable, os.path.join(ICI, "enfant.py"), module, fonction, json.dumps(kwargs or {})],
                                     cwd=ICI, env=env, start_new_session=True, preexec_fn=_avant)
                e["pid"] = p.pid
                try:
                    p.wait(timeout=DUREE_MAX_S)
                except subprocess.TimeoutExpired:
                    p.kill()
                    e["raison"] = "trop long : arrete"
                    print(f"Enfant {nom} : arrete apres {DUREE_MAX_S} s", flush=True)
                e["code"] = p.returncode
                e["ok"] = p.returncode == 0
                if p.returncode not in (0, None) and not e.get("raison"):
                    e["raison"] = f"code {p.returncode}"
                    print(f"Enfant {nom} : termine avec le code {p.returncode}" + (" (arrete par le systeme : memoire)" if p.returncode == -9 else ""), flush=True)
        except Exception as ex:             # impossible de lancer un processus : le travail se fait quand meme, dans un fil
            e["raison"] = "repli sur un fil : " + repr(ex)[:120]
            print(f"Enfant {nom} : {e['raison']}", flush=True)
            try:
                tache()
                e["ok"] = True
            except Exception as ex2:
                print(f"Enfant {nom} : " + repr(ex2)[:200], flush=True)
            return
        finally:
            e["s"] = round(time.time() - e["debut"], 1)
            _noter(e)
            liberer()
            if fin:
                try:
                    fin()
                except Exception:
                    pass
    threading.Thread(target=surveiller, daemon=True, name="enfant-" + nom).start()
    return "enfant"


def sets_cultes_si_besoin():
    """Les sets cultes de la semaine (pic mesure : 664 Mo), dans un enfant. La regle « est-ce du ? » est celle de
    sets_cultes.recalculer_si_besoin, recopiee ici : sets_cultes.py fait partie de l'empreinte des regles de SlabIQ
    (empreinte_iq), y changer une ligne perimerait les tests publies du site."""
    import sets_cultes
    if time.time() - float((sets_cultes._appris() or {}).get("le") or 0) < 7 * 86400:
        return False
    fil(sets_cultes.recalculer, "sets-cultes", "enfant", "sets_cultes_si_besoin")
    return True


TENDANCES_MO = float(os.environ.get("LR_TENDANCES_MO", "500"))


def tendances_passe():
    """12 dec 2026 (Mathieu : « 5 minutes de 92 a 100 %... ca fait aucun bon sens » ; serveur a 4,0 Go sur 4,1) : les tendances
    du marche lisent toute la base des ventes une fois l'heure, dans un fil du serveur. Journaux du 11-12 dec : +193, +233 puis
    +140 Mo « d'un coup » a ce calcul, jamais rendus ; le serveur passe de 611 Mo a 1,9 Go en un jour. Le calcul roule
    maintenant dans un enfant, ecrit tendances_cache.json, et le serveur relit ce fichier (lockerroom.Api.tendances)."""
    def tache():
        import comptes
        import marche
        v = marche.tendances()
        ch = os.path.join(comptes.DONNEES, "tendances_cache.json")
        tmp = ch + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"le": time.time(), "v": v}, f, ensure_ascii=False)
        os.replace(tmp, ch)
    return tache


def tendances_enfant():
    """L'entree de l'enfant (`python enfant.py enfant tendances_enfant`) : le calcul, ici, puis le fichier."""
    tendances_passe()()


def _avant():
    """Dans l'enfant, avant de demarrer : il passe apres l'app (priorite basse) et, si la memoire manque, c'est lui que le
    systeme arrete en premier."""
    try:
        os.nice(10)
    except OSError:
        pass
    try:
        with open("/proc/self/oom_score_adj", "w") as f:
            f.write("900")
    except OSError:
        pass


if __name__ == "__main__":
    # python enfant.py <module> <fonction> [kwargs en JSON] : la fonction « si besoin » du module, rappelee dans ce processus
    os.environ["LR_DANS_ENFANT"] = "1"
    sys.path.insert(0, ICI)
    import importlib
    _m = importlib.import_module(sys.argv[1])
    _k = json.loads(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3] else {}
    getattr(_m, sys.argv[2])(**_k)
