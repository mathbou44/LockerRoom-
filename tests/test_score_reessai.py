"""5 dec 2026 : le Score SlabCoach n'apprenait plus depuis le 24 nov. Le serveur exigeait 2 000 Mo libres (il en restait
~1 300) et chaque refus coutait 3 jours d'attente (27 nov, 30 nov, 4 dec). Maintenant : un refus « memoire » se reessaie aux
heures suivantes de la nuit ; on n'apprend que sur les ventes que la memoire permet (les plus recentes, lues seules) ; un
gardien arrete l'apprentissage si l'app a besoin de la memoire. Le garde-fou de precision ne change pas. Aucun reseau."""
import os, sys, tempfile, sqlite3, subprocess, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
import comptes
comptes.DONNEES = os.environ["LOCKERROOM_DONNEES"]
from datetime import datetime, timedelta
import score_appris as sa

assert sa.MO_LIBRES_MIN >= 1700, "le plancher couvre le pic mesure et la reserve de l'app (plantages des 13 et 14 nov)"
# la memoire prevue colle a la mesure du 5 dec (90 000 ventes = ~1 150 Mo) et laisse a l'app sa reserve
assert 90000 * sa.MO_PAR_VENTE + 230 >= 1150 and sa.MO_MARGE >= 230 + 300 and sa.MO_ARRET >= 150
assert sa.HEURES_NUIT == (7, 8, 9) and sa.REAPPRENDRE_J == 3

sa._mo_libres = lambda: 3000.0                    # (16 dec 2026 : le serveur regarde la place AVANT de lancer)
lances = []
class FauxPopen:
    def __init__(self, a, **k):
        lances.append(a)
sa_popen, subprocess.Popen = subprocess.Popen, FauxPopen
sa.present = lambda: False
N = datetime(2026, 12, 6, 7, 5)                     # une heure de la nuit
mem = lambda j, h=7: {"le": (N - timedelta(days=j)).replace(hour=h).isoformat(), "ventes": 0, "accepte": False,
                      "raison": "memoire libre insuffisante (1305 Mo) : l'ancien modele reste"}

def essayer(maint):
    lances.clear()
    try:
        os.remove(sa._verrou_fichier())
    except OSError:
        pass
    return sa.taches_si_besoin(maint), len(lances)

# l'historique du vrai serveur : appris le 24 nov, refuse le 27, le 30 et le 4 dec -> on relance des la nuit suivante
sa._hist_ajouter({"le": "2026-11-24T09:16:32", "ventes": 147127, "accepte": True, "mesure": {"precision": 0.923}})
for j in ("2026-11-27T09:43:39", "2026-11-30T09:47:50", "2026-12-04T07:16:18"):
    sa._hist_ajouter({"le": j, "ventes": 0, "accepte": False, "raison": "memoire libre insuffisante (1305 Mo) : l'ancien modele reste"})
r, n = essayer(N)
assert n == 1 and r.get("reapprendre") == "lance", (r, n)
assert lances[0][-1] == "reapprendre"
# hors des heures de la nuit : rien
assert essayer(N.replace(hour=15))[1] == 0
# le verrou d'un apprentissage en cours : pas de deuxieme
sa.taches_si_besoin(N); lances.clear()
assert sa.taches_si_besoin(N.replace(hour=8)) .get("reapprendre") is None and not lances
# refuse a 7 h : reessaye a 8 h, puis a 9 h ; au 3e refus de la nuit, on attend la nuit suivante
sa._hist_ajouter({"le": N.isoformat(), "ventes": 0, "accepte": False, "memoire": True, "raison": "memoire libre insuffisante (900 Mo, il en faut 1200)"})
assert essayer(N.replace(hour=8))[1] == 1
sa._hist_ajouter({"le": N.replace(hour=8).isoformat(), "ventes": 0, "accepte": False, "memoire": True, "raison": "arrete en cours de route"})
assert essayer(N.replace(hour=9))[1] == 1
sa._hist_ajouter({"le": N.replace(hour=9).isoformat(), "ventes": 0, "accepte": False, "memoire": True, "raison": "memoire"})
assert essayer(N.replace(hour=9, minute=50))[1] == 0
assert essayer((N + timedelta(days=1)).replace(hour=7))[1] == 1, "la nuit suivante, on reessaie"
# un essai qui a VRAIMENT appris (accepte, ou refuse par le garde-fou de precision) : 3 jours d'attente, comme avant
sa._hist_ajouter({"le": (N + timedelta(days=1)).isoformat(), "ventes": 120000, "accepte": False, "mesure": {"precision": 0.90},
                  "raison": "precision 0.9 sous le seuil 0.913 : l'ancien modele reste"})
assert essayer(N + timedelta(days=2))[1] == 0 and essayer(N + timedelta(days=3))[1] == 0
assert essayer(N + timedelta(days=4, minutes=5))[1] == 1

# 16 dec 2026 (p223, la tuile rouge de Mathieu : « has not retrained in 3 days, 1539 Mo, il en faut 1700 ») : la nuit, quand
# la place manque, on la DEMANDE (les deux processus qui grossissent se remplacent a leur moment calme) : rien n'est lance,
# rien n'est note ; le processus neuf, quelques minutes plus tard, trouve la place et lance.
import recyclage
assert recyclage.separe() or not sys.platform.startswith("linux")
if recyclage.separe():
    nb = lambda: len(sa.historique()["essais"])
    P = N + timedelta(days=10)
    sa._mo_libres = lambda: 1539.0
    h0 = nb()
    r, n = essayer(P)
    assert n == 0 and r["reapprendre"] == "place demandee" and nb() == h0, (r, n)
    pl = recyclage.lire()["place"]
    assert pl["pour"] == "score" and pl["libre_mo"] == 1539 and pl["le"] == P.timestamp()
    r, n = essayer(P + timedelta(minutes=4))          # le processus neuf repasse : l'autre n'a pas encore fini de sortir
    assert n == 0 and r["reapprendre"] == "place demandee" and nb() == h0
    sa._mo_libres = lambda: 2450.0
    r, n = essayer(P + timedelta(minutes=5))
    assert n == 1 and r["reapprendre"] == "lance", (r, n)
    # une nuit ou la place ne suffit pas : a 8 h la demande s'etend au processus qui repond aux clients ; a 9 h le refus est note
    P2 = P + timedelta(days=1)
    sa._mo_libres = lambda: 1400.0
    assert essayer(P2)[0]["reapprendre"] == "place demandee" and nb() == h0 and recyclage.lire()["place"]["worker"] is False
    assert essayer(P2.replace(hour=8))[0]["reapprendre"] == "place demandee" and nb() == h0 and recyclage.lire()["place"]["worker"] is True
    r, n = essayer(P2.replace(hour=9))
    assert n == 0 and r["reapprendre"] == "memoire" and nb() == h0 + 1, r
    e = sa.historique()["essais"][-1]
    assert e["memoire"] is True and e["libre_mo"] == 1400 and "il en faut 1700" in e["raison"] and sa.statut()["bloque_memoire"] is True
    # la place demandee a la derniere minute de la nuit : le processus neuf lance meme si 10 h vient de sonner ; sans demande : non
    P3 = (P + timedelta(days=2)).replace(hour=9, minute=56)
    assert essayer(P3)[0]["reapprendre"] == "place demandee"
    sa._mo_libres = lambda: 2450.0
    assert essayer(P3 + timedelta(minutes=8))[1] == 1, "10 h 04, la place demandee a 9 h 56 vaut encore"
    assert essayer(P3 + timedelta(minutes=45))[1] == 0, "10 h 41 : la demande ne vaut plus, on attend la nuit suivante"
    # les taches dans le maitre (repli) : rien a remplacer, le refus est note tout de suite, comme avant
    os.environ["LR_TACHES_SEPAREES"] = "0"
    sa._mo_libres = lambda: 1400.0
    h1 = nb()
    r, n = essayer((P + timedelta(days=3)).replace(hour=7))
    assert n == 0 and r["reapprendre"] == "memoire" and nb() == h1 + 1
    del os.environ["LR_TACHES_SEPAREES"]
    for x in range(nb() - h0):                        # (la suite du test relit l'historique d'avant)
        hh = sa.historique(); hh["essais"].pop()
        with open(sa._hist_chemin(), "w") as f:
            __import__("json").dump(hh, f)
sa._mo_libres = lambda: 3000.0
subprocess.Popen = sa_popen

# le statut pour le tableau « Donnees »
st = sa.statut()
assert st["dernier_accepte_le"] == "2026-11-24T09:16:32" and st["bloque_memoire"] is False and st["dernier_essai"]["mesure"]["precision"] == 0.90

# reapprendre : sous le plancher, rien n'est charge et le refus porte le drapeau « memoire »
sa._mo_libres = lambda: 800.0
lu = []
sa._ventes_base = lambda *a, **k: lu.append((a, k)) or []
e = sa.reapprendre()
assert e["accepte"] is False and e["memoire"] is True and e["libre_mo"] == 800 and not lu, e
assert sa._refus_memoire(e) and sa._refus_memoire(mem(1)) and not sa._refus_memoire({"accepte": False, "raison": "precision 0.9 sous le seuil"})
# au-dessus : seules les ventes que la memoire permet sont demandees (les plus recentes), jamais les 365 jours entiers
sa._mo_libres = lambda: 1300.0                    # le serveur d'aujourd'hui (4 Go) : refuse, sans rien charger
e = sa.reapprendre()
assert e["memoire"] is True and not lu, e
sa._mo_libres = lambda: 1800.0
e = sa.reapprendre()
assert len(lu) == 1 and lu[0][1]["max_n"] == int((1800 - sa.MO_MARGE) / sa.MO_PAR_VENTE) and 100000 <= lu[0][1]["max_n"] <= 120000, lu
assert e["accepte"] is False and "pas assez de ventes" in e["raison"] and e["ventes_max"] == lu[0][1]["max_n"] and not sa._refus_memoire(e)
# 16 dec 2026 (p223) : apres un remplacement il reste beaucoup de place, mais les processus neufs regrossissent : on ne compte
# jamais plus que 55 % de la limite du serveur (4 Go -> 157 000 ventes), pour que l'app garde de quoi regrossir a cote
sa._limite_mo = lambda: 4096.0
sa._mo_libres = lambda: 2900.0
lu.clear(); sa.reapprendre()
assert sa.MO_COMPTE_PART == 0.55 and lu[0][1]["max_n"] == int((0.55 * 4096 - sa.MO_MARGE) / sa.MO_PAR_VENTE) == 157409, lu
sa._mo_libres = lambda: 1800.0                    # sous ce plafond : rien ne change
lu.clear(); sa.reapprendre()
assert lu[0][1]["max_n"] == int((1800 - sa.MO_MARGE) / sa.MO_PAR_VENTE)
sa._limite_mo = lambda: 8192.0
sa._mo_libres = lambda: 5300.0                    # un serveur de 8 Go : toutes les ventes prevues
lu.clear(); sa.reapprendre()
assert lu[0][1]["max_n"] == sa.MAX_VENTES, "avec 8 Go, toutes les ventes prevues"

# _ventes_base(max_n) : les plus recentes d'abord, dedoublees
import importlib
importlib.reload(sa)
c = sqlite3.connect(os.path.join(comptes.DONNEES, "base_ventes.sqlite"))
c.execute("CREATE TABLE ventes (q TEXT, cle TEXT, titre TEXT, prix REAL, le TEXT, photo TEXT, url TEXT, offre INTEGER, vu_le TEXT, PRIMARY KEY (q, cle))")
for i in range(40):
    for q in ("a", "b"):                              # la meme vente sous deux recherches
        c.execute("INSERT INTO ventes VALUES (?,?,?,?,?,?,?,?,?)", (q, str(i), f"Carte {i}", 10.0 + i, f"2026-11-{i % 28 + 1:02d}", None, None, 0, "x"))
c.commit(); c.close()
tout = sa._ventes_base("2026-01-01", "2027-01-01")
assert len(tout) == 40
rec = sa._ventes_base("2026-01-01", "2027-01-01", max_n=10)
assert len(rec) == 10 and min(x[2] for x in rec) >= sorted(x[2] for x in tout)[-10], rec

# le gardien : sous MO_ARRET, il note l'arret et appelle l'arret (os._exit dans le vrai processus)
arrets = []
sa._mo_libres = lambda: 50.0
sa._gardien_memoire(arret=arrets.append, pause=0.05)
time.sleep(0.4)
assert arrets == [3], arrets
h = sa.historique()["essais"][-1]
assert h["memoire"] is True and "arrêté en cours de route" in h["raison"] and h["libre_mo"] == 50
print("ok")
