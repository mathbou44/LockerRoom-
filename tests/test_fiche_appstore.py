"""2 dec 2026 (Mathieu : « pousse tout dans Apple ») : chaque build Codemagic envoie dans la fiche de la nouvelle version les
images (7 en francais, 7 en anglais, 1290 x 2796) et le sous-titre, sans jamais bloquer le build ni creer de langue."""
import os, re, struct
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(R, "mobile", "appstore")
for l in ("fr", "en"):
    ims = sorted(f for f in os.listdir(os.path.join(A, l)) if f.endswith(".png"))
    # 3 dec 2026 : 6,9 po (1290 x 2796) ET 6,3 po (1206 x 2622, « _moyen ») : sinon les vieilles images du format moyen restent
    assert ims == sorted(["0%d.png" % i for i in range(1, 8)] + ["0%d_moyen.png" % i for i in range(1, 8)]), ims
    for f in ims:
        b = open(os.path.join(A, l, f), "rb").read(24)
        attendu = (1206, 2622) if "_moyen" in f else (1290, 2796)
        assert b[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", b[16:24]) == attendu, (l, f)
    st = open(os.path.join(A, l, "subtitle.txt"), encoding="utf-8").read()
    assert 0 < len(st) <= 30 and "A+" not in st, st                # Apple : 30 caracteres ; pas de « A+ a E » (confusion avec le grading)
s = open(os.path.join(A, "envoyer.sh"), encoding="utf-8").read()
assert "exit 0" in s and "--submit_for_review false" in s and "--skip_binary_upload true" in s
assert "get_app_info_localizations" in s                          # seulement les langues qui existent chez Apple
assert "get_live_app_store_version" in s and "support_url" in s and "keywords" in s   # 3 dec : nouvelle version remplie
for l in ("fr", "en"):
    rn = open(os.path.join(A, l, "release_notes.txt"), encoding="utf-8").read().strip()
    assert 0 < len(rn) <= 4000 and "Card Ladder" not in rn
assert "Card Ladder" not in s and "Market Movers" not in s
y = open(os.path.join(R, "codemagic.yaml"), encoding="utf-8").read()
assert 'echo "VERSION_APP=1.0.$NOUVEAU" >> $CM_ENV' in y and 'bash mobile/appstore/envoyer.sh "$VERSION_APP"' in y
assert y.index("Fiche App Store") < y.index("Compiler l'app")
assert re.search(r"includes:\s*\n\s*- 'mobile/\*\*'", y)              # une image changee relance le build
print("OK test_fiche_appstore")
