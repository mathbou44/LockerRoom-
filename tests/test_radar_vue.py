"""1er dec 2026 (Mathieu : « il choisit ses joueurs dans My Radar, mais My Radar lui montre un paquet d'autres affaires ») :
deux onglets dans la meme pilule : « SlabCoach » (tout, comme avant) et « Mon radar » (seulement ses joueurs et ses equipes,
B+ et mieux). Les deux radars (Pro / Gratuit et Admin / Platine) ; l'equipe du joueur vient des alignements de la LNH."""
import os, re, sys
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ICI)
s = open(os.path.join(ICI, "source", "src_app.html"), encoding="utf-8").read()
assert "const RV_MIN = 73;" in s and "[73, 'B+']" in s, "Mon radar commence a B+"
assert s.count("pilRadarVue(") >= 3 and "${pilRadarVue('md-cfg'" in s and "${pilRadarVue('dr-fil'" in s
assert "x.score != null && x.score >= RV_MIN && dansMonRadar(x, CR)" in s
assert "brancherRadarVue(document, () => chargerDeals());" in s and "brancherRadarVue(z, () => { S.mdMax = 40; peindre(); });" in s
assert "RV === 'moi' ? videMonRadar(CR, 'dr-fil')" in s and "RV === 'moi' ? videMonRadar(CR, 'md-cfg')" in s
# le nombre de l'accueil reste celui du radar SlabCoach : le filtre « Mon radar » vient APRES le compte
i = s.index("nbDealsGarde(nAff); radarListe("); assert i < s.index("if (RV === 'moi') { const T = ")
# la logique, rejouee en Python
eq_abr = dict(re.findall(r"'?([A-Z][a-z]+(?: [A-Z][a-z]+)?)'?: '([A-Z]{3})'", s[s.index("const EQ_ABR = {"):s.index("};", s.index("const EQ_ABR = {"))]))
assert len(eq_abr) == 32 and eq_abr["Oilers"] == "EDM" and eq_abr["Maple Leafs"] == "TOR"
import indice_joueurs
assert set(eq_abr.values()) <= set(indice_joueurs.EQUIPES_NOM), "une abreviation inconnue de la LNH"
import series
series._MEM.update(t=9e18, d={"joueurs": {"connor mcdavid": "EDM"}, "phase": "hors"})
assert series.equipe_de("Connor McDavid") == "EDM" and series.equipe_de("Personne") is None, "l'equipe, meme hors saison"
src = open(os.path.join(ICI, "lockerroom.py"), encoding="utf-8").read()
assert 'eq_ = series.equipe_de(j)' in src and 'x["eq"] = eq_' in src
print("RADAR VUE OK")
