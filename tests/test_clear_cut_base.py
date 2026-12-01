"""1er dec 2026 (Mathieu : la McDavid « 2024-25 Upper Deck Extended Series - All-Star #667 Clear Cut » notee A :
« type D, c'est une base Clear Cut de Series 1-2-Extended, ca vaut pas grand-chose »)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bareme_iq as b
assert b.sorte("2024-25 Upper Deck Extended Series - All-Star Connor McDavid #667 Clear Cut") == ("D", "clear_cut_base")
assert b.sorte("2024-25 Upper Deck Series 1 Clear Cut #50 Connor McDavid")[0] == "D"
assert b.sorte("2023-24 Upper Deck Series 2 Clear Cut Nathan MacKinnon #300")[0] == "D"
# ce qui ne change pas
assert b.sorte("2024-25 Upper Deck Young Guns Clear Cut Cutter Gauthier #212")[0] == "A+"        # variante de YG
assert b.sorte("2023-24 Upper Deck Extended Clear Cut Young Guns Connor Bedard #701")[0] == "A+"
assert b.sorte("2024-25 UD Clear Cut Connor McDavid #CC-1")[0] == "A"                              # le produit Clear Cut
assert b.sorte("2024-25 Upper Deck Series 2 Color Blast Connor McDavid")[0] == "A"
assert b.sorte("2024-25 Upper Deck Series 1 Clear Cut Manga Macklin Celebrini")[0] == "A"
print("OK test_clear_cut_base")
