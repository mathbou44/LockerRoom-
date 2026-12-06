"""5 dec 2026 (audit du parcours d'un nouvel utilisateur, telephone 390, francais et anglais) :
1. l'inventaire vide d'un compte sans eBay etait un cul-de-sac (une phrase, aucun bouton) : deux boutons (ajouter une carte,
   relier eBay) ;
2. le « retour » du navigateur ou du telephone, « Ton radar » ou le questionnaire du debut ouverts, changeait d'ecran et
   laissait la fenetre par-dessus : elles se ferment (jamais dans la 1re demi-seconde : l'app change parfois d'ecran elle-meme
   juste apres les avoir ouvertes).
Essaye a l'ecran (Chrome, 390 x 844) ; ce test garde les pieces en place dans la source ET dans l'app construite. Aucun reseau."""
import os, re
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ICI, "source", "src_app.html"), encoding="utf-8").read()
app = open(os.path.join(ICI, "ui", "app.html"), encoding="utf-8").read()

# 1. l'ecran vide : deux boutons, dans les deux langues, branches
for t in ("id=\"ach-1re\"", "id=\"ach-eb\"", "'Ajouter une carte', 'Add a card'", "'Relier mon eBay', 'Link my eBay'", ".vide-act{"):
    assert t in src, t
assert re.search(r"\$\('#ach-1re', z\).*feuilleAjout\(\)", src) and re.search(r"\$\('#ach-eb', z\).*location\.hash = '#reglages'", src)
for t in ("ach-1re", "ach-eb", "Add a card", "Link my eBay", "vide-act"):
    assert t in app, "pas dans l'app construite : " + t

# 2. les deux fenetres se ferment au « retour », et se debranchent quand elles se ferment normalement
for nom, drapeau in (("rqRetour", "S.radarQOuvert = false"), ("qRetour", "S.questionOuvert = false")):
    d = re.search(r"const %s = \(\) => \{([^\n]*)\};\n" % nom, src)
    assert d, nom
    corps = d.group(1)
    assert "< 600" in corps and "location.hash ===" in corps and "f.remove()" in corps and drapeau in corps, corps
    assert "addEventListener('hashchange', %s);" % nom in src
    assert src.count("removeEventListener('hashchange', %s)" % nom) >= 2, nom        # au retour ET a la fermeture normale
# 3. (Mathieu, le meme jour : « oui », « fait tout ») quatre fenetres avant de voir l'app -> deux (le questionnaire, « Ton radar »)
# a) « autre appareil » : plus d'ouverture automatique ; une ligne discrete sous « Pour bien partir », qui ouvre la meme fenetre
assert "setTimeout(questionCompteNeuf" not in src, "la fenetre « autre appareil » ne s'ouvre plus toute seule"
d = re.search(r"function ligneAutreAppareil\(\)\{(.*?)\n\}\n", src, re.S)
assert d, "ligneAutreAppareil"
corps = d.group(1)
assert "compte_neuf" in corps and "neufVu()" in corps and "#acc-depart" in corps and "questionCompteNeuf()" in corps
assert "'Ouvre ton compte ici', 'Open your account here'" in corps
assert re.search(r"feuilleDepart\(p\); \};\n\s+ligneAutreAppareil\(\);", src), "la ligne se pose avec « Pour bien partir »"
assert re.search(r"#cn-non'\); if \(n\) n\.onclick = \(\) => \{ try \{ localStorage\.setItem\('lr_neuf_vu', '1'\)", src), "« premier appareil » retire la ligne"
assert ".acc-autre{" in src and ".acc-tete > .acc-autre{" in src            # telephone, et ordi (a droite, sans ecraser la carte)
# b) le guide : voir tests/test_guide_app.py
# 4. le Comptoir : un compte en dollars US qui n'a jamais regle son taux ne part plus avec les taxes du Quebec cochees
assert "const txDepart = !(typeof DEVISE !== 'undefined' && DEVISE === 'USD' && +r.taxes_pct === 14.975);" in src
assert "S.vente = S.vente || {taxes:txDepart," in src
import sys
sys.path.insert(0, ICI)
os.environ.setdefault("LOCKERROOM_DONNEES", __import__("tempfile").mkdtemp())
import lockerroom
assert lockerroom.REGLAGES_DEFAUT["taxes_pct"] == 14.975, "le taux de depart a change : revoir txDepart dans l'app"
for t in ("acc-autre", "Open your account here", "aide-neuf", "txDepart"):
    assert t in app or t == "txDepart", "pas dans l'app construite : " + t
print("OK test_parcours_nouveau")
