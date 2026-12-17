# -*- coding: utf-8 -*-
"""17 dec 2026 (Mathieu : « une vue custom expres pour notre post qui va avoir lieu chaque semaine ; tu devrais etre capable
d'aller chercher l'info par toi-meme ») : le TOP 5 DE LA SEMAINE, fige une fois par semaine, pour le post Instagram.

Ce que c'est : les 5 premiers de « Rising » et de « Falling » de la page Tendances (joueurs), plus les 5 cartes (un joueur +
une sorte) en hausse et en baisse, tels qu'ils etaient le jour du gel. Le fichier est PUBLIC (/semaine/top5.json) : c'est
exactement ce que le post montre, rien de plus.

Regles (les memes que la page Tendances, regle du 22 nov 2026) :
  - un rang, un nom, un ecart en % et une petite courbe RELATIVE (ramenee de 0 a 100) ; JAMAIS un prix, jamais une annonce ;
  - seulement les 5 premiers : le reste du top 100 reste dans l'app (Pro) ;
  - fige une fois par semaine (le vendredi, UTC) : l'app garde le direct, le public voit la photo de la semaine ;
  - l'interrupteur des signaux de marche (LR_SIGNAUX_MARCHE=0) coupe aussi ce fichier.
Le gel se fait dans la boucle de l'heure (processus des taches de fond) ; la route ne fait que LIRE le fichier."""
import datetime
import json
import os

import comptes

CHEMIN = os.path.join(comptes.DONNEES, "post_semaine.json")
JOUR_GEL = 4                  # vendredi (lundi = 0), en UTC : le post de stats sort le vendredi soir
N = 5                         # le top 5, pas plus
N_MIN = 3                     # une liste de moins de 3 noms n'est pas publiee (elle reste vide)
FORMAT = 1


def cle_semaine(maintenant=None):
    """Le jour du dernier gel prevu (le dernier vendredi, aujourd'hui compris), « AAAA-MM-JJ » en UTC."""
    j = (maintenant or datetime.datetime.utcnow()).date()
    return (j - datetime.timedelta(days=(j.weekday() - JOUR_GEL) % 7)).isoformat()


def _courbe(v):
    """Une courbe relative : des entiers de 0 (son plus bas) a 100 (son plus haut). Aucun niveau, aucun prix ne sort."""
    try:
        v = [float(x) for x in (v or []) if x is not None]
    except (TypeError, ValueError):
        return None
    if len(v) < 5:
        return None
    lo, hi = min(v), max(v)
    if hi - lo <= 0:
        return None
    return [int(round((x - lo) / (hi - lo) * 100)) for x in v]


def _controle(e):
    """Une somme de controle par rang (|pct| + les points de la courbe) : celui qui recopie le fichier peut se verifier."""
    return abs(int(e.get("pct") or 0)) + sum(e.get("courbe") or [])


def _joueurs(liste, haut):
    out = []
    for x in liste or []:
        m = x.get("marche") or {}
        pct = m.get("vs_mediane_pct")
        if not x.get("nom") or x.get("verrou") or pct is None or (pct <= 0 if haut else pct >= 0):
            continue
        dj = m.get("haut_depuis_j" if haut else "bas_depuis_j") or 0
        e = {"rang": len(out) + 1, "nom": x["nom"], "pct": int(round(pct)), "mois": int(round(dj / 30.0)) if dj >= 30 else 0,
             "lettre": x.get("lettre"), "courbe": _courbe(m.get("courbe"))}
        e["controle"] = _controle(e)
        out.append(e)
        if len(out) >= N:
            break
    return out if len(out) >= N_MIN else []


def _cartes(liste, haut):
    out = []
    for x in liste or []:
        pct = x.get("pct")
        if not x.get("nom") or x.get("verrou") or not x.get("net") or pct is None or (pct <= 0 if haut else pct >= 0):
            continue
        e = {"rang": len(out) + 1, "nom": x["nom"], "pct": int(round(pct)), "courbe": _courbe(x.get("serie"))}
        e["controle"] = _controle(e)
        out.append(e)
        if len(out) >= N:
            break
    return out if len(out) >= N_MIN else []


def extraire(r, maintenant=None):
    """De la reponse COMPLETE de la page Tendances (celle d'un Pro, sans verrous) aux 4 listes du post. Liste blanche : rien
    d'autre que rang, nom, pct, mois, lettre et courbe ne sort (aucun des autres champs de la page)."""
    cats = (r or {}).get("cats") or {}
    so = (r or {}).get("sortes") or {}
    m = maintenant or datetime.datetime.utcnow()
    return {"format": FORMAT, "semaine": cle_semaine(m), "fait_le": m.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "joueurs": {"hausses": _joueurs(cats.get("haut"), True), "baisses": _joueurs(cats.get("bas"), False)},
            "cartes": {"hausses": _cartes(so.get("hausses"), True), "baisses": _cartes(so.get("baisses"), False)},
            "note": {"fr": "Écart du marché de chaque joueur par rapport à sa normale de 12 mois, d’après des ventes publiques passées. "
                           "Un signal, pas un conseil. Aucun prix.",
                     "en": "Each player's market level vs. his 12-month normal, from past public sales. A signal, not advice. No prices."}}


def lire():
    try:
        with open(CHEMIN, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) and d.get("format") == FORMAT else None
    except (OSError, ValueError):
        return None


def geler_si_besoin(tendances, maintenant=None, force=False, log=print):
    """Une fois par semaine (et au tout premier passage) : fige le top 5. « tendances » : une fonction sans argument qui rend
    la reponse complete de la page Tendances (appelee seulement quand il faut geler). Rend {"deja"} / {"fait"} / {"attend"}."""
    m = maintenant or datetime.datetime.utcnow()
    cle = cle_semaine(m)
    d = lire()
    if d and d.get("semaine") == cle and not force:
        return {"deja": True, "semaine": cle}
    r = tendances()
    if not (isinstance(r, dict) and r.get("ok")):
        return {"attend": "pas de tendances"}
    x = extraire(r, m)
    if not x["joueurs"]["hausses"] and not x["joueurs"]["baisses"]:
        return {"attend": "listes vides"}        # signaux coupes, ou donnees pas encore la : l'ancien fichier reste
    tmp = CHEMIN + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(x, f, ensure_ascii=False)
    os.replace(tmp, CHEMIN)
    log("Post de la semaine : top 5 fige ({} hausses, {} baisses, semaine du {})".format(
        len(x["joueurs"]["hausses"]), len(x["joueurs"]["baisses"]), cle))
    return {"fait": True, "semaine": cle}
