"""16 dec 2026, 8 h 23 (Mathieu, ses captures : « Best price $500 · AC Games » sous « 2025-26 Upper Deck The Cup », et les deux
fiches des magasins : une boite de SOCCER, « 2025-26 Panini Select Road to FIFA World Cup Soccer International Hobby Box » ;
« Correction tres importante a faire !!! Pas du tout le bon produit. Assure-toi que tous les sets dans la section break sont
les bons produits »). Sur le VRAI catalogue : chaque produit ne reconnait que son propre nom, ecrit en entier."""
import os, sys, tempfile, json, time, io, contextlib
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ICI)
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
import comptes
comptes.DONNEES = os.environ["LOCKERROOM_DONNEES"]
import boites_prix as bp, catalogue

CAT = [{"id": p["id"], "nom": p.get("nom"), "saison": p.get("saison")} for p in catalogue.liste()]
ID = {p["nom"]: p["id"] for p in CAT}
P = lambda t: bp.produit_de(t, CAT)
# a. ses deux fiches, mot pour mot : ce n'est AUCUN de nos produits
for t in ("2025-26 Panini Select Road to FIFA World Cup Soccer International Hobby Box", "2025-26 Panini Select Road to the FIFA World Cup Hobby Box"):
    assert P(t) is None, t
    assert bp.pourquoi_pas(t, {"nom": "2025-26 Upper Deck The Cup", "saison": "2025-26"}) == "nom du set absent"
# b. la vraie boite, comme les magasins l'ecrivent
assert P("2025-26 Upper Deck The Cup Hockey Hobby Box") == ID["2025-26 Upper Deck The Cup"]
assert P("2024-25 Upper Deck The Cup Hockey Hobby Box (Pre-Order)") == ID["2024-25 Upper Deck The Cup"]
assert P("Upper Deck - 2025-2026 - Hockey - The Cup - Hobby Box") == ID["2025-26 Upper Deck The Cup"]
# c. les 15 produits d'un seul mot : un autre produit qui porte ce mot n'est jamais accepte
for t in ("2025-26 Upper Deck Marvel Premier Hobby Box", "2025-26 Panini Prizm Premier League Soccer Hobby Box", "2025-26 Topps Chrome Ice Hockey Hobby Box",
          "2025-26 Panini Stature Basketball Hobby Box", "2025-26 Upper Deck Marvel Allure Hobby Box", "2025-26 Upper Deck Team Canada Juniors Hockey Hobby Box",
          "2025-26 O-Pee-Chee Glossy Hockey Hobby Box", "2025-26 Upper Deck Series 1 Hockey Hobby Box FOTL", "2025-26 Upper Deck SP Authentic Sapphire Hockey Hobby Box",
          "2025-26 Upper Deck Stanley Cup Champions Hockey Hobby Box", "2025-26 Leaf Metal Hockey Hobby Box", "2025-26 Upper Deck Credentials Basketball Hobby Box",
          "2025-26 Upper Deck Artifacts Hockey Hobby Box", "2025-26 Upper Deck MVP Hockey Hobby Box"):       # (Artifacts et MVP au catalogue : 2026-27)
    assert P(t) is None, (t, P(t))
# d. un titre sans saison n'est jamais accepte ; la saison decide entre deux annees du meme set
assert P("Upper Deck The Cup Hockey Hobby Box") is None and P("Upper Deck Premier Hockey Hobby Box") is None
assert P("2025-26 Upper Deck Premier Hockey Hobby Box") == ID["2025-26 Upper Deck Premier"] and P("2024-25 Upper Deck Premier Hockey Hobby Box") == ID["2024-25 Upper Deck Premier"]
# e. CHAQUE produit du catalogue : son titre de magasin le rend, lui et lui seul ; avec un mot d'un autre produit, plus personne
for p in CAT:
    if "set" in bp._norm(p["nom"]).split():       # un coffret (« Box Set ») n'est pas une boite hobby : jamais de prix de magasin
        continue
    t = p["nom"] + " Hockey Hobby Box"
    assert [q["id"] for q in CAT if bp.pourquoi_pas(t, q) is None] == [p["id"]], (p["nom"], [q["nom"] for q in CAT if bp.pourquoi_pas(t, q) is None])
    assert P(p["nom"] + " Hockey Hobby Box - Pre-Order, release date Dec 17 2026") == p["id"], p["nom"]
    for mot in ("Panini", "Soccer", "Marvel", "Platinum Edition Deluxe", "World"):
        assert P(p["nom"].replace(p["saison"] + " ", p["saison"] + " " + mot + " ") + " Hockey Hobby Box") is None, (p["nom"], mot)
# e2. 16 dec, 11 h 35 : la 1re passe en ligne, lue au journal (26 produits sur 27 ont un prix ; chaque titre retenu est le bon
#     produit). De vraies boites ecartees pour un mot de boutique : elles reviennent ; les autres produits restent dehors.
for t, nom in (("2025-26 Upper Deck Series 2 Hockey Hobby Box (Canada Only)", "2025-26 Upper Deck Series 2"),
               ("2025-26 Upper Deck Skybox Metal Universe Hockey Hobby Box (Canada Only)", "2025-26 SkyBox Metal Universe"),
               ("2025-26 Upper Deck SP Game Used Edition Hockey Hobby Box (Canada Only)", "2025-26 SP Game Used"),
               ("2025-26 Upper Deck O-Pee-Chee Hockey Hobby Box (Canada Only)", "2025-26 O-Pee-Chee"),
               ("Upper Deck - 2025-26 - Hockey - O-Pee-Chee - OPC - Trading Card Hobby Box", "2025-26 O-Pee-Chee"),
               ("2025-26 Upper Deck The Cup Hockey Hobby Box", "2025-26 Upper Deck The Cup"), ("Upper Deck: 2025-2026 Hockey Metal Universe Hobby Box", "2025-26 SkyBox Metal Universe")):
    assert P(t) == ID[nom], (t, P(t))
for t in ("Upper Deck - 2025-26 - Hockey - SP Game Used - CHL Edition - Hobby Box", "2025-26 Upper Deck CHL SP Game Used Hobby Box", "2025-26 Upper Deck Parkhurst Champions Hockey Hobby Box",
          "2025-26 Upper Deck Black Diamond Hobby Box (CDD Exclusive)", "2025-26 Hockey - Upper Deck Series 1 - Paquet - Hobby (anglais)", "2025-26 Topps Merlin Premier League Cards Hobby Box",
          "Panini - 2024-25 - Soccer - Prizm - English Premier League - Hobby Box", "2025-26 Upper Deck Team Canada Juniors Hockey Hobby Box", "Upper Deck - 2025-26 - Hockey - O-Pee-Chee Platinum - OPC - Hobby Box" if False else "2025-26 Upper Deck O-Pee-Chee Glossy OPC Hockey Hobby Box"):
    assert P(t) is None, (t, P(t))
# f. la recherche tapee dans le magasin porte le nom du set avec son orthographe
assert bp.requete_set("2025-26 Upper Deck The Cup") == "The Cup" and bp.requete_set("2025-26 O-Pee-Chee Platinum") == "O-Pee-Chee Platinum"

# g. en ligne : le fichier lu par l'ANCIENNE reconnaissance ne s'affiche plus ; la passe suivante remet le suivi des prix a zero
#    pour le produit trompe, et garde celui des autres
cup, s1 = ID["2025-26 Upper Deck The Cup"], ID["2025-26 Upper Deck Series 1"]
vieux = {"le": time.time(), "version": 2, "magasins": [m["id"] for m in bp.MAGASINS],
         "produits": {cup: [{"titre": "2025-26 Panini Select Road to FIFA World Cup Soccer International Hobby Box", "prix": 499.99, "dispo": True, "url": "https://acgamesonline.com/products/x", "magasin": "acgames", "magasin_nom": "AC Games"},
                            {"titre": "2025-26 Panini Select Road to the FIFA World Cup Hobby Box", "prix": 769.0, "dispo": True, "url": "https://www.ersportscards.ca/products/y", "magasin": "eastridge", "magasin_nom": "Eastridge Sports Cards"}],
                      s1: [{"titre": "2025-26 Upper Deck Series 1 Hockey Hobby Box", "prix": 150.0, "dispo": True, "url": "https://gamebreakers.ca/products/s1", "magasin": "gamebreakers", "magasin_nom": "Gamebreakers"}]},
         "historique": {cup: [{"j": "2026-12-14", "min": 499.99, "med": 634.5, "n": 2}], s1: [{"j": "2026-12-14", "min": 150.0, "med": 150.0, "n": 1}]}}
json.dump(vieux, open(bp._chemin(), "w", encoding="utf-8"))
bp._MEM.update(t=0, d=None)
assert bp.pour(cup) is None and bp.pour(s1) is None, "une ancienne lecture ne s'affiche plus"
REP = {"gamebreakers": [{"title": "2025-26 Upper Deck Series 1 Hockey Hobby Box", "price_min": "149.99", "price_max": "149.99", "available": True, "url": "/products/s1", "handle": "s1"}],
       "acgamesonline": [{"title": "2025-26 Panini Select Road to FIFA World Cup Soccer International Hobby Box", "price_min": "499.99", "price_max": "499.99", "available": True, "url": "/products/x", "handle": "x"},
                         {"title": "2025-26 Upper Deck Series 1 Hockey Hobby Box FOTL", "price_min": "399.99", "price_max": "399.99", "available": True, "url": "/products/f", "handle": "f"}]}
qs = []
def faux_get(url):
    qs.append(url)
    return {"resources": {"results": {"products": next((v for k, v in REP.items() if "//" + k in url or "//www." + k in url), [])}}}
bp._get = faux_get
sortie = io.StringIO()
with contextlib.redirect_stdout(sortie):
    out = bp.rafraichir(CAT, [m for m in bp.MAGASINS if m["id"] in ("gamebreakers", "acgames")], pause=0)
assert cup not in out and [o["prix"] for o in out[s1]] == [149.99], out
d = bp._lire_brut()
assert d["version"] == bp.VERSION == 3 and cup not in d["historique"], "le suivi du produit trompe repart de zero"
assert [x["j"] for x in d["historique"][s1]][0] == "2026-12-14" and len(d["historique"][s1]) == 2, "le suivi des autres est garde"
assert bp.pour(cup) is None and bp.pour(s1)["meilleur"]["prix"] == 149.99
assert any("q=the+cup+hockey" in u for u in qs) and any("q=2025-26+the+cup" in u for u in qs) and any("o-pee-chee" in u for u in qs), "on cherche le vrai nom"
j = sortie.getvalue()
assert "Boites : 2025-26 Upper Deck Series 1 : 1 offre(s) · Gamebreakers « 2025-26 Upper Deck Series 1 Hockey Hobby Box » 150 $" in j, j[:400]
assert "Boites (ecarte) : « 2025-26 Upper Deck Series 1 Hockey Hobby Box FOTL » · AC Games · 400 $ · mots en trop : fotl" in j, j[-600:]
assert "sans prix :" in j and "2025-26 Upper Deck The Cup" in j.split("sans prix :")[1]
# i. le prix d'une boite scellee tire des VENTES (verdict « ouvrir ou garder scellee ») : la meme rigueur sur le nom
V = lambda titre, nom: bp.vente_de_la_boite(titre, next(p for p in CAT if p["nom"] == nom), CAT)
assert V("2025-26 Upper Deck The Cup Hockey Factory Sealed Hobby Box", "2025-26 Upper Deck The Cup")
assert V("25-26 UD The Cup Hockey Hobby Box SEALED 🔥 Schaefer Misa RPA?", "2025-26 Upper Deck The Cup")
assert V("2025 Upper Deck The Cup hobby box sealed", "2025-26 Upper Deck The Cup"), "une annee seule : accepte, comme avant"
assert not V("2025-26 Panini Select Road to FIFA World Cup Soccer Hobby Box", "2025-26 Upper Deck The Cup")
assert not V("2025-26 Upper Deck Stanley Cup Champions Box Set", "2025-26 Upper Deck The Cup")
assert not V("2024-25 Upper Deck The Cup Hockey Hobby Box", "2025-26 Upper Deck The Cup"), "l'autre saison"
assert not V("2025-26 O-Pee-Chee Platinum Hockey Hobby Box", "2025-26 O-Pee-Chee"), "un produit plus precis du catalogue"
assert V("2025-26 O-Pee-Chee Platinum Hockey Hobby Box", "2025-26 O-Pee-Chee Platinum") and V("2025-26 Upper Deck O-Pee-Chee Hockey Hobby Box", "2025-26 O-Pee-Chee")
assert not V("2025-26 Upper Deck Marvel Premier Hobby Box", "2025-26 Upper Deck Premier") and not V("2025-26 Upper Deck Series 1 Hobby Case 12 Box", "2025-26 Upper Deck Series 1")
assert not V("2025-26 Upper Deck Series 1 Hockey Blaster Box", "2025-26 Upper Deck Series 1") and not V("2025-26 Upper Deck Series 1 Hobby Pack", "2025-26 Upper Deck Series 1")
assert "_bp.vente_de_la_boite(v[\"titre\"], prod, _tous)" in open(os.path.join(ICI, "valeur_produit.py"), encoding="utf-8").read()
# h. l'ecran : le nom du produit tel que le magasin l'ecrit, sous chaque prix
src = open(os.path.join(ICI, "source", "src_app.html"), encoding="utf-8").read()
assert '<small class="bx-t">${esc(o.titre)}</small>' in src and ".bx-o small.bx-t{" in src
assert "bx-t" in open(os.path.join(ICI, "ui", "app.html"), encoding="utf-8").read()
print("OK boites : le bon produit, a la lettre (saison, nom du set en entier, aucun mot de trop)")
