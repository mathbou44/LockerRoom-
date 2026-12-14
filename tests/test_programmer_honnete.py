"""13 dec 2026 (Mathieu, un soir de lot de 20 cartes, 12 refusees a la fin) : « il faut qu'il sache au debut ; faut pas qu'il
fasse tout le processus, puis a la fin ca dit non », « le piton reste fonce, mais il n'y a plus rien qui se passe », « un
tableau avec les petites cartes, un crochet vert a chaque carte », « quand tu arrives a la fin des 21 jours, tu recommences au
debut », « on devrait savoir combien on l'a paye quand on met le prix de vente »."""
import json, os, re, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone
D = tempfile.mkdtemp()
os.environ.update(LOCKERROOM_DONNEES=D, LOCKERROOM_MULTI="1", LOCKERROOM_TACHES="0", LOCKERROOM_ADMINS="")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import comptes, forfaits, lockerroom, ebay_compte                 # noqa: E402

# 1. le serveur : la limite du forfait est verifiee AVANT de lancer la serie, pour toute la serie
cid, _ = comptes.trouver_ou_creer("ebay-x", "bob", "production")
comptes.maj(cid, cree_le=(datetime.now() - timedelta(days=40)).isoformat(timespec="seconds"))      # essai fini : gratuit
comptes.activer(cid)
api = lockerroom.Api()
ebay_compte.statut = lambda: {"connecte": True, "ecriture": True}
lances = []
api._serie_ecrire = lambda e: lances.append(e)
demain = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
for _ in range(8):
    forfaits.compter("annonces_mois")                              # 8 des 10 annonces du mois sont prises
assert forfaits.resume()["reste"]["annonces_mois"] == 2 and "preparer_jour" in forfaits.resume()["reste"]
r = api.serie_programmer(list(range(1, 13)), demain, 24)           # 12 cartes, il en reste 2
assert r["ok"] is False and r["limite"] == "annonces_mois" and r["reste"] == 2 and "2 annonces" in r["erreur"] and not lances, r
for _ in range(2):
    forfaits.compter("annonces_mois")
r = api.serie_programmer([1, 2], demain, 24)                       # plus aucune : arrete tout de suite, avec le bon message
assert r["ok"] is False and r["reste"] == 0 and r["pro_requis"] and not lances, r
# ... un compte Pro (ou admin) n'est jamais arrete ici
comptes.maj(cid, forfait="pro", forfait_source="stripe")
import threading
vrai_thread = threading.Thread
class FauxFil:
    def __init__(self, *a, **k): pass
    def start(self): pass
threading.Thread = FauxFil
try:
    r = api.serie_programmer(list(range(1, 13)), demain, 2)
finally:
    threading.Thread = vrai_thread
assert r["ok"] and r["total"] == 12 and lances, r
# ... la liste des cartes a programmer donne le prix paye
src = open(os.path.join(RACINE, "lockerroom.py"), encoding="utf-8").read()
assert '"cout": c.get("cout"),' in src[src.index("def serie_candidates"):src.index("def serie_programmer")]

# 2. l'ecran : les fonctions, executees pour de vrai (node)
h = open(os.path.join(RACINE, "source/src_app.html"), encoding="utf-8").read()
def fn(nom):
    m = re.search(r"\n(?:async )?function " + nom + r"\(.*?\n\}\n", h, re.S)
    assert m, nom
    return m.group(0)
js = "const tt = (a, b) => b; const nb = (v) => (v === '' || v == null || isNaN(+v) ? null : +v);\n" + fn("limitesLot") + fn("pgPlaces") + fn("pgBilan") + fn("pgPaye") + """
const out = {}, H = 3600000, J = 86400000, t0 = 1e12;
// la limite, au debut
out.l1 = limitesLot(28, 'vente', {limite: 25, reste: 20}, {pro: false, reste: {annonces_mois: 8, preparer_jour: 20}});
out.l2 = limitesLot(5, 'vente', {limite: 25, reste: 20}, {pro: false, reste: {annonces_mois: 8, preparer_jour: 20}});
out.l3 = limitesLot(28, 'collection', {limite: 25, reste: 20}, {pro: false, reste: {annonces_mois: 0}});
out.l4 = limitesLot(28, 'vente', {limite: null, reste: null}, {pro: true, reste: {annonces_mois: null}});
out.l5 = limitesLot(3, 'vente', {limite: 25, reste: 20}, {pro: false, reste: {annonces_mois: 0}});
// le calendrier : 24 cartes a 1 par jour, 1re place dans 5 jours, limite dans 21 jours moins 2 h
const lim = t0 + 21 * J - 2 * H, d0 = t0 + 5 * J;
const P = pgPlaces(24, d0, 24 * H, lim), dates = Array.from({length: 24}, (_, i) => d0 + (i % P.places) * 24 * H + Math.floor(i / P.places) * P.pas);
out.P = P; out.max_ok = Math.max(...dates) <= lim; out.uniques = new Set(dates).size; out.c17 = (dates[16] - d0) / H;
out.P1 = pgPlaces(10, d0, 24 * H, lim); out.P2 = pgPlaces(200, d0, 2 * H, lim);
out.P2ok = d0 + (out.P2.places - 1) * 2 * H + (out.P2.tours - 1) * out.P2.pas <= lim;
// le bilan d'une serie
const plan = [1, 2, 3, 4, 5].map(id => ({id, debut: 'x'}));
out.b0 = pgBilan({en_cours: true, total: 5, faites: 0, erreurs: [], plan});
plan[0].item_id = 'A'; plan[2].item_id = 'C';
out.b1 = pgBilan({en_cours: true, total: 5, faites: 3, erreurs: [{id: 2, titre: 'Fox', erreur: 'R'}], plan});
out.b2 = pgBilan({en_cours: false, total: 5, faites: 5, erreurs: [{id: 2, titre: 'Fox', erreur: 'R'}, {id: 4, titre: 'Kyrou', erreur: 'R'}], plan});
out.b3 = pgBilan({en_cours: false, total: 2, faites: 2, erreurs: [{id: 1, titre: 'a', erreur: 'R'}, {id: 2, titre: 'b', erreur: 'S'}], plan: plan.slice(0, 2)});
// le prix paye
out.p1 = pgPaye({id: 7, cout: 40, prix: 85}); out.p2 = pgPaye({id: 7, cout: 40.5, prix: 30}); out.p3 = pgPaye({id: 7, cout: null, prix: 30}); out.p4 = pgPaye({id: 7, cout: 40, prix: null});
console.log(JSON.stringify(out));
"""
r = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30).stdout)
# ... la limite : la plus serree gagne, et on sait laquelle ; une collection ne compte pas les annonces ; un Pro n'a rien
assert r["l1"]["max"] == 8 and r["l1"]["cle"] == "annonces_mois" and "eBay listing" in r["l1"]["quoi"], r["l1"]
assert r["l2"] == {"max": 5} and r["l3"]["max"] == 20 and r["l3"]["cle"] == "photos" and r["l4"] == {"max": 28}, r
assert r["l5"]["max"] == 0 and r["l5"]["cle"] == "annonces_mois"
# ... le calendrier : 16 places d'un jour avant la limite, donc 2 tours ; la 17e carte repart au 1er jour, une heure plus tard
assert r["P"] == {"places": 16, "tours": 2, "pas": 3600000} and r["max_ok"] and r["uniques"] == 24 and r["c17"] == 1, r["P"]
assert r["P1"] == {"places": 16, "tours": 1, "pas": 0} and r["P2"]["tours"] >= 2 and r["P2ok"], (r["P1"], r["P2"])
# ... le bilan : 3 cartes a la fois en cours ; un crochet seulement quand eBay a donne son numero ; les refus sont comptes
assert r["b0"]["tuiles"] == ["encours", "encours", "encours", "attente", "attente"] and r["b0"]["ok"] == 0
assert r["b1"]["tuiles"] == ["ok", "ko", "ok", "encours", "encours"] and (r["b1"]["ok"], r["b1"]["ko"], r["b1"]["faites"]) == (2, 1, 3)
assert r["b2"]["tuiles"] == ["ok", "ko", "ok", "ko", "ok"] and (r["b2"]["ok"], r["b2"]["ko"]) == (3, 2) and r["b2"]["ko_ids"] == [2, 4]
assert r["b2"]["raisons"] == [{"r": "R", "n": 2, "titres": ["Fox", "Kyrou"]}]                    # la meme raison : une seule ligne
assert (r["b3"]["ok"], r["b3"]["ko"]) == (0, 2) and len(r["b3"]["raisons"]) == 2                 # tout refuse : 0 programmee
# ... le prix paye sous la case : gris, orange quand le prix de vente est en dessous, rien si on ne l'a pas
assert "Paid $40<" in r["p1"] and 'class="pg-paye"' in r["p1"] and 'data-c="40"' in r["p1"], r["p1"]
assert "Paid $40.50<" in r["p2"] and 'class="pg-paye sous"' in r["p2"] and r["p3"] == "" and 'class="pg-paye"' in r["p4"]
# ... l'ecran d'envoi : plus jamais « Listings scheduled » quand rien n'est parti, plus de « refused by eBay » pour notre limite
re_ = fn("rendreEnvoiPG")
assert "Photos · ${o.fait}" not in re_ and "of your ${o.total} cards still need their blurred background" in re_   # 14 dec : « /7 ??? »
assert "Nothing was sent" in re_ and "scheduled · ${b.ko} not sent" in re_ and "pg-tuiles" in re_ and "pg-encore" in re_
assert "refused by eBay" not in re_ and "refusée(s) par eBay :" not in h and "Blurring photo backgrounds" not in h
sp = fn("suivrePG")
assert "rendreEnvoiPG({phase: 'attente'})" in sp and "await pause(3000)" in sp           # une reponse qui ne vient pas se reessaie
lp = fn("lancerPG")
assert lp.index("L.length > ra") < lp.index("pgStudio(") < lp.index("API.serie_programmer(")   # la limite AVANT les photos et l'envoi
assert "rendreEnvoiPG({phase: 'photos', fait: 0, n: 0, total})" in lp and "Rien n’a été envoyé" in lp
# ... la limite a la selection des photos : avant le tri (phototheque et lot), puis le compte exact apres le tri
ll = fn("lancerLot")
assert ll.count("await quotaLot(") == 2 and ll.index("await quotaLot(nEst") < ll.index("await trierLot(")
assert "const nEst = Math.ceil(l.length / 2), nOk = await quotaLot(nEst" in h and "Do the first ${q.max}" in h
assert "we start again from the first slot, one hour later" in h and "D.tours = P.tours" in h
for f in ("ui/app.html",):
    a = open(os.path.join(RACINE, f), encoding="utf-8").read()
    assert "Nothing was sent" in a and "pg-tuiles" in a and "Do the first ${q.max}" in a, f
print("OK programmer honnete : limite au debut, envoi suivi, calendrier, prix paye")
