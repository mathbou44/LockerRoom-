"""5 dec 2026 (Mathieu : « quel indicateur me montre que chaque jour + X ventes ont ete analysees ? ») : le compteur des
ventes ajoutees par jour (base_ventes.instantane / compteur) et le tableau « Donnees vivantes » (donnees_vivantes.resume).
Aucun reseau."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
import comptes
comptes.DONNEES = os.environ["LOCKERROOM_DONNEES"]
from datetime import datetime, timedelta
import base_ventes, donnees_vivantes, score_appris, auto_iq

def ajouter(n, jour, depart):
    base_ventes.noter("test " + jour, [{"titre": f"2025-26 Upper Deck Young Guns Joueur {depart + i}", "prix": 10 + i, "le": jour,
                                        "url": f"https://www.ebay.com/itm/{100000000000 + depart + i}"} for i in range(n)], sport="hockey")

J0 = datetime(2026, 12, 1, 9, 0)
# jour 1 : 5 ventes deja la a la premiere mesure, 3 de plus dans la journee -> « + 3 » (on ne sait pas ce qu'il y avait la veille)
ajouter(5, "2026-11-30", 0)
assert base_ventes.instantane(maintenant=J0)["total"] == 5
ajouter(3, "2026-12-01", 5)
r = base_ventes.instantane(maintenant=J0 + timedelta(hours=5))
assert r == {"jour": "2026-12-01", "total": 8, "debut": 5}, r
# jour 2 : 4 de plus, dont 2 arrivees dans la nuit (avant la premiere mesure du jour) : elles comptent pour le jour 2
ajouter(2, "2026-12-01", 8)
base_ventes.instantane(maintenant=J0 + timedelta(days=1))
ajouter(2, "2026-12-02", 10)
base_ventes.instantane(maintenant=J0 + timedelta(days=1, hours=8))
# une vente REVUE (meme recherche, meme lien) ne compte pas deux fois
ajouter(2, "2026-12-02", 10)
base_ventes.instantane(maintenant=J0 + timedelta(days=1, hours=9))
c = base_ventes.compteur(jours=30, maintenant=J0 + timedelta(days=1, hours=9))
assert [(x["jour"], x["ajoutees"], x["total"]) for x in c] == [("2026-12-01", 3, 8), ("2026-12-02", 4, 12)], c
# un jour sans mesure (serveur arrete) : ses ventes vont au jour suivant, rien n'est perdu
ajouter(6, "2026-12-03", 12)
base_ventes.instantane(maintenant=J0 + timedelta(days=3))
c = base_ventes.compteur(jours=30, maintenant=J0 + timedelta(days=3))
assert c[-1] == {"jour": "2026-12-04", "ajoutees": 6, "total": 18}, c
assert base_ventes.par_jour_de_vente(jours=30, maintenant=J0 + timedelta(days=3)) == {"2026-11-30": 5, "2026-12-01": 5, "2026-12-02": 2, "2026-12-03": 6}

# le tableau
M = J0 + timedelta(days=3, hours=1)
r = donnees_vivantes.resume(taches={"slabiq_test": "2026-12-03T15:27:38"}, maintenant=M)
v = r["ventes"]
assert r["ok"] and v["total"] == 18 and v["aujourdhui"] == 6 and v["j7"] == 13 and v["j30"] == 13, v
assert v["compte_depuis"] == "2026-12-01" and v["jours_comptes"] == 3 and len(v["jours"]) == 30
assert v["jours"][-1] == {"jour": "2026-12-04", "ajoutees": 6, "datees": 0} and v["jours"][-2]["ajoutees"] is None and v["jours"][-2]["datees"] == 6
assert r["test_semaine"]["le"] == "2026-12-03T15:27:38"
assert r["site"]["source"] == "depot" and r["site"]["publics"]["ventes_total"] > 100000, r["site"]
assert "prix" not in str(r).lower().replace("prise_mo", ""), "des comptes et des dates : aucun prix"
assert r["alertes"] == [], r["alertes"]

# ce qui est bloque se dit en clair : le score refuse faute de memoire, puis un score trop vieux
score_appris._hist_ajouter({"le": (M - timedelta(days=9)).isoformat(), "ventes": 100000, "accepte": True, "mesure": {"precision": 0.92}})
score_appris._hist_ajouter({"le": (M - timedelta(days=1)).isoformat(), "ventes": 0, "accepte": False,
                            "raison": "memoire libre insuffisante (1305 Mo) : l'ancien modele reste"})
r = donnees_vivantes.resume(maintenant=M, leger=True)
a = [x for x in r["alertes"] if x["k"] == "score"]
assert len(a) == 1 and a[0]["ton"] == "rouge" and a[0]["jours"] == 9 and "memoire" in a[0]["raison"], r["alertes"]
assert r["ventes"] == {} and r["score"]["bloque_memoire"] is True
# le test du site refuse par son garde-fou : alerte rouge ; refuse faute de memoire : orange
auto_iq._hist_ajouter({"le": M.isoformat(), "ok": False, "raison": "garde-fou : l'accord bouge trop"})
assert [x["ton"] for x in donnees_vivantes.resume(maintenant=M, leger=True)["alertes"] if x["k"] == "site"] == ["rouge"]
auto_iq._hist_ajouter({"le": M.isoformat(), "ok": False, "memoire": True, "raison": "memoire libre insuffisante"})
assert [x["ton"] for x in donnees_vivantes.resume(maintenant=M, leger=True)["alertes"] if x["k"] == "site"] == ["or"]
print("ok")
