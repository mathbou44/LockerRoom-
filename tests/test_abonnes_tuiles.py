"""14 dec 2026 (Mathieu, Admin › Abonnes : « enlever la section en bas ou tu selectionnes cancelling, trial… Je vois Paying, je
clique sur Paying, ca me sort une fenetre que je peux scroller pour voir tous les noms »). Chaque tuile ouvre SA liste, avec les
memes comptes que son chiffre ; plus de recherche, de tri ni de filtres sous les tuiles. Et une annulation faite dans le portail
Stripe (une date `cancel_at`) est enfin vue comme une annulation prevue."""
import json, os, re, subprocess
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
h = open(os.path.join(RACINE, "source/src_app.html"), encoding="utf-8").read()
def fn(nom):
    m = re.search(r"\n(?:async )?function " + nom + r"\(.*?\n\}\n", h, re.S)
    assert m, nom
    return m.group(0)
js = "const tt = (a, b) => b;\n" + fn("listesAbonnes") + """
const T0 = Date.parse('2026-12-14T08:00:00'), j = (n) => new Date(T0 - n * 864e5).toISOString().slice(0, 19);
const C = [
  {id: 'a', username: 'paul', statut: 'pro', abonne_le: j(5), cree_le: j(40), vu_le: j(0), actif_30j: true},
  {id: 'b', username: 'lea', statut: 'pro', abonne_le: j(60), cree_le: j(90), vu_le: j(45), annule: true},
  {id: 'c', username: 'sam', statut: 'essai', cree_le: j(3), vu_le: j(1), actif_30j: true, jours_essai: 11},
  {id: 'd', username: 'max', statut: 'gratuit', cree_le: j(30), vu_le: j(20), actif_30j: true},
  {id: 'e', username: 'zoe', statut: 'gratuit', cree_le: j(2), vu_le: j(2), actif_30j: true},
  {id: 'f', username: 'tom', statut: 'parti', cree_le: j(80), vu_le: j(10), actif_30j: true, journal: [{de: 'pro', a: 'gratuit', le: j(8)}]},
  {id: 'g', username: 'old', statut: 'parti', cree_le: j(200), vu_le: j(100), journal: [{de: 'pro', a: 'gratuit', le: j(90)}]},
  {id: 'h', username: 'mathieu', statut: 'pro', test: true, admin: true, abonne_le: j(1), cree_le: j(100), vu_le: j(0), actif_30j: true},
];
const L = listesAbonnes({comptes: C, essai_jours: 14}, T0), out = {};
for (const k in L) out[k] = L[k][1].map(c => c.id).join('');
console.log(JSON.stringify(out));
"""
r = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30).stdout)
# les memes comptes que les chiffres de admin.abonnes ; jamais un compte admin / test dans une tuile
assert r == {"payants": "ab", "nouveaux": "a", "essais": "c", "conversion": "abdfg", "annulations": "bf", "inscrits": "abcdefg",
             "actifs": "acdef", "moi": "h"}, r
aa = fn("adminAbonnes")
assert aa.count("${kpi('") == 8 and 'data-ab="${cle}"' in aa and "feuilleListeAbonnes(d, b.dataset.ab)" in aa
for vieux in ("data-f=", "ab-tri", "ab-outils", "S.filtreAb", "S.chercheAb", "FILTRES"):      # la section du bas est partie
    assert vieux not in aa and vieux not in fn("feuilleListeAbonnes"), vieux
assert 'id="ab-csv"' in aa and 'data-ab="moi"' in aa and "Tap a tile to see the accounts" in aa        # l'export et ses comptes restent, discrets
fl = fn("feuilleListeAbonnes")
assert "feuilleAbonne(d.comptes.find(c => c.id === b.dataset.c), () => feuilleListeAbonnes(d, cle), titre)" in fl and "ab-pop" in fl
assert ".ab-pop .liste{max-height:58vh; overflow-y:auto" in h and "function feuilleAbonne(c, retour, titreRetour){" in h
# le serveur : la regle de la conversion voyage avec les donnees ; cancel_at = annulation prevue
ad = open(os.path.join(RACINE, "admin.py"), encoding="utf-8").read()
assert '"essai_jours": forfaits.ESSAI_JOURS' in ad
import sys
sys.path.insert(0, RACINE)
os.environ.setdefault("LOCKERROOM_DONNEES", "/tmp")
import paiements
assert paiements._depuis_abonnement({"status": "active", "cancel_at": 1798162202})["forfait_annule"] is True
assert paiements._depuis_abonnement({"status": "active", "cancel_at_period_end": True})["forfait_annule"] is True
assert paiements._depuis_abonnement({"status": "active"})["forfait_annule"] is False
a = open(os.path.join(RACINE, "ui/app.html"), encoding="utf-8").read()
assert "Tap a tile to see the accounts" in a and "listesAbonnes" in a
print("OK abonnes : chaque tuile ouvre sa liste, la section du bas est partie")
