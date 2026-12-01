"""1er dec 2026 : le film de l'accueil (20 s, sans son) : servi sans connexion, une version par langue, rien si « reduire les animations »."""
import os, re
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
acc = open(os.path.join(R, "ui", "site_accueil.html"), encoding="utf-8").read()
srv = open(os.path.join(R, "server.py"), encoding="utf-8").read()
assert '<video id="hero-film" muted loop playsinline preload="none"' in acc
assert "prefers-reduced-motion: reduce" in acc and "'/film/hero_' + l + '.mp4'" in acc
assert "v.pause()" in acc                                   # hors de l'ecran, il s'arrete
for l in ("fr", "en"):
    for x in ("mp4", "jpg"):
        f = os.path.join(R, "ui", "film", f"hero_{l}.{x}")
        assert os.path.getsize(f) < 2_500_000, f            # leger
assert '"/film/"' in srv                                    # public (pas de connexion)
assert 'class="visuel"' not in acc                          # les 3 tuiles (prix d'exemple) sont parties
print("OK test_site_film")
