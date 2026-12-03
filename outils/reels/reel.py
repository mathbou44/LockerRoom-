# Monteur commun des reels SlabCoach (1080x1920, 30 i/s) : voix ElevenLabs x1.25, texte anime au rythme de la voix,
# fond = vraie carte de Mathieu en mouvement (ou fond holo), coupes avec whoosh, boom sur les chiffres, musique generee.
import json, math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy.signal import resample_poly

W, H, FPS, SR = 1080, 1920, 30, 44100
FB, FM = "/tmp/ep1/barlowc700.ttf", "/tmp/ep1/barlowc500.ttf"
F = lambda s, b=True: ImageFont.truetype(FB if b else FM, int(s))
BG = (11, 11, 14); BLANC = (245, 243, 238); GRIS = (160, 157, 170)
HOLO = [(159, 230, 210), (185, 190, 255), (242, 179, 214), (241, 213, 142)]
ROUGE = (255, 92, 92); VERT = (120, 230, 160); BLEU = (110, 170, 255)
U = "/mnt/user-data/uploads/Downloads/"
# images des cartes de Mathieu : (fichier, recadrage en fractions x0, y0, x1, y1)
CARTES = {
    "lemieux_r": ("/tmp/ep1/carte.png", (0, 0, 1, 1)), "lemieux_v": ("/tmp/ep1/dos.png", (0, 0, 1, 1)),
    "bourque_r": (U + "sc_carte_bourque_r.jpg", (0.03, 0.0, 0.97, 1.0)),
    "hasek_r": (U + "sc_carte_hasek_r.jpg", (0.03, 0.0, 0.97, 0.885)),
    "mcdavid_r": (U + "sc_carte_mcdavid_r.jpg", (0.085, 0.0, 0.915, 0.80)),
    "mcdavid_v": (U + "sc_carte_mcdavid_v.jpg", (0.085, 0.0, 0.915, 0.80)),
    "sakic_r": (U + "sc_carte_sakic_r.jpg", (0.235, 0.075, 0.765, 0.83)),
    "sakic_v": (U + "sc_carte_sakic_v.jpg", (0.235, 0.075, 0.765, 0.83)),
    "stlouis_r": (U + "sc_carte_stlouis_r.jpg", (0.02, 0.0, 0.98, 0.97)),
    "stlouis_v": (U + "sc_carte_stlouis_v.jpg", (0.02, 0.0, 0.98, 0.80)),
}
WM = "/tmp/stock/wm/"
CARTES.update({   # photos libres de Wikimedia Commons (credit dans la legende)
    "wm_lemieux": (WM + "mario_lemieux_2001.jpg", (0, 0, 1, 1)),
    "wm_bourque": (WM + "defenseman_ray_bourque_1979.jpg", (0, 0, 1, 1)),
    "wm_mcdavid": (WM + "connor_mcdavid_07042015.jpg", (0, 0, 1, 1)),
    "wm_stlouis": (WM + "martin_st._louis_2011-04-15.jpg", (0, 0, 1, 1)),
    "wm_stlouis07": (WM + "marty_st_louis_2007.jpg", (0, 0, 1, 1)),
})
PX = "/tmp/stock/px/"
for _id in (6468585, 6468587, 6468588, 6468591, 6468608, 6468593, 6468594, 6468595, 6468598, 6468600, 6468602, 6468604, 6468610):
    CARTES[f"px{_id}"] = (PX + f"px_{_id}.jpg", (0, 0, 1, 1))   # photos libres Pexels (hockey), sans credit requis
class Clip:
    """Extrait video libre (Mixkit) lu image par image, recadre en vertical, sombre et teinte comme les autres fonds."""
    def __init__(self, f, debut):
        self.p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-ss", str(debut), "-i", f, "-vf",
            f"scale=-2:{H},crop={W}:{H},fps={FPS},eq=saturation=0.8", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.last = None
    def frame(self):
        b = self.p.stdout.read(W * H * 3)
        if len(b) == W * H * 3: self.last = Image.frombytes("RGB", (W, H), b)
        return self.last if self.last is not None else Image.new("RGB", (W, H), BG)
    def close(self):
        try: self.p.kill()
        except Exception: pass
_clips = {}
def fond_video(k, f, debut, teinte=None, lum=0.42):
    if k not in _clips:
        for c in _clips.values(): c.close()
        _clips.clear(); _clips[k] = Clip(f, debut)
    b = _clips[k].frame()
    if teinte:
        g = b.convert("L"); b = Image.blend(b, Image.merge("RGB", [g.point(lambda v, c=c: v * c / 255) for c in teinte]), 0.5)
    return Image.blend(Image.new("RGB", (W, H), BG), b, lum)
_cache = {}
def carte(nom):
    if nom not in _cache:
        f, (a, b, c, d) = CARTES[nom]; im = Image.open(f).convert("RGB"); w, h = im.size
        _cache[nom] = im.crop((int(a * w), int(b * h), int(c * w), int(d * h)))
    return _cache[nom]

base = Image.new("RGB", (W + 400, H + 400), BG); _d = ImageDraw.Draw(base)
for (cx, cy, r, c) in [(300, 500, 420, HOLO[1]), (1100, 900, 380, HOLO[2]), (500, 1600, 450, HOLO[0]), (1200, 2000, 360, HOLO[3])]:
    _d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=tuple(int(BG[k] + (c[k] - BG[k]) * 0.22) for k in range(3)))
base = base.filter(ImageFilter.GaussianBlur(160))
logo = Image.open("/tmp/ep1/logo_clair.png").convert("RGBA").resize((130, 130), Image.LANCZOS)

def ease(x): x = max(0, min(1, x)); return 1 - (1 - x) ** 3
def mix(a, b, t): return tuple(int(a[k] + (b[k] - a[k]) * t) for k in range(3))
def centre(dr, y, txt, f, col, trait=None, dx=0):
    w = dr.textlength(txt, font=f)
    dr.text(((W - w) / 2 + dx, y), txt, font=f, fill=col, stroke_width=trait if trait is not None else max(3, f.size // 40), stroke_fill=BG)

def fond_holo(t):
    ox = int(200 + 120 * math.sin(t * 0.35)); oy = int(200 + 120 * math.cos(t * 0.27))
    return base.crop((ox, oy, ox + W, oy + H)).copy()

def fond_carte(nom, x, c0, c1, h0, h1, teinte=None, lum=0.36):
    """Cadrage qui glisse sur la carte (c0 -> c1 en fractions, h = hauteur du cadre en fraction de la carte)."""
    src = carte(nom); sw, sh = src.size; x = max(0, min(1, x))
    cx = (c0[0] + (c1[0] - c0[0]) * x) * sw; cy = (c0[1] + (c1[1] - c0[1]) * x) * sh
    h = (h0 + (h1 - h0) * x) * sh; w = h * W / H
    if w > sw: w = sw; h = w * H / W
    x0 = min(max(cx - w / 2, 0), sw - w); y0 = min(max(cy - h / 2, 0), sh - h)
    b = src.crop((int(x0), int(y0), int(x0 + w), int(y0 + h))).resize((W, H), Image.BILINEAR)
    if teinte:
        g = b.convert("L"); b = Image.blend(b, Image.merge("RGB", [g.point(lambda v, c=c: v * c / 255) for c in teinte]), 0.6)
    b = b.filter(ImageFilter.GaussianBlur(2))
    return Image.blend(Image.new("RGB", (W, H), BG), b, lum)

def coller_carte(im, nom, largeur, cx, cy, lum=1.0, angle=0.0):
    src = carte(nom); c = src.resize((int(largeur), int(largeur * src.size[1] / src.size[0])), Image.LANCZOS)
    if c.size[1] > 1250:
        k = 1250 / c.size[1]; c = c.resize((int(c.size[0] * k), 1250), Image.LANCZOS)
    if lum < 1: c = Image.blend(Image.new("RGB", c.size, BG), c, lum)
    m = Image.new("L", c.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, c.size[0] - 1, c.size[1] - 1), 18, fill=255)
    c = c.convert("RGBA"); c.putalpha(m)
    if angle: c = c.rotate(angle, resample=Image.BICUBIC, expand=True)
    om = Image.new("RGBA", (c.size[0] + 120, c.size[1] + 120), (0, 0, 0, 0))
    om.paste((0, 0, 0, 170), (60, 80), c.split()[3]); om = om.filter(ImageFilter.GaussianBlur(28))
    im.paste(om, (int(cx - om.size[0] / 2), int(cy - om.size[1] / 2)), om)
    im.paste(c, (int(cx - c.size[0] / 2), int(cy - c.size[1] / 2)), c)
    return c.size

# ---------- voix : decoupage en phrases par les silences ----------
def morceaux(wav):
    out = subprocess.run(["ffmpeg", "-i", wav, "-af", "silencedetect=noise=-38dB:d=0.12", "-f", "null", "-"], capture_output=True, text=True).stderr
    v = [float(l.split(": ")[1].split()[0]) for l in out.splitlines() if "silence_start:" in l or "silence_end:" in l]
    s, e = v[0::2], v[1::2]; dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", wav], capture_output=True, text=True).stdout)
    ch, prev = [], 0.0
    for a, b in zip(s, e):
        if a - prev > 0.05: ch.append((prev, a))
        prev = b
    if dur - prev > 0.05: ch.append((prev, dur))
    return ch, dur

import re as _re
def _syll(t):
    n = 0
    for w in _re.findall(r"[a-zA-Z']+", t.lower()):
        g = _re.findall(r"[aeiouy]+", w); k = len(g)
        if w.endswith("e") and k > 1 and not w.endswith(("le", "ee")): k -= 1
        n += max(1, k)
    return n

def aligner(ch, textes, forces=None):
    """Chaque scene est coupee en fragments a la ponctuation ; les morceaux de voix (entre deux silences) sont alignes sur
    les fragments par programmation dynamique (duree d'un groupe de morceaux ~ nombre de syllabes x debit). La scene
    commence au debut du morceau qui porte son 1er fragment (ou, au milieu d'un morceau, au prorata des syllabes)."""
    frag, sc_of = [], []
    for k, t in enumerate(textes):
        for p in _re.split(r"(?<=[.?!:,])\s+|\.\.\.\s*", t):
            if p.strip(): frag.append(_syll(p)); sc_of.append(k)
    N, M = len(frag), len(ch)
    rate = (sum(b - a for a, b in ch)) / sum(frag)
    cs = [0]
    for f in frag: cs.append(cs[-1] + f)
    INF = 1e18; best = [[INF] * (M + 1) for _ in range(N + 1)]; prv = [[None] * (M + 1) for _ in range(N + 1)]
    best[0][0] = 0
    for i in range(N + 1):
        for j in range(M + 1):
            if best[i][j] >= INF: continue
            for a in range(1, 5):
                if i + a > N: break
                for b in range(1, 4):
                    if j + b > M: break
                    dur = sum(ch[q][1] - ch[q][0] for q in range(j, j + b))
                    c = best[i][j] + (dur - rate * (cs[i + a] - cs[i])) ** 2 + 0.02 * (a - 1) + 0.05 * (b - 1)
                    if c < best[i + a][j + b]: best[i + a][j + b] = c; prv[i + a][j + b] = (i, j)
    groupes = []; i, j = N, M
    while (i, j) != (0, 0):
        pi, pj = prv[i][j]; groupes.append((pi, i, pj, j)); i, j = pi, pj
    groupes.reverse()
    debut = [None] * len(textes)
    for (fi0, fi1, cj0, cj1) in groupes:
        t0, t1 = ch[cj0][0], ch[cj1 - 1][1]; tot = cs[fi1] - cs[fi0]
        for f in range(fi0, fi1):
            k = sc_of[f]
            if debut[k] is None: debut[k] = t0 + (t1 - t0) * (cs[f] - cs[fi0]) / tot
    if forces:
        for k, v in forces.items(): debut[k] = v
    return debut

# ---------- rendu ----------
def rendre(EP, sortie, apercus=None):
    wav = EP["voix"]; ch, dvoix = morceaux(wav); SC = EP["scenes"]
    _d = json.load(open("/tmp/reels/debuts.json")).get(str(EP["num"]))   # temps exacts des mots (transcription ElevenLabs)
    deb = _d if _d and len(_d) == len(SC) else aligner(ch, [s["dit"] for s in SC], EP.get("forces"))
    deb[0] = 0.0
    lead, tail = 0.2, 0.7
    starts = [d + lead for d in deb]
    ends = [(starts[k + 1] - 0.15) if k + 1 < len(starts) else dvoix + lead for k in range(len(starts))]
    D = dvoix + lead + tail
    info = [{"k": k, "t": round(starts[k], 2), "fin": round(ends[k], 2), "dit": SC[k]["dit"]} for k in range(len(SC))]
    json.dump({"duree": D, "scenes": info, "morceaux": ch}, open(sortie + ".json", "w"), indent=1)
    print("\n".join(f'{x["t"]:6.2f}-{x["fin"]:6.2f}  {x["dit"][:60]}' for x in info))

    def scene_at(t):
        cur = 0
        for k in range(len(SC)):
            if t >= starts[k] - 0.05: cur = k
        return cur

    def frame(i):
        t = i / FPS; k = scene_at(t); s = SC[k]; t0 = starts[k] if k else 0; dt = t - t0
        nd = (starts[k + 1] if k + 1 < len(SC) else D) - t0
        fd = s.get("fond")
        if fd and fd[0] == "carte":
            im = fond_carte(fd[1], dt / max(nd, 0.5), *fd[2:])
        elif fd and fd[0] == "video":
            im = fond_video(k, fd[1], *fd[2:])
        else:
            im = fond_holo(t)
        dr = ImageDraw.Draw(im)
        dr.text((70, 120), EP["serie"], font=F(46), fill=HOLO[1], stroke_width=3, stroke_fill=BG)
        dr.text((70, 172), f"EPISODE {EP['num']}", font=F(38, False), fill=GRIS, stroke_width=3, stroke_fill=BG)
        style = s["style"]; lignes = s.get("lignes", [])
        if style == "hook" and s.get("carte"):
            coller_carte(im, s["carte"], 940 * (1 + 0.05 * t / 3.4), W / 2, H / 2 + 40, lum=1 - 0.65 * ease((t - 0.15) / 0.4))
        if style == "fin":
            if s.get("carte"):
                a = ease(dt / 0.35); sz = coller_carte(im, s["carte"], 540, W / 2, 700 + 60 * (1 - a), angle=-3 * a)
                if s.get("legende"): centre(dr, 700 + sz[1] / 2 + 50, s["legende"], F(42, False), GRIS)
                y0 = 1240
            else:
                y0 = 760
            f = F(130); col = [BLANC, HOLO[3]]
            for j, l in enumerate(lignes):
                ap = t0 + 0.15 * j
                if t < ap: continue
                a = ease((t - ap) / 0.18); centre(dr, y0 + j * 140 + 30 * (1 - a), l, f, mix(BG, col[j % 2], a), trait=0)
            centre(dr, y0 + len(lignes) * 140 + 30, "FOLLOW @SLABCOACH", F(62, False), GRIS, trait=0)
        elif style in ("gros", "rouge", "vert", "date", "or"):
            taille = s.get("taille", {"gros": 420, "rouge": 520, "vert": 520, "date": 170, "or": 300}[style])
            col = {"gros": BLANC, "rouge": ROUGE, "vert": VERT, "date": HOLO[3], "or": HOLO[3]}[style]
            sc = 1 + 0.25 * (1 - ease(dt / 0.25)); f = F(taille * sc)
            while dr.textlength(lignes[0], font=f) > W - 80: f = F(f.size * 0.92)
            y = H / 2 - f.size * 0.75
            centre(dr, y, lignes[0], f, col)
            if s.get("sous") and dt > 0.3:
                a = ease((dt - 0.3) / 0.3); f2 = F(62)
                for j, so in enumerate(s["sous"].split("\n")):
                    while dr.textlength(so, font=f2) > W - 100: f2 = F(f2.size * 0.93)
                    centre(dr, H / 2 + taille * 0.42 + 40 * (1 - a) + j * 80, so, f2, mix(BG, BLANC, a))
        elif style == "morph":     # UPPER -> UPBER : la lettre change sous nos yeux
            mot_a, mot_b, pos = s["morph"]; f = F(260); sc = 1 + 0.2 * (1 - ease(dt / 0.25))
            f = F(260 * sc); y = H / 2 - 200
            p = ease((dt - 0.6) / 0.35)
            mot = mot_a if p < 0.5 else mot_b
            w = dr.textlength(mot, font=f); x = (W - w) / 2
            for j, ch_ in enumerate(mot):
                col = BLANC
                if j == pos: col = mix(BLANC, ROUGE, min(1, p * 2)) if p < 0.5 else mix(ROUGE, HOLO[3], (p - 0.5) * 2)
                dr.text((x, y), ch_, font=f, fill=col, stroke_width=6, stroke_fill=BG); x += dr.textlength(ch_, font=f)
            centre(dr, y + 300, s.get("sous2", "DECK"), F(200 * sc), BLANC)
            if s.get("sous") and dt > 0.9:
                a = ease((dt - 0.9) / 0.3); centre(dr, y + 560, s["sous"], F(62), mix(BG, BLANC, a))
        elif style == "filet":     # le nom vu a travers le filet
            a = ease(dt / 0.5)
            centre(dr, H / 2 - 160, "UPPER DECK", F(200), mix(BG, (215, 215, 222), 0.55 + 0.45 * a))
            for xx in range(-200, W + 200, 70):
                dr.line((xx, 480, xx + 240, 1380), fill=(235, 235, 240), width=5)
                dr.line((xx + 240, 480, xx, 1380), fill=(235, 235, 240), width=5)
            dr.rectangle((60, 460, W - 60, 1400), outline=(220, 70, 70), width=14)
            for j, l in enumerate(lignes):
                centre(dr, 1430 + j * 110, l, F(96), HOLO[3] if j else BLANC)
        elif style == "bords":     # dessin d'une carte a bordure bleue (aucune vraie carte)
            a = ease(dt / 0.4); cw, chh = 560, 780; x0, y0 = (W - cw) / 2, 560
            dr.rounded_rectangle((x0, y0, x0 + cw, y0 + chh), 22, fill=mix(BG, BLEU, a), outline=(255, 255, 255), width=4)
            dr.rounded_rectangle((x0 + 46, y0 + 46, x0 + cw - 46, y0 + chh - 150), 10, fill=(40, 44, 56))
            centre(dr, y0 + chh - 125, "1979-80", F(70), BLANC, trait=0)
            for j, l in enumerate(lignes):
                ap = t0 + nd * j / max(1, len(lignes)) * 0.8
                if t < ap: continue
                b = ease((t - ap) / 0.15); fb = F(130)
                while dr.textlength(l, font=fb) > W - 120: fb = F(fb.size * 0.93)
                centre(dr, 1400 + j * 150 + 30 * (1 - b), l, fb, mix(BG, BLANC if j == 0 else BLEU, b))
        else:
            if style == "carte" and s.get("carte"):
                coller_carte(im, s["carte"], 600, W / 2, 690, lum=1.0, angle=-2.5 * ease(dt / 0.4))
                y0 = 1290; fsz = 120; lh = 135
            else:
                n = len(lignes); fsz = 150; lh = 165; y0 = H / 2 - n * lh / 2 - 40
            f = F(fsz)
            for j, l in enumerate(lignes):
                while dr.textlength(l, font=f) > W - 90: f = F(f.size * 0.93)
            shake = 9 * math.sin(dt * 60) * (1 - ease(dt / 0.4)) if style == "choc" else 0
            dur = max(nd - 0.3, 0.8)
            for j, l in enumerate(lignes):
                ap = t0 + dur * j / len(lignes) * 0.85
                if t < ap - 0.02: continue
                a = ease((t - ap) / 0.15)
                col = BLANC
                if style == "choc": col = HOLO[0]
                if j in s.get("accent", []): col = s.get("accent_col", HOLO[2])
                centre(dr, y0 + j * lh + 30 * (1 - a), l, f, mix(BG, col, a), trait=7, dx=shake)
        im.paste(logo, ((W - 130) // 2, H - 265), logo)
        if dt < 0.17:
            z = 1 + 0.06 * (1 - dt / 0.17); w2, h2 = int(W * z), int(H * z)
            im = im.resize((w2, h2)).crop(((w2 - W) // 2, (h2 - H) // 2, (w2 - W) // 2 + W, (h2 - H) // 2 + H))
        return im

    N = int(D * FPS); tmp = sortie + ".video.mp4"
    if apercus:
        pl = Image.new("RGB", (270 * len(apercus), 480))
        for q, tt in enumerate(apercus): pl.paste(frame(int(tt * FPS)).resize((270, 480)), (q * 270, 0))
        pl.save(sortie + ".apercu.jpg"); return
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for i in range(N): p.stdin.write(frame(i).tobytes())
    p.stdin.close(); p.wait()
    son(EP, wav, starts, D, sortie + ".wav")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", tmp, "-i", sortie + ".wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-af", "highpass=f=35,loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest",
                    "-movflags", "+faststart", sortie + ".tmp.mp4"], check=True)
    os.replace(sortie + ".tmp.mp4", sortie); os.remove(tmp); os.remove(sortie + ".wav")
    print("ok", sortie, round(D, 1))

# ---------- son : voix + musique + effets ----------
def son(EP, wav, starts, D, sortie):
    with wave.open(wav) as w: vsr = w.getframerate(); v = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768
    if vsr != SR: v = resample_poly(v, SR, vsr)
    N = int(D * SR); v = np.pad(v, (int(0.2 * SR), 0)); v = np.pad(v, (0, max(0, N - len(v))))[:N]
    rng = np.random.default_rng(EP["num"]); tt = np.arange(N) / SR
    def env(a, b, att=0.4, rel=0.4): return np.clip((tt - a) / att, 0, 1) * np.clip((b - tt) / rel, 0, 1)
    def pad(freqs, a, b, att=0.6, rel=0.5, trem=0.0):
        x = np.zeros(N)
        for f in freqs:
            for det in (0.997, 1.003):
                for h, amp in ((1, 1), (2, 0.25), (3, 0.08)): x += amp * np.sin(2 * np.pi * f * det * h * tt + rng.random() * 6)
        x /= len(freqs) * 2; x *= env(a, b, att, rel)
        if trem: x *= 1 - 0.35 * (0.5 + 0.5 * np.sin(2 * np.pi * trem * tt))
        return x
    def coup(t0, f=50, dec=14, amp=1.0, n=0.25):
        s = int(t0 * SR); m = int(n * SR); t = np.arange(m) / SR; y = np.zeros(N)
        if s >= N: return y
        seg = np.sin(2 * np.pi * (f + 40 * np.exp(-t * 30)) * t) * np.exp(-t * dec) * amp; y[s:s + m] = seg[:N - s]; return y
    M = EP.get("musique", {}); S = starts + [D]
    t1 = S[1]; tm = S[M.get("montee", len(starts) - 3)]; tp = S[M.get("punch", len(starts) - 2)]; tf = S[len(starts) - 1]
    mus = 0.9 * pad([55, 82.4], 0, t1 + 0.3, 0.3, 0.6)
    for k in np.arange(0.25, t1, 0.5): mus += coup(k, 1800, 90, 0.08, 0.03)
    accord = M.get("accord", [110, 130.8, 164.8])
    mus += pad(accord, t1 - 0.2, tm - 0.3, 0.8, 0.3, trem=0.6)
    for (a, b) in M.get("coeur", []):
        for k in np.arange(S[a] + 0.4, S[b] - 0.5, 0.86): mus += coup(k, 48, 16, 0.9) + coup(k + 0.24, 44, 18, 0.6)
    for k in np.arange(t1 + 0.3, tm - 0.3, 0.5): mus += coup(k, 70, 22, 0.3, 0.12)
    seg = (tt >= tm) & (tt < tp); x = np.clip((tt - tm) / max(tp - tm, 0.1), 0, 1)
    mus += np.sin(2 * np.pi * np.cumsum(110 * 2 ** (2 * x)) / SR) * seg * x ** 1.5 * 0.6
    bruit = rng.standard_normal(N); lp = np.zeros(N); a_ = 0.0
    for i in np.where(seg)[0]: a_ += (0.02 + 0.3 * x[i] ** 2) * (bruit[i] - a_); lp[i] = a_
    mus += lp * seg * x ** 2 * 1.2
    mus += 1.2 * pad([110, 138.6, 164.8, 220, 277.2, 329.6], tp - 0.05, D, 0.25, 1.2)
    mus += coup(tp, 45, 5, 1.6, 0.9)
    e = np.convolve(np.abs(v), np.ones(int(0.08 * SR)) / int(0.08 * SR), mode="same"); e /= max(e.max(), 1e-6)
    mus = mus / np.abs(mus).max() * 0.15 * (1 - 0.55 * np.clip(e * 3, 0, 1))
    def whoosh(n=int(0.35 * SR)):
        x = rng.standard_normal(n); t = np.linspace(0, 1, n); y = np.zeros(n); a = 0
        for i in range(n): a += (0.02 + 0.25 * np.sin(np.pi * t[i]) ** 2) * (x[i] - a); y[i] = a
        return y / np.abs(y).max() * 0.13 * np.sin(np.pi * t) ** 1.5
    W1 = whoosh(); out = v * 0.9 + mus
    for st in starts[1:]:
        s = int((st - 0.31) * SR); out[s:s + len(W1)] += W1[:N - s]
    for k in EP.get("booms", []): out += coup(starts[k], 55, 5.5, 0.45, 0.7)
    out = np.nan_to_num(out); out = out / max(1, np.abs(out).max() / 0.95)
    with wave.open(sortie, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out * 32767).astype(np.int16).tobytes())

if __name__ == "__main__":
    import importlib.util
    spec = importlib.util.spec_from_file_location("eps", "/tmp/reels/eps.py"); eps = importlib.util.module_from_spec(spec); spec.loader.exec_module(eps)
    n = int(sys.argv[1]); EP = eps.EPS[n]
    if len(sys.argv) > 2 and sys.argv[2] == "apercu":
        rendre(EP, f"/tmp/reels/ep{n}.mp4", apercus=[float(x) for x in sys.argv[3].split(",")])
    else:
        rendre(EP, f"/mnt/user-data/outputs/Reel_Ep{n}_{EP['nom']}.mp4")
