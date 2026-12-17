"""16 dec 2026 (p224, Mathieu, la fiche d'un deal Shesterkin Premier Auto Patch /35 : « ca prend 30 secondes avant que les comps
apparaissent, c'est inacceptable »). Le journal du serveur : /api/annonce_detail 31,6 s, dont 23 s dans deals._archives_joueur.
La cle primaire (q, cle) ne porte pas la date : pour « les ventes de ce joueur depuis 90 jours », SQLite allait lire sur le
disque CHAQUE vente du joueur, de toute sa vie. Avec un index (q, le), la date se lit dans l'index. Ici : l'index se construit
une fois, la nuit, sans rien changer aux ventes rendues ; une base neuve l'a tout de suite ; une base sans l'index marche comme
avant. Aucun reseau."""
import os, sys, sqlite3, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
import comptes
comptes.DONNEES = os.environ["LOCKERROOM_DONNEES"]
from datetime import datetime, timedelta
import base_ventes as B, deals

CH = os.path.join(comptes.DONNEES, "base_ventes.sqlite")
N = datetime(2026, 12, 16, 18, 31)
jour = lambda n: (N - timedelta(days=n)).strftime("%Y-%m-%d")

def plan(c, sql, args):
    return " | ".join(r[3] for r in c.execute("EXPLAIN QUERY PLAN " + sql, args))

# 1. la base du serveur d'aujourd'hui : faite AVANT ce changement, donc sans l'index, et deja pleine
c = sqlite3.connect(CH)
c.execute("CREATE TABLE ventes (q TEXT, cle TEXT, titre TEXT, prix REAL, le TEXT, photo TEXT, url TEXT, offre INTEGER, vu_le TEXT, PRIMARY KEY (q, cle))")
c.execute("CREATE INDEX ventes_le ON ventes (le)")
L = []
for i in range(600):                                   # Shesterkin : 600 ventes sur 400 jours, sous 3 recherches
    L.append((("igor shesterkin premier acetate auto patch", "igor shesterkin young guns", "igor shesterkin")[i % 3], f"s{i}",
              f"2023-24 Upper Deck Premier Igor Shesterkin Star Auto Patch /35 no {i}", 50.0 + i % 40, jour(i * 400 // 600), "p", "u", 0, jour(0)))
for i in range(900):                                   # d'autres joueurs
    L.append((("igor larionov base", "connor bedard young guns", "ilya sorokin")[i % 3], f"a{i}", f"autre carte {i}", 9.0, jour(i % 300), "p", "u", 0, jour(0)))
L.append(("igor shesterkin", "gratuit", "vente a 0 $", 0.0, jour(3), "p", "u", 0, jour(0)))
c.executemany("INSERT INTO ventes VALUES (?,?,?,?,?,?,?,?,?)", L); c.commit(); c.close()
assert not B.index_joueur_present(), "la base d'avant n'a pas l'index"
cib = {"joueur": "Igor Shesterkin"}
avant = deals._archives_joueur(cib, N)
attendu = sorted((jour(i * 400 // 600), 50.0 + i % 40, f"s{i}") for i in range(600) if jour(i * 400 // 600) >= jour(deals.ARCHIVES_J))
assert [(v[0], v[1], v[2]) for v in avant] == attendu and 100 < len(avant) < 200, len(avant)
assert all(v[5].startswith("2023-24 Upper Deck Premier Igor Shesterkin") for v in avant), "ni un autre joueur, ni la vente a 0 $"

# 2. l'index ne se construit que la nuit (5 h et 6 h UTC), et pas pendant que le Score reapprend
journal = []
log = lambda *a, **k: journal.append(a[0])
assert B.INDEX_HEURES == (5, 6) and B.index_joueur_si_besoin(N, log=log) == {"attend": "la nuit"} and not journal
import score_appris
open(score_appris._verrou_fichier(), "w").write("1")
assert B.index_joueur_si_besoin(N.replace(hour=5), log=log) == {"attend": "le Score reapprend"}
os.remove(score_appris._verrou_fichier())
vrai = B.INDEX_LIBRE_MIN_MO
B.INDEX_LIBRE_MIN_MO = 10**9                           # un disque presque plein : on attend, et on le dit
assert B.index_joueur_si_besoin(N.replace(hour=5), log=log) == {"attend": "disque"} and "remis a plus tard" in journal[-1]
B.INDEX_LIBRE_MIN_MO = vrai
r = B.index_joueur_si_besoin(N.replace(hour=6), log=log)
assert r["fait"] is True and "index (q, le) construit" in journal[-1], (r, journal)
assert B.index_joueur_present() and B.index_joueur_si_besoin(N.replace(hour=6), log=log) == {"deja": True}

# 3. memes ventes qu'avant, mais la date se lit maintenant dans l'index (plus un aller au disque par vieille vente)
deals._MEME.clear()
apres = deals._archives_joueur(cib, N)
assert apres == avant and len(apres) == len(attendu)
c = sqlite3.connect(CH)
p = plan(c, "SELECT cle, prix, le, photo, url, titre FROM ventes INDEXED BY ventes_q_le WHERE q >= ? AND q < ? AND le >= ?", ("igor shesterkin", "igor shesterkin{", jour(90)))
assert "ventes_q_le" in p, p
c.close()
# la memoire de 30 minutes par joueur : la 2e fiche du meme joueur ne relit rien
t = time.time(); assert deals._archives_joueur(cib, N) is apres and time.time() - t < 0.05

# 4. la base remplacee par une copie SANS l'index pendant que le serveur roule (une sauvegarde remise) : comme avant, sans erreur
c = sqlite3.connect(CH); c.execute("DROP INDEX ventes_q_le"); c.commit(); c.close()
deals._MEME.clear()
assert B._INDEX_VU and deals._archives_joueur(cib, N) == avant and not B.index_joueur_present()

# 5. une base neuve (les tests, une nouvelle installation, un autre sport) a l'index des sa creation
os.remove(CH); B._FAITES.clear(); B._INDEX_VU.clear()
B._cx().close()
assert B.index_joueur_present(), "une base neuve : l'index est la tout de suite"
# ... et server.py le demande chaque heure au processus des taches
src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "server.py"), encoding="utf-8").read()
assert "_bv_ix.index_joueur_si_besoin()" in src
print("OK index (q, le) : memes ventes, construit la nuit ;", len(apres), "ventes recentes sur 600")
