"""2 dec 2026 (Mathieu : « fait les tous, go » sur « Vendre comme les meilleurs ») : faire passer l'essai au Pro.
1. La veille de la fin de l'essai Pro, UNE notification (entre 30 h et 6 h avant la fin, de 10 h a 20 h, heure de Toronto),
   jamais deux fois, jamais pour un abonne, jamais la nuit ; le lien ouvre la fenetre Pro.
2. La fenetre Pro compare le prix a la douleur et dit que l'essai (sans carte) ne se facture pas tout seul.
3. L'offre Pro apparait une fois, apres le 1er scan reussi, jamais par-dessus une autre fenetre.
4. Le bandeau de fin d'essai a son bouton aussi dans l'app iPhone (achat integre)."""
import os, sys, tempfile, socket
from datetime import datetime, timedelta
D = tempfile.mkdtemp()
os.environ.update(LOCKERROOM_DONNEES=D, LOCKERROOM_MULTI="1", LOCKERROOM_TACHES="0",
                  APNS_KEY_ID="K", APNS_TEAM_ID="T", APNS_KEY="cle")


def _coupe(*a, **k):
    raise OSError("reseau coupe (test)")


socket.create_connection = _coupe
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import apns, comptes, lockerroom                                 # noqa: E402
apns.actif = lambda: True
envois = []
apns.envoyer = lambda j, titre, texte, donnees=None, client=None: (envois.append((j, titre, texte, donnees)), "ok")[1]
api = lockerroom.Api()

A, _ = comptes.trouver_ou_creer("ebay-essai", "essai", "production")
cree = datetime(2026, 12, 1, 12, 0)
comptes.maj(A, cree_le=cree.isoformat(timespec="seconds"))
fin = cree + timedelta(days=14)
with comptes.utiliser(A):
    assert api.push_enregistrer("ab" * 32)["ok"]
    # trop tot (3 jours avant) : rien
    r = api.essai_rappel(maint=fin - timedelta(days=3), heure=14)
    assert not r["envoyee"] and r["raison"] in ("pas la veille", "pas en essai"), r
    # la veille, mais la nuit : rien
    import forfaits
    vrai_etat = forfaits.etat
    forfaits.etat = lambda cid=None: {**vrai_etat(cid), "essai": True, "essai_fin": fin.isoformat(timespec="minutes")}
    r = api.essai_rappel(maint=fin - timedelta(hours=20), heure=23)
    assert not r["envoyee"] and r["raison"] == "nuit", r
    assert not envois
    # la veille, le jour : une notification, lien vers la fenetre Pro
    r = api.essai_rappel(maint=fin - timedelta(hours=20), heure=14)
    assert r["envoyee"] and r["appareils"] == 1, r
    assert envois[-1][1] == "Ton essai Pro finit demain" and envois[-1][3] == {"lien": "#pro"}, envois
    assert "Ton inventaire reste à toi" in envois[-1][2]
    # jamais deux fois
    r = api.essai_rappel(maint=fin - timedelta(hours=19), heure=15)
    assert not r["envoyee"] and r["raison"] == "deja envoye", r
    assert len(envois) == 1
    # trop tard (moins de 6 h) pour un autre compte : rien
    forfaits.etat = vrai_etat
# un abonne : jamais
B, _ = comptes.trouver_ou_creer("ebay-abonne", "abonne", "production")
comptes.maj(B, cree_le=cree.isoformat(timespec="seconds"), forfait="pro")
with comptes.utiliser(B):
    r = api.essai_rappel(maint=fin - timedelta(hours=20), heure=14)
    assert not r["envoyee"] and r["raison"] == "pas en essai", r
# sans compte (local) : rien
r = api.essai_rappel()
assert not r["envoyee"] and r["raison"] == "local", r

# le serveur l'appelle chaque heure pour chaque compte
s = open(os.path.join(RACINE, "server.py"), encoding="utf-8").read()
i = s.index("def _ebay_auto")
assert "api.essai_rappel()" in s[i:i + 2500]

# l'ecran
s = open(os.path.join(RACINE, "source", "src_app.html"), encoding="utf-8").read()
assert "if (l === '#pro') { location.hash = '#accueil'; setTimeout(() => feuillePro(), 800); }" in s
assert "Une mauvaise carte peut coûter une année complète de Pro." in s
assert "Essai sans carte de crédit\u00a0: rien ne se facture à la fin." in s
assert s.count("${proAccroche(f, raison)}") == 3                 # iPhone (2 cas) et web
assert "if (!f || f.payant || f.offert) return '';" in s[s.index("function proAccroche"):]
i = s.index("function proApresScan")
p = s[i:i + 900]
assert "lr_pro_scan1" in p and "!$('#fond-feuille').hidden || $('.pop-fond')" in p and "feuillePro('scan1')" in p
assert "f.payant || f.offert" in p
assert "location.hash = '#valeur/' + encodeURIComponent(q); proApresScan(); }" in s
assert "${NATIF && !NP() ? '' : `<button class=\"btn btn-or petit\" data-pro-ouvrir>" in s
assert "annule en tout temps" in s
print("OK test_rappel_essai")
