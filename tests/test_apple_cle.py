"""29 nov 2026 (Mathieu, TestFlight : « Continuer avec Apple » refusee ; journal Render : « Unable to load PEM file ...
MalformedFraming ») : la cle .p8 de « Se connecter avec Apple » (APPLE_PRIVATE_KEY) se lit dans toutes les formes ou
elle peut etre collee dans Render, comme APNS_KEY. Une cle illisible donne un message qui ne contient jamais la cle.
python tests/test_apple_cle.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization
import auth_tiers as at

k = ec.generate_private_key(ec.SECP256R1()).private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                          serialization.NoEncryption()).decode()
os.environ.update(APPLE_SERVICES_ID="com.slabcoach.web", APPLE_TEAM_ID="EQUIPE", APPLE_KEY_ID="CLE")
corps = "".join(k.splitlines()[1:-1])
for nom, v in [("fichier complet", k), ("une seule ligne", k.replace("\n", " ")), ("\\n ecrits", k.replace("\n", "\\n")),
               ("corps seul", corps), ("sans retours", k.replace("\n", "")), ("entre guillemets", '"' + k + '"')]:
    os.environ["APPLE_PRIVATE_KEY"] = v
    assert len(at._secret_apple().split(".")) == 3, nom
os.environ["APPLE_PRIVATE_KEY"] = "pas une cle " + corps[:40]
try:
    at._secret_apple(); raise AssertionError("une cle illisible doit echouer")
except RuntimeError as e:
    assert "APPLE_PRIVATE_KEY illisible" in str(e) and corps[:20] not in str(e)
print("CLE APPLE OK")
