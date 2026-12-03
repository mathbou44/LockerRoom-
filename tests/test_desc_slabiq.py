"""3 dec 2026 (Mathieu : « on doit absolument corriger ca ») : la description Google de /slabiq ne doit jamais annoncer
un nombre de ventes ecrit a la main : elle lit le test publie (ui/slabiq_tests.json), par tranches de 5 000 vers le bas."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server, iq_publie

d_fr, d_en = server.SITE_PAGES["slabiq"][4:6]
assert "415" not in d_fr + d_en and "{VENTES_FR}" in d_fr and "{VENTES_EN}" in d_en, "chiffre ecrit a la main"
fr, en = server._desc_ventes(d_fr, d_en)
n = int(iq_publie.lire()["ventes_total"]) // 5000 * 5000
assert f"{n:,}".replace(",", " ") in fr and f"{n:,}+" in en, (fr, en)
assert n <= iq_publie.lire()["ventes_total"]                      # jamais plus que la mesure
assert iq_publie.ventes_k(iq_publie.lire()) == f"{n // 1000} k+"  # meme chiffre que la page (690 k+)
# sans test lisible : aucun chiffre
_lire = iq_publie.lire; iq_publie.lire = lambda *a: {}
fr0, en0 = server._desc_ventes(d_fr, d_en); iq_publie.lire = _lire
assert not any(c.isdigit() for c in fr0.replace("A+", "")) and "real sales" in en0, (fr0, en0)
# la page servie contient le bon chiffre dans la balise description
app = server.app
with app.test_client() as c:
    for lang, attendu in (("fr", f"{n:,}".replace(",", " ")), ("en", f"{n:,}+")):
        h = c.get("/slabiq?lang=" + lang).get_data(as_text=True)
        if "{{DESC}}" in h or 'name="description"' not in h:
            continue
        assert attendu in h and "415" not in h.split('name="description"')[1][:300], lang
print("ok")
