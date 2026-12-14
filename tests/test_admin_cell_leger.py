"""14 dec 2026 (Mathieu, enregistrement d'ecran de son iPhone : « beaucoup trop lourd sur un cell, la section admin »). La page
« Aujourd'hui » du tableau de bord faisait 5 ecrans de haut : 21 taches l'une sous l'autre, puis 4 blocs. Sur un cell : « A faire »
montre 4 lignes (le reste derriere « Voir les 21 ») et les 4 blocs tiennent sur une ligne chacun, le detail au toucher. Rien ne
change sur un ecran large (les pages ‹ 1/3 › du 20 nov restent)."""
import os, re
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
h = open(os.path.join(RACINE, "source/src_app.html"), encoding="utf-8").read()
# « A faire » : 4 lignes sur un cell, un bouton pour tout voir ; les pages seulement sur un ecran large
assert ".ceo-todo .ceo-al:not(.tout) > :nth-child(n+5){display:none !important}" in h
assert "data-todo-plus" in h and "`Show all ${todoVu.length}`" in h and "S.ceoTodoTout = !S.ceoTodoTout" in h
assert "if (al && window.ResizeObserver && window.innerWidth >= 700) { let pg = 0;" in h
# les 4 blocs : une ligne chacun (le chiffre qui compte a droite), fermes par defaut sur un cell
assert h.count('class="ceo-c ceo-pli" data-pli') == 2 and h.count('class="ceo-c ceo-mini ceo-pli"') == 2 and h.count('class="ceo-pli-r') == 4
assert ".ceo-pli:not(.ouvert) > :not(.ceo-c-t){display:none !important}" in h and ".ceo-plus, .ceo-pli-r{display:none}" in h
m = re.search(r"/\* 14 dec 2026 \(Mathieu : « beaucoup trop lourd sur un cell.*?\n\}", h, re.S)
assert m and "@media (max-width:699px){" in m.group(0)                      # tout ca : seulement sous 700 px
assert "if (window.innerWidth >= 700) return; vibrer(); t.parentElement.classList.toggle('ouvert')" in h
a = open(os.path.join(RACINE, "ui/app.html"), encoding="utf-8").read()
assert "data-todo-plus" in a and "ceo-pli" in a
print("OK admin sur un cell : 4 taches, 4 lignes, le detail au toucher")
