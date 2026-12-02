"""2 dec 2026 (Mathieu : « pourquoi je peux pas miser ?! ») : en « Miser en lot », 4 montants sous le minimum d'eBay
donnaient « Miser sur eBay (0) » sans dire pourquoi. Sous une case trop basse : le minimum d'eBay en rouge ; le bouton
dit combien de mises sont sous le minimum."""
import os
s = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "source", "src_app.html"), encoding="utf-8").read()
i = s.index("function liste(){")
p = s[i:i + 9000]
assert "sous le minimum d’eBay" in p and "below the eBay minimum" in p
assert "sm.textContent = tb ? tt('min ', 'min ') + Math.ceil(x.mise_min)" in p
assert "b.disabled = !n;" in p                                     # toujours bloque : eBay refuserait la mise
assert ".mi-t.mi-bas .mi-case small{color:var(--rouge); font-weight:700}" in s
print("OK test_mise_lot_min")
