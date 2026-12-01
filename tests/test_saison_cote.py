# 30 nov 2026 (Mathieu : « Evan Bouchard, top 3 defenseur, comment ca se fait que c'est un B ? » ; « un excellent joueur qui a
# une moins bonne saison, sa cote va baisser d'une demi-cote ») : la saison LNH en cours bouge la cote d'un demi-cran.
import os
import sys
import tempfile

os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from datetime import date  # noqa: E402

import bareme_iq as bq  # noqa: E402
import indice_joueurs as ij  # noqa: E402

J = date(2026, 11, 30)


def fiche(pos, mj, pts, avant):
    return {"nhl": {"pos": pos, "actif": True, "equipe": "EDM", "saison": {"gamesPlayed": mj, "points": pts},
                    "par_saison": [{"l": "NHL", "s": s, "gp": gp, "p": p} for s, gp, p in avant]}}


# 1. le demi-cran est la lettre suivante (B en feu = B+, plus 72 = B)
assert bq.lettre_joueur(bq.cran(bq.NOTE["B"], 1)) == "B+"
assert bq.lettre_joueur(bq.cran(bq.NOTE["B+"], 1)) == "A-"
assert bq.lettre_joueur(bq.cran(bq.NOTE["A"], -1)) == "A-"
assert bq.lettre_joueur(bq.cran(bq.NOTE["A"], 1, plafond="A")) == "A"          # la saison seule ne fait pas un A+
assert bq.lettre_joueur(bq.cran(bq.NOTE["A+"], 1, plafond="A")) == "A+"        # ni ne baisse un A+
assert bq.lettre_joueur(bq.cran(bq.NOTE["C"], -1, plancher="C")) == "C"        # sous C : pas de demi-cran
assert bq.cran(70.0, 0) == 70.0

# 2. les regles de la saison
base = {"Bouchard": fiche("D", 19, 31, [(20242025, 82, 67), (20252026, 82, 95)]),       # 1er D : elite
        "Moyen D": fiche("D", 20, 6, [(20242025, 82, 20), (20252026, 82, 22)]),
        "Vedette en creux": fiche("C", 20, 10, [(20242025, 82, 90), (20252026, 82, 88)]),  # 0,5 pt/m vs 1,09 : sous ses standards
        "Percee": fiche("C", 20, 18, [(20242025, 82, 45), (20252026, 82, 50)]),           # 0,9 vs 0,58 : au-dessus
        "Trop tot": fiche("D", 8, 12, [(20252026, 82, 40)]),                              # moins de 15 matchs : rien
        "Gardien": fiche("G", 20, 1, [(20252026, 60, 2)])}
for k in range(70):                                     # assez de joueurs par position (et la percee hors du top 20)
    base["A%d" % k] = fiche("C", 20, 5 + k % 30, [(20252026, 82, 5 + 2 * (k % 30))])
    base["D%d" % k] = fiche("D", 20, 8 + k % 10, [(20252026, 82, 30 + k % 10)])
S = ij.saisons(base, J)
assert S["Bouchard"]["cran"] == 1 and S["Bouchard"]["raison"] == "elite" and S["Bouchard"]["rang"] == 1, S["Bouchard"]
assert S["Moyen D"]["cran"] == 0, S["Moyen D"]
assert S["Vedette en creux"]["cran"] == -1 and S["Vedette en creux"]["raison"] == "sous_standards", S["Vedette en creux"]
assert S["Percee"]["cran"] == 1 and S["Percee"]["raison"] == "au_dessus", S["Percee"]
assert "Trop tot" not in S and "Gardien" not in S
assert ij.saisons({"Seul": fiche("D", 19, 31, [(20252026, 82, 95)])}, J)["Seul"]["cran"] == 0     # top 1 sur 1 : rien

# 3. dans la cote du joueur : B (marche) -> B+ par la saison ; jamais quand Mathieu l'a cote lui-meme
bq._note_joueur0 = lambda nom, c=None, recrue=False, jeune=False: (float(bq.NOTE["B"]), "B", "marche")
bq.saison_joueur = lambda nom: {"cran": 1, "raison": "elite"} if nom == "Bouchard" else {"cran": -1} if nom == "Creux" else {}
assert bq.note_joueur("Bouchard")[1] == "B+"
assert bq.note_joueur("Bouchard", saison=False)[1] == "B"          # la cote marche classe sans la saison (pas de boucle)
assert bq.note_joueur("Creux")[1] == "B-"
assert bq.note_joueur("Autre")[1] == "B"
bq._APPRIS.update(t=9e18, d={"bouchard": "B"})
assert bq.note_joueur("Bouchard")[1] == "B"                         # sa reponse dans « SlabIQ demande » passe avant tout
print("OK test_saison_cote")
