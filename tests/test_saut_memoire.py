"""5 dec 2026 : le serveur a atteint sa limite de memoire et Render l'a redemarre, sans qu'on sache quelle tache de fond
avait gonfle. Le journal le dira la prochaine fois (server._saut_memoire) ; ce test verifie la ligne, sans lancer le serveur."""
import os, sys, tempfile, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("LOCKERROOM_DONNEES", tempfile.mkdtemp())
os.environ["LOCKERROOM_TACHES"] = "0"
import server
cadres = sys._current_frames()
noms = {t.ident: t.name for t in threading.enumerate()}
assert server._saut_memoire(2000, 2050, cadres, noms, seuil=120) is None, "une petite hausse : rien"
assert server._saut_memoire(None, 2050, cadres, noms, seuil=120) is None and server._saut_memoire(2000, 2600, cadres, noms, seuil=0) is None
l = server._saut_memoire(2000, 2600, cadres, noms, seuil=120)
assert l.startswith("Memoire : +600 Mo d'un coup (processus 2600 Mo") and "test_saut_memoire.py" in l and "[MainThread]" in l, l
assert server._saut_memoire(2000, 2600, cadres, noms, seuil=120, moi=threading.get_ident()).endswith("· "), "le fil du gardien ne se cite pas lui-meme"
assert len(l) < 1700 and (server._rss_mo() or 1) > 0
print("ok")
