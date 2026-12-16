"""16 dec 2026, 11 h 25 (Mathieu, devant une question SlabIQ « Montreal Canadiens · What letter does this PLAYER deserve » :
« Pas un joueur ca »). Le catalogue range sous « joueur » le sujet de chaque carte : les 32 equipes (cartes a echanger), des
provinces, des oiseaux, des poissons, des mascottes, des « Checklist », des cartes datees. Aucun n'est un joueur : ni cote,
ni question, ni lecture de sa fiche."""
import os, sys, tempfile, re
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ICI)
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
import comptes
comptes.DONNEES = os.environ["LOCKERROOM_DONNEES"]
comptes.DOSSIER_COMPTES = os.path.join(comptes.DONNEES, "comptes")
import indice_joueurs as ij, catalogue

# 1. une equipe, une ville, un surnom d'equipe
for n in ("Montreal Canadiens", "Montréal Canadiens", "Toronto Maple Leafs", "St. Louis Blues", "Utah Mammoth", "Utah Hockey Club", "Maple Leafs",
          "Red Wings", "Tampa Bay", "New York", "Team Canada", "Quebec Nordiques", "Hartford Whalers"):
    assert ij.est_equipe(n) and not ij.est_joueur_possible(n, frozenset()), n
# 2. de vrais joueurs, aux noms piegeux
for n in ("Connor McDavid", "Cole Caufield", "Martin St. Louis", "P.K. Subban", "J.T. Miller", "Marc-Andre Fleury", "Jean-Sebastien Giguere", "Ryan Nugent-Hopkins",
          "Luca Del Bel Belluz", "Rod Brind'Amour", "Mason McTavish", "Gavin McKenna", "Billy Burch", "Frank Calder", "Elias Pettersson", "Tim Stützle",
          "Jordan Kyrou", "Louis Leblanc", "Zachary L'Heureux", "Ukko-Pekka Luukkonen", "Will Smith", "Joe Sakic"):
    assert not ij.est_equipe(n) and ij.est_joueur_possible(n), n
# 3. les sujets de cartes qui ne sont pas des personnes
for n in ("Ontario", "Quebec", "British Columbia", "Newfoundland & Labrador", "Canada Goose", "Bald Eagle", "Bluefish", "Pink Salmon", "Gritty", "Youppi!",
          "SJ Sharkie", "Harvey The Hound", "Wild Wing", "Tusky", "Checklist", "TBD", "Base Set 1-100", "Redemption Card", "Elegant Etchings",
          "Alex Ovechkin - 1/12/24", "Alex Ovechkin - Goal 894 Ties Gretzky 4/4/25", "Elias Pettersson (2025)", "Adam Oates/Brett Hull"):
    assert not ij.est_joueur_possible(n), n
# 4. sur TOUT le catalogue : les 32 equipes d'aujourd'hui sortent ; aucun nom « Prenom Nom » simple n'est retire a tort
J = set()
for p in catalogue.liste():
    for c in (catalogue.charger(p["id"]) or {}).get("cartes") or []:
        if c.get("joueur") and "/" not in c["joueur"]:
            J.add(c["joueur"])
equipes = sorted(n for n in J if ij.est_equipe(n))
assert len(equipes) == 32 and "Montreal Canadiens" in equipes, equipes
retires = [n for n in J if not ij.est_joueur_possible(n)]
suspects = [n for n in retires if not re.search(r"\d| - |[(!]", n) and not ij.est_equipe(n)
            and re.sub(r"\s+", " ", ij._norm(n)) not in ij.non_joueurs_catalogue() and re.sub(r"\s+", " ", ij._norm(n)) not in ij._PAS_DES_PERSONNES]
assert not suspects, suspects
assert len(J) - len(retires) > 1100, (len(J), len(retires))          # les joueurs restent
# 5. le calcul : une equipe n'a jamais de cote ; les vrais joueurs gardent EXACTEMENT les leurs (les rangs ne bougent pas)
F = lambda v, eq, l5=1: {"nhl": {"actif": True, "equipe": eq, "saisons": 4, "l5": l5}, "wiki": {"v60": v, "v20": v // 3}}
base = {"Connor McDavid": F(90000, "EDM"), "Cole Caufield": F(30000, "MTL"), "Zach Benson": F(4000, "BUF"),
        "Montreal Canadiens": {"wiki": {"v60": 400000, "v20": 130000}}, "Ontario": {"wiki": {"v60": 900000, "v20": 300000}},
        "Gritty": {"wiki": {"v60": 50000, "v20": 16000}}}
for i in range(20):                                      # des joueurs ordinaires pour que les rangs veuillent dire quelque chose
    base[f"Joueur {chr(65 + i)}"] = F(500 + i * 10, "BOS", i % 4)
avec = ij.calculer({"joueurs": {}}, base, lambda n: 50)
assert {"Connor McDavid", "Cole Caufield", "Zach Benson"} <= set(avec) and not {"Montreal Canadiens", "Ontario", "Gritty"} & set(avec), set(avec)
vrai = ij.est_joueur_possible; ij.est_joueur_possible = lambda n, nj=None: True            # sans le retrait : les memes chiffres pour les vrais joueurs
tous = ij.calculer({"joueurs": {}}, base, lambda n: 50); ij.est_joueur_possible = vrai
assert {"Montreal Canadiens", "Ontario"} <= set(tous), "avant : l'equipe et la province avaient une cote"
assert all(avec[n]["indice"] == tous[n]["indice"] and avec[n]["criteres"] == tous[n]["criteres"] for n in avec), "aucune cote de joueur ne bouge"
src = open(os.path.join(ICI, "indice_joueurs.py"), encoding="utf-8").read()
assert "    noms = set(base) | set(stats_j)\n" in src, "la population du calcul n'est pas changee (decision SlabIQ : a Mathieu)"
assert "return {n: v for n, v in out.items() if est_joueur_possible(n, nj)}" in src
# 6. la liste des noms a lire (LNH, Wikipedia) et les questions SlabIQ ne voient plus ces noms
dl = open(os.path.join(ICI, "demande_legale.py"), encoding="utf-8").read()
assert "if k and k not in vus and _ij.est_joueur_possible(nm, _nj):" in dl
lr = open(os.path.join(ICI, "lockerroom.py"), encoding="utf-8").read()
assert "or nom in _bq.JOUEURS_EXPERT or not indice_joueurs.est_joueur_possible(nom):" in lr
assert 'not in deja and indice_joueurs.est_joueur_possible(q.get("nom"))]' in lr
import demande_legale
noms = demande_legale._tous_les_noms()
assert "Connor McDavid" in noms and not [n for n in noms if ij.est_equipe(n)] and "Ontario" not in noms and "Gritty" not in noms, [n for n in noms if ij.est_equipe(n)][:5]
print("OK pas un joueur : %d equipes, %d sujets de cartes ; %d noms a lire" % (len(equipes), len(ij.non_joueurs_catalogue()), len(noms)))
