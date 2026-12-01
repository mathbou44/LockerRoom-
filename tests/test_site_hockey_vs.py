"""1er dec 2026 (Mathieu : « on est tres NHL » ; « quand le monde tape Card Ladder ou Market Movers, on doit sortir aussi ») :
la page /hockey et les comparaisons /vs/card-ladder, /vs/market-movers. Ce qu'on dit des autres est date et a sa source ;
leurs forces sont dites ; aucun prix derive d'eBay ; dans le plan du site."""
import os, sys, re
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ICI)
import server
c = server.app.test_client()
for u, mot in (("/hockey", "LNH"), ("/vs/card-ladder", "Card Ladder"), ("/vs/market-movers", "Market Movers")):
    r = c.get(u + "?lang=fr"); h = r.get_data(as_text=True)
    assert r.status_code == 200 and mot in h, u
    assert 'hreflang="fr"' in h and "<title>" in h, u
assert c.get("/vs/inconnu").status_code == 404
for k, v in server.COMPARAISONS.items():
    assert v["lu"] and (v["app"].startswith("https://apps.apple.com/") or v.get("source")), k
    h = c.get("/vs/" + k + "?lang=en").get_data(as_text=True)
    assert ("App Store listing" in h or v.get("source")) and "not affiliated" in h and v["force"][1] in h, k
    assert v["app"].startswith("https://"), k
sm = open(os.path.join(ICI, "ui", "sitemap.xml"), encoding="utf-8").read()
assert all(("https://slabcoach.com" + u) in sm for u in ("/hockey", "/vs/card-ladder", "/vs/market-movers"))
hk = open(os.path.join(ICI, "ui", "site_hockey.html"), encoding="utf-8").read()
# aucun prix de carte (jamais un prix derive d'eBay) : seulement le prix du Pro et l'exemple « 100 $ de trop » (comme l'accueil)
hk_ = hk.replace("8,99 $ CA", "").replace("$8.99 CAD", "").replace("100 $ de trop", "").replace("by $100", "")
assert not re.search(r"\d+\s?\$|\$\s?\d", hk_), "la page Hockey ne montre aucun prix de carte"
# 1er dec 2026 (Mathieu : « pas mettre directement Puckly : on ne nomme pas le competiteur directement »)
for f in ("server.py", "ui/site_hockey.html", "ui/sitemap.xml", "ui/site_base.html", "ui/site_accueil.html"):
    assert "puckly" not in open(os.path.join(ICI, f), encoding="utf-8").read().lower(), f
assert c.get("/vs/puckly").status_code == 404
print("SITE HOCKEY VS OK")
