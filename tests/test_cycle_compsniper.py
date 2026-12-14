"""14 dec 2026 (Mathieu, capture de CompSniper : « 50,000 / 50,000 · Used up · resets Dec 22 » ; il achete 10 000 credits, puis :
« il faut juste s'assurer qu'on ne bust pas apres le 22 »). Le forfait se renouvelle le 22 ; notre compteur repartait a zero le
1er. Des le 22 dec 2026, notre « mois » est le cycle de CompSniper : le compteur, le plafond et le rythme."""
import io, json, os, sys, tempfile
from datetime import date, datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
for k in ("LR_HISTORIQUE_MOIS", "LR_HISTORIQUE_JOUR", "LR_CS_JOUR_CYCLE", "LR_CS_RESERVE_GESTES", "SOLDCOMPS_CLE"):
    os.environ.pop(k, None)
import comptes
comptes.DONNEES = os.environ["LOCKERROOM_DONNEES"]
import historique, vendues
U = lambda a, m, j, h=12: datetime(a, m, j, h, tzinfo=timezone.utc)

# 1. le cycle : rien avant le 22 dec 2026 (le calendrier, comme avant) ; ensuite du 22 au 22, a cheval sur les mois et l'annee
assert historique.cycle(U(2026, 12, 14)) is None and historique.cycle(U(2026, 12, 21, 23)) is None
assert historique.cycle(U(2026, 12, 22, 0)) == (date(2026, 12, 22), date(2027, 1, 22))
assert historique.cycle(U(2027, 1, 5)) == (date(2026, 12, 22), date(2027, 1, 22))
assert historique.cycle(U(2027, 1, 22)) == (date(2027, 1, 22), date(2027, 2, 22)) and historique.cycle(U(2027, 2, 21)) == (date(2027, 1, 22), date(2027, 2, 22))
# ... les jours qui restent : du mois avant, du cycle apres (le 21 janv. : 1 jour ; le 22 : 31)
assert historique.jours_restants(U(2026, 12, 14)) == 18 and historique.jours_restants(U(2026, 12, 22)) == 31
assert historique.jours_restants(U(2027, 1, 21)) == 1 and historique.jours_restants(U(2027, 1, 22)) == 31
os.environ["LR_CS_JOUR_CYCLE"] = "5"                                 # un autre jour de renouvellement (un autre forfait)
assert historique.cycle(U(2027, 1, 4)) == (date(2026, 12, 5), date(2027, 1, 5)) and historique.cycle(U(2027, 1, 5))[0] == date(2027, 1, 5)
os.environ.pop("LR_CS_JOUR_CYCLE")

# 2. le compteur suit le cycle : le 1er janvier ne remet PLUS rien a zero ; le 22 janvier, oui
os.environ["COMPSNIPER_CLE"] = "cs_test_xxx"; os.environ["LR_HISTORIQUE_MOIS"] = "50000"
import lockerroom
lockerroom.comps_permis = lambda: True
vendues._taux_usd_cad = lambda: 1.40
class R(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False
appels = []
def faux(req, timeout=30):
    appels.append(req.full_url)
    return R(json.dumps({"results": []}).encode())
historique.reseau.ouvrir = faux
def poser(n):                                                        # n requetes deja comptees dans la periode en cours
    mois, _j = historique._periodes()
    c = historique._cx()
    try:
        c.execute("INSERT OR REPLACE INTO compteur VALUES (?, ?)", (mois, n)); c.commit()
    finally:
        c.close()
historique._FIGE = U(2026, 12, 30)
assert historique._periodes() == ("c2026-12-22", "2026-12-30")
poser(20000)
historique._FIGE = U(2027, 1, 1)
assert historique.utilises()["mois"] == 20000                        # avant : 0 (un nouveau « mois »), et tout le budget a depenser
historique._FIGE = U(2027, 1, 22, 1)
assert historique.utilises()["mois"] == 0 and historique._periodes()[0] == "c2027-01-22"
# ... avant le 22 dec 2026 : le calendrier, comme avant (les credits achetes finissent le cycle en cours)
historique._FIGE = U(2026, 12, 14)
assert historique._periodes() == ("2026-12", "2026-12-14") and historique.etat()["renouvelle_le"] is None

# 3. le plafond : une tache de fond s'arrete a 3 % du bout (1 500 sur 50 000), un geste va jusqu'au bout, personne plus loin
historique._FIGE = U(2027, 1, 10)
assert historique.reserve_gestes() == 1500
poser(48500)
assert historique.rechercher("carte de fond a", chasseur=True, principal=True) == ([], "budget") and not appels
v, err = historique.rechercher("carte d un geste a", principal=True)
assert err is None and len(appels) == 1 and historique.utilises()["mois"] == 48501
poser(50000)
assert historique.rechercher("carte d un geste b", principal=True) == ([], "budget") and len(appels) == 1
# ... le rythme : ce qui reste, reparti sur les jours qui restent DU CYCLE (le 10 janv. : 12 jours avant le 22, pas 22 avant le 31)
poser(26000)
e = historique.etat()
assert e["jours_restants"] == 12 and e["renouvelle_le"] == "2027-01-22" and e["budget_jour"] == 2 * 24000 // 12, e
assert 0 < vendues._plafond_cs() <= 24000 // 12 * 2
# ... un petit forfait (le gratuit, 95) : pas de reserve, rien ne change
os.environ["LR_HISTORIQUE_MOIS"] = "95"
assert historique.reserve_gestes() == 0
historique._FIGE = None
print("OK cycle CompSniper : du 22 au 22, le compteur, le plafond et le rythme")
