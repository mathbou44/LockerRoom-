"""14 dec 2026, 14 h 25 (Mathieu, « Fix my prices » : « pourquoi y'en a une qui descend dans le Too low, et y'en a qui restent au
meme montant ? »). Sa capture : une SPx a 20 $ -> 10 $ (-50 %) dans « Too low » ; des cartes a 5 $ -> 5 $ (0 %) dans les deux
listes ; « 40 too pricey » sur la liste, « Too high 24 » dans la feuille."""
import json, os, re, subprocess
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
h = open(os.path.join(RACINE, "source/src_app.html"), encoding="utf-8").read()
def fn(nom):
    m = re.search(r"\n(?:async )?function " + nom + r"\(.*?\n\}\n", h, re.S)
    assert m, nom
    return m.group(0)
bandes = re.search(r"\nconst BANDES_PRIX = .*?;\n", h).group(0) + re.search(r"\nfunction bandePrix\(ref\)\{.*?\n", h).group(0)
js = ("const tt = (a, b) => b, nb = (v) => (v === '' || v == null || isNaN(+v) ? null : +v), prixOutil = () => true, nego = () => 15, argentCourt = (v) => '$' + v;\n"
      + bandes + fn("repere") + fn("rond5") + fn("hautVentes") + fn("prixVise") + fn("prixACorriger") + """
const carte = (id, prix, mediane, n, plus) => ({id, statut: 'Listée', item_number: 'i' + id, prix_demande: prix, marche: {mediane, n, suggestion: mediane}, ...(plus || {})});
const L = [
  carte(1, 20, 9, 3),                 // sa SPx : plus du double du marche, 3 ventes -> « A verifier » : dans AUCUNE liste
  carte(2, 5, 3, 10),                 // 5 $ pour un marche a 3 $ : le plancher est 5 $ -> rien a changer
  carte(3, 5, 6, 10),                 // 5 $ pour un marche a 6 $ : la cible arrondie reste 5 $ -> rien a changer
  carte(4, 36, 41, 10),               // sous le marche : 41 x 1,15 = 47 -> 45 $
  carte(5, 100, 60, 12),              // trop chere (+67 %, 12 ventes) : 60 x 1,15 = 69 -> 70 $
  carte(6, 20, 40, 10),               // TROP BAS (-50 %) : a monter (jamais dans « trop cheres »)
  carte(7, 60, 45, 10, {comps_valeur: 45, comps_n: 5, comps_haut: 62}),      // au-dessus de la mediane mais SOUS sa plus haute vente : « Peut monter » -> 65 $
  // 14 h 37 (Mathieu : « on doit etre plus haut de 5-10 % de la last sold la plus elevee des 3 derniers mois »)
  carte(9, 36, 41, 10, {comps_valeur: 41, comps_n: 5, comps_haut: 43}),      // sous le marche : vise 43 x 1,075 -> 45 $
  carte(10, 108, 80, 10, {comps_valeur: 80, comps_n: 10, comps_haut: 100}),  // +8 % sur la plus haute vente : bon prix, dans aucune liste
  carte(11, 130, 80, 10, {comps_valeur: 80, comps_n: 10, comps_haut: 100}),  // +30 % sur la plus haute vente : trop chere -> 110 $
  carte(12, 112, 95, 10, {comps_valeur: 95, comps_n: 10, comps_haut: 100}),  // +12 % sur la plus haute vente (pres de la mediane) : un peu cher -> 110 $
  carte(13, 20, 19, 10, {comps_valeur: 19, comps_n: 10, comps_haut: 20}),    // au prix de la plus haute vente, le prix vise arrondi est le meme : bon prix
  {id: 8, statut: 'En stock', prix_demande: 100, marche: {mediane: 60, n: 12, suggestion: 60}},      // pas sur eBay : rien a envoyer
];
const f = (v) => prixACorriger(L, v).map(x => [x.c.id, x.avant, x.prix]);
console.log(JSON.stringify({b: f('baisser'), m: f('monter'), r1: repere(L[0]), r6: repere(L[5]), r7: repere(L[6]), r10: repere(L[8]), r12: repere(L[10]), r13: repere(L[11]),
  v: [3, 6, 9, 10, 11, 20, 22, 43, 100, 250].map(prixVise)}));
""")
x = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
assert x.returncode == 0, x.stderr[-800:]
r = json.loads(x.stdout)
assert r["r1"]["douteux"] is True and r["r6"]["bas"] is True and r["r7"]["sousHaut"] is True and r["r7"]["cl"] == "acc", r          # les 3 cas sont bien ceux qu'on croit
assert r["r10"]["cl"] == "vert", r["r10"]                # dans la bande de 5 a 10 % : jamais « cher »
assert r["v"] == [5, 10, 10, 10, 15, 20, 25, 45, 110, 270], r["v"]      # multiple de 5 le plus pres de +7,5 %, jamais sous la vente
assert r["r12"]["cl"] == "or" and r["r13"]["cl"] == "vert", (r["r12"], r["r13"])
assert r["b"] == [[5, 100, 70], [11, 130, 110], [12, 112, 110]], r["b"]                 # a baisser : seulement la trop chere, et a la baisse
assert r["m"] == [[4, 36, 45], [6, 20, 45], [7, 60, 65], [9, 36, 45]], r["m"]     # a monter : sous le marche et trop bas, et a la hausse
for l, sens in ((r["b"], -1), (r["m"], 1)):
    assert all((p - a) * sens > 0 for _i, a, p in l)    # jamais 0 %, jamais dans le mauvais sens
fp = fn("feuillePrixRapide")
assert "const iB = prixACorriger(L, 'baisser'), iM = prixACorriger(L, 'monter');" in fp and "L.filter(prend(" not in fp
assert "cher = prixACorriger(l, 'baisser').length, bas = prixACorriger(l, 'monter').length;" in h      # le meme compte sur la liste et dans la feuille
a = open(os.path.join(RACINE, "ui/app.html"), encoding="utf-8").read()
assert "prixACorriger" in a
print("OK prix a corriger : le bon sens, jamais 0 %, jamais une carte « a verifier »")
