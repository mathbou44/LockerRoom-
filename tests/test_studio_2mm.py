"""14 dec 2026 (Mathieu, 8 photos de ses cartes sur tapis noir : « c'est moi ou les photos ne semblent plus etre corrigees ? »,
puis « le but : la photo a niveau, bien centree, 2 mm max de contour non floute et le reste flou »). La bande nette autour de
la carte passe de 4 mm a 2 mm QUAND le contour est sur (juste dehors : du fond uni) ; sinon les 4 mm du 18 nov restent, pour
ne jamais flouter un bout de carte (un contour lu DANS la carte : reflets d'une holo)."""
import json, os, re, subprocess
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
h = open(os.path.join(RACINE, "source/src_app.html"), encoding="utf-8").read()
py = open(os.path.join(RACINE, "lockerroom.py"), encoding="utf-8").read()
def fn(nom):
    m = re.search(r"\nfunction " + nom + r"\(.*?\n\}\n", h, re.S)
    assert m, nom
    return m.group(0)
js = "const _dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);\n" + fn("contourSur") + """
const w = 675, h = 900, g = new Uint8Array(w * h).fill(12);
const X0 = 100, X1 = 575, Y0 = 150, Y1 = 815;                       // la carte : 475 px de large (1 mm = 7,5 px), a damier
for (let y = Y0; y < Y1; y++) for (let x = X0; x < X1; x++) g[y * w + x] = ((x >> 4) + (y >> 4)) % 2 ? 225 : 60;
const G = {w, h, g}, quad = (d) => [[X0 + d, Y0 + d], [X1 - d, Y0 + d], [X1 - d, Y1 - d], [X0 + d, Y1 - d]];
const out = {exact: contourSur(G, quad(0)), dehors1: contourSur(G, quad(-4)), dedans1: contourSur(G, quad(8)), dedans3: contourSur(G, quad(22)), dedans6: contourSur(G, quad(45))};
// un fond a motif (une table en bois, une nappe) : pas sur non plus
const g2 = new Uint8Array(w * h); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) g2[y * w + x] = ((x >> 3) + (y >> 3)) % 2 ? 200 : 40;
for (let y = Y0; y < Y1; y++) for (let x = X0; x < X1; x++) g2[y * w + x] = 128;
out.motif = contourSur({w, h, g: g2}, quad(0));
// une carte qui remplit la photo : les cotes au bord ne sont pas juges, les autres oui
const g3 = new Uint8Array(w * h).fill(12); for (let y = 100; y < 800; y++) for (let x = 2; x < w - 2; x++) g3[y * w + x] = ((x >> 4) + (y >> 4)) % 2 ? 225 : 60;
out.pleine = contourSur({w, h, g: g3}, [[2, 100], [w - 2, 100], [w - 2, 800], [2, 800]]);
out.minuscule = contourSur(G, [[10, 10], [30, 10], [30, 38], [10, 38]]);
console.log(JSON.stringify(out));
"""
r = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30).stdout)
assert r["exact"] is True and r["dehors1"] is True and r["pleine"] is True, r           # un vrai contour sur fond uni : sur
assert r["dedans1"] is False and r["dedans3"] is False and r["dedans6"] is False, r       # un contour DANS la carte : jamais sur
assert r["motif"] is False and r["minuscule"] is False, r
# la marge : 2 mm si le contour est sur, sinon 4 ; jamais une autre valeur ; la version du recadrage monte des deux cotes
ps = re.search(r"\nasync function photoStudio\(.*?\n\}\n", h, re.S).group(0)
assert "const sur = contourSur(G, r.coins);" in ps and "poserFlou(n.img, n.q, {...(opts || {}), mm: sur ? 2 : 4})" in ps
pf = fn("poserFlou")
assert "const mm = (o && o.mm) || 4;" in pf and "mm * cote / 63.5" in pf and "4 * cote / 63.5" not in pf
assert "const STUDIO_V = 4;" in h and re.search(r"^STUDIO_V = 4\b", py, re.M)
a = open(os.path.join(RACINE, "ui/app.html"), encoding="utf-8").read()
assert "contourSur" in a and "STUDIO_V=4" in a.replace(" ", "")
print("OK studio : 2 mm nets autour de la carte quand le contour est sur, 4 sinon")
