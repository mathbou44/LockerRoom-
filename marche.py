"""
LOCKERROOM - fiche joueur, alertes, « vaut-il la peine d'ouvrir ? », tendances, collection, calendrier (26 oct 2026).

Mathieu : « tous » (les 7 idees proposees) :
  1. fiche joueur : portrait, courbe de ses ventes, ses cartes dans chaque produit, tendance ;
  2. alertes : suivre un joueur / une carte, etre prevenu quand une annonce passe sous son prix cible ;
  3. vaut-il la peine d'ouvrir : valeur revendable d'une boite vs son prix de vente ;
  4. tendances de la semaine : les recrues qui montent et qui baissent (ventes reelles) ;
  5. collection : la valeur de l'inventaire chaque jour, gain ou perte ;
  6. petites courbes de prix (points de ventes datees, dans vendues.memes) ;
  7. calendrier des sorties (catalogue + produits reperes sur eBay).
Rien n'est achete ni vendu automatiquement : une alerte previent, l'utilisateur decide.
"""
import json
import re
import statistics
from datetime import datetime, timedelta

SCHEMA = """
CREATE TABLE IF NOT EXISTS alertes (id INTEGER PRIMARY KEY, q TEXT, prix_max REAL, cree_le TEXT, actif INTEGER DEFAULT 1,
    vus TEXT DEFAULT '[]', verifie_le TEXT);
CREATE TABLE IF NOT EXISTS notifications (id INTEGER PRIMARY KEY, alerte_id INTEGER, item_id TEXT, titre TEXT, total REAL,
    photo TEXT, url TEXT, le TEXT, lu INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS valeur_historique (jour TEXT PRIMARY KEY, valeur REAL, cout REAL, nb INTEGER);
"""


_TEXTE_OK = set()


def _cx(api):
    c = api._db()
    c.executescript(SCHEMA)
    p = getattr(api, "chemin_db", None)
    if p not in _TEXTE_OK:                       # 9 nov 2026 : le detail de chaque notification (colonne ajoutee)
        if "texte" not in {r[1] for r in c.execute("PRAGMA table_info(notifications)")}:
            c.execute("ALTER TABLE notifications ADD COLUMN texte TEXT")
            c.commit()
        _TEXTE_OK.add(p)
    return c


def _dicts(rows):
    return [dict(r) for r in rows]


# -- 1. fiche joueur -------------------------------------------------------------------------------------------
def fiche_joueur(api, nom):
    import cartes_match
    import catalogue
    import valeur_produit
    import valeurs
    import vendues
    nom = re.sub(r"\s+", " ", str(nom or "")).strip()
    if len(nom) < 3:
        return {"ok": False, "erreur": "Nom du joueur ?"}
    n = cartes_match.norm(nom)
    cartes, equipes, rookie = [], {}, None
    for p in catalogue.liste():
        try:
            prod = catalogue.charger(p["id"])
        except Exception:
            continue
        se = {s["nom"]: s for s in prod.get("sous_ensembles") or []}
        taux, cache = prod.get("_taux") or {}, {}
        for c in prod.get("cartes") or []:
            js = [cartes_match.norm(x) for x in str(c.get("joueur") or "").split("/")]
            if n not in js:
                continue
            s = se.get(c.get("sous_ensemble")) or {}
            if s.get("parallele_de"):
                continue
            v, mes = valeurs.valeur_carte(prod, c["sous_ensemble"], c["joueur"], se, taux, cache)
            g = s.get("groupe") or "base"
            cartes.append({"produit": prod["nom"], "produit_id": prod["id"], "carte": c["sous_ensemble"], "numero": c.get("numero"),
                           "groupe": g, "valeur": round(v, 2), "mesuree": mes, "tirage": c.get("tirage") or s.get("tirage"),
                           "par_boite": round(taux.get(c["sous_ensemble"]) or 0, 4)})
            if c.get("equipe"):
                equipes[c["equipe"]] = equipes.get(c["equipe"], 0) + 1
            if g == "recrue" and "young guns" in c["sous_ensemble"].lower() and not rookie:
                rookie = prod
    cartes = [x for x in cartes if x["valeur"] >= 1.0]       # une carte de base a 0,25 $ n'est pas « a chasser »
    cartes.sort(key=lambda x: -x["valeur"])
    q = f"{nom} young guns" if rookie else nom
    try:
        vs = vendues.memes(q, requete=True, n=24)
    except Exception:
        vs = {"ventes": [], "points": [], "nb": 0}
    tend = vs.get("tendance")
    if not tend and rookie:                              # sinon la tendance mesuree avec le produit
        e = ((valeur_produit.de(rookie["id"]).get("sous") or {}).get("Young Guns") or {}).get("joueurs", {}).get(nom) or {}
        tend = e.get("t")
    try:
        deals = [d for d in api._deals_fusion() if n.split()[-1] in cartes_match.norm(d.get("titre") or "").split()][:8]
    except Exception:
        deals = []
    c = _cx(api)
    try:
        al = _dicts(c.execute("SELECT * FROM alertes WHERE actif=1 AND LOWER(q) LIKE ?", (f"%{n.split()[-1]}%",)))
    finally:
        c.close()
    return {"ok": True, "joueur": nom, "connu": valeurs.connu(nom), "demande": valeurs.demande(nom),
            "equipe": max(equipes.items(), key=lambda kv: kv[1])[0] if equipes else None,
            "recrue": rookie["nom"] if rookie else None, "requete": q,
            "cartes": cartes[:16], "ventes": vs.get("ventes") or [], "points": vs.get("points") or [], "mediane": vs.get("mediane"),
            "nb_ventes": vs.get("nb") or 0, "tendance": tend, "deals": deals, "alertes": al}


# -- 2. alertes ------------------------------------------------------------------------------------------------
def alerte_ajouter(api, q, prix_max):
    q = re.sub(r"\s+", " ", str(q or "")).strip()[:100]
    try:
        p = float(prix_max)
    except (TypeError, ValueError):
        return {"ok": False, "erreur": "Prix cible ?"}
    if len(q) < 3 or p <= 0:
        return {"ok": False, "erreur": "Écris la carte et ton prix cible"}
    c = _cx(api)
    try:
        if c.execute("SELECT COUNT(*) FROM alertes WHERE actif=1").fetchone()[0] >= 30:
            return {"ok": False, "erreur": "30 alertes au plus : retires-en une"}
        aid = c.execute("INSERT INTO alertes (q, prix_max, cree_le) VALUES (?,?,?)", (q, round(p, 2), datetime.now().isoformat(timespec="seconds"))).lastrowid
        c.commit()
    finally:
        c.close()
    return {"ok": True, "id": aid}


def alertes_liste(api):
    c = _cx(api)
    try:
        al = _dicts(c.execute("SELECT id, q, prix_max, cree_le, verifie_le FROM alertes WHERE actif=1 ORDER BY id DESC"))
        no = _dicts(c.execute("SELECT * FROM notifications ORDER BY id DESC LIMIT 250"))
    finally:
        c.close()
    no = utiles(no)[:60]
    for n in no:
        n.update(decrire(n))
    return {"ok": True, "alertes": al, "notifications": no, "non_lues": sum(1 for x in no if not x["lu"])}


# 28 nov 2026, 10 h 08 (Mathieu : « trop de notifs, c'est comme pas assez ; on doit avoir juste ce qui est réellement utile ») :
# la cloche ne garde que ce qui sert encore. Un encan : sa notification la plus récente seulement (« dernière chance » remplace
# « place ta mise »), et plus rien quand l'encan est fini. Un joueur : une seule nouvelle par semaine (la plus récente). « Fait
# jaser » : plus montré (rien à faire). Un deal : 2 jours (après, l'annonce est souvent partie). Les ventes et les valeurs : 30 jours.
_PRE_ENCAN = ("fin", "watch-fin", "watch-der", "watch-seuil")
_PRE_JOUEUR = ("feu", "buzz", "iqh", "iqn", "iqm", "iqo", "mb", "av")


def utiles(no, maint=None):
    maint = maint or datetime.now()
    garde, items, joueurs, ach = [], set(), set(), False
    for n in no:                                          # du plus récent au plus ancien
        cle = str(n.get("item_id") or "")
        pre, _, reste = cle.partition(":") if ":" in cle else ("", "", cle)
        try:
            age_h = (maint - datetime.fromisoformat(str(n.get("le") or "")[:19])).total_seconds() / 3600
        except ValueError:
            age_h = 0.0
        if pre == "buzz":
            continue
        if pre in _PRE_ENCAN:
            if reste in items:
                continue
            items.add(reste)
            m = re.search(r"(\d+)\s*min", str(n.get("titre") or ""))
            if age_h > ((int(m.group(1)) + 20) / 60 if m else 24):
                continue
        elif pre in _PRE_JOUEUR:
            j = reste.split(":")[0]
            if j in joueurs or age_h > 24 * 7:
                continue
            joueurs.add(j)
        elif pre in ("deal", "fav"):
            if age_h > 48:
                continue
        elif pre == "ach":
            if ach or age_h > 24 * 7:
                continue
            ach = True
        elif age_h > 24 * (7 if n.get("alerte_id") is not None else 30):
            continue
        garde.append(n)
    return garde


# 9 nov 2026 (Mathieu : « lourd a l'oeil, on ne distingue pas facilement le but de la notif ») : chaque notification
# a une sorte (pastille et mot de l'app), un sujet (la carte, le joueur) et un detail (pourquoi), sans emoji
_SYMB = re.compile(r"^[^\w$+\-−(]+", re.UNICODE)


def decrire(n):
    cle = str(n.get("item_id") or "")
    pre = cle.split(":", 1)[0] if ":" in cle else ""
    t = _SYMB.sub("", str(n.get("titre") or "")).strip()
    tx = str(n.get("texte") or "").strip()
    tot = n.get("total")
    prix = f"{tot:.0f} $" if isinstance(tot, (int, float)) and tot else ""
    def apres(motif):
        m = re.match(motif, t)
        return (t[m.end():].strip(), m) if m else (t, None)
    if n.get("alerte_id") is not None:
        return {"sorte": "prix", "sujet": t, "detail": ("À " + prix + " : sous ton prix cible") if prix else "Sous ton prix cible"}
    if pre == "vendu":
        s, _ = apres(r"Vendue\s*:\s*")
        return {"sorte": "vente", "sujet": s, "detail": tx or ("Vendue " + prix if prix else "Vendue")}
    if pre == "ach":
        return {"sorte": "acheteurs", "sujet": "Des acheteurs regardent tes annonces", "detail": tx or "Envoie-leur une offre en un tap"}
    if pre == "deal":
        s, m = apres(r"Deal\s*(−?\d+\s*%)?\s*:\s*")
        return {"sorte": "deal", "sujet": s, "detail": ((m.group(1) + " sous sa valeur") if m and m.group(1) else "Sous sa valeur") + (" · " + prix if prix else "")}
    if pre == "fav":                                # 28 nov 2026 : « Lane Hutson · Deal · Lane Hutson en deal » -> « Deal · −34 % sous sa valeur »
        m = re.search(r"deal\s*(−?\d+\s*%)", t)
        return {"sorte": "deal", "sujet": tx.split(" · ")[0] if tx else t,
                "detail": ((m.group(1) + " sous sa valeur") if m else "Ton joueur en deal") + (" · " + prix if prix else "")}
    if pre in ("fin", "watch-fin"):
        if pre == "fin":
            s, m = apres(r"Finit dans\s*(\d+)\s*min\s*:\s*")
            return {"sorte": "encan", "sujet": s, "detail": (f"Finit dans {m.group(1)} min" if m else "Finit bientôt") + " : place ta mise"}
        return {"sorte": "encan", "sujet": tx.split(" · ")[0] if tx else "Encan de ta watchlist", "detail": t}
    if pre == "watch-der":
        p = tx.split(" · ")
        m = re.search(r"(\d+)\s*min", t)
        return {"sorte": "encan", "sujet": p[0] if tx else "Encan de ta watchlist",
                "detail": (f"Finit dans {m.group(1)} min : dernière chance" if m else "Dernière chance") + ("".join(" · " + x for x in p[1:]))}
    if pre == "watch-seuil":
        s, _ = apres(r"Mise max dépassée\s*:\s*")
        return {"sorte": "trop_cher", "sujet": s, "detail": "Dépasse ta mise max : plus rentable"}
    if pre == "feu":
        s, _ = apres(r"")
        return {"sorte": "joueur", "sujet": re.sub(r"\s+est en feu$", "", s), "detail": tx or "En feu cette semaine"}
    if pre in ("iqn", "iqm"):                       # 13 nov 2026 : SlabIQ, une nouvelle sur un joueur de tes cartes
        s, _ = apres(r"(Bonne|Mauvaise) nouvelle pour\s*")
        return {"sorte": "iq_bonne" if pre == "iqn" else "iq_mauvaise", "sujet": s, "detail": tx}
    if pre == "iqh":                                # 28 nov 2026 : n'etait pas decrit (« Info »)
        m = re.match(r"SlabIQ de\s+(.+?)\s*:\s*en hausse", t) or re.match(r"(.+?)\s+entre dans le haut", t)
        return {"sorte": "iq_bonne", "sujet": m.group(1) if m else t, "detail": (lambda l: (f"En hausse cette semaine : maintenant {l.group(1)}" if l else tx) if "hausse" in t else tx)(re.search(r"maintenant\s+(\S+)", tx))}
    if pre == "mb":
        m = re.match(r"(.+?)\s*:\s*marché bas", t)
        return {"sorte": "iq_occasion", "sujet": m.group(1) if m else t, "detail": tx or "Marché bas"}
    if pre == "iqo":
        s, _ = apres(r"Bonne occasion\s*:\s*")
        return {"sorte": "iq_occasion", "sujet": s, "detail": tx}
    if pre == "av":                                 # 22 nov 2026 : une carte de ton inventaire, son joueur est a un sommet
        s, _ = apres(r"Temps de vendre\s*:\s*")
        return {"sorte": "a_vendre", "sujet": s, "detail": tx}
    if pre == "valeur":
        m = re.match(r"(.+?)\s+([+−-]\d+\s*%.*)$", t)
        return {"sorte": "valeur", "sujet": m.group(1) if m else t, "detail": (m.group(2) if m else tx) or "Sa valeur a changé"}
    return {"sorte": "info", "sujet": t, "detail": tx}


def alerte_supprimer(api, aid):
    c = _cx(api)
    try:
        c.execute("UPDATE alertes SET actif=0 WHERE id=?", (int(aid),))
        c.commit()
    finally:
        c.close()
    return {"ok": True}


def notifications_lues(api):
    c = _cx(api)
    try:
        c.execute("UPDATE notifications SET lu=1 WHERE lu=0")
        c.commit()
    finally:
        c.close()
    return {"ok": True}


def verifier_alertes(api, rechercher=None):
    """Chaque heure (taches de fond) : les annonces de chaque alerte (prix fixe + encans qui finissent), la MEME carte
    seulement (cartes_match), sous le prix cible -> une notification (une seule fois par annonce)."""
    import cartes_match
    import ebay_compte
    rechercher = rechercher or ebay_compte.rechercher
    c = _cx(api)
    try:
        al = _dicts(c.execute("SELECT * FROM alertes WHERE actif=1"))
    finally:
        c.close()
    nouvelles = 0
    for a in al:
        try:
            res = rechercher(a["q"], categorie="261328", limite=50, fond=True, recentes=True) or []
        except (RuntimeError, OSError):
            break
        _c, memes, _e = cartes_match.filtrer(a["q"], res)
        vus = set(json.loads(a.get("vus") or "[]"))
        c = _cx(api)
        try:
            for x in memes:
                tot = round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2)
                if not tot or tot > a["prix_max"] or str(x.get("item_id")) in vus:
                    continue
                vus.add(str(x.get("item_id")))
                c.execute("INSERT INTO notifications (alerte_id, item_id, titre, total, photo, url, le) VALUES (?,?,?,?,?,?,?)",
                          (a["id"], str(x.get("item_id")), x.get("titre"), tot, x.get("photo"), x.get("url"), datetime.now().isoformat(timespec="seconds")))
                nouvelles += 1
            c.execute("UPDATE alertes SET vus=?, verifie_le=? WHERE id=?", (json.dumps(sorted(vus)[-300:]), datetime.now().isoformat(timespec="seconds"), a["id"]))
            c.commit()
        finally:
            c.close()
        nouv_a = [x for x in memes if str(x.get("item_id")) in vus and str(x.get("item_id")) not in set(json.loads(a.get("vus") or "[]"))]
        if nouv_a and hasattr(api, "_push"):          # 26 oct 2026 - l'iPhone sonne (app App Store, notifications acceptees)
            x = min(nouv_a, key=lambda y: (y.get("prix_cad") or 0) + (y.get("port_cad") or 0))
            tot = round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2)
            try:
                api._push(f"Prix cible : {a['q']} à {tot:.2f} $", (x.get("titre") or "")[:140] + (f" (+{len(nouv_a) - 1})" if len(nouv_a) > 1 else ""),
                          {"lien": "#alertes"})
            except Exception as e:
                print("Push : " + type(e).__name__ + " : " + str(e)[:160], flush=True)      # 25 nov 2026 : jamais repr(e) (une cle au journal)
    return {"ok": True, "alertes": len(al), "nouvelles": nouvelles}


# -- 3. vaut-il la peine d'ouvrir ? -----------------------------------------------------------------------------
OUVRIR_PART_MIN = 50.0       # % de la valeur de la boite qui doit venir de VRAIES ventes pour oser un verdict


def verdict_ouvrir(ev_boite, prix_boite, part_mesuree=None):
    """Valeur revendable attendue d'une boite vs son prix de vente scellee.
    23 nov 2026 (Mathieu, devant « Keep sealed -93 % » sur Ice : « tu veux dire quoi ? ») : la valeur d'Ice et d'Artifacts venait
    a 0 % de vraies ventes (nos valeurs par defaut, bien trop basses : 15 $ de cartes par boite d'Ice) : le badge annoncait plus
    que ce qu'on mesure. Pas de verdict tant que moins de la moitie de la valeur de la boite vient de vraies ventes
    (calcul.prix_catalogue : part_mesuree, en %). part_mesuree None = inconnue (appel direct) : le verdict est rendu."""
    if not ev_boite or not prix_boite:
        return None
    if part_mesuree is not None and part_mesuree < OUVRIR_PART_MIN:
        return None
    r = ev_boite / prix_boite
    return {"ratio": round(r, 2), "pct": round(100 * (r - 1)),
            "verdict": "ouvrir" if r >= 1.05 else "neutre" if r >= 0.85 else "garder",
            "mesure_pct": None if part_mesuree is None else round(part_mesuree)}


# -- 4. tendances ----------------------------------------------------------------------------------------------
def tendances():
    """26 oct 2026 (Mathieu : « plus d'infos dans les tendances de la semaine ») : hausses, baisses et cartes les plus
    vendues, toutes les cartes mesurees des produits du catalogue (pas seulement les recrues), avec la courbe des
    ventes, le nombre de ventes et le prix d'avant / maintenant."""
    import catalogue
    import valeur_produit
    tout, vendues, cartes_j = {}, [], []
    for p in catalogue.liste():
        e = valeur_produit.de(p["id"]).get("sous") or {}
        for sn, s in e.items():
            for j, x in (s.get("joueurs") or {}).items():
                pts = [pt for pt in (x.get("p") or []) if pt and pt[0]][:30]
                base = {"joueur": j, "produit": p["nom"], "produit_id": p["id"], "carte": sn, "n": x.get("n") or 0,
                        "mediane": x.get("m"), "points": pts[::-1], "derniere": pts[0][0] if pts else None,
                        "recrue": bool(re.search(r"young guns|rookie|future watch|\brc\b", sn, re.I))}
                vendues.append(base)
                cartes_j.append({"joueur": j, "carte": sn, "produit_id": p["id"], "recrue": base["recrue"], "points": [pt for pt in (x.get("p") or []) if pt and pt[0]]})
                t = x.get("t")
                if not t or t.get("pct") is None or (t.get("n") or 0) < 4:
                    continue
                k = (j, p["id"])
                if k not in tout or abs(t["pct"]) > abs(tout[k]["pct"]):
                    tout[k] = {**base, "pct": t["pct"], "recent": t["recent"], "avant": t["avant"], "n_t": t["n"]}
    # 26 oct 2026 : la base des ventes (recherches planifiees + toutes celles de l'app) passe en premier
    try:
        import base_ventes
        b = base_ventes.tendances() or {}
    except Exception:
        b = {}
    # 26 oct 2026 (Mathieu : « bcp trop vide ») : une carte trop jeune pour « 30 j vs 60 j » (produit sorti il y a 3
    # semaines) a quand meme une tendance : ses 3 premieres ventes vs ses 3 dernieres (au moins 7 jours d'ecart)
    for p in catalogue.liste():
        e = valeur_produit.de(p["id"]).get("sous") or {}
        for sn, s_ in e.items():
            for j, x in (s_.get("joueurs") or {}).items():
                k = (j, p["id"])
                if k in tout:
                    continue
                pts = sorted((str(d)[:10], float(v)) for d, v in (x.get("p") or []) if d and v)
                if len(pts) < 6 or (datetime.fromisoformat(pts[-1][0]) - datetime.fromisoformat(pts[0][0])).days < 7:
                    continue
                a0 = statistics.median(v for _d, v in pts[:3])
                a1 = statistics.median(v for _d, v in pts[-3:])
                pct = round(100 * (a1 - a0) / a0) if a0 else None
                if pct is None or abs(pct) < 5:
                    continue
                tout[k] = {"joueur": j, "produit": p["nom"], "produit_id": p["id"], "carte": sn, "n": x.get("n") or len(pts),
                           "mediane": x.get("m"), "points": [[d, v] for d, v in pts], "derniere": pts[-1][0],
                           "recrue": bool(re.search(r"young guns|rookie|future watch|\brc\b", sn, re.I)),
                           "pct": pct, "avant": round(a0, 2), "recent": round(a1, 2), "n_t": 6, "periode": "debut"}
    l = list(tout.values())
    fiables = l
    def fusion(a, b2, cle, n=8):
        vus, out = set(), []
        for x in list(a or []) + list(b2 or []):
            k = (x["joueur"], x.get("carte"))
            if k not in vus:
                vus.add(k)
                out.append(x)
        return sorted(out, key=cle)[:n]
    # 27 oct 2026 : population PSA (si activee) : gem, nouvelles gradations 30 j ; la popularite departage par les gradations
    try:
        import psa
        idx = psa._index() if psa.tendances_actives() else {}
    except Exception:
        idx = {}
    pop_n = lambda x: ((x.get("psa") or {}).get("nouvelles_30j") or 0)
    hausses = fusion(b.get("hausses"), [x for x in fiables if x["pct"] > 0], lambda x: -x["pct"])
    baisses = fusion(b.get("baisses"), [x for x in fiables if x["pct"] < 0], lambda x: x["pct"])
    plus = list(b.get("plus_vendues") or sorted(vendues, key=lambda x: -x["n"])[:8])
    records = list(b.get("records") or [])
    if idx:
        for l_ in (hausses, baisses, plus, records):
            psa.enrichir(l_, idx)
        plus.sort(key=lambda x: (-(x.get("n") or 0), -pop_n(x)))
    # 27 oct 2026 : l'Indice SlabCoach (indice.py) : chaque carte affichee, et le marche avec TOUTES les cartes mesurees
    import indice
    for l_ in (hausses, baisses, plus, records):
        for x in l_:
            x["indice"] = indice.carte(x)
    vus, toutes = set(), []
    for x in list(b.get("hausses") or []) + list(b.get("baisses") or []) + l:
        k = (x.get("joueur"), x.get("carte"))
        if k not in vus:
            vus.add(k)
            toutes.append(x)
    ind = indice.marche(toutes, psa.stats_toutes() if idx else None)
    # 2 nov 2026 (Mathieu : « devrait juste etre le joueur ; se baser sur des techniques prouvees ») : la tendance PAR
    # JOUEUR (ventes repetees, medianes, shrinkage, test de Mann-Whitney : tendance_stats). La base des ventes d'abord.
    import tendance_stats
    try:                                                 # 3 nov 2026 : TOUTES nos ventes (veterans et legendes compris)
        # 5 nov 2026 : tout l'historique (les indices de ventes repetees : 1 an) ; la tendance de 14 jours garde ses 42 jours
        toutes_long = base_ventes.cartes_toutes(jours=400, n_min=3)
    except Exception as e:
        print("Tendances (toutes les ventes) : " + repr(e), flush=True)
        toutes_long = []
    d42 = (datetime.now() - timedelta(days=42)).strftime("%Y-%m-%d")
    toutes_q = []
    for x in toutes_long:
        p42 = [pt for pt in x.get("points") or [] if str(pt[0])[:10] >= d42]
        if len(p42) >= 4:
            toutes_q.append({**x, "points": p42})
    vus_c, cj = set(), []
    for x in list(b.get("cartes") or []) + cartes_j + toutes_q:
        k = (str(x.get("joueur") or "").lower(), x.get("produit_id"), re.sub(r"[^a-z0-9]", "", str(x.get("carte") or "").lower()))
        if k not in vus_c:
            vus_c.add(k)
            cj.append(x)
    joueurs = tendance_stats.listes(cj)
    # 5 nov 2026 (Mathieu : « comment Card Ladder calcule le trending ; ameliorer notre algo ») : les indices de ventes
    # repetees (indices.py) : le hobby, ses segments, chaque joueur ; gardes pour faire vieillir les valeurs des cartes
    ind_rs = None
    try:
        import indices
        vus_l, cl = set(), []
        for x in toutes_long + cartes_j + list(b.get("cartes") or []):
            k = (str(x.get("joueur") or "").lower(), x.get("produit_id"), re.sub(r"[^a-z0-9]", "", str(x.get("carte") or "").lower()))
            if k not in vus_l:
                vus_l.add(k)
                cl.append(x)
        ind_rs = indices.calculer(cl)
        indices.garder(ind_rs)
        for l_ in joueurs.values():
            for x in l_:
                i_ = ind_rs["joueurs"].get(str(x.get("joueur") or "").lower())
                if i_ and i_.get("confiance") != "faible":
                    x["indice_rs"] = {"v4": i_["v4"], "v13": i_["v13"], "v52": i_["v52"], "n_paires": i_["n_paires"]}
    except Exception as e:
        print("Indices : " + repr(e), flush=True)
    ind_court = None
    if ind_rs:
        ind_court = {"hobby": {k: {**{x: v[x] for x in ("v4", "v13", "v52", "n_paires", "n_cartes", "fin")}, "points": v["points"][-53:]} if v else None
                               for k, v in (ind_rs.get("hobby") or {}).items()},
                     "segments": ind_rs.get("segments") or [], "methode": ind_rs.get("methode")}
    return {"ok": True, "hausses": hausses, "baisses": baisses, "plus_vendues": plus, "records": records, "indice": ind, "joueurs": joueurs,
            "indices": ind_court,
            "nb_cartes": max(len(vendues), b.get("nb_cartes") or 0), "nb_ventes": max(sum(x["n"] for x in vendues), b.get("nb_ventes") or 0),
            "maj": max((valeur_produit.de(p["id"]).get("maj") or "" for p in catalogue.liste()), default=None)}


# -- 5. collection ---------------------------------------------------------------------------------------------
_NOTE_COLL = {}


def noter_collection(api, valeur, cout, nb):
    # 28 oct 2026 (vitesse) : une ecriture sur le disque a chaque ouverture de l'accueil -> au plus toutes les 30 min, ou si ca change
    import time as _t
    cle, v = getattr(api, "chemin_db", None) or "x", (round(valeur or 0, 2), round(cout or 0, 2), int(nb or 0), datetime.now().strftime("%Y-%m-%d"))
    avant = _NOTE_COLL.get(cle)
    if avant and avant[1] == v and _t.time() - avant[0] < 1800:
        return
    _NOTE_COLL[cle] = (_t.time(), v)
    c = _cx(api)
    try:
        c.execute("INSERT OR REPLACE INTO valeur_historique VALUES (?,?,?,?)", (datetime.now().strftime("%Y-%m-%d"), round(valeur or 0, 2),
                                                                                round(cout or 0, 2), int(nb or 0)))
        c.commit()
    finally:
        c.close()


def collection(api):
    c = _cx(api)
    try:
        h = _dicts(c.execute("SELECT * FROM valeur_historique ORDER BY jour DESC LIMIT 120"))
    finally:
        c.close()
    h.reverse()
    der = h[-1] if h else None
    d30 = next((x for x in h if x["jour"] >= (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")), None)
    return {"ok": True, "historique": h, "valeur": der["valeur"] if der else None, "cout": der["cout"] if der else None,
            "gain": round(der["valeur"] - der["cout"], 2) if der and der["cout"] else None,
            "var_30j": round(der["valeur"] - d30["valeur"], 2) if der and d30 else None}


# -- 7. calendrier -----------------------------------------------------------------------------------------------
def calendrier():
    import catalogue
    import nouveaux_produits
    mois = {}
    for p in catalogue.liste():
        m = str(p.get("sortie") or "")[:7] or "?"
        mois.setdefault(m, []).append({"nom": p["nom"], "id": p["id"], "statut": "catalogue"})
    for x in nouveaux_produits.liste():
        m = str(x.get("vu_le") or "")[:7] or "?"
        mois.setdefault(m, []).append({"nom": x["nom"], "statut": "repere" if x.get("nb_annonces") else "demande",
                                       "prix_boite": x.get("prix_boite"), "demandes": x.get("demandes")})
    return {"ok": True, "mois": [{"mois": k, "produits": v} for k, v in sorted(mois.items(), reverse=True)]}
