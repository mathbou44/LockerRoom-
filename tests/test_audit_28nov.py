"""28 nov 2026 (Mathieu : « fais un tour complet comme un user bidon ; teste tous les parametres ; fluide partout ; l'information
correcte ; le texte ne doit pas depasser des pastilles »). Ce que l'audit complet a trouve et corrige ; ce test empeche le retour."""
import os, re, subprocess, json
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = open(os.path.join(RACINE, "source", "src_app.html"), encoding="utf-8").read()
L = open(os.path.join(RACINE, "lockerroom.py"), encoding="utf-8").read()

# 1. une page qui n'a pas pu charger dit quoi faire (plus de roue sans fin) : Bilan, Mes ventes, envois d'un break, fiche joueur
assert "function rateIci(z, refaire, msg)" in S
assert "if (!b) return rateIci($('#b-corps'), vueBilan);" in S
assert "if (!r) return rateIci(z, () => vueVentes(S.perV));" in S
assert "if (!e) return rateIci($('#k-corps'), rendreEnvois);" in S
assert "rateIci($('#jf-err'), () => vueJoueur(arg), r.erreur);" in S

# 2. a l'ouverture, les lectures fraiches ne redessinent l'ecran qu'UNE fois (avant : 6 dessins, 39 appels) ; le forfait frais
# remplace celui garde sur le telephone (un compte devenu Pro ne voit plus « Passer à Pro »)
assert "function redessinerDoux(ecran0)" in S and "redessinerDoux(ecran0); }).catch(() => {});" in S
assert "if (nom === 'forfait' && typeof chargerForfait === 'function') chargerForfait()" in S
i = S.index("if (!MEMO.has(nom + corps) && GARDES.has(nom))")
assert "route()" not in S[i:i + 1500], "une lecture fraiche ne doit plus appeler route() directement"

# 3. les mois : « Jui » voulait dire juin ET juillet ; en anglais, « fév » / « aoû » / « Tue » (mar -> mardi)
assert "'Juin', 'Juil'" in S and "const MOIS_EN = ['Jan'" in S
assert "<small>${esc(moisLettres(m.mois))}</small></div>" in S and "<small>${esc(moisLettres(m.mois))}</small></button>" in S
assert "nomMois(m.mois).slice(0, 3)" not in S and "moisCourt(m.mois).slice(0, 3)" not in S
assert "tt('Profit des ventes, mois par mois', 'Sales profit, month by month')" in S          # le graphique est avant depenses

# 4. le texte ne depasse plus : notifications vides a l'ordi, « Mes breaks » contre la pastille du haut, le numeriseur, le compte
# « À finir », les noms longs des slabs (petit iPhone), la ligne de detail sans le nom du joueur, Fanatics sur la fiche joueur
assert ".notifs.nx #nt-liste:has(> .nt-vide){columns:auto}" in S
assert "html body .ecran.bk-page > .entete.bk-ent > .pastilles{margin-left:0}" in S
assert ".lot-scan-b .ap-t{display:flex; flex-direction:column" in S
assert "function bandeauAFinir(){" in S        # 14 dec 2026 : « A finir » n'est plus une pastille avec son compte : une ligne dans la liste
assert "function ajusterNomsSlab(racine)" in S and "map(w => w.length)) > 9 ? 'long'" in S
assert "det: sansNomJoueur(titreCourt(x.titre), x.joueur)," in S
assert "<span class=\"lien-fc-q\">" in S and ".ecran.joueur .lien-fc-q" in S
assert "const trop = (document.scrollingElement || document.documentElement).scrollHeight - innerHeight;" in S   # Vendre tient dans l'ecran

# 5. l'information juste : un client ne voit jamais le formulaire des cles eBay ; un canal sans vente n'est pas montre ;
# « 36 en feu » en haut et la liste « En feu » disent la meme chose ; « McDavid », jamais « Mcdavid »
assert "${s.cles_serveur || (s.multi && !(S.forfait || {}).admin) ? '' :" in S
assert ".filter(([, v]) => v.nb || Math.abs(v.revenus || 0) >= 0.5" in S
assert '(("en_feu", "en_feu", 60),' in L
assert 's["joueur"] = re.sub(r"\\bMc([a-z])"' in L

# 6. les fonctions elles-memes (node)
def fonction(nom):
    i = S.index(f"function {nom}(")
    j = S.index("\n}\n", i) + 2
    return S[i:j]
js = fonction("sansNomJoueur") + """
const t = [sansNomJoueur('Series 1 Young Guns Exclusives Macklin Celebrini #201 /100 RC', 'Macklin Celebrini'),
  sansNomJoueur('Series 1 Young Guns ALEXIS LAFRENIÈRE #201 RC', 'Alexis Lafrenière'), sansNomJoueur('Connor Bedard', 'Connor Bedard'),
  sansNomJoueur('Young Guns #201', 'Connor Bedard')];
console.log(JSON.stringify(t));"""
r = subprocess.run(["node", "-e", js], capture_output=True, text=True)
t = json.loads(r.stdout)
assert t == ["Series 1 Young Guns Exclusives #201 /100 RC", "Series 1 Young Guns #201 RC", "Connor Bedard", "Young Guns #201"], t

# 7. le site : en francais, les prix des exemples s'ecrivent « 41 $ », pas « $41 »
A = open(os.path.join(RACINE, "ui", "site_accueil.html"), encoding="utf-8").read()
assert not re.search(r'(?<!<span class="en")>\$[0-9]', A), "un prix « $N » sans sa version francaise"
print("OK audit 28 nov")

# 8. 29 nov 2026 (Mathieu : « 300 ») : le Pro lit 300 photos par mois (pas illimite, pas 800) ; le site et l'app le disent ; le
# plafond du serveur est mensuel (plus de « quelques heures »)
V = open(os.path.join(RACINE, "vision.py"), encoding="utf-8").read()
assert 'QUOTA_PRO = int(os.environ.get("LR_VISION_PRO") or 300)' in V and "en pause pour quelques heures" not in V and "jusqu’au début du mois prochain" in V
for f in ("site_accueil.html", "vitrine.html", "site_tarifs.html"):
    T = open(os.path.join(RACINE, "ui", f), encoding="utf-8").read()
    assert "lectures de photos illimitées" not in T and "300 photos lues par mois" in T, f
assert "Pro : photos illimitées${prix" not in S and "[tt('Photos lues / mois', 'Photo reads / mo')" in S
assert '"photos_pro": vision.QUOTA_PRO' in L
print("OK photos Pro 300")

# 9. 29 nov 2026 : le compte demo (celui d'Apple) a 6 vraies cartes de Mathieu, avec leurs photos, sans donnees EXIF ; un compte
# demo deja cree les recoit a sa prochaine entree (demo_v)
SV = open(os.path.join(RACINE, "server.py"), encoding="utf-8").read()
assert "_DEMO_V = 2" in SV and '"photo": f"/demo_cartes/{ph}.jpg"' in SV and 'comptes.maj(cid, demo_v=_DEMO_V)' in SV
from PIL import Image
for k in range(1, 7):
    f = os.path.join(RACINE, "ui", "demo_cartes", f"{k}.jpg")
    im = Image.open(f)
    assert im.size[0] <= 900 and len(im.getexif()) == 0 and os.path.getsize(f) < 300_000, (k, im.size)
print("OK compte demo")
