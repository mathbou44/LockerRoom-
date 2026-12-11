"""10 dec 2026 (Mathieu : « ajouter le nouveau produit si pas deja fait ») : 2025-26 Upper Deck The Cup au catalogue.
Le fichier Checklist Insider ecrit ses cotes PAR BOITE (« 1:9 Tins ») : elles n'etaient pas lues, et le produit prenait a la place
les cotes de 2024-25 (Signature Renditions 1:15 au lieu de 1:8)."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
import checklist_import as ci
import catalogue

# 1. la cote par boite : « Tins » ou « Boxes », jamais une cote « Overall », jamais une cote par paquet
assert ci.cote_boite("1:9 Tins") == 9 and ci.cote_boite("1:160 tins") == 160 and ci.cote_boite("1:12 Boxes") == 12 and ci.cote_boite("2:1 Box") == 0.5
assert ci.cote_boite("Random Inserts in Tins") is None and ci.cote_boite("1:9 Tins Overall") is None and ci.cote_boite("1:30 h") is None
assert ci.cote_hobby("1:9 Tins") is None and ci.cote_hobby("1:30 h, 1:90 b") == 30       # la cote par paquet est inchangee
# 2. par boite = 1 / cote, quel que soit le nombre de paquets ; une valeur connue n'est jamais ecrasee
p = {"formats": [{"format": "Boîte hobby", "paquets": None}], "sous_ensembles": [
    {"nom": "A", "par_boite": None, "cote_boite": 8}, {"nom": "B", "par_boite": 0.5, "cote_boite": 8}, {"nom": "C", "par_boite": None}]}
assert ci.par_boite_depuis_cotes(p) == 1 and [s["par_boite"] for s in p["sous_ensembles"]] == [0.125, 0.5, None]
# 3. la cote ecrite dans le fichier de CETTE annee passe avant celle du modele (l'an dernier) ; le nom suit toujours le modele
modele = {"id": "2024-25-x-the-cup", "nom": "2024-25 Upper Deck The Cup", "sport": "hockey",
          "formats": [{"format": "Boîte hobby (tin)", "paquets": 1, "cartes_par_paquet": 6, "boites_par_caisse": 6}],
          "sous_ensembles": [{"nom": "Signature Renditions", "par_boite": 0.0667}, {"nom": "Base", "par_boite": 1}]}
neuf = {"id": "2025-26-upper-deck-the-cup", "nom": "2025-26 Upper Deck The Cup", "sport": "hockey", "formats": [], "notes": [], "cartes": [
            {"sous_ensemble": "Base Set", "numero": "1"}],
        "sous_ensembles": [{"nom": "Signature Renditions", "par_boite": None, "cote_boite": 8}, {"nom": "Base Set", "par_boite": None}]}
neuf, nom_m = ci.cotes_modele(neuf, [modele])
assert nom_m == "2024-25 Upper Deck The Cup" and ci.par_boite_depuis_cotes(neuf) == 1
se = {s["nom"]: s for s in neuf["sous_ensembles"]}
assert se["Signature Renditions"]["par_boite"] == 0.125 and se["Base"]["par_boite"] == 1 and neuf["cartes"][0]["sous_ensemble"] == "Base"
assert "1 sous-ensembles" in neuf["notes"][-1], neuf["notes"]
# 3b. une ligne combinee du modele n'est reprise que si 80 % de ses sous-ensembles existent encore (sinon : 16,8 cartes pour une boite de 6)
modele["groupes_boite"] = [{"libelle": "X ou Base", "par_boite": 1, "sous_ensembles": ["Base", "Signature Renditions", "Disparu 1", "Disparu 2", "Disparu 3"]},
                           {"libelle": "Y", "par_boite": 2, "sous_ensembles": ["Base", "Signature Renditions", "Lavish", "Baroque", "Disparu 1"]}]
neuf2 = {"id": "2025-26-upper-deck-the-cup", "nom": "2025-26 Upper Deck The Cup", "sport": "hockey", "formats": [], "notes": [], "cartes": [],
         "sous_ensembles": [{"nom": n, "par_boite": None} for n in ("Base Set", "Signature Renditions", "Lavish", "Baroque")]}
neuf2, _ = ci.cotes_modele(neuf2, [modele])
assert neuf2["groupes_boite"] == [{"libelle": "Y", "par_boite": 2, "sous_ensembles": ["Base", "Signature Renditions", "Lavish", "Baroque"]}], neuf2["groupes_boite"]
print("OK cotes par boite")

# 4. le produit livre avec l'app
q = catalogue.charger("2025-26-upper-deck-the-cup")
assert q and q["nom"] == "2025-26 Upper Deck The Cup" and q["sortie"] == "2026-12-09" and len(q["cartes"]) == 4463 and len(q["sous_ensembles"]) == 359
assert q["formats"][0] == {"format": "Boîte hobby (tin)", "paquets": 1, "cartes_par_paquet": 6, "boites_par_caisse": 6}
se = {s["nom"]: s for s in q["sous_ensembles"]}
# les cotes publiees dans le fichier, par boite ; aucune cote reprise de 2024-25
for nom, v in (("Logomarks", 0.1111), ("Renditions Relics", 0.1429), ("Signature Renditions", 0.125), ("Signature Renditions Combos", 0.0167),
               ("Signature Renditions Retirement", 0.0063), ("Base", 1), ("Base Rookie Auto Patch", 1)):
    assert se[nom]["par_boite"] == v, (nom, se[nom]["par_boite"])
assert se["Elegant Etchings Auto"]["par_boite"] is None
assert sum(1 for s in q["sous_ensembles"] if s.get("par_boite") is not None) == 7
# chaque sous-ensemble est dans UNE ligne de la boite (ou a sa propre cote) ; les lignes ne nomment que des sous-ensembles qui existent
membres = [m for g in q["groupes_boite"] for m in g["sous_ensembles"]]
assert len(membres) == len(set(membres)) == 357 and set(membres) <= set(se) and set(se) - set(membres) == {"Base", "Base Rookie Auto Patch"}
assert all((se[m]["groupe"] in ("auto", "auto_memo")) == (i == 0) for i, g in enumerate(q["groupes_boite"]) for m in g["sous_ensembles"])
# le total : les 6 cartes de la boite, pas une de plus ; aucune cote manquante
taux = q["_taux"]
assert abs(sum(taux.values()) - 6.0) < 0.01 and len(taux) == 359 and min(taux.values()) > 0, sum(taux.values())
assert not catalogue.etat_cotes(q)["manquantes"]
# une carte 1/1 reste rare ; la carte la plus tiree d'une ligne en prend la plus grande part
assert taux["Black Foil Parallel - Rookie Auto Shield"] < 0.005 < taux["Gold Foil Parallel - Rookie Auto Patch"] < taux["Signature Patches"] < 0.2
codes = set("ANA BOS BUF CGY CAR CHI COL CBJ DAL DET EDM FLA LAK MIN MTL NSH NJD NYI NYR OTT PHI PIT SJS SEA STL TBL TOR UTA VAN VGK WSH WPG".split())
hors = {c["equipe"] for c in q["cartes"] if not set(str(c["equipe"]).split("/")) <= codes}
assert hors <= {"", "Team Canada", "Team USA", "Team Sweden", "Team Finland", "All Star Team", "All Star Team/All Star Team",
                "Team Canada/Team Canada"}, hors
l = next(x for x in catalogue.liste() if x["id"] == "2025-26-upper-deck-the-cup")
assert l["complete"] and not l["cotes_manquantes"] and l["nb_cartes"] == 4463
# 2024-25 reste a part (deux produits, deux saisons)
assert catalogue.charger("2024-25-the-cup")["saison"] == "2024-25" and ci.produit_semblable("2025-26 Upper Deck The Cup", [{"id": "x", "nom": "2024-25 Upper Deck The Cup"}]) is None
print("OK 2025-26 The Cup")

# 5. 10 dec 2026 (Mathieu : « pas jusqu'au 800e joueur ; leur dire qu'ils sont en dessous : X % ou moins ») : l'ecran d'un break garde
# 400 joueurs ; les autres tiennent en UN chiffre, la plus haute chance d'avoir une carte de l'un d'eux
import comptes
comptes.DONNEES = os.environ["LOCKERROOM_DONNEES"]
comptes.MULTI = False
import forfaits
import lockerroom
forfaits.produit_permis = lambda pid: True
api = lockerroom.Api(os.path.join(os.environ["LOCKERROOM_DONNEES"], "cup.db"))
rb = api.analyse_break({"produit_id": "2025-26-upper-deck-the-cup", "boites": 6, "acheteur": True})
ja = rb["joueurs_autres"]
assert rb["ok"] and len(rb["places"]) == 32 and len(rb["joueurs"]) == 400 and ja["n"] == 230 and 0 < ja["p_max"] < 1, (len(rb["places"]), ja)
rb1 = api.analyse_break({"produit_id": "2025-26-upper-deck-the-cup", "boites": 1, "acheteur": True})
assert 0 < rb1["joueurs_autres"]["p_max"] < ja["p_max"]                     # moins de boites : moins de chances
assert api.analyse_break({"produit_id": "2024-25-the-cup", "boites": 6, "acheteur": True})["joueurs_autres"] is None    # 328 joueurs : tous a l'ecran
assert api.analyse_break({"produit_id": "2025-26-upper-deck-the-cup", "boites": 6})["joueurs_autres"] is None            # vue du breaker : pas de joueurs
_src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "source", "src_app.html"), encoding="utf-8").read()
assert 'id="an-autres"' in _src and "chanceTxt(ja.p_max)" in _src and "au.hidden = !!q" in _src and "Pas dans les 400 premiers." in _src
print("OK les joueurs sous les 400 premiers")
