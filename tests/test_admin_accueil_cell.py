"""16 dec 2026, 9 h 12 (Mathieu, devant l'accueil admin au cell : « un menu deroulant en haut, des tuiles sur lesquelles je peux
meme pas cliquer, une to-do interminable, je scroll pendant des annees, c'est infernal. Des one-pagers, avec des KPI que je peux
cliquer pour voir le data. Ca me prend 15 minutes d'aller chercher les nouveaux abonnes. Pense iOS, pense Apple »), et « faire
un tour de l'app pour bug, mettre a jour ma to-do »."""
import os, sys, tempfile, threading, time, io, contextlib
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ICI)
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
src = open(os.path.join(ICI, "source", "src_app.html"), encoding="utf-8").read()
app = open(os.path.join(ICI, "ui", "app.html"), encoding="utf-8").read()

# 1. l'accueil du cell : 6 chiffres qui s'ouvrent, « A faire » sur une ligne, un raccourci par section, plus de menu deroulant
assert src.count('<div class="ceo-m">') == 1 and "${cmAccueil}" in src
for attr in ('data-va="revenus"', 'data-va="abonnes"', 'data-cm-ab="inscrits"', 'data-cm-ab="conversion"', 'data-va="securite"'):
    assert "cmK('" + attr + "'" in src, attr
assert src.count("${cmK('") == 6, "six chiffres, tous des boutons"
assert "const cmK = (attr, lib, val, sous, ton) => `<button class=\"cm-k\" ${attr}>" in src
assert "['expert', 'demandes', 'quotas', 'donnees', 'obligations', 'outils', 'services', 'preuve', 'croissance'].map(k => `<button class=\"cm-s\" data-va=\"${k}\">" in src
assert "html body .ecran.ceo-e #ceo-nav-m{display:none !important}" in src, "au cell, plus de menu deroulant"
assert ".ceo-m, .ceo-ret{display:none}" in src, "a l'ordi, rien ne change"
# les nouveaux comptes : la liste, d'un toucher (les plus recents d'abord), sans passer par la page Abonnes
assert "const d = await API.admin_abonnes().catch(() => null); b.classList.remove('charge');" in src and "S.abD = d; feuilleListeAbonnes(d, b.dataset.cmAb); });" in src
assert "inscrits: [tt('Inscriptions', 'Sign-ups'), V, 'cree_le']," in src
# chaque section : « ‹ Admin » ramene a l'accueil
assert '<div class="ceo-ret"><button data-va="apercu"><i aria-hidden="true">‹</i> Admin</button><b>${SECTIONS.find(s => s[0] === id)[1]}</b></div>' in src
assert "if (b.dataset.va === 'apercu') cmTodo(false); aller(b.dataset.va);" in src
# « A faire » : sa page, en 3 paquets (Urgent, Bientot, Plus tard replie) ; l'accueil dit combien sont urgents
assert "const cmCat = (o) => { const g = Math.floor(o.p / 1000); return g <= 1 ? 0 : g === 2 ? 1 : 2; };" in src
assert "if (window.innerWidth >= 700) return L.map((o, n) => ligneTodo(o, n)).join('');" in src, "a l'ordi : la liste d'avant (ses pages comptent les lignes)"
assert "data-cm-tard" in src and ".ceo-al:not(.voir-tard) .ceo-al-l.c2{display:none !important}" in src
assert "${cmUrg || todo.length}</em>" in src
# le pourcentage : jamais « 66,7% » en anglais
assert "const pcC = (v) =>" in src and "pcC(conv), tt(" in src and "pcC(a.conversion_pct)" in src
# phase 2 (10 h 50, « Oui ») : au cell, dans une section, chaque carte a titre est UNE ligne qui s'ouvre, avec son chiffre
assert "$$('.ceo-c', sec_).filter(c => c.querySelector(':scope > .ceo-c-t') && !c.closest('.ceo-entw, [hidden]')).forEach((c, i) => {" in src, "pas la fenetre « Ton entreprise »"
assert "c.classList.add('cm-pli'); c.classList.toggle('ouvert', !!S.cmOuv[k]);" in src, "ce qui est ouvert le reste quand la page se redessine"
assert "if (e.target.closest('button, a, input, select, label')) return;" in src, "un bouton dans un titre garde son geste"
assert ".ceo-c.cm-pli:not(.ouvert) > :not(.ceo-c-t){display:none !important}" in src
for v in ('<em class="cm-v vert">${ceoCAD(rv.mrr)}</em>', '<em class="cm-v">${ceoCAD(c.total_mois)}</em>', "tt(`${n} à faire`, `${n} to do`) : tt('à jour', 'up to date')"):
    assert v in src, v
assert ".cm-ok, .cm-v{display:none}" in src and "if (window.innerWidth < 700) {\n    S.cmOuv = S.cmOuv || {};" in src, "a l'ordi : rien"
assert "tt(`${ok.length} vérifications en règle`, `${ok.length} checks passed`)" in src and ".cm-verifs:not(.voir-ok) > .ceo-s.ok{display:none !important}" in src
assert ".ceo-op:not(.ouvert) > p{display:none !important}" in src and ".sv-g{grid-template-columns:repeat(3, minmax(0,1fr)) !important" in src
for k in ("cm-k", "cm-todo", "cm-s", "ceo-ret", "cm-todo-on", "ceo-al-g", "cm-pli", "cm-verifs"):
    assert k in app, k

# 2. la to-do : plus rien de rouge sans raison, ce qui est depasse est coche, ce qui est apparu s'ajoute
import ceo
c = ceo._semer({})
T = {t["id"]: t for t in c["taches"]}
ouv = [t for t in ceo.taches(c) if t["etat"] != "fait"]
assert {"tour_16dec", "clos_16dec", "ajuster_16dec"} <= set(c["semis"])
for i in ("d16_tirage", "d16_cs_budget", "d16_sorties", "d16_c_admin"):
    assert T[i]["etat"] == "a_faire", i
assert T["d16_tirage"]["echeance"] == "2026-12-16" and T["d16_cs_budget"]["echeance"] == "2026-12-21" and T["d16_tirage"]["prio"] == 1
assert all(T[i]["etat"] == "fait" for i in ("c2_matin", "c2_marketing", "l2_c_nouv"))
assert T["g_c_vitesse"]["etat"] == "a_faire", "le Radar a mis 26,8 s ce matin au journal : la vitesse n'est pas finie"
assert T["g_decisions"]["etat"] == "a_faire", "elle porte les petites decisions regroupees le 23 nov : on ne la ferme pas"
# « une to-do interminable » : la liste ne grossit pas (les memes plafonds qu'au menage du 23 nov)
claude = [t for t in ouv if t["titre"].lower().startswith("claude")]
assert len(ouv) <= 26 and len(ouv) - len(claude) <= 18 and len(claude) <= 8, (len(ouv), len(claude))
# les dates de fin novembre (depassees : tout etait « Urgent ») sont retirees ; seules les vraies echeances restent
passees = [t["id"] for t in ouv if t.get("echeance") and t["echeance"] < "2026-12-16"]
assert not passees, passees
assert T["g_sauvegarde"]["prio"] == 1 and T["l_growth"]["prio"] == 1 and T["ap2_small"]["prio"] == 1 and T["g_cell"]["prio"] == 3 and T["g_plan6"]["echeance"] == "2027-01-18"
assert sum(1 for t in ouv if t["prio"] == 1) <= 7, "peu d'urgences, sinon plus rien n'est urgent"
# une seule fois : ce qu'il change ensuite n'est jamais ecrase ; une tache faite n'est pas rouverte
T["g_cell"].update(prio=1, echeance="2026-12-20"); T["d16_tirage"].update(etat="fait")
n = len(c["taches"]); c = ceo._semer(c); T2 = {t["id"]: t for t in c["taches"]}
assert len(c["taches"]) == n and T2["g_cell"]["prio"] == 1 and T2["g_cell"]["echeance"] == "2026-12-20" and T2["d16_tirage"]["etat"] == "fait"
deja = ceo._semer({"semis": [], "taches": [{"id": "g_sauvegarde", "titre": "x", "etat": "fait", "prio": 2, "echeance": "2026-11-26"}]})
assert next(t for t in deja["taches"] if t["id"] == "g_sauvegarde")["prio"] == 2, "une tache deja faite n'est pas touchee"

# 3. les bogues lus au journal du serveur
# a. « Radar : joueur Cale Makar : FileNotFoundError » : deux fils ecrivaient le meme fichier temporaire
import ebay_compte
ch = os.path.join(os.environ["LOCKERROOM_DONNEES"], "essai_ecriture.json")
ebay_compte._chemin_permis = lambda p: None
err = []
def ecrire(k):
    for i in range(150):
        try:
            ebay_compte._ecrire(ch, {"k": k, "i": i, "gros": "x" * 4000})
        except Exception as e:
            err.append(repr(e))
fils = [threading.Thread(target=ecrire, args=(k,)) for k in range(8)]
[f.start() for f in fils]; [f.join() for f in fils]
assert not err, err[:3]
assert ebay_compte._lire(ch).get("gros") == "x" * 4000 and not [f for f in os.listdir(os.path.dirname(ch)) if f.endswith(".tmp")], "aucun fichier temporaire laisse"
# b. « Comparaison des sources : 429 » une quinzaine de fois par heure : un refus arrete la comparaison pour la journee
import vendues, urllib.error
def refuse(q): raise urllib.error.HTTPError("https://x", 429, "Too Many Requests", {}, None)
vendues._COMP_JOUR.update(jour=vendues.jour(), n=0)
s = io.StringIO()
with contextlib.redirect_stdout(s):
    assert vendues.comparer("makar young guns", [], appel=refuse) is None and vendues.comparer("bedard", [], appel=refuse) is None
assert s.getvalue().count("Comparaison des sources") == 1 and "arretee pour aujourd'hui" in s.getvalue(), s.getvalue()
lances = []
vendues._cle = lambda: "cle"; vrai = vendues.threading.Thread
class _T:
    def __init__(self, target=None, **k): lances.append(target)
    def start(self): pass
vendues.threading.Thread = _T
vendues.comparer_lancer("q", []); vendues.threading.Thread = vrai
assert not lances, "plus aucune comparaison aujourd'hui"
# c. « Sorties : 401 » a chaque heure : un site qui nous refuse est redemande une fois par jour, pas 24
import sorties
appels = []
def tele401():
    appels.append(1); raise urllib.error.HTTPError(sorties.URL, 401, "Unauthorized", {}, None)
vrai_t = sorties._telecharger; sorties._telecharger = tele401
with contextlib.redirect_stdout(io.StringIO()):
    r1 = sorties.lister(); r2 = sorties.lister()
    sorties._ECHEC["le"] = time.time() - 3600; r3 = sorties.lister()           # une heure plus tard : toujours pas redemande
    sorties._ECHEC["le"] = time.time() - 25 * 3600; r4 = sorties.lister()      # le lendemain : une nouvelle demande
sorties._telecharger = vrai_t
assert len(appels) == 2 and sorties._ECHEC["refus"] is True and "refuse" in (r1.get("erreur") or ""), (len(appels), r1)
assert sorties.ECHEC_REFUS_S == 24 * 3600 and sorties.ECHEC_S == 15 * 60
print("OK admin au cell : un ecran, des chiffres qui s'ouvrent, une to-do a jour ; 3 bogues du journal corriges")
