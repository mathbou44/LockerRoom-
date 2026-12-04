"""4 dec 2026 - la note donnee sur le site : 5 etoiles, commentaire facultatif ; les vrais comptes seulement ; un commentaire
ne parait sur la page d'accueil qu'une fois approuve par l'admin, sans le nom ; jamais dans l'app iPhone."""
import os, sys, tempfile
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ICI)
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
os.environ["LOCKERROOM_TACHES"] = "0"
import avis_site as V
import avis_app as A

# des notes invalides sont refusees, sans rien ecrire
for mauvais in (0, 6, "abc", None, "", 3.7e400, float("nan"), {"a": 1}, [5]):
    assert V.enregistrer("c1", mauvais)["ok"] is False, mauvais
assert V.enregistrer("", 5)["ok"] is False
assert V.enregistrer("c1", 5, {"a": 1})["ok"] is False
assert V.lire() == {"avis": {}}

# une note par compte, remplacee si la personne la change ; le texte est coupe a 600 caracteres
assert V.enregistrer("c1", 4, "  Super   app  ")["ok"]
assert V.de("c1")["note"] == 4 and V.de("c1")["texte"] == "Super app"
assert V.enregistrer("c1", "5", "x" * 2000)["ok"]
assert V.de("c1")["note"] == 5 and len(V.de("c1")["texte"]) == V.TEXTE_MAX
assert len(V.lire()["avis"]) == 1
assert V.de("inconnu") is None

# les comptes test (admin, demo) ne comptent jamais
V.enregistrer("admin", 5, "Ma propre app, evidemment je la note 5 etoiles !", compte_test=True)
assert V.resume() == {"moyenne": 5.0, "nb": 1}

# moins de 5 vrais comptes : aucune moyenne affichee sur le site
d_vide = {"notes": {}, "avis": []}
assert "slabcoach.com" not in A.html_bandeau(d_vide, comptes=0)
for i, n in enumerate((5, 4, 5, 3)):
    V.enregistrer(f"v{i}", n)
r = V.resume()
assert r["nb"] == 5 and r["moyenne"] == 4.4, r
lg = A.html_bandeau(d_vide, comptes=0)
assert "4,4" in lg and "5 notes sur slabcoach.com" in lg and "App Store" not in lg, lg

# un commentaire n'est JAMAIS montre avant l'approbation de l'admin
long_ = "Le Radar m'a trouve ma carte de recrue au bon prix, vraiment pratique."
V.enregistrer("v0", 5, long_)
V.enregistrer("v1", 4, "<script>alert(1)</script> super facile pour suivre ma collection")
V.enregistrer("v2", 5, "Court")
assert V.bons_avis() == []
adm = V.pour_admin(lambda cid: {"username": "nom-" + cid})
assert adm["a_approuver"] == 4 and adm["items"][0]["nom"].startswith("nom-"), adm   # c1, v0, v1, v2 (pas l'admin)
for cid in ("v0", "v1", "v2", "admin"):
    assert V.afficher(cid, True)["ok"]
assert V.afficher("inconnu", True)["ok"] is False
b = V.bons_avis()
assert sorted(a["id"] for a in b) == ["site-v0", "site-v1"], b      # 4-5 etoiles, 25 caracteres et plus, jamais un compte test
assert all(a["auteur"] == "" for a in b)                              # jamais le nom

# modifier son commentaire le remet « a approuver » ; changer seulement la note garde la decision
V.enregistrer("v0", 4, long_)
assert V.lire()["avis"]["v0"]["visible"] is True
V.enregistrer("v1", 5, "J'ai change d'avis, encore mieux depuis la mise a jour du Radar.")
assert V.lire()["avis"]["v1"]["visible"] is None

# la page d'accueil : avis du site marques « slabcoach.com », sans nom, echappes ; avec ceux de l'App Store
flux = [{"id": str(i), "note": 5, "titre": "Top", "texte": "Enfin une app faite pour les collectionneurs d'ici, bravo.",
         "auteur": "Coll" + str(i), "version": "1", "date": "2026-12-0%d" % i, "pays": "ca"} for i in (1, 2)]
V.afficher("v1", True)
s = A.html_section({"notes": {}, "avis": flux})
assert s.count('class="av-c"') == 8 and "Collectionneur · slabcoach.com" in s and "Coll1 · App Store" in s, s[:400]
assert "<script>" not in s
assert "nom-" not in s and "App Store et de slabcoach.com" in s
assert A.html_section({"notes": {}, "avis": []}, site={"avis": {}}) == ""

# l'ecran : la fenetre du site n'existe que hors de l'app iPhone ; l'app garde la fenetre d'Apple
src = open(os.path.join(ICI, "source", "src_app.html"), encoding="utf-8").read()
i = src.index("function momentPositif(){")
assert "if (!NATIF) { noteSiteMoment(); return; }" in src[i:i + 200]
j = src.index("async function noteSiteMoment(){")
assert "if (NATIF ||" in src[j:j + 200]
L = open(os.path.join(ICI, "lockerroom.py"), encoding="utf-8").read()
assert "def avis_site_envoyer(self, note, texte=\"\", lang=\"fr\")" in L and "def admin_avis_site(self)" in L
print("OK test_avis_site")
