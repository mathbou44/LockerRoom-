"""17 dec 2026 (Mathieu : Stutzle « Young Guns Tribute #T-81 » PSA 10 montree en deal, comparee a 4 ventes de sa Young Guns
#482 de base). Une Tribute ne se compare qu'a une Tribute, et une Young Guns de base jamais a une Tribute."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cartes_match as cm
R = lambda carte, vente: cm.raisons_refus(cm.cible_titre(carte), vente)
TRIB = ("2020-21 Upper Deck Young Guns Tribute Tim Stutzle PSA 10 #T-81", "2020-21 Upper Deck Young Guns Tribute Tim Stutzle PSA 10")
BASE = ("2020 Upper Deck Young Guns Tim Stutzle #482 PSA 10 Rookie RC", "2020-21 Upper Deck Tim Stutzle Young Guns RC PSA 10 Gem Mint")
for t in TRIB:
    for v in BASE:
        assert R(t, v), (t, v)
    assert not R(t, "2020-21 Upper Deck Young Guns Tribute Tim Stutzle #T-81 PSA 10")
assert R("2020-21 Upper Deck Young Guns Tim Stutzle PSA 10 #482", "Tim Stutzle 2020-21 Upper Deck Tribute Young Guns PSA 10")
assert not R("2020-21 Upper Deck Young Guns Tim Stutzle PSA 10 #482", BASE[0])
print("ok")
