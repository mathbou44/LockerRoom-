# SlabCoach - 4 dec 2026 (Mathieu : « une place ou les gens peuvent noter l'app sur le site web ? Un rappel comme Apple fait
# quand la personne utilise le site, ou la personne a juste a mettre 5 etoiles avec ou sans commentaire et cliquer envoyer »).
#
# La note donnee SUR LE SITE (jamais dans l'app iPhone : Apple exige sa propre fenetre, voir CameraHD.avis).
#   - une note par compte (1 a 5 etoiles), un commentaire facultatif ; la personne peut la changer plus tard ;
#   - les chiffres (moyenne, nombre) comptent les vrais comptes seulement : ni l'admin, ni le compte demo, ni les essais ;
#   - un COMMENTAIRE ne parait sur la page d'accueil qu'une fois approuve par Mathieu (Admin › Avis du site), sans le nom ;
#   - affiche a part des notes de l'App Store (« sur slabcoach.com »), jamais melange a la note d'Apple.
import json
import os
import threading
from datetime import datetime

MIN_NOTES = int(os.environ.get("LR_AVIS_SITE_MIN_NOTES") or 5)     # la moyenne du site s'affiche a partir de 5 notes
TEXTE_MAX = 600
_verrou = threading.Lock()


def _fichier():
    import comptes
    return os.path.join(comptes.DONNEES, "avis_site.json")


def lire():
    try:
        with open(_fichier(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) and isinstance(d.get("avis"), dict) else {"avis": {}}
    except (OSError, ValueError):
        return {"avis": {}}


def _ecrire(d):
    tmp = _fichier() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, _fichier())


def _note(v):
    try:
        n = int(float(str(v).strip()))
    except (TypeError, ValueError, OverflowError):
        return None
    return n if 1 <= n <= 5 and str(v).strip() not in ("", "nan") else None


def _texte(v):
    if v is None:
        return ""
    if not isinstance(v, (str, int, float)):
        return None
    t = " ".join(str(v).split())
    return t[:TEXTE_MAX]


def enregistrer(cid, note, texte="", compte_test=False, lang="fr"):
    """Garde (ou remplace) la note de ce compte. -> {ok, ...}. Un commentaire change redevient « a approuver »."""
    n = _note(note)
    if n is None:
        return {"ok": False, "erreur": "Choisis de 1 à 5 étoiles"}
    t = _texte(texte)
    if t is None:
        return {"ok": False, "erreur": "Commentaire invalide"}
    cid = str(cid or "")
    if not cid:
        return {"ok": False, "erreur": "Connexion requise"}
    with _verrou:
        d = lire()
        vieux = d["avis"].get(cid) or {}
        e = {"note": n, "texte": t, "le": datetime.now().isoformat(timespec="minutes"), "test": bool(compte_test),
             "lang": "en" if lang == "en" else "fr",
             # un commentaire inchange garde sa decision ; nouveau ou modifie : a approuver (None)
             "visible": vieux.get("visible") if (t and t == vieux.get("texte")) else None}
        if vieux.get("le_premier") or vieux.get("le"):
            e["le_premier"] = vieux.get("le_premier") or vieux.get("le")
        d["avis"][cid] = e
        _ecrire(d)
    return {"ok": True, "note": n}


def de(cid):
    e = lire()["avis"].get(str(cid or ""))
    return {"note": e["note"], "texte": e.get("texte") or "", "le": e.get("le")} if e else None


def afficher(cid, visible):
    with _verrou:
        d = lire()
        e = d["avis"].get(str(cid or ""))
        if not e:
            return {"ok": False, "erreur": "Avis introuvable"}
        e["visible"] = bool(visible)
        _ecrire(d)
    return {"ok": True}


def resume(d=None):
    """La moyenne et le nombre de notes des vrais comptes (jamais l'admin, la demo ni un compte d'essai)."""
    d = d if d is not None else lire()
    l = [e["note"] for e in d["avis"].values() if isinstance(e, dict) and not e.get("test") and _note(e.get("note"))]
    return {"moyenne": round(sum(l) / len(l), 1) if l else None, "nb": len(l)}


def bons_avis(d=None):
    """Les commentaires approuves (4 et 5 etoiles, au moins 25 caracteres), au format des avis de l'App Store."""
    d = d if d is not None else lire()
    out = []
    for cid, e in d["avis"].items():
        if not isinstance(e, dict) or e.get("test") or e.get("visible") is not True:
            continue
        if (e.get("note") or 0) >= 4 and len(e.get("texte") or "") >= 25:
            out.append({"id": "site-" + cid, "note": e["note"], "titre": "", "texte": e["texte"], "auteur": "",
                        "date": (e.get("le") or "")[:10], "source": "site"})
    return sorted(out, key=lambda a: a["date"], reverse=True)[:16]


def pour_admin(info=None):
    """Tous les avis, les plus recents d'abord, avec le nom du compte (vu par l'admin seulement)."""
    d = lire()
    l = []
    for cid, e in d["avis"].items():
        if not isinstance(e, dict):
            continue
        nom = ""
        try:
            nom = (info(cid) or {}).get("username") or "" if info else ""
        except Exception:
            pass
        l.append({"compte": cid, "nom": nom, "note": e.get("note"), "texte": e.get("texte") or "", "le": e.get("le"),
                  "visible": e.get("visible"), "test": bool(e.get("test"))})
    l.sort(key=lambda x: x.get("le") or "", reverse=True)
    return {"ok": True, "items": l[:300], **resume(d), "a_approuver": sum(1 for x in l if x["texte"] and x["visible"] is None and not x["test"])}
