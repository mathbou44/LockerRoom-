"""
LOCKERROOM - la base des ventes reelles (26 oct 2026).

Mathieu : « ca manque de contenu (tendances), va chercher l'info au besoin pour nous faire une base de donnees
avec SoldComps ou 130point et Scrapfly ».

  - chaque recherche SoldComps faite par l'app (valeur d'une carte, deals, produits...) est gardee ici, vente par
    vente (titre, prix, date, photo) : ca ne coute rien de plus ;
  - en plus, chaque heure, quelques recherches planifiees (LR_BASE_JOUR par jour, 60 par defaut) sur les cartes
    qui comptent : recrues et vedettes des produits du catalogue, Young Guns, Canvas, autos... chaque carte est
    remise a jour au plus une fois par 5 jours ;
  - les tendances se calculent sur cette base : la MEME carte (cartes_match), 14 derniers jours vs les 28 d'avant.
SoldComps donne deja les ventes eBay avec le vrai prix des offres acceptees (ce que 130point affiche) : pas besoin
de Scrapfly (budget protege). Les taches de fond passent apres les recherches des utilisateurs (vendues : 70 %).
"""
import json
import os
import re
import sqlite3
import statistics
import threading
import time
from datetime import datetime, timedelta

_verrou = threading.Lock()
_ETAT = {"le": 0.0, "en_cours": False}
REFAIRE_J = 5


def par_jour():
    try:
        return max(0, int(os.environ.get("LR_BASE_JOUR") or 60))
    except ValueError:
        return 60


_FAITES = set()


def _cx(sport=None):
    """13 nov 2026 (Mathieu : « on va y aller avec le baseball ») : les ventes d'un autre sport vont dans leur propre base
    (base_ventes_baseball.sqlite) : rien ne se mele aux analyses du hockey (valeurs, deals, SlabIQ, tendances)."""
    import comptes
    ch = os.path.join(comptes.DONNEES, "base_ventes.sqlite" if sport in (None, "", "hockey") else f"base_ventes_{sport}.sqlite")
    deja = ch in _FAITES and os.path.exists(ch)
    c = sqlite3.connect(ch, timeout=30)
    if deja:                    # 4 nov 2026 (vitesse) : les tables une fois par processus
        return c
    c.execute("CREATE TABLE IF NOT EXISTS ventes (q TEXT, cle TEXT, titre TEXT, prix REAL, le TEXT, photo TEXT, url TEXT, "
              "offre INTEGER, vu_le TEXT, PRIMARY KEY (q, cle))")
    c.execute("CREATE INDEX IF NOT EXISTS ventes_le ON ventes (le)")
    # plan : cible = la carte exacte (« 2025-26 ivan demidov young guns »), q = la recherche SoldComps (sans l'annee,
    # comme vendues.memes : les vendeurs l'ecrivent de cent facons) ; le tri par cartes_match remet l'annee
    c.execute("CREATE TABLE IF NOT EXISTS plan (cible TEXT PRIMARY KEY, q TEXT, joueur TEXT, carte TEXT, produit TEXT, produit_id TEXT, "
              "recrue INTEGER, poids REAL, fait_le TEXT, nb INTEGER)")
    c.execute("CREATE INDEX IF NOT EXISTS plan_q ON plan (q)")
    try:                                 # 16 dec 2026 (p224) : une base neuve a l'index (q, le) tout de suite (gratuit sur une
        if not c.execute("SELECT 1 FROM ventes LIMIT 1").fetchone():       # table vide) ; la grosse base : index_joueur_si_besoin
            c.execute("CREATE INDEX IF NOT EXISTS " + INDEX_Q_LE + " ON ventes (q, le)")
    except sqlite3.Error:
        pass
    _FAITES.add(ch)                      # apres les tables (un echec les refait au prochain appel)
    return c


# 16 dec 2026 (p224, Mathieu, la fiche d'un deal Shesterkin Premier Auto Patch /35 : « ca prend 30 secondes avant que les comps
# apparaissent, c'est inacceptable »). Le journal : /api/annonce_detail 31,6 s, dont 23 s dans deals._archives_joueur, la requete
# « les ventes de ce joueur depuis 90 jours ». La cle primaire (q, cle) trouve bien les ventes du joueur, mais la date n'y est
# pas : SQLite devait aller lire CHAQUE vente du joueur, de toute sa vie, eparpillee dans tout le fichier, pour jeter ensuite
# celles de plus de 90 jours. Banc d'essai (2,2 millions de ventes, une vedette de 77 000 ventes dont 17 600 recentes, cache du
# disque vide) : 307 Mo lus du disque -> 63 Mo avec un index (q, le), ou la date se lit dans l'index ; SQLite le choisit de
# lui-meme. L'index pese ~100 Mo et se construit UNE fois, la nuit (pendant sa construction les lectures attendent).
INDEX_Q_LE = "ventes_q_le"
INDEX_HEURES = (5, 6)                    # heure du serveur (UTC) : minuit et 1 h a Montreal, avant le Score (7 h) et le test du site
INDEX_LIBRE_MIN_MO = 1024
_INDEX_VU = {}                           # chemin -> (heure, present)


def index_joueur_present(sport=None):
    """L'index (q, le) existe-t-il ? (regarde au plus une fois aux 10 minutes tant qu'il manque ; pour toujours une fois vu)"""
    import comptes
    ch = os.path.join(comptes.DONNEES, "base_ventes.sqlite" if sport in (None, "", "hockey") else f"base_ventes_{sport}.sqlite")
    e = _INDEX_VU.get(ch)
    if e and (e[1] or time.time() - e[0] < 600):
        return e[1]
    present = False
    try:
        if os.path.exists(ch):
            c = sqlite3.connect(ch, timeout=3)
            try:
                present = bool(c.execute("SELECT 1 FROM sqlite_master WHERE type = 'index' AND name = ?", (INDEX_Q_LE,)).fetchone())
            finally:
                c.close()
    except sqlite3.Error:
        return False
    _INDEX_VU[ch] = (time.time(), present)
    return present


def index_joueur_si_besoin(maintenant=None, force=False, log=print):
    """Appele chaque heure par server.py (le processus des taches). Construit l'index (q, le) de la base du hockey s'il manque :
    seulement la nuit (INDEX_HEURES), avec assez de place sur le disque, et jamais pendant que le Score reapprend.
    -> {"fait": True, "s": ..., "mo": ...}, {"deja": True} ou {"attend": raison}."""
    import comptes
    ch = os.path.join(comptes.DONNEES, "base_ventes.sqlite")
    if not os.path.exists(ch):
        return {"attend": "pas de base"}
    if index_joueur_present():
        return {"deja": True}
    maint = maintenant or datetime.now()
    if not force and maint.hour not in INDEX_HEURES:
        return {"attend": "la nuit"}
    try:
        import shutil
        libre = shutil.disk_usage(os.path.dirname(ch)).free / 2**20
        if libre < max(INDEX_LIBRE_MIN_MO, 0.4 * os.path.getsize(ch) / 2**20):
            log(f"Base des ventes : index (q, le) remis a plus tard, {libre:.0f} Mo libres sur le disque", flush=True)
            return {"attend": "disque"}
    except OSError:
        pass
    try:
        import score_appris
        v = score_appris._verrou_fichier()
        if os.path.exists(v) and time.time() - os.path.getmtime(v) < 2 * 3600:
            return {"attend": "le Score reapprend"}
    except Exception:
        pass
    t0, s0 = time.time(), os.path.getsize(ch)
    c = sqlite3.connect(ch, timeout=60)
    try:
        c.execute("CREATE INDEX IF NOT EXISTS " + INDEX_Q_LE + " ON ventes (q, le)")
        c.commit()
    finally:
        c.close()
    _INDEX_VU.pop(ch, None)
    r = {"fait": True, "s": round(time.time() - t0, 1), "mo": round((os.path.getsize(ch) - s0) / 2**20)}
    log(f"Base des ventes : index (q, le) construit en {r['s']:.0f} s (+{r['mo']} Mo) : les ventes recentes d'un joueur se lisent "
        "sans relire toutes ses vieilles ventes", flush=True)
    return r


def apprendre_codes_si_besoin(jours=365):
    """13 nov 2026 : une fois par jour, le produit de chaque prefixe de code de carte (#BDB- -> black diamond), appris de
    nos ventes (cartes_match.apprendre_codes) -> codes_produits.json."""
    import cartes_match
    p = os.path.join(__import__("comptes").DONNEES, "codes_produits.json")
    try:
        if time.time() - os.path.getmtime(p) < 20 * 3600:
            return None
    except OSError:
        pass
    d0 = (datetime.now() - timedelta(days=jours)).strftime("%Y-%m-%d")
    try:
        c = _cx()
        try:
            titres = [t for (t,) in c.execute("SELECT titre FROM ventes WHERE le >= ? AND titre LIKE '%-%'", (d0,))]
        finally:
            c.close()
    except sqlite3.Error:
        return None
    tab = cartes_match.apprendre_codes(titres)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"le": datetime.now().isoformat(timespec="seconds"), "titres": len(titres), "codes": tab}, f, ensure_ascii=False)
    os.replace(p + ".tmp", p)
    return len(tab)


def ventes_titres(jours=365):
    """12 nov 2026 (types de cartes) : [(joueur, titre, prix, le)] des ventes de `jours` jours ; le joueur vient du plan de la
    recherche, sinon du nom lu dans la recherche."""
    import cartes_match
    d0 = (datetime.now() - timedelta(days=jours)).strftime("%Y-%m-%d")
    try:
        c = _cx()
        try:
            plan = {q: j for q, j in c.execute("SELECT q, joueur FROM plan WHERE joueur IS NOT NULL")}
            rows = c.execute("SELECT q, titre, prix, le FROM ventes WHERE le >= ? AND prix > 0", (d0,)).fetchall()
        finally:
            c.close()
    except sqlite3.Error:
        return []
    noms, out = {}, []
    larges = set(SORTES_Q)
    for q, titre, prix, le in rows:
        if q in larges:                                   # 16 nov 2026 : une recherche large : le joueur de CHAQUE titre
            j = cartes_match.joueur_du_titre(titre or "")
            if j and len(j.split()) >= 2:
                out.append((" ".join(w[:1].upper() + w[1:] for w in j.lower().split()), titre, prix, le))
            continue
        if q not in noms:
            j = plan.get(q) or cartes_match.joueur_du_titre(q or "")
            noms[q] = " ".join(w[:1].upper() + w[1:] for w in j.lower().split()) if j and len(j.split()) >= 2 else None
        if noms[q]:
            out.append((noms[q], titre, prix, le))
    return out


def ventes_par_joueur(jours=90):
    """13 nov 2026 (Mathieu : « les equipes qui ont le plus d'acheteurs, de liquidite ») : le nombre de ventes de nos archives
    par joueur sur `jours` jours (la recherche -> son joueur : le plan, sinon le nom lu dans la recherche). Agrege seulement."""
    import cartes_match
    d0 = (datetime.now() - timedelta(days=jours)).strftime("%Y-%m-%d")
    try:
        c = _cx()
        try:
            plan = {q: j for q, j in c.execute("SELECT q, joueur FROM plan WHERE joueur IS NOT NULL")}
            par_q = c.execute("SELECT q, COUNT(*) FROM ventes WHERE le >= ? GROUP BY q", (d0,)).fetchall()
        finally:
            c.close()
    except sqlite3.Error:
        return {}
    out = {}
    for q, n in par_q:
        j = plan.get(q) or cartes_match.joueur_du_titre(q or "")
        if not j or len(j.split()) < 2:
            continue
        k = " ".join(w[:1].upper() + w[1:] for w in j.lower().split())
        out[k] = out.get(k, 0) + int(n)
    return out


def sport_des_ventes(q, ventes):
    """13 nov 2026 (« bien separer les sports ») : le sport d'une recherche faite par l'app (valeur d'une carte, deals...) :
    la majorite de ses 8 premiers titres (sports.sport_de). Une recherche de baseball va dans la base du baseball, jamais
    dans celle du hockey."""
    import collections
    import sports
    c = collections.Counter(sports.sport_de((v or {}).get("titre") or q) for v in list(ventes)[:8])
    if not c:
        return sports.sport_de(q)
    sp, n = c.most_common(1)[0]
    return sp if n * 2 > sum(c.values()) else sports.DEFAUT


def noter(q, ventes, sport=None):
    """Appele par vendues.rechercher apres chaque vraie recherche : on garde toutes ses ventes (sport : sa propre base)."""
    q = " ".join(str(q or "").lower().split())
    if not q or not ventes:
        return 0
    if sport is None:
        sport = sport_des_ventes(q, ventes)
    import sports
    sport = sports.base_sport(sport)
    maint = datetime.now().isoformat(timespec="seconds")
    lignes = []
    for v in ventes:
        if not v.get("prix") or not v.get("le"):
            continue
        cle = str(v.get("url") or "") or f"{v.get('titre')}|{v.get('le')}|{v.get('prix')}"
        lignes.append((q, cle[:300], str(v.get("titre") or "")[:200], float(v["prix"]), str(v["le"])[:10], v.get("photo"), v.get("url"),
                       1 if v.get("offre") else 0, maint))
    try:
        with _verrou:
            c = _cx(sport)
            try:
                c.executemany("INSERT OR REPLACE INTO ventes VALUES (?,?,?,?,?,?,?,?,?)", lignes)
                c.execute("UPDATE plan SET fait_le=?, nb=? WHERE q=?", (maint, len(lignes), q))
                c.commit()
            finally:
                c.close()
    except sqlite3.Error:
        return 0
    return len(lignes)


# 27 nov 2026, 22 h 38 (Mathieu : « encore plus rapide ») : son scan de 22 h 35 a attendu plus de 10 s ICI (le verrou des
# archives, pris par les taches de fond) apres la reponse de CompSniper. Un geste de l'utilisateur depose ses ventes dans les
# archives en arriere-plan, un fil a la fois (l'ordre est garde) ; la reponse part tout de suite.
_FIL = []


def noter_plus_tard(q, ventes, sport=None):
    if not q or not ventes:
        return 0
    try:
        if not _FIL:
            from concurrent.futures import ThreadPoolExecutor
            _FIL.append(ThreadPoolExecutor(max_workers=1, thread_name_prefix="archives"))
        _FIL[0].submit(_noter_sur, q, list(ventes), sport)
        return len(ventes)
    except RuntimeError:                       # le serveur s'arrete : on ecrit tout de suite
        return noter(q, ventes, sport)


GEN = [0]        # 28 nov 2026 : monte apres chaque ecriture d'un geste de l'utilisateur (vendues.archives : sa memoire repart a neuf)


def _noter_sur(q, ventes, sport):
    try:
        noter(q, ventes, sport)
        GEN[0] += 1
    except Exception as e:
        print("Archives (plus tard) : " + repr(e), flush=True)


# -- le plan : les cartes qui comptent ----------------------------------------------------------------------
_COURT = [(r"\bparallel\b", ""), (r"\s+-\s+", " "), (r"\bset\b", "")]


def _nom_carte(sous):
    t = str(sous or "")
    for a, b in _COURT:
        t = re.sub(a, b, t, flags=re.I)
    return " ".join(t.split())


VEDETTES_SORTES = ("young guns", "auto", "patch", "numbered")
# 16 nov 2026 (Mathieu : « les sortes les plus transigees ») : une recherche LARGE par sorte (tous les joueurs), refaite tous
# les 5 jours : le volume de chaque sorte n'est plus seulement celui des cartes que l'app a deja cherchees. ~3 recherches/jour.
SORTES_Q = ("upper deck kaboom hockey", "upper deck downtown hockey", "upper deck uptown hockey", "upper deck manga hockey",
            "upper deck color blast hockey", "upper deck fluorescence hockey", "young guns canvas", "young guns clear cut",
            "young guns psa 10", "the cup rookie auto patch", "future watch auto", "premier rookie auto patch", "ice premieres",
            "dazzlers hockey", "o-pee-chee platinum rookie auto")


def construire_plan(max_par_produit=None):
    """Pour chaque produit recent du catalogue : ses recrues (sous-ensembles de recrues sans numerotation) et ses
    joueurs les plus demandes (leurs hits). Une ligne = une recherche « saison joueur carte ».
    11 nov 2026 (Mathieu : « on est deja au forfait SoldComps de 50 000 requetes ») : SlabIQ apprend mieux avec plus de
    ventes (mesure : +0,9 point de precision quand on double). Le plan grandit avec le budget du jour (LR_BASE_JOUR) :
    plus de cartes par produit, et les joueurs les plus suivis (Indice) dans toutes leurs sortes de cartes, toutes saisons."""
    import cartes_match
    import catalogue
    import valeurs
    if max_par_produit is None:
        max_par_produit = max(60, min(400, par_jour() * REFAIRE_J // 25))
    dem = (valeurs._charger() or {}).get("joueurs") or {}
    an_min = datetime.now().year - (1 if datetime.now().month >= 6 else 2)
    lignes = {}
    for p in catalogue.liste():
        if int(str(p.get("saison") or "0")[:4] or 0) < an_min:
            continue
        prod = catalogue.charger(p["id"])
        se = {s["nom"]: s for s in prod.get("sous_ensembles") or []}
        vus = []
        for c in prod.get("cartes") or []:
            s = se.get(c.get("sous_ensemble")) or {}
            j = str(c.get("joueur") or "")
            if not j or "/" in j or s.get("parallele_de") or s.get("tirage") == 1:
                continue
            g = s.get("groupe") or "base"
            if g == "base" or (g == "insert" and not c.get("recrue")):
                continue
            recrue = g == "recrue" or bool(c.get("recrue"))
            poids = float(dem.get(j) or 0.6) * (2.0 if recrue else 1.0) * (1.5 if g in ("auto", "auto_memo") else 1.0)
            vus.append((poids, j, s["nom"], recrue))
        vus.sort(key=lambda x: -x[0])
        for poids, j, sous, recrue in vus[:max_par_produit]:
            full = " ".join(f"{p.get('saison')} {j} {_nom_carte(sous)}".lower().split())
            q = " ".join((cartes_match.requete_ebay(cartes_match.cible(full)) or full).lower().split())[:120]
            if full not in lignes:
                lignes[full] = (full, q, j, sous, p["nom"], p["id"], int(recrue), round(poids, 3))
    # les joueurs les plus suivis (actifs et legendes), dans leurs sortes de cartes les plus vendues, toutes saisons
    n_ved = max(0, min(400, (par_jour() * REFAIRE_J - len(lignes)) // len(VEDETTES_SORTES)))
    if n_ved:
        try:
            import indice_joueurs
            ved = [x["nom"] for x in indice_joueurs.top(n_ved, actifs=True)] + [x["nom"] for x in indice_joueurs.top(max(10, n_ved // 6), "legende", actifs=False)]
        except Exception:
            ved = []
        for k, j in enumerate(dict.fromkeys(ved)):
            for so in VEDETTES_SORTES:
                full = f"{j} {so}".lower()
                if full not in lignes:
                    lignes[full] = (full, full[:120], j, so, "", "", 0, round(1.0 - k / (len(ved) + 1), 3))
    for k, q in enumerate(SORTES_Q):
        lignes.setdefault("sorte " + q, ("sorte " + q, q, None, "sorte", "", "", 0, round(1.5 - k / 100, 3)))
    with _verrou:
        c = _cx()
        try:
            for x in lignes.values():
                c.execute("INSERT INTO plan (cible, q, joueur, carte, produit, produit_id, recrue, poids) VALUES (?,?,?,?,?,?,?,?) "
                          "ON CONFLICT(cible) DO UPDATE SET poids=excluded.poids, q=excluded.q", x)
            c.commit()
        finally:
            c.close()
    return len(lignes)


def enrichir(n=None, rechercher=None):
    """Quelques recherches du plan : jamais faites d'abord, puis les plus vieilles, les plus demandees d'abord."""
    import vendues
    rechercher = rechercher or vendues.rechercher
    n = max(1, int(n or max(1, round(par_jour() / 24))))
    limite = (datetime.now() - timedelta(days=REFAIRE_J)).isoformat()
    c = _cx()
    try:
        if not c.execute("SELECT COUNT(*) FROM plan").fetchone()[0]:
            c.close()
            construire_plan()
            c = _cx()
        l = c.execute("SELECT q, MAX(poids) FROM plan WHERE fait_le IS NULL OR fait_le < ? GROUP BY q "
                      "ORDER BY MIN(fait_le IS NOT NULL), MAX(poids) DESC LIMIT ?", (limite, n)).fetchall()
    finally:
        c.close()
    faites = 0
    for q, _p in l:
        r = rechercher(q, fond=True)
        if r.get("erreur") in ("plafond du jour", "inactif", "clé SoldComps refusée", "quota SoldComps atteint"):
            break
        if r.get("cache"):                              # deja en cache (pas d'appel) : on note quand meme
            noter(q, r.get("ventes") or [])
        faites += 1
    return {"ok": True, "faites": faites}


def _plan_trop_petit():
    """Le budget (LR_BASE_JOUR) a grandi : le plan doit couvrir au moins ~5 jours de recherches."""
    try:
        c = _cx()
        try:
            n = c.execute("SELECT COUNT(DISTINCT q) FROM plan").fetchone()[0]
        finally:
            c.close()
        return n < par_jour() * REFAIRE_J * 0.6
    except Exception:
        return False


def enrichir_si_besoin():
    """Chaque heure (boucle du serveur) ; le plan est refait chaque semaine."""
    if par_jour() <= 0 or time.time() - _ETAT["le"] < 3500 or _ETAT["en_cours"]:
        return False
    _ETAT.update(le=time.time(), en_cours=True)

    def tache():
        try:
            import vendues
            if not vendues.actif():
                return
            if (datetime.now().weekday() == 0 and datetime.now().hour < 2) or (time.time() - _ETAT.get("plan_le", 0) > 86400 and _plan_trop_petit()):
                _ETAT["plan_le"] = time.time()
                construire_plan()
            enrichir()
        except Exception as e:
            print("Base des ventes : " + repr(e), flush=True)
        finally:
            _ETAT["en_cours"] = False
    threading.Thread(target=tache, daemon=True, name="base_ventes").start()
    return True


# -- les tendances ------------------------------------------------------------------------------------------
def _med(l):
    import cartes_match
    return cartes_match.mediane_robuste(l)[0] if len(l) >= 4 else round(statistics.median(l), 2)


def tendances(jours=14):
    """Sur la base : pour chaque carte du plan, la meme carte seulement ; 14 derniers jours vs les 28 d'avant."""
    import cartes_match
    auj = datetime.now()
    d1, d2, d7 = ((auj - timedelta(days=x)).strftime("%Y-%m-%d") for x in (jours, jours * 3, 7))
    try:
        c = _cx()
        try:
            plan = c.execute("SELECT q, cible, joueur, carte, produit, produit_id, recrue FROM plan WHERE fait_le IS NOT NULL").fetchall()
            ventes = {}
            for q, titre, prix, le, photo, url in c.execute("SELECT q, titre, prix, le, photo, url FROM ventes WHERE le >= ?", (d2,)):
                ventes.setdefault(q, []).append({"titre": titre, "prix": prix, "le": le, "photo": photo, "url": url})
            nb_total = c.execute("SELECT COUNT(*) FROM ventes").fetchone()[0]
        finally:
            c.close()
    except sqlite3.Error:
        return None
    hausses, baisses, vendues_7, records, cartes = [], [], [], [], []
    for q, full, j, carte, produit, pid, recrue in plan:
        if carte == "sorte":                              # 16 nov 2026 : une recherche large (tous les joueurs) : pas une carte
            continue
        cib = cartes_match.cible(full)
        l = [v for v in ventes.get(q) or [] if not cartes_match.raisons_refus(cib, v["titre"])]
        if not l:
            continue
        l.sort(key=lambda v: v["le"], reverse=True)
        recent = [v["prix"] for v in l if v["le"] >= d1]
        avant = [v["prix"] for v in l if v["le"] < d1]
        sem = [v for v in l if v["le"] >= d7]
        base = {"joueur": j, "carte": carte, "produit": produit, "produit_id": pid, "recrue": bool(recrue), "n": len(l),
                "n_7j": len(sem), "mediane": _med([v["prix"] for v in l[:30]]), "derniere": l[0]["le"],
                "points": [[v["le"], v["prix"]] for v in l[:40]][::-1], "photo": next((v["photo"] for v in l if v.get("photo")), None)}
        # 2 nov 2026 : chaque carte et ses ventes (la tendance PAR JOUEUR, tendance_stats)
        cartes.append({"joueur": j, "carte": carte, "produit_id": pid, "recrue": bool(recrue), "points": [[v["le"], v["prix"]] for v in l[:120]]})
        if len(recent) >= 3 and len(avant) >= 3:
            a, b = _med(avant), _med(recent)
            if a:
                x = {**base, "pct": round(100 * (b - a) / a), "avant": a, "recent": b, "n_t": len(recent) + len(avant)}
                (hausses if x["pct"] >= 5 else baisses if x["pct"] <= -5 else []).append(x)
        if sem:
            vendues_7.append(base)
            top = max(sem, key=lambda v: v["prix"])
            records.append({**base, "prix": top["prix"], "le": top["le"], "titre": top["titre"], "url": top["url"],
                            "photo": top.get("photo") or base["photo"]})
    return {"hausses": sorted(hausses, key=lambda x: -x["pct"])[:8], "baisses": sorted(baisses, key=lambda x: x["pct"])[:8],
            "plus_vendues": sorted(vendues_7, key=lambda x: (-x["n_7j"], -x["n"]))[:8],
            "records": sorted(records, key=lambda x: -x["prix"])[:8],
            "nb_ventes": nb_total, "nb_cartes": len({x["joueur"] + x["carte"] for x in vendues_7 + hausses + baisses}), "cartes": cartes}


def statut():
    try:
        c = _cx()
        try:
            return {"ventes": c.execute("SELECT COUNT(*) FROM ventes").fetchone()[0], "plan": c.execute("SELECT COUNT(*) FROM plan").fetchone()[0],
                    "faites": c.execute("SELECT COUNT(*) FROM plan WHERE fait_le IS NOT NULL").fetchone()[0], "par_jour": par_jour()}
        finally:
            c.close()
    except sqlite3.Error:
        return {}


# -- 3 nov 2026 (Mathieu : « on doit avoir plus de joueurs ; des veterans et des legendes, pas juste des recrues ; une mega
# liste avec toutes nos donnees ») : TOUTES les recherches gardees (le plan, mais aussi chaque recherche des deals, des
# fiches, des encans suivis : veterans et legendes compris), chacune = une carte exacte (ses ventes filtrees par
# cartes_match). Pour tendance_stats : la tendance par joueur, avec son epoque (recrue, veteran, legende).
NOUVELLES_MAX = 15000            # 3 nov 2026 : ventes nouvelles triees par passe (le reste a la passe suivante)


# 25 nov 2026 (tendance_sortes ; Mathieu : « on n'a pas le droit a l'erreur ») : detail=True ajoute a chaque carte sa recherche
# (« q ») et, pour chaque vente gardee, [date, prix, numero de la vente, saison lue dans le titre] : la meme vente rangee sous
# deux recherches n'est alors comptee qu'une fois, et deux saisons ne sont jamais melangees. A_TRIER : le nombre de ventes de la
# fenetre que la derniere passe n'a pas eu le temps de trier (NOUVELLES_MAX) : tant qu'il en reste, la mesure n'est pas complete.
A_TRIER = {"n": 0}

# 26 nov 2026 (Mathieu : « corrige ») : deux regles du tri ont change (cartes_match : le lot ecrit avec « + », la suite d'un set
# « Renewed » / « Achievement »). Le verdict GARDE (table accepte) des ventes que ces regles peuvent toucher est efface UNE fois par
# base (PRAGMA user_version) : la passe suivante les retrie avec la regle d'aujourd'hui. Sans ca, les tendances des joueurs
# garderaient pour toujours les « Young Guns Renewed » a 4 $ rangees avec les vraies Young Guns de Crosby ou McDavid.
# Version 2 (26 nov, 14 h 30 ; Mathieu : « si ce sont de fausses valeurs, il faut les enlever ») : une raw qui espere une note
# (« PSA 10 Contender ») n'est plus le comparable d'une carte gradee (cartes_match.espere_note) : ses verdicts gardes aussi.
TRI_VERSION = 2


def retrier_si_regle_change():
    """-> le nombre de verdicts effaces (0 quand la base est deja a jour)."""
    try:
        with _verrou:
            c = _cx()
            try:
                c.execute("CREATE TABLE IF NOT EXISTS accepte (q TEXT, cle TEXT, ok INTEGER, PRIMARY KEY (q, cle))")
                v0 = c.execute("PRAGMA user_version").fetchone()[0]
                if v0 >= TRI_VERSION:
                    return 0
                quoi = []
                if v0 < 1:
                    quoi += ["v.titre LIKE '%renew%'", "v.titre LIKE '%achievement%'", "v.titre LIKE '%YGR%'", "v.titre LIKE '%YGA%'", "v.titre LIKE '% +%'"]
                if v0 < 2:
                    quoi += ["v.titre LIKE '%" + m + "%'" for m in ("contender", "candidate", "worthy", "hopeful", "potential", "possibl", "quality", "ungraded", "not graded",
                                                                     "10?", "10 ?", "9?", "9 ?", "10 ready", "9 ready")]
                n = c.execute("DELETE FROM accepte WHERE ok = 1 AND EXISTS (SELECT 1 FROM ventes v WHERE v.q = accepte.q AND v.cle = accepte.cle "
                              "AND (" + " OR ".join(quoi) + "))").rowcount
                c.execute("PRAGMA user_version = %d" % TRI_VERSION)
                c.commit()
                return n
            finally:
                c.close()
    except sqlite3.Error:
        return 0


def cartes_toutes(jours=42, n_min=4, max_q=12000, detail=False):
    import cartes_match
    import time as _t
    retrier_si_regle_change()
    auj = datetime.now()
    d0 = (auj - timedelta(days=jours)).strftime("%Y-%m-%d")
    # 3 nov 2026 (Mathieu : « 5 min de loading ») : le tri des ventes (cartes_match, ~100 000 titres) refait aux 15 min
    # bloquait le serveur et vidait la memoire de cartes_match (les deals devenaient lents aussi). Le verdict de chaque vente
    # est maintenant GARDE (table accepte) : chaque calcul ne trie que les ventes nouvelles, au plus NOUVELLES_MAX par passe.
    try:
        c = _cx()
        try:
            c.execute("CREATE TABLE IF NOT EXISTS accepte (q TEXT, cle TEXT, ok INTEGER, PRIMARY KEY (q, cle))")
            plan = {q: (cible, j, carte, pid, rec) for cible, q, j, carte, pid, rec in
                    c.execute("SELECT cible, q, joueur, carte, produit_id, recrue FROM plan")}
            par_q = {}
            for q, cle, titre, prix, le, ok in c.execute("SELECT v.q, v.cle, v.titre, v.prix, v.le, a.ok FROM ventes v LEFT JOIN accepte a "
                                                         "ON a.q = v.q AND a.cle = v.cle WHERE v.le >= ?", (d0,)):
                par_q.setdefault(q, []).append((titre, prix, le, cle, ok))
            # detail : quand chaque recherche a ete lue la derniere fois (noter() date chaque vente qu'une lecture ramene)
            lu_le = dict(c.execute("SELECT q, MAX(vu_le) FROM ventes WHERE le >= ? GROUP BY q", (d0,))) if detail else {}
        finally:
            c.close()
    except sqlite3.Error:
        return []
    nouveaux, budget, a_trier = [], [NOUVELLES_MAX], [0]
    an_rec = None
    try:
        import deals
        an_rec = deals.saison_recrues()
    except Exception:
        an_rec = auj.year - 1
    out = []
    qs = sorted((q for q, l in par_q.items() if len(l) >= n_min), key=lambda q: -len(par_q[q]))[:max_q]
    for i, q in enumerate(qs):
        if i % 25 == 0:
            _t.sleep(0.02)                               # 3 nov 2026 : laisse vraiment passer les requetes de l'app (un seul serveur)
        try:
            p = plan.get(q)
            cib = cartes_match.cible(p[0] if p else q)
            l, lk = [], []
            for t, pr, le, cle, ok in par_q[q]:
                if ok is None:
                    if budget[0] <= 0:
                        a_trier[0] += 1
                        continue                         # triee a la prochaine passe
                    budget[0] -= 1
                    ok = 0 if cartes_match.raisons_refus(cib, t or "") else 1
                    nouveaux.append((q, cle, ok))
                if ok:
                    l.append((t, pr, le))
                    lk.append(cle)
            if len(l) < n_min:
                continue
            if p:
                j, carte, pid, rec = p[1], p[2], p[3], bool(p[4])
            else:
                j = cartes_match.joueur_du_titre(q)
                if not j or len(j.split()) < 2:
                    continue
                j = " ".join(re.sub(r"^(Mc|O')([a-z])", lambda m: m.group(1) + m.group(2).upper(), w.capitalize()) for w in j.split())
                carte, pid = q, "q:" + q
                rec = False
            an = cib.get("annee")
            try:
                an = int(str(an)[:4]) if an else None
            except ValueError:
                an = None
            if not p:
                rec = bool(cib.get("rc") or re.search(r"young guns|rookie|\brc\b|future watch", q)) and (an is None or an >= an_rec)
            try:                                         # 4 nov 2026 : le sport, d'apres les titres vendus (equipes, ligues)
                import sports
                sp = sports.detecter(" ".join(str(t2 or "") for t2, _p, _l in l[:8]), q, defaut="hockey")
            except Exception:
                sp = None
            e = {"joueur": j, "carte": carte, "produit_id": pid, "recrue": rec, "annee": an, "sport": sp,
                 "points": [[le, pr] for _t2, pr, le in l]}
            if detail:
                e["q"] = q
                e["lu_le"] = lu_le.get(q)
                import tendance_sortes as _ts
                e["ventes"] = [[le, pr, k, an_] for (t2, pr, le), k in zip(l, lk) for an_ in (_ts.vente_detail(t2, q),) if an_ is not False]
            out.append(e)
        except Exception:
            continue
    if nouveaux:
        try:
            with _verrou:
                c = _cx()
                try:
                    c.executemany("INSERT OR REPLACE INTO accepte VALUES (?,?,?)", nouveaux)
                    c.commit()
                finally:
                    c.close()
        except sqlite3.Error:
            pass
    A_TRIER["n"] = a_trier[0]
    return out


# -- 5 dec 2026 (Mathieu : « quel indicateur me montre que chaque jour, + X ventes ont ete analysees ? ») : le compteur du jour.
# Chaque heure, le total des ventes archivees est note ; « ajoutees aujourd'hui » = le total de maintenant moins celui de la fin
# d'hier. (vu_le ne peut pas servir : il change chaque fois qu'une vente est REVUE.) Une ligne par jour et par sport.
def instantane(sport=None, maintenant=None):
    """Note le total du moment pour aujourd'hui. -> {"jour", "total", "debut"} ou {}."""
    jour = (maintenant or datetime.now()).strftime("%Y-%m-%d")
    try:
        c = _cx(sport)                              # le compte se fait SANS le verrou des archives (un scan n'attend jamais derriere)
        try:
            n = c.execute("SELECT COUNT(*) FROM ventes").fetchone()[0]
        finally:
            c.close()
        with _verrou:
            c = _cx(sport)
            try:
                c.execute("CREATE TABLE IF NOT EXISTS compteur_jour (jour TEXT PRIMARY KEY, debut INTEGER, total INTEGER)")
                c.execute("INSERT INTO compteur_jour (jour, debut, total) VALUES (?,?,?) ON CONFLICT(jour) DO UPDATE SET total=excluded.total",
                          (jour, n, n))
                c.commit()
                d = c.execute("SELECT debut FROM compteur_jour WHERE jour=?", (jour,)).fetchone()[0]
            finally:
                c.close()
        return {"jour": jour, "total": n, "debut": d}
    except sqlite3.Error:
        return {}


def compteur(sport=None, jours=30, maintenant=None):
    """Les ventes AJOUTEES par jour, du plus vieux au plus recent : [{"jour", "ajoutees", "total"}]. Le premier jour note
    compte depuis sa premiere mesure (on ne sait pas ce qu'il y avait la veille)."""
    d0 = ((maintenant or datetime.now()) - timedelta(days=jours)).strftime("%Y-%m-%d")
    try:
        c = _cx(sport)
        try:
            c.execute("CREATE TABLE IF NOT EXISTS compteur_jour (jour TEXT PRIMARY KEY, debut INTEGER, total INTEGER)")
            avant = c.execute("SELECT total FROM compteur_jour WHERE jour < ? ORDER BY jour DESC LIMIT 1", (d0,)).fetchone()
            rows = c.execute("SELECT jour, debut, total FROM compteur_jour WHERE jour >= ? ORDER BY jour", (d0,)).fetchall()
        finally:
            c.close()
    except sqlite3.Error:
        return []
    out, prec = [], (avant[0] if avant else None)
    for jour, debut, total in rows:
        out.append({"jour": jour, "ajoutees": max(0, total - (prec if prec is not None else debut)), "total": total})
        prec = total
    return out


def par_jour_de_vente(sport=None, jours=30, maintenant=None):
    """Combien de nos ventes archivees sont DATEES de chaque jour (la date de la vente sur eBay) : {jour: nombre}."""
    d0 = ((maintenant or datetime.now()) - timedelta(days=jours)).strftime("%Y-%m-%d")
    try:
        c = _cx(sport)
        try:
            return dict(c.execute("SELECT substr(le, 1, 10), COUNT(*) FROM ventes WHERE le >= ? GROUP BY substr(le, 1, 10)", (d0,)))
        finally:
            c.close()
    except sqlite3.Error:
        return {}


def nombre(sport=None, jours=None):
    """Combien de ventes dans la base d'un sport (toutes, ou des N derniers jours)."""
    try:
        c = _cx(sport)
        try:
            if jours:
                d = (datetime.now() - timedelta(days=jours)).strftime("%Y-%m-%d")
                return c.execute("SELECT COUNT(*) FROM ventes WHERE le >= ?", (d,)).fetchone()[0]
            return c.execute("SELECT COUNT(*) FROM ventes").fetchone()[0]
        finally:
            c.close()
    except sqlite3.Error:
        return 0
