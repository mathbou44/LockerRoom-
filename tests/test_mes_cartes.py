"""14 dec 2026 (Mathieu : « pourquoi les cartes que j'ai programmees sur eBay sont encore dans mon inventaire ? […] l'onglet On eBay
double l'information […] il faut que ce soit tres, tres, tres simple (memes criteres qu'iOS) »). L'inventaire : 2 onglets (« Mes
cartes », « Vendues ») ; sous « Mes cartes », UNE liste, 4 filtres de cette liste, et sur chaque tuile UNE etiquette d'etat.
Une carte physique = une fiche : l'achat eBay et la carte photographiee se relient (seuls si c'est sur, sinon on demande une fois)."""
import json, os, re, subprocess, sys, tempfile
from datetime import datetime, timedelta
D = tempfile.mkdtemp()
os.environ.update(LOCKERROOM_DONNEES=D, LOCKERROOM_MULTI="1", LOCKERROOM_TACHES="0", LOCKERROOM_ADMINS="")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import comptes, lockerroom                                          # noqa: E402

# 1. le serveur : une carte physique = une fiche
cid, _ = comptes.trouver_ou_creer("ebay-x", "bob", "production")
comptes.activer(cid)
api = lockerroom.Api()
hier = (datetime.now() - timedelta(days=6)).strftime("%Y-%m-%d")
def carte(**k):
    return api.carte_sauver({"statut": "En stock", "emplacement": "Réserve", "sport": "hockey", **k})["id"]
def achat(item, titre, cout, carte_id):
    c = api._db()
    try:
        api._achats_table(c)
        c.execute("INSERT INTO achats_ebay (item_id, n, titre, cout, devise, date, carte_id) VALUES (?,?,?,?,?,?,?)", (item, 0, titre, cout, "CAD", hier, carte_id))
        c.commit()
    finally:
        c.close()
def ids():
    return sorted(x["id"] for x in api.inventaire_liste({"dispo": 1}))
# a) la copie d'un achat + la MEME carte photographiee et programmee (meme annee, memes details) : reliees toutes seules
T1 = "2025-26 Upper Deck Premier Star Auto Patch Jordan Kyrou /49 St. Louis Blues"
c1 = carte(titre=T1, joueur="Jordan Kyrou", cout=60, source="achat eBay")
achat("111", T1, 60, c1)
p1 = carte(titre="2025-26 Premier Star Auto Patch Jordan Kyrou /49", joueur="Jordan Kyrou", statut="Listée", item_number="256001")
# b) une paire PAS assez sure (la carte faite a la main porte un autre cout) : jamais fusionnee seule, on demande
T2 = "2023-24 Upper Deck Series 2 Young Guns Connor Bedard #451 RC"
c2 = carte(titre=T2, joueur="Connor Bedard", cout=340, source="achat eBay")
achat("222", T2, 340, c2)
p2 = carte(titre="2023 Upper Deck Young Guns Connor Bedard Rookie", joueur="Connor Bedard", cout=300)
# c) un achat sans carte semblable : il reste, seul
T3 = "2024-25 Upper Deck Series 1 Young Guns Macklin Celebrini #201"
c3 = carte(titre=T3, joueur="Macklin Celebrini", cout=210, source="achat eBay")
achat("333", T3, 210, c3)
# d) 14 dec, 14 h 21 (« toutes les cartes que tu me demandes si elles sont identiques sont completement differentes ») : le meme
#    joueur ne suffit jamais. Une Clear Cut Canvas Signatures /63 et une Metal Universe Gold Bullion ; une Young Guns et sa Canvas.
T5 = "2023-24 Upper Deck Clear Cut Canvas Signatures Red Ink Brad Marchand /63 #CS-BM Boston"
c5 = carte(titre=T5, joueur="Brad Marchand", cout=86, source="achat eBay")
achat("555", T5, 86, c5)
p5 = carte(titre="2023-24 Skybox Metal Universe Gold Bullion Brad Marchand #GB-32", joueur="Brad Marchand", statut="Listée", item_number="256005")
p6 = carte(titre="2024-25 Upper Deck Young Guns Canvas Macklin Celebrini", joueur="Macklin Celebrini", cout=150)
avant = ids()
r = api.achats_rapprocher()
assert r["ok"] and r["changes"] == 1, r
apres = ids()
assert c1 not in apres and p1 in apres, (avant, apres)                              # la copie est partie, la carte programmee reste
assert api.carte_lire(p1)["cout"] == 60 and api.carte_lire(p1)["statut"] == "Listée"     # elle a pris le vrai prix paye
assert c2 in apres and p2 in apres and c3 in apres                                  # rien d'autre n'a bouge
assert c5 in apres and p5 in apres and p6 in apres and not any(x["copie"]["id"] in (c5, c3) for x in r["a_voir"]), r["a_voir"]     # jamais demande pour 2 cartes differentes
paires = [(x["copie"]["id"], x["carte"]["id"]) for x in r["a_voir"]]
assert paires == [(c2, p2)], r["a_voir"]                                            # la paire douteuse est rendue, pas fusionnee
assert r["a_voir"][0]["copie"]["cout"] == 340 and r["a_voir"][0]["carte"]["sur_ebay"] is False
# ... une 2e passe dans la minute ne refait pas le travail, mais rend encore la paire a voir
r2 = api.achats_rapprocher()
assert r2["changes"] == 0 and len(r2["a_voir"]) == 1
# ... « non, deux cartes differentes » : plus jamais redemande, les 2 cartes restent
assert api.doublon_regler(c2, p2, False) == {"ok": True, "meme": False}
assert api.achats_rapprocher()["a_voir"] == [] and c2 in ids() and p2 in ids()
# ... « oui, la meme » (sur une nouvelle paire) : l'achat passe a la carte, la copie part
T4 = "2022-23 Upper Deck Series 2 Young Guns Juraj Slafkovsky #451"
c4 = carte(titre=T4, joueur="Juraj Slafkovsky", cout=28, source="achat eBay")
achat("444", T4, 28, c4)
p4 = carte(titre="2022 Upper Deck Young Guns Juraj Slafkovsky", joueur="Juraj Slafkovsky", cout=99)      # un cout tape different : pas fusionnee seule
lockerroom.Api._RAPPROCHER_LE.clear()
r = api.achats_rapprocher()
assert [(x["copie"]["id"], x["carte"]["id"]) for x in r["a_voir"]] == [(c4, p4)] and c4 in ids(), r
r = api.doublon_regler(c4, p4, True)
assert r["ok"] and r["meme"] and c4 not in ids() and p4 in ids() and api.carte_lire(p4)["cout"] == 28, r
assert api.doublon_regler(c4, p4, True)["ok"] is False and api.doublon_regler(p4, p4, True)["ok"] is False      # plus une copie ; paire invalide
assert api.doublon_regler(p2, p4, True)["ok"] is False                              # une carte faite a la main n'est jamais supprimee comme « copie »
assert "doublons_non" in lockerroom.REGLAGES_DEFAUT

# 2. l'ecran : les fonctions, executees pour de vrai (node)
h = open(os.path.join(RACINE, "source/src_app.html"), encoding="utf-8").read()
def fn(nom):
    m = re.search(r"\n(?:async )?function " + nom + r"\(.*?\n\}\n", h, re.S)
    assert m, nom
    return m.group(0)
def const(nom):
    m = re.search(r"\nconst " + nom + r" = .*?;\n", h, re.S)
    assert m, nom
    return m.group(0)
js = ("const tt = (a, b) => b, LOC = () => 'en-CA', dateCourte = (v) => String(v).slice(5, 10); const envoiDe = (c) => c.envoi || null, envoiRetard = () => false;\n"
      + const("dateEtat") + fn("etatCarte") + const("pasSurEbay") + const("VUES_LOCALES") + fn("trierInv") + """
const T0 = Date.parse('2026-12-14T12:00:00Z');
const C = [
  {id: 1, statut: 'En stock', emplacement: 'Réserve', joueur: 'Kyrou', cout: 60},
  {id: 2, statut: 'Listée', item_number: '9', debut: '2026-12-18T19:00:00Z', joueur: 'Vettel', cout: 22},
  {id: 3, statut: 'Listée', item_number: '8', debut: '2026-12-01T19:00:00Z', joueur: 'Marchand', cout: 35},
  {id: 4, statut: 'En stock', emplacement: 'Collection', joueur: 'Benson', a_vendre: {}, vendre_tot: true},
  {id: 5, statut: 'En stock', emplacement: 'Réserve', a_finir: true, joueur: 'Slafkovsky', cout: 28},
  {id: 6, statut: 'En stock', emplacement: 'Réserve', envoi: {type: 'gradation', compagnie: 'PSA'}, joueur: 'Bedard'},
  {id: 7, statut: 'Vendue', vendu_le: '2026-12-02', joueur: 'Makar'},
  {id: 8, statut: 'En stock', emplacement: 'Réserve', vendre_tot: true, a_vendre: {}, joueur: 'Celebrini', cout: 210},
];
const out = {etats: C.map(c => etatCarte(c, T0)), cles: C.map(c => etatCarte(c, T0).cle)};
const poss = C.filter(c => c.statut !== 'Vendue');
out.vues = Object.fromEntries(['tous', 'achetees', 'listee', 'collection'].map(k => [k, poss.filter(VUES_LOCALES[k]).map(c => c.id)]));
out.tri = {recent: trierInv(poss, '').map(c => c.id), vieux: trierInv(poss, 'vieux').map(c => c.id), joueur: trierInv(poss, 'joueur').map(c => c.joueur),
  cout: trierInv(poss, 'cout').map(c => c.id).slice(0, 3), iq: trierInv(poss, 'iq', {3: 90, 1: 70}).map(c => c.id).slice(0, 2)};
console.log(JSON.stringify(out));
""")
x = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
assert x.returncode == 0, x.stderr[-600:]
r = json.loads(x.stdout)
# ... un etat a la fois, toujours un ETAT (jamais un conseil a sa place)
assert r["cles"] == ["pas", "programmee", "ebay", "collection", "prete", "gradage", "vendue", "pas"], r["cles"]
assert r["etats"][0]["texte"] == "Not listed" and r["etats"][2]["texte"] == "On eBay" and r["etats"][3]["texte"] == "Collection"
assert r["etats"][1]["texte"].startswith("Scheduled · ") and "18" in r["etats"][1]["texte"] and r["etats"][5]["texte"] == "At grading · PSA"
# ... les 4 filtres de la MEME liste : chaque carte possedee est dans « Tout », et dans UN seul des 3 autres au plus
v = r["vues"]
assert v["tous"] == [1, 2, 3, 4, 5, 6, 8] and v["listee"] == [2, 3] and v["collection"] == [4] and v["achetees"] == [1, 5, 6, 8], v
assert not (set(v["listee"]) & set(v["achetees"])) and not (set(v["collection"]) & set(v["achetees"]))        # une carte programmee n'est JAMAIS « pas sur eBay »
assert r["tri"]["recent"] == [8, 6, 5, 4, 3, 2, 1] and r["tri"]["vieux"][0] == 1 and r["tri"]["joueur"][0] == "Bedard" and r["tri"]["cout"] == [8, 1, 3] and r["tri"]["iq"] == [3, 1]
# ... la barre : 2 onglets ; les 4 filtres et le tri dessous ; plus de vue a part pour les achats
# ... 14 h 19 (« trop d'etages : pas besoin de My cards puis Sold, il resterait juste les 5 options ») : UNE rangee de 5 et UN bouton
fb = fn("filtresBarreInv")
assert "const ONGLETS_INV = ['tous', 'achetees', 'listee', 'collection', 'vendue'];" in h and "ONGLETS_INV.map(k =>" in fb
assert "My cards" not in fb and "chip-afinir" not in fb and "triInvHtml" not in fb and fb.count('id="i-plus-f"') == 1
assert 'data-ft="${k}"' in h and "$$('[data-ft]').forEach(b => b.onclick = () => { S.triInv = b.dataset.ft;" in h          # le tri : dans la feuille du bouton rond
assert "function bandeauAFinir(){" in h and "bandeauAFinir();\n  if (MES_CARTES.includes" in h                       # « A finir » : une ligne dans la liste
assert "const MES_CARTES = ['tous', 'achetees', 'listee', 'collection'];" in h and "filtreInv:'tous', rechInv:''" in h
ci = fn("chargerInventaire")
assert "vueAchetees()" not in ci and "serieSuivreInv();" in ci and "rapprocherInv();" in ci
ti = fn("tuileInv")
assert "etatCarte(c)" in ti and "isl-cs" in ti and "e_.cle !== 'pas' ? ''" in ti                      # le conseil : a part, et seulement pour une carte pas sur eBay
# ... une serie en route : l'inventaire ne sort plus de la memoire ; le rapprochement ne la vide pas
assert "S.serieVive = Date.now();\n  suivrePG(r);" in h and "S.serieVive = e.en_cours ? Date.now() : 0;" in h
assert "MEMO.clear(); GARDE_SAUTER.t = Date.now();\n  if (S.serieSuivi) return;" in fn("serieSuivreInv")
assert "'achats_rapprocher', 'photo_identifier'" in h and "API.doublon_regler(p.copie.id, p.carte.id, meme)" in fn("feuilleDoublon")
a = open(os.path.join(RACINE, "ui/app.html"), encoding="utf-8").read()
assert "Not listed" in a and "Is this the same card?" in a and "achats_rapprocher" in a and "Sort and filter" in a
print("OK mes cartes : une liste, un etat par tuile, une carte = une fiche")
