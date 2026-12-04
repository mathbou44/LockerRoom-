"""4 dec 2026 (Mathieu : « le nom, la date d'abonnement, s'il est encore abonne, son abonnement, les metriques les plus
utilisees ») : Admin > Abonnes. Chaque personne et les chiffres du haut, calcules sur les vrais comptes seulement."""
import os, sys, tempfile, time
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
os.environ["LOCKERROOM_ADMINS"] = "hallofcardz"
import comptes
comptes.DONNEES = os.environ["LOCKERROOM_DONNEES"]
comptes.DOSSIER_COMPTES = os.path.join(comptes.DONNEES, "comptes")
comptes.MULTI = True
import admin
import paiements
import achats_apple

paiements.prix_affiche = lambda p=None: {"montant": 8.99, "devise": "CAD", "intervalle": "month"}
vieux = (datetime.now() - timedelta(days=40)).isoformat(timespec="minutes")
moi, _ = comptes.trouver_ou_creer("e-admin", "hallofcardz", "production")
a, _ = comptes.trouver_ou_creer("e-a", "alice", "production")          # Stripe, mensuel
b, _ = comptes.trouver_ou_creer("e-b", "bob", "production")            # Apple
c, _ = comptes.trouver_ou_creer("e-c", "carl", "production")           # essai en cours
dd, _ = comptes.trouver_ou_creer("e-d", "dina", "production")          # payait, partie
e_, _ = comptes.trouver_ou_creer("e-e", "eve", "production")           # essai fini, jamais payee
for cid in (a, b, dd, e_, moi):
    comptes.maj(cid, cree_le=vieux)
comptes.maj(a, courriel="alice@example.com", vu_le=datetime.now().isoformat(timespec="minutes"))

# Stripe : l'abonnement arrive par le webhook (champs de paiements._depuis_abonnement), puis une annulation prevue
debut = int(time.time()) - 3 * 86400
champs = paiements._depuis_abonnement({"status": "active", "id": "sub_1", "customer": "cus_1", "start_date": debut,
                                       "current_period_end": int(time.time()) + 27 * 86400, "metadata": {"compte": a}})
comptes.maj(a, **champs)
comptes.maj(a, **{**champs, "forfait_annule": True})
# Apple : la date du 1er achat vient de la transaction
tx = {"bundleId": achats_apple.BUNDLE, "productId": achats_apple.produit(), "environment": "Production",
      "expiresDate": (time.time() + 20 * 86400) * 1000, "originalTransactionId": "1",
      "originalPurchaseDate": (time.time() - 10 * 86400) * 1000}
ch = achats_apple.champs_transaction(tx)
assert ch["forfait_debut"] and ch["forfait_plan"] == "mensuel"
comptes.maj(b, **ch)
# dina : Pro puis partie
comptes.maj(dd, forfait="pro", forfait_source="stripe", forfait_statut="active")
comptes.maj(dd, forfait="gratuit", forfait_statut="canceled", forfait_annule=False)
# l'admin payant ne compte jamais dans les chiffres
comptes.maj(moi, forfait="pro", forfait_source="stripe", forfait_statut="active")

r = admin.abonnes()
A = {x["username"]: x for x in r["comptes"]}
assert A["alice"]["statut"] == "pro" and A["alice"]["source"] == "stripe" and A["alice"]["plan"] == "mensuel"
assert A["alice"]["courriel"] == "alice@example.com" and A["alice"]["annule"] is True
assert A["alice"]["abonne_le"][:10] == datetime.fromtimestamp(debut).date().isoformat()
assert A["alice"]["forfait_fin"] and A["alice"]["forfait_fin"] > datetime.now().isoformat()
assert [j["a"] for j in A["alice"]["journal"]] == ["pro", "annulation_prevue"], A["alice"]["journal"]
assert A["bob"]["statut"] == "pro" and A["bob"]["source"] == "apple" and A["bob"]["abonne_le"]
assert A["carl"]["statut"] == "essai" and A["carl"]["jours_essai"] > 0
assert A["dina"]["statut"] == "parti" and A["dina"]["journal"][-1]["de"] == "pro"
assert A["eve"]["statut"] == "gratuit"
assert A["hallofcardz"]["test"] and not A["alice"]["test"]
k = r["stats"]
assert k["payants"] == 2 and k["payants_apple"] == 1 and k["payants_site"] == 1, k       # sans l'admin
assert k["revenu_mensuel"] == round(2 * 8.99, 2)
assert k["nouveaux_payants_7j"] == 1 and k["nouveaux_payants_30j"] == 2, k                # alice (3 j), bob (10 j)
assert k["essais"] == 1 and k["annulations_prevues"] == 1 and k["partis"] == 1 and k["partis_30j"] == 1
assert k["conversion_base"] == 4 and k["conversion_pct"] == 75, k                          # alice, bob, dina payes ; eve non
assert k["inscrits"] == 5 and k["inscrits_7j"] == 1 and k["actifs_7j"] == 5      # creer un compte = une visite
assert r["parti"] == 1
# un compte illisible ou une date bizarre ne casse jamais la page
comptes.maj(e_, forfait_debut="n'importe quoi", forfait_fin=10 ** 20, forfait_journal="pas une liste")
r2 = admin.abonnes()
assert {x["username"]: x for x in r2["comptes"]}["eve"]["forfait_fin"] is None
assert admin._quand(1764800000) and admin._quand("2026-12-04T08:00:00") == "2026-12-04T08:00" and admin._quand("x") is None
print("OK test_admin_abonnes")
