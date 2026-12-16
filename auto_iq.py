"""
SLABCOACH - le test publie de SlabIQ se refait SEUL, la nuit, sur le serveur (5 dec 2026).

Mathieu : « notre application est vivante : elle prend toutes les donnees qu'elle peut, elle devient meilleure en
s'auto-ajustant. Est-ce que ca met notre app a jour automatiquement quand on a de nouvelles donnees ? »

Avant : les chiffres du site (« 690 k+ ventes », l'accord, le Radar Pro contre « seul », A et A+ contre E) ne bougeaient que
quand Mathieu exportait les ventes, que le test etait refait a la main (outils/tests_site.py --ecrire) et qu'on poussait.
Maintenant le serveur refait LE MEME test (le meme code : outils/tests_site.py, outils/site_iq.py), dans un processus a
part, la nuit, et le site lit le resultat :

  - le resultat est range dans DONNEES/site_iq/publie (les deux pages, slabiq_tests.json) ; `fichier(nom)` rend ce fichier-la
    s'il est VALIDE, sinon celui du depot (ui/) ;
  - GARDE-FOU (« le site ne doit jamais annoncer plus que ce qui est mesure ») : test en panne, mesure incomplete, ou chiffre
    publie qui bouge trop d'un coup = rien n'est publie, les anciens chiffres restent, l'admin le voit (tableau « Donnees ») ;
  - valide = meme version des regles de SlabIQ que le code en ligne (empreinte_iq), memes pages que le depot (une page
    retouchee par un deploiement est refaite avec le dernier resultat, sans refaire le test), et pas plus vieux que le depot ;
  - la memoire du serveur passe avant : pas assez de memoire libre = remis a l'heure suivante ; un gardien arrete le test
    si l'app en a besoin en cours de route.

LR_SITE_TEST=0 coupe tout (le site lit alors le depot, comme avant).
"""
import hashlib
import json
import os
import shutil
import sys
import threading
import time
from datetime import datetime

ICI = os.path.dirname(os.path.abspath(__file__))
UI = os.path.join(ICI, "ui")
FICHIERS = ("site_slabiq.html", "site_accueil.html", "slabiq_tests.json")
PAGES = ("site_slabiq.html", "site_accueil.html")
TOUS_LES_J = int(os.environ.get("LR_SITE_TEST_J", "7"))            # un test par semaine (et des que les regles changent)
HEURES = (10, 11)                                                    # heure du serveur (UTC) : 5 h et 6 h a Montreal
# Mesure du 5 dec 2026 (export du 26 nov, 1,46 M de lignes, 691 901 ventes de hockey), apres l'allegement de outils/tests_site.py
# (les ventes ne restent plus dans le processus pendant les passes ; la passe « avant » ne rend que son resume) : pic de 1 365 Mo
# (2 345 avant), 7 min 30 (11 avant), memes chiffres au caractere pres. Seuil : le pic + ~535 Mo de marge. Sous le seuil, le test
# attend sans rien casser, et le tableau « Donnees » le dit. LR_SITE_TEST_MO regle le seuil.
MO_LIBRES_MIN = float(os.environ.get("LR_SITE_TEST_MO", "1900"))
MO_ARRET = float(os.environ.get("LR_SITE_TEST_MO_ARRET", "250"))
REFUS_MAX = 2                                                        # refus « memoire » par 20 heures
# le garde-fou : de combien un chiffre PUBLIE peut bouger d'un test au suivant
ECARTS = {"accord": 0.03, "pro": 6, "revendue": 6, "fois": 2}
VENTES_BAISSE, VENTES_HAUSSE, JOUEURS_BAISSE = 0.98, 1.6, 0.90
_MEMO = {"empreinte": None, "sources": None, "valide": (None, False)}


def actif():
    return os.environ.get("LR_SITE_TEST", "1") != "0"


def dossier():
    import comptes
    return os.path.join(comptes.DONNEES, "site_iq")


def _publie():
    return os.path.join(dossier(), "publie")


def _lire_json(chemin, defaut=None):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defaut


def _ecrire_json(chemin, obj):
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, chemin)


def _empreinte():
    if _MEMO["empreinte"] is None:
        import empreinte_iq
        _MEMO["empreinte"] = empreinte_iq.empreinte()
    return _MEMO["empreinte"]


def _sources():
    """L'empreinte des deux pages du depot : une page retouchee par un deploiement rend la copie du serveur perimee."""
    if _MEMO["sources"] is None:
        h = hashlib.sha256()
        for n in PAGES:
            try:
                with open(os.path.join(UI, n), "rb") as f:
                    h.update(f.read())
            except OSError:
                h.update(b"?")
        _MEMO["sources"] = h.hexdigest()[:16]
    return _MEMO["sources"]


def meta():
    return _lire_json(os.path.join(_publie(), "meta.json")) or {}


def valide():
    """Le resultat du serveur peut-il etre servi ? (Relu seulement quand meta.json change.)"""
    if not actif():
        return False
    p = os.path.join(_publie(), "meta.json")
    try:
        cle = os.path.getmtime(p)
    except OSError:
        return False
    if _MEMO["valide"][0] == cle:
        return _MEMO["valide"][1]
    ok = False
    try:
        m = meta()
        depot = _lire_json(os.path.join(UI, "slabiq_tests.json")) or {}
        ok = (m.get("empreinte") == _empreinte() and m.get("sources") == _sources()
              and str(m.get("le") or "") >= str(depot.get("le") or "")
              and all(os.path.getsize(os.path.join(_publie(), n)) > 0 for n in FICHIERS))
    except Exception:
        ok = False
    _MEMO["valide"] = (cle, ok)
    return ok


def fichier(nom):
    """Le chemin du fichier a servir : celui du serveur s'il est valide, sinon celui du depot. Jamais d'erreur."""
    try:
        if nom in FICHIERS and valide():
            return os.path.join(_publie(), nom)
    except Exception:
        pass
    return os.path.join(UI, nom)


# -- le garde-fou ----------------------------------------------------------------------------------------------------------
def _publics(R):
    """Les chiffres tels que le site les ecrit (iq_publie : les memes arrondis). Leve si la mesure est incomplete."""
    import iq_publie
    a = iq_publie.accord(R)
    p, h = iq_publie.pro(R)
    rv, rvh = iq_publie.revendue(R)
    return {"ventes_total": int(R["ventes_total"]), "ventes": int(R["ventes"]), "joueurs": int(R["joueurs"]), "accord": float(R["accord"]),
            "accord_txt": a[0], "ventes_k": iq_publie.ventes_k(R), "fois": iq_publie.fois(R), "pro": p, "hasard": h, "revendue": rv,
            "revendue_seul": rvh}


def garde_fou(nouveau, ancien):
    """-> la liste des raisons de NE PAS publier (vide = on publie)."""
    try:
        n = _publics(nouveau)
    except Exception as e:
        return ["mesure incomplète (" + repr(e)[:80] + ")"]
    r = []
    if nouveau.get("doublons") != "exacts":
        r.append("doublons non exacts dans l'export")
    if not (nouveau.get("lettres") or {}).get("E") or n["fois"] < 2:
        r.append("lettres incomplètes")
    if n["pro"] <= n["hasard"] or n["revendue"] <= n["revendue_seul"]:
        r.append(f"le Radar Pro ne fait pas mieux que « seul » ({n['pro']} % contre {n['hasard']} %)")
    try:
        a = _publics(ancien) if ancien else None
    except Exception:
        a = None
    if a:
        if n["ventes_total"] < VENTES_BAISSE * a["ventes_total"]:
            r.append(f"moins de ventes qu'avant ({n['ventes_total']} contre {a['ventes_total']})")
        if n["ventes_total"] > VENTES_HAUSSE * a["ventes_total"]:
            r.append(f"beaucoup plus de ventes d'un coup ({n['ventes_total']} contre {a['ventes_total']})")
        if n["joueurs"] < JOUEURS_BAISSE * a["joueurs"]:
            r.append(f"moins de joueurs notés ({n['joueurs']} contre {a['joueurs']})")
        if abs(n["accord"] - a["accord"]) > ECARTS["accord"]:
            r.append(f"l'accord bouge trop ({a['accord']:.3f} -> {n['accord']:.3f})")
        for k, nom in (("pro", "Radar Pro"), ("revendue", "se revend"), ("fois", "A et A+ contre E")):
            if abs(n[k] - a[k]) > ECARTS[k]:
                r.append(f"« {nom} » bouge trop ({a[k]} -> {n[k]})")
    return r


# -- publier ---------------------------------------------------------------------------------------------------------------
def publier(R, defi):
    """Ecrit les deux pages et slabiq_tests.json dans DONNEES/site_iq/publie, a partir des pages du depot et du MEME code que
    la publication a la main (outils/site_iq.ecrire). L'ancien dossier est remplace d'un seul geste."""
    d = dossier()
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, "publie.nouveau")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    for n in PAGES:
        shutil.copyfile(os.path.join(UI, n), os.path.join(tmp, n))
    o = os.path.join(ICI, "outils")
    if o not in sys.path:
        sys.path.insert(0, o)
    import site_iq
    ui0 = site_iq.UI
    site_iq.UI = tmp
    try:
        site_iq.ecrire(R, defi)
    finally:
        site_iq.UI = ui0
    _ecrire_json(os.path.join(tmp, "defi_pool.json"), defi)
    _ecrire_json(os.path.join(tmp, "resultat.json"), R)
    _ecrire_json(os.path.join(tmp, "meta.json"), {"le": R["le"], "empreinte": R.get("empreinte"), "sources": _sources(),
                                                  "ecrit_le": datetime.now().isoformat(timespec="seconds")})
    vieux = os.path.join(d, "publie.ancien")
    shutil.rmtree(vieux, ignore_errors=True)
    if os.path.isdir(_publie()):
        os.replace(_publie(), vieux)
    os.replace(tmp, _publie())
    shutil.rmtree(vieux, ignore_errors=True)
    _MEMO["valide"] = (None, False)
    return True


def republier_si_besoin():
    """Un deploiement a retouche une page : la copie du serveur est refaite avec le dernier resultat (pas de nouveau test)."""
    m = meta()
    if not actif() or not m or m.get("sources") == _sources() or m.get("empreinte") != _empreinte():
        return False
    R, df = _lire_json(os.path.join(_publie(), "resultat.json")), _lire_json(os.path.join(_publie(), "defi_pool.json"))
    depot = _lire_json(os.path.join(UI, "slabiq_tests.json")) or {}
    if not R or not df or str(R.get("le") or "") < str(depot.get("le") or ""):
        return False
    try:
        publier(R, df)
        _hist_ajouter({"le": datetime.now().isoformat(timespec="seconds"), "ok": True, "republie": True, **_resume(R)})
        return True
    except Exception as e:
        print("Test du site (republier) : " + repr(e)[:200], flush=True)
        return False


# -- l'historique ------------------------------------------------------------------------------------------------------------
def _hist_chemin():
    return os.path.join(dossier(), "historique.json")


def historique():
    return (_lire_json(_hist_chemin()) or {}).get("essais") or []


def _hist_ajouter(e):
    os.makedirs(dossier(), exist_ok=True)
    _ecrire_json(_hist_chemin(), {"essais": historique()[-40:] + [e]})


def _resume(R):
    try:
        p = _publics(R)
        return {k: p[k] for k in ("ventes_total", "ventes", "joueurs", "accord", "fois", "pro", "hasard", "revendue", "revendue_seul")}
    except Exception:
        return {}


def _refus_memoire(x):
    return bool(x.get("memoire"))


def _verrou():
    return os.path.join(dossier(), "en_cours.verrou")


def _mo_libres():
    import score_appris
    return score_appris._mo_libres()


# -- chaque heure (server.py, dans le maitre) ----------------------------------------------------------------------------------
def tick(maintenant=None):
    """Republie si un deploiement a change une page ; lance le test s'il est du. -> {"lance": ...} ou {}."""
    out = {}
    if not actif():
        return out
    maint = maintenant or datetime.now()
    try:
        if republier_si_besoin():
            out["republie"] = True
    except Exception as e:
        out["republie"] = repr(e)[:120]
    if maint.hour not in HEURES:
        return out
    h = historique()
    vrais = [x for x in h if not _refus_memoire(x) and not x.get("republie")]
    der = datetime.fromisoformat(vrais[-1]["le"]) if vrais else None
    jours = (maint - der).days if der else 99
    import iq_publie
    perime = (iq_publie.lire() or {}).get("empreinte") != _empreinte()           # les regles de SlabIQ ont change depuis le test
    if not (jours >= TOUS_LES_J or (perime and jours >= 1)):
        return out
    if len([x for x in h if _refus_memoire(x) and (maint - datetime.fromisoformat(x["le"])).total_seconds() < 20 * 3600]) >= REFUS_MAX:
        return out
    v = _verrou()
    try:
        import score_appris
        for autre in (v, score_appris._verrou_fichier()):                         # jamais deux gros calculs en meme temps
            if os.path.exists(autre) and time.time() - os.path.getmtime(autre) < 6 * 3600:
                return out
        try:
            import admin
            admin.rendre_memoire()
        except Exception:
            pass
        libre = _mo_libres()
        if libre is not None and libre < MO_LIBRES_MIN:
            try:                                # 16 dec 2026 (p223) : on demande la place ; le processus neuf relance le test
                import recyclage
                if recyclage.faire_place("site", libre, maint.timestamp()):
                    out["lance"] = "place demandee"
                    return out
            except Exception:
                pass
            _hist_ajouter({"le": maint.isoformat(timespec="seconds"), "ok": False, "memoire": True, "libre_mo": int(libre),
                           "raison": f"mémoire libre insuffisante ({int(libre)} Mo, il en faut {int(MO_LIBRES_MIN)}) : les chiffres du site restent"})
            out["lance"] = "memoire"
            return out
        os.makedirs(dossier(), exist_ok=True)
        with open(v, "w") as f:
            f.write(str(os.getpid()))
        import subprocess
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "lancer"], cwd=ICI, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True,
                         preexec_fn=(lambda: os.nice(10)) if hasattr(os, "nice") else None)
        out["lance"] = "oui"
    except Exception as e:
        out["lance"] = repr(e)[:160]
    return out


# -- le processus de la nuit -------------------------------------------------------------------------------------------------
def exporter_ventes(dest, sport="hockey", bloc=20000):
    """Toutes nos ventes archivees -> le meme fichier que l'export de l'admin (titre, prix, le, q, id), lu par petites
    tranches (aucun verrou tenu longtemps sur les archives : l'app continue d'y ecrire)."""
    import gzip
    import re
    import sqlite3
    import base_ventes
    itm = re.compile(r"/itm/(?:[^/?]+/)?(\d{9,15})")           # comme server._id_vente_export
    idv = lambda u: (lambda m: m.group(1) if m else "")(itm.search(str(u or "")))
    net = lambda x: str(x or "").replace("\t", " ").replace("\n", " ")
    n, dernier = 0, 0
    with gzip.open(dest, "wt", encoding="utf-8", compresslevel=4) as f:
        f.write("titre\tprix\tle\tq\tid\n")
        while True:
            c = base_ventes._cx(sport)
            try:
                rows = c.execute("SELECT rowid, titre, prix, le, q, url FROM ventes WHERE rowid > ? ORDER BY rowid LIMIT ?", (dernier, bloc)).fetchall()
            finally:
                c.close()
            if not rows:
                break
            for rid, t, p, le, q, u in rows:
                f.write("%s\t%s\t%s\t%s\t%s\n" % (net(t), p, le or "", net(q), idv(u) or ""))
            dernier = rows[-1][0]
            n += len(rows)
            time.sleep(0.02)
    return n


def _gardien(arret):
    try:
        with open("/proc/self/oom_score_adj", "w") as f:        # si le systeme doit choisir, c'est ce processus-ci qu'il arrete
            f.write("1000")
    except OSError:
        pass

    def tour():
        while True:
            time.sleep(1.5)
            libre = _mo_libres()
            if libre is not None and libre < MO_ARRET:
                arret(int(libre))
                return
    threading.Thread(target=tour, daemon=True, name="gardien-memoire").start()


def executer(chemin_ventes=None, publier_si_ok=True, log=print):
    """Le test complet. -> l'entree d'historique (ok ou la raison)."""
    t0 = time.time()
    e = {"le": datetime.now().isoformat(timespec="seconds"), "ok": False}
    trav = os.path.join(dossier(), "trav")
    shutil.rmtree(trav, ignore_errors=True)
    os.makedirs(trav, exist_ok=True)
    try:
        os.environ["LR_TESTS_TRAV"] = trav
        if chemin_ventes is None:
            chemin_ventes = os.path.join(trav, "ventes_hockey.tsv.gz")
            e["lignes"] = exporter_ventes(chemin_ventes)
            log(f"export : {e['lignes']} lignes")
        o = os.path.join(ICI, "outils")
        if o not in sys.path:
            sys.path.insert(0, o)
        import tests_site
        tests_site.TRAV = trav
        R = tests_site.lancer(chemin_ventes, ecrire=False)
        df = _lire_json(os.path.join(trav, "defi_pool.json"))
        if not df or not (df.get("stats") and df.get("pool")):
            raise RuntimeError("le defi n'a pas assez de cartes")
        import iq_publie
        ancien = iq_publie.lire()
        raisons = garde_fou(R, ancien)
        e.update(_resume(R), avant=_resume(ancien) if ancien else None)
        if raisons:
            e["raison"] = "garde-fou : " + " ; ".join(raisons) + " : les chiffres du site restent"
        elif publier_si_ok:
            publier(R, df)
            e["ok"] = True
        else:
            e.update(ok=True, essai=True)
    except BaseException as ex:                                  # SystemExit compris (tests_site s'arrete ainsi)
        e["raison"] = "erreur : " + repr(ex)[:200] + " : les chiffres du site restent"
    finally:
        shutil.rmtree(trav, ignore_errors=True)
    e["duree_s"] = int(time.time() - t0)
    try:
        import resource
        e["pic_mo"] = int(max(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss) // 1024)
    except Exception:
        pass
    _hist_ajouter(e)
    return e


def statut():
    """Pour le tableau « Donnees » de l'admin."""
    import iq_publie
    h = historique()
    R = iq_publie.lire() or {}
    vrais = [x for x in h if not x.get("republie")]
    der = vrais[-1] if vrais else None
    ok = [x for x in vrais if x.get("ok")]
    return {"actif": actif(), "source": "serveur" if valide() else "depot", "le": R.get("le"), "publics": _resume(R),
            "a_jour": R.get("empreinte") == _empreinte(), "dernier": der, "dernier_ok_le": ok[-1]["le"] if ok else None,
            "bloque": bool(der) and not der.get("ok"), "bloque_memoire": bool(der) and _refus_memoire(der),
            "en_cours": os.path.exists(_verrou()) and time.time() - os.path.getmtime(_verrou()) < 6 * 3600,
            "tous_les_j": TOUS_LES_J, "libre_min_mo": int(MO_LIBRES_MIN), "essais": h[-6:]}


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "lancer":
    def _arret(libre):
        try:
            _hist_ajouter({"le": datetime.now().isoformat(timespec="seconds"), "ok": False, "memoire": True, "libre_mo": libre,
                           "raison": f"arrêté en cours de route : mémoire libre du serveur à {libre} Mo ; les chiffres du site restent"})
            shutil.rmtree(os.path.join(dossier(), "trav"), ignore_errors=True)
            os.remove(_verrou())
        except Exception:
            pass
        try:
            import signal
            os.killpg(os.getpgid(0), signal.SIGKILL)             # ce processus et ceux qu'il a lances (les deux passes du test)
        except Exception:
            os._exit(3)
    try:
        _gardien(_arret)
        print(json.dumps(executer(log=lambda s: print(s, flush=True)), ensure_ascii=False), flush=True)
    finally:
        try:
            os.remove(_verrou())
        except OSError:
            pass
