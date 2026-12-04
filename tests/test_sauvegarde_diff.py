"""4 dec 2026 (Render : 70 % des 5 Go de bande passante du mois le 4 du mois, le zip complet de 1,2 Go partait chaque nuit) :
la sauvegarde complete le dimanche, les autres nuits seulement ce qui a change depuis (avec BASE.txt et SUPPRIMES.txt)."""
import os, sys, tempfile, zipfile, time
from datetime import date, timedelta
os.environ["LOCKERROOM_DONNEES"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import comptes
comptes.DONNEES = os.environ["LOCKERROOM_DONNEES"]
import sauvegarde
racine = tempfile.mkdtemp()
os.makedirs(os.path.join(racine, "photos"))
for i in range(5):
    open(os.path.join(racine, "photos", f"{i}.jpg"), "wb").write(os.urandom(20000))
open(os.path.join(racine, "gros.bin"), "wb").write(os.urandom(400000))
# la garde : la derniere complete reste meme si elle a plus de 7 nuits et n'est pas un dimanche
auj = date(2026, 12, 10)
cles = [sauvegarde.PREFIXE + "2026-12-01.zip"] + [sauvegarde.PREFIXE + (auj - timedelta(days=i)).isoformat() + "_diff.zip" for i in range(9)]
g = sauvegarde.a_garder(cles, auj)
assert sauvegarde.PREFIXE + "2026-12-01.zip" in g and sauvegarde.PREFIXE + "2026-12-01_diff.zip" not in g, g
try:
    import boto3
    from moto import mock_aws
except ImportError:
    print("SAUVEGARDE DIFF OK (sans moto)"); sys.exit(0)
with mock_aws():
    cl = boto3.client("s3", region_name="us-east-1")
    cl.create_bucket(Bucket="slabcoach-test")
    r1 = sauvegarde.envoyer(client=cl, bucket="slabcoach-test", racine=racine)          # pas de complete encore : complete
    assert r1["ok"] and r1["complete"] and not r1["cle"].endswith("_diff.zip"), r1
    time.sleep(1.1)
    open(os.path.join(racine, "photos", "1.jpg"), "wb").write(os.urandom(21000))   # changee
    open(os.path.join(racine, "photos", "neuve.jpg"), "wb").write(os.urandom(5000))  # nouvelle
    os.remove(os.path.join(racine, "photos", "3.jpg"))                              # partie
    r2 = sauvegarde.envoyer(client=cl, bucket="slabcoach-test", racine=racine, complete=False)
    assert r2["ok"] and not r2["complete"] and r2["cle"].endswith("_diff.zip") and r2["base"] == r1["cle"], r2
    assert r2["taille"] < r1["taille"] / 5, (r1["taille"], r2["taille"])
    zf = os.path.join(tempfile.mkdtemp(), "d.zip")
    cl.download_file("slabcoach-test", r2["cle"], zf)
    z = zipfile.ZipFile(zf)
    assert sorted(z.namelist()) == ["BASE.txt", "SUPPRIMES.txt", "photos/1.jpg", "photos/neuve.jpg"], z.namelist()
    assert z.read("BASE.txt").decode().strip() == r1["cle"] and z.read("SUPPRIMES.txt").decode().strip() == "photos/3.jpg"
    # presque tout a change : on refait une complete (pas d'economie)
    open(os.path.join(racine, "gros.bin"), "wb").write(os.urandom(400001))
    r3 = sauvegarde.envoyer(client=cl, bucket="slabcoach-test", racine=racine, complete=False)
    assert r3["ok"] and r3["complete"], r3
print("SAUVEGARDE DIFF OK", r1["taille"], "->", r2["taille"])
