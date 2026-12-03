"""2 dec 2026 (Mathieu : « oui go » sur les API eBay utiles) :
1. API Finances : le cout des etiquettes d'envoi achetees sur eBay remplit « Livraison que tu as payee » de la vente (case
   vide seulement, ou le montant fixe de l'envoi automatique), partage entre les cartes d'une commande, profit refait.
2. Alertes d'encans (OutBid, ItemWon) : abonnement Trading, adresse a cle secrete, avis -> notification iPhone du bon compte."""
import os, sys, tempfile, socket
D = tempfile.mkdtemp()
os.environ.update(LOCKERROOM_DONNEES=D, LOCKERROOM_MULTI="1", LOCKERROOM_TACHES="0",
                  APNS_KEY_ID="K", APNS_TEAM_ID="T", APNS_KEY="cle",
                  LOCKERROOM_EBAY_APP_ID="app-test", LOCKERROOM_EBAY_CERT_ID="cert-test", LOCKERROOM_EBAY_RUNAME="run-test")


def _coupe(*a, **k):
    raise OSError("reseau coupe (test)")


socket.create_connection = _coupe
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import apns, comptes, ebay_compte, lockerroom                    # noqa: E402
apns.actif = lambda: True
envois = []
apns.envoyer = lambda j, titre, texte, donnees=None, client=None: (envois.append((j, titre, texte, donnees)), "ok")[1]
api = lockerroom.Api()

# --- 1. le scope est demande, la lecture des etiquettes ---------------------------------------------------------------
assert ebay_compte.SCOPE_FINANCES in ebay_compte.scopes_demandes()
os.environ["LR_SCOPE_FINANCES"] = "0"
assert ebay_compte.SCOPE_FINANCES not in ebay_compte.scopes_demandes()
del os.environ["LR_SCOPE_FINANCES"]
ebay_compte._taux_vers_cad = lambda dv: {"CAD": 1.0, "USD": 1.4}.get(dv)
p = {"total": 5, "transactions": [
    {"transactionType": "SHIPPING_LABEL", "orderId": "O1", "transactionId": "t1", "amount": {"value": "-12.50", "currency": "CAD"},
     "bookingEntry": "DEBIT", "transactionDate": "2026-11-20T10:00:00.000Z"},
    {"transactionType": "SHIPPING_LABEL", "orderId": "O2", "transactionId": "t2", "amount": {"value": "5.00", "currency": "USD"},
     "bookingEntry": "DEBIT", "transactionDate": "2026-11-21T10:00:00.000Z"},
    {"transactionType": "SHIPPING_LABEL", "transactionId": "t3", "amount": {"value": "30", "currency": "CAD"}},      # lot : pas de commande
    {"transactionType": "SALE", "orderId": "O9", "amount": {"value": "99", "currency": "CAD"}},
    {"transactionType": "SHIPPING_LABEL", "orderId": "O3", "transactionId": "t5", "amount": {"value": "4", "currency": "CAD"},
     "bookingEntry": "CREDIT"}]}
et = ebay_compte.lire_etiquettes(p)
assert [(e["commande"], e["montant"]) for e in et] == [("O1", 12.5), ("O2", 7.0), ("O3", -4.0)], et

# --- 2. les etiquettes vont dans les bonnes ventes, remplacent tout montant et verrouillent la case ------------------------
A, _ = comptes.trouver_ou_creer("uid-A", "VendeurA", "production")
B, _ = comptes.trouver_ou_creer("uid-B", "vendeurb", "production")
with comptes.utiliser(A):
    api.reglages_lire()
    c = api._db()
    def poser(item, prix, port_paye, cons=None, canal="eBay"):
        cur = c.execute("INSERT INTO cartes (titre, statut, canal, item_number, prix_vendu, port_charge, frais, port_paye, cout, "
                        "consignataire_id) VALUES ('Carte','Vendue',?,?,?,0,10,?,20,?)", (canal, item, prix, port_paye, cons))
        return cur.lastrowid
    a1 = poser("111", 100, None)              # O1 : 2 cartes -> 6,25 chacune
    a2 = poser("112", 50, 0)                  # (0 tape avant la connexion : remplace)
    a3 = poser("113", 25, 3.0)                # O2 : montant fixe de l'envoi auto -> remplace par 7 $
    a4 = poser("114", 80, 2.5)                # O4 : 2,50 tape a la main -> remplace par le vrai 9 $
    a5 = poser("115", 60, None)               # O3 : rembourse en entier (net 0) -> rien
    a6 = poser("116", 40, 1.0)                # pas d'etiquette eBay (timbre) -> reste 1 $, libre
    a7 = poser("117", 40, 4.0, cons=1)        # consignation -> pas touchee
    c.commit()
    c.close()
    lignes = [{"transaction_id": "api:O1:L1", "item_number": "111"}, {"transaction_id": "api:O1:L2", "item_number": "112"},
              {"transaction_id": "api:O2:L1", "item_number": "113"}, {"transaction_id": "api:O4:L1", "item_number": "114"},
              {"transaction_id": "api:O3:L1", "item_number": "115"}, {"transaction_id": "api:O7:L1", "item_number": "117"}]
    et4 = et + [{"commande": "O4", "montant": 9.0}, {"commande": "O3", "montant": 4.0}, {"commande": "O7", "montant": 5.0}]
    n = api._maj_etiquettes(et4, lignes)
    assert n == 4, n
    lire = lambda: {i: (pp, pe, pr) for i, pp, pe, pr in api._db().execute("SELECT id, port_paye, port_ebay, profit FROM cartes")}
    val = lire()
    assert val[a1][:2] == (6.25, 6.25) and val[a1][2] == 63.75 and val[a2][:2] == (6.25, 6.25), val   # 100 - 10 - 6,25 - 20
    assert val[a3][:2] == (7.0, 7.0) and val[a4][:2] == (9.0, 9.0), val
    assert val[a5][:2] == (None, None) and val[a6][:2] == (1.0, None) and val[a7][:2] == (4.0, None), val
    # une 2e synchro ne change rien
    assert api._maj_etiquettes(et4, lignes) == 0
    # verrouille : la fiche ne change plus l'envoi (le cout, oui)
    assert api.carte_sauver({"id": a4, "port_paye": 1.0, "cout": 30})["ok"]
    assert lire()[a4][:2] == (9.0, 9.0)
    assert api.carte_sauver({"id": a6, "port_paye": 2.0})["ok"] and lire()[a6][0] == 2.0               # sans etiquette : libre
    # l'etiquette remboursee en entier plus tard : la case se deverrouille
    assert api._maj_etiquettes(et4 + [{"commande": "O4", "montant": -9.0}], lignes) == 1
    assert lire()[a4][:2] == (0, None)

# --- 3. l'abonnement aux alertes -------------------------------------------------------------------------------------
cle = ebay_compte.cle_notifications()
assert cle and len(cle) == 32 and "cert-test" not in cle
corps = ebay_compte.corps_abonnement("https://www.slabcoach.com/ebay/notifications/" + cle)
assert "<EventType>OutBid</EventType>" in corps and "<EventType>ItemWon</EventType>" in corps and cle in corps
appels = []
with comptes.utiliser(A):
    ebay_compte.statut = (lambda vrai: lambda: {**vrai(), "connecte": True})(ebay_compte.statut)
    ebay_compte.abonner_notifications = lambda base: (appels.append(base), True)[1]
    assert api.ebay_alertes_abonner("https://www.slabcoach.com", maint=1_800_000_000)["abonne"]
    assert not api.ebay_alertes_abonner("https://www.slabcoach.com", maint=1_800_000_000 + 86400)["abonne"]      # deja
    assert api.ebay_alertes_abonner("https://www.slabcoach.com", maint=1_800_000_000 + 31 * 86400)["abonne"]     # 30 jours
    assert len(appels) == 2

# --- 4. un avis d'eBay -> la notification du bon compte ----------------------------------------------------------------
AVIS = """<?xml version="1.0" encoding="UTF-8"?><soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
<soapenv:Body><GetItemResponse xmlns="urn:ebay:apis:eBLBaseComponents"><NotificationEventName>{ev}</NotificationEventName>
<RecipientUserID>vendeura</RecipientUserID><Item><ItemID>4455</ItemID><Title>2023 Connor Bedard Young Guns   PSA 10</Title>
<SellingStatus><CurrentPrice currencyID="CAD">1234.5</CurrentPrice></SellingStatus></Item></GetItemResponse></soapenv:Body>
</soapenv:Envelope>"""
n = ebay_compte.lire_notification(AVIS.format(ev="OutBid").encode())
assert n == {"evenement": "OutBid", "destinataire": "vendeura", "item_id": "4455", "titre": "2023 Connor Bedard Young Guns   PSA 10",
             "prix": 1234.5, "devise": "CAD"}, n
assert ebay_compte.lire_notification(AVIS.format(ev="FeedbackLeft").encode()) is None
assert ebay_compte.lire_notification(b"pas du xml") is None

import server                                                     # noqa: E402
cl = server.app.test_client()
with comptes.utiliser(A):
    assert api.push_enregistrer("ab" * 32)["ok"]
with comptes.utiliser(B):
    assert api.push_enregistrer("cd" * 32)["ok"]
assert cl.post("/ebay/notifications/mauvaise", data=AVIS.format(ev="OutBid")).status_code == 404
r = cl.post("/ebay/notifications/" + cle, data=AVIS.format(ev="OutBid"), content_type="text/xml")
assert r.status_code == 200
assert len(envois) == 1 and envois[0][0] == "ab" * 32, envois                     # VendeurA (casse differente), pas B
assert envois[0][1] == "Tu t'es fait dépasser" and envois[0][3] == {"lien": "#deals"}
assert "2023 Connor Bedard Young Guns PSA 10 : la mise est rendue à 1 234,50 $" in envois[0][2], envois[0][2]
cl.post("/ebay/notifications/" + cle, data=AVIS.format(ev="OutBid"), content_type="text/xml")      # le meme avis renvoye
assert len(envois) == 1
cl.post("/ebay/notifications/" + cle, data=AVIS.format(ev="ItemWon"), content_type="text/xml")
assert envois[-1][1] == "Encan gagné" and "Paie-la sur eBay" in envois[-1][2], envois[-1]
# en anglais
with comptes.utiliser(A):
    api.reglages_sauver({"langue": "en"})
    api.ebay_alerte_recue({"evenement": "OutBid", "titre": "Bedard", "prix": 50.0, "devise": "USD"})
assert envois[-1][1] == "You've been outbid" and envois[-1][2] == "Bedard is now at $50.00 USD. Bid again?", envois[-1]
# un destinataire inconnu : 200, rien d'envoye
avant = len(envois)
assert cl.post("/ebay/notifications/" + cle, data=AVIS.format(ev="ItemWon").replace("vendeura", "inconnu")).status_code == 200
assert len(envois) == avant
print("OK test_ebay_finances_alertes")
