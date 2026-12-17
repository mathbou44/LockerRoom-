"""17 dec 2026 (p225, Mathieu : « une vue custom expres pour notre post de chaque semaine ; tu devrais etre capable d'aller
chercher l'info par toi-meme »). Le top 5 de la semaine, fige le vendredi, lu sans compte a /semaine/top5.json.
Ici : seulement 5 noms par liste ; rien d'autre que rang, nom, %, mois, lettre et courbe RELATIVE ne sort (aucun prix, aucun
champ de la page Tendances) ; un seul gel par semaine ; un gel rate garde l'ancien fichier ; la route est publique, ne calcule
rien, et se coupe avec les signaux de marche. Aucun reseau."""
import os, sys, tempfile, json, datetime
D = tempfile.mkdtemp()
os.environ["LOCKERROOM_DONNEES"] = D
os.environ["LOCKERROOM_MULTI"] = "1"
os.environ["LOCKERROOM_HEBERGE"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import comptes
comptes.DONNEES = D
import post_semaine as P
P.CHEMIN = os.path.join(D, "post_semaine.json")

J = datetime.datetime
# 1. la cle de la semaine : le dernier vendredi (UTC), le vendredi meme compris
assert P.cle_semaine(J(2026, 12, 17, 14)) == "2026-12-11"          # jeudi -> vendredi d'avant
assert P.cle_semaine(J(2026, 12, 18, 0, 5)) == "2026-12-18"        # vendredi -> lui-meme
assert P.cle_semaine(J(2026, 12, 21, 9)) == "2026-12-18"           # lundi

# 2. la reponse de la page Tendances (celle d'un Pro) : 8 joueurs en hausse, 6 en baisse, avec des champs qui ne doivent PAS sortir
def joueur(i, pct, haut=True):
    return {"nom": f"Joueur {i}", "equipe": "MTL", "lettre": "B+", "indice": 71, "criteres": {"marche": 80}, "note": 7.5,
            "marche": {"vs_mediane_pct": pct, "haut_depuis_j" if haut else "bas_depuis_j": 330 - i * 30, "sous_sommet_pct": -4,
                       "courbe": [1.0, 1.02, 1.01, 1.1, 1.2, 1.0 + abs(pct) / 100.0], "taux": 0.61, "gain": 12}}
R = {"ok": True, "cats": {"haut": [joueur(i, 81 - i * 9) for i in range(8)], "bas": [joueur(10 + i, -40 + i * 5, False) for i in range(6)]},
     "sortes": {"hausses": [{"nom": f"Joueur {i} · Young Guns", "pct": 30 - i, "net": True, "serie": [100, 104, 103, 110, 120, 131], "n": 40, "cle": "x|yg"} for i in range(7)]
                           + [{"nom": "Pas net", "pct": None, "net": False, "serie": [1, 2, 3, 4, 5]}],
                "baisses": [{"nom": "Une seule", "pct": -12, "net": True, "serie": [5, 4, 3, 2, 1]}]}}
x = P.extraire(R, J(2026, 12, 18, 1))
h, b = x["joueurs"]["hausses"], x["joueurs"]["baisses"]
assert len(h) == 5 and len(b) == 5, (len(h), len(b))                           # le top 5, pas plus
assert [e["rang"] for e in h] == [1, 2, 3, 4, 5] and h[0]["nom"] == "Joueur 0" and h[0]["pct"] == 81 and h[0]["mois"] == 11
assert b[0]["pct"] == -40 and b[0]["mois"] == 1 and all(e["pct"] < 0 for e in b)
assert set(h[0]) == {"rang", "nom", "pct", "mois", "lettre", "courbe", "controle"}, set(h[0])       # liste blanche
assert min(h[0]["courbe"]) == 0 and max(h[0]["courbe"]) == 100 and all(isinstance(v, int) for v in h[0]["courbe"])   # relative
assert h[0]["controle"] == 81 + sum(h[0]["courbe"])
txt = json.dumps({k: v for k, v in x.items() if k != "note"})         # la note dit « aucun prix » : on regarde les donnees
for interdit in ("prix", "price", "$", "taux", "gain", "sous_sommet", "indice", "criteres", "equipe", "1.02"):
    assert interdit not in txt, interdit
assert len(x["cartes"]["hausses"]) == 5 and x["cartes"]["hausses"][0]["pct"] == 30
assert set(x["cartes"]["hausses"][0]) == {"rang", "nom", "pct", "courbe", "controle"}
assert x["cartes"]["baisses"] == []                                             # 1 seule carte : la liste reste vide (N_MIN)
# un rang verrouille (reponse d'un compte gratuit) ou sans % ne sort jamais
assert P._joueurs([{"verrou": True, "marche": {"vs_mediane_pct": 50}}] * 9, True) == []
assert P._joueurs([{"nom": "A", "marche": {}}] * 9, True) == []

# 3. le gel : une fois par semaine ; « tendances » n'est appelee que quand il faut geler
appels = []
def tend():
    appels.append(1)
    return R
jeu = J(2026, 12, 17, 14, 30)
assert P.lire() is None
assert P.geler_si_besoin(tend, jeu, log=lambda s: None) == {"fait": True, "semaine": "2026-12-11"}      # 1er passage : tout de suite
assert P.geler_si_besoin(tend, J(2026, 12, 17, 15, 30), log=lambda s: None) == {"deja": True, "semaine": "2026-12-11"} and len(appels) == 1
assert P.geler_si_besoin(tend, J(2026, 12, 18, 0, 30), log=lambda s: None).get("fait") and len(appels) == 2  # vendredi : nouvelle semaine
assert P.lire()["semaine"] == "2026-12-18" and P.lire()["fait_le"] == "2026-12-18T00:30:00Z"
assert P.geler_si_besoin(tend, J(2026, 12, 24, 23), log=lambda s: None).get("deja") and len(appels) == 2  # jeudi suivant : rien
# un gel rate (signaux coupes : listes vides ; ou pas de tendances) garde le fichier de la semaine d'avant
assert P.geler_si_besoin(lambda: {"ok": True, "cats": {}}, J(2026, 12, 25, 1), log=lambda s: None) == {"attend": "listes vides"}
assert P.geler_si_besoin(lambda: None, J(2026, 12, 25, 1), log=lambda s: None) == {"attend": "pas de tendances"}
assert P.lire()["semaine"] == "2026-12-18"
assert not os.path.exists(P.CHEMIN + ".tmp")

# 4. la route : publique (aucun compte), ne calcule rien, sans prix ; coupee avec l'interrupteur des signaux
import server, lockerroom
c = server.app.test_client()
assert "/semaine/" in server._PUBLIQUES
server.api._tendances_iq0 = lambda: (_ for _ in ()).throw(AssertionError("la route ne doit rien calculer"))
r = c.get("/semaine/top5.json")
assert r.status_code == 200 and r.headers["Content-Type"].startswith("application/json"), (r.status_code, r.headers.get("Location"))
assert r.headers.get("X-Robots-Tag") == "noindex"
d = json.loads(r.data.decode("utf-8"))
assert d["ok"] and d["semaine"] == "2026-12-18" and len(d["joueurs"]["hausses"]) == 5 and d["joueurs"]["hausses"][0]["nom"] == "Joueur 0"
assert "$" not in r.data.decode("utf-8")
avant = lockerroom.signaux_marche_actifs
lockerroom.signaux_marche_actifs = lambda: False
try:
    r = c.get("/semaine/top5.json")
    assert r.status_code == 404 and json.loads(r.data) == {"ok": False}
finally:
    lockerroom.signaux_marche_actifs = avant
os.remove(P.CHEMIN)
assert c.get("/semaine/top5.json").status_code == 404                           # pas encore fige : rien, sans erreur
# une autre adresse sous /semaine/ ne donne rien de prive
assert c.get("/semaine/autre.json").status_code in (302, 404)
print("ok test_post_semaine")
