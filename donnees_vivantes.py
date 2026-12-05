"""
SLABCOACH - « l'app est vivante » : ce que le serveur a appris, et quand (5 dec 2026).

Mathieu : « quel indicateur, dans ma page admin, me montre que chaque jour + X ventes ont ete analysees, que le test a ete
refait ? Est-ce que ca met notre app a jour automatiquement ? »  Une seule lecture pour le tableau « Donnees » du CEO :
les ventes ajoutees (aujourd'hui, 7 jours, 30 jours, la courbe), les recherches du jour contre leur plafond, le Score
SlabCoach (dernier reapprentissage, accepte ou refuse et pourquoi), le test de prediction de la semaine, les chiffres
publies du site (date, d'ou ils viennent, dernier essai du serveur), la memoire du serveur ; et, en clair, ce qui est BLOQUE.
Des comptes et des dates seulement : aucun prix.
"""
from datetime import datetime, timedelta


def _sur(f, defaut=None):
    try:
        return f()
    except Exception as e:
        return defaut if defaut is not None else {"erreur": repr(e)[:120]}


def _ventes(maintenant=None):
    import base_ventes
    maint = maintenant or datetime.now()
    base_ventes.instantane(maintenant=maint)
    c = base_ventes.compteur(jours=30, maintenant=maint)
    auj = maint.strftime("%Y-%m-%d")
    j7 = (maint - timedelta(days=6)).strftime("%Y-%m-%d")
    datees = base_ventes.par_jour_de_vente(jours=30, maintenant=maint)
    jours = []
    for k in range(29, -1, -1):
        d = (maint - timedelta(days=k)).strftime("%Y-%m-%d")
        x = next((y for y in c if y["jour"] == d), None)
        jours.append({"jour": d, "ajoutees": x["ajoutees"] if x else None, "datees": int(datees.get(d) or 0)})
    return {"total": c[-1]["total"] if c else base_ventes.nombre(),
            "aujourdhui": next((x["ajoutees"] for x in c if x["jour"] == auj), 0),
            "j7": sum(x["ajoutees"] for x in c if x["jour"] >= j7), "j30": sum(x["ajoutees"] for x in c),
            "compte_depuis": c[0]["jour"] if c else auj, "jours_comptes": len(c), "jours": jours,
            "baseball": _sur(lambda: base_ventes.nombre("baseball"), 0)}


def _recherches():
    import vendues
    s = vendues.statut()
    t = s.get("thecardapi") or {}
    return {"faites": s.get("aujourdhui"), "plafond": s.get("plafond"), "source": s.get("source"),
            "tca_faites": t.get("aujourdhui"), "tca_plafond": t.get("plafond"), "tca_pause": bool(t.get("pause"))}


def _score():
    import score_appris
    s = score_appris.statut()
    m = s.get("mesure") or {}
    return {"actif": s.get("actif"), "appris_le": s.get("le"), "ventes": s.get("ventes"), "precision": m.get("precision"),
            "ventes_test": m.get("ventes_test"), "dernier_jour": s.get("dernier_jour"), "dernier_essai": s.get("dernier_essai"),
            "dernier_accepte_le": s.get("dernier_accepte_le"), "bloque_memoire": s.get("bloque_memoire"),
            "tous_les_j": s.get("tous_les_j"), "libre_min_mo": s.get("libre_min_mo"), "essais": s.get("essais")}


def _memoire():
    import admin
    m = admin.memoire()
    libre = None
    if m.get("limite_mo"):
        try:
            import score_appris
            libre = int(score_appris._mo_libres())
        except Exception:
            libre = None
    return {"prise_mo": m.get("reel_mo") or m.get("conteneur_mo"), "limite_mo": m.get("limite_mo"), "libre_mo": libre}


def resume(taches=None, maintenant=None, leger=False):
    """leger : sans compter les ventes (pour les alertes du tableau CEO, lues a chaque ouverture)."""
    maint = maintenant or datetime.now()
    out = {"ok": True, "le": maint.isoformat(timespec="minutes"),
           "ventes": {} if leger else _sur(lambda: _ventes(maint)), "recherches": _sur(_recherches), "score": _sur(_score),
           "site": _sur(lambda: __import__("auto_iq").statut()), "memoire": _sur(_memoire),
           "test_semaine": {"le": (taches or {}).get("slabiq_test")}, "demarre_le": None}
    # -- ce qui est bloque, en clair (la tuile rouge)
    al = []
    sc, si, me = out["score"], out["site"], out["memoire"]
    try:
        acc = sc.get("dernier_accepte_le")
        jours = (maint - datetime.fromisoformat(acc)).days if acc else None
        if sc.get("bloque_memoire") or (jours is not None and jours > 2 * (sc.get("tous_les_j") or 3) + 1):
            al.append({"k": "score", "ton": "rouge", "jours": jours, "raison": (sc.get("dernier_essai") or {}).get("raison")})
    except Exception:
        pass
    try:
        if si.get("actif") and si.get("bloque"):
            al.append({"k": "site", "ton": "rouge" if not si.get("bloque_memoire") else "or", "raison": (si.get("dernier") or {}).get("raison")})
        elif si.get("actif") and not si.get("a_jour"):
            al.append({"k": "site_perime", "ton": "or"})
    except Exception:
        pass
    try:
        if me.get("limite_mo") and me.get("prise_mo") and me["prise_mo"] >= 0.85 * me["limite_mo"]:
            al.append({"k": "memoire", "ton": "rouge", "prise_mo": me["prise_mo"], "limite_mo": me["limite_mo"]})
    except Exception:
        pass
    try:
        v = out["ventes"]
        if v.get("jours_comptes", 0) >= 3 and not v.get("j7"):
            al.append({"k": "collecte", "ton": "rouge"})
    except Exception:
        pass
    out["alertes"] = al
    return out
