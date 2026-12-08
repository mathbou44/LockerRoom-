"""27 nov 2026 (v6) : la regle « A grader » avec les vrais frais, les PSA 8 et la confiance par carte (modeles/a_grader_confiance.json)."""
import os, sys, json, tempfile
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
import a_grader as ag
import deals

# ---- 1. les frais : le palier PSA suit la valeur de la PSA 10 ; la taxe et l'envoi s'ajoutent
T = deals.TAXE_ACHAT
assert ag.frais_psa_de(300) == 56.99 * (1 + T) + 8, "Value (56,99 $ CA) jusqu'a 500 $ US"
assert ag.frais_psa_de(800) == 59.99 * 1.425 * (1 + T) + 8, "au-dela de 500 $ US : Standard"
assert ag.frais_psa_de(2000) == 79.99 * 1.425 * (1 + T) + 8 and ag.frais_psa_de(2500) == 199 * 1.425 * (1 + T) + 8 and ag.frais_psa_de(5000) == 349 * 1.425 * (1 + T) + 8
X = {"raw": 40.0, "psa10": 400.0, "psa9": 120.0, "psa8": 38.0, "c10": 30, "c9": 20, "c8": 10, "c7": 0, "n10": 12, "et_raw": 1.3, "et10": 1.2,
     "p10_90": 400.0, "p10_365": 380.0, "age_j": 300, "fenetre": 60, "annee": 2024, "q": "macklin celebrini young guns", "elan_j": 0.02, "n_j": 3}
a, b = ag.regle(X), ag.regle(X, proprio=True)
assert a["cout"] == (40 + 6) * (1 + T) + ag.frais_psa_de(400) and b["cout"] == deals.net_revente(40) + ag.frais_psa_de(400) and b["cout"] < a["cout"]
assert a["vn"] == 20 / 30 * 120 + 10 / 30 * 38, "pas 10 : une 9 ou une 8 dans la proportion vendue de la carte"
assert ag.regle(dict(X, age_j=100))["v10"] == 400 * 0.8, "une carte de moins de 6 mois : sa PSA 10 x 0,80"
assert ag.regle(dict(X, psa8=None))["vn"] == 20 / 30 * 120 + 10 / 30 * 40 * 0.85, "PSA 8 pas mesuree : 85 % de la raw"
print("FRAIS OK")

# ---- 2. le modele : du texte (jamais pickle), les memes variables, deux versions (acheter la raw / deja a soi)
m = json.load(open(os.path.join(RACINE, "modeles", "a_grader_confiance.json"), encoding="utf-8"))
assert tuple(m["variables"]) == ag.VARIABLES and set(m["modeles"]) == {"achat", "proprio"} and m["promesse"] == ag.PROMESSE == 0.5
assert all(len(v["arbres"]) == 3 and len(v["coef"]) == len(ag.VARIABLES) for v in m["modeles"].values())
assert len(ag.variables(X)) == len(ag.VARIABLES)
c_bon, c_proprio = ag.confiance(X), ag.confiance(X, proprio=True)
perd = dict(X, raw=150.0, psa10=180.0, psa9=90.0, psa8=140.0)                  # meme un 10 ne paie pas
c_perd = ag.confiance(perd)
assert 0 <= c_perd < 0.3 < c_bon <= 1 and 0 <= c_proprio <= 1, (c_bon, c_proprio, c_perd)
B = {"reste10": 100, "seuil": 0.1, "c10": 30, "c9": 20, "c8": 10, "c7": 0}
assert ag.vaut_grader(dict(B, conf=ag.CONFIANCE_MIN)) and not ag.vaut_grader(dict(B, conf=ag.CONFIANCE_MIN - 0.001))
print("CONFIANCE OK", round(c_bon, 3), round(c_proprio, 3), round(c_perd, 3))

# ---- 3. selon le forfait (27 nov 2026) : le gratuit recoit la pastille seule, jamais un chiffre ; le Pro, jamais un prix
e = {"r": 2.5, "s": 0.2, "c": 0.91, "jours": 60, "nom": "Young Guns", "joueur": "Macklin Celebrini", "an": 2024, "raw": 40, "p10": 400, "p9": 120, "g10": 150}
assert ag.pour_client(e, verrou=True) == {"verrou": True, "nom": "Young Guns", "joueur": "Macklin Celebrini", "an": 2024}
assert set(ag.pour_client(e)) == {"r", "s", "c", "jours", "nom", "joueur", "an"} and ag.pour_client(e, prix=True)["g10"] == 150
assert ag.pourquoi_non({"ok": False, "g10": 20, "s": 0.1, "c": 0.99}) == "gain" and ag.pourquoi_non({"ok": False, "g10": 90, "s": 0.1, "c": 0.5}) == "confiance"
assert ag.pourquoi_non({"ok": False, "g10": 90, "s": 0.3, "c": 0.95}) == "chance" and ag.pourquoi_non({"ok": True}) is None
print("FORFAITS OK")

# ---- 4. une liste d'une autre version de la regle n'est jamais montree (27 nov, 18 h 20) : rien jusqu'au nouveau calcul
with open(ag._chemin(), "w", encoding="utf-8") as f:
    json.dump({"version": 5, "cartes": [{"joueur": "X", "grader": True}], "index": [{"ok": True}]}, f)
assert ag.lire() == {"version": 5} and ag.top_tendances()["cartes"] == []
print("ANCIENNE LISTE CACHEE OK")

# ---- 5. le fait du type (27 nov, 21 h 50) : le multiple median d'un type (au moins 5 cartes, 2005 et apres), et le parent d'une parallele
C = [{"annee": 2024, "q": f"joueur{i} young guns", "cle_joueur": f"joueur{i}", "raw": 10.0, "psa10": 10.0 * (12 + i), "c10": 6, "c9": 4, "c8": 0, "c7": 0, "rendement": 1.2 + i / 10} for i in range(5)]
C += [{"annee": 1987, "q": "wayne gretzky o-pee-chee", "cle_joueur": "wayne gretzky", "raw": 20.0, "psa10": 2500.0, "c10": 1, "c9": 9, "c8": 30, "c7": 9}] * 5
M = ag.motifs(C)
assert set(M) == {"young guns"} and M["young guns"]["m"] == 14.0 and M["young guns"]["n"] == 5 and M["young guns"]["p10"] == 0.6, M
with open(ag._chemin(), "w", encoding="utf-8") as f:
    json.dump({"version": ag.VERSION, "types": M, "cartes": [], "index": []}, f)
ag._TYPES_VUS.clear()
t = ag.type_de("2024-25 Upper Deck Young Guns Clear Cut Cutter Gauthier #212", "Cutter Gauthier")
assert t and t["parent"] and t["m"] == 14.0, t
assert ag.top_types(n_min=5)[0]["sorte"] == "young guns"
# 5 dec 2026 (Mathieu : « c'est quoi les tuiles ? x45, c'est intense ») : l'app montre le rendement FRAIS COMPRIS du type (« r »),
# pas le rapport des deux prix (« m ») ; les types sont classes par « r » ; un type sans « r » n'est pas montre ; une liste calculee
# avant ce changement prend « r » dans son index
assert M["young guns"]["r"] == 1.4 and ag.top_types(n_min=5)[0]["r"] == 1.4
M2 = {"cher sans frais": {"m": 45.6, "n": 9, "p10": 0.5, "nom": "A"}, "petit mais payant": {"m": 3.5, "n": 9, "p10": 0.6, "nom": "B", "r": 1.9},
      "moyen": {"m": 9.0, "n": 9, "p10": 0.5, "nom": "C", "r": 1.2}}
with open(ag._chemin(), "w", encoding="utf-8") as f:
    json.dump({"version": ag.VERSION, "types": M2, "cartes": [], "index": []}, f)
assert [t["sorte"] for t in ag.top_types()] == ["petit mais payant", "moyen"], ag.top_types()
idx = [{"j": f"j{i}", "q": f"j{i} cher sans frais", "an": 2024, "raw": 3.0, "p10": 137.0, "r": 1.5 + i / 100} for i in range(6)]
with open(ag._chemin(), "w", encoding="utf-8") as f:
    json.dump({"version": ag.VERSION, "types": M2, "cartes": [], "index": idx}, f)
T3 = ag.top_types()
assert [t["sorte"] for t in T3] == ["petit mais payant", "cher sans frais", "moyen"] and T3[1]["r"] == 1.52, T3
# la tuile de l'app : « r », une phrase qui dit ce que c'est, jamais « m »
_src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "source", "src_app.html"), encoding="utf-8").read()
assert "decFr(String(t.m))" not in _src and "(AG.types || []).filter(t => t.r != null)" in _src
assert "'Les types qui rapportent le plus gradés', 'Card types that pay off most when graded'" in _src and "ag-types-n" in _src
# 8 dec 2026 (Mathieu, capture de Trending) : un seul bandeau (le titre des types n'est plus un `.am-t`) ; une tuile = un type qui
# rapporte (x1,15 et plus), les autres en une ligne ; les rangees encadrees gardent leurs marges quand l'ecran se serre
assert '<div class="ag-types"><div class="ag-types-t">' in _src and '<div class="ag-types"><div class="am-t">' not in _src
assert "TT.filter(t => t.r >= 1.15).slice(0, innerWidth < 700 ? 4 : 6)" in _src and "PLAT = TT.filter(t => t.r < 1.15)" in _src
assert "'Ne rapportent pas, même en 10 : ', 'No gain, even at a 10: '" in _src
assert "html body .tiq-serre .tiq-lm .tiq-m.tiq-mg{padding:8px 14px 8px 10px}" in _src
print("TYPES OK")
