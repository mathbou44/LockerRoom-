"""28 nov 2026, 10 h 08 (Mathieu : « trop de notifs, c'est comme pas assez ; juste ce qui est réellement utile ») : la cloche
(marche.utiles) ne garde qu'une notification par encan (la plus récente) et plus rien quand l'encan est fini, une nouvelle par
joueur par semaine, plus de « fait jaser », les deals 2 jours, les ventes 30 jours ; et chaque sorte est décrite (plus d'« Info »)."""
import os, sys
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import marche

M = datetime(2026, 11, 28, 10, 0)
def r(cle, titre, texte, min_avant, alerte=None):
    return {"item_id": cle, "titre": titre, "texte": texte, "alerte_id": alerte, "total": 27, "lu": 0, "le": (M - timedelta(minutes=min_avant)).isoformat(timespec="seconds")}
RAW = [r("watch-der:1", "Dernière chance : 4 min", "RAY BOURQUE ROOKIE · mise 27 $ · ta limite 30 $", 2),
       r("watch-fin:1", "44 min : place ta mise", "Ray Bourque · mise 22 $", 42),               # le meme encan : remplacee
       r("fin:2", "Finit dans 44 min : Michael Misa", "", 60 * 7),                             # encan fini depuis longtemps
       r("watch-seuil:3", "Mise max dépassée : Ice Premieres", "", 60 * 30),                   # plus d'un jour : partie
       r("iqh:zayne parekh:2026-48", "SlabIQ de Zayne Parekh : en hausse cette semaine", "Il est maintenant B+ : ses cartes sont plus recherchées", 60),
       r("feu:zayne parekh:2026-48", "Zayne Parekh est en feu", "3 points", 90),               # meme joueur : une seule
       r("buzz:quinn hughes:2026-48", "Quinn Hughes fait jaser", "", 100),
       r("fav:4", "Lane Hutson : deal −34 %", "Lane Hutson · Young Guns", 60 * 60),            # deal de plus de 2 jours
       r("fav:5", "Lane Hutson : deal −20 %", "Lane Hutson · Young Guns", 60 * 3),
       r("vendu:6", "Vendue : Connor Bedard", "Vendue 210 $", 60 * 24 * 10),
       r("vendu:7", "Vendue : vieille", "Vendue 10 $", 60 * 24 * 40),
       r("mb:cole caufield:2026-24", "Cole Caufield : marché bas (−12 %)", "Ses cartes sont sous leur prix habituel.", 60 * 5)]
g = marche.utiles([dict(x) for x in RAW], M)
cles = [x["item_id"] for x in g]
assert cles == ["watch-der:1", "iqh:zayne parekh:2026-48", "fav:5", "vendu:6", "mb:cole caufield:2026-24"], cles
for n in g:
    n.update(marche.decrire(n))
d = {x["item_id"]: x for x in g}
assert d["watch-der:1"]["sorte"] == "encan" and d["watch-der:1"]["detail"].startswith("Finit dans 4 min : dernière chance"), d["watch-der:1"]
assert d["iqh:zayne parekh:2026-48"]["sorte"] == "iq_bonne" and d["iqh:zayne parekh:2026-48"]["sujet"] == "Zayne Parekh"
assert d["iqh:zayne parekh:2026-48"]["detail"] == "En hausse cette semaine : maintenant B+", d["iqh:zayne parekh:2026-48"]
assert d["mb:cole caufield:2026-24"]["sorte"] == "iq_occasion" and d["mb:cole caufield:2026-24"]["sujet"] == "Cole Caufield"
assert d["fav:5"]["detail"] == "−20 % sous sa valeur · 27 $", d["fav:5"]
assert not any(x["sorte"] == "info" for x in g)
# « fait jaser » n'est plus envoye
src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "alarmes.py"), encoding="utf-8").read()
assert "fait jaser\"" not in src and 'f"buzz:' not in src
# l'ecran : l'en-tete et les groupes
app = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "source", "src_app.html"), encoding="utf-8").read()
assert 'class="ecran notifs nx"' in app and "À faire maintenant" in app and 'data-ntf=' not in app.split("async function vueNotifs")[1].split("document.addEventListener")[0].replace("$$('[data-ntf]')", "")
print("OK notifications utiles")
