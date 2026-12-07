"""13 nov 2026 (Mathieu, la Gauthier Signature Swatches /49) : 1) « The Cup Signatures Swatches » (erreur du vendeur) est
l'insert d'ICE ; 2) une patch 2 couleurs vaut ~60 % d'une 4 couleurs : les ventes sont ramenees aux couleurs de la carte."""
import os, sys, tempfile
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import comptes
comptes.DONNEES = os.environ["LOCKERROOM_DONNEES"]
import cartes_match, patchs
# 1. le titre fautif
c = cartes_match.cible_titre("2025-26 Upper Deck The Cup Signatures Swatches Cutter Gauthier #SS-CG /49")
assert not cartes_match.raisons_refus(c, "2025/26 Upper Deck Ice Hockey Signature Swatches Cutter Gauthier Auto Patch 23/49")
assert cartes_match.raisons_refus(c, "2025-26 Upper Deck The Cup Rookie Auto Patch Cutter Gauthier /99")
assert "sigpatches" in cartes_match._norm("2025-26 The Cup Signature Patches Bedard")          # The Cup Signature Patches reste The Cup
assert "the cup" in cartes_match._norm("2025-26 The Cup Signature Patches Bedard")
# 2. le bareme
assert patchs.du_titre("Bedard RPA 3 color patch /99") == 3 and patchs.du_titre("two-color patch") == 2
assert patchs.du_titre("Gauthier Signature Swatches logo patch") == 5 and patchs.du_titre("Gauthier auto /49") is None
assert abs(patchs.facteur(2, 4) - 0.6) < 1e-9 and patchs.facteur(None, 4) == 1.0 and patchs.facteur(4, 1) > 2.5
assert not patchs.est_patch("2015 Young Guns McDavid") and patchs.est_patch("Signature Swatches auto")
# la carte : 2 couleurs (photo) ; les ventes : 4, 4, 1 couleurs et une inconnue
lu = {"http://x/carte.jpg": 2, "http://x/a.jpg": 4, "http://x/b.jpg": 4, "http://x/c.jpg": 1, "http://x/d.jpg": None}
patchs.compter = lambda urls: {u: lu.get(u) for u in urls}
ventes = [{"titre": "Gauthier Signature Swatches", "prix": 285, "photo": "http://x/a.jpg"},
          {"titre": "Gauthier Signature Swatches", "prix": 250, "photo": "http://x/b.jpg"},
          {"titre": "Gauthier Signature Swatches", "prix": 41, "photo": "http://x/c.jpg"},
          {"titre": "Gauthier Signature Swatches", "prix": 150, "photo": "http://x/d.jpg"}]
r, n, vv = patchs.ajuster("Gauthier Signature Swatches /49", "http://x/carte.jpg", ventes)
assert n == 2 and r < 0.9, (r, n)
assert [v["couleurs"] for v in vv] == [4, 4, 1, None]
assert abs(vv[0]["prix_patch"] - 171) < 0.5 and abs(vv[2]["prix_patch"] - 41 * 0.6 / 0.35) < 0.5
# pas une patch, ou rien de connu : la valeur ne bouge pas
assert patchs.ajuster("McDavid Young Guns", "http://x/carte.jpg", ventes)[0] == 1.0
patchs.compter = lambda urls: {}
assert patchs.ajuster("Gauthier Signature Swatches /49", "http://x/carte.jpg", ventes)[0] == 1.0
print("PATCHS OK", r)
# 19 nov 2026 (Perreault 1 couleur, ventes sans photo) : une patch pauvre contre des ventes inconnues -> comme 3 couleurs
_v = [{"prix": 270.0, "titre": "2025 Premier Gabe Perreault Rookie Auto Patch /99"}, {"prix": 280.0, "titre": "2025 Premier Gabe Perreault Rookie Auto Patch /99"}]
_r, _n, _ = patchs.ajuster("2025 Premier Gabe Perreault Rookie Auto 1 color Patch /99", None, _v, photos=False)
assert _n == 1 and abs(_r - 0.35 / 0.80) < 0.01, _r
_r, _n, _ = patchs.ajuster("2025 Premier Gabe Perreault Rookie Auto 4 color Patch /99", None, _v, photos=False)
assert _r == 1.0, _r                      # une belle patch ne monte pas sur des ventes inconnues
print("PATCHS pauvres OK")
# 7 dec 2026 (Mathieu, une Frank Nazar The Cup Rookie Patch Auto /249 a une couleur : « 25 ?? ») : neuf ventes, la patch lue sur
# une seule ; les autres comptees comme des 3 couleurs et coupees de 56 % (« se vend 62 $ », mise max 25 $) alors que deux d'entre
# elles (136 $, 141 $) etaient des une couleur. Le garde-fou : pas sous la vente la moins chere de la meme carte, moins 10 %.
patchs.compter = lambda urls: {u: {"http://x/c.jpg": 1, "http://x/5.jpg": 3}.get(u) for u in urls}
_N = [{"titre": "2024 The Cup Frank Nazar RPA /249", "prix": p, "photo": f"http://x/{i}.jpg"} for i, p in enumerate([210, 136, 141, 218, 260, 462, 536, 370, 313])]
_r, _n, _vv = patchs.ajuster("24-25 THE CUP ROOKIE PATCH AUTO FRANK NAZAR 210/249", "http://x/c.jpg", _N)
assert _n == 1 and [v["prix"] for v in _vv if v.get("patch_proche")] == [136, 141], _vv      # les deux ventes basses : pas coupees
assert all(v["prix_patch"] == v["prix"] for v in _vv if v.get("patch_proche")) and _vv[0]["prix_patch"] < 100 and _vv[5]["couleurs"] == 3
assert patchs.plancher(_n, _vv) == 122.4 and patchs.valeur_ajustee(141.5, _r, _n, _vv) == (122.4, 122.4)
assert patchs.valeur_ajustee(100.0, _r, _n, _vv) == (100.0, 122.4)            # jamais au-dessus de la valeur de depart
assert patchs.valeur_ajustee(400.0, 0.9, _n, _vv) == (360.0, None)            # au-dessus du plancher : rien ne change
# la regle du 19 nov reste entiere quand les ventes ne montrent rien : deux ventes collees, ou moins de 4 ventes
_r2, _n2, _v2 = patchs.ajuster("2025 Premier Gabe Perreault Rookie Auto 1 color Patch /99", None, _v, photos=False)
assert patchs.plancher(_n2, _v2) is None and patchs.valeur_ajustee(275.0, _r2, _n2, _v2) == (round(275.0 * _r2, 2), None)
_c4 = [{"prix": p, "titre": "2025 Premier Gabe Perreault Rookie Auto Patch /99"} for p in (270.0, 280.0, 265.0, 290.0)]
_r3, _n3, _v3 = patchs.ajuster("2025 Premier Gabe Perreault Rookie Auto 1 color Patch /99", None, _c4, photos=False)
assert abs(_r3 - 0.35 / 0.80) < 0.01 and patchs.plancher(_n3, _v3) is None        # quatre ventes au meme prix : aucune n'est « basse »
# une belle patch (3 couleurs et plus) : jamais de plancher ; une vente basse dont la patch est CONNUE ne sert pas de plancher
assert patchs.plancher(4, _vv) is None and patchs._seuil_pauvre(3, _N) is None
_k = [dict(v) for v in _N]; _k[1]["titre"] = "Nazar RPA 3 color patch /249"; _k[2]["titre"] = "Nazar RPA 2 color patch /249"
_rk, _nk, _vk = patchs.ajuster("24-25 THE CUP ROOKIE PATCH AUTO FRANK NAZAR 210/249", "http://x/c.jpg", _k)
assert patchs.plancher(_nk, _vk) is None, patchs.plancher(_nk, _vk)
# le budget du jour epuise laisse une trace, et rien n'est lu
import io, contextlib
del patchs.compter
import importlib; importlib.reload(patchs)
patchs._JOUR.update(j=__import__("datetime").date.today().isoformat(), n=patchs.APPELS_JOUR)
_b = io.StringIO()
with contextlib.redirect_stdout(_b):
    assert patchs.compter(["http://x/neuve1.jpg"]) == {} and patchs.compter(["http://x/neuve2.jpg"]) == {}
assert _b.getvalue().count("budget du jour atteint") == 1, _b.getvalue()          # une seule ligne par jour
_src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "source", "src_app.html"), encoding="utf-8").read()
assert "'pas sous la vente la moins chère', 'not below the lowest sale'" in _src and "patch read on ${d.patch.lues || 0} of ${d.patch.ventes} sales" in _src
assert "patchs.valeur_ajustee(med_a, rp, n_cp, ventes_a)[0]" in open(os.path.join(os.path.dirname(_src and __file__), "..", "deals.py"), encoding="utf-8").read()
assert "patch_info.update(plancher=pl_, ratio=round(valeur / v0_, 3))" in open(os.path.join(os.path.dirname(__file__), "..", "lockerroom.py"), encoding="utf-8").read()
print("PATCHS plancher OK")
