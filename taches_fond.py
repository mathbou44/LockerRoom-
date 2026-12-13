"""
SLABCOACH - le processus des taches de fond (12 dec 2026). Voir recyclage.py.

Lance par le serveur (le maitre de gunicorn) : `python taches_fond.py`. Il fait ce que le maitre faisait lui-meme : les
boucles de server.demarrer_taches() (chasseur de deals, valeurs, eBay, watchlist, moment YG...). Rien d'autre ne change :
ces taches et le processus qui repond aux clients se parlaient deja seulement par le disque. La difference : ce processus-ci
peut etre remplace (recyclage.boucle_taches) des que sa memoire depasse son plafond, sans qu'aucun client le voie.
"""
import os
import sys

os.environ["LR_PROCESSUS"] = "taches"
ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)


def principal():
    import recyclage
    parent = os.getppid()
    recyclage.priorite_taches()
    import server
    print(f"Taches de fond : processus a part (pid {os.getpid()}, lance par {parent})", flush=True)
    server.demarrer_taches()
    server._gardien_assurer()
    recyclage.boucle_taches(parent)


if __name__ == "__main__":
    try:
        principal()
    except BaseException as e:                      # jamais les codes 3 et 4 : gunicorn les lit comme « ne demarre pas »
        if not isinstance(e, SystemExit):
            print("Taches de fond : arret sur une erreur : " + repr(e)[:300], flush=True)
        os._exit(0 if isinstance(e, SystemExit) and not e.code else 1)
