"""
LOCKERROOM - logique de l'app (breakers, boutique eBay, boutique physique,
bilan). Une seule base SQLite (lockerroom.db, a cote de ce fichier). Chaque
methode publique de Api est appelee par l'ecran via POST /api/<methode>.

Separee de Hall of Cardz : aucune dependance a 130point, Scrapfly, Gixen ni
aux cles de Mathieu. Rien n'est publie ni achete sur eBay : l'app lit des
rapports CSV que le vendeur telecharge lui-meme et prepare des brouillons.
"""
import csv
import hashlib
import io
import json
import math
import os
import re
import secrets
import sqlite3
import statistics
import random
import threading
import unicodedata
import urllib.parse
import reseau
import time
from datetime import date, datetime, timedelta, timezone

import calcul
import catalogue
import ebay_compte
import ebay_csv
import nouvelles   # 24 oct 2026 : importe ici, avant les taches de fond (Render : « partially initialized module »)
import sante
import score_slab
import sports
import valeurs
import vision
# 25 oct 2026 - Render : « partially initialized module 'valeurs_maj' » (deux fils importaient le meme module en
# meme temps). Tous les modules importes ici, une seule fois, au demarrage, avant les taches de fond.
import admin  # noqa: E402
import annonces  # noqa: E402
import cartes_match  # noqa: E402
import checklist_import  # noqa: E402
import comptes  # noqa: E402
import deals  # noqa: E402
import demandes  # noqa: E402
import forfaits  # noqa: E402
import nouveaux_produits  # noqa: E402
import gts  # noqa: E402
import paiements  # noqa: E402
import valeurs_maj  # noqa: E402
import marche  # noqa: E402
import valeur_produit  # noqa: E402
import vendues  # noqa: E402
import ventes_communaute  # noqa: E402

_VERROU_IMG = threading.Lock()
# 27 oct 2026 - photos de tiers (Upper Deck, GTS, annonces eBay hors contexte) : seulement avec une licence (=1)
IMAGES_TIERCES = os.environ.get("LOCKERROOM_IMAGES_TIERCES") == "1"

DOSSIER = os.environ.get("LOCKERROOM_DONNEES") or os.path.dirname(os.path.abspath(__file__))   # heberge : disque persistant
CHEMIN_DB = os.path.join(DOSSIER, "lockerroom.db")
_verrou = threading.RLock()
CATEGORIE_CARTES = "261328"   # eBay : Sports Trading Card Singles

# 12 nov 2026 (revue de securite) : taille max d'une valeur de reglage (JSON) ; les plus longues (listes de joueurs) font quelques Ko
REGLAGE_MAX_OCTETS = 64 * 1024
REGLAGES_DEFAUT = {
    "histo_complet_le": None,                                   # 20 nov 2026 : la 1re synchro (2 ans de ventes) deja faite
    "trivia": {},                                               # 20 nov 2026 : le trivia du hobby (serie de jours, scores)
    "depart_cache": False,
    "auto_coll_corrige": False,
    "fusion_coll_reparee": False,                               # 30 nov 2026 : Collection remise apres une fusion (une fois)
    "doublons_non": [],                                         # 14 dec 2026 : paires « achat / carte » que la personne a dites DIFFERENTES (plus redemandees)
    "non_cartes_retires": False,                                # 20 nov 2026 : les objets (cadres, photos...) sortis une fois                                 # 20 nov 2026 : copies d'achats remises une fois dans « Achetees »                                      # 20 nov 2026 : « Pour bien partir » ferme par la personne
    "prix_auto": {},                                            # 27 oct 2026 : mode Auto des prix eBay (voir prix_auto_regler)
    "port_auto": {},                                            # 24 nov 2026 : {"seuil": 30, "montant": 3} : l'envoi paye des petites ventes eBay ; vide = eteint
    "tuto_vendeur": 0, "tuto_acheteur": 0,                      # 31 oct 2026 : le tour de l'app deja vu (par compte)
    "guide_app": 0,                                             # 23 nov 2026 : « Que veux-tu faire ? » deja montre au nouveau (par compte)
    "watch": {},                                                # 29 oct 2026 : alarmes de la watchlist (voir watchlist.regler)
    "photo_studio": True,
    "flou_niveau": 2,                                           # 30 oct 2026 : fond flou 1 leger, 2 moyen, 3 fort
    "ramassage": [],
    "radar_q": 0,                # 10 nov 2026 : le questionnaire du Radar deja vu (par compte)
    # 12 nov 2026 : « ce que tu as manque » (la visite d'avant, la valeur de la collection par jour) et les nouveautes vues
    "visite_le": "", "visite_prec": "", "valeur_hist": {}, "maj_vue": 0,
    "chasses": [],               # 10 nov 2026 : les sets que le Radar chasse (« il te manque ») : [{pid, sous, nom}]
    # 11 nov 2026 (Mathieu : « Canada est choisi mais une carte expediee des Etats-Unis est proposee : douanes, tarifs ») :
    # les pays d'ou les cartes du Radar peuvent etre expediees (un, l'autre ou les deux)
    "provenance": ["CA", "US"],
    "pays": "CA",                # 8 nov 2026 : d'ou l'utilisateur achete (CA | US) : taxes, douanes et deals de son pays d'abord
    "province": "",              # 24 nov 2026 : sa province (AB, BC, ... QC) : la taxe de SES achats ; vide = Quebec, comme avant
    # 30 oct 2026 (Mathieu : « la personne qui a le profil doit pouvoir personnaliser ses deals un peu ») :
    # collectionne : recrues | veterans | legendes | hits | gradees (vide = tout) ; favoris : joueurs ou equipes
    "deals_profil": {},                                            # 30 oct 2026 : vendeurs ou l'acheteur ramasse sur place (pas de port)                                       # 29 oct 2026 : photo studio (fond clair) ou les photos telles quelles
    "alarmes": {},                                              # 29 oct 2026 : les alertes cochees (voir alarmes.py)
    "nom_boutique": "Ma boutique",
    "equipe_fav": "",                                           # 26 oct 2026 : les accents de l'app aux couleurs de cette equipe
    "palette": "refractor",                                     # 27 oct 2026 : refractor + 5 paralleles
    "motif": "",                                                # 16 nov 2026 : le motif (prisme, cracked ice, damier...) a part de la couleur
    "ia_photos_ok": False,                                      # 27 oct 2026 : permission explicite (Apple 5.1.2(i))
    "ia_entrainement_ok": False,                                # 3 nov 2026 : photos d'examen gardees pour entrainer l'IA (OUI explicite)
    "frais_ebay_pct": 13.25, "frais_ebay_fixe": 0.40,           # eBay Canada, cartes (a ajuster a ton compte)
    "frais_auto": True,                                          # 9 nov 2026 : le % suit les frais reels de tes ventes eBay
    "frais_break_pct": 10.9, "frais_break_fixe": 0.30,          # plateforme de live (ex. commission + paiement)
    "taxes_pct": 14.975,                                        # TPS + TVQ (Quebec)
    "marge_break": 25, "plancher_place": 1, "arrondi_place": 1,
    "pct_consignation": 20, "bonus_credit": 10,
    "paliers_rachat": [[10, 30], [50, 50], [200, 60], [999999, 70]],
    "description_ebay": "",
    "activites": None,           # 22 oct 2026 - onglets visibles {"breaks":bool,"magasin":bool} ; None = deduit des donnees
    "mode": "",                  # 22 oct 2026 - "vendeur" ou "acheteur" (vide = a choisir a la 1re ouverture)
    "epn_campid": "",
    "langue": "",
    "partage_ventes": None,       # 27 oct 2026 : on DEMANDE (oui / non) ; sans reponse, rien n'est partage
    "budget_mois": 0,            # 25 oct 2026 - acheteur : budget du mois ($ CA), 0 = aucun
    "niveau": "",                # 26 oct 2026 - questionnaire : debutant | retour | moyen | expert (adapte les conseils)
    "objectif": "",              #   collection | profit | breaks | tout      # 25 oct 2026 - mes ventes (anonymes) aident les prix vendus de la communaute                # 24 oct 2026 - "fr" ou "en" (vide = celle du navigateur)
    "devise": "",                # 24 oct 2026 - "CAD" ou "USD" (affichage ; les montants restent gardes en $ CA)
    "modele_annonce": None,      # 24 oct 2026 - choix gardes pour la prochaine annonce (expedition, retours, offres, promotion)
    "sport": "hockey",           # 23 oct 2026 - sport principal (quand l'app hesite : voir sports.py)            # 21 oct 2026 - eBay Partner Network : liens d'achat suivis (affiliation)
}

LOGO_MAX = 400_000                       # caracteres de la data URL (~300 Ko d'image)
_RE_LOGO = re.compile(r"^data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$")

SCHEMA = """
CREATE TABLE IF NOT EXISTS reglages (k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS produits (id INTEGER PRIMARY KEY, nom TEXT, saison TEXT, format TEXT, cout_boite REAL,
    par_boite TEXT, cree_le TEXT);
CREATE TABLE IF NOT EXISTS checklist (id INTEGER PRIMARY KEY, produit_id INTEGER, numero TEXT, joueur TEXT, equipe TEXT,
    categorie TEXT, tirage INTEGER, recrue INTEGER, auto INTEGER, relique INTEGER);
CREATE TABLE IF NOT EXISTS etoiles (joueur TEXT PRIMARY KEY, etoiles INTEGER);
CREATE TABLE IF NOT EXISTS breaks (id INTEGER PRIMARY KEY, nom TEXT, produit_id INTEGER, mode TEXT, boites REAL,
    cout REAL, frais_pct REAL, frais_fixe REAL, port_paye REAL DEFAULT 0, statut TEXT, jeton TEXT, empreinte TEXT,
    tirage TEXT, cree_le TEXT, ferme_le TEXT);
CREATE TABLE IF NOT EXISTS places (id INTEGER PRIMARY KEY, break_id INTEGER, cle TEXT, libelle TEXT, prix REAL,
    acheteur TEXT, vendu INTEGER DEFAULT 0, paye INTEGER DEFAULT 0, lot TEXT, ordre INTEGER);
CREATE TABLE IF NOT EXISTS frappes (id INTEGER PRIMARY KEY, break_id INTEGER, carte TEXT, joueur TEXT, equipe TEXT,
    valeur REAL, place_id INTEGER, envoye INTEGER DEFAULT 0, suivi TEXT, tirage_multi TEXT, cree_le TEXT);
CREATE TABLE IF NOT EXISTS cartes (id INTEGER PRIMARY KEY, titre TEXT, joueur TEXT, annee TEXT, marque TEXT, set_nom TEXT,
    numero TEXT, parallele TEXT, tirage INTEGER, auto INTEGER DEFAULT 0, grade TEXT, equipe TEXT, cout REAL, valeur REAL,
    prix_demande REAL, emplacement TEXT, statut TEXT, item_number TEXT, sku TEXT, consignataire_id INTEGER, source TEXT,
    canal TEXT, prix_vendu REAL, frais REAL, port_paye REAL, port_charge REAL, profit REAL, client_id INTEGER,
    cree_le TEXT, vendu_le TEXT, note TEXT, consignation_payee INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS ventes_ebay_vues (transaction_id TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS frais_observes (transaction_id TEXT PRIMARY KEY, le TEXT, base REAL, frais REAL);
CREATE TABLE IF NOT EXISTS clients (id INTEGER PRIMARY KEY, nom TEXT, contact TEXT, credit REAL DEFAULT 0, note TEXT, cree_le TEXT);
CREATE TABLE IF NOT EXISTS consignataires (id INTEGER PRIMARY KEY, nom TEXT, contact TEXT, pct_boutique REAL, cree_le TEXT);
CREATE TABLE IF NOT EXISTS paiements_consignation (id INTEGER PRIMARY KEY, consignataire_id INTEGER, montant REAL, le TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS ventes_comptoir (id INTEGER PRIMARY KEY, le TEXT, sous_total REAL, taxes REAL, total REAL,
    paiement TEXT, client_id INTEGER, lignes TEXT);
CREATE TABLE IF NOT EXISTS rachats (id INTEGER PRIMARY KEY, le TEXT, client_id INTEGER, valeur REAL, offre REAL, mode TEXT, lignes TEXT);
CREATE TABLE IF NOT EXISTS depenses (id INTEGER PRIMARY KEY, le TEXT, categorie TEXT, montant REAL, note TEXT);
CREATE TABLE IF NOT EXISTS soumissions (id INTEGER PRIMARY KEY, compagnie TEXT, service TEXT, numero TEXT, envoyee_le TEXT,
    retour_prevu TEXT, cout_carte REAL, statut TEXT, cree_le TEXT, revenue_le TEXT, valeurs TEXT, suivi TEXT, mode TEXT);
"""


def _net_rev(valeur):
    """7 nov 2026 : ce qui reste de la revente d'un deal (deals.net_revente : frais eBay sur prix + port, pub, envoi)."""
    import deals as _d
    return _d.net_revente(valeur)


class MessageClient(ValueError):
    """24 nov 2026 (audit de chaque fonction) : une erreur dont le TEXTE est fait pour l'utilisateur (« Logo invalide : une
    image de moins de 300 Ko », « Scan trop lourd »). Le serveur l'envoie telle quelle a l'ecran. Avant, ces messages
    partaient en « Erreur du serveur : réessaie dans un instant » : l'utilisateur ne savait pas quoi corriger."""


def _paye(total, x=None):
    """7 nov 2026 : ce que tu paies vraiment (mise ou prix + port, taxes de l'achat comprises : deals.cout_achat) ;
    8 nov : hors Canada, les frais d'importation de l'annonce x (deals.taxe_de)."""
    import deals as _d
    return _d.cout_achat(total, _d.taxe_de(x, total=total) if x is not None else None)     # 24 nov : la surtaxe suit le prix


def _maintenant():
    return datetime.now().isoformat(timespec="seconds")


_BASES_PRETES = set()      # 28 oct 2026 (vitesse) : schema et migrations verifies une fois par base et par demarrage


def _date_achat(v):
    """4 dec 2026 : une date d'achat ecrite a la main -> 'AAAA-MM-JJ', None (vide = effacer) ou False (refusee)."""
    t = str(v or "").strip()[:10]
    if not t:
        return None
    try:
        j = datetime.strptime(t, "%Y-%m-%d")
    except ValueError:
        return False
    if j.year < 1980 or j.date() > (datetime.now() + timedelta(days=1)).date():
        return False
    return j.strftime("%Y-%m-%d")


def _connecter(chemin=None):
    p = chemin or CHEMIN_DB
    existe = os.path.exists(p)                 # 3 nov 2026 (revue) : AVANT connect (qui cree le fichier vide) : un compte
    c = sqlite3.connect(p, timeout=30)         # supprime puis recree dans le meme processus n'avait plus de tables
    c.row_factory = sqlite3.Row
    if p in _BASES_PRETES and existe:
        return c
    c.executescript(SCHEMA)
    # 28 oct 2026 (vitesse) : index des places et frappes (la liste des breaks faisait 4 sous-requetes par break)
    c.executescript("CREATE INDEX IF NOT EXISTS places_break ON places(break_id, vendu); "
                    "CREATE INDEX IF NOT EXISTS frappes_break ON frappes(break_id, envoye);")
    cols = {r[1] for r in c.execute("PRAGMA table_info(breaks)")}
    if "catalogue_id" not in cols:                 # 18 oct 2026 - break fait a partir du catalogue
        c.execute("ALTER TABLE breaks ADD COLUMN catalogue_id TEXT")
        c.commit()
    # 18 oct 2026 - sante de l'inventaire (tous les articles eBay)
    cols = {r[1] for r in c.execute("PRAGMA table_info(cartes)")}
    for col, typ in (("debut", "TEXT"), ("watchers", "INTEGER"), ("categorie_ebay", "TEXT"), ("photo", "TEXT"), ("vu_actif_le", "TEXT"),
                     ("sport", "TEXT"), ("recrue", "INTEGER"), ("relique", "INTEGER"), ("cert", "TEXT"), ("photos", "TEXT"),
                     ("vues", "INTEGER"), ("impressions", "INTEGER"), ("trafic_le", "TEXT"), ("photos_orig", "TEXT"), ("studio_v", "INTEGER"),
                     ("etat_json", "TEXT"), ("etat_le", "TEXT"), ("envoi_json", "TEXT"), ("soumission_id", "INTEGER"),
                     ("a_finir_le", "TEXT"), ("valeur_annonces", "REAL"), ("valeur_annonces_n", "INTEGER"),
                     ("valeur_annonces_le", "TEXT"), ("coins_json", "TEXT"), ("photo_ebay_le", "TEXT"),
                     # 20 nov 2026 : l'analyse de prix par les comps (ventes reelles de la meme carte), a part de la valeur
                     ("comps_valeur", "REAL"), ("comps_n", "INTEGER"), ("comps_sure", "INTEGER"), ("comps_le", "TEXT"), ("comps_haut", "REAL"),
                     ("port_ebay", "REAL"),
                     # 4 dec 2026 (Mathieu : « y'a aucun moyen de voir passe 90 jours ? ») : la date d'achat ecrite a la main
                     # (eBay ne rend les achats que sur 90 jours ; une carte achetee avant n'a que sa date d'ajout)
                     ("date_achat", "TEXT")):           # 2 dec 2026 : le cout de l'etiquette d'envoi lu chez eBay (verrouille l'envoi paye)         # 9 nov 2026 : repere prix sans vente (annonces pareilles - 10 %)         # 9 nov 2026 : preparee pour la vente, pas encore sur eBay (onglet « A finir »)            # 1er nov 2026 - l'etat estime (pre-gradation)   # 31 oct 2026 - vues des annonces
        if col not in cols:
            c.execute(f"ALTER TABLE cartes ADD COLUMN {col} {typ}")
    # 1er nov 2026 - soumissions : les colonnes ajoutees apres coup
    so_cols = {r[1] for r in c.execute("PRAGMA table_info(soumissions)")}
    for col in ("valeurs", "suivi", "mode"):
        if so_cols and col not in so_cols:
            c.execute(f"ALTER TABLE soumissions ADD COLUMN {col} TEXT")
    # 23 oct 2026 - autres sports : le sport du produit et du break (equipes de sa ligue)
    for table in ("produits", "breaks"):
        if "sport" not in {r[1] for r in c.execute(f"PRAGMA table_info({table})")}:
            c.execute(f"ALTER TABLE {table} ADD COLUMN sport TEXT")
    c.executescript("""CREATE TABLE IF NOT EXISTS sante (item_number TEXT PRIMARY KEY, maj TEXT, verdict TEXT, suggestion REAL,
        mediane REAL, n INTEGER, ecart REAL, requete TEXT, fait INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS rachats_vus (cle TEXT PRIMARY KEY, maj TEXT);
        CREATE TABLE IF NOT EXISTS opportunites (item_id TEXT PRIMARY KEY, titre TEXT, total REAL, url TEXT, photo TEXT,
        ref_titre TEXT, ref_prix REAL, ratio REAL, vu_le TEXT, masque INTEGER DEFAULT 0);""")
    # 26 oct 2026 (Mathieu : « les faux deals sont encore presents ?? ») : les rachats calcules avec l'ancienne reference
    # (ta vente d'avant au lieu des ventes eBay de la meme carte) sont effaces une fois ; ils se refont tout seuls
    c.execute("CREATE TABLE IF NOT EXISTS migrations (nom TEXT PRIMARY KEY, le TEXT)")
    if not c.execute("SELECT 1 FROM migrations WHERE nom='rachats_ventes_reelles'").fetchone():
        c.execute("DELETE FROM opportunites")
        c.execute("DELETE FROM rachats_vus")
        c.execute("INSERT INTO migrations VALUES ('rachats_ventes_reelles', ?)", (datetime.now().isoformat(timespec="seconds"),))
        c.commit()
    # 27 oct 2026 (Mathieu : « impossible que je sois 90 % au-dessus du marche ») : le repere prix se juge maintenant sur les
    # ventes reelles sures ; ceux d'avant (prix demandes) sont effaces une fois et se refont tout seuls
    if not c.execute("SELECT 1 FROM migrations WHERE nom='sante_ventes_reelles'").fetchone():
        c.execute("DELETE FROM sante")
        c.execute("INSERT INTO migrations VALUES ('sante_ventes_reelles', ?)", (datetime.now().isoformat(timespec="seconds"),))
        c.commit()
    # 24 oct 2026 - les comparables gardes (memes cartes) : repere prix dans l'inventaire et comps au tap
    for table, col, typ in (("sante", "comps", "TEXT"), ("sante", "bas", "REAL"), ("opportunites", "comps", "TEXT"),
                            ("opportunites", "sport", "TEXT"), ("opportunites", "mediane", "REAL")):
        if col not in {r[1] for r in c.execute(f"PRAGMA table_info({table})")}:
            c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
    # 20 nov 2026 (Mathieu : « calculee avec les last comps, ponderation plus elevee aux ventes recentes, puis la mediane ») :
    # les analyses de prix faites avec l'ancienne regle sont refaites une fois (leur valeur reste affichee jusque-la)
    if not c.execute("SELECT 1 FROM migrations WHERE nom='comps_mediane_recente'").fetchone():
        try:
            c.execute("UPDATE cartes SET comps_le=NULL WHERE comps_le IS NOT NULL")
        except sqlite3.Error:
            pass
        c.execute("INSERT INTO migrations VALUES ('comps_mediane_recente', ?)", (datetime.now().isoformat(timespec="seconds"),))
    c.commit()
    _BASES_PRETES.add(p)
    return c


def _opp_ok(titre):
    """25 oct 2026 : un « deal » de rachat n'est jamais un lot, une checklist ou une carte a plusieurs joueurs
    (« Young Guns Teamates Schaefer » affiche a -99 % sur l'accueil)."""
    t = cartes_match.norm(titre or "")
    return not (cartes_match.decoder(titre or "").get("exclu") or re.search(r"\bchecklists?\b|\bcl\b", t))


def _dicts(lignes):
    return [dict(r) for r in lignes]


def _bool(v):
    return 1 if str(v).strip().lower() in ("1", "true", "oui", "yes", "o", "y", "x") else 0


def _int(v):
    try:
        return int(float(str(v).replace("/", "").strip()))
    except (TypeError, ValueError):
        return None


def _float(v):
    try:
        return float(str(v).replace(",", ".").replace("$", "").strip())
    except (TypeError, ValueError):
        return None


def chemin_db_env():
    """21 oct 2026 - sandbox : sa propre base, jamais melangee aux vraies donnees.
    Multi-comptes : la base du client de la session, dans SON dossier."""
    import comptes
    d = comptes.dossier() or DOSSIER
    if d == DOSSIER:
        return CHEMIN_DB if ebay_compte.environnement() == "production" else os.path.join(DOSSIER, "lockerroom_sandbox.db")
    return os.path.join(d, "lockerroom.db" if ebay_compte.environnement() == "production" else "lockerroom_sandbox.db")


# 26 oct 2026 - app iPhone (App Store) : le serveur sait qu'une requete vient de l'app (User-Agent « LockerRoomiOS »).
# Au Canada, Apple interdit d'y vendre le Pro autrement que par ses achats integres : dans l'app, rien a acheter.
import contextvars as _cv  # noqa: E402
_IOS = _cv.ContextVar("lockerroom_ios", default=False)


def marquer_ios(oui):
    _IOS.set(bool(oui))


_API_REF = []
_MOMENT_ETAT = {"en_cours": False}


def forfaits_pro_cle():
    """Le forfait courant entre dans la cle du cache des breaks (un Gratuit ne recoit pas la reponse d'un Pro)."""
    try:
        import forfaits
        return bool(forfaits.est_pro())
    except Exception:
        return None


def vue_simulee():
    """10 nov 2026 (Mathieu : « une place dans admin ou je peux switcher de ma version a celle des users reguliers et Pro ») :
    l'admin voit l'app comme un utilisateur (« pro » ou « gratuit ») ; None = sa vraie vue. Posee par admin_vue (reserve au
    vrai admin), pour CETTE session du navigateur seulement ; jamais pour les taches de fond.
    15 nov 2026 (Mathieu : « faut tout le temps que je refresh, des fois ca refresh pas ; on met admin et on tombe sur pro ») :
    la vue etait gardee DANS le temoin de session ; une session « permanente » renvoie son temoin a CHAQUE reponse, alors une
    lecture partie juste avant le changement (Radar, accueil, sondage aux 10 s) revenait apres et remettait l'ancienne vue.
    La vue est maintenant gardee cote serveur, par session (sid) : rien dans le temoin, donc rien a ecraser."""
    try:
        from flask import has_request_context
        if has_request_context():
            v = _vues_lire().get(_vue_cle())
            return v if v in ("pro", "gratuit", "platine") else None
    except Exception:
        pass
    return None


_VUES = {"d": None}
_TRAFIC_PAUSE = {"jusqu": 0.0}     # 20 nov 2026 : eBay a dit 429 (trop de demandes de vues) -> pause d'une heure
_VUES_VERROU = threading.Lock()


def _vue_cle():
    from flask import session
    return str(session.get("sid") or session.get("compte") or "local")


def _vues_chemin():
    import comptes
    return os.path.join(comptes.DONNEES, "vues_admin.json")


def _vues_lire():
    if _VUES["d"] is None:
        try:
            with open(_vues_chemin(), encoding="utf-8") as f:
                _VUES["d"] = json.load(f) or {}
        except (OSError, ValueError):
            _VUES["d"] = {}
    return _VUES["d"]


def vue_poser(vue):
    """La vue de la session courante (« pro », « gratuit » ou None = admin), gardee sur le disque (un redemarrage la garde)."""
    with _VUES_VERROU:
        d = dict(_vues_lire())
        k = _vue_cle()
        if vue in ("pro", "gratuit", "platine"):
            d[k] = vue
        else:
            d.pop(k, None)
        _VUES["d"] = d
        try:
            tmp = _vues_chemin() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(tmp, _vues_chemin())
        except OSError:
            pass


def _vendeur_info(x):
    """11 nov 2026 (« capter tous les deals et encheres de petits vendeurs ») : le vendeur d'une annonce et s'il est « petit »
    (la meme regle que le chasseur de deals de l'admin : moins de deals.PETIT_VENDEUR evaluations), jamais un vendeur a
    risque (moins de 10 evaluations ou moins de 97 % positives : deals.vendeur_risque)."""
    import deals as _dv
    sc = x.get("vendeur_score")
    try:
        sc = int(sc) if sc not in (None, "") else None
    except (TypeError, ValueError):
        sc = None
    petit = sc is not None and sc < _dv.PETIT_VENDEUR and not _dv.vendeur_risque(x)
    return {"vendeur": x.get("vendeur") or None, "vendeur_score": sc, "petit_vendeur": petit}


def signaux_marche_actifs():
    """22 nov 2026 (Mathieu : « tout modifier pour qu'on soit safe le plus possible, et rester ultra performant ») : UN
    interrupteur (LR_SIGNAUX_MARCHE=0) coupe d'un geste tous les signaux de marche tires des ventes recoltees (Tendances
    « Au plus bas » / « A vendre » / « A acheter », la pastille « Vends » et « Garde-la » de l'inventaire, « Marche bas » du
    Radar, les notifications « Temps de vendre » et « Marche bas ») si eBay ou CompSniper le demande. Ces signaux ne
    viennent jamais de l'API eBay (licence §9.5 : pas de prix suggere a partir du contenu de l'API) : des ventes passees
    obtenues d'un tiers, montrees en ecarts % seulement, jamais un prix ni une annonce."""
    return os.environ.get("LR_SIGNAUX_MARCHE", "1") != "0"


def ebay_prix_actif(api=None):
    """27 oct 2026 - interrupteur du serveur (LOCKERROOM_EBAY_PRIX=0) : coupe d'un geste les fonctions de prix sur les
    ANNONCES eBay (deals, prix suggere d'une annonce, repere prix et comparables, « Mettre au prix du marche ») si eBay
    le demande (licence API §9.5) ou coupe nos cles. Valeur d'une carte, tendances, breaks, inventaire et comptoir
    continuent : ils ne dependent pas de l'API eBay.
    10 nov 2026 (Mathieu : « legaux a 100 % », choix 1) : juger le prix d'une ANNONCE eBay (deal, rabais, mise max, prix
    suggere, verdict de tes annonces, alertes de deals) = l'outil de prix que la licence reserve a l'accord ecrit d'eBay
    (§8.5 c, §9.5). Pour le lancement : l'ADMIN seulement. LR_PRIX_EBAY_PUBLIC=1 apres l'accord d'eBay."""
    if os.environ.get("LOCKERROOM_EBAY_PRIX", "1") == "0":
        return False
    if os.environ.get("LR_PRIX_EBAY_PUBLIC") == "1":
        return True
    if _platine():                               # 16 nov 2026 : la version Platine (voir _platine)
        return True
    if vue_simulee():
        return False
    try:
        import comptes
        if not comptes.MULTI:
            return True                         # le PC de Mathieu (une seule personne : l'admin)
        a = api or (_API_REF[0] if _API_REF else None)
        return bool(a is not None and a._est_admin())
    except Exception:
        return False


def _platine():
    """16 nov 2026 (Mathieu : « la version admin va devenir la version Platine, avec l'acces aux comps quand on aura une API
    commerciale officielle ; entrainer SlabIQ dans ma version admin pour que le lancement soit ultra facile ») : tout ce que
    l'admin voit des comps et des prix calcules passe par comps_permis / ebay_prix_actif ; un compte au forfait « platine »
    y a droit des que LR_PLATINE=1 (la licence obtenue). L'admin peut deja regarder l'app « comme un Platine »."""
    if vue_simulee() == "platine":
        return True
    try:
        import forfaits
        return forfaits.est_platine()
    except Exception:
        return False


def _engage(info):
    """18 nov 2026 : un forfait annuel encore dans ses 12 mois (pas annulable sans frais)."""
    f = str((info or {}).get("engagement_fin") or "")
    return (info or {}).get("forfait_plan") == "annuel" and (info or {}).get("forfait") == "pro" and f > datetime.now().strftime("%Y-%m-%d")


def _prix_annuel():
    try:
        import paiements
        return paiements.prix_affiche(paiements.prix_pro_annuel()) if paiements.prix_pro_annuel() else None
    except Exception:
        return None


def _payee(v):
    """Une vente eBay payee (ou sans information de paiement : les anciennes sources)."""
    st = str(v.get("statut_paiement") or "").upper()
    return not st or st in ("PAID", "FULLY_PAID", "PARTIALLY_REFUNDED", "COMPLETE", "COMPLETED")


def requete_comp(c):
    """La recherche d'une carte lue au scan (la meme que l'ecran : annee, joueur, set, parallele, /tirage, auto, note)."""
    c = c or {}
    par = str(c.get("parallele") or "")
    l = [c.get("annee"), c.get("joueur"), c.get("set_nom") if c.get("set_nom") and not re.search(r"young guns", par, re.I) else "",
         par, "/" + str(c["tirage"]) if c.get("tirage") else "", "auto" if c.get("auto") else "", c.get("grade") or ""]
    return re.sub(r"\s+", " ", " ".join(str(x) for x in l if x)).strip()[:200]


# 27 nov 2026, 22 h 38 : Comp rapide et la mediane 3 mois pour Pro (Mathieu : « on y va pour Pro, on doit jouer le plus possible sur la
# limite le temps de l'obtention de l'accord » ; « le prix des last comps de maniere zone grise avec eBay »). Le verrou des comps
# (comps_permis) reste ferme pour tout le reste ; seul l'appel de ces deux gestes l'ouvre, sur son propre fil, le temps de sa recherche.
_COMP_PRO = threading.local()


class _comp_pro_ouvert:
    def __enter__(self):
        _COMP_PRO.ok = True

    def __exit__(self, *a):
        _COMP_PRO.ok = False


def comps_permis(api=None):
    """10 nov 2026 (Mathieu : « pour les comps on va garder ca seulement admin, mettre le tout de cote pour la version
    officielle de lancement », « 100 % legale avec nos cles eBay ») : les ventes recoltees sur eBay (SoldComps, CompSniper,
    TheCardAPI, nos archives) et tout ce qu'on en tire (valeur d'une carte, gradations, tendances, pouls, valeur de la
    collection) : l'ADMIN seulement. Les taches de fond globales (chasseur de deals de l'admin, base des ventes) continuent.
    LR_COMPS_PUBLICS=1 pour les rouvrir a tous (seulement avec l'accord ecrit d'eBay ou une source sous licence)."""
    if os.environ.get("LR_COMPS_PUBLICS") == "1":
        return True
    if getattr(_COMP_PRO, "ok", False):
        return True
    if _platine():
        return True
    if vue_simulee():
        return False
    try:
        import comptes
        if not comptes.MULTI or not comptes.courant():
            return True                         # le PC de Mathieu, ou une tache de fond sans compte (admin)
        a = api or (_API_REF[0] if _API_REF else None)
        return bool(a is not None and a._est_admin())
    except Exception:
        return False


def prix_annonces_permis():
    """10 nov 2026 (Mathieu : « assure-toi qu'on soit legaux a 100 % ») : licence de l'API eBay §9.5 (« utiliser le
    contenu eBay, seul ou avec de l'information de tiers, pour suggerer ou modeliser des prix » : interdit sans accord
    ecrit). Aucun prix, repere ou mediane n'est calcule a partir des ANNONCES lues par l'API. Les annonces restent
    montrees telles quelles (permis : chercher et parcourir les annonces). LR_PRIX_ANNONCES=1 seulement avec l'accord."""
    return os.environ.get("LR_PRIX_ANNONCES") == "1"


def est_ios():
    return _IOS.get()


def _niveau(resume, info):
    """bronze (gratuit) | silver (forfait intermediaire, plus tard) | gold (Pro, essai, offert, app locale)."""
    f = str((info or {}).get("forfait") or "").lower()
    if f in ("silver", "argent", "collector"):
        return "silver"
    return "gold" if (resume or {}).get("pro") else "bronze"

LIER = {}          # 28 oct 2026 : jetons a usage unique pour relier eBay depuis l'app iPhone (jeton -> (compte, le))

STUDIO_V = 4                         # 14 dec 2026 : 2 mm nets autour de la carte (18 nov : plus d'air) ; meme nombre que l'app
# 3 nov 2026 (Mathieu : « COSMIC » et « BEAM » affiches comme joueurs) : des mots de sets et d'inserts qui ne sont jamais un nom
_MOTS_INSERTS = set("""cosmic planetary pursuit sun moon chrome refractor prizm mosaic select optic sapphire update heritage stadium club
team beam finest bowman draft topps panini donruss contenders certified spectra immaculate national treasures flawless obsidian
phoenix revolution absolute elite prestige score leaf upper deck series signature signatures autograph autographs auto rookie
rookies future watch young guns canvas exclusives high gloss clear cut black white borderless splendor allure ice metal universe
platinum premier artifacts credentials tableau ultimate collection sp authentic spx parkhurst o-pee-chee opc fleer skybox
galaxy galactic cosmos stars star legends legend inception dynasty archives gallery tribute museum diamond kings""".split())


def _nom_majuscules(titre):
    """Le premier « Prenom Nom » (2-3 mots qui commencent par une majuscule) qui n'est ni un set, ni un insert, ni une equipe."""
    import cartes_match as _cm
    if _cm._EQUIPES_MOTS["t"] is None:
        _cm._EQUIPES_MOTS["t"] = _cm._mots_equipes()
    exclus = _MOTS_INSERTS | _cm._EQUIPES_MOTS["t"] | set(getattr(_cm, "GENERIQUES", set())) | set(getattr(_cm, "VIDES", set())) | \
        {"psa", "bgs", "sgc", "cgc", "tag", "rc", "gem", "mint", "nm", "mt", "ssp", "sp", "auto", "patch", "jersey", "lot"}
    mots = re.findall(r"[A-Za-z][A-Za-z'.\-]*", str(titre or ""))
    seq = []
    for m in mots + ["."]:
        ok = m[:1].isupper() and len(m) > 1 and m.lower().strip(".") not in exclus
        if ok:
            seq.append(m)
            continue
        if len(seq) >= 2:
            return " ".join(seq[:3]).lower()
        seq = []
    return None
_RE_RELIQUE = re.compile(r"patch|relic|jersey|memorabilia|swatch|game[- ]used|game[- ]worn|patch-?tacular|materials?\b|threads|fabric", re.I)          # 31 oct 2026 : version du recadrage studio (2 : cartes couchees reconnues, carte centree)


LIQUIDER_J, LIQUIDER_TOUT_J = 60, 90
# 24 nov 2026 (Mathieu, devant « To clear 186 » : « ca me semble enorme ; pour les cartes sous 20 $ le clear fait du sens
# (envoyees en consignation, genre), mais pour les cartes plus cheres je crois que simplement revoir le prix aiderait, car on
# a encore de la place pour jouer ») : une annonce sans interet de MOINS de 20 $ est « a liquider » ; a 20 $ et plus, elle
# est « a ajuster » (le prix a revoir). Les deux reposent sur les jours en ligne, les suivis et les vues de SES annonces :
# rien n'est tire des ventes, donc permis a tous les forfaits. Et une annonce populaire n'est jamais ni l'une ni l'autre
# (avant : 95 jours en ligne avec 3 suivis = « populaire » ET « a liquider »).
LIQUIDER_PRIX = 20.0


def popularite(cartes, maint=None):
    """31 oct 2026 - l'interet des acheteurs pour TES annonces eBay : les suivis (« j'aime » / watchers) et les vues (30 j).
    Populaires : 2 suivis et plus, ou deux fois plus de vues que tes annonces typiques (30 vues minimum).
    A liquider (23 nov 2026, Mathieu devant « 80 a liquider » : « 30 jours c'est peu ; si pas de watchers, peu ou pas de views,
    ou 90 jours affiche : ca semble etre une carte sans interet ») : en ligne depuis 90 jours ou plus ; ou depuis 60 jours ou plus
    avec 0 suivi et peu de vues (moins de la moitie du typique) ou vues inconnues. Avant : 30 jours.
    Aucune annonce en ligne : None (l'ecran garde « Se vend en » et « Dorment »)."""
    maint = maint or datetime.now()
    l = [x for x in cartes if x.get("statut") == "Listée" and x.get("item_number")
         and not (x.get("debut") and str(x["debut"])[:19] > maint.isoformat()[:19])]
    if not l:
        return {"populaires": None, "liquider": None, "ajuster": None, "populaires_ids": [], "liquider_ids": [], "ajuster_ids": []}
    vues = sorted(int(x["vues"]) for x in l if x.get("vues") is not None)
    med = statistics.median(vues) if len(vues) >= 3 else None
    def age(x):
        try:
            return (maint - datetime.fromisoformat(str(x.get("debut") or x.get("cree_le"))[:19].replace("Z", ""))).days
        except (TypeError, ValueError):
            return None
    def pop(x):
        w, v = int(x.get("watchers") or 0), x.get("vues")
        return w >= 2 or (v is not None and med is not None and v >= 30 and v >= 2 * med)
    pops = sorted((x for x in l if pop(x)), key=lambda x: (-(int(x.get("watchers") or 0)), -(int(x.get("vues") or 0))))
    def froid(x):
        a, v = age(x), x.get("vues")
        if a is None:
            return False
        if a >= LIQUIDER_TOUT_J:
            return True
        if a < LIQUIDER_J or int(x.get("watchers") or 0) > 0:
            return False
        return v is None or med is None or v < max(10, med / 2)
    def prix(x):
        try:
            return float(x.get("prix_demande") or 0)
        except (TypeError, ValueError):
            return 0.0
    froides = sorted((x for x in l if froid(x) and not pop(x)), key=lambda x: -(age(x) or 0))
    liq = [x for x in froides if prix(x) < LIQUIDER_PRIX]            # sans prix connu : comme avant, a liquider
    ajuster = [x for x in froides if prix(x) >= LIQUIDER_PRIX]       # le prix a revoir (la plus vieille d'abord)
    # 21 nov 2026 (Mathieu : « pourquoi ca dit 78 si j'en compte seulement 40 ? ») : la tuile comptait tout, mais la liste
    # s'arretait a 40 : le chiffre et la liste disent maintenant la meme chose
    return {"populaires": len(pops), "liquider": len(liq), "populaires_ids": [x["id"] for x in pops[:1500]],
            "liquider_ids": [x["id"] for x in liq[:1500]], "vues_mediane": med,
            "ajuster": len(ajuster), "ajuster_ids": [x["id"] for x in ajuster[:1500]], "liquider_prix": LIQUIDER_PRIX,
            "top": ({"id": pops[0]["id"], "joueur": pops[0].get("joueur"),
                     "watchers": int(pops[0].get("watchers") or 0), "vues": pops[0].get("vues")} if pops else None)}


def effacer_compte(cid):
    """3 nov 2026 (revue de securite) : TOUT ce qui part avec un compte, quel que soit le chemin (dans l'app, avis eBay) :
    l'abonnement Stripe annule, l'acces Apple retire, ses exemples d'entrainement, puis son dossier et ceux des anciens
    comptes relies qui renvoyaient vers lui (sinon une reconnexion les rouvrait)."""
    import comptes
    import paiements
    ix = {c: (comptes.info(c) or {}) for c in comptes.lister()}
    groupe = [cid] + [c for c in ix if c != cid and comptes.resoudre(c) == cid]
    for c in groupe:
        info = ix.get(c) or {}
        if info.get("stripe_abonnement"):        # 3 nov 2026 (revue) : meme impaye ou incomplet, on l'annule
            try:
                paiements._appel("DELETE", "subscriptions/" + str(info["stripe_abonnement"]))
            except Exception as e:
                try:
                    import admin
                    admin.noter_erreur("compte_supprimer stripe", e)
                except Exception:
                    pass
        if info.get("apple_rt"):                 # 27 oct 2026 : Sign in with Apple -> acces retire chez Apple aussi
            try:
                import auth_tiers
                auth_tiers.revoquer_apple(comptes.dechiffrer(info["apple_rt"]))
            except Exception as e:
                try:
                    import admin
                    admin.noter_erreur("compte_supprimer apple", e)
                except Exception:
                    pass
        try:                                       # 3 nov 2026 : ses exemples de la banque d'entrainement aussi
            import entrainement
            entrainement.retirer_compte(c)
        except Exception as e:
            print("Entrainement (compte supprime) : " + repr(e), flush=True)
        # 3 nov 2026 (revue de securite) : ce qu'il a laisse dans les fichiers partages (messages, vendeurs perso, votes)
        for nom, f in (("demandes", lambda: __import__("demandes").retirer_compte(c)),
                       ("vendeurs perso", lambda: __import__("deals").regler_vendeurs_perso(c, [])),
                       ("votes", lambda: __import__("cartes_match").retirer_votant(c))):
            try:
                f()
            except Exception as e:
                print(f"Compte supprime ({nom}) : " + repr(e), flush=True)
    for c in groupe[1:] + [cid]:
        comptes.supprimer(c)
    return groupe

AFFICHER_APRES_J = 90                  # 5 nov 2026 : en stock depuis plus de 3 mois -> « A mettre sur eBay »


RABAIS_ANNONCES = 0.10          # 8 nov 2026 : sans vente, le prix suggere = la mediane des annonces pareilles moins 10 %


def _bb_resume(f, k, n):
    """Une ligne de joueur de baseball pour les ecrans (13 nov 2026). Stat de la derniere saison : frappeur (circuits, OPS)
    ou lanceur (manches, retraits au baton, MPM)."""
    import mlb
    f = f or {}
    der = (f.get("par_saison") or [{}])[-1] if f.get("par_saison") else {}
    tc = f.get("trophees_c") or {}
    ligne = None
    if der:
        if f.get("lanceur"):
            ligne = {"s": der.get("s"), "ip": der.get("ip"), "so": der.get("so_l"), "era": der.get("era")}
        else:
            ligne = {"s": der.get("s"), "hr": der.get("hr"), "ops": der.get("ops"), "ab": der.get("ab")}
    return {"nom": f.get("nom") or k.title(), "ventes": n, "equipe": f.get("equipe"), "pos": f.get("pos"), "lanceur": f.get("lanceur"),
            "niveau": f.get("niveau"), "recrue": bool(f) and mlb.recrue(f), "prospect": bool(f) and mlb.prospect(f),
            "vedette": bool(tc.get("mvp") or tc.get("cy") or f.get("hof") or (tc.get("etoile") or 0) >= 3),
            "trophees": {kk: v for kk, v in tc.items() if kk in ("mvp", "cy", "recrue", "etoile", "ws", "hof")}, "ligne": ligne, "fiche": bool(f)}


_IQB_FICHIER = os.path.join(DOSSIER, "cache_iq_break.json")
_IQB_VERROU = threading.Lock()


def _iq_break_lire(ck):
    """16 nov 2026 : le SlabIQ de chaque joueur d'un produit (break), garde sur le disque par produit et version du modele."""
    try:
        with open(_IQB_FICHIER, encoding="utf-8") as f:
            d = json.load(f)
        e = d.get(f"{ck[0]}|{ck[1]}") or {}
        return {j: tuple(v) for j, v in e.items() if isinstance(v, list) and len(v) == 4}
    except (OSError, ValueError):
        return {}


def _iq_break_ecrire(ck, cache):
    try:
        with _IQB_VERROU:
            try:
                with open(_IQB_FICHIER, encoding="utf-8") as f:
                    d = json.load(f)
            except (OSError, ValueError):
                d = {}
            pre = f"{ck[0]}|"
            d = {k: v for k, v in d.items() if not k.startswith(pre)}       # une seule version du modele par produit
            d[f"{ck[0]}|{ck[1]}"] = {j: list(v) for j, v in cache.items()}
            tmp = _IQB_FICHIER + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(tmp, _IQB_FICHIER)
    except OSError as e:
        print("Cache SlabIQ break : " + repr(e)[:120], flush=True)


# 21 nov 2026 (soir) : le signal « A acheter » n'est PAS prouve. Rejoue sur la MEME carte exacte (ce qu'on achete vraiment), un
# creux de -30 % et plus gagne 45-50 % du temps apres 15 % de frais, gain net median ~0 % (hasard : 25 %) ; avec 5 ventes et plus
# pour mesurer le creux, ce n'est pas mieux que le hasard. Les 65-80 % mesures sur le marche du JOUEUR venaient du melange de
# cartes differentes. Mathieu : « un reel avantage mesurable et prouve, sinon on attend ». Donc : rien de public (ni liste, ni
# Radar, ni fiche) tant que ce n'est pas prouve ; l'admin continue de voir la liste « a l'essai ».
ACHAT_PROUVE = False
# 23 nov 2026 (Mathieu : « oui, enleve si ce n'est plus bon ») : le signal « A vendre » (marche du joueur a un sommet) tenait a 59-73 %
# quand on comparait au prix QUI DECLENCHE le signal ; contre le prix reel des 14 jours suivants, 51-52 % : une illusion (la hausse
# etait surtout une vente chanceuse ; docs/RECHERCHE_MODELE_22NOV.md). Tant que ce n'est pas prouve au prix reel : plus de pastille
# « Vends » dans l'inventaire, plus de notification « Temps de vendre », plus de liste « A vendre » dans Tendances ni dans la fiche.
# Le mecanisme reste pret (VENTE_PROUVEE = True le rallume). Le FAIT, lui, reste vrai et se montre comme « Au plus bas » :
# Tendances garde une liste « Au plus haut » (marche_joueurs.liste_haut), sans conseil, sans barres et sans preuve.
VENTE_PROUVEE = False
_ACH_RADAR = {"le": 0.0, "v": {}}
_VEN_NOMS = {"le": 0.0, "v": {}}


def a_vendre_noms():
    """22 nov 2026 (Mathieu : « dans l'inventaire, ce qui n'est pas encore en vente : une petite pastille verte Sell ; un toucher
    montre le graphique ») : {joueur en minuscules: {ecart_pct, courbe, haut_depuis_j}} des joueurs de la liste « A vendre » de
    Tendances (marche_joueurs : marche a un sommet). Le meme pour tous ; 10 min. Des ecarts en %, jamais un prix."""
    A = _VEN_NOMS
    if not VENTE_PROUVEE or not signaux_marche_actifs():
        return {}
    if time.time() - A["le"] < 600:
        return A["v"]
    A["le"] = time.time()
    try:
        import marche_joueurs
        A["v"] = {str(x["nom"]).lower(): {"ecart_pct": x.get("vs_mediane_pct"), "courbe": x.get("courbe"), "haut_depuis_j": x.get("haut_depuis_j")}
                  for x in marche_joueurs.liste("vendre", 400)}
    except Exception as e:
        print("A vendre (inventaire) : " + repr(e)[:160], flush=True)
    return A["v"]



def a_acheter_noms():
    """21 nov 2026 : {joueur en minuscules: ecart % vs sa normale de 12 mois} des joueurs « A acheter » (marche_joueurs), avec le
    meme filtre que la page Tendances : suivi par l'Indice, PAS en creux sur la glace, cote A ou B. Le meme pour tous ; 10 min."""
    A = _ACH_RADAR
    if not ACHAT_PROUVE or not signaux_marche_actifs():
        return {}
    if time.time() - A["le"] < 600:
        return A["v"]
    A["le"] = time.time()                      # un seul calcul a la fois ; en cas d'erreur, l'ancienne liste reste
    try:
        import marche_joueurs, indice_joueurs, bareme_iq as _bq
        I = {str(n).lower(): (n, w) for n, w in ((indice_joueurs.lire() or {}).get("indice") or {}).items()}
        out = {}
        for x in marche_joueurs.liste("acheter", 200):
            nv = I.get(str(x["nom"]).lower())
            if not nv:
                continue
            past = nv[1].get("pastilles") or []
            if not nv[1].get("actif") or "en_creux" in past:
                continue
            c = nv[1].get("criteres") or {}
            note = _bq.note_joueur(nv[0], c, recrue=float(c.get("recrue") or 0) >= 90)[0]
            if "en_feu" in past:
                note = _bq.cran(note, 1)                       # 30 nov 2026 : un vrai demi-cran (B -> B+)
            if str(_bq.lettre_joueur(note) or "E")[:1] in ("A", "B"):
                out[str(nv[0]).lower()] = x.get("vs_mediane_pct")
        A["v"] = out
    except Exception as e:
        print("A acheter (Radar) : " + repr(e)[:160], flush=True)
    return A["v"]


def _decalage_serveur():
    """4 dec 2026 (Mathieu : « updated 13:22 ? je suis a l'heure de l'Est ») : le serveur de Render est a l'heure UTC et ses dates
    sont ecrites sans fuseau. L'ecran recoit le decalage du serveur (minutes, 0 sur Render) et les affiche a l'heure de
    l'appareil (tServeur dans l'ecran). Rien ne change dans les donnees gardees."""
    try:
        return int(datetime.now().astimezone().utcoffset().total_seconds() // 60)
    except Exception:
        return None


class Api:
    def __init__(self, chemin_db=None):
        _API_REF[:] = [self]                 # 10 nov 2026 : ebay_prix_actif() sait si c'est l'admin
        self._chemin_fixe = chemin_db            # tests : base imposee
        import comptes
        if chemin_db or not comptes.MULTI or comptes.courant():   # 20 nov 2026 : en ligne, chaque base se cree avec son compte
            with _verrou:
                _connecter(self.chemin_db).close()

    @property
    def chemin_db(self):
        return self._chemin_fixe or chemin_db_env()

    def _db(self):
        return _connecter(self.chemin_db)

    # -- reglages ------------------------------------------------------------------------
    # 24 nov 2026 (vitesse ; lu dans les piles du serveur : 3 Radars lents sur 10 etaient pris dans reglages_lire). Les reglages
    # sont lus des dizaines de fois par Radar (pays, provenance, alarmes, chasses, chaque recherche...), et CHAQUE lecture
    # ouvrait la base du compte sous le verrou commun a tout le serveur (et relisait le logo pour en faire l'empreinte). Ils
    # sont maintenant gardes 2 secondes par base ; toute ecriture (reglages_sauver, logo_sauver) vide la garde tout de suite.
    _REGL = {}
    REGL_S = 30.0         # 28 nov 2026 (nuit) : un seul processus et toute ecriture vide la garde : 30 s sans risque

    def _reglages_oublier(self):
        Api._REGL.pop(self.chemin_db, None)

    def reglages_lire(self):
        import copy
        ch_ = self.chemin_db
        g_ = Api._REGL.get(ch_)
        if g_ and time.monotonic() - g_[0] < Api.REGL_S:
            return copy.deepcopy(g_[1])
        r = self._reglages_lire0()
        if len(Api._REGL) > 400:
            Api._REGL.clear()
        Api._REGL[ch_] = (time.monotonic(), copy.deepcopy(r))
        return r

    def _reglages_lire0(self):
        r = dict(REGLAGES_DEFAUT)
        with _verrou:
            c = self._db()
            try:
                for k, v in c.execute("SELECT k, v FROM reglages"):
                    if k in REGLAGES_DEFAUT:
                        r[k] = json.loads(v)
                    elif k == "logo":                      # l'image reste a part (logo_lire) : juste sa version
                        r["logo_v"] = hashlib.md5(v.encode()).hexdigest()[:10]
            finally:
                c.close()
        r.setdefault("logo_v", "")
        # 30 oct 2026 : un modele jamais touche (ancien defaut 30 g, sans dimensions) prend le colis Expedited Lite
        m = r.get("modele_annonce")
        if isinstance(m, dict) and int(float(m.get("poids_g") or 0)) == 30 and not any(m.get(k) for k in ("longueur_cm", "largeur_cm", "hauteur_cm")):
            import annonces
            r["modele_annonce"] = {**m, "poids_g": annonces.LITE["poids_g"],
                                   **dict(zip(("longueur_cm", "largeur_cm", "hauteur_cm"), annonces.LITE["dims"]))}
        # 24 oct 2026 - heberge : la campagne eBay Partner Network est celle de SlabCoach (serveur), pour tous les clients
        epn = re.sub(r"\D", "", os.environ.get("LOCKERROOM_EPN_CAMPID") or "")
        if epn:
            r["epn_campid"] = epn
        return r

    # -- taux de change du jour (24 oct 2026) : Banque du Canada, garde 12 h ; repli 0,70 ---------------
    _TAUX = {"c": None, "lu": 0.0, "fond": False}

    @staticmethod
    def _taux_lire_bdc(chemin, ancien):
        try:
            import urllib.request
            req = urllib.request.Request("https://www.bankofcanada.ca/valet/observations/FXUSDCAD/json?recent=1",
                                         headers={"User-Agent": "SlabCoach"})
            with reseau.ouvrir(req, timeout=8) as r:
                d = json.loads(r.read())
            obs = (d.get("observations") or [])[-1]
            usd_cad = float(obs["FXUSDCAD"]["v"])                    # 1 $ US = x $ CA
            c = {"usd": round(1 / usd_cad, 4), "date": obs.get("d"), "source": "Banque du Canada",
                 "lu": datetime.now().timestamp()}
        except Exception:
            # 4 nov 2026 (vitesse) : en panne, on garde l'ancien taux et on reessaie dans une heure (plus 8 s a chaque appel)
            c = dict(ancien or {"usd": 0.70, "date": None, "source": "approximatif"}, lu=datetime.now().timestamp() - 11 * 3600)
        try:
            tmp = chemin + ".%d.tmp" % os.getpid()
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(c, f)
            os.replace(tmp, chemin)
        except OSError:
            pass
        return c

    def taux_change(self):
        """{"usd": 0.70, "date": "2026-10-23", "source": "Banque du Canada"} : 1 $ CA = usd $ US.
        4 nov 2026 (vitesse) : garde en memoire ; perime -> l'ancien tout de suite et la Banque du Canada relue en fond."""
        import comptes
        T = Api._TAUX
        chemin = os.path.join(comptes.DONNEES, "taux_change.json")
        maint = datetime.now().timestamp()
        c = T["c"] if T["c"] and maint - T["lu"] < 300 else None
        if c is None:
            try:
                with open(chemin, encoding="utf-8") as f:
                    c = json.load(f)
            except (OSError, ValueError):
                c = None
            if c:
                T.update(c=c, lu=maint)
        if c and maint - float(c.get("lu", 0)) < 12 * 3600:
            return c
        if c:                                                         # perime : relu en fond, l'ancien en attendant
            if not T["fond"]:
                T["fond"] = True

                def fond():
                    try:
                        T.update(c=Api._taux_lire_bdc(chemin, c), lu=datetime.now().timestamp())
                    finally:
                        T["fond"] = False
                threading.Thread(target=fond, daemon=True).start()
            return c
        c = Api._taux_lire_bdc(chemin, None)
        T.update(c=c, lu=maint)
        return c

    # -- forfait et abonnement Pro (24 oct 2026, Stripe : voir paiements.py) --------------------
    def forfait(self):
        """Ce que voit le client : son forfait, ses photos du mois, le prix du Pro. Jamais une cle."""
        import comptes
        import paiements
        multi = bool(comptes.MULTI and comptes.courant())
        info = comptes.info(comptes.courant()) if multi else {}
        try:
            photos = vision.statut()
        except Exception:
            photos = {}
        try:
            prix = paiements.prix_affiche()
        except Exception:
            prix = None
        import forfaits
        import ventes_communaute
        adm_c = self._est_admin_compte()
        # 9 nov 2026 : un compte qui vient d'etre cree (30 min) : l'app demande s'il y en a deja un sur un autre appareil
        try:
            neuf = bool(multi and info.get("cree_le") and datetime.now() - datetime.fromisoformat(str(info["cree_le"])[:19]) < timedelta(minutes=30)
                        and not info.get("identites_reliees_vu") and not info.get("demo"))      # 23 nov 2026 : jamais au compte demo (l'equipe d'Apple)
        except ValueError:
            neuf = False
        try:                                      # 24 nov 2026 : « Noter sur l'App Store » seulement si l'app y est publiee
            import avis_app
            app_store = avis_app.en_ligne()
        except Exception:
            app_store = False
        return {**forfaits.resume(), "app_store": app_store, "decalage_min": _decalage_serveur(), "multi": multi, "compte_neuf": neuf, "admin": self._est_admin(), "admin_reel": self._est_admin(reel=True), "vue": vue_simulee() or "admin", "comps": comps_permis(self), "admin_a_verifier": adm_c and not self._est_admin(),
                "admin_verif_active": adm_c and comptes.MULTI and self._admin_verif_possible(), "communaute": ventes_communaute.actif(),
                # 27 oct 2026 - revue legale : logos et photos de la LNH = marques et contenu de la LNH (conditions : usage
                # non commercial) -> coupes par defaut ; seulement avec une licence (LOCKERROOM_LOGOS_LNH=1)
                "logos_lnh": os.environ.get("LOCKERROOM_LOGOS_LNH") == "1",
                "username": info.get("username") if multi else None,           # 26 oct 2026 : « Bonjour ... » sur l'accueil
                "forfait": (info.get("forfait") or "gratuit") if multi else "pro",
                "statut": info.get("forfait_statut") or "", "fin": info.get("forfait_fin"),
                "annule": bool(info.get("forfait_annule")), "client": bool(info.get("stripe_client")),
                "paiements": paiements.actif(), "mode_paiement": paiements.mode(), "prix": prix,
                "prix_annuel": _prix_annuel(), "plan": info.get("forfait_plan") or "mensuel",
                "engage": _engage(info), "engagement_fin": info.get("engagement_fin"), "annulation_demandee": bool(info.get("annulation_demandee")),
                "photos_mois": photos.get("ce_mois"), "photos_limite": photos.get("limite"),
                "gratuit_photos": vision.QUOTA_GRATUIT, "photos_pro": vision.QUOTA_PRO, "ios": est_ios(), "demo": bool(info.get("demo")),
                "push": __import__("apns").actif(),
                # 26 oct 2026 (Mathieu : « bronze pour la version de base, gold pour Pro, eventuellement silver ») :
                # la couleur du logo et du badge ; « silver » est pret pour un futur forfait intermediaire
                "niveau": _niveau(forfaits.resume(), info)}

    # -- 26 oct 2026 : app iPhone ---------------------------------------------------------------------------------
    def push_enregistrer(self, jeton, plateforme="ios"):
        """Le jeton de notifications de cet iPhone (l'utilisateur a accepte), garde dans SON compte."""
        jeton = re.sub(r"[^0-9a-fA-F]", "", str(jeton or ""))[:200]
        if len(jeton) < 32:
            return {"ok": False, "erreur": "Jeton invalide"}
        with _verrou:
            c = self._db()
            try:
                c.execute("CREATE TABLE IF NOT EXISTS push_jetons (jeton TEXT PRIMARY KEY, plateforme TEXT, le TEXT)")
                c.execute("INSERT OR REPLACE INTO push_jetons VALUES (?,?,?)", (jeton, str(plateforme or "ios")[:10], _maintenant()))
                c.commit()
            finally:
                c.close()
        try:                                       # un iPhone ajoute depuis une session admin confirmee devient de confiance
            import comptes
            if comptes.MULTI and self._est_admin_compte() and self._admin_verifie():
                self._jetons_admin(ajouter=jeton)
        except Exception:
            pass
        return {"ok": True}

    def essai_rappel(self, maint=None, heure=None):
        """2 dec 2026 (Mathieu : « go » sur « Vendre comme les meilleurs ») : la veille de la fin de l'essai Pro, UNE
        notification sur ses iPhone (17 % des abonnes passent au payant parce que l'essai se termine, Adapty 2026). Une seule
        fois par compte, entre 30 h et 6 h avant la fin, le jour seulement (10 h a 20 h, heure de Toronto). Honnete : ce qu'il
        garde, et que rien ne se facture tout seul."""
        import comptes
        import forfaits
        cid = comptes.courant()
        if not cid:
            return {"ok": True, "envoyee": False, "raison": "local"}
        e = forfaits.etat(cid)
        if not e.get("essai") or not e.get("essai_fin"):
            return {"ok": True, "envoyee": False, "raison": "pas en essai"}
        info = comptes.info(cid) or {}
        if info.get("essai_rappel_le"):
            return {"ok": True, "envoyee": False, "raison": "deja envoye"}
        reste_h = (datetime.fromisoformat(e["essai_fin"]) - (maint or datetime.now())).total_seconds() / 3600
        if not 6 <= reste_h <= 30:
            return {"ok": True, "envoyee": False, "raison": "pas la veille"}
        if heure is None:
            try:
                from zoneinfo import ZoneInfo
                heure = datetime.now(ZoneInfo("America/Toronto")).hour
            except Exception:
                heure = (datetime.utcnow() - timedelta(hours=5)).hour
        if not 10 <= heure < 20:
            return {"ok": True, "envoyee": False, "raison": "nuit"}
        en = (self.reglages_lire().get("langue") or "fr") == "en"
        titre = "Your Pro trial ends tomorrow" if en else "Ton essai Pro finit demain"
        texte = ("Your inventory stays yours. Keep the full Radar and unlimited listings with Pro." if en else
                 "Ton inventaire reste à toi. Garde le Radar complet et les annonces illimitées avec le Pro.")
        n = self._push(titre, texte, {"lien": "#pro"})
        comptes.maj(cid, essai_rappel_le=_maintenant())     # une seule fois, meme sans iPhone relie (pas de relance chaque heure)
        return {"ok": True, "envoyee": n > 0, "appareils": n}

    def push_essai(self):
        """24 nov 2026 (Mathieu : « toujours pas recu de notifications ») : une notification d'essai sur les iPhone de CE compte,
        et, si elle ne part pas, POURQUOI : le serveur n'est pas branche a Apple, aucun iPhone n'a accepte, ou Apple refuse.
        Le detail technique (variables, reponse d'Apple) ne va qu'au vrai admin."""
        import apns
        admin = self._est_admin(reel=True)
        with _verrou:
            c = self._db()
            try:
                c.execute("CREATE TABLE IF NOT EXISTS push_jetons (jeton TEXT PRIMARY KEY, plateforme TEXT, le TEXT)")
                nb = c.execute("SELECT COUNT(*) FROM push_jetons").fetchone()[0]
            finally:
                c.close()
        if not apns.actif():
            manque = [k for k in ("APNS_KEY_ID", "APNS_TEAM_ID", "APNS_KEY") if not os.environ.get(k)]
            return {"ok": False, "cause": "serveur", "appareils": nb, "erreur": "Les notifications ne sont pas encore branchées.",
                    "detail": ("Render : il manque " + ", ".join(manque)) if admin else None}
        if not nb:
            return {"ok": False, "cause": "appareil", "appareils": 0, "erreur": "Cet iPhone n'a pas encore accepté les notifications."}
        apns.DERNIER.clear()
        n = self._push("SlabCoach", "Les notifications marchent sur cet iPhone.", {"lien": "#notifs"})
        d = dict(apns.DERNIER)
        if not n and d.get("code") == 0 and str(d.get("texte") or "").startswith("APNS_KEY"):
            # 25 nov 2026 : la cle collee dans Render ne se lit pas : c'est le serveur, pas Apple ; dit au compte admin
            return {"ok": False, "cause": "serveur", "appareils": nb, "envoyees": 0, "erreur": "Les notifications ne sont pas encore branchées.",
                    "detail": ("Render : " + d["texte"]) if (admin or self._est_admin_compte()) else None}
        return {"ok": n > 0, "cause": None if n else "apple", "appareils": nb, "envoyees": n,
                "erreur": None if n else "Apple a refusé l'envoi.",
                "detail": (f"Apple {d.get('code')} : {d.get('texte')}" if admin and not n and d else None)}

    def _push(self, titre, texte, donnees=None):
        """Envoie a tous les iPhone du compte courant ; oublie les jetons perimes."""
        import apns
        if not apns.actif():
            return 0
        with _verrou:
            c = self._db()
            try:
                c.execute("CREATE TABLE IF NOT EXISTS push_jetons (jeton TEXT PRIMARY KEY, plateforme TEXT, le TEXT)")
                jetons = [r[0] for r in c.execute("SELECT jeton FROM push_jetons")]
            finally:
                c.close()
        n, perimes = 0, []
        for j in jetons:
            r = apns.envoyer(j, titre, texte, donnees)
            n += r == "ok"
            if r == "perime":
                perimes.append(j)
        if perimes:
            with _verrou:
                c = self._db()
                try:
                    c.executemany("DELETE FROM push_jetons WHERE jeton=?", [(j,) for j in perimes])
                    c.commit()
                finally:
                    c.close()
        return n

    def compte_supprimer(self, confirmation=None):
        """Apple 5.1.1(v) : supprimer son compte DANS l'app. Annule l'abonnement Stripe, efface tout son dossier
        (base, jetons eBay chiffres, reglages) ; ses ventes partagees anonymement restent anonymes."""
        import comptes
        cid = comptes.courant() if comptes.MULTI else None
        if not cid:
            return {"ok": False, "erreur": "Rien à supprimer sur ce PC"}
        if str(confirmation or "").strip().upper() not in ("SUPPRIMER", "DELETE"):
            return {"ok": False, "erreur": "Écris SUPPRIMER pour confirmer"}
        effacer_compte(cid)
        return {"ok": True, "deconnecter": True}

    def abonnement_payer(self, plan="mensuel"):
        import comptes
        import paiements
        cid = comptes.courant() if comptes.MULTI else None
        if est_ios():
            return {"ok": False, "erreur": "Non disponible dans l’app iPhone"}
        if not cid:
            return {"ok": False, "erreur": "Le forfait Pro se prend dans la version en ligne"}
        e = comptes.info(cid) or {}
        if e.get("forfait") == "pro" and (e.get("stripe_abonnement") or e.get("forfait_source") == "apple"):   # pas un 2e abonnement
            return {"ok": False, "erreur": "Ton forfait Pro est déjà actif : gère-le dans « Gérer mon abonnement »", "deja_pro": True}
        try:
            return {"ok": True, "url": paiements.creer_paiement(cid, e.get("stripe_client"), plan="annuel" if plan == "annuel" else "mensuel")}
        except paiements.Erreur as e:
            return {"ok": False, "erreur": str(e)}

    def abonnement_gerer(self):
        import comptes
        import paiements
        cid = comptes.courant() if comptes.MULTI else None
        if est_ios():
            return {"ok": False, "erreur": "Non disponible dans l’app iPhone"}
        if cid and (comptes.info(cid) or {}).get("forfait_source") == "apple":
            return {"ok": False, "erreur": "Ton Pro est pris avec ton identifiant Apple : gère-le dans Réglages de l’iPhone › ton nom › Abonnements"}
        e = (comptes.info(cid) or {}) if cid else {}
        try:
            return {"ok": True, "url": paiements.portail(e.get("stripe_client"), engage=_engage(e))}
        except paiements.Erreur as e:
            return {"ok": False, "erreur": str(e)}

    def abonnement_annuler_demande(self, confirmer=False):
        """18 nov 2026 : forfait annuel (engagement de 12 mois) : annuler se demande ; les frais (le rabais deja recu) sont
        calcules ici et montres AVANT ; la demande arrive a l'admin, qui annule et facture dans Stripe."""
        import comptes
        import demandes
        import paiements
        cid = comptes.courant() if comptes.MULTI else None
        e = (comptes.info(cid) or {}) if cid else {}
        if not _engage(e):
            return {"ok": False, "erreur": "Pas d'engagement en cours : annule dans « Gérer mon abonnement »"}
        try:
            pm = (paiements.prix_affiche() or {}).get("montant") or 0
            pa = (paiements.prix_affiche(paiements.prix_pro_annuel()) or {}).get("montant") or 0
        except Exception:
            pm = pa = 0
        try:
            debut = datetime.fromtimestamp(int(e.get("forfait_debut")))
            mois = max(1, (datetime.now().year - debut.year) * 12 + datetime.now().month - debut.month + (1 if datetime.now().day >= debut.day else 0))
        except (TypeError, ValueError):
            mois = 1
        mois = min(mois, paiements.ENGAGEMENT_MOIS)
        frais = paiements.frais_annulation(mois, pm, pa)
        r = {"ok": True, "frais": frais, "mois_payes": mois, "engagement_fin": e.get("engagement_fin")}
        if confirmer:
            demandes.envoyer("question", f"DEMANDE D'ANNULATION (forfait annuel) : {mois} mois payés, frais {frais:.2f} $ "
                             f"(engagement jusqu'au {e.get('engagement_fin')}). Abonnement Stripe {e.get('stripe_abonnement')}.",
                             cid, username=e.get("username"), page="annulation", agent=False)
            comptes.maj(cid, annulation_demandee=datetime.now().isoformat(timespec="seconds"))
            r["envoyee"] = True
        return r

    # -- 27 oct 2026 : verification d'un certificat PSA (voir psa.py), un a la fois, a la demande du vendeur ---------
    def psa_cert(self, cert):
        import psa
        return psa.verifier(cert)

    # -- 27 oct 2026 : achat integre Apple (voir achats_apple.py) -------------------------------------------------
    def apple_achat_info(self):
        """Pour l'app iPhone : le produit a acheter et le jeton (UUID) qui relie l'achat a CE compte."""
        import achats_apple
        import comptes
        import forfaits
        cid = comptes.courant() if comptes.MULTI else None
        if not cid:
            return {"ok": False, "erreur": "Connecte-toi pour prendre le Pro"}
        e = forfaits.etat()
        return {"ok": True, "produit": achats_apple.produit(), "jeton": achats_apple.jeton_compte(cid),
                "pro_ailleurs": bool(e.get("payant") and e.get("source") != "apple") or bool(e.get("offert")),
                "pro_apple": bool(e.get("payant") and e.get("source") == "apple")}

    def apple_achat_valider(self, jws):
        """Transaction signee par Apple (achat, renouvellement vu par l'app) -> forfait du compte."""
        import achats_apple
        import comptes
        import forfaits
        cid = comptes.courant() if comptes.MULTI else None
        if not cid:
            return {"ok": False, "erreur": "Connecte-toi pour prendre le Pro"}
        try:
            ch = achats_apple.valider(jws, cid, comptes)
        except achats_apple.Refus as e:
            return {"ok": False, "erreur": str(e)}
        return {"ok": True, "pro": ch["forfait"] == "pro", **forfaits.resume()}

    def apple_achats_restaurer(self, liste):
        """« Restaurer mes achats » : les transactions de l'identifiant Apple ; la plus recente valide gagne."""
        import achats_apple
        import comptes
        import forfaits
        cid = comptes.courant() if comptes.MULTI else None
        if not cid:
            return {"ok": False, "erreur": "Connecte-toi pour restaurer"}
        bons, erreur = [], None
        for jws in (liste or [])[:20]:
            try:
                tx = achats_apple.verifier_jws(jws)
                achats_apple.champs_transaction(tx)
                bons.append((tx.get("expiresDate") or 0, jws))
            except achats_apple.Refus as e:
                erreur = str(e)
        if not bons:
            return {"ok": False, "erreur": "Aucun abonnement SlabCoach Pro trouvé pour cet identifiant Apple" if not erreur or "autre" in erreur else erreur}
        try:
            ch = achats_apple.valider(max(bons)[1], cid, comptes)
        except achats_apple.Refus as e:
            return {"ok": False, "erreur": str(e)}
        return {"ok": True, "pro": ch["forfait"] == "pro", **forfaits.resume()}

    # -- logo de la boutique (23 oct 2026) : une petite image (data URL, reduite par l'ecran) ------
    def logo_lire(self):
        with _verrou:
            c = self._db()
            try:
                row = c.execute("SELECT v FROM reglages WHERE k='logo'").fetchone()
            finally:
                c.close()
        return {"logo": json.loads(row[0]) if row else None}

    def logo_sauver(self, data_url=None):
        """data URL PNG/JPEG/WebP de 400 Ko au plus ; None ou "" = retirer le logo."""
        with _verrou:
            c = self._db()
            try:
                if not data_url:
                    c.execute("DELETE FROM reglages WHERE k='logo'")
                else:
                    if len(data_url) > LOGO_MAX or not _RE_LOGO.match(data_url):
                        raise MessageClient("Logo invalide : une image PNG ou JPEG de moins de 300 Ko")
                    c.execute("INSERT OR REPLACE INTO reglages VALUES ('logo', ?)", (json.dumps(data_url),))
                c.commit()
            finally:
                c.close()
                self._reglages_oublier()
        return self.reglages_lire()

    # 24 nov 2026 (Mathieu : « pour les cartes de moins de 30 $ c'est toujours 3 $ de ship ; comment ca, ce n'est pas
    # automatique ? ») : eBay donne le prix, le port paye par l'acheteur et les frais, jamais ce que l'envoi a coute au
    # vendeur. Tant que la case reste vide, le port de l'acheteur comptait comme du profit. Un reglage PAR COMPTE, eteint par
    # defaut : sous un prix choisi, l'envoi vaut un montant fixe (une enveloppe et un timbre). Il ne remplit que les ventes
    # eBay ou la case est VIDE (NULL) : un montant entre a la main, meme 0, n'est jamais ecrase ; les cartes en consignation
    # (profit = une commission) ne sont pas touchees. Le montant pose se voit et se corrige dans la fiche de la vente.
    def _port_auto_appliquer(self, c, r):
        pa = (r or {}).get("port_auto") or {}
        try:
            seuil, montant = float(pa.get("seuil") or 0), float(pa.get("montant") or 0)
        except (TypeError, ValueError, AttributeError):
            return 0
        if seuil <= 0 or montant <= 0:
            return 0
        cur = c.execute("UPDATE cartes SET port_paye=?, profit=ROUND(COALESCE(profit,0) - ?, 2) WHERE statut='Vendue' AND canal='eBay' "
                        "AND port_paye IS NULL AND prix_vendu IS NOT NULL AND prix_vendu < ? AND consignataire_id IS NULL",
                        (montant, montant, seuil))
        return cur.rowcount or 0

    def port_auto_regler(self, seuil, montant):
        """Regle (ou eteint avec 0) l'envoi automatique des petites ventes eBay, et remplit tout de suite les ventes passees
        dont la case est vide. -> {"ok", "appliquees", "port_auto"}"""
        try:
            seuil, montant = round(float(seuil or 0), 2), round(float(montant or 0), 2)
        except (TypeError, ValueError):
            return {"ok": False, "erreur": "Montants invalides"}
        if not (0 <= seuil <= 10000 and 0 <= montant <= 100):
            return {"ok": False, "erreur": "Montants invalides"}
        pa = {"seuil": seuil, "montant": montant} if seuil > 0 and montant > 0 else {}
        self.reglages_sauver({"port_auto": pa})
        Api._REGL.pop(self.chemin_db, None)
        n = 0
        with _verrou:
            c = self._db()
            try:
                n = self._port_auto_appliquer(c, {"port_auto": pa})
                c.commit()
            finally:
                c.close()
        return {"ok": True, "appliquees": n, "port_auto": pa}

    def reglages_sauver(self, nouveaux):
        if (nouveaux or {}).get("ia_entrainement_ok") is False and self.reglages_lire().get("ia_entrainement_ok"):
            try:                                   # 3 nov 2026 : le OUI retire -> ses exemples quittent la banque sur-le-champ
                import entrainement
                entrainement.retirer_moi()
            except Exception as e:
                print("Entrainement (retrait) : " + repr(e), flush=True)
        nouveaux = dict(nouveaux or {})
        if "frais_ebay_pct" in nouveaux and "frais_auto" not in nouveaux:
            try:                                   # 9 nov 2026 : un % change a la main -> l'ajustement automatique s'arrete
                if abs(float(nouveaux["frais_ebay_pct"]) - float(self.reglages_lire()["frais_ebay_pct"])) > 0.001:
                    nouveaux["frais_auto"] = False
            except (TypeError, ValueError):
                pass
        with _verrou:
            c = self._db()
            try:
                for k, v in (nouveaux or {}).items():
                    if k in REGLAGES_DEFAUT:
                        j = json.dumps(v)
                        if len(j) > REGLAGE_MAX_OCTETS:         # 12 nov 2026 (revue) : une valeur geante ne gonfle pas la base
                            raise MessageClient("Réglage trop long : " + k)
                        c.execute("INSERT OR REPLACE INTO reglages VALUES (?,?)", (k, j))
                c.commit()
            finally:
                c.close()
                self._reglages_oublier()
        return self.reglages_lire()

    # -- sports (23 oct 2026) : devine, sinon le sport principal des Reglages ----------------
    def sport_de(self, d, defaut=None):
        d = d or {}
        defaut = defaut or self.reglages_lire().get("sport") or sports.DEFAUT
        bonus = {"hockey": 3} if d.get("joueur") and valeurs.connu(d.get("joueur")) else None
        return sports.detecter(d.get("titre"), d.get("equipe"), d.get("marque"), d.get("set_nom"), d.get("parallele"),
                               d.get("nom"), defaut=defaut, bonus=bonus)

    # -- « une photo, un bouton » (23 oct 2026) : voir vision.py ---------------------------------
    def photo_statut(self):
        import cardsight
        return {**vision.statut(), "cardsight": cardsight.actif()}

    def photo_identifier(self, photos, rapide=False):
        """1 ou 2 photos (devant, dos) -> fiche pre-remplie. Rien n'est enregistre : l'ecran montre
        la fiche (champs douteux en or) et l'utilisateur touche « Enregistrer ».
        rapide (27 nov 2026, Comp rapide) : la fiche courte (vision.identifier) ; la recherche des ventes part tout de suite ici, sur
        le serveur, pendant que la reponse revient au telephone (q_comp : la meme recherche que celle que l'ecran demandera)."""
        if not self.reglages_lire().get("ia_photos_ok"):      # 27 oct 2026 : rien ne part chez l'IA sans un OUI explicite
            return {"ok": False, "erreur": "Permission de lecture par l’IA requise", "consentement_requis": True}
        rapide = rapide is True
        try:
            r = vision.identifier(photos if isinstance(photos, list) else [photos], rapide=rapide)
        except vision.Erreur as e:
            # 28 oct 2026 : l'admin voit la vraie raison (code et message d'Anthropic, sans la cle)
            # 11 nov 2026 (« pourquoi le titre n'est pas pre-rempli ? ») : chaque echec est aussi note dans Admin > Erreurs
            try:
                import admin
                admin.noter_erreur("photo_identifier", RuntimeError(str(e)[:200] + " | " + str(vision.derniere_erreur() or "")[:200]))
            except Exception:
                pass
            return {"ok": False, "erreur": str(e), **({"detail": vision.derniere_erreur()} if self._est_admin(reel=True) else {})}
        try:                                   # 28 oct 2026 : CardSight AI confirme les champs douteux (si CARDSIGHT_CLE)
            import cardsight
            if cardsight.actif() and not r.get("cache") and not rapide:
                img = vision._decoder((photos if isinstance(photos, list) else [photos])[0])[0]
                r["champs"], r["a_verifier"], src = cardsight.completer(r["champs"], r.get("a_verifier"), img)
                if src:
                    r["complement"] = src
        except Exception as e:
            print("CardSight : " + repr(e), flush=True)
        try:                                   # 23 nov 2026 : le code de la carte dit le parallele (#BA-AK = Blue Rainbow)
            import cartes_match
            avant = r["champs"].get("parallele")
            r["champs"], r["a_verifier"] = cartes_match.completer_par_code(r["champs"], r.get("a_verifier"))
            if r["champs"].get("parallele") != avant:
                r["champs"].pop("titre", None)
        except Exception as e:
            print("Code de la carte : " + repr(e), flush=True)
        ch = r["champs"]
        ch["sport"] = sports.valide(ch.get("sport")) if ch.get("sport") else self.sport_de(ch)
        if not ch.get("titre"):
            ch["titre"] = ebay_csv.titre_annonce(ch)
        if rapide:
            r["q_comp"] = q = requete_comp(ch)
            if q and self._niveau_ag() != "gratuit":
                self._comp_lancer(q)
        return r

    def _comp_lancer(self, q):
        """La recherche des ventes du Comp rapide, lancee des que la carte est lue (un fil a part) : quand l'ecran la demande
        (comp_rapide), elle est deja faite ou en route (vendues.rechercher attend la meme recherche au lieu de la refaire)."""
        def go():
            try:
                with _comp_pro_ouvert():
                    import vendues
                    vendues.comp_rapide(q)
            except Exception as e:
                print("Comp rapide (d'avance) : " + repr(e), flush=True)
        import comptes
        comptes.fil(go, nom="comp-avance")                # le fil garde le compte (son plafond de recherches du jour)

    # -- 13 nov 2026 : le lot lu AU SERVEUR ---------------------------------------------------------------------------------
    # Mathieu : « les cartes doivent continuer de loader meme quand le cell se ferme, que l'app se ferme ou change de page ».
    # Le telephone envoie les photos de chaque carte (quelques secondes) ; le serveur fait le reste (lecture IA, titre, prix,
    # carte gardee dans l'inventaire), meme l'app fermee. L'ecran suit l'avancement (lot_etat). Un travail interrompu par un
    # redemarrage du serveur reprend tout seul.
    _LOT_FILS = {}
    _LOT_VERROU = threading.Lock()
    # 23 nov 2026 (Mathieu : « c'est quand meme long ») : 3 cartes a la fois (2 avant). Le travail est de l'attente (IA, ventes,
    # eBay) : le meme nombre d'appels, plus tot. Chaque carte ecrit ses temps dans le journal (« Lot : carte lue en ... »).
    LOT_PARALLELE = 3
    _LOT_NOMS = {"joueur": "joueur", "annee": "saison", "marque": "marque", "set_nom": "set", "parallele": "parallèle / insert",
                 "numero": "n° de carte", "tirage": "numérotée /", "grade": "gradation", "equipe": "équipe", "numero_serie": "numéro de série",
                 "auto": "auto", "recrue": "recrue", "relique": "relique", "sport": "sport", "cert": "certificat"}

    def _lot_db(self):
        c = self._db()
        c.execute("""CREATE TABLE IF NOT EXISTS lot_travaux (id INTEGER PRIMARY KEY AUTOINCREMENT, lot TEXT, n INTEGER, cle TEXT UNIQUE,
                     refs TEXT, but TEXT, impair INTEGER, langue TEXT, etat TEXT, raison TEXT, carte_id INTEGER, titre TEXT, prix REAL,
                     douteux TEXT, essais INTEGER DEFAULT 0, cree_le REAL, maj_le REAL, ordre INTEGER DEFAULT 0)""")
        return c

    def lot_soumettre(self, d):
        """Une carte d'un lot : {lot, n, cle, photos: [devant, dos?] (data URL), but, impair, langue} -> {ok, id}. Les photos
        sont gardees tout de suite ; la lecture se fait en arriere-plan."""
        import photos_cartes
        if not self.reglages_lire().get("ia_photos_ok"):
            return {"ok": False, "erreur": "Permission de lecture par l’IA requise", "consentement_requis": True}
        d = dict(d or {})
        cle = str(d.get("cle") or "")
        lot = str(d.get("lot") or "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{8,40}", cle) or not re.fullmatch(r"[A-Za-z0-9_-]{4,40}", lot):
            return {"ok": False, "erreur": "Envoi invalide"}
        c = self._lot_db()
        try:
            row = c.execute("SELECT id FROM lot_travaux WHERE cle=?", (cle,)).fetchone()
        finally:
            c.close()
        if row:                                       # un envoi refait (reseau coupe pendant la reponse)
            self._lot_demarrer()
            return {"ok": True, "id": row[0], "deja": True}
        try:
            refs = photos_cartes.sauver([p for p in (d.get("photos") or []) if p][:2])
        except ValueError as e:
            return {"ok": False, "erreur": str(e)}
        if not refs:
            return {"ok": False, "erreur": "Ajoute une photo de la carte"}
        c = self._lot_db()
        try:
            cur = c.execute("INSERT INTO lot_travaux (lot, n, cle, refs, but, impair, langue, etat, cree_le, maj_le) VALUES (?,?,?,?,?,?,?,?,?,?)",
                            (lot, int(d.get("n") or 0), cle, json.dumps(refs), "collection" if d.get("but") == "collection" else "vente",
                             1 if d.get("impair") else 0, str(d.get("langue") or "fr")[:5], "attente", time.time(), time.time()))
            c.commit()
            jid = cur.lastrowid
        finally:
            c.close()
        self._lot_demarrer()
        return {"ok": True, "id": jid}

    def lot_etat(self, lot=None):
        """L'avancement du dernier lot (ou de celui donne) -> {ok, lot, travaux: [...], restant}. Relance le travail au besoin."""
        c = self._lot_db()
        try:
            if not lot:
                r = c.execute("SELECT lot FROM lot_travaux ORDER BY id DESC LIMIT 1").fetchone()
                lot = r[0] if r else None
            rows = c.execute("SELECT id, n, cle, refs, but, impair, etat, raison, carte_id, titre, prix, douteux, ordre FROM lot_travaux WHERE lot=? ORDER BY n, id",
                             (lot,)).fetchall() if lot else []
            restant = c.execute("SELECT COUNT(*) FROM lot_travaux WHERE etat IN ('attente','lecture','prix')").fetchone()[0]
        finally:
            c.close()
        if restant:
            self._lot_demarrer()
        out = []
        for (i, n, cle, refs, but, imp, etat, raison, cid, titre, prix, dt, ordre) in rows:
            try:
                rf = json.loads(refs or "[]")
            except ValueError:
                rf = []
            out.append({"id": i, "n": n, "cle": cle, "vig": rf[0] if rf else None, "nb_photos": len(rf), "but": but, "impair": bool(imp),
                        "etat": etat, "raison": raison or "", "carte_id": cid, "titre": titre or "", "prix": prix,
                        "douteux": json.loads(dt or "[]") if dt else [], "ordre": bool(ordre)})
        return {"ok": True, "lot": lot, "travaux": out, "restant": restant}

    def lot_retirer(self, ids):
        """Retire des cartes du lot (pas encore lues, ou a reprendre) ; leurs photos sont effacees. Une carte deja gardee reste."""
        import photos_cartes
        ids = [int(i) for i in (ids if isinstance(ids, list) else [ids]) if str(i).isdigit()][:200]
        c = self._lot_db()
        n = 0
        try:
            for i in ids:
                r = c.execute("SELECT refs, etat, carte_id FROM lot_travaux WHERE id=?", (i,)).fetchone()
                if not r or r[1] in ("lecture", "prix"):
                    continue
                if not r[2]:
                    try:
                        photos_cartes.supprimer(json.loads(r[0] or "[]"))
                    except Exception:
                        pass
                c.execute("DELETE FROM lot_travaux WHERE id=?", (i,))
                n += 1
            c.commit()
        finally:
            c.close()
        return {"ok": True, "retires": n}

    def lot_relancer(self, jid, photos=None):
        """Une carte a reprendre : relue telle quelle, ou avec de nouvelles photos."""
        import photos_cartes
        c = self._lot_db()
        try:
            r = c.execute("SELECT refs, etat FROM lot_travaux WHERE id=?", (int(jid),)).fetchone()
            if not r or r[1] not in ("revoir", "reseau"):
                return {"ok": False, "erreur": "Rien a reprendre"}
            refs = json.loads(r[0] or "[]")
            if photos:
                try:
                    neufs = photos_cartes.sauver([p for p in photos if p][:2])
                except ValueError as e:
                    return {"ok": False, "erreur": str(e)}
                if neufs:
                    try:
                        photos_cartes.supprimer(refs)
                    except Exception:
                        pass
                    refs = neufs
            c.execute("UPDATE lot_travaux SET refs=?, etat='attente', raison='', essais=0, ordre=0, impair=?, maj_le=? WHERE id=?",
                      (json.dumps(refs), 1 if len(refs) == 1 else 0, time.time(), int(jid)))
            c.commit()
        finally:
            c.close()
        self._lot_demarrer()
        return {"ok": True}

    def _lot_demarrer(self):
        compte = comptes.courant() or "local"
        with Api._LOT_VERROU:
            f = Api._LOT_FILS.get(compte)
            if f and f.is_alive():
                return
            api = self
            def fil():
                with comptes.utiliser(None if compte == "local" else compte):
                    api._lot_boucle()
            t = threading.Thread(target=fil, daemon=True, name="lot-" + str(compte)[:12])
            Api._LOT_FILS[compte] = t
            t.start()

    def _lot_boucle(self):
        from concurrent.futures import ThreadPoolExecutor
        import contextvars
        c = self._lot_db()
        try:                                          # un travail coupe par un redemarrage reprend
            c.execute("UPDATE lot_travaux SET etat='attente' WHERE etat IN ('lecture','prix') AND maj_le < ?", (time.time() - 30,))
            c.execute("DELETE FROM lot_travaux WHERE cree_le < ? AND etat IN ('ok','verifier')", (time.time() - 14 * 86400,))
            c.commit()
        finally:
            c.close()
        vide, menage = 0, time.time()
        with ThreadPoolExecutor(max_workers=Api.LOT_PARALLELE) as ex:
            en_vol = set()
            while vide < 20:
                if time.time() - menage > 60 and not en_vol:      # un travail reste « en cours » trop longtemps : repris
                    menage = time.time()
                    cm = self._lot_db()
                    try:
                        cm.execute("UPDATE lot_travaux SET etat='attente' WHERE etat IN ('lecture','prix') AND maj_le < ?", (time.time() - 300,))
                        cm.commit()
                    finally:
                        cm.close()
                en_vol = {f for f in en_vol if not f.done()}
                if len(en_vol) >= Api.LOT_PARALLELE:
                    time.sleep(0.5)
                    continue
                c = self._lot_db()
                try:
                    r = c.execute("SELECT id FROM lot_travaux WHERE etat='attente' ORDER BY id LIMIT 1").fetchone()
                    if r:
                        c.execute("UPDATE lot_travaux SET etat='lecture', maj_le=? WHERE id=? AND etat='attente'", (time.time(), r[0]))
                        c.commit()
                finally:
                    c.close()
                if not r:
                    vide = vide + 1 if not en_vol else 0
                    time.sleep(1.5)
                    continue
                vide = 0
                en_vol.add(ex.submit(contextvars.copy_context().run, self._lot_un_sur, r[0]))

    def _lot_un_sur(self, jid):
        try:
            self._lot_un(jid)
        except Exception as e:
            print("Lot (carte) : " + repr(e), flush=True)
            try:
                self._lot_maj(jid, etat="revoir", raison="Erreur : reprends cette carte")
            except Exception:
                pass

    def _lot_maj(self, jid, **k):
        k["maj_le"] = time.time()
        c = self._lot_db()
        try:
            c.execute(f"UPDATE lot_travaux SET {', '.join(x + '=?' for x in k)} WHERE id=?", (*k.values(), jid))
            c.commit()
        finally:
            c.close()

    def _lot_un(self, jid):
        import base64
        import photos_cartes
        c = self._lot_db()
        try:
            r = c.execute("SELECT refs, but, impair, langue, essais, cle FROM lot_travaux WHERE id=?", (jid,)).fetchone()
        finally:
            c.close()
        if not r:
            return
        refs, but, impair, langue, essais, cle = json.loads(r[0] or "[]"), r[1], r[2], r[3], r[4] or 0, r[5]
        t0 = time.time()
        try:
            photos = ["data:image/jpeg;base64," + base64.b64encode(open(photos_cartes.chemin(x), "rb").read()).decode() for x in refs]
        except (OSError, TypeError):
            self._lot_maj(jid, etat="revoir", raison="Photo introuvable : reprends cette carte")
            return
        try:
            res = vision.identifier(photos)
            if "champs" in res:
                try:
                    import cardsight
                    if cardsight.actif() and not res.get("cache"):
                        res["champs"], res["a_verifier"], _s = cardsight.completer(res["champs"], res.get("a_verifier"), vision._decoder(photos[0])[0])
                except Exception:
                    pass
        except vision.Erreur as e:
            self._lot_maj(jid, etat="revoir", raison=str(e)[:160])
            return
        except Exception as e:                        # reseau, IA qui ne repond pas : on reessaie (3 fois)
            if essais < 3:
                time.sleep(5 * (essais + 1))
                self._lot_maj(jid, etat="attente", essais=essais + 1)
            else:
                self._lot_maj(jid, etat="reseau", raison="La lecture n’a pas répondu : réessaie")
            print("Lot (lecture) : " + repr(e), flush=True)
            return
        p = list(res.get("photos") or [])
        if len(p) > 1 and len(refs) > 1 and p[0].get("cote") == "dos" and p[1].get("cote") == "devant":
            refs, p = refs[::-1], p[::-1]
            photos = photos[::-1]
        if len(refs) == 2 and (res.get("meme_carte") is False or (len(p) > 1 and vision.noms_differents(p[0].get("joueur"), p[1].get("joueur")))):
            self._lot_maj(jid, etat="revoir", ordre=1, raison="Les 2 photos ne sont pas la même carte")
            return
        if len(p) > 1 and p[0].get("cote") and p[0].get("cote") == p[1].get("cote"):
            self._lot_maj(jid, etat="revoir", ordre=1, raison="Deux dos : l’ordre devant / dos est décalé" if p[0]["cote"] == "dos" else "Deux devants : l’ordre devant / dos est décalé")
            return
        if len(refs) == 1 and p and p[0].get("cote") == "dos":
            self._lot_maj(jid, etat="revoir", ordre=1, raison="C’est un dos : il manque le devant")
            return
        k = next((i for i, x in enumerate(p) if x.get("entiere") is False or x.get("nette") is False), None)
        if k is not None:
            nom = ("Dos : " if k else "Devant : ") if len(refs) > 1 else ""
            self._lot_maj(jid, etat="revoir", raison=nom + ("coin coupé : reprends la photo" if p[k].get("entiere") is False else "photo floue : reprends-la"))
            return
        champs = dict(res.get("champs") or {})
        try:                                          # 23 nov 2026 : le code de la carte dit le parallele (#BA-AK = Blue Rainbow)
            import cartes_match
            avant = champs.get("parallele")
            champs, res["a_verifier"] = cartes_match.completer_par_code(champs, res.get("a_verifier"))
            if champs.get("parallele") != avant:
                champs.pop("titre", None)
        except Exception as e:
            print("Lot (code de la carte) : " + repr(e), flush=True)
        ch_sport = champs.get("sport")
        champs["sport"] = sports.valide(ch_sport) if ch_sport else self.sport_de(champs)
        if not champs.get("titre"):
            champs["titre"] = ebay_csv.titre_annonce(champs)
        self._lot_maj(jid, etat="prix")
        t1 = time.time()
        try:
            prep = self.annonce_preparer(champs, langue or "fr")
        except Exception as e:
            print("Lot (prix) : " + repr(e), flush=True)
            prep = {}
        titre = (prep or {}).get("titre") or champs.get("titre") or ""
        prix = (((prep or {}).get("prix") or {}).get("marche")) if (prep or {}).get("ok") else None
        douteux = [x for x in (res.get("a_verifier") or []) if x in Api._LOT_NOMS]
        carte = {k_: v for k_, v in champs.items() if k_ != "titre"}
        if douteux:
            carte["note"] = "À vérifier : " + ", ".join(Api._LOT_NOMS[x] for x in douteux)
        coll = but == "collection"
        if coll:
            carte["emplacement"] = "Collection"
            carte["valeur"] = prix or None
        t2 = time.time()
        g = self.carte_garder({"carte": carte, "titre": titre, "prix": None if coll else prix, "photos": refs, "cle": cle})
        if not g or not g.get("ok"):
            self._lot_maj(jid, etat="revoir", raison=str((g or {}).get("erreur") or "Pas enregistrée")[:160])
            return
        print(f"Lot : carte lue en {time.time() - t0:.1f} s (lecture {t1 - t0:.1f} · titre et prix {t2 - t1:.1f} · garde {time.time() - t2:.1f})", flush=True)
        try:                                          # les coins lus par l'IA : la photo studio (fond flou) se fera avec eux
            co = [x.get("coins") for x in p]
            if any(co):
                cx = self._db()
                try:
                    cx.execute("UPDATE cartes SET coins_json=? WHERE id=?", (json.dumps(co), g["id"]))
                    cx.commit()
                finally:
                    cx.close()
        except Exception:
            pass
        if coll and not prix:
            try:
                self.carte_valeur(g["id"])
            except Exception:
                pass
        self._lot_maj(jid, etat="verifier" if douteux else "ok", carte_id=g["id"], titre=titre[:80], prix=prix, douteux=json.dumps(douteux), refs=json.dumps(refs))

    def photos_trier(self, photos):
        """13 nov 2026 (Mathieu : « une carte avec seulement un endos et toutes les cartes decalent ») : le tri d'un lot avant
        sa lecture : devant / dos / autre et quelles photos vont ensemble (une seule lecture, en petit). -> {ok, photos}"""
        if not self.reglages_lire().get("ia_photos_ok"):
            return {"ok": False, "erreur": "Permission de lecture par l’IA requise", "consentement_requis": True}
        try:
            return {"ok": True, "photos": vision.trier(photos if isinstance(photos, list) else [])}
        except vision.Erreur as e:
            return {"ok": False, "erreur": str(e)}
        except Exception as e:
            print("Tri du lot : " + repr(e), flush=True)
            return {"ok": False, "erreur": "Tri pas fait"}

    def sports_liste(self):
        return {"sports": sports.liste(), "principal": self.reglages_lire().get("sport") or sports.DEFAUT}

    def equipes(self, sport=None):
        s = sports.valide(sport or self.reglages_lire().get("sport"))
        return [{"code": k, "nom": v[0], "division": v[1], "sport": s}
                for k, v in sorted(sports.equipes(s).items(), key=lambda kv: kv[1][0])]

    # -- produits et checklists --------------------------------------------------------------
    def produits_liste(self):
        with _verrou:
            c = self._db()
            try:
                out = _dicts(c.execute("SELECT p.*, (SELECT COUNT(*) FROM checklist k WHERE k.produit_id=p.id) AS nb_cartes "
                                       "FROM produits p ORDER BY p.id DESC"))
            finally:
                c.close()
        defaut = self.reglages_lire().get("sport") or sports.DEFAUT
        for p in out:
            p["par_boite"] = json.loads(p["par_boite"] or "{}")
            p["sport"] = p.get("sport") or sports.detecter(p.get("nom"), defaut=defaut)
        return out

    def produit_sauver(self, p):
        p = p or {}
        sport = sports.valide(p.get("sport")) if p.get("sport") else self.sport_de({"nom": p.get("nom")})
        vals = (p.get("nom") or "Nouveau produit", p.get("saison") or "", p.get("format") or "Boîte hobby",
                _float(p.get("cout_boite")) or 0.0, json.dumps(p.get("par_boite") or {}), sport)
        with _verrou:
            c = self._db()
            try:
                if p.get("id"):
                    c.execute("UPDATE produits SET nom=?, saison=?, format=?, cout_boite=?, par_boite=?, sport=? WHERE id=?", vals + (p["id"],))
                    pid = p["id"]
                else:
                    pid = c.execute("INSERT INTO produits (nom, saison, format, cout_boite, par_boite, sport, cree_le) VALUES (?,?,?,?,?,?,?)",
                                    vals + (_maintenant(),)).lastrowid
                c.commit()
            finally:
                c.close()
        return {"ok": True, "id": pid}

    def produit_supprimer(self, pid):
        with _verrou:
            c = self._db()
            try:
                c.execute("DELETE FROM checklist WHERE produit_id=?", (pid,))
                c.execute("DELETE FROM produits WHERE id=?", (pid,))
                c.commit()
            finally:
                c.close()
        return {"ok": True}

    def checklist(self, pid):
        with _verrou:
            c = self._db()
            try:
                return _dicts(c.execute("SELECT * FROM checklist WHERE produit_id=? ORDER BY id", (pid,)))
            finally:
                c.close()

    def checklist_importer(self, pid, texte, remplacer=True):
        """CSV ou texte colle (virgule, point-virgule ou tabulation). Colonnes
        reconnues : numero/#, joueur/player, equipe/team, categorie/set/insert,
        tirage/serial (/99), recrue/rookie, auto, relique/memorabilia."""
        texte = (texte or "").strip()
        if not texte:
            return {"ok": False, "erreur": "Rien à importer"}
        sep = max([",", ";", "\t"], key=lambda s: texte.splitlines()[0].count(s))
        lecteur = csv.reader(io.StringIO(texte), delimiter=sep)
        lignes = [l for l in lecteur if any(x.strip() for x in l)]
        entete = [re.sub(r"[^a-z#/]", "", calcul._sans_accents(h)) for h in lignes[0]]

        def col(*noms):
            for i, h in enumerate(entete):
                if any(h == n or h.startswith(n) for n in noms):
                    return i
            return None
        i_num, i_j, i_e = col("#", "numero", "no", "card", "carte"), col("joueur", "player", "nom", "name"), col("equipe", "team")
        i_cat, i_t = col("categorie", "set", "insert", "subset", "type"), col("tirage", "serial", "/", "numbered", "print")
        i_r, i_a, i_rel = col("recrue", "rookie", "rc"), col("auto"), col("relique", "memorabilia", "relic", "patch", "jersey")
        if i_j is None:
            return {"ok": False, "erreur": "Colonne « joueur » (ou « player ») introuvable dans la 1re ligne"}
        rangs = []
        for l in lignes[1:]:
            g = lambda i: (l[i].strip() if i is not None and i < len(l) else "")
            if not g(i_j):
                continue
            cat = g(i_cat)
            tirage = _int(g(i_t)) if g(i_t) else None
            m = re.search(r"/\s*(\d{1,4})\b", cat)
            if not tirage and m:
                tirage = int(m.group(1))
            rangs.append((pid, g(i_num), g(i_j), g(i_e), cat or "Base", tirage,
                          _bool(g(i_r)) or int(bool(re.search(r"young guns|rookie|recrue", cat, re.I))),
                          _bool(g(i_a)) or int(bool(re.search(r"\bauto", cat, re.I))),
                          _bool(g(i_rel)) or int(bool(re.search(r"jersey|patch|relic|memorabilia", cat, re.I)))))
        with _verrou:
            c = self._db()
            try:
                if remplacer:
                    c.execute("DELETE FROM checklist WHERE produit_id=?", (pid,))
                c.executemany("INSERT INTO checklist (produit_id, numero, joueur, equipe, categorie, tirage, recrue, auto, relique) "
                              "VALUES (?,?,?,?,?,?,?,?,?)", rangs)
                c.commit()
            finally:
                c.close()
        return {"ok": True, "nb": len(rangs)}

    def etoiles_lire(self, pid):
        with _verrou:
            c = self._db()
            try:
                joueurs = [r[0] for r in c.execute("SELECT DISTINCT joueur FROM checklist WHERE produit_id=? ORDER BY joueur", (pid,))]
                e = {r[0]: r[1] for r in c.execute("SELECT joueur, etoiles FROM etoiles")}
            finally:
                c.close()
        return [{"joueur": j, "etoiles": e.get(j, 3)} for j in joueurs]

    def etoiles_sauver(self, valeurs):
        with _verrou:
            c = self._db()
            try:
                for j, n in list((valeurs or {}).items())[:2000]:        # 12 nov 2026 (revue) : bornes
                    c.execute("INSERT OR REPLACE INTO etoiles VALUES (?,?)", (str(j)[:80], max(1, min(5, int(n)))))
                c.commit()
            finally:
                c.close()
        return {"ok": True}

    # -- calculateur ------------------------------------------------------------------------
    def calculer_prix(self, params):
        p = params or {}
        r = self.reglages_lire()
        prod = next((x for x in self.produits_liste() if x["id"] == p.get("produit_id")), None)
        if not prod:
            return {"ok": False, "erreur": "Choisis un produit"}
        ck = self.checklist(prod["id"])
        if not ck:
            return {"ok": False, "erreur": "Ce produit n'a pas encore de checklist : importe-la d'abord"}
        etoiles = {x["joueur"]: x["etoiles"] for x in self.etoiles_lire(prod["id"])}
        res = calcul.prix_places(
            ck, boites=_float(p.get("boites")) or 1, cout_boite=_float(p.get("cout_boite")) or prod["cout_boite"] or 0,
            marge=(_float(p.get("marge")) if p.get("marge") not in (None, "") else r["marge_break"]) / 100,
            frais_pct=(_float(p.get("frais_pct")) if p.get("frais_pct") not in (None, "") else r["frais_break_pct"]) / 100,
            frais_fixe=_float(p.get("frais_fixe")) if p.get("frais_fixe") not in (None, "") else r["frais_break_fixe"],
            mode=p.get("mode") or "equipes", par_boite=prod["par_boite"], etoiles=etoiles,
            plancher=_float(p.get("plancher")) if p.get("plancher") not in (None, "") else r["plancher_place"],
            arrondi=_float(p.get("arrondi")) or r["arrondi_place"], sport=prod.get("sport"))
        res.update(ok=True, produit=prod)
        return res

    # -- catalogue (cle en main) -------------------------------------------------------------
    _EV_CACHE = {}

    # 1er dec 2026 (Mathieu : « offrir tout ce que [le concurrent] offre, en mieux » ; « Pro ») : le prix d'une boite hobby dans les
    # magasins canadiens (boites_prix.py), le meilleur d'abord, avec le verdict de la boite (ouvrir ou garder scellee). Reserve
    # au Pro (essai compris) et a l'admin ; en Gratuit, seulement combien de magasins l'ont (pour donner le gout).
    def boites_prix(self, produit_id):
        import boites_prix as _bp
        import forfaits
        pid = str(produit_id or "")[:120]
        r = _bp.pour(pid)
        if not r:
            return {"ok": True, "offres": [], "n": 0}
        if not (forfaits.est_pro() or self._est_admin()):
            return {"ok": True, "verrou": True, "n": r["n"]}
        ouv = None
        try:
            ouv = next((p.get("ouvrir") for p in (self.catalogue_liste() or {}).get("produits") or [] if p.get("id") == pid), None)
        except Exception:
            ouv = None
        return {"ok": True, **r, "ouvrir": ouv}

    def catalogue_liste(self):
        """Produits du catalogue + valeur attendue par boite (algo SlabCoach)."""
        ajouts = catalogue.dossier_ajouts()
        cle = (valeurs.statut().get("maj"), tuple(sorted(os.listdir(catalogue.DOSSIER))) if os.path.isdir(catalogue.DOSSIER) else (),
               tuple(sorted((f, os.path.getmtime(os.path.join(ajouts, f))) for f in os.listdir(ajouts))) if os.path.isdir(ajouts) else ())
        try:
            cle = cle + (os.path.getmtime(valeur_produit._chemin()),)
        except OSError:
            pass
        if getattr(self, "_EV_CLE", None) != cle:                  # 4 nov 2026 : les anciennes cles ne s'empilent plus
            Api._EV_CLE = cle
            self._EV_CACHE.clear()
        out = []
        for p in catalogue.liste():
            k = (cle, p["id"])
            ev = self._EV_CACHE.get(k)                 # 4 nov 2026 : lu une fois (un autre fil peut vider le cache entre-temps)
            if ev is None:
                r_ = calcul.prix_catalogue(catalogue.charger(p["id"]), boites=1)
                ev = (r_["ev_par_boite"], r_.get("part_mesuree") or 0.0)      # 23 nov 2026 : + la part de cette valeur qui vient de vraies ventes
                self._EV_CACHE[k] = ev
            ev, part = ev
            boite = valeur_produit.de(p["id"]).get("boite")       # 26 oct 2026 : vaut-il la peine d'ouvrir ?
            # 23 nov 2026 : pas de verdict « ouvrir / scellee » sans vraies ventes (marche.OUVRIR_PART_MIN)
            out.append(dict(p, ev_par_boite=ev, ev_mesuree_pct=part, prix_boite=boite, ouvrir=marche.verdict_ouvrir(ev, boite, part)))
        return {"produits": out, "valeurs": valeurs.statut()}

    # -- 24 oct 2026 : checklists Excel de Beckett (telechargees par l'utilisateur, deposees dans l'app) -----------
    # -- 25 oct 2026 : la console admin (abonnes, sante, catalogue, demandes) ------------------------------
    def deals_vendeurs(self, liste=None):
        """29 oct 2026 - admin : les vendeurs eBay suivis par le chasseur de deals (pseudos exacts). Sans liste : la lire."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import deals as _d
        if liste is not None:
            if isinstance(liste, str):
                liste = re.split(r"[\s,;]+", liste)
            # 16 nov 2026 (Mathieu : « THE HOBBY SPOT and QCB » : eBay montre le nom de la boutique, pas le pseudo) : un LIEN
            # d'annonce (ou son numero) colle dans la liste -> le pseudo exact du vendeur, lu chez eBay
            out, pas_lus = [], []
            for x in liste:
                x = str(x or "").strip()
                if re.match(r"^https?://(www\.)?ebay\.us/", x, re.I):      # le lien « Partager » de l'app eBay : sa redirection
                    try:                       # 18 nov 2026 (Aikido) : chaque redirection verifiee (eBay seulement)
                        import reseau_sur
                        x = reseau_sur.suivre(x, hotes=("ebay.us", "ebay.ca", "ebay.com"))
                    except Exception:
                        pass
                m = re.search(r"(?:/itm/(?:[^/?#]*/)?|^)(\d{9,15})(?!\d)", x)
                if m and ("ebay." in x.lower() or x.isdigit()):
                    try:
                        a = ebay_compte.article(m.group(1), fond=False)
                        v = (a or {}).get("vendeur")
                    except Exception:
                        v = None
                    if v:
                        out.append(v)
                    else:
                        pas_lus.append(m.group(1))
                    continue
                out.append(x)
            r = {"ok": True, "vendeurs": _d.regler_vendeurs(out)}
            if pas_lus:
                r["pas_lus"] = pas_lus
            return r
        return {"ok": True, "vendeurs": _d.vendeurs_suivis()}

    def deals_vendeurs_liste(self):
        """30 oct 2026 - pour tous : les gros vendeurs suivis (prioritaires d'abord) et ceux ou l'utilisateur ramasse."""
        import deals as _d
        # 12 nov 2026 (revue : on ne nomme pas les vendeurs prioritaires) : l'ordre de priorite reste a l'admin ; les autres
        # voient la liste par ordre alphabetique
        vs = sorted(_d.vendeurs_suivis(), key=(lambda v: _d.rang_ordre(v)) if self._est_admin() else (lambda v: str(v).lower()))
        # 26 nov 2026, 20 h 12 (Mathieu, la cueillette dans les filtres : « il detecte pas cf31 ») : la liste reglee en ligne ne
        # contenait pas tous les vendeurs. Les vendeurs PROPOSES pour la cueillette : les suivis, ceux de depart (dont Savage,
        # Remi et CF31) et tous ceux qui ont une annonce dans le Radar en ce moment.
        prop = {str(v).strip().lower(): str(v).strip() for v in list(_d.VENDEURS_DEFAUT) + list(_d.RAMASSAGE_DEFAUT) + list(vs) if str(v).strip()}
        try:
            dd = _d.lire_vite() or {}
            for cle_ in ("deals", "encans", "suivis"):
                lst = dd.get(cle_) or []
                for x in (lst.values() if isinstance(lst, dict) else lst):
                    v = str((x or {}).get("vendeur") or "").strip() if isinstance(x, dict) else ""
                    if v and re.fullmatch(r"[A-Za-z0-9._*-]{2,64}", v):
                        prop.setdefault(v.lower(), v)
        except Exception as e:
            print("Vendeurs proposes : " + repr(e)[:120], flush=True)
        return {"ok": True, "vendeurs": vs, "ramassage": sorted(self._chez_ramassage()), "proposes": sorted(prop.values(), key=str.lower)}

    def deals_ramassage(self, liste):
        """Les vendeurs ou l'utilisateur ramasse sur place : le port ne compte pas dans ses deals."""
        l = [re.sub(r"[^A-Za-z0-9._-]", "", str(v))[:64].lower() for v in (liste or [])][:40]
        self.reglages_sauver({"ramassage": [v for v in l if v]})
        try:                                     # 27 nov 2026 : les mises max de la watchlist suivent tout de suite le ramassage
            import watchlist
            watchlist._refaire_mises(self)
        except Exception as e:
            print("Watchlist (ramassage) : " + repr(e)[:160], flush=True)
        return self.deals_vendeurs_liste()

    # 10 nov 2026 (Mathieu : « traquer vraiment large : toutes les rookies, autos, patchs, auto-patchs, numerotees, sans joueur »)
    PROFIL_COLL = ("recrues", "autos", "patchs", "auto_patch", "numerotees", "gradees", "veterans", "legendes", "hits")

    def deals_profil_lire(self):
        import deals as _d
        import comptes
        import forfaits
        p = self.reglages_lire().get("deals_profil")
        p = p if isinstance(p, dict) else {}
        perso = ((_d.lire_vite().get("vendeurs_perso") or {}).get(str(comptes.courant() if comptes.MULTI else "local")) or [])
        return {"ok": True, "collectionne": [x for x in p.get("collectionne") or [] if x in self.PROFIL_COLL],
                "favoris": p.get("favoris") or [], "prix_min": p.get("prix_min"), "prix_max": p.get("prix_max"),
                "iq_min": p.get("iq_min"), "vendeurs": perso, "pro": forfaits.est_pro(), "vendeurs_max": _d.VENDEURS_PERSO_MAX,
                "favoris_max": self.FAVORIS_MAX_PRO if forfaits.est_pro() else self.FAVORIS_MAX,
                "favoris_max_pro": self.FAVORIS_MAX_PRO}

    FAVORIS_MAX = 5                       # 9 nov 2026 (Mathieu : « max de 5 en non pro et 20 en pro »)
    FAVORIS_MAX_PRO = 20

    def deals_profil_regler(self, d):
        import deals as _d
        import comptes
        import forfaits
        d = d or {}
        fav = d.get("favoris")
        if isinstance(fav, str):
            fav = re.split(r"[,;\n]+", fav)
        fav = list(dict.fromkeys(re.sub(r"\s+", " ", str(x)).strip()[:40] for x in (fav or []) if str(x).strip()))
        try:                                     # 11 nov 2026 : un signal de la communaute (un joueur ajoute aux favoris)
            import communaute
            avant_f = {str(x).lower() for x in (self.deals_profil_lire() or {}).get("favoris") or []}
            for f_ in fav:
                if f_.lower() not in avant_f:
                    communaute.noter(f_, "favori")
        except Exception:
            pass
        # 31 oct 2026 (Mathieu : « 3 pour le compte gratuit et au moins 10 pour les payants ») : mes joueurs suivis
        fmax = self.FAVORIS_MAX_PRO if forfaits.est_pro() else self.FAVORIS_MAX
        coupes = fav[fmax:]
        fav = fav[:fmax]
        p = {"collectionne": [x for x in d.get("collectionne") or [] if x in self.PROFIL_COLL], "favoris": fav,
             "prix_min": _float(d.get("prix_min")) or None, "prix_max": _float(d.get("prix_max")) or None,
             "iq_min": (max(0, min(95, int(_float(d.get("iq_min")) or 0))) if d.get("iq_min") is not None else None)}
        # 12 nov 2026 : une cle absente garde sa valeur (Reglages > Mes vendeurs n'envoie que « vendeurs »)
        avant = self.reglages_lire().get("deals_profil")
        if isinstance(avant, dict):
            for k in ("collectionne", "favoris", "prix_min", "prix_max", "iq_min"):
                if k not in d:
                    p[k] = avant.get(k)
        if p["prix_min"] and p["prix_max"] and p["prix_min"] > p["prix_max"]:
            p["prix_min"], p["prix_max"] = p["prix_max"], p["prix_min"]
        self.reglages_sauver({"deals_profil": p})
        if coupes:
            return {**self.deals_profil_lire(), "ok": False, "pro_requis": not forfaits.est_pro(),
                    "erreur": (f"{fmax} joueurs suivis au plus" + (f" ({self.FAVORIS_MAX_PRO} avec Pro)" if not forfaits.est_pro() else "")
                               + " : " + ", ".join(coupes) + " pas ajouté" + ("s" if len(coupes) > 1 else ""))}
        if "vendeurs" in d:
            v = d.get("vendeurs")
            if isinstance(v, str):
                v = re.split(r"[\s,;]+", v)
            if v and not forfaits.est_pro():
                return {**self.deals_profil_lire(), "ok": False, "erreur": "Tes vendeurs à toi font partie de Pro", "pro_requis": True}
            _d.regler_vendeurs_perso(comptes.courant() if comptes.MULTI else "local", v or [])
        return self.deals_profil_lire()

    DEAL_SCORE_MIN = int(os.environ.get("LR_DEAL_SCORE_MIN") or 35)
    DEAL_ESTIMES = ("approx", "autre_saison", "unique", "autre_note")

    @staticmethod
    def _deals_qualite(items, delai_s=2.5):
        """Garde les deals solides (voir deals_liste, 16 nov 2026). Les ventes connues : cache seulement, aucun appel."""
        out, t0, memo = [], time.time(), {}
        for x in items or []:
            if not isinstance(x, dict):
                continue
            sc = x.get("score")
            if sc is not None and sc < Api.DEAL_SCORE_MIN:
                continue
            if x.get("valeur_source") in Api.DEAL_ESTIMES:
                continue
            t, v = str(x.get("titre") or ""), _float(x.get("valeur"))
            # 28 nov 2026 (nuit, vitesse) : le verdict d'un titre a sa valeur est garde 15 min d'un Radar a l'autre
            dq = Api._DQ.get((t, v)) if t and v else None
            if dq is not None and time.monotonic() - dq[0] < Api.DQ_S:
                if not dq[1]:
                    continue
                out.append(x)
                continue
            if t and v and time.time() - t0 < delai_s:
                try:
                    if t not in memo:
                        memo[t] = vendues.memes_cache(t, n=40, age_max=400 * 86400)
                    vc = memo[t] or {}
                    garde = not ((vc.get("nb") or 0) >= 3 and vc.get("mediane") and v > 2.5 * float(vc["mediane"]))
                    if len(Api._DQ) > 20000:
                        Api._DQ.clear()
                    Api._DQ[(t, v)] = (time.monotonic(), garde)
                    if not garde:
                        continue
                except Exception:
                    pass
            out.append(x)
        return out

    _DQ = {}
    DQ_S = 900.0

    VERIF_CHER = 0.20

    @staticmethod
    def _indices_verifier(annonces, delai_s=3.0):
        """16 nov 2026 (Mathieu : « une maniere grise de donner un hint a l'utilisateur de verifier le prix de certaines
        cartes ; valide les criteres les plus pertinents ») : x["verifier"] = les raisons, EN MOTS (aucun chiffre, aucun prix,
        aucune mediane ne sort) : « cher » (le prix est 20 %+ au-dessus des ventes deja connues de la meme carte : cache
        seulement, aucun appel) et « nouveau » (produit sorti il y a moins de 60 jours). Valide sur 18 463 achats simules
        (banc YG, 2 mois) : avec l'indice, mediane -27,5 % et 70 % perdent plus de 15 % ; sans, +3,4 % et 22 %."""
        import moment_yg
        t0, memo = time.time(), {}
        for x in annonces or []:
            if not isinstance(x, dict) or "verifier" in x:
                continue
            t = str(x.get("titre") or "")
            raisons = []
            try:
                if moment_yg.vague_de(t):
                    raisons.append("nouveau")
            except Exception:
                pass
            tot = _float(x.get("total"))
            if t and tot and time.time() - t0 < delai_s:
                try:
                    if t not in memo:
                        memo[t] = vendues.memes_cache(t, n=40, age_max=120 * 86400)
                    vc = memo[t] or {}
                    if (vc.get("nb") or 0) >= 3 and vc.get("mediane") and tot > float(vc["mediane"]) * (1 + Api.VERIF_CHER):
                        raisons.append("cher")
                    # 16 nov 2026 (« pourquoi cette carte est dans le Radar ? » : valeur 97 $, ventes a 1-11 $) : une valeur de
                    # deal 2,5 fois plus haute que les ventes connues de la meme carte : contredite, la tuile sort du Radar
                    if x.get("valeur") and (vc.get("nb") or 0) >= 3 and vc.get("mediane") and float(x["valeur"]) > 2.5 * float(vc["mediane"]):
                        x["contredit"] = True
                except Exception:
                    pass
            x["verifier"] = raisons

    POUR_MOI_PTS = {"joueur": 12, "type": 5, "budget": 3}
    # 16 nov 2026 (Mathieu, questionnaire : « B et plus seulement, C+ pour mes joueurs, jamais une base ; la limite inferieure
    # a 10 $ et laisser l'utilisateur choisir »)
    # 19 nov 2026 (Mathieu : « le Pro doit etre ultra precis ; pas de cartes a 20 $ ») : teste sur des ventes jamais vues, une
    # carte B garde sa valeur a peine plus qu'au hasard (54 %), A- 62 %, A 70 %, A+ 82 % ; le Radar Pro part donc de A- (encans)
    # et de A (prix fixe), a 30 $ et plus (le plancher n'enleve aucune precision). L'utilisateur peut elargir dans ses Filtres.
    RADAR_SCORE_MIN = int(os.environ.get("LR_RADAR_SCORE_MIN") or 82)        # A- et plus
    RADAR_SCORE_MIN_SUIVI = 76                                               # ses joueurs suivis : B+ et plus
    RADAR_PRIX_MIN = 30.0                                                    # sauf si l'utilisateur a choisi son prix minimum
    RADAR_FILTRE = True                                                      # (les tests du tri le coupent)

    # 18 nov 2026 (Mathieu : « enlever toutes les petites cartes que le monde vend 25 $ mais qui ont paye 2 $, qui ne sont pas
    # en enchere ; je ne veux pas ca dans la Pro ») : sans les comps (Pro, gratuit), une annonce a PRIX FIXE doit etre une
    # carte que le hobby recherche : A- et plus (B+ pour ses joueurs suivis). Les encans gardent la regle B. Aucun prix n'est
    # juge (licence eBay §9.5 : pas de prix modelise) : seulement la note de la carte. Ses prix cibles (alertes) restent.
    RADAR_FIXE_MIN = int(os.environ.get("LR_RADAR_FIXE_MIN") or 86)          # A (19 nov 2026 : A- -> A, 62 % -> 70 % au test)
    RADAR_FIXE_MIN_SUIVI = 82                                                # A-
    # 24 nov 2026 (Mathieu : « il nous faut beaucoup de cartes a proposer ; chaque personne collectionne des equipes et des
    # joueurs differents, donc notre Radar doit s'adapter aux demandes de chacun et leur offrir le meilleur ») : mesure sur nos
    # ventes des 90 derniers jours (30 $ et plus, ni base ni lot) : sur 522 joueurs qui se vendent, 343 (2 sur 3) n'ont AUCUNE
    # carte B+ (76) ou mieux : celui qui suit Evangelista, Dorofeyev ou Doan ne voyait rien, sans le savoir. La rangee d'un
    # joueur ou d'une equipe qu'IL a choisi de suivre n'est plus jamais vide : si la regle laisse moins de RADAR_RANGEE_MIN
    # cartes, on complete avec les meilleures de CE joueur (la plus haute note d'abord). Jamais une base, jamais un lot,
    # jamais une D ni une E, jamais sous son prix minimum. La lettre affichee reste la vraie. S'il a choisi lui-meme sa note
    # minimum dans les Filtres, son choix tient tel quel. « A la une » (la regle prouvee, vitrine.py) ne change pas.
    RADAR_RANGEE_MIN = 24
    RADAR_RECHERCHEES_LUES, RADAR_RECHERCHEES_MAX = 600, 200                   # 24 nov 2026 : « Tres recherchees », sous « A la une »
    RADAR_RANGEE_PLANCHER = 50                                               # C et plus

    @staticmethod
    def _radar_fixe_ok(x):
        if not isinstance(x, dict) or x.get("encan") or x.get("alerte_id"):
            return True
        sc = x.get("score_carte") if x.get("score_carte") is not None else x.get("score")
        if sc is None:
            return False
        # 19 nov 2026 (Mathieu : Draisaitl Extended a 41 $, Duchene Parkhurst SP, « on n'en veut pas ») : un joueur « en feu »
        # gagne un demi-cran (B+ -> A-) ; ce demi-cran ne suffit plus a faire entrer un PRIX FIXE dans le Radar Pro, et une
        # carte de base n'y entre jamais
        if x.get("sorte") == "D":
            return False
        import bareme_iq as _bq
        if set(x.get("pastilles_j") or []) & {"en_feu", "en_hausse", "buzz"}:
            sc = sc - _bq.FEU_PTS
        suivi = "joueur" in (x.get("pour_moi") or [])
        return sc >= (Api.RADAR_FIXE_MIN_SUIVI if suivi else Api.RADAR_FIXE_MIN)

    @staticmethod
    def _radar_digne(x, prix_min=None, iq_min=None, fixe_strict=False):
        if not isinstance(x, dict):
            return False
        # la regle du prix fixe tient tant que l'utilisateur n'a pas elargi lui-meme ses Filtres (« Toutes », « C et + »)
        if fixe_strict and (iq_min is None or float(iq_min) >= Api.RADAR_SCORE_MIN) and not Api._radar_fixe_ok(x):
            return False
        sc = x.get("score")
        lim = Api.RADAR_PRIX_MIN if prix_min is None else float(prix_min)
        tot = _float(x.get("total"))
        # 16 nov 2026 (Mathieu : « me donner la chance de mettre des cartes de tous les Slab Score si je veux ») : la note
        # minimum choisie dans les Filtres remplace la regle par defaut ; 0 = toutes les cartes (meme les bases)
        if iq_min is not None:
            if tot is not None and tot < lim:
                return False
            if not iq_min:
                return True
            return sc is not None and sc >= float(iq_min) and not (x.get("sorte") == "D" and float(iq_min) >= 50)
        if sc is None or x.get("sorte") == "D":                              # jamais une carte de base (ni un lot)
            return False
        suivi = "joueur" in (x.get("pour_moi") or [])
        if sc < (Api.RADAR_SCORE_MIN_SUIVI if suivi else Api.RADAR_SCORE_MIN):
            return False
        if tot is not None and tot < lim:
            return False
        return True

    _SORTES_NETTES = {"yg", "yg10", "yg_variante", "yg_renewed", "cup_rpa", "premier_rpa", "fw_auto", "ice_premieres", "opc_plat_auto", "bd_gems"}

    @staticmethod
    def _radar_meilleures(toutes, gardees, prix_min=None, masquees=()):
        """Les annonces d'une rangee suivie que la regle a ecartees, la meilleure note d'abord : de quoi completer la rangee
        (RADAR_RANGEE_MIN). Jamais une base ni un lot (sorte D), jamais sous C, jamais sous le prix minimum, jamais une masquee."""
        deja = {str(x.get("item_id")) for x in gardees or [] if isinstance(x, dict)}
        lim = Api.RADAR_PRIX_MIN if prix_min is None else float(prix_min)
        reste = []
        for x in toutes or []:
            if not isinstance(x, dict) or str(x.get("item_id")) in deja or str(x.get("item_id")) in masquees:
                continue
            sc, tot = x.get("score"), _float(x.get("total"))
            if sc is None or sc < Api.RADAR_RANGEE_PLANCHER or x.get("sorte") == "D" or (tot is not None and tot < lim):
                continue
            reste.append(x)
        reste.sort(key=lambda x: -float(x.get("score") or 0))
        return reste

    @staticmethod
    def _radar_rangee_suivie(toutes, gardees, prix_min=None, masquees=()):
        """Les tuiles d'une rangee suivie (une par carte) : celles de la regle d'abord, puis, s'il en manque, les meilleures de
        ce joueur ou de cette equipe (« elargi »), jusqu'a RADAR_RANGEE_MIN."""
        tuiles = Api._grouper_memes(gardees)
        if len(tuiles) >= Api.RADAR_RANGEE_MIN:
            return tuiles
        reste = Api._radar_meilleures(toutes, gardees, prix_min, masquees)
        if not reste:
            return tuiles
        for x in reste:
            x["elargi"] = True
        return Api._grouper_memes(list(gardees or []) + reste)[:Api.RADAR_RANGEE_MIN]

    @staticmethod
    def _grouper_memes(l, garder=10):
        """16 nov 2026 (Mathieu : « plusieurs annonces de la meme carte : montrer celle au meilleur prix, et les autres en un
        toucher ») : une tuile par carte (joueur, mots qui disent quelle carte, variante, numerotation, note) : la moins chere
        (total), avec « autres » (les autres annonces de la meme carte, moins chere d'abord)."""
        import bareme_iq as _bq
        groupes, ordre = {}, []
        for x in l or []:
            if not isinstance(x, dict):
                continue
            t = x.get("titre") or ""
            try:
                d = cartes_match._decoder_memo(t)
                g = d.get("grade") or {}
                var = tuple(sorted(set(m.lower() for m in _bq.YG_VAR.findall(cartes_match.norm(t)))))
                so_r = _bq.sorte(t)[1]
                # 16 nov 2026 (« meme carte » : « Series One Young Guns » et « 2026/2027 UD Young Guns » de Cole Hutson) : une
                # sorte bien definie (YG, Cup RPA, Future Watch...) suffit avec le joueur ; les mots du titre seulement pour le reste
                ident = () if so_r in Api._SORTES_NETTES else tuple(sorted(cartes_match.identite(t)[0]))
                cle = (cartes_match.norm(x.get("joueur") or cartes_match.joueur_du_titre(t) or ""), ident,
                       so_r, var, d.get("serie"), (g.get("cie"), g.get("note")) if g else None, bool(d.get("auto")), bool(d.get("patch")))
            except Exception:
                cle = ("_", x.get("item_id"))
            if cle not in groupes:
                groupes[cle] = []
                ordre.append(cle)
            groupes[cle].append(x)
        out = []
        for cle in ordre:
            L = sorted(groupes[cle], key=lambda y: (_float(y.get("total")) or 1e9))
            tete = L[0]
            if len(L) > 1:
                tete = dict(tete, n_autres=len(L) - 1,
                            autres=[{k: y.get(k) for k in ("item_id", "titre", "total", "url", "encan", "fin", "mises", "photo", "vendeur", "lieu")} for y in L[1:1 + garder]])
            out.append(tete)
        return out

    MARCHE_BAS_PTS = 6                 # 16 nov 2026 : un joueur cle au marche bas (marche_cles) monte dans le Radar

    @staticmethod
    def _pour_moi(annonces, prof):
        """16 nov 2026 : les raisons pour lesquelles une annonce est pour CET utilisateur (joueur suivi, sorte de carte qu'il
        collectionne, dans son budget) et les points qui la font monter dans son Radar (le score SlabIQ ne change pas)."""
        prof = prof or {}
        fav = [cartes_match.norm(f) for f in (prof.get("favoris") or []) if str(f).strip()]
        coll = set(prof.get("collectionne") or [])
        pmin, pmax = _float(prof.get("prix_min")), _float(prof.get("prix_max"))
        mb_ = {}
        for x in annonces or []:
            if not isinstance(x, dict) or "pour_moi" in x:
                continue
            t = x.get("titre") or ""
            pm = []
            if fav:
                tn = cartes_match.norm(t + " " + str(x.get("joueur") or ""))
                if any(f and f in tn for f in fav):
                    pm.append("joueur")
            if coll:
                d = cartes_match._decoder_memo(t) or {}
                ok = {"recrues": d.get("rc"), "autos": d.get("auto"), "patchs": d.get("patch"), "auto_patch": d.get("auto") and d.get("patch"),
                      "numerotees": bool(d.get("serie")) or bool(cartes_match.numero_serie(t)), "gradees": bool(d.get("grade"))}
                if any(ok.get(k) for k in coll):
                    pm.append("type")
            tot = _float(x.get("total"))
            if tot and (pmax or pmin) and (not pmax or tot <= pmax * 1.0001) and (not pmin or tot >= pmin):
                pm.append("budget")
            x["pour_moi"] = pm
            x["pour_moi_pts"] = sum(Api.POUR_MOI_PTS[k] for k in pm)
            # 16 nov 2026 (Mathieu : « savoir quand un joueur cle est plus bas qu'a l'habitude ») : il monte dans le Radar
            j_ = (x.get("joueur") or cartes_match.joueur_du_titre(t)) if signaux_marche_actifs() else None
            if j_:
                if j_ not in mb_:
                    try:
                        import marche_cles
                        mb_[j_] = marche_cles.bas(j_)
                    except Exception:
                        mb_[j_] = None
                    # 21 nov 2026 (Mathieu, Caufield : « le genre de joueur qu'on devrait avoir dans le Radar quand on cherche qui
                    # acheter ») : un joueur de la liste « A acheter » des Tendances (etabli, A ou B, pas en creux sur la glace,
                    # marche sous sa normale de 12 mois) monte aussi dans le Radar, avec son ecart
                    if not mb_[j_]:
                        e_ = a_acheter_noms().get(str(j_).lower())
                        if e_ is not None:
                            mb_[j_] = {"ecart_pct": e_}
                if mb_[j_]:
                    x["marche_bas"] = mb_[j_].get("ecart_pct") if mb_[j_].get("ecart_pct") is not None else True
                    x["pour_moi_pts"] += Api.MARCHE_BAS_PTS

    def joueurs_en_main(self):
        """21 nov 2026 (Mathieu : « donner une vraie plus-value ») : {joueur en minuscules: nombre de cartes que le compte a en
        main (En stock ou Listee)}. Tendances s'en sert : dans « A vendre », TES joueurs d'abord, avec « Tu en as N »."""
        out = {}
        try:
            c = self._db()
            try:
                rows = c.execute("SELECT COALESCE(joueur, ''), COALESCE(titre, '') FROM cartes WHERE statut IN ('En stock', 'Listée')").fetchall()
            finally:
                c.close()
            for j, t in rows:
                j = str(j or "").strip() or (cartes_match.joueur_du_titre(t) or "")
                if j:
                    out[j.lower()] = out.get(j.lower(), 0) + 1
        except Exception as e:
            print("Joueurs en main : " + repr(e)[:160], flush=True)
        return {"ok": True, "joueurs": out}

    def _profil_deals(self):
        """Le profil de deals du compte, pret a appliquer (None = rien de regle)."""
        p = self.reglages_lire().get("deals_profil")
        if not isinstance(p, dict) or not any(p.get(k) for k in ("collectionne", "favoris", "prix_min", "prix_max")):
            return None
        return p

    @staticmethod
    def _norm_fav(t):
        t = unicodedata.normalize("NFKD", str(t or "").lower())
        return " " + re.sub(r"[^a-z0-9]+", " ", "".join(c for c in t if not unicodedata.combining(c))).strip() + " "

    def _appliquer_profil(self, lst, p):
        """Ce que je collectionne (filtre), mon budget par carte (filtre), mes favoris (devant, avec une etoile)."""
        if not p:
            return lst
        import cartes_match
        import deals as _d
        coll = set(p.get("collectionne") or [])
        epoques, sortes = coll & {"recrues", "veterans", "legendes"}, coll & {"hits", "gradees"}
        pmin, pmax = p.get("prix_min"), p.get("prix_max")
        favs = [self._norm_fav(f) for f in p.get("favoris") or [] if len(str(f).strip()) >= 3]
        out = []
        for x in lst:
            t = x.get("titre") or ""
            if pmin and (x.get("total") or 0) < pmin or pmax and (x.get("total") or 0) > pmax:
                continue
            if coll:
                c = cartes_match._decoder_memo(t)
                an = c.get("annee")
                ep = "recrues" if _d.est_recrue(t) else ("legendes" if an and int(an) < 1995 else "veterans")
                if epoques and ep not in epoques:
                    continue
                if sortes:
                    hit = bool(c.get("auto") or c.get("patch") or (c.get("serie") is not None and int(c.get("serie")) <= 99))
                    if not (("hits" in sortes and hit) or ("gradees" in sortes and c.get("grade"))):
                        continue
            if favs:
                n = self._norm_fav(t + " " + str(x.get("joueur") or ""))
                if any(f in n for f in favs):
                    x = dict(x, favori=True)
            out.append(x)
        if favs:
            out = [x for x in out if x.get("favori")] + [x for x in out if not x.get("favori")]
        return out

    def _joueurs_a_moi(self):
        """Les joueurs de MON inventaire (normalises), pour mettre leurs deals un peu plus haut."""
        try:
            c = self._db()
            try:
                l = [r[0] for r in c.execute("SELECT DISTINCT joueur FROM cartes WHERE joueur IS NOT NULL AND joueur != '' LIMIT 300")]
            finally:
                c.close()
        except Exception:
            return []
        return [self._norm_fav(j) for j in l if len(str(j).strip()) >= 4]

    def _varier_deals(self, lst, bloc=6):
        """9 nov 2026 (Mathieu : « adapter les deals aux preferences, pour que tout le monde n'ait pas les memes cartes, les
        memes deals ») : l'ordre du « meilleur deal » reste le meme a grands traits (favoris d'abord, puis par paquets de
        qualite semblable), mais DANS chaque paquet de 6, l'ordre change d'un compte a l'autre (et d'un jour a l'autre) :
        deux personnes ne voient pas les memes deals en tete au meme moment. Les joueurs de mon inventaire montent en tete
        de leur paquet (x["a_moi"]). Les groupes (recrue ou non, de mon pays ou non, gros vendeur ou non) ne se melangent pas."""
        import comptes
        import deals as _d
        if len(lst) < 3:
            return lst
        cle = f"{comptes.courant() if comptes.MULTI else 'local'}|{datetime.now():%Y-%m-%d}"
        mes = self._joueurs_a_moi()
        h = lambda x: hashlib.sha256(f"{cle}|{x.get('item_id') or x.get('titre')}".encode()).hexdigest()
        for i, x in enumerate(lst):
            if mes and not x.get("favori"):
                n = self._norm_fav(str(x.get("titre") or "") + " " + str(x.get("joueur") or ""))
                if any(j in n for j in mes):
                    lst[i] = dict(x, a_moi=True)
        favs = [x for x in lst if x.get("favori")]
        reste = [x for x in lst if not x.get("favori")]
        groupe = lambda x: (bool(x.get("recrue")), bool(x.get("etranger")), _d.rang_honnete(x) == 3, bool(x.get("encan")))
        out, run = [], []
        def vider():
            for k in range(0, len(run), bloc):
                out.extend(sorted(run[k:k + bloc], key=lambda x: (not x.get("a_moi"), h(x))))
            run.clear()
        for x in reste:
            if run and groupe(run[-1]) != groupe(x):
                vider()
            run.append(x)
        vider()
        return favs + out

    def deals_recharger(self):
        """28 oct 2026 - admin : un tour du chasseur de deals tout de suite."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import deals as _d
        return {**_d.recharger(), "etat": self.deals_etat()}

    def deals_encans_rafraichir(self, n=80):
        """19 nov 2026 (Mathieu : « un bouton pour forcer le refresh des prix des encheres ») : admin, relit sur eBay la mise
        actuelle de chaque encan du Radar (les plus proches de la fin d'abord) ; une mise qui depasse la mise max sort des deals."""
        # 19 nov 2026 (Mathieu : « aucun bouton refresh auction dans Platine ») : admin ET Platine (les comps) ; une relecture
        # sert tout le monde pendant ENC_PAUSE_S (jamais deux fois les memes appels eBay coup sur coup)
        if not comps_permis(self):
            return {"ok": False, "erreur": "Réservé à Platine"}
        with Api._ENC_VERROU:
            d0 = Api._ENC_DERNIER
            if d0 and time.time() - d0[0] < Api.ENC_PAUSE_S:
                return {**d0[1], "deja": True}
            r = self._deals_encans_rafraichir0(n)
            if r.get("ok"):
                Api._ENC_DERNIER = (time.time(), r)
            return r

    ENC_PAUSE_S = 120
    _ENC_DERNIER = None
    _ENC_VERROU = threading.Lock()

    def _deals_encans_rafraichir0(self, n=80):
        import deals as _d
        from concurrent.futures import ThreadPoolExecutor
        maint = time.time()
        def _fin(x):
            try:
                return datetime.fromisoformat(str(x.get("fin")).replace("Z", "+00:00")).timestamp()
            except (TypeError, ValueError):
                return float("inf")
        enc = [x for x in (_d.lire().get("deals") or []) if isinstance(x, dict) and x.get("encan") and x.get("item_id") and _fin(x) > maint]
        enc = sorted(enc, key=_fin)[:max(1, min(int(n or 80), 150))]
        def un(x):
            try:
                a = ebay_compte.article(x["item_id"], frais=True)
            except (RuntimeError, OSError):
                return None
            if a.get("erreur") or not a.get("prix_cad"):
                return None
            port = a.get("port_cad") if a.get("port_cad") is not None else _d.PORT_INCONNU
            total = round(a["prix_cad"] + port, 2)
            return _d.maj_prix(x["item_id"], total, port, a.get("mises"), a.get("fin"), achat_=_d.achat(a), encan=a.get("encan"))
        with ThreadPoolExecutor(max_workers=6) as ex:
            res = list(ex.map(un, enc))
        lus = [r for r in res if r is not None]
        return {"ok": True, "encans": len(enc), "lus": len(lus), "retires": sum(1 for r in lus if r.get("retire"))}

    def deals_tour(self):
        """29 oct 2026 - admin : ou en est le chasseur (leger : l'ecran Deals le demande a chaque ouverture)."""
        if not self._est_admin():
            return {"ok": False}
        import deals as _d
        return {"ok": True, **_d.tour()}

    def deals_tester_vendeurs(self):
        """29 oct 2026 - admin : ce qu'eBay renvoie maintenant pour chaque vendeur suivi, et pourquoi un encan est garde."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import deals as _d
        return _d.tester_vendeurs()

    def deals_etat(self):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import deals as _d
        # 28 oct 2026 : la reconnaissance photo aussi (modele utilise, derniere erreur d'Anthropic sans la cle)
        return {**_d.etat(), "vision_modele": vision._MODELE_OK["m"] or vision.MODELE, "vision_erreur": vision.derniere_erreur()}

    def admin_resume(self):
        """Tout ce que la console affiche au premier coup d'oeil."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import admin
        import demandes
        import nouveaux_produits
        a = admin.abonnes()
        dm = demandes.liste("ouvertes")
        s = admin.sante()
        return {"ok": True, "abonnes": {k: v for k, v in a.items() if k != "comptes"},
                "demandes": {"ouvertes": dm["ouvertes"], "nouvelles": dm["nouvelles"]},
                "a_ajouter": len(nouveaux_produits.liste()), "erreurs_24h": sum(1 for e in s["erreurs"] if str(e["le"]) > (datetime.now() - timedelta(days=1)).isoformat()),
                "ebay": s["ebay"], "version": s["version"], "version_app": s.get("version_app"), "demarre_le": s.get("demarre_le"),
                "en_ligne_h": s.get("en_ligne_h"), "vendues": vendues.statut(), "photos": s.get("photos"),
                "taches": s.get("taches"), "disque": s.get("disque"), "veille": self._veille_resume(),
                "demande_legale": self._demande_legale_statut(), "banc": self._banc_resume(), "highlightly": self._highlightly_statut(), "indice": self._indice_statut(), "score_slab": self._score_statut(),
                "types_cartes": self._types_statut(), "avis_site": self._avis_site_statut()}

    @staticmethod
    def _avis_site_statut():
        try:
            import avis_site
            r = avis_site.pour_admin()
            return {"nb": r["nb"], "a_approuver": r["a_approuver"]}
        except Exception:
            return {}

    @staticmethod
    def _banc_resume():
        try:
            import banc
            return banc.resume()
        except Exception as e:
            return {"erreur": str(e)[:120]}

    @staticmethod
    def _score_statut():
        try:
            import score_modele
            import score_appris
            m = score_modele.charger()
            st = score_appris.statut()
            out = {**score_modele.BANC, "actif": m is not None, "source": (m or {}).get("source"), "reappris": st}
            if st.get("actif") and st.get("mesure"):           # la mesure du dernier reapprentissage accepte remplace celle du banc
                out.update(precision=st["mesure"].get("precision"), confiance=st["mesure"].get("confiance"),
                           ventes_test=st["mesure"].get("ventes_test"), ventes_apprentissage=st["mesure"].get("ventes_apprentissage"),
                           le=(st.get("le") or "")[:10])
            return out
        except Exception as e:
            return {"erreur": str(e)[:120]}

    @staticmethod
    def _indice_statut():
        try:
            import indice_joueurs
            return {**indice_joueurs.statut(), "top": indice_joueurs.top(10, actifs=True), "legendes": indice_joueurs.top(5, "legende", actifs=False),
                    "creux": indice_joueurs.top(8, "en_creux", actifs=True) + indice_joueurs.top(4, "rebond", actifs=True),
                    "creux_bilan": indice_joueurs.creux_bilan()}
        except Exception as e:
            return {"erreur": str(e)[:120]}

    @staticmethod
    def _highlightly_statut():
        try:
            import highlightly
            return highlightly.statut()
        except Exception as e:
            return {"erreur": str(e)[:120]}

    # 16 nov 2026 (Mathieu : « une page admin dashboard ultra complete a la Shopify pour le lancement ») : le tableau du CEO
    def admin_ceo(self):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import ceo
        return ceo.tableau(self)

    def admin_ceo_sauver(self, d=None):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import ceo
        return ceo.sauver(d or {})

    def admin_highlightly_test(self, nom=None, sport=None):
        """10 nov 2026 (Mathieu : « teste le tout et assure-toi que c'est securitaire ») : un essai en direct (admin)."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import highlightly
        sp = sport if sport in highlightly.SPORTS else "hockey"
        return highlightly.test(re.sub(r"[^\w .'-]", "", str(nom or "Connor McDavid"))[:60] or "Connor McDavid", sp)

    # 15 nov 2026 (Mathieu : « prends toute la data qu'il faut, il reste 8 000 credits ; fais tout ») : la banque Young Guns
    # (18 mois de ventes CompSniper, l'offre du jour, les nouvelles) pour entrainer SlabIQ sur le timing. Admin seulement.
    def admin_banque_yg(self):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import banque_yg
        import historique
        return {**banque_yg.bilan(), "compsniper": historique.etat(), "reserve_app": banque_yg.RESERVE_APP}

    def admin_banque_yg_lancer(self, plafond=6000):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import banque_yg
        try:
            plafond = max(10, min(20000, int(plafond)))
        except (TypeError, ValueError):
            plafond = 6000
        return banque_yg.lancer(plafond)

    # 22 nov 2026 (Mathieu : « fais le mega test CompSniper ») : 3 ans de ventes de la meme carte, collectees sur le serveur
    def admin_mega_test(self):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import mega_test
        return mega_test.bilan()

    def admin_mega_test_lancer(self, plafond=None):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import mega_test
        try:
            plafond = max(10, min(30000, int(plafond))) if plafond else None
        except (TypeError, ValueError):
            plafond = None
        if plafond:
            mega_test._run_maj(plafond=plafond)
        return mega_test.lancer(plafond)

    # 26 nov 2026 (Mathieu : « on y va pour le mega test pour donnees PSA, juste me dire quand le partir ») : les ventes PSA 10 et
    # PSA 9 de chaque joueur, puis la version raw de chaque carte vue en PSA 10 (banque_psa.py). Une base a part, admin seulement.
    def admin_banque_psa(self):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import banque_psa
        return banque_psa.bilan()

    def admin_banque_psa_lancer(self, plafond=None):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import banque_psa
        try:
            plafond = max(10, min(30000, int(plafond))) if plafond else None
        except (TypeError, ValueError):
            plafond = None
        if plafond:
            banque_psa._run_maj(plafond=plafond)
        return banque_psa.lancer(plafond)

    # 26 nov 2026 (Mathieu : « savoir les cartes qui valent le plus la peine d'etre gradees [...] on va commencer a l'implanter
    # dans Admin, le temps qu'elle soit parfaite ») : la liste « A grader » (a_grader.py) : raw, PSA 10 et PSA 9 de la MEME
    # carte sur la meme periode, ce qui reste apres les frais. Des prix : ADMIN seulement.
    def admin_a_grader(self):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import a_grader
        return a_grader.page()

    def admin_a_grader_calculer(self):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import a_grader
        return a_grader.lancer()

    # 15 nov 2026 (Mathieu : « on ne doit jamais arreter d'iterer et d'ameliorer SlabIQ ») : le moment d'achat (Young Guns),
    # ses regles en place, chaque iteration de la semaine (garde ou change, et pourquoi) et le journal en direct
    def admin_moment_yg(self):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import moment_yg
        out = moment_yg.bilan()
        out["en_cours"] = bool(_MOMENT_ETAT["en_cours"])
        return out

    def admin_moment_yg_iterer(self):
        """Une iteration tout de suite (en fond : ~20 s)."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        if _MOMENT_ETAT["en_cours"]:
            return {"ok": True, "deja": True}

        def tache():
            _MOMENT_ETAT["en_cours"] = True
            try:
                import banque_yg
                import moment_yg
                moment_yg.iterer_maintenant()
                banque_yg._meta("itere_le", time.time())
            except Exception as e:
                print("Moment YG (iteration) : " + repr(e)[:160], flush=True)
            finally:
                _MOMENT_ETAT["en_cours"] = False
        threading.Thread(target=tache, daemon=True, name="moment-yg-iterer").start()
        return {"ok": True, "lancee": True}

    def admin_banc_lancer(self):
        """10 nov 2026 : relancer le banc de validation tout de suite (admin)."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import banc
        banc._ETAT["le"] = 0.0
        if banc._ETAT["en_cours"]:
            return {"ok": True, "deja": True}
        d = banc.lire()
        if d.get("dernier"):
            d = dict(d)
            d["dernier"] = dict(d["dernier"], le="")       # force une nouvelle passe aujourd'hui
            banc._ecrire(d)
        return {"ok": True, "lance": banc.passe_si_besoin()}

    @staticmethod
    def _types_statut():
        """12 nov 2026 : les types de cartes (nos ventes) : quand, combien, fiabilite, et le test avant / apres du score carte."""
        try:
            import types_cartes
            d = types_cartes.lire()
            if not d:
                return None
            return {"le": d.get("le"), "ventes": d.get("ventes"), "types": len(d.get("types") or {}), "fiabilite": d.get("fiabilite"),
                    "mesure": d.get("mesure"), "actif": types_cartes.aide()}
        except Exception:
            return None

    @staticmethod
    def _demande_legale_statut():
        try:
            import demande_legale
            return demande_legale.statut()
        except Exception as e:
            return {"erreur": str(e)[:120]}

    @staticmethod
    def _veille_resume():
        try:
            import veille_ebay
            return veille_ebay.resume()
        except Exception as e:
            return {"erreur": str(e)[:120]}

    def veille_ebay_maintenant(self):
        """Admin : refaire la veille eBay tout de suite (frais, regles, douanes)."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import veille_ebay
        r = veille_ebay.rafraichir()
        return dict(r, veille=veille_ebay.resume())

    def deals_pourquoi(self, lien, titre=None, prix=None):
        """8 nov 2026 (Mathieu : « on aurait du capter ca », une Martone Young Guns vendue 28 $) : POURQUOI une annonce n'est
        pas sortie dans les deals, etape par etape (admin). lien = lien ou numero eBay ; une annonce terminee ne se relit plus
        chez eBay : son titre et son prix suffisent (titre, prix). Ventes : le cache, sinon UNE recherche (geste de l'admin).
        -> {ok, etapes: [{ok, quoi, detail}], verdict}"""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import cartes_match
        import deals as _d
        import re as _re
        et = []
        add = lambda ok, quoi, det="": et.append({"ok": ok, "quoi": quoi, "detail": det})
        m = _re.search(r"(?<!\d)(\d{9,15})(?!\d)", str(lien or ""))
        a = None
        if m:
            try:
                a = ebay_compte.article(m.group(1), fond=False, frais=True)
            except Exception as e:
                add(None, "Annonce eBay", "pas relue (" + str(e)[:80] + ") : terminée ? Le titre et le prix tapés servent")
        if a is None:
            if not titre:
                return {"ok": False, "erreur": "Annonce terminée ou introuvable : entre aussi son titre et son prix"}
            a = {"titre": titre, "prix_cad": _float(prix) or 0, "port_cad": None, "encan": True, "item_id": m.group(1) if m else ""}
        t = a.get("titre") or ""
        total = _d._total(a)
        maint = datetime.now(timezone.utc)
        if a.get("vendeur") is not None and a.get("fin"):
            add(True, "Annonce", f"{'encan' if a.get('encan') else 'prix fixe'} · {a.get('mises') or 0} mise(s) · {round(total or 0, 2)} $ port compris · vendeur {a.get('vendeur')} ({a.get('vendeur_score')})")
            if a.get("encan"):
                ok = _d.encan_admis(a, maint)
                add(ok, "Fenêtre des encans", "dans la fenêtre (24 h et au moins 1 mise ; 5 j chez Savage, Remi, CF31)" if ok else
                    "hors fenêtre : finie, plus de 24 h avant la fin, ou aucune mise")
            pm = _d.petit_ou_moyen(a)
            add(pm, "Balayage des petits vendeurs", "petit ou moyen vendeur : balayé" if pm else "très gros vendeur : pas dans le balayage (seulement les recherches de cartes)")
            if a.get("encan") and total:
                add(None, "Couverture", ("encans hockey de " + str(_d.BALAYAGE_PRIX_MIN) + " $ et plus : couverts sur 24 h") if total >= _d.BALAYAGE_PRIX_MIN
                    else "mise sous " + str(_d.BALAYAGE_PRIX_MIN) + " $ : vue seulement dans les dernières heures (les milliers d'encans à 1 $ passent avant)")
            if _d.vendeur_risque(a):
                add(False, "Vendeur", "écarté : vendeur à risque (peu d'évaluations ou trop de négatives)")
        cib = cartes_match.cible_titre(t)
        if cib.get("exclu") or not cib.get("joueur"):
            add(False, "Carte reconnue", "lot ou joueur non reconnu dans le titre")
            return {"ok": True, "etapes": et, "verdict": "Pas jugée : le titre ne dit pas assez quelle carte c'est.", "titre": t}
        add(not cartes_match.abimee(t), "Carte reconnue", f"{cib.get('joueur')} · recherche « {cartes_match.requete_ebay(cib)} »" + (" · ABÎMÉE : écartée" if cartes_match.abimee(t) else ""))
        ventes = []
        try:
            vs = vendues.memes(t, requete=False, fond=False)
            ventes = [v for v in vs.get("ventes") or [] if v.get("prix")]
            if vs.get("erreur"):
                add(None, "Ventes (SoldComps)", str(vs["erreur"]))
        except Exception as e:
            add(None, "Ventes (SoldComps)", str(e)[:100])
        try:
            cand = _d.bassin_partage().candidats(cib)
        except Exception:
            cand = []
        va = _d.valeur_ou_saison(a, ventes + cand, [], cib=cib)
        memes = _d.memes_ventes(cib, ventes + cand)
        if not va:
            add(False, "Valeur", f"aucune valeur sûre : {len(memes)} vente(s) de la même carte (il en faut 3, ou 2 pour un hit ancien)")
            return {"ok": True, "etapes": et, "verdict": "Pas un deal : pas assez de ventes de cette carte pour une valeur sûre.", "titre": t}
        v, src, n = va[0], va[1], va[2]
        add(True, "Valeur", f"{round(v)} $ · {n} vente(s) · source {src}")
        tx = _d.taxe_de(a, valeur=v)                 # 24 nov 2026 : hors Canada, la surtaxe au prix max (pas au prix du moment)
        pmx = _d.prix_max(v, taxe=tx)
        port = a.get("port_cad")
        mise_max = round(pmx - _d.port_eff(port), 2)
        mise = round((total or 0) - (port or 0), 2)
        okp = bool(total) and total <= pmx
        add(okp, "Prix", f"{'mise' if a.get('encan') else 'prix'} {mise} $ · mise max {mise_max} $ (30 % et 15 $ de profit au moins, taxes {round(tx * 100)} % et port compris)")
        verdict = ("C'est un deal à ce prix : il aurait dû sortir si l'annonce était dans la fenêtre et balayée." if okp
                   else f"Pas un deal à ce prix : il fallait {mise_max} $ ou moins (la carte vaut environ {round(v)} $).")
        return {"ok": True, "etapes": et, "verdict": verdict, "titre": t, "valeur": v, "mise_max": mise_max}

    def admin_abonnes(self):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import admin
        return {"ok": True, **admin.abonnes()}

    def admin_supprimer_compte(self, cid, nom_confirme):
        """13 nov 2026 : l'admin supprime un compte (garde-fous dans admin.supprimer_compte)."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import admin
        import comptes
        return admin.supprimer_compte(str(cid), comptes.courant(), nom_confirme)

    def admin_offrir_pro(self, cid, jours=None):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import admin
        return admin.offrir_pro(str(cid), None if jours is None else int(_float(jours) or 0))

    def admin_prolonger_essai(self, cid, jours=7):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import admin
        return admin.prolonger_essai(str(cid), int(_float(jours) or 7))

    def admin_entrainement(self):
        """3 nov 2026 : la banque d'entrainement de l'analyseur (combien d'exemples, avec vraie note, sous-notes, gros plans)."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import entrainement
        return {"ok": True, **entrainement.stats(), "export": "/admin/entrainement.zip"}

    def admin_reference_ajouter(self, d):
        """3 nov 2026 : une carte gradee de reference (photos, note, defaut connu) dans la banque d'entrainement."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import entrainement
        r = entrainement.ajouter_reference(d or {})
        return {**r, **({"stats": entrainement.stats()} if r.get("ok") else {})}

    def admin_donnees(self):
        """5 dec 2026 (Mathieu : « quel indicateur me montre que + X ventes ont ete analysees, que le test a ete refait ? ») :
        ce que le serveur a appris et quand (donnees_vivantes) : des comptes et des dates, aucun prix."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import admin
        import donnees_vivantes
        try:
            s = admin.sante()
        except Exception:
            s = {}
        r = donnees_vivantes.resume(taches=s.get("taches") or {})
        r["demarre_le"] = s.get("demarre_le")
        r["en_ligne_h"] = s.get("en_ligne_h")
        return r

    def admin_sante(self):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import admin
        return {"ok": True, **admin.sante()}

    def admin_catalogue(self):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import admin
        return {"ok": True, **admin.catalogue_etat()}

    def admin_contributions(self):
        """31 oct 2026 : les checklists des utilisateurs en attente (la validation automatique a trouve quelque chose)."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import comptes
        import contributions
        l = contributions.liste_attente()
        for x in l:
            e = comptes.info(x.get("compte")) or {} if comptes.MULTI else {}
            x["par"] = e.get("ebay_username") or e.get("username") or None
        return {"ok": True, "attente": l}

    def admin_contribution(self, pid, action):
        """action : publier | refuser (en attente) | retirer (publie par un utilisateur). Rien n'est efface."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import contributions
        f = {"publier": contributions.publier, "refuser": contributions.refuser, "retirer": contributions.retirer}.get(str(action))
        if not f:
            return {"ok": False, "erreur": "Action inconnue"}
        r = f(pid)
        self._EV_CACHE.clear()
        return r

    def admin_remettre(self, cle):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import admin
        return admin.remettre(str(cle or ""))

    def activite_page(self, page):
        """9 nov 2026 : l'app dit quel ecran est ouvert (la route seulement), pour le tableau d'activite de l'admin."""
        try:
            import activite
            import comptes
            activite.noter_page(page, comptes.courant())
        except Exception:
            pass
        return {"ok": True}

    def admin_activite(self, jours=30):
        """9 nov 2026 (Mathieu : « un statsboard : l'activite, les pages les plus utilisees, les fonctions les moins
        utilisees, tous les commentaires regroupes par categorie, ce qui est a faire »)."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import activite
        import admin
        import demandes
        try:
            jours = max(1, min(90, int(jours or 30)))
        except (TypeError, ValueError):
            jours = 30
        fonctions = [n for n in dir(type(self)) if not n.startswith("_") and callable(getattr(type(self), n, None))]
        act = activite.resume(jours, fonctions)
        a = admin.abonnes()
        # les commentaires (demandes), regroupes par categorie de l'agent, avec ce qui est a faire
        items = demandes.lire().get("items") or []
        lim = (datetime.now() - timedelta(days=jours)).isoformat()
        cats = {}
        for x in items:
            if str(x.get("le") or "") < lim:
                continue
            ia = x.get("ia") or {}
            c = ia.get("categorie") or "a_trier"
            g = cats.setdefault(c, {"categorie": c, "n": 0, "ouvertes": 0, "a_faire": []})
            g["n"] += 1
            if x.get("statut") in ("nouveau", "en_cours"):
                g["ouvertes"] += 1
                if ia.get("a_faire") and not ia.get("pareil_que"):
                    g["a_faire"].append({"id": x["id"], "priorite": ia.get("priorite") or 3, "resume": ia.get("resume") or str(x.get("texte") or "")[:120],
                                         "a_faire": ia.get("a_faire"), "le": x.get("le")})
        for g in cats.values():
            g["a_faire"].sort(key=lambda y: (y["priorite"], str(y["le"])))
            g["a_faire"] = g["a_faire"][:12]
        return {"ok": True, **act, "abonnes": {k: v for k, v in a.items() if k != "comptes"},
                "commentaires": sorted(cats.values(), key=lambda g: (-g["ouvertes"], -g["n"]))}

    def admin_demandes(self, statut="ouvertes"):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import demandes
        import vision
        return {"ok": True, "agent": vision.disponible(), **demandes.liste(statut or None)}

    # 4 dec 2026 (Mathieu : « 5 etoiles avec ou sans commentaire et cliquer envoyer ») : la note donnee sur le SITE
    # (l'app iPhone garde la fenetre d'Apple). Une note par compte ; voir avis_site.py.
    def avis_site_etat(self):
        import comptes
        import avis_site
        cid = comptes.courant() if comptes.MULTI else None
        if not cid:
            return {"ok": False, "erreur": "Connexion requise"}
        return {"ok": True, "avis": avis_site.de(cid)}

    def avis_site_envoyer(self, note, texte="", lang="fr"):
        import comptes
        import avis_site
        cid = comptes.courant() if comptes.MULTI else None
        if not cid:
            return {"ok": False, "erreur": "Connexion requise"}
        info = comptes.info(cid) or {}
        test = bool(info.get("demo") or self._est_admin_compte() or (info.get("env") or "production") in ("sandbox", "demo"))
        return avis_site.enregistrer(cid, note, texte, compte_test=test, lang=lang if lang in ("fr", "en") else "fr")

    def admin_avis_site(self):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import comptes
        import avis_site
        return avis_site.pour_admin(comptes.info)

    def admin_avis_site_afficher(self, compte, visible=True):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import avis_site
        return avis_site.afficher(str(compte or "")[:80], bool(visible))

    def admin_repondre(self, did, texte=None, statut=None):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import demandes
        return demandes.repondre(str(did), texte, statut)

    def admin_trier(self, did):
        """Relance l'agent sur une demande (apres une panne, ou pour un nouveau brouillon)."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import demandes
        ia = demandes.trier(str(did))
        return {"ok": bool(ia), "ia": ia, **({} if ia else {"erreur": "L'agent n'a pas répondu (clé Anthropic absente ou budget du mois atteint)"})}

    def admin_brief(self):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import demandes
        return {"ok": True, "texte": demandes.brief()}

    # -- demandes des utilisateurs (tous les comptes) --
    def demande_envoyer(self, d):
        import comptes
        import demandes
        d = d or {}
        cid = comptes.courant() if comptes.MULTI else "local"
        info = comptes.info(cid) if comptes.MULTI else {}
        return demandes.envoyer(d.get("type"), d.get("texte"), cid, (info or {}).get("username"),
                                d.get("langue") or self.reglages_lire().get("langue") or "fr", d.get("page"))

    def demandes_reponses(self):
        import comptes
        import demandes
        return demandes.mes_reponses(comptes.courant() if comptes.MULTI else "local")

    def demande_lue(self, did):
        import comptes
        import demandes
        return demandes.marquer_lu(comptes.courant() if comptes.MULTI else "local", str(did))

    # -- 24 oct 2026 : ne manquer aucun nouveau produit (eBay chaque semaine + demandes des utilisateurs) --------
    def produits_a_ajouter(self):
        import nouveaux_produits
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        d = nouveaux_produits.lire()
        return {"ok": True, "produits": nouveaux_produits.liste(), "maj": d.get("maj")}

    def produits_detecter(self):
        import nouveaux_produits
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        return nouveaux_produits.detecter()

    def produit_ignorer(self, cle):
        import nouveaux_produits
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        return nouveaux_produits.ignorer(str(cle or ""))

    def produit_demander(self, nom, sport=None):
        import comptes
        import nouveaux_produits
        return nouveaux_produits.demander(nom, sport or self.reglages_lire().get("sport"), comptes.courant() if comptes.MULTI else "local")

    def admin_vue(self, vue=None):
        """10 nov 2026 : l'admin choisit sa vue : « admin » (la sienne), « pro » ou « gratuit » (comme un utilisateur).
        Seul le VRAI admin peut changer ; la vue simulee ne donne jamais plus que ce qu'un utilisateur a."""
        if not self._est_admin(reel=True):
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        try:
            from flask import has_request_context, session
            if vue is not None and has_request_context():
                vue_poser(vue)
                session.pop("vue_admin", None)          # l'ancienne place (le temoin) : plus utilisee
        except Exception:
            pass
        return {"ok": True, "vue": vue_simulee() or "admin"}

    def _est_admin(self, reel=False):
        if not reel and vue_simulee() and self._est_admin0():
            return False                         # 10 nov 2026 : l'admin regarde l'app comme un utilisateur
        return self._est_admin0()

    def _est_admin0(self):
        """L'admin, pour de vrai : un compte admin (_est_admin_compte) ET, en ligne, la 2e verification de CETTE session.
        8 nov 2026 (Mathieu : « ultra securise », « oui pour la validation cell ») : un compte admin vole (temoin de session
        copie, telephone emprunte...) n'ouvre pas la console : il faut le code envoye sur l'iPhone de l'admin (ou le code
        de secours LOCKERROOM_ADMIN_CODE de Render). Sans iPhone relie ni code de secours, la verification ne peut pas
        avoir lieu : l'admin garde l'acces (jamais bloque dehors) et la console lui demande d'en activer une."""
        if not self._est_admin_compte():
            return False
        import comptes
        if not comptes.MULTI:
            return True
        return self._admin_verifie() or not self._admin_verif_possible()

    _ADMIN_CODES = {}
    ADMIN_VERIF_S = 30 * 86400            # une session confirmee le reste 30 jours

    def _admin_verifie(self):
        try:
            from flask import has_request_context, session
            if not has_request_context():
                return True                    # taches de fond (pas une requete d'un navigateur)
            return time.time() - float(session.get("admin2_le") or 0) < self.ADMIN_VERIF_S
        except Exception:
            return False

    def _jetons_admin(self, ajouter=None):
        """Les iPhone de CONFIANCE pour le code admin. Un temoin de session vole pourrait enregistrer SON telephone
        (push_enregistrer) puis recevoir le code : seuls comptent les jetons deja la au premier usage (l'iPhone de
        l'admin) et ceux enregistres depuis une session admin deja confirmee."""
        try:
            with _verrou:
                c = self._db()
                try:
                    c.execute("CREATE TABLE IF NOT EXISTS push_jetons (jeton TEXT PRIMARY KEY, plateforme TEXT, le TEXT)")
                    c.execute("CREATE TABLE IF NOT EXISTS push_admin (jeton TEXT PRIMARY KEY, le TEXT)")
                    if not c.execute("SELECT 1 FROM push_admin WHERE jeton='*init*'").fetchone() and \
                            c.execute("SELECT 1 FROM push_jetons LIMIT 1").fetchone():     # le 1er iPhone relie : celui de l'admin
                        c.execute("INSERT OR IGNORE INTO push_admin VALUES ('*init*', ?)", (_maintenant(),))
                        c.execute("INSERT OR IGNORE INTO push_admin SELECT jeton, ? FROM push_jetons", (_maintenant(),))
                    if ajouter:
                        c.execute("INSERT OR IGNORE INTO push_admin VALUES (?, ?)", (ajouter, _maintenant()))
                    c.commit()
                    return [r[0] for r in c.execute("SELECT a.jeton FROM push_admin a JOIN push_jetons j ON j.jeton = a.jeton")]
                finally:
                    c.close()
        except Exception:
            return []

    def _admin_verif_possible(self):
        import apns
        # 25 nov 2026 (Mathieu, le soir ou il a mis les cles APNs : plus d'admin sur son iPhone) : une cle APNs illisible ne
        # peut envoyer aucun code : la verification n'est PAS possible, l'admin garde l'acces (jamais bloque dehors)
        return bool(os.environ.get("LOCKERROOM_ADMIN_CODE")) or (apns.pret() and bool(self._jetons_admin()))

    def admin_verif_envoyer(self):
        """Envoie un code a 6 chiffres (5 min) sur l'iPhone de l'admin (notification)."""
        import apns
        import comptes
        import secrets as _s
        if not self._est_admin_compte():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        cid = comptes.courant() or "local"
        code = f"{_s.randbelow(10 ** 6):06d}"
        self._ADMIN_CODES[cid] = {"h": hashlib.sha256(code.encode()).hexdigest(), "fin": time.time() + 300, "essais": 0}
        n = 0
        if apns.actif():
            for j in self._jetons_admin():
                if apns.envoyer(j, "SlabCoach · code admin", f"Ton code : {code} (5 min). Si ce n'est pas toi, ignore ce message.") == "ok":
                    n += 1
        return {"ok": True, "envoye": n, "secours": bool(os.environ.get("LOCKERROOM_ADMIN_CODE"))}

    def admin_verif_valider(self, code):
        import comptes
        import hmac as _h
        from flask import session
        if not self._est_admin_compte():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        cid = comptes.courant() or "local"
        brut = str(code or "").strip()
        e = self._ADMIN_CODES.get(cid)
        ok = False
        if e and time.time() < e["fin"] and e["essais"] < 5:
            e["essais"] += 1
            ok = _h.compare_digest(hashlib.sha256(re.sub(r"\D", "", brut).encode()).hexdigest(), e["h"])
        secours = os.environ.get("LOCKERROOM_ADMIN_CODE") or ""
        if not ok and secours and len(secours) >= 8:
            k = ("secours", cid)
            n = self._ADMIN_CODES.setdefault(k, {"essais": 0, "le": time.time()})
            if time.time() - n["le"] > 900:
                n.update(essais=0, le=time.time())
            if n["essais"] < 5:
                n["essais"] += 1
                ok = _h.compare_digest(brut, secours)
        if not ok:
            return {"ok": False, "erreur": "Code invalide ou expiré"}
        self._ADMIN_CODES.pop(cid, None)
        session["admin2_le"] = time.time()
        return {"ok": True}

    def _est_admin_compte(self):
        """Qui ajoute les produits au catalogue (pour TOUS les comptes) : le PC de Mathieu, et en ligne les comptes eBay
        listes dans LOCKERROOM_ADMINS (Render). Les utilisateurs n'ont jamais de fichier a telecharger."""
        import comptes
        if not comptes.MULTI:
            return True
        # 27 oct 2026 (revue de securite) : seulement une identite VERIFIEE. Le nom d'un compte Apple / Google est choisi
        # par la personne (on pourrait s'appeler comme l'admin) : il ne compte pas. Valent : le pseudo eBay confirme par eBay,
        # ou l'identifiant du compte SlabCoach.
        cid = comptes.courant()
        e = comptes.info(cid) or {}
        verifies = {cid, e.get("ebay_username")}
        if e.get("env") in ("production", "sandbox"):          # compte cree par « Se connecter avec eBay »
            verifies.add(e.get("username"))
        verifies = {str(x).strip().lower() for x in verifies if x}
        admins = {x.strip().lower() for x in os.environ.get("LOCKERROOM_ADMINS", "").split(",") if x.strip()}
        return bool(verifies & admins)

    def catalogue_importer(self, d):
        """d : {fichier (data URL ou base64), nom_fichier, produit_id (produit existant) | nom, saison, marque, sport}."""
        import base64
        import checklist_import
        import comptes
        import contributions
        d = dict(d or {})
        # 31 oct 2026 (Mathieu : « si un breaker veut un produit, il upload l'Excel ; notre programme s'occupe du reste, le
        # publie pour les autres utilisateurs et le valide aussi ») : tout le monde peut envoyer une checklist. Un utilisateur
        # ne remplace jamais un produit existant ; la validation automatique decide : publie, ou en attente pour l'admin.
        admin = self._est_admin()
        compte = (comptes.courant() if comptes.MULTI else "local") or "?"
        if not admin:
            d.pop("produit_id", None)
            if not contributions.quota_prendre(compte):
                return {"ok": False, "erreur": f"{contributions.MAX_JOUR} fichiers par jour au plus : réessaie demain"}
        brut_txt = str(d.get("fichier") or "")
        brut_txt = brut_txt.split(",", 1)[1] if brut_txt.startswith("data:") else brut_txt
        try:
            brut = base64.b64decode(brut_txt)
        except (ValueError, TypeError):
            return {"ok": False, "erreur": "Fichier illisible"}
        if not brut or len(brut) > 12_000_000:
            return {"ok": False, "erreur": "Fichier vide ou trop lourd (12 Mo au plus)"}
        nom_f = str(d.get("nom_fichier") or "checklist.xlsx")
        existant = catalogue.charger(d.get("produit_id")) if d.get("produit_id") else None
        sport = sports.valide(d.get("sport") or (existant or {}).get("sport") or self.reglages_lire().get("sport"))
        try:
            lu = checklist_import.lire(brut, nom_f, sport)
        except Exception as e:
            return {"ok": False, "erreur": "Fichier non reconnu : " + type(e).__name__}
        if lu["lignes"] < 5:
            return {"ok": False, "erreur": "Aucune checklist reconnue dans ce fichier (il faut le .xlsx ou .csv de GTS ou Beckett)"}
        modele = None
        if existant:
            prod = checklist_import.fusionner(existant, lu)
        else:
            # 30 oct 2026 (Mathieu : « l'app doit reconnaitre directement le produit avec le Excel ») : le nom du fichier s'il
            # dit la saison, sinon le titre ecrit dans le fichier (GTS / Beckett), puis le produit du catalogue qui y correspond
            nom_fic = checklist_import.nom_devine(nom_f)
            if not re.search(r"(19|20)\d{2}", nom_fic) and lu.get("titre_doc"):
                nom_fic = checklist_import.nom_devine(lu["titre_doc"])
            nom = re.sub(r"\s+", " ", str(d.get("nom") or "") or nom_fic).strip()
            pid0 = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()).strip("-")[:60]
            existant = catalogue.charger(pid0)        # meme produit deja au catalogue : on le met a jour
            if not existant:
                cle_n = (checklist_import._mots_ligne(nom), (re.search(r"(19|20)\d{2}", nom) or [""])[0])
                for x in catalogue.liste():
                    if (checklist_import._mots_ligne(x.get("nom")), (re.search(r"(19|20)\d{2}", str(x.get("nom"))) or [""])[0]) == cle_n:
                        existant = catalogue.charger(x["id"])
                        break
            if not existant:                         # 25 oct 2026 : « Upper Deck SP Authentic » = « SP Authentic »
                x = checklist_import.produit_semblable(nom, catalogue.liste())
                existant = catalogue.charger(x["id"]) if x else None
            if len(nom) < 4:
                return {"ok": False, "erreur": "Donne le nom du produit (ex. 2025-26 Upper Deck Series 2)"}
            pid = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()).strip("-")[:60]
            saison = d.get("saison") or (re.search(r"(19|20)\d{2}(-\d{2})?", nom) or [None])[0]
            prod = {"id": pid, "nom": nom, "saison": saison, "marque": d.get("marque") or nom.split()[1] if len(nom.split()) > 1 else "",
                    "sport": sport, "sortie": datetime.now().strftime("%Y-%m"),
                    "formats": [{"format": "Boîte hobby", "paquets": None, "cartes_par_paquet": None, "boites_par_caisse": 12}],
                    "sous_ensembles": lu["sous_ensembles"], "groupes_boite": [], "cartes": lu["cartes"],
                    "notes": ["Checklist importée (" + nom_f + ") : cotes par boîte à compléter"], "sources": []}
            if existant and not admin:                # un utilisateur ne remplace jamais un produit du catalogue
                if len(existant.get("cartes") or []) >= len(lu["cartes"]) * 0.9:
                    return {"ok": True, "deja": True, "id": existant["id"], "nom": existant["nom"], "nb_cartes": len(existant.get("cartes") or [])}
                prod = checklist_import.fusionner(existant, lu)       # plus complet que le notre : l'admin decide
                try:
                    verif = checklist_import.verifier(lu)
                except Exception:
                    verif = {"ok": [], "alertes": []}
                contributions.mettre_en_attente(prod, compte, ["Mise à jour d’un produit déjà au catalogue : " + str(len(lu["cartes"]))
                                                               + " cartes lues, " + str(len(existant.get("cartes") or [])) + " chez nous"],
                                                nom_f, maj_de=existant["id"], verif=verif)
                return {"ok": True, "attente": True, "id": prod["id"], "nom": prod["nom"], "nb_cartes": len(prod["cartes"]),
                        "raisons": ["Ce produit est déjà au catalogue : SlabCoach compare ta version et l’ajoute si elle est plus complète"]}
            if existant:
                prod = checklist_import.fusionner(existant, lu)
            else:
                autres = []
                for x in catalogue.liste():
                    try:
                        autres.append(catalogue.charger(x["id"]))
                    except Exception:
                        continue
                prod, modele = checklist_import.cotes_modele(prod, autres)
        # 25 oct 2026 - les cotes hobby de la checklist (GTS : « 1:2 h » = 6 Young Guns par boite de 12 paquets)
        n_cotes = checklist_import.par_boite_depuis_cotes(prod)
        src = "gogts.net" if re.search(r"gts|stated odds", nom_f + " " + json.dumps([x.get("cotes") for x in lu["sous_ensembles"]][:3]), re.I) \
            or any(x.get("cote_hobby") for x in lu["sous_ensembles"]) else "beckett.com"
        prod["sources"] = list(dict.fromkeys((prod.get("sources") or []) + [src + " (" + nom_f + ")"]))
        try:
            verif = checklist_import.verifier(lu)
        except Exception:
            verif = {"ok": [], "alertes": []}
        if not admin:
            # 27 nov 2026, 21 h 07 (Mathieu : « ca doit etre accepte par moi avant d'etre ajoute ») : un produit envoye par un client
            # n'est JAMAIS publie tout seul ; il attend toujours l'admin (avec les remarques de la validation automatique, s'il y en a)
            raisons = contributions.valider(prod, verif, sport) or []
            contributions.mettre_en_attente(prod, compte, raisons or ["Nouveau produit envoyé par un client : à accepter"], nom_f, verif=verif)
            return {"ok": True, "attente": True, "id": prod["id"], "nom": prod["nom"], "nb_cartes": len(prod["cartes"]), "raisons": raisons}
        catalogue.enregistrer_ajout(prod)
        self._EV_CACHE.clear()
        p2 = catalogue.charger(prod["id"]) or prod
        taux = p2.get("_taux") or {}
        e_c = catalogue.etat_cotes(p2)
        return {"ok": True, "publie": not admin, "id": prod["id"], "nom": prod["nom"], "nb_cartes": len(prod["cartes"]), "nouveau": not existant, "modele": modele,
                "verification": verif,
                "manquantes": e_c["manquantes"], "estimees": e_c["estimees"], "non_publiees": e_c["non_publiees"],
                "cotes_lues": n_cotes,
                "sous_ensembles": [{"nom": x["nom"], "groupe": x.get("groupe"), "nb_cartes": x.get("nb_cartes"), "tirage": x.get("tirage"),
                                    "par_boite": x.get("par_boite"), "taux": round(taux.get(x["nom"], 0), 4)} for x in prod["sous_ensembles"]]}

    # 30 oct 2026 (Mathieu : « une liste des produits populaires, classes par sport, je clique et je mets le fichier ;
    # un petit dashboard avec les dates de sortie Upper Deck et Topps ») : le calendrier public des sorties, et pour
    # chaque produit : deja au catalogue (avec ses cotes) ou pas
    def admin_sorties(self, force=False):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import checklist_import
        import sorties
        r = sorties.lister(force=bool(force))
        cat = catalogue.liste()
        for x in r.get("produits") or []:
            p = checklist_import.produit_semblable(re.sub(r"\s+(hockey|baseball|basketball|football|soccer)\b", "", x["nom"], flags=re.I), cat)
            x["catalogue_id"] = p["id"] if p else None
            x["complete"] = bool(p and p.get("complete"))
            x["dans"] = sorties.jours(x.get("date"))
        return r

    # 25 oct 2026 - Mathieu : « essaie d'aller chercher toutes les checklists comme celle-ci » (gogts.net).
    def gts_liste(self, force=False):
        """Les checklists GTS recentes, et pour chacune : deja au catalogue ou pas."""
        import checklist_import
        import gts
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        try:
            r = gts.lister("hockey", force=bool(force))
        except Exception as e:
            return {"ok": False, "erreur": "gogts.net injoignable (" + type(e).__name__ + ")", "produits": []}
        cat = catalogue.liste()
        out = []
        for x in r.get("produits") or []:
            p = checklist_import.produit_semblable(x["nom"], cat)
            out.append({**x, "au_catalogue": (p or {}).get("id"), "nom_catalogue": (p or {}).get("nom"),
                        "ligue": next((l for l in ("AHL", "PWHL", "CHL", "USA") if l in x["nom"].split()), None)})
        return {"ok": r.get("ok", True), "erreur": r.get("erreur"), "produits": out, "maj": r.get("maj")}

    def gts_importer(self, url, nom=None):
        """Telecharge l'Excel d'une page produit GTS et l'importe (meme chemin qu'un fichier depose)."""
        import base64
        import gts
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        if not gts._sur(url):
            return {"ok": False, "erreur": "Adresse refusée (gogts.net seulement)"}
        try:
            brut, nom_f = gts.telecharger(url)
        except ValueError as e:
            return {"ok": False, "erreur": str(e)}
        except Exception as e:
            return {"ok": False, "erreur": "Téléchargement impossible (" + type(e).__name__ + ")"}
        slug_nom = gts.nom_de_slug(str(url).rstrip("/").rsplit("/", 1)[-1])[0]
        r = self.catalogue_importer({"fichier": base64.b64encode(brut).decode(), "nom_fichier": nom_f, "sport": "hockey",
                                     "nom": nom or slug_nom})
        if r.get("ok"):
            try:
                import nouveaux_produits
                nouveaux_produits.retirer_gts(url)
            except Exception:
                pass
        return r

    def checklist_cotes(self, pid, cotes=None, boites_par_caisse=None):
        """Les cotes par boite (« Young Guns : 6 », « Auto : 1 ») d'un produit importe, tapees par l'utilisateur."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Les produits sont ajoutés par SlabCoach pour tout le monde"}
        prod = catalogue.charger(pid)
        if not prod:
            return {"ok": False, "erreur": "Produit introuvable dans le catalogue"}
        prod = {k: v for k, v in prod.items() if not k.startswith("_")}
        for x in prod.get("sous_ensembles") or []:
            if x["nom"] in (cotes or {}):
                v = _float((cotes or {})[x["nom"]])
                x["par_boite"] = v if v and v > 0 else None
        if _float(boites_par_caisse):
            prod["formats"] = [{**((prod.get("formats") or [{}])[0]), "boites_par_caisse": int(_float(boites_par_caisse))}]
        catalogue.enregistrer_ajout(prod)
        self._EV_CACHE.clear()
        return {"ok": True, "id": pid}

    def catalogue_checklist(self, pid):
        prod = catalogue.charger(pid)
        if not prod:
            return []
        vus, out = set(), []
        for c in prod["cartes"]:
            k = (c.get("joueur"), c.get("equipe"))
            if k in vus or not c.get("joueur"):
                continue
            vus.add(k)
            out.append({"joueur": c["joueur"], "equipe": c.get("equipe") or "", "categorie": c.get("sous_ensemble") or ""})
        return out

    def calculer_catalogue(self, params):
        p = params or {}
        r = self.reglages_lire()
        prod = catalogue.charger(p.get("produit_id"))
        if not prod:
            return {"ok": False, "erreur": "Produit introuvable dans le catalogue"}

        def f(cle, defaut):
            v = _float(p.get(cle))
            return defaut if v is None else v
        res = calcul.prix_catalogue(
            prod, boites=f("boites", 1) or 1, cout_boite=f("cout_boite", 0), marge=f("marge", r["marge_break"]) / 100,
            frais_pct=f("frais_pct", r["frais_break_pct"]) / 100, frais_fixe=f("frais_fixe", r["frais_break_fixe"]),
            mode=p.get("mode") or "equipes", plancher=f("plancher", r["plancher_place"]), arrondi=f("arrondi", r["arrondi_place"]) or 1,
            sport=prod.get("sport") or "hockey")
        fmt = (prod.get("formats") or [{}])[0]
        res.update(ok=True, valeurs=valeurs.statut(),
                   produit={"id": prod["id"], "nom": prod["nom"], "format": fmt.get("format"), "boites_par_caisse": fmt.get("boites_par_caisse"),
                            "sortie": prod.get("sortie"), "catalogue": True})
        return res

    _AB_CACHE = {}
    AB_TTL_S = 1200

    def analyse_break(self, params):
        """15 nov 2026 (Mathieu : « la page breaks est excessivement longue a loader ; plus c'est long, plus on perd
        l'utilisateur ») : le meme calcul (memes reglages, memes donnees) est garde 20 min ; le premier calcul d'un produit
        coutait 5-11 s (le modele SlabIQ sur 5 000 titres de la checklist), puis l'ecran recevait 860 ko. Garde par vue
        (admin / public) et par version des donnees (valeurs, modele, moment du jour)."""
        import score_modele
        try:
            # 16 nov 2026 (Mathieu : « page break toujours aussi lente ») : la cle ne garde que ce qui change le calcul
            # (les champs vides et {} tombent) : le rechauffage en fond et l'ecran de l'acheteur tombent sur la MEME cle
            pn = {k: v for k, v in (params or {}).items() if v is not None and v != "" and v != {} and v != []}
            cle = (json.dumps(pn, sort_keys=True, default=str), comps_permis(self), self._est_admin(),
                   getattr(self, "_EV_CLE", None), id(score_modele.charger()), date.today().isoformat(), forfaits_pro_cle())
        except Exception:
            cle = None
        if cle is not None:
            g = Api._AB_CACHE.get(cle)
            if g and time.time() - g[0] < Api.AB_TTL_S:
                return g[1]
        t0 = time.time()
        out = self._analyse_break(params)
        if time.time() - t0 > 3:
            print(f"Break lent : {(params or {}).get('produit_id')} {time.time() - t0:.1f} s", flush=True)
        if cle is not None and isinstance(out, dict) and out.get("ok"):
            if len(Api._AB_CACHE) > 48:
                for k in sorted(Api._AB_CACHE, key=lambda k: Api._AB_CACHE[k][0])[:16]:
                    Api._AB_CACHE.pop(k, None)
            Api._AB_CACHE[cle] = (time.time(), out)
        return out

    def _analyse_break(self, params):
        """24 oct 2026 (Mathieu : « break analyser dans seller et acheteur ») - pour un produit du catalogue (checklists
        officielles extraites dans catalogue/*.json) :
          vendeur  : prix de chaque place selon le cout des boites, le profit voulu et la decote (les places partent
                     souvent ~15 % sous le prix voulu : le prix affiche en tient compte) ;
          acheteur : les hits (autos, patchs) les plus susceptibles de sortir, joueur par joueur, et leur valeur ;
                     produit sans hit garanti : les recrues. Vue equipes aussi (valeur attendue, prix demande)."""
        import forfaits
        p = params or {}
        if not forfaits.produit_permis(str(p.get("produit_id") or "")):
            return {"ok": False, "erreur": "L'analyse de tous les produits est dans le forfait Pro.", "pro_requis": True}
        r = self.reglages_lire()
        prod = catalogue.charger(p.get("produit_id"))
        if not prod:
            return {"ok": False, "erreur": "Produit introuvable dans le catalogue"}

        def f(cle, defaut):
            v = _float(p.get(cle))
            return defaut if v is None else v
        sport = prod.get("sport") or "hockey"
        boites = max(1, min(120, int(f("boites", 1) or 1)))
        decote = max(0.0, min(0.6, f("decote", 15) / 100))
        frais_pct, frais_fixe = f("frais_pct", r["frais_break_pct"]) / 100, f("frais_fixe", r["frais_break_fixe"])
        arrondi = f("arrondi", r["arrondi_place"]) or 1
        args = dict(boites=boites, cout_boite=f("cout_boite", 0), marge=f("marge", r["marge_break"]) / 100,
                    frais_pct=frais_pct, frais_fixe=frais_fixe, plancher=f("plancher", r["plancher_place"]), arrondi=arrondi, sport=sport)
        mode = p.get("mode") or "equipes"
        # 25 oct 2026 : les valeurs viennent des ventes reelles du produit (mesurees en arriere-plan, 7 jours) ;
        # sans cout entre, le prix d'une boite = ses ventes recentes
        mes = valeur_produit.mesurer_si_besoin(prod) or {}
        boite_marche = mes.get("boite")
        public = not comps_permis(self)
        if public:                                # 10 nov 2026 : prix de boite tire des ventes / annonces = admin seulement
            boite_marche, mes = None, {}
        cout_estime = None
        if p.get("cout_boite") in (None, "", 0, "0"):
            if boite_marche:
                args["cout_boite"] = cout_estime = boite_marche
            else:                                # ni cout ni ventes de boites : la valeur attendue d'une boite
                ev0 = calcul.prix_catalogue(prod, mode=mode, **{**args, "cout_boite": 0}).get("ev_par_boite") or 0
                args["cout_boite"] = cout_estime = round(ev0, 2)
        res = calcul.prix_catalogue(prod, mode=mode, garder_dist=True, **args)
        # le prix affiche : celui qui donne le profit voulu meme si les places partent `decote` plus bas
        n = len(res["places"]) or 1
        for pl in res["places"]:
            pl["prix_vise"] = pl["prix"]
            pl["prix"] = calcul.arrondi_rond(pl["prix"] / max(0.4, 1 - decote), arrondi)    # 28 oct : prix ronds (5 et 0)
        total = round(sum(pl["prix"] for pl in res["places"]), 2)
        res["total"] = total
        res["profit_plein"] = round(total * (1 - frais_pct) - frais_fixe * n - res["cout"], 2)
        res["profit_estime"] = round(total * (1 - decote) * (1 - frais_pct) - frais_fixe * n - res["cout"], 2)
        res["decote"] = round(decote * 100, 1)
        demandes = {str(k): _float(v) for k, v in (p.get("prix_demandes") or {}).items() if _float(v)}
        stats = self._stats_checklist(prod, mode, sport)
        # 31 oct 2026 (Mathieu : « pas normal que Boston soit dans les derniers avec Hagens », vue acheteur) : sans prix du
        # breaker, la barre « une carte qui vaut ta place » etait le prix ESTIME de chaque place, lui-meme proportionnel a
        # la valeur : les equipes cheres (celles des grosses recrues) devaient franchir une barre plus haute et tombaient en
        # bas, les equipes pas cheres montaient. Maintenant la barre est la MEME pour toutes : le prix moyen d'une place.
        # Avec le prix du breaker entre pour une equipe, c'est ce prix-la (le vrai rapport qualite-prix).
        barre = round(total / n, 2) if n else None
        for pl in res["places"]:
            self._noter_place(pl, demandes.get(pl["cle"]), stats.get(pl["cle"]), barre)
        self._scores_relatifs(res["places"])
        # 25 oct 2026 (Mathieu : acheteur = « des scores », joueurs ET equipes) : la meme chose, place par joueur
        joueurs = joueurs_autres = None
        if p.get("acheteur"):
            rj = calcul.prix_catalogue(prod, mode="joueurs", garder_dist=True, **args)
            sj = self._stats_checklist(prod, "joueurs", sport)
            dj = {str(k): _float(v) for k, v in (p.get("prix_joueurs") or {}).items() if _float(v)}
            joueurs = [pl for pl in rj["places"] if (pl.get("part_brute") or pl["ev"]) > 0]   # 29 oct : la part exacte (l'ev arrondi cachait des joueurs a 1 boite)
            for pl in joueurs:
                pl["prix"] = calcul.arrondi_rond(pl["prix"] / max(0.4, 1 - decote), arrondi)
                self._noter_place(pl, dj.get(pl["cle"]), sj.get(pl["cle"]), barre)
                pl["equipe"] = (sj.get(pl["cle"]) or {}).get("equipe")
            self._scores_relatifs(joueurs)
            joueurs.sort(key=lambda x: -x["score"])
            # 10 dec 2026 (Mathieu, 2025-26 The Cup, 630 joueurs : « pas une super idee d'aller jusqu'au 800e ; on a juste besoin de
            # leur dire qu'ils sont en dessous : X % ou moins de chance de les avoir ») : l'ecran garde les 400 premiers ; pour les
            # autres, UN chiffre : la plus haute chance d'avoir une carte de l'un d'eux (le vrai maximum, donc « X % ou moins »)
            reste_j = joueurs[400:]
            joueurs_autres = {"n": len(reste_j), "p_max": max((x.get("p_carte") or 0) for x in reste_j)} if reste_j else None
            joueurs = joueurs[:400]          # 29 oct : tous (recherche d'un joueur dans l'ecran) ; l'ecran en montre 60
        # 12 nov 2026 (Mathieu : « SlabIQ devient l'IA mere, en arriere de toute l'app ; il sert aussi a analyser les breaks
        # avec les joueurs ») : chaque place recoit le Score SlabIQ de ses meilleures cartes (la demande : jamais un prix) et
        # les pastilles de ses joueurs (en feu, recrue, creux, legende)
        try:
            self._slabiq_places(prod, res["places"] + (joueurs or []), mode)
        except Exception as e:
            print("SlabIQ (break) : " + repr(e), flush=True)
        # 15 nov 2026 (vitesse) : l'ecran montre 60 joueurs ; les autres (recherche) n'ont pas besoin du detail de leurs cartes
        for i_, pl in enumerate(joueurs or []):
            if i_ >= 60:
                pl.pop("cartes_possibles", None)        # (les chances restent : l'ecran trie tous les joueurs avec elles)
            elif pl.get("cartes_possibles"):
                pl["cartes_possibles"] = pl["cartes_possibles"][:8]
        # 15 nov 2026 (Mathieu : « un nouveau produit est gonfle ; au fil du temps il rejoint le prix des anciens ») : un
        # produit sorti il y a moins de 60 jours : la vague (la baisse mesuree : admin)
        vague = None
        try:
            import moment_yg
            so = date.fromisoformat(str(prod.get("sortie") or "")[:10]).toordinal()
            moment_yg._charger_cache()
            age = date.today().toordinal() - so
            if 0 <= age < ((moment_yg._CACHE["regles"] or moment_yg.REGLES_V2).get("sortie_j") or 60):
                vague = {"jours": age}
                if not public:
                    dv = ((moment_yg._CACHE["stats"] or {}).get("derive") or {}).get("sortie") or {}
                    vague["baisse_pct"] = dv.get("derive_pct") if dv.get("derive_pct") is not None else (-35.0 if age < 30 else -23.0)
        except (ValueError, TypeError):
            vague = None
        except Exception as e:
            print("Vague (break) : " + repr(e)[:120], flush=True)
        fmt = (prod.get("formats") or [{}])[0]
        return {**res, "ok": True, "hits": self._hits_produit(prod, boites), "boites": boites, "mode": mode, "vague": vague,
                "iq_places": sorted([{"cle": pl["cle"], "nom": pl.get("nom"), "iq": pl["iq"], "chaud": pl.get("iq_chaud")} for pl in res["places"] if pl.get("iq") is not None],
                                    key=lambda x: -x["iq"])[:5],
                "joueurs": joueurs, "joueurs_autres": joueurs_autres, "prix_boite_marche": boite_marche, "cout_boite": args["cout_boite"], "cout_estime": cout_estime,
                "ventes_actives": vendues.actif() and not public, "public": public,
                "valeurs_mesurees": bool(mes.get("sous")), "valeurs_maj": mes.get("maj"),
                "produit": {"id": prod["id"], "nom": prod["nom"], "saison": prod.get("saison"), "marque": prod.get("marque"),
                            "format": fmt.get("format"), "boites_par_caisse": fmt.get("boites_par_caisse"), "sport": sport,
                            "preliminaire": bool(prod.get("preliminaire"))}}

    _IQ_BREAK = {}

    def _slabiq_places(self, prod, places, mode):
        """Le Score SlabIQ d'une place = celui de sa meilleure carte (titre construit comme une annonce : saison, produit,
        sous-ensemble, joueur), avec les pastilles de l'Indice joueur. Un seul passage du modele pour tout le produit."""
        import score_modele
        import indice_joueurs
        if not score_modele.charger():
            return
        base = " ".join(x for x in (str(prod.get("saison") or ""), str(prod.get("nom") or "")) if x)
        # 12 nov 2026 : chaque joueur, toutes ses cartes de ce produit (paralleles compris) ; le SlabIQ de la place = la moyenne
        # des scores de ses cartes ponderee par leurs chances de sortir (ce qu'on tire vraiment), et son meilleur hit a part.
        # (Le maximum seul favorisait la carte la plus rare de n'importe quel joueur : un 1/1 de veteran passait devant Celebrini.)
        import catalogue
        poids = {}
        for c, s_, n in catalogue.cartes_attendues(prod, 1):
            j, n_ = str(c.get("joueur") or "").strip(), s_.get("nom") or ""
            if j and "/" not in j and n_ and n > 0:
                d_ = poids.setdefault(j, {})
                d_[n_] = d_.get(n_, 0.0) + n
        sous = {j: [k for k, _ in sorted(d_.items(), key=lambda kv: -kv[1])[:25]] for j, d_ in poids.items()}
        # le meilleur score de chaque joueur dans ce produit ne depend ni des boites ni des prix : garde 6 h (par modele)
        # 16 nov 2026 (« page break toujours aussi lente ») : garde aussi sur le disque (par produit et par version du
        # modele) : apres un deploiement, le premier ecran d'un produit ne refait plus passer ses cartes dans le modele
        ck = (prod.get("id"), score_modele._M.get("empreinte", 0.0))
        if ck not in Api._IQ_BREAK:
            if len(Api._IQ_BREAK) > 60:
                Api._IQ_BREAK.clear()
            Api._IQ_BREAK[ck] = _iq_break_lire(ck)
        cache = Api._IQ_BREAK[ck]
        n_avant = len(cache)
        titres, ou, connus = [], [], []
        for pl in places[:520]:
            noms = [pl["cle"]] if "equipe" in pl or mode == "joueurs" else list(pl.get("vedettes") or [])[:3]   # place « joueur » / « equipe »
            for j in noms:
                g = cache.get(j)
                if g and time.time() - g[0] < 24 * 3600:          # (meme modele : meme score ; la cle change avec le modele)
                    continue
                for n_ in sous.get(j) or [""]:
                    titres.append(f"{base} {n_} {j}".strip())
                    ou.append((pl, j, n_))
        sc = (score_modele.scores(titres, [j for _, j, _ in ou]) or []) if titres else []
        agg = {}
        for (pl, j, n_), v in zip(ou, sc):
            if v is None:
                continue
            w = (poids.get(j) or {}).get(n_, 0.0) or 1e-6
            a_ = agg.setdefault(j, [0.0, 0.0, -1, None])
            a_[0] += w * v
            a_[1] += w
            if v > a_[2]:
                a_[2], a_[3] = v, n_
        for j, (sv, sw, vb, nb_) in agg.items():
            cache[j] = (time.time(), int(round(sv / sw)) if sw else None, vb, nb_)
        if agg or len(cache) != n_avant:
            _iq_break_ecrire(ck, cache)
        vus = set()
        for pl in places[:520]:
            noms = [pl["cle"]] if "equipe" in pl or mode == "joueurs" else list(pl.get("vedettes") or [])[:3]
            for j in noms:
                g = cache.get(j)
                if not g or g[1] is None or (id(pl), j) in vus:
                    continue
                vus.add((id(pl), j))
                ij = indice_joueurs.indice(j) or {}
                pil = [k for k in (ij.get("pastilles") or []) if k in ("en_feu", "en_hausse", "recrue", "legende", "en_creux", "rebond", "buzz")]
                # 15 nov 2026 (« la liquidite et la popularite d'un joueur sont toujours le main driver ») : un joueur peu
                # recherche ne monte pas plus haut que son indice + 20, meme avec des cartes rares dans le produit
                iq_ = int(min(g[1], float(ij["indice"]) + 20)) if ij.get("indice") is not None else g[1]
                pl.setdefault("iq_joueurs", []).append({"nom": j, "iq": iq_, "meilleur": g[2], "carte": g[3], "pastilles": pil[:2]})
                # 21 nov 2026 (Mathieu, Breaks : « c'est quoi le C ? Hagens est facilement un B+ ») : la petite lettre a cote du
                # nom etait la moyenne de SES CARTES DANS CE PRODUIT (ponderee par les chances de les tirer) : une autre mesure
                # que la cote du joueur, sous la meme pastille. Maintenant la pastille montre la cote SlabIQ DU JOUEUR, la meme
                # que sur sa fiche (_cote_joueur) ; la moyenne du produit reste dans le calcul et le classement.
                if "equipe" in pl and j == pl.get("cle") and "cote_j" not in pl:
                    try:
                        cj = self._cote_joueur(j)
                        if cj.get("lettre") and cj.get("source") != "inconnu":      # joueur inconnu : aucune pastille (pas un faux E)
                            pl["cote_j"], pl["cote_n"] = cj["lettre"], cj.get("note")
                        else:
                            pl["cote_j"] = ""
                    except Exception:
                        pass
                if pl.get("iq") is None or iq_ > pl["iq"]:
                    pl["iq"] = iq_
                if "en_feu" in pil or "rebond" in pil:
                    pl["iq_chaud"] = True
        # 15 nov 2026 (Mathieu : « toujours lier SlabIQ avec nos breaks ; ca vaut vraiment la peine pour chasser le produit ou
        # les joueurs dans le produit ») : le moment de la Young Guns de chaque joueur (admin : ventes) : ses points dans le
        # SlabIQ de la place (au creux +, apres une flambee ou en vague de sortie -) et sa pastille
        if comps_permis(self):
            try:
                import moment_yg
                memo = {}
                for pl in places[:520]:
                    for e in pl.get("iq_joueurs") or []:
                        j = e["nom"]
                        if j not in memo:
                            m = moment_yg.etat(j)
                            memo[j] = (m["etat"], moment_yg.points_de(j)[0]) if m and m["etat"] != "inconnu" else (None, 0)
                        et, pt = memo[j]
                        if not et:
                            continue
                        e["iq"] = int(max(0, min(100, e["iq"] + pt)))
                        e["yg"] = et
                        if et in ("creux", "creux_fort", "flambee", "sortie", "retombee"):
                            k = {"flambee": "yg_flambee", "sortie": "yg_sortie", "retombee": "yg_retombee"}.get(et, "yg_creux")
                            e["pastilles"] = [k] + [x for x in e.get("pastilles") or [] if x != k][:1]
                    if pl.get("iq_joueurs"):
                        pl["iq"] = max(e["iq"] for e in pl["iq_joueurs"])
                        tops = [e for e in pl["iq_joueurs"] if e.get("yg")]
                        if tops:
                            pl["yg"] = max(tops, key=lambda e: e["iq"])["yg"]
            except Exception as e:
                print("Moment YG (break) : " + repr(e)[:160], flush=True)
        for pl in places:
            if pl.get("iq_joueurs"):
                pl["iq_joueurs"].sort(key=lambda x: -x["iq"])

    @staticmethod
    def _noter_place(pl, demande, stats, barre=None):
        """Score d'une place pour l'acheteur (0-100) : la chance de rembourser son prix (au moins une carte qui vaut
        le prix paye) et la valeur attendue / prix. Sans prix demande : le prix estime d'un breaker."""
        prix = demande or pl["prix"] or 0
        dist = pl.pop("_dist", [])
        pl["prix_compare"] = prix
        if demande:
            pl["demande"] = demande
        pl["valeur_ratio"] = round(pl["ev"] / prix, 2) if prix else None
        pl["p_rembourse"] = calcul.chance_rembourser(dist, prix) if prix else 0
        # 29 oct 2026 (Mathieu : « les rookies sont de loin les plus presents, explique ta logique » ; choix : « un hit qui
        # vaut ta place ») : la chance de tirer AU MOINS UNE carte qui vaut, a elle seule, le prix de la place
        import math as _m2
        seuil = demande or barre or prix
        pl["barre"] = round(seuil, 2) if seuil else None
        n_bonnes = sum(float(n) for v, n in dist if seuil and float(v) >= seuil)
        pl["p_carte_prix"] = round(1 - _m2.exp(-n_bonnes), 6) if seuil else 0
        # 31 oct 2026 (vue acheteur, « chance recrue » : Florida 2e avec Benning et Alscher, Boston absent) : une recrue
        # ordinaire a 1 $ comptait autant que la Young Guns de Hagens. Maintenant : la chance d'au moins UNE recrue qui
        # vaut, a elle seule, la meme barre (le prix moyen d'une place, ou le prix du breaker)
        dist_r = pl.pop("_dist_r", [])
        n_rec = sum(float(n) for v, n in dist_r if seuil and float(v) >= seuil)
        pl["p_recrue_prix"] = round(1 - _m2.exp(-n_rec), 6) if seuil else 0
        # 31 oct 2026 (Mathieu : « Hagens, Frondell et Martone sont les trois plus recherches ») : une chance (« au moins une
        # recrue qui vaut X ») met a egalite une Young Guns de 90 $ et une de 16 $. La valeur esperee des recrues, elle, suit
        # leur vrai prix : c'est elle qui classe les places pour les recrues
        pl["ev_recrue"] = round(sum(float(v) * float(n) for v, n in dist_r), 2)
        # 26 oct 2026 (Mathieu : « la chance de tomber sur une numerotee, patch, auto, auto-patch, SSP, pas la chance de
        # rembourser la mise ») : le score = 50 % la chance d'au moins un hit + 50 % la valeur attendue / le prix
        # (score provisoire : _scores_relatifs le refait sur la liste entiere)
        pl["score"] = round(100 * min(1.0, (pl["valeur_ratio"] or 0) / 1.5), 2)
        top = sorted(dist, key=lambda x: -x[0])[:1]
        pl["meilleure_valeur"] = round(top[0][0], 2) if top else None
        # 26 oct 2026 (Mathieu : « l'utilisateur doit savoir comment tu as calcule le tout ») : ce qui peut sortir,
        # sous-ensemble par sous-ensemble : nombre attendu, chance d'en avoir au moins une, valeur d'une carte
        det = pl.pop("_detail", {}) or {}
        import math as _m
        pl["cartes_possibles"] = [{"sous": k, "attendu": round(v[0], 3), "chance": round(1 - _m.exp(-v[0]), 6), "valeur": round(v[1], 2),
                                   "part_ev": round(100 * v[2] / pl["ev"], 1) if pl["ev"] else 0, "ventes": v[3]}
                                  for k, v in sorted(det.items(), key=lambda kv: -kv[1][2])[:8] if v[2] > 0]
        pl["seuil_revente"] = calcul.SEUIL_REVENTE
        pl.update({k: v for k, v in (stats or {}).items() if k != "equipe"})

    @staticmethod
    def _scores_relatifs(liste):
        """29 oct 2026 (Mathieu, choix : « un hit qui vaut ta place ») : le score = la chance de tirer au moins UNE carte qui
        vaut a elle seule le prix de la place (prix du breaker s'il est entre, sinon le prix estime). 100 = la meilleure
        place de la liste. Avant (27-29 oct) : les hits par dollar, qui mettaient en haut des places de legendes presque
        gratuites dont les autos valent 10-20 $ ; les recrues, qui ont le plus de cartes qui valent cher, remontent."""
        mx = max([pl.get("p_carte_prix") or 0 for pl in liste] + [1e-12])
        for pl in liste:
            pl["hit_par_dollar"] = None
            pl["score"] = round(100 * (pl.get("p_carte_prix") or 0) / mx, 2)

    @staticmethod
    def _stats_checklist(prod, mode, sport):
        """Par equipe (ou joueur) : combien de joueurs dans le produit, de recrues, de cartes numerotees, de patchs,
        d'autos et de SSP dans la checklist (ce que l'acheteur peut esperer)."""
        se = {s["nom"]: s for s in prod.get("sous_ensembles") or []}
        out = {}
        for c in prod.get("cartes") or []:
            s = se.get(c.get("sous_ensemble")) or {}
            if s.get("parallele_de"):
                continue                                   # une parallele n'est pas une carte de plus dans la checklist
            if mode == "joueurs":
                cles = [x.strip() for x in str(c.get("joueur") or "").split("/") if x.strip()]
            else:
                cles = list(dict.fromkeys(calcul.code_equipe(e, sport) for e in re.split(r"\s*/\s*|\s*,\s*", str(c.get("equipe") or "")) if e.strip()))
            g = s.get("groupe") or "base"
            for k in cles:
                d = out.setdefault(k, {"_j": set(), "_r": set(), "nb_numerotees": 0, "nb_patchs": 0, "nb_autos": 0, "nb_ssp": 0,
                                       "equipe": c.get("equipe"), "nb_cartes": 0, "nb_versions": 0})
                d["nb_cartes"] += 1
                if c.get("joueur"):
                    d["_j"].add(c["joueur"])
                    if g == "recrue" or c.get("recrue"):
                        d["_r"].add(c["joueur"])
                if c.get("tirage") or s.get("tirage"):
                    d["nb_numerotees"] += 1
                if c.get("memo") or g in ("memo", "auto_memo"):
                    d["nb_patchs"] += 1
                if c.get("auto") or g in ("auto", "auto_memo"):
                    d["nb_autos"] += 1
                if re.search(r"\bssp\b|short print", s.get("nom") or "", re.I):
                    d["nb_ssp"] += 1
        # 26 oct 2026 : les versions = chaque carte x ses paralleles (les paralleles reprennent la liste du parent) ;
        # par categorie de hit : [versions, versions dont le fabricant ne publie pas la cote (absentes du calcul)]
        taux = prod.get("_taux") or {}
        for d in out.values():
            d["versions_cat"] = {}
        par = {}
        for c in prod.get("cartes") or []:
            par.setdefault(c.get("sous_ensemble"), []).append(c)
        for nom, s in se.items():
            lc = par.get(nom)
            if not lc:
                k, ch = s.get("parallele_de"), 0
                while k and not par.get(k) and ch < 6:
                    k, ch = (se.get(k) or {}).get("parallele_de"), ch + 1
                lc = par.get(k) or []
            for c in lc:
                if mode == "joueurs":
                    cles = [x.strip() for x in str(c.get("joueur") or "").split("/") if x.strip()]
                else:
                    cles = list(dict.fromkeys(calcul.code_equipe(e, sport) for e in re.split(r"\s*/\s*|\s*,\s*", str(c.get("equipe") or "")) if e.strip()))
                cats = calcul.categories_carte(c, s)
                sans_cote = (taux.get(nom) or 0) <= 0
                for k2 in cles:
                    if k2 in out:
                        out[k2]["nb_versions"] += 1
                        for cat in list(cats) + (["hit"] if cats else []):
                            vc = out[k2]["versions_cat"].setdefault(cat, [0, 0])
                            vc[0] += 1
                            vc[1] += 1 if sans_cote else 0
        for d in out.values():
            d["nb_joueurs"], d["nb_recrues"] = len(d.pop("_j")), len(d.pop("_r"))
        return out

    def break_ventes_joueur(self, params):
        """26 oct 2026 (Mathieu : « les ventes moyennes de ce joueur, la meme maniere pour tous ») : ses ventes eBay
        reelles dans CE produit, classees par categorie de hit (ventes_joueur : la meme regle pour chaque joueur)."""
        import forfaits
        import ventes_joueur
        if not comps_permis(self):              # 10 nov 2026 : comps = admin seulement
            return {"ok": True, "coupe": True, "categories": [], "ventes": []}
        p = params or {}
        if not forfaits.produit_permis(str(p.get("produit_id") or "")):
            return {"ok": False, "erreur": "L'analyse de tous les produits est dans le forfait Pro.", "pro_requis": True}
        prod = catalogue.charger(p.get("produit_id"))
        if not prod:
            return {"ok": False, "erreur": "Produit introuvable dans le catalogue"}
        if not vendues.actif():
            return {"ok": False, "erreur": "Les ventes réelles s'activent avec SoldComps."}
        return ventes_joueur.ventes(prod, str(p.get("joueur") or ""))

    def _hits_produit(self, prod, boites):
        """Joueur par joueur : ses autos / patchs attendus dans le break, la chance d'en sortir au moins un et leur valeur."""
        import math
        se = {s["nom"]: s for s in prod.get("sous_ensembles") or []}
        taux = prod["_taux"]
        lignes = catalogue.cartes_attendues(prod, boites)
        groupes = ("auto", "memo", "auto_memo")
        hits = [(c, s, n) for c, s, n in lignes if (s.get("groupe") in groupes) or c.get("auto") or c.get("memo")]
        genre = "hits"
        if sum(n for _c, _s, n in hits) < 0.3 * float(boites):   # pas de hit garanti (ex. Series 1) : les recrues
            hits = [(c, s, n) for c, s, n in lignes if s.get("groupe") == "recrue" or c.get("recrue")]
            genre = "recrues"
        cache, par = {}, {}
        for c, s, n in hits:
            for j in [x.strip() for x in str(c.get("joueur") or "").split("/") if x.strip()]:
                d = par.setdefault(j, {"joueur": j, "equipe": c.get("equipe"), "n": 0.0, "ev": 0.0, "cartes": {}})
                part = 1.0 / max(1, len(str(c.get("joueur")).split("/")))
                v = n * part * valeurs.valeur_carte(prod, s["nom"], j, se, taux, cache)[0]       # 25 oct 2026 : ventes reelles
                d["n"] += n * part
                d["ev"] += v
                d["cartes"][s["nom"]] = d["cartes"].get(s["nom"], 0.0) + v
        out = []
        for d in par.values():
            if d["n"] <= 0:
                continue
            out.append({"joueur": d["joueur"], "equipe": d["equipe"], "chance": round(1 - math.exp(-d["n"]), 3),
                        "valeur": round(d["ev"] / d["n"], 2), "ev": round(d["ev"], 2),
                        "meilleure": max(d["cartes"].items(), key=lambda kv: kv[1])[0]})
        out.sort(key=lambda x: -x["ev"])                   # chance x valeur : ce qui vaut le plus d'etre vise
        return {"genre": genre, "joueurs": out[:30]}

    # -- images (24 oct 2026, « ajoute toujours le plus d'images possible ») : photos d'annonces eBay, en cache ------
    def _cache_images(self):
        import comptes
        ch = os.path.join(comptes.DONNEES, "images_cartes.json")
        try:
            with open(ch, encoding="utf-8") as fi:
                return ch, json.load(fi)
        except (OSError, ValueError):
            return ch, {}

    def _image_pour(self, cle, q, doit=None, cache=None):
        ch, d = cache or self._cache_images()
        e = d.get(cle)
        if e and (time.time() - e.get("le", 0)) < 14 * 86400:
            return e.get("url")
        url = None
        try:
            for a in ebay_compte.rechercher(q, limite=20, fond=False):
                if a.get("photo") and (not doit or all(m in a["titre"].lower() for m in doit)):
                    url = a["photo"]
                    break
        except (RuntimeError, OSError):
            return None
        with _VERROU_IMG:
            d[cle] = {"url": url, "le": time.time()}
            tmp = ch + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fo:
                json.dump(d, fo)
            os.replace(tmp, ch)
        return url

    def images_produits(self, ids=None):
        """La photo de la boite de chaque produit. 26 oct 2026 (Mathieu : « de meilleures photos du produit, voir sur
        upperdeck.com ») : l'image officielle d'upperdeck.com, sinon celle de la page GTS du produit (30 jours) ;
        sinon une annonce eBay (14 jours)."""
        # 27 oct 2026 - revue legale (Mathieu : « trouve des sources autorisees, sinon enleve les images ») : les photos
        # d'upperdeck.com, de gogts.net et des annonces eBay (hors de leur annonce) ne sont pas a nous. L'ecran montre
        # le visuel SlabCoach du produit (saison + nom) a la place.
        if not IMAGES_TIERCES:
            return {}
        from concurrent.futures import ThreadPoolExecutor
        cache = self._cache_images()
        ch, d = cache
        prods = [pr for pr in catalogue.liste() if not ids or pr["id"] in ids]

        def un(pr):
            e = d.get("off:" + pr["id"])
            if e and time.time() - e.get("le", 0) < (30 if e.get("url") else 3) * 86400:
                return pr["id"], e.get("url")
            try:
                url = self._photo_officielle(pr["nom"])
            except Exception:
                url = None
            with _VERROU_IMG:
                d["off:" + pr["id"]] = {"url": url, "le": time.time()}
                tmp = ch + ".tmp"
                with open(tmp, "w", encoding="utf-8") as fo:
                    json.dump(d, fo)
                os.replace(tmp, ch)
            return pr["id"], url
        with ThreadPoolExecutor(max_workers=4) as ex:
            out = {k: u for k, u in ex.map(un, prods) if u}
        for pr in prods:
            if pr["id"] not in out:
                nom = re.sub(r"^(\d{4})-(\d{2})", r"\1-\2", pr["nom"])
                out[pr["id"]] = self._image_pour("prod:" + pr["id"], f"{nom} hobby box sealed",
                                                 [pr["saison"].split("-")[0], "box"], cache)
        return out

    @staticmethod
    def _photo_officielle(nom):
        """upperdeck.com (WordPress : recherche puis l'image de partage de la page), sinon la page GTS du produit."""
        import html as _html
        import urllib.parse
        import urllib.request

        def get(url, n=600_000):
            import reseau_sur                     # 18 nov 2026 (Aikido) : upperdeck.com seulement, redirections verifiees
            return reseau_sur.lire(url, hotes=("upperdeck.com",), headers={"User-Agent": "Mozilla/5.0 (SlabCoach)", "Accept": "*/*"},
                                   timeout=8, max_octets=n).decode("utf-8", "ignore")

        def og(page):
            m = re.search(r"""<meta[^>]+property=["']og:image(?::secure_url)?["'][^>]+content=["']([^"']+)["']""", page, re.I) \
                or re.search(r"""<meta[^>]+content=["']([^"']+)["'][^>]+property=["']og:image["']""", page, re.I)
            return _html.unescape(m.group(1)) if m else None
        saison = (re.search(r"(19|20)\d{2}-\d{2}|(19|20)\d{2}", nom) or [""])[0]
        court = re.sub(r"^((?:19|20)\d{2}(?:-\d{2})?)\s+(Upper Deck\s+)?", r"\1 ", nom).strip()
        mots = [w.lower() for w in re.sub(r"(19|20)\d{2}(-\d{2})?", " ", court).split() if len(w) > 1]
        try:
            q = urllib.parse.urlencode({"search": court + " hockey", "per_page": 10})
            res = json.loads(get("https://upperdeck.com/wp-json/wp/v2/search?" + q)) or []
            meilleur, sc_m = None, -99
            for x in res:
                t = _html.unescape(str(x.get("title") or "")).lower()
                if saison and saison not in t and saison.replace("-", "/") not in t:
                    continue
                sc = sum(2 for w in mots if w in t) - 3 * bool(re.search(r"blaster|retail|tin\b|mega|hanger|checklist|fat pack|value", t))
                if sc > sc_m:
                    meilleur, sc_m = x, sc
            if meilleur and sc_m >= 2 * max(1, len(mots) - 1) and str(meilleur.get("url") or "").startswith("https://upperdeck.com"):
                u = og(get(meilleur["url"]))
                if u and urllib.parse.urlparse(u).hostname and urllib.parse.urlparse(u).hostname.endswith("upperdeck.com"):
                    return u
        except Exception:
            pass
        try:                                          # la page GTS du produit (deja connue par la liste des checklists)
            import checklist_import
            import gts
            l = gts._lire().get("hockey", {}).get("produits") or []
            p = next((x for x in l if checklist_import.produit_semblable(x["nom"], [{"nom": nom}])), None)
            if p:
                u = og(gts._get(p["url"]).decode("utf-8", "ignore"))
                fichier = urllib.parse.unquote(str(u or "").rsplit("/", 1)[-1]).lower()
                if u and gts._sur(u) and (any(w in fichier for w in mots) or saison[:4] in fichier):
                    return u
        except Exception:
            pass
        return None

    def portraits_joueurs(self, joueurs):
        """26 oct 2026 (Mathieu : « les images doivent etre celles des joueurs et non de la carte ») : le portrait officiel
        de la LNH (recherche publique de joueurs, puis la fiche du joueur), garde 30 jours. Seulement si Mathieu active
        le contenu officiel LNH (LOCKERROOM_LOGOS_LNH=1 : marques et photos de la LNH, sa decision)."""
        if os.environ.get("LOCKERROOM_LOGOS_LNH") != "1":        # 27 oct 2026 : coupe par defaut (revue legale)
            return {}
        import urllib.parse
        import urllib.request
        cache = self._cache_images()
        ch, d = cache

        def un(j):
            cle = "lnh:" + cartes_match.norm(j)
            e = d.get(cle)
            if e and (time.time() - e.get("le", 0)) < 30 * 86400:
                return j, e.get("url")
            url = None
            try:
                q = urllib.parse.urlencode({"culture": "en-us", "limit": 8, "q": j})      # actifs ET espoirs repeches
                req = urllib.request.Request("https://search.d3.nhle.com/api/v1/search/player?" + q, headers={"User-Agent": "SlabCoach"})
                with reseau.ouvrir(req, timeout=8) as r:
                    res = json.loads(r.read().decode("utf-8")) or []
                n = cartes_match.norm(j)
                cands = [x for x in res if cartes_match.norm(x.get("name") or "") == n]
                cands.sort(key=lambda x: (not x.get("active"), str(x.get("lastSeasonId") or "")), reverse=False)
                pid = next((x.get("playerId") for x in cands), None)
                if pid:
                    req = urllib.request.Request(f"https://api-web.nhle.com/v1/player/{pid}/landing", headers={"User-Agent": "SlabCoach"})
                    with reseau.ouvrir(req, timeout=8) as r:
                        url = (json.loads(r.read().decode("utf-8")) or {}).get("headshot")
                    if url and re.search(r"default|silhouette|placeholder", url, re.I):
                        url = None                          # pas de vraie photo : l'ecran met ses initiales
            except Exception:
                url = None
            with _VERROU_IMG:
                d[cle] = {"url": url, "le": time.time() if url else time.time() - 23 * 86400}      # pas trouve : reessaie dans 7 j
                tmp = ch + ".tmp"
                with open(tmp, "w", encoding="utf-8") as fo:
                    json.dump(d, fo)
                os.replace(tmp, ch)
            return j, url
        from concurrent.futures import ThreadPoolExecutor
        liste = [x for x in dict.fromkeys(str(y) for y in (joueurs or []) if y)][:40]
        with ThreadPoolExecutor(max_workers=6) as ex:
            return {j: u for j, u in ex.map(un, liste) if u}

    def images_joueurs(self, produit_id, joueurs, genre="hits"):
        """La carte (auto / patch, ou recrue) de chaque joueur dans ce produit : une photo par joueur, 12 au plus."""
        prod = catalogue.charger(produit_id)
        if not prod or not IMAGES_TIERCES:          # 27 oct 2026 : vignettes aux initiales (photos d'annonces = pas a nous)
            return {}
        cache = self._cache_images()
        mot = "auto" if genre == "hits" else "rookie"
        liste = [j for j in dict.fromkeys(str(x) for x in (joueurs or []) if x)][:40]   # 40 : une vedette par equipe

        def une(j):
            nom_fam = j.split("/")[0].split()[-1].lower()
            return j, self._image_pour(f"j:{produit_id}:{j}", f"{j.split('/')[0]} {prod['nom']} {mot}", [nom_fam], cache)
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=6) as ex:          # en parallele : 32 equipes en quelques secondes
            return dict(ex.map(une, liste))

    def valeurs_statut(self):
        return valeurs.statut()

    def valeurs_maj(self, source=None):
        """Recalcule valeurs_joueurs.json depuis la source (prototype : Hall of Cardz sur ce PC)."""
        import valeurs_maj
        try:
            return valeurs_maj.construire(source)
        except FileNotFoundError:
            return {"ok": False, "erreur": "Source des valeurs introuvable sur ce PC"}

    # -- breaks -----------------------------------------------------------------------------------
    def break_supprimer(self, bid):
        with _verrou:
            c = self._db()
            try:
                c.execute("DELETE FROM frappes WHERE break_id=?", (bid,))
                c.execute("DELETE FROM places WHERE break_id=?", (bid,))
                c.execute("DELETE FROM breaks WHERE id=?", (bid,))
                c.commit()
            finally:
                c.close()
        return {"ok": True}

    def break_creer(self, d):
        """d : {nom, produit_id, mode, boites, cout, frais_pct, frais_fixe, places:[{cle, libelle, prix}]}
        mode « aleatoire » : places = nb de places au meme prix, lots = les equipes."""
        d = d or {}
        jeton = secrets.token_urlsafe(9)
        with _verrou:
            c = self._db()
            try:
                cat = d.get("catalogue_id") or (d.get("produit_id") if isinstance(d.get("produit_id"), str) and not str(d.get("produit_id")).isdigit() else None)
                pid = None if cat else d.get("produit_id")
                sport = d.get("sport")
                if not sport and cat:
                    sport = (catalogue.charger(cat) or {}).get("sport") or "hockey"
                elif not sport and pid:
                    row = c.execute("SELECT nom, sport FROM produits WHERE id=?", (pid,)).fetchone()
                    sport = row and (row["sport"] or sports.detecter(row["nom"], defaut=None))
                sport = sports.valide(sport or self.reglages_lire().get("sport"))
                bid = c.execute("INSERT INTO breaks (nom, produit_id, mode, boites, cout, frais_pct, frais_fixe, statut, jeton, cree_le, catalogue_id, sport) "
                                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                                (d.get("nom") or "Break", pid, d.get("mode") or "equipes", _float(d.get("boites")) or 1,
                                 _float(d.get("cout")) or 0, _float(d.get("frais_pct")) or 0, _float(d.get("frais_fixe")) or 0,
                                 "ouvert", jeton, _maintenant(), cat, sport)).lastrowid
                if d.get("mode") == "aleatoire":
                    n = int(d.get("nb_places") or len(sports.equipes(sport)))
                    prix = _float(d.get("prix_place")) or 0
                    for i in range(n):
                        c.execute("INSERT INTO places (break_id, cle, libelle, prix, ordre) VALUES (?,?,?,?,?)",
                                  (bid, f"P{i + 1}", f"Place {i + 1}", prix, i))
                else:
                    for i, pl in enumerate(d.get("places") or []):
                        c.execute("INSERT INTO places (break_id, cle, libelle, prix, ordre) VALUES (?,?,?,?,?)",
                                  (bid, pl.get("cle"), pl.get("libelle") or pl.get("nom") or pl.get("cle"), _float(pl.get("prix")) or 0, i))
                c.commit()
            finally:
                c.close()
        return {"ok": True, "id": bid, "jeton": jeton}

    def breaks_liste(self):
        with _verrou:
            c = self._db()
            try:
                out = _dicts(c.execute(
                    "SELECT b.*, (SELECT COUNT(*) FROM places p WHERE p.break_id=b.id) AS nb_places, "
                    "(SELECT COUNT(*) FROM places p WHERE p.break_id=b.id AND p.vendu=1) AS nb_vendues, "
                    "(SELECT COALESCE(SUM(prix),0) FROM places p WHERE p.break_id=b.id AND p.vendu=1) AS revenus, "
                    "(SELECT COUNT(*) FROM frappes f WHERE f.break_id=b.id AND f.envoye=0 AND f.place_id IS NOT NULL) AS a_envoyer "
                    "FROM breaks b ORDER BY b.id DESC"))
            finally:
                c.close()
        for b in out:
            b.update(calcul.profit_break(b["revenus"], b["nb_vendues"], b["cout"], (b["frais_pct"] or 0) / 100,
                                         b["frais_fixe"] or 0, b["port_paye"] or 0))
        return out

    def break_detail(self, bid):
        with _verrou:
            c = self._db()
            try:
                b = c.execute("SELECT * FROM breaks WHERE id=?", (bid,)).fetchone()
                if not b:
                    return {"ok": False, "erreur": "Break introuvable"}
                b = dict(b)
                places = _dicts(c.execute("SELECT * FROM places WHERE break_id=? ORDER BY ordre", (bid,)))
                frappes = _dicts(c.execute("SELECT * FROM frappes WHERE break_id=? ORDER BY id DESC", (bid,)))
            finally:
                c.close()
        b["tirage"] = json.loads(b["tirage"]) if b.get("tirage") else None
        vendues = [p for p in places if p["vendu"]]
        b["bilan"] = calcul.profit_break(sum(p["prix"] for p in vendues), len(vendues), b["cout"], (b["frais_pct"] or 0) / 100,
                                         b["frais_fixe"] or 0, b["port_paye"] or 0)
        return {"ok": True, "break": b, "places": places, "frappes": frappes}

    def break_recap(self, bid, langue=None):
        """12 nov 2026 (forums : « des breakers qui ne nomment ni les joueurs ni les hits dans le recap ») : le recapitulatif
        clair d'un break, place par place : l'acheteur, puis chaque carte sortie pour lui. Pret a copier (Whatnot, Instagram,
        Discord, courriel). Aucun prix ni valeur : juste qui a eu quoi."""
        d = self.break_detail(bid)
        if not d.get("ok"):
            return d
        en = (langue or self.reglages_lire().get("langue") or "fr") == "en"
        b, places, frappes = d["break"], d["places"], d["frappes"]
        par = {}
        for f in reversed(frappes):                       # dans l'ordre ou elles sont sorties
            par.setdefault(f.get("place_id"), []).append(f)
        lignes, R = [], []
        for p in places:
            if not p.get("vendu"):
                continue
            cartes = [str(f.get("carte") or f.get("joueur") or "").strip() for f in par.get(p["id"], []) if (f.get("carte") or f.get("joueur"))]
            R.append({"place": p.get("libelle") or p.get("cle"), "acheteur": p.get("acheteur") or "", "cartes": cartes})
            lignes.append(f"• {p.get('libelle') or p.get('cle')} — {p.get('acheteur') or ('?')} : " + (", ".join(cartes) if cartes else ("no hit" if en else "aucun hit")))
        sans = [str(f.get("carte") or "").strip() for f in par.get(None, []) if f.get("carte")]
        tete = (f"RECAP — {b.get('nom') or ''}" if en else f"RÉCAP — {b.get('nom') or ''}").strip(" —")
        n_h = sum(len(x["cartes"]) for x in R)
        pied = (f"{n_h} hit{'s' if n_h != 1 else ''} · {len(R)} spots" if en else f"{n_h} hit{'s' if n_h != 1 else ''} · {len(R)} places")
        texte = "\n".join([tete] + lignes + ([("Not assigned: " if en else "Pas encore attribuées : ") + ", ".join(sans)] if sans else []) + [pied])
        return {"ok": True, "places": R, "sans_place": sans, "texte": texte, "hits": n_h}

    def break_maj(self, bid, champs):
        ok = {k: v for k, v in (champs or {}).items() if k in ("nom", "port_paye", "cout", "statut", "frais_pct", "frais_fixe")}
        for k in ("port_paye", "cout", "frais_pct", "frais_fixe"):
            if k in ok:
                ok[k] = _float(ok[k]) or 0.0
        if not ok:
            return {"ok": False}
        with _verrou:
            c = self._db()
            try:
                c.execute(f"UPDATE breaks SET {', '.join(k + '=?' for k in ok)} WHERE id=?", list(ok.values()) + [bid])
                if ok.get("statut") == "ferme":
                    c.execute("UPDATE breaks SET ferme_le=? WHERE id=?", (_maintenant(), bid))
                c.commit()
            finally:
                c.close()
        return {"ok": True}

    def place_maj(self, place_id, champs):
        ok = {k: v for k, v in (champs or {}).items() if k in ("acheteur", "vendu", "paye", "prix")}
        if "prix" in ok:
            ok["prix"] = _float(ok["prix"]) or 0.0
        if "acheteur" in ok and ok["acheteur"] and "vendu" not in ok:
            ok["vendu"] = 1
        if not ok:
            return {"ok": False}
        with _verrou:
            c = self._db()
            try:
                c.execute(f"UPDATE places SET {', '.join(k + '=?' for k in ok)} WHERE id=?", list(ok.values()) + [place_id])
                c.commit()
            finally:
                c.close()
        return {"ok": True}

    def break_engager(self, bid):
        """Avant le tirage : publie l'empreinte de la graine (engagement)."""
        graine = secrets.token_hex(16)
        import hashlib
        with _verrou:
            c = self._db()
            try:
                # 4 nov 2026 (revue) : un tirage fait n'est jamais efface ; une empreinte deja publiee reste la meme
                b = c.execute("SELECT empreinte, tirage FROM breaks WHERE id=?", (bid,)).fetchone()
                if not b:
                    return {"ok": False, "erreur": "Break introuvable"}
                try:
                    t = json.loads(b["tirage"] or "null") or {}
                except ValueError:
                    t = {}
                if t.get("resultat"):
                    return {"ok": False, "erreur": "Le tirage est déjà fait"}
                if b["empreinte"] and t.get("graine_secrete"):
                    return {"ok": True, "empreinte": b["empreinte"]}
                c.execute("UPDATE breaks SET empreinte=?, tirage=? WHERE id=?",
                          (hashlib.sha256(graine.encode()).hexdigest(), json.dumps({"graine_secrete": graine}), bid))
                c.commit()
            finally:
                c.close()
        return {"ok": True}

    def break_tirage(self, bid):
        """Mode aleatoire : attribue les equipes aux places vendues, au hasard,
        avec la graine engagee (ou une nouvelle). Horodate et publie."""
        d = self.break_detail(bid)
        if not d.get("ok"):
            return d
        b = d["break"]
        if b["mode"] != "aleatoire":
            return {"ok": False, "erreur": "Le tirage sert aux breaks en équipes aléatoires"}
        if b.get("tirage") and b["tirage"].get("resultat"):
            return {"ok": False, "erreur": "Le tirage est déjà fait"}
        vendues = [p for p in d["places"] if p["vendu"]]
        if not vendues:
            return {"ok": False, "erreur": "Aucune place vendue"}
        lots = list(sports.equipes(b.get("sport")).keys())
        graine = (b.get("tirage") or {}).get("graine_secrete")
        t = calcul.tirage([p["id"] for p in vendues], lots, graine)
        par_place = {}
        for paire in t["resultat"]:
            par_place.setdefault(paire["participant"], []).append(paire["lot"])
        # plus d'equipes que de places : les equipes restantes sont distribuees a tour de role
        restants = lots[len(vendues):] if len(vendues) < len(lots) else []
        if restants:
            melange = [x["lot"] for x in t["resultat"]]
            reste = [l for l in random_ordre(lots, t["graine"]) if l not in melange]
            for i, l in enumerate(reste):
                par_place[vendues[i % len(vendues)]["id"]].append(l)
        with _verrou:
            c = self._db()
            try:
                for pid, equipes in par_place.items():
                    c.execute("UPDATE places SET lot=? WHERE id=?", (",".join(e for e in equipes if e), pid))
                c.execute("UPDATE breaks SET tirage=?, empreinte=?, statut='tire' WHERE id=?",
                          (json.dumps({"graine": t["graine"], "empreinte": t["empreinte"], "le": _maintenant(),
                                       "methode": t["methode"], "lots": lots, "participants": [p["id"] for p in vendues],
                                       "resultat": [{"place": k, "equipes": v} for k, v in par_place.items()]}),
                           t["empreinte"], bid))
                c.commit()
            finally:
                c.close()
        return {"ok": True}

    def _place_de_equipe(self, places, mode, equipe, joueur, sport=None, ligue=None):
        code = calcul.code_equipe(equipe, sport)
        # 24 nov 2026 : une carte d'equipe nationale (Team Canada) suit le joueur : son equipe de la ligue, et sa division
        if ligue and joueur and str(joueur).strip() in ligue and calcul.division(code, sport) == "Autre":
            code = ligue[str(joueur).strip()]
        dv = calcul.division(code, sport) if mode == "divisions" else None
        for p in places:
            if mode == "joueurs" and joueur and str(p["cle"]).strip().lower() == str(joueur).strip().lower():
                return p
            if mode == "divisions" and p["cle"] == dv:
                return p
            if mode == "equipes" and p["cle"] == code:
                return p
            if mode == "aleatoire" and code and code in str(p.get("lot") or "").split(","):
                return p
        return None

    def frappe_ajouter(self, bid, d):
        """Carte frappee pendant le break -> attribuee a la bonne place. Une
        carte a 2 equipes (« MTL/TOR ») : pile ou face horodate."""
        d = d or {}
        det = self.break_detail(bid)
        if not det.get("ok"):
            return det
        b, places = det["break"], det["places"]
        sport = b.get("sport")
        brutes = [calcul.code_equipe(e, sport) for e in re.split(r"\s*[/,]\s*", str(d.get("equipe") or "")) if e.strip()]
        connues = [e for e in brutes if e in sports.equipes(sport)]
        equipes = list(dict.fromkeys(connues or brutes))          # sans doublon, dans l'ordre
        multi = None
        if len(equipes) > 1:
            pf = calcul.pile_ou_face(equipes)
            multi = json.dumps({"options": equipes, "gagnant": pf["gagnant"], "graine": pf["graine"], "le": _maintenant()})
            equipe = pf["gagnant"]
        else:
            equipe = equipes[0] if equipes else ""
        ligue = None
        if b.get("mode") in ("divisions", "equipes") and d.get("joueur") and b.get("catalogue_id") and calcul.division(equipe, sport) == "Autre":
            try:
                import catalogue
                ligue = calcul.equipes_ligue(catalogue.charger(b["catalogue_id"]).get("cartes") or [], sport)
            except Exception:
                ligue = None
        place = self._place_de_equipe(places, b["mode"], equipe, d.get("joueur"), sport, ligue)
        with _verrou:
            c = self._db()
            try:
                fid = c.execute("INSERT INTO frappes (break_id, carte, joueur, equipe, valeur, place_id, tirage_multi, cree_le) "
                                "VALUES (?,?,?,?,?,?,?,?)",
                                (bid, d.get("carte") or "", d.get("joueur") or "", calcul.code_equipe(equipe, sport),
                                 _float(d.get("valeur")), place["id"] if place else None, multi, _maintenant())).lastrowid
                c.commit()
            finally:
                c.close()
        return {"ok": True, "id": fid, "place": place, "pile_ou_face": json.loads(multi) if multi else None}

    def frappe_maj(self, fid, champs):
        ok = {k: v for k, v in (champs or {}).items() if k in ("envoye", "suivi", "place_id", "valeur", "carte")}
        if not ok:
            return {"ok": False}
        with _verrou:
            c = self._db()
            try:
                c.execute(f"UPDATE frappes SET {', '.join(k + '=?' for k in ok)} WHERE id=?", list(ok.values()) + [fid])
                c.commit()
            finally:
                c.close()
        return {"ok": True}

    def frappe_supprimer(self, fid):
        with _verrou:
            c = self._db()
            try:
                c.execute("DELETE FROM frappes WHERE id=?", (fid,))
                c.commit()
            finally:
                c.close()
        return {"ok": True}

    def break_envois(self, bid):
        """Par acheteur : ses places et ses cartes frappees, a envoyer."""
        d = self.break_detail(bid)
        if not d.get("ok"):
            return d
        par_place = {p["id"]: p for p in d["places"]}
        acheteurs = {}
        for f in d["frappes"]:
            p = par_place.get(f["place_id"])
            nom = (p or {}).get("acheteur") or ("(place non vendue)" if p else "(sans place)")
            a = acheteurs.setdefault(nom, {"acheteur": nom, "places": set(), "cartes": [], "a_envoyer": 0})
            if p:
                a["places"].add(p["libelle"] + (f" ({p['lot']})" if p.get("lot") else ""))
            a["cartes"].append(f)
            a["a_envoyer"] += 0 if f["envoye"] else 1
        out = sorted(({**a, "places": sorted(a["places"])} for a in acheteurs.values()), key=lambda a: -a["a_envoyer"])
        return {"ok": True, "acheteurs": out}

    def break_csv_envois(self, bid):
        e = self.break_envois(bid)
        s = io.StringIO()
        w = csv.writer(s)
        w.writerow(["Acheteur", "Places", "Carte", "Joueur", "Équipe", "Valeur", "Envoyée", "Suivi"])
        for a in e.get("acheteurs") or []:
            for f in a["cartes"]:
                w.writerow([a["acheteur"], " | ".join(a["places"]), f["carte"], f["joueur"], f["equipe"],
                            f["valeur"] or "", "oui" if f["envoye"] else "non", f["suivi"] or ""])
        return {"ok": True, "csv": s.getvalue(), "nom": f"envois_break_{bid}.csv"}

    def break_public(self, jeton):
        """Page de transparence (lecture seule) : places, prix, tirage, cartes."""
        with _verrou:
            c = self._db()
            try:
                b = c.execute("SELECT id FROM breaks WHERE jeton=?", (jeton,)).fetchone()
            finally:
                c.close()
        if not b:
            return None
        d = self.break_detail(b["id"])
        br = d["break"]
        t = br.get("tirage") or {}
        if t.get("graine_secrete"):
            t = {"engage": True}             # la graine reste secrete jusqu'au tirage
        prod = next((p for p in self.produits_liste() if p["id"] == br["produit_id"]), None)
        lignes_ck = self.checklist(prod["id"]) if prod else []
        if not prod and br.get("catalogue_id"):
            pc = catalogue.charger(br["catalogue_id"])
            if pc:
                prod = {"nom": pc["nom"], "format": (pc.get("formats") or [{}])[0].get("format") or "Boîte"}
                lignes_ck = [{"equipe": c.get("equipe"), "recrue": 1 if c.get("recrue") else 0, "auto": 1 if c.get("auto") else 0,
                              "tirage": c.get("tirage")} for c in pc["cartes"]]
        resume = {}
        if prod:
            for k in lignes_ck:
                for code in dict.fromkeys(calcul.code_equipe(e, br.get("sport")) for e in re.split(r"\s*[/,]\s*", str(k["equipe"] or "?")) if e.strip()):
                    r = resume.setdefault(code, {"nb": 0, "recrues": 0, "autos": 0, "numerotees": 0})
                    r["nb"] += 1
                    r["recrues"] += k["recrue"] or 0
                    r["autos"] += k["auto"] or 0
                    r["numerotees"] += 1 if k["tirage"] else 0

        def masque(nom):
            nom = str(nom or "")
            return (nom[:2] + "•" * max(1, len(nom) - 3) + nom[-1:]) if len(nom) > 3 else ("•" * len(nom))
        return {"nom": br["nom"], "mode": br["mode"], "cree_le": br["cree_le"], "statut": br["statut"],
                "sport": sports.valide(br.get("sport")), "equipes": {k: v[0] for k, v in sports.equipes(br.get("sport")).items()},
                "empreinte": br.get("empreinte"), "tirage": t, "produit": prod and {"nom": prod["nom"], "format": prod["format"]},
                "boites": br["boites"],
                "places": [{"cle": p["cle"], "libelle": p["libelle"], "prix": p["prix"], "acheteur": masque(p["acheteur"]) if p["vendu"] else None,
                            "lot": p["lot"], "id": p["id"]} for p in d["places"]],
                "frappes": [{"carte": f["carte"], "joueur": f["joueur"], "equipe": f["equipe"], "place_id": f["place_id"],
                             "pile_ou_face": json.loads(f["tirage_multi"]) if f["tirage_multi"] else None, "le": f["cree_le"]}
                            for f in d["frappes"]],
                "resume_equipes": resume}

    # -- inventaire -------------------------------------------------------------------------------
    CHAMPS_CARTE = ("titre", "joueur", "annee", "marque", "set_nom", "numero", "parallele", "tirage", "auto", "grade", "equipe",
                    "cout", "valeur", "prix_demande", "emplacement", "statut", "item_number", "sku", "consignataire_id", "source",
                    "note", "client_id", "sport", "recrue", "relique", "cert", "photo", "photos", "photos_orig", "studio_v",
                    "port_paye",                  # 16 nov 2026 : l'envoi paye d'une vente, corrige dans sa fiche
                    "date_achat")                 # 4 dec 2026 : la date d'achat a la main (plus vieux que les 90 jours d'eBay)

    _INV_SCORES = {}

    def inventaire_scores(self):
        """12 nov 2026 (nuit de revue) : le Score SlabIQ de chaque carte encore chez lui (pas les vendues), d'un seul coup
        (le modele fait 300 titres en moins d'une seconde) ; garde tant que l'inventaire ne change pas (par compte). Une
        pastille sur chaque carte de l'inventaire : ce qui est recherche se voit tout de suite. Jamais un prix."""
        with _verrou:
            c = self._db()
            try:
                R = [tuple(r) for r in c.execute("SELECT id, titre, joueur, annee, marque, set_nom, parallele, tirage, grade, auto "
                                                  "FROM cartes WHERE statut!='Vendue' ORDER BY id DESC LIMIT 1500")]
            finally:
                c.close()
        # 16 nov 2026 (Mathieu : « aucun SlabIQ score affiche » dans l'inventaire) : une carte entree a la main (ou un titre
        # trop court) n'avait pas de titre utilisable : le titre est complete avec ses champs (annee, marque, set, joueur,
        # parallele, tirage, gradation)
        # 20 nov 2026 (Mathieu : « pourquoi C ? deux mega bonnes recrues du CH, une /25 de Premier : ca devrait etre A ») : le titre
        # « 2025-26 Ivan Demidov / Jacob Fowler /25 » ne disait ni Premier, ni Rookie, ni Patch (ils sont dans le set et le
        # parallele) : chaque champ absent du titre y est ajoute, toujours ; une carte a deux joueurs est notee sur le premier
        def titre_de(r):
            i, t, j, an, ma, se, pa, ti, gr, au = r
            t = str(t or "").strip()
            tl = t.lower()
            bouts = [str(x) for x in (an, ma, se, j, pa, ("/" + str(ti)) if ti else None, "Auto" if au else None, gr)
                     if x and str(x).strip().lower() not in tl]
            return " ".join(dict.fromkeys([t] + bouts if t else bouts)).strip()

        def joueur_de(j):
            j = str(j or "").strip()
            return re.split(r"\s*(?:/|&|\+|,|\bet\b|\band\b)\s*", j)[0].strip() or None if j else None
        L = [(r[0], titre_de(r), joueur_de(r[2])) for r in R]
        import hashlib
        import score_modele
        # 21 nov 2026 (vitesse, lu dans les piles du serveur : inventaire_scores 70 s et plus apres chaque mise a jour, et deux
        # fois en meme temps) :
        #  - le modele est charge AVANT de calculer la cle (sinon le 1er appel gardait son resultat sous l'empreinte 0 et le
        #    2e recalculait tout) ;
        #  - un seul calcul a la fois par compte (l'inventaire et ses tableaux demandaient le meme calcul en parallele) ;
        #  - le score de chaque carte est garde sur le disque du compte (a cote de sa base) : apres une mise a jour, rien a
        #    recalculer ; une carte ajoutee ou changee : seulement elle ;
        #  - une fois par jour, tout est refait en fond (les ventes d'hier comptent) : personne n'attend.
        # Le score d'une carte ne depend pas des autres cartes du lot (verifie : un lot, une par une, un sous-lot : identiques).
        try:
            score_modele.charger()
        except Exception:
            pass
        emp = str(score_modele._M.get("empreinte", 0.0))
        compte_ = comptes.courant() or "local"
        cle = compte_ + ":" + emp + ":" + hashlib.md5(json.dumps(L).encode()).hexdigest()
        if cle in Api._INV_SCORES:
            return Api._INV_SCORES[cle]
        with Api._INV_SC_GARDE:
            v_ = Api._INV_SC_VERROUS.setdefault(self.chemin_db, threading.Lock())
        with v_:
            if cle in Api._INV_SCORES:
                return Api._INV_SCORES[cle]
            jour = datetime.now().strftime("%Y-%m-%d")
            d = self._inv_sc_lire(emp)
            connus = (d or {}).get("cartes") or {}
            out, cartes, manq = {}, {}, []
            for i, t, j in L:
                h = Api._inv_sc_h(t, j)
                e = connus.get(str(i))
                if isinstance(e, list) and len(e) == 2 and e[0] == h:
                    cartes[str(i)] = e
                    if e[1] is not None:
                        out[str(i)] = e[1]
                else:
                    manq.append((i, t, j, h))
            if manq:
                try:
                    sc = score_modele.scores([str(t or "") for _, t, _, _ in manq], [j or None for _, _, j, _ in manq])
                except Exception as e:
                    print("Scores de l'inventaire : " + repr(e), flush=True)
                    sc = None
                if sc is None:
                    return {"ok": True, "scores": out}       # (modele pas encore charge, ou erreur) : rien de garde, le prochain appel reessaie
                for (i, _t, _j, h), s_ in zip(manq, sc):
                    cartes[str(i)] = [h, s_]
                    if s_ is not None:
                        out[str(i)] = s_
                self._inv_sc_ecrire({"empreinte": emp, "jour": (d or {}).get("jour") or jour, "cartes": cartes})
            r = {"ok": True, "scores": out}
            if len(Api._INV_SCORES) > 500:
                Api._INV_SCORES.clear()
            Api._INV_SCORES[cle] = r
        if d and d.get("jour") != jour and L:
            self._inv_sc_refaire(L, emp, cle, jour)
        return r

    _INV_SC_GARDE = threading.Lock()
    _INV_SC_VERROUS = {}
    _INV_SC_FOND = set()
    _INV_SC_UN = threading.Lock()          # un seul recalcul complet a la fois sur le serveur (le calcul prend le processeur)

    @staticmethod
    def _inv_sc_h(t, j):
        import hashlib
        return hashlib.md5((str(t or "") + "|" + str(j or "")).encode()).hexdigest()[:16]

    def _inv_sc_chemin(self):
        return os.path.splitext(self.chemin_db)[0] + "_scores_iq.json"

    def _inv_sc_lire(self, emp):
        try:
            with open(self._inv_sc_chemin(), encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and d.get("empreinte") == emp and isinstance(d.get("cartes"), dict):
                return d
        except (OSError, ValueError):
            pass
        return None

    def _inv_sc_ecrire(self, d):
        ch = self._inv_sc_chemin()
        try:
            tmp = ch + ".tmp" + str(threading.get_ident())
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(tmp, ch)
        except OSError as e:
            print("Scores de l'inventaire (disque) : " + repr(e)[:120], flush=True)

    def _inv_sc_refaire(self, L, emp, cle, jour):
        """Le recalcul du jour, en fond (les scores d'hier restent affiches pendant ce temps)."""
        ch = self.chemin_db
        with Api._INV_SC_GARDE:
            if ch in Api._INV_SC_FOND:
                return
            Api._INV_SC_FOND.add(ch)

        def travail():
            try:
                with Api._INV_SC_UN:
                    import score_modele
                    sc = score_modele.scores([str(t or "") for _, t, _ in L], [j or None for _, _, j in L])
                    if sc is None:
                        return
                    cartes = {str(i): [Api._inv_sc_h(t, j), s_] for (i, t, j), s_ in zip(L, sc)}
                    self._inv_sc_ecrire({"empreinte": emp, "jour": jour, "cartes": cartes})
                    Api._INV_SCORES[cle] = {"ok": True, "scores": {k: v[1] for k, v in cartes.items() if v[1] is not None}}
            except Exception as e:
                print("Scores de l'inventaire (fond) : " + repr(e)[:160], flush=True)
            finally:
                with Api._INV_SC_GARDE:
                    Api._INV_SC_FOND.discard(ch)
        comptes.fil(travail, nom="scores-inventaire")

    # 14 nov 2026 (Mathieu : « 157 $ de profit ? 170 - 59 et les frais, ca fait pas 157 ») : le profit d'une carte vendue
    # etait calcule A LA VENTE, avec le cout connu a ce moment-la (souvent aucun) ; quand l'achat eBay se reliait ensuite
    # (cout 59 $), le profit restait l'ancien (le net de la vente). Le profit d'une vente = prix + port charge - frais - port
    # paye - cout, refait chaque fois que le cout change, et une fois pour toutes les ventes deja faites.
    def _profit_juste(self, c, cid=None):
        """Refait le profit des cartes VENDUES (pas en consignation) a partir de leurs chiffres ; cid=None : toutes.
        16 nov 2026 (Mathieu : « payee 45, vendue 35 : profit 0 ? devrait etre -10 au minimum ») : une vente importee sans
        frais (frais NULL) gardait son vieux profit. Les frais manquants d'une vente eBay sont maintenant estimes avec les
        reglages (13,25 % + 0,40 $ sur prix + port charge), et le profit refait comme les autres."""
        pct, fixe = REGLAGES_DEFAUT.get("frais_ebay_pct", 13.25) / 100, REGLAGES_DEFAUT.get("frais_ebay_fixe", 0.40)
        try:                                         # les reglages du compte, lus sur la meme connexion (jamais de 2e verrou)
            for k, v in c.execute("SELECT k, v FROM reglages WHERE k IN ('frais_ebay_pct', 'frais_ebay_fixe')"):
                if k == "frais_ebay_pct":
                    pct = float(json.loads(v)) / 100
                else:
                    fixe = float(json.loads(v))
        except Exception:
            pass
        fr = ("COALESCE(frais, CASE WHEN COALESCE(canal,'eBay')='eBay' THEN ROUND((COALESCE(prix_vendu,0) + COALESCE(port_charge,0)) * ? + ?, 2) "
              "ELSE 0 END)")
        calc = f"ROUND(COALESCE(prix_vendu,0) + COALESCE(port_charge,0) - {fr} - COALESCE(port_paye,0) - COALESCE(cout,0), 2)"
        q = (f"UPDATE cartes SET profit = {calc} WHERE statut='Vendue' AND consignataire_id IS NULL AND prix_vendu IS NOT NULL "
             f"AND ABS(COALESCE(profit,0) - {calc}) > 0.01")
        par = [pct, fixe, pct, fixe]
        return c.execute(q + (" AND id=?" if cid is not None else ""), par + ([int(cid)] if cid is not None else [])).rowcount

    _PROFITS_REPARES = {}

    def inventaire_liste(self, filtres=None):
        f = filtres or {}
        try:
            self._reparer_soumissions()
        except Exception as e:
            print("Soumissions (reparation) : " + repr(e), flush=True)
        # 16 nov 2026 (Mathieu : vendue 35 $, payee 13 $, profit +33 $ ?) : refait a CHAQUE lecture de l'inventaire (une seule
        # requete, seulement les ventes dont le profit ne colle pas aux chiffres) : un vieux profit ne survit plus
        try:
            if True:
                with _verrou:
                    c = self._db()
                    try:
                        n = self._profit_juste(c)
                        c.commit()
                    finally:
                        c.close()
                Api._PROFITS_REPARES[self.chemin_db] = True
                if n:
                    print(f"Profits de ventes refaits : {n}", flush=True)
        except Exception as e:
            print("Profits (reparation) : " + repr(e)[:160], flush=True)
        sql, args = "SELECT * FROM cartes WHERE statut != 'Annulée'", []      # 18 nov 2026 : une vente annulee importee
        if f.get("statut"):
            sql += " AND statut=?"
            args.append(f["statut"])
        if f.get("dispo"):
            sql += " AND statut!='Vendue'"
        if f.get("consignation"):
            sql += " AND consignataire_id IS NOT NULL"
        if f.get("sans_cout"):                       # 22 oct 2026 - « Cout manquant » de l'accueil
            sql += " AND statut!='Vendue' AND cout IS NULL"
        if f.get("a_lister"):
            sql += " AND statut='En stock' AND COALESCE(emplacement,'') NOT IN ('Magasin','Collection')"
        if f.get("a_programmer"):                    # 23 nov 2026 (vitesse) : pas sur eBay, pas vendues ; le tri se fait dans la base
            sql += " AND COALESCE(statut,'') NOT IN ('Vendue','Listée') AND (item_number IS NULL OR item_number='' OR item_number=0)"
        if f.get("emplacement"):
            sql += " AND emplacement=?"
            args.append(f["emplacement"])
        if f.get("q"):
            sql += " AND (titre LIKE ? OR joueur LIKE ? OR set_nom LIKE ? OR sku LIKE ?)"
            args += [f"%{f['q']}%"] * 4
        if f.get("sport"):                           # 4 nov 2026 (revue) : avant la limite (le sport devine est refiltre plus bas)
            sql += " AND (sport=? OR sport IS NULL OR sport='')"
            args.append(f["sport"])
        sql += " ORDER BY id DESC LIMIT ?"
        args.append(max(1, min(5000, int(f.get("limite") or 2000))))      # 4 nov 2026 : 500 cachait le reste d'un gros inventaire
        with _verrou:
            c = self._db()
            try:
                # 4 nov 2026 (vitesse) : sans l'examen complet de chaque carte (des dizaines de Ko) : la note seulement
                cols = [r[1] for r in c.execute("PRAGMA table_info(cartes)") if r[1] != "etat_json"]
                sel = ", ".join('"%s"' % k for k in cols) + (", json_extract(etat_json, '$.note_min') AS _nmin, json_extract(etat_json, '$.note_max') AS _nmax"
                                                              if len(cols) < len([1 for _ in c.execute("PRAGMA table_info(cartes)")]) else "")
                try:
                    out = _dicts(c.execute(sql.replace("SELECT *", "SELECT " + sel, 1), args))
                except sqlite3.OperationalError:       # etat_json pas en JSON valide quelque part : l'ancienne lecture
                    out = _dicts(c.execute(sql, args))
            finally:
                c.close()
        defaut = self.reglages_lire().get("sport") or sports.DEFAUT
        try:                                     # 3 nov 2026 : la variation du prix de chaque carte (7, 30, 90 jours)
            import tendance_cartes
            tend = tendance_cartes.lire(self)
        except Exception as e:
            print("Tendance des cartes (lecture) : " + repr(e), flush=True)
            tend = {}
        public = not comps_permis(self)             # 10 nov 2026 : tendance (ventes) et repere « annonces » = admin seulement
        for r_ in out:
            if r_.get("statut") != "Vendue" and r_.get("id") in tend and not public:
                r_["tendance"] = tend[r_["id"]]
            if public or not prix_annonces_permis():
                for k_ in ("valeur_annonces", "valeur_annonces_n", "valeur_annonces_le"):
                    r_.pop(k_, None)
            if public:                               # 20 nov 2026 : l'analyse par les comps : admin et Platine
                for k_ in ("comps_valeur", "comps_n", "comps_sure", "comps_le", "comps_haut"):
                    r_.pop(k_, None)
        # 24 oct 2026 - repere prix : ton prix face aux memes cartes en vente (sante : mediane, plus bas, nombre)
        with _verrou:
            c = self._db()
            try:
                marche = {r["item_number"]: r for r in _dicts(c.execute(
                    "SELECT item_number, mediane, n, bas, verdict, ecart, suggestion, maj FROM sante"))}
            finally:
                c.close()
        for r in out:
            # 1er nov 2026 (Mathieu : « dans la vue collection, chaque carte comme dans un slab, le score = celui calcule par
            # l'IA ») : la note estimee seulement (min, max), pas tout l'examen (lourd)
            nmin, nmax = r.pop("_nmin", None), r.pop("_nmax", None)
            if nmin is not None:
                r["note_ia"] = {"min": nmin, "max": nmax if nmax is not None else nmin}
            ej = r.pop("etat_json", None)
            if ej:
                try:
                    e = json.loads(ej) or {}
                except ValueError:
                    e = {}
                if e.get("note_min") is not None:
                    r["note_ia"] = {"min": e.get("note_min"), "max": e.get("note_max") if e.get("note_max") is not None else e.get("note_min")}
            if not r.get("sport"):
                r["sport"] = sports.detecter(r.get("titre"), r.get("equipe"), r.get("set_nom"), r.get("marque"), defaut=defaut)
            m = marche.get(r.get("item_number")) if r.get("statut") != "Vendue" else None
            if m and m.get("mediane"):
                r["marche"] = {k: m[k] for k in ("mediane", "n", "bas", "verdict", "ecart", "suggestion", "maj")}
        import forfaits                          # Gratuit : le repere prix sur 3 cartes (les autres : « Pro »)
        if not ebay_prix_actif():                # interrupteur : pas de repere prix sur les annonces eBay
            for r_ in out:
                r_.pop("marche", None)
        elif not forfaits.est_pro():
            vus = 0
            for r in out:
                if r.get("marche"):
                    vus += 1
                    if vus > forfaits.LIMITES["repere"]:
                        r.pop("marche")
                        r["marche_pro"] = True
        # 5 nov 2026 (Mathieu : « les cartes achetees il y a plus de 3 mois : un tag pour les afficher sur eBay ») : une carte
        # en stock, pas sur eBay, ni en collection ni en envoi, achetee (achat eBay relie, sinon entree dans l'app) il y a
        # plus de 90 jours -> « A mettre sur eBay »
        try:
            with _verrou:
                c = self._db()
                try:
                    c.execute(self._SQL_ACHATS)
                    achat_le = {r[0]: r[1] for r in c.execute("SELECT carte_id, MIN(date) FROM achats_ebay WHERE carte_id IS NOT NULL GROUP BY carte_id")}
                finally:
                    c.close()
        except Exception:
            achat_le = {}
        lim90 = (datetime.now() - timedelta(days=AFFICHER_APRES_J)).strftime("%Y-%m-%d")
        for r in out:
            le = str(achat_le.get(r.get("id")) or r.get("date_achat") or r.get("cree_le") or "")[:10]
            r["achete_le"] = le or None
            r["date_ajout"] = not achat_le.get(r.get("id")) and not r.get("date_achat")
            r["a_afficher"] = bool(le and le <= lim90 and r.get("statut") == "En stock"
                                   and (r.get("emplacement") or "") not in ("Collection", "eBay") and not r.get("envoi_json"))
        for r in out:                            # 9 nov 2026 : preparee pour la vente, pas encore sur eBay
            r["a_finir"] = bool(r.get("a_finir_le") and r.get("statut") == "En stock" and not r.get("item_number")
                                and (r.get("emplacement") or "") not in ("Collection", "eBay") and not r.get("envoi_json"))
        # 27 nov 2026 (Mathieu : « on peut meme mettre cette pastille-la dans les cartes en inventaire, pas encore sur eBay, pour
        # que la personne decide si elle l'affiche non gradee ou l'envoie grader si elle est assez belle ») : la pastille
        # « A grader » sur une carte NON gradee, pas vendue, pas sur eBay et pas deja en envoi. 27 nov 2026 : Pro, Platine et admin ;
        # le gratuit voit la pastille seule (_niveau_ag)
        try:
            niv = self._niveau_ag()
            if True:
                import a_grader
                for r in out:
                    if (r.get("statut") in ("Vendue", "Listée") or r.get("item_number") or str(r.get("grade") or "").strip() or r.get("envoi_json") or r.get("soumission_id")
                            or (r.get("sport") or "hockey") != "hockey"):
                        continue
                    t = r.get("titre") or " ".join(str(r.get(k) or "") for k in ("annee", "marque", "set_nom", "joueur", "parallele", "numero")).strip()
                    e = a_grader.pastille(t, r.get("joueur"), proprio=True)      # v6 : elle est deja a toi (pas de taxe ni de port a l'achat)
                    if e:
                        r["ag"] = (a_grader.pour_client(e, verrou=True) if niv == "gratuit" else
                                   dict(a_grader.pour_client(e, prix=niv == "comps"), c=e.get("cp"), s=e.get("sp"), r=e.get("rp"), **({"g10": e.get("g10p")} if niv == "comps" else {})))
        except Exception as e:
            print("A grader (inventaire) : " + repr(e)[:160], flush=True)
        # 16 nov 2026 (le moment de VENDRE, mesure sur la banque YG : une Young Guns sortie depuis moins de 60 jours valait
        # 35 % de moins 2 mois plus tard, 97 % du temps, sur les deux periodes testees) : une carte d'un produit tout neuf,
        # pas vendue et pas en collection -> « Vends tot » (le reste du temps, rien : la flambee seule n'est pas un signal sur)
        try:
            import moment_yg
            for r in out:
                if r.get("statut") == "Vendue" or (r.get("emplacement") or "") == "Collection" or (r.get("sport") or "hockey") != "hockey":
                    continue
                vg = moment_yg.vague_de(r.get("titre") or "")
                if vg:
                    r["vendre_tot"] = {"jours": vg["jours"], "baisse_pct": vg["baisse_pct"]}
        except Exception as e:
            print("Vendre tot : " + repr(e)[:160], flush=True)
        # 20 nov 2026 (Mathieu : « dans Achetees et Collection, un indice : le joueur est a chier en ce moment, vends-la pas ») :
        # une carte pas vendue et pas sur eBay d'un joueur cle dont le marche est sous sa normale (marche_cles : verifie chaque
        # semaine sur l'annee de ventes : 93 % de ces creux remontaient 2 mois plus tard) -> « Garde-la ». Le « joueur en feu,
        # vends » n'est pas montre : la flambee seule n'a jamais ete un signal sur dans nos mesures.
        try:
            import marche_cles
            for r in (out if signaux_marche_actifs() else []):
                if r.get("statut") == "Vendue" or r.get("item_number") or r.get("vendre_tot") or (r.get("sport") or "hockey") != "hockey":
                    continue
                mb = marche_cles.bas(r.get("joueur") or "") if r.get("joueur") else None
                if mb and mb.get("source") == "marche" and mb.get("ecart_pct") is not None:
                    r["garder_bas"] = {"ecart_pct": mb["ecart_pct"]}
        except Exception as e:
            print("Garde-la : " + repr(e)[:160], flush=True)
        # 22 nov 2026 (Mathieu : « ce qui est dans notre inventaire, pas encore en vente : une petite pastille verte Sell ») : une
        # carte pas vendue et pas sur eBay d'un joueur de la liste « A vendre » (son marche est a un sommet) -> « a_vendre »
        try:
            V_ = a_vendre_noms()
            if V_:
                for r in out:
                    if r.get("statut") in ("Vendue", "Listée") or r.get("item_number") or (r.get("sport") or "hockey") != "hockey" or r.get("garder_bas"):
                        continue
                    v_ = V_.get(str(r.get("joueur") or "").strip().lower())
                    if v_:
                        r["a_vendre"] = v_
        except Exception as e:
            print("A vendre : " + repr(e)[:160], flush=True)
        if f.get("vendre_tot"):
            out = [r for r in out if r.get("vendre_tot")]
        if f.get("a_afficher"):
            out = [r for r in out if r.get("a_afficher")]
        if f.get("a_finir"):
            out = [r for r in out if r.get("a_finir")]
        if f.get("sport"):
            out = [r for r in out if r["sport"] == f["sport"]]
        # 16 nov 2026 (des tuiles « YOUNG GUNS... », « PRIZM BLACK & ... » : une vente importee sans joueur) : le joueur lu
        # dans le titre, pour le nom en haut de la tuile (la fiche, elle, ne change pas)
        try:
            import cartes_match
            for r in out:
                if not r.get("joueur") and r.get("titre"):
                    j = cartes_match.joueur_du_titre(r["titre"])
                    if j and len(j.split()) >= 2:
                        r["joueur_n"] = " ".join(w.capitalize() for w in j.split())
        except Exception:
            pass
        return out

    def carte_comps(self, item_number):
        """Les memes cartes en vente (gardees par cartes_match) pour une de tes annonces."""
        if not ebay_prix_actif():
            return {"ok": True, "comps": [], "n": 0, "coupe": True}
        with _verrou:
            c = self._db()
            try:
                r = c.execute("SELECT comps, mediane, n, bas, maj, requete FROM sante WHERE item_number=?", (str(item_number),)).fetchone()
            finally:
                c.close()
        if not r:
            return {"ok": True, "comps": [], "n": 0}
        try:
            comps = json.loads(r["comps"] or "[]")
        except ValueError:
            comps = []
        # 27 oct 2026 (licence eBay §8.1) : des annonces eBay de plus de 6 h ne sont plus montrees (la mediane, elle, vient
        # des ventes reelles)
        try:
            vieux = (datetime.now() - datetime.fromisoformat(str(r["maj"])[:19])).total_seconds() > 6 * 3600
        except (TypeError, ValueError):
            vieux = True
        if vieux:
            return {"ok": True, "comps": [], "mediane": r["mediane"], "n": r["n"], "bas": None, "maj": r["maj"],
                    "requete": r["requete"], "a_rafraichir": True}
        return {"ok": True, "comps": comps, "mediane": r["mediane"], "n": r["n"], "bas": r["bas"], "maj": r["maj"], "requete": r["requete"]}

    # 15 nov 2026 (Mathieu, une carte « On eBay » : « c'est meme plus cette photo-la, pourquoi c'est encore ca ? sur eBay ce
    # sont d'autres photos ») : la carte gardait la photo prise dans l'app (ou la vignette d'eBay, qui peut rester ancienne).
    # Maintenant, a chaque synchro, les photos des cartes en vente sont relues chez eBay (GetItem, toutes les photos, dans
    # l'ordre de l'annonce), les plus anciennes verifiees d'abord : la tuile et la fiche montrent ce que l'acheteur voit.
    PHOTOS_ANNONCES_PAR_TOUR = 200            # 1er tour : toutes ; ensuite chaque annonce une fois aux 20 h
    PHOTOS_ANNONCES_H = 20                    # une annonce est relue au plus une fois aux 20 h

    def _photos_annonces(self, n=None):
        n = int(n or self.PHOTOS_ANNONCES_PAR_TOUR)
        lim = (datetime.now() - timedelta(hours=self.PHOTOS_ANNONCES_H)).isoformat(timespec="seconds")
        with _verrou:
            c = self._db()
            try:
                lst = [(r[0], r[1]) for r in c.execute(
                    "SELECT id, item_number FROM cartes WHERE statut='Listée' AND item_number IS NOT NULL AND item_number<>'' "
                    "AND (photo_ebay_le IS NULL OR photo_ebay_le < ?) ORDER BY COALESCE(photo_ebay_le, '') ASC LIMIT ?", (lim, n))]
            finally:
                c.close()
        changees = 0
        for cid, item in lst:
            try:
                urls = ebay_compte.photos_item(item)
            except (RuntimeError, OSError) as e:
                print(f"[synchro] photos des annonces : {e}", flush=True)
                break
            with _verrou:
                c = self._db()
                try:
                    if urls:
                        r = c.execute("SELECT photo, photos FROM cartes WHERE id=?", (cid,)).fetchone()
                        nouv = json.dumps(urls[:12])
                        if r and (r[0] != urls[0] or (r[1] or "") != nouv):
                            changees += 1
                        c.execute("UPDATE cartes SET photo=?, photos=?, photo_ebay_le=? WHERE id=?", (urls[0], nouv, _maintenant(), cid))
                    else:
                        c.execute("UPDATE cartes SET photo_ebay_le=? WHERE id=?", (_maintenant(), cid))
                    c.commit()
                finally:
                    c.close()
        return changees

    def _photos_vendues(self, n=25):
        """Cartes vendues sans photo : la photo de l'annonce terminee (Trading GetItem, 90 jours). Peu d'appels par synchro."""
        with _verrou:
            c = self._db()
            try:
                lst = [r[0] for r in c.execute("SELECT item_number FROM cartes WHERE statut='Vendue' AND item_number IS NOT NULL "
                                               "AND COALESCE(photo,'')='' ORDER BY vendu_le DESC LIMIT ?", (int(n),))]
            finally:
                c.close()
        faites = 0
        for item in lst:
            try:
                u = ebay_compte.photo_item(item)
            except (RuntimeError, OSError):
                break
            with _verrou:
                c = self._db()
                try:
                    c.execute("UPDATE cartes SET photo=? WHERE item_number=? AND COALESCE(photo,'')=''", (u or "-", item))
                    c.commit()
                finally:
                    c.close()
            faites += 1
        return faites

    def carte_sauver(self, d):
        d = {k: v for k, v in (d or {}).items() if k in self.CHAMPS_CARTE or k == "id"}
        for k in ("cout", "valeur", "prix_demande", "port_paye"):
            if k in d:
                d[k] = _float(d[k])
        if "tirage" in d:
            d["tirage"] = _int(d["tirage"])
        if "date_achat" in d:
            d["date_achat"] = _date_achat(d["date_achat"])
            if d["date_achat"] is False:
                return {"ok": False, "erreur": "Date d'achat invalide (AAAA-MM-JJ, pas dans le futur)"}
        # 4 nov 2026 (revue) : une mise a jour partielle (statut, prix...) n'efface plus le titre ; vide expres -> refait
        # avec toute la fiche
        if not d.get("id"):
            if not d.get("titre"):
                d["titre"] = ebay_csv.titre_annonce(d)
        elif "titre" in d and not d.get("titre"):
            d["titre"] = ebay_csv.titre_annonce(dict(self.carte_lire(d["id"]) or {}, **{k: v for k, v in d.items() if k != "titre"}))
        # 23 oct 2026 - sport devine (titre, equipe, produit, joueur connu), sinon le sport principal
        if d.get("sport"):
            d["sport"] = sports.valide(d["sport"])
        elif not d.get("id"):                 # a la creation seulement : un choix fait a la main reste
            d["sport"] = self.sport_de(d)
        with _verrou:
            c = self._db()
            try:
                if d.get("id"):
                    cid = d.pop("id")
                    if "port_paye" in d and (c.execute("SELECT port_ebay FROM cartes WHERE id=?", (cid,)).fetchone() or [None])[0] is not None:
                        d.pop("port_paye")           # 2 dec 2026 : l'envoi vient de l'etiquette eBay : verrouille
                    if d:
                        if "item_number" in d:       # 4 nov 2026 : une NOUVELLE annonce n'a pas encore ete vue chez eBay
                            c.execute("UPDATE cartes SET vu_actif_le=NULL WHERE id=? AND COALESCE(item_number,'')<>?",
                                      (cid, str(d.get("item_number") or "")))
                        c.execute(f"UPDATE cartes SET {', '.join(k + '=?' for k in d)} WHERE id=?", list(d.values()) + [cid])
                        if ("cout" in d or "port_paye" in d) and "profit" not in d:
                            self._profit_juste(c, cid)            # 14 nov 2026 : un cout corrige sur une carte vendue
                else:
                    d.setdefault("statut", "En stock")
                    d.setdefault("emplacement", "Réserve")
                    d["cree_le"] = _maintenant()
                    cid = c.execute(f"INSERT INTO cartes ({', '.join(d)}) VALUES ({', '.join('?' * len(d))})", list(d.values())).lastrowid
                c.commit()
            finally:
                c.close()
        return {"ok": True, "id": cid}

    def carte_lire(self, cid):
        with _verrou:
            c = self._db()
            try:
                r = c.execute("SELECT * FROM cartes WHERE id=?", (cid,)).fetchone()
            finally:
                c.close()
        return dict(r) if r else {}

    def carte_garder(self, d):
        """27 oct 2026 - assistant de vente, « Garder dans mon inventaire » : la carte preparee (fiche, titre, prix, photos
        studio) entre dans l'inventaire (En stock), prete a publier plus tard d'un tap. Rien ne part chez eBay."""
        import photos_cartes
        d = dict(d or {})
        # 9 nov 2026 (Mathieu : le lot « Server unreachable » quand il quitte l'app 2 s) : l'app refait l'envoi au retour ; la
        # cle de l'envoi fait qu'une carte deja gardee (la reponse s'etait perdue) n'est jamais creee en double
        cle = str(d.get("cle") or "")
        cle = cle if re.fullmatch(r"[A-Za-z0-9_-]{8,40}", cle) and not d.get("cid") else ""
        if cle:
            c = self._db()
            try:
                c.execute("CREATE TABLE IF NOT EXISTS garder_cles (cle TEXT PRIMARY KEY, id INTEGER, le REAL)")
                c.execute("DELETE FROM garder_cles WHERE le < ?", (time.time() - 86400,))
                c.commit()
                row = c.execute("SELECT id FROM garder_cles WHERE cle=?", (cle,)).fetchone()
            finally:
                c.close()
            deja = self.carte_lire(row[0]) if row else None
            if deja:
                try:
                    ph = json.loads(deja.get("photos") or "[]")
                except ValueError:
                    ph = []
                return {"ok": True, "id": deja["id"], "photos": ph, "deja": True}
        carte = {k: v for k, v in (d.get("carte") or {}).items() if k in self.CHAMPS_CARTE and k not in ("id", "photo", "photos", "photos_orig", "studio_v", "statut")}
        # 12 nov 2026 (Mathieu : « regarde la catastrophe », le lot quitte au milieu puis repris : chaque carte 2 ou 3 fois) :
        # la MEME photo envoyee de nouveau (7 jours) rend la carte deja gardee, quelle que soit la cle de l'envoi
        h_ph = None
        if not d.get("cid") and cle and (d.get("photos") or []):          # les envois d'un lot (avec cle)
            import hashlib
            h_ph = hashlib.sha256(str((d.get("photos") or [""])[0]).encode()).hexdigest()[:32]
            c = self._db()
            try:
                c.execute("CREATE TABLE IF NOT EXISTS garder_photos (h TEXT PRIMARY KEY, id INTEGER, le REAL)")
                c.execute("DELETE FROM garder_photos WHERE le < ?", (time.time() - 7 * 86400,))
                c.commit()
                row = c.execute("SELECT id FROM garder_photos WHERE h=?", (h_ph,)).fetchone()
            finally:
                c.close()
            deja = self.carte_lire(row[0]) if row else None
            if deja and deja.get("statut") != "Vendue":
                try:
                    ph = json.loads(deja.get("photos") or "[]")
                except ValueError:
                    ph = []
                return {"ok": True, "id": deja["id"], "photos": ph, "deja": True}
        try:
            refs = photos_cartes.sauver(d.get("photos") or [])
            # 31 oct 2026 (Mathieu : « les photos pas deja modifiees comme dans seller ») : on montre la photo studio ;
            # l'originale est gardee a cote pour refaire le fond (et son niveau de flou) au moment de vendre
            orig = d.get("originales") or []
            refs_o = photos_cartes.sauver(orig) if orig and list(orig) != list(d.get("photos") or []) else []
        except ValueError as e:
            return {"ok": False, "erreur": str(e)}
        titre = re.sub(r"\s+", " ", str(d.get("titre") or "")).strip()[:80]
        champs = {**carte, "titre": titre or None, "prix_demande": _float(d.get("prix")), "cout": _float(d.get("cout")),
                  "photo": refs[0] if refs else None, "photos": json.dumps(refs) if refs else None,
                  "photos_orig": json.dumps(refs_o) if refs_o else None, "studio_v": STUDIO_V if refs_o else None}
        if d.get("cid"):
            champs["id"] = d["cid"]
        else:
            champs["statut"] = "En stock"
        r = self.carte_sauver({k: v for k, v in champs.items() if v not in (None, "")})
        # 9 nov 2026 (Mathieu : « un onglet pending : la personne part avant de finir, elle revient et reprend ses cartes pour
        # les mettre sur eBay en lot ») : une carte preparee pour la VENTE (pas la collection) est marquee « a finir »
        if not d.get("cid") and (carte.get("emplacement") or "") != "Collection":
            c = self._db()
            try:
                c.execute("UPDATE cartes SET a_finir_le=? WHERE id=?", (datetime.now().strftime("%Y-%m-%d %H:%M"), r["id"]))
                c.commit()
            finally:
                c.close()
        if h_ph:
            c = self._db()
            try:
                c.execute("INSERT OR REPLACE INTO garder_photos VALUES (?,?,?)", (h_ph, r["id"], time.time()))
                c.commit()
            finally:
                c.close()
        if cle:
            c = self._db()
            try:
                c.execute("INSERT OR REPLACE INTO garder_cles VALUES (?,?,?)", (cle, r["id"], time.time()))
                c.commit()
            finally:
                c.close()
        return {"ok": True, "id": r["id"], "photos": refs, "achat_lie": self._lier_achat_choisi(r["id"], d.get("achat"))}

    def _fusionner_depuis(self, source):
        """9 nov 2026 (Mathieu : 2 comptes, « Mathieu Bourassa » sur le cell et « hallofcardz » sur l'ordi ; « un moyen beton
        pour que ca n'arrive pas aux utilisateurs ») : quand une connexion (Apple, Google) d'un AUTRE compte est reliee a
        celui-ci, ses cartes (collection, inventaire, a finir), leurs photos et sa watchlist sont copiees ici, sans doublon.
        L'ancien compte garde tout (rien n'est efface) et renvoie ensuite vers celui-ci. Prive (jamais appele par l'app)."""
        import photos_cartes
        import shutil
        import sqlite3
        import watchlist as _wl
        cible = comptes.courant()
        if not cible or not source or source == cible or source not in comptes.lister():
            return {"ok": False, "erreur": "rien a fusionner"}
        if comptes.info(source).get("fusionne_dans"):
            return {"ok": True, "deja": True}
        with comptes.utiliser(source):
            ch_src, ph_src = self.chemin_db, photos_cartes.dossier()
        cartes, wl = [], []
        if os.path.isfile(ch_src):
            c = sqlite3.connect(ch_src, timeout=30)
            c.row_factory = sqlite3.Row
            try:
                for t, l in (("cartes", cartes), ("watchlist", wl)):
                    try:
                        l += [dict(r) for r in c.execute(f"SELECT * FROM {t}")]
                    except sqlite3.OperationalError:
                        pass
            finally:
                c.close()
        ph_dst = photos_cartes.dossier()

        def copier(ref):
            nom = str(ref or "").rsplit("/", 1)[-1]
            if photos_cartes._NOM.fullmatch(nom) and os.path.isfile(os.path.join(ph_src, nom)) and not os.path.exists(os.path.join(ph_dst, nom)):
                shutil.copy2(os.path.join(ph_src, nom), os.path.join(ph_dst, nom))
        n_c = n_w = 0
        with _verrou:
            c = self._db()
            try:
                cols = [r[1] for r in c.execute("PRAGMA table_info(cartes)") if r[1] != "id"]
                deja_items = {r[0] for r in c.execute("SELECT item_number FROM cartes WHERE item_number IS NOT NULL")}
                deja_t = {(r[0] or "", r[1] or "") for r in c.execute("SELECT titre, photo FROM cartes")}
                for k in cartes:
                    if (k.get("item_number") and k["item_number"] in deja_items) or ((k.get("titre") or "", k.get("photo") or "") in deja_t):
                        continue
                    for champ in ("photo", "photos", "photos_orig"):
                        v = k.get(champ)
                        try:
                            refs = json.loads(v) if champ != "photo" and v else ([v] if v else [])
                        except ValueError:
                            refs = []
                        for r_ in refs if isinstance(refs, list) else []:
                            copier(r_)
                    d = {x: k.get(x) for x in cols if x in k}
                    for x in ("soumission_id", "consignataire_id", "client_id"):     # des liens vers des tables de l'autre compte
                        if x in d:
                            d[x] = None
                    c.execute(f"INSERT INTO cartes ({', '.join(d)}) VALUES ({', '.join('?' * len(d))})", list(d.values()))
                    n_c += 1
                c.commit()
            finally:
                c.close()
        if wl:
            c = _wl._cx(self)
            try:
                wcols = [r[1] for r in c.execute("PRAGMA table_info(watchlist)")]
                for w in wl:
                    d = {x: w.get(x) for x in wcols if x in w}
                    n_w += c.execute(f"INSERT OR IGNORE INTO watchlist ({', '.join(d)}) VALUES ({', '.join('?' * len(d))})", list(d.values())).rowcount
                c.commit()
            finally:
                c.close()
        comptes.maj(source, fusionne_dans=cible, fusionne_le=datetime.now().isoformat(timespec="seconds"))
        # 30 nov 2026 (Mathieu : « pourquoi ma carte d'Austin Wolf a disparu de ma collection ? ») : les corrections faites UNE
        # fois par compte (le 20 nov : les achats eBay ranges dans la Collection remis dans « Achetees ») ont deja ete faites sur
        # ces cartes dans l'ancien compte ; le compte qui les recoit ne doit pas les refaire (la carte remise en Collection par la
        # personne depuis retournait dans « Achetees »)
        try:
            self.reglages_sauver({"auto_coll_corrige": True, "non_cartes_retires": True})
        except Exception as e:
            print("Fusion (reglages) : " + repr(e)[:120], flush=True)
        print(f"Fusion de comptes : {n_c} cartes, {n_w} suivies", flush=True)
        return {"ok": True, "cartes": n_c, "watchlist": n_w}

    def scan_decouper(self, devant, dos=None):
        """9 nov 2026 (Mathieu : les cartes scannees a l'ordi, plusieurs par page) : une page de numeriseur -> une photo par
        carte (et, si on donne aussi le scan des dos, chaque dos avec son devant). Rien n'est lu par l'IA ici (gratuit)."""
        import examen
        import photos_cartes
        import scans

        def ouvrir(u):
            brut = examen.data_url_octets(u)
            if len(brut) > 40_000_000:
                raise MessageClient("Scan trop lourd (40 Mo au plus)")
            im = examen.ouvrir(brut)
            if im.size[0] * im.size[1] > photos_cartes.MAX_PIXELS:
                im.thumbnail((8000, 8000))
            return im
        try:
            dv = scans.decouper(ouvrir(devant))
            ds = scans.decouper(ouvrir(dos)) if dos else []
        except (ValueError, OSError) as e:
            return {"ok": False, "erreur": str(e) or "Scan illisible"}
        if not dv:
            return {"ok": False, "erreur": "Aucune carte trouvée sur ce scan : laisse un peu d’espace entre les cartes, couvercle fermé"}
        paires = scans.apparier(dv, ds) if ds else [None] * len(dv)
        cartes = [{"devant": scans.jpeg_data_url(c["image"], cote=2400), "dos": scans.jpeg_data_url(ds[j]["image"], cote=2400) if j is not None else None,
                   "centre": c["centre"]} for c, j in zip(dv, paires)]
        return {"ok": True, "cartes": cartes, "n": len(cartes), "dos_sans_devant": max(0, len(ds) - sum(1 for j in paires if j is not None))}

    def _doublons_a_finir(self):
        """{id_garde: [ids en double]} : les cartes « a finir » qui sont la meme carte : la meme photo (empreinte visuelle :
        tolere une photo recompressee ou recadree un peu), ou le meme titre identifie. La plus ancienne est gardee."""
        import photos_cartes
        try:
            from PIL import Image as _Im
        except ImportError:
            _Im = None
        L = [x for x in (self.inventaire_liste({"dispo": 1, "a_finir": 1}) or []) if not x.get("item_number")]

        def empreinte(ref):
            f = photos_cartes.chemin(ref)
            if not f or not _Im:
                return None
            try:
                with _Im.open(f) as im:
                    g = im.convert("L").resize((9, 8))
                    px = list(g.getdata())
                return sum(1 << i for i in range(64) if px[(i // 8) * 9 + i % 8] > px[(i // 8) * 9 + i % 8 + 1])
            except Exception:
                return None
        info = [(int(x["id"]), empreinte(x.get("photo")), re.sub(r"\s+", " ", str(x.get("titre") or "")).strip().lower()) for x in L]
        parent = {i: i for i, _, _ in info}

        def racine(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        for k, (i, h, t) in enumerate(info):
            for j, h2, t2 in info[k + 1:]:
                meme_photo = h is not None and h2 is not None and bin(h ^ h2).count("1") <= 5
                # le meme titre seul ne suffit pas (2 vraies copies de la meme carte) : il faut aussi une photo proche
                meme_titre = len(t) >= 20 and t == t2 and h is not None and h2 is not None and bin(h ^ h2).count("1") <= 14
                if meme_photo or meme_titre:
                    a_, b_ = racine(i), racine(j)
                    if a_ != b_:
                        parent[max(a_, b_)] = min(a_, b_)
        groupes = {}
        for i, _, _ in info:
            groupes.setdefault(racine(i), []).append(i)
        return {min(l): sorted(x for x in l if x != min(l)) for l in groupes.values() if len(l) > 1}

    def doublons_a_finir(self):
        """12 nov 2026 : combien de doublons dans « A finir » (pour le bouton « Retirer les doublons »)."""
        d = self._doublons_a_finir()
        return {"ok": True, "n": sum(len(v) for v in d.values()), "groupes": len(d)}

    def doublons_retirer(self):
        """12 nov 2026 : retire les cartes en double (meme photo) de « A finir » ; garde la plus ancienne de chaque groupe.
        Jamais une carte deja sur eBay ou vendue."""
        d = self._doublons_a_finir()
        n = 0
        for _, ids in d.items():
            for i in ids:
                try:
                    self.carte_supprimer(i)
                    n += 1
                except Exception as e:
                    print("Doublon (retrait) : " + repr(e), flush=True)
        return {"ok": True, "retires": n}

    def cartes_a_finir_supprimer(self):
        """13 nov 2026 (Mathieu : « delete toutes les cartes a finir pour qu'on reparte a frais ») : supprime de l'inventaire
        toutes les cartes de « A finir » (photos comprises). Jamais une carte sur eBay, vendue, en envoi ou en collection :
        ces cartes-la ne sont pas « a finir »."""
        L = [x for x in (self.inventaire_liste({"dispo": 1, "a_finir": 1}) or []) if x.get("a_finir") and not x.get("item_number")]
        n = 0
        for x in L[:2000]:
            try:
                self.carte_supprimer(int(x["id"]))
                n += 1
            except Exception as e:
                print("A finir (suppression) : " + repr(e), flush=True)
        return {"ok": True, "supprimees": n}

    def cartes_a_finir_retirer(self, ids):
        """9 nov 2026 : « Retirer de À finir » : la carte reste dans l'inventaire, elle ne compte plus comme a finir."""
        ids = [int(i) for i in (ids or []) if str(i).isdigit()][:500]
        if not ids:
            return {"ok": True, "n": 0}
        c = self._db()
        try:
            c.execute(f"UPDATE cartes SET a_finir_le=NULL WHERE id IN ({','.join('?' * len(ids))})", ids)
            c.commit()
        finally:
            c.close()
        return {"ok": True, "n": len(ids)}

    def carte_photo_changer(self, cid, photo, index=0):
        """28 oct 2026 (Mathieu : « en tout temps il peut modifier la photo associee a la carte dans sa collection pour
        en prendre une meilleure ») : la nouvelle photo devient la premiere ; l'ancienne premiere est effacee du disque.
        9 nov 2026 (« changer la photo ne me donne pas acces a ma bibliotheque ») : index 1 = le dos (ajoute s'il manque)."""
        try:
            index = 1 if int(index or 0) == 1 else 0
        except (TypeError, ValueError):
            index = 0
        import photos_cartes
        carte = self.carte_lire(cid)
        if not carte:
            return {"ok": False, "erreur": "Carte introuvable"}
        try:
            refs = photos_cartes.sauver([photo])
        except ValueError as e:
            return {"ok": False, "erreur": str(e)}
        if not refs:
            return {"ok": False, "erreur": "Photo illisible : reprends-la"}
        try:
            avant = json.loads(carte.get("photos") or "[]")
            avant = avant if isinstance(avant, list) else []
        except ValueError:
            avant = []
        if not avant and carte.get("photo"):
            avant = [carte["photo"]]
        if index == 1 and not avant:
            index = 0                                        # pas de devant : la photo devient le devant
        remplace = lambda l: (l[:index] + refs[:1] + l[index + 1:]) if len(l) > index else (l + refs[:1])
        nouv = remplace(list(avant))
        maj = {"id": cid, "photo": nouv[0], "photos": json.dumps(nouv)}
        try:
            orig = json.loads(carte.get("photos_orig") or "[]")
        except ValueError:
            orig = []
        if isinstance(orig, list) and orig:                  # la nouvelle photo devient aussi l'originale de cette face
            if len(orig) > index and orig[index] not in nouv:
                try:
                    photos_cartes.supprimer([orig[index]])
                except Exception:
                    pass
            maj["photos_orig"] = json.dumps(remplace(list(orig)))
        self.carte_sauver(maj)
        if len(avant) > index and avant[index] not in nouv:
            try:
                photos_cartes.supprimer([avant[index]])
            except Exception:
                pass
        return {"ok": True, "photo": nouv[0], "photos": nouv}

    def carte_photos_inverser(self, cid):
        """13 nov 2026 (Mathieu : « encore inversees les photos ») : le devant et le dos d'une carte changent de place (et
        leurs originales). L'annonce eBay deja publiee garde son ordre (ebay=True : on le dit a l'utilisateur)."""
        carte = self.carte_lire(cid)
        if not carte:
            return {"ok": False, "erreur": "Carte introuvable"}
        try:
            l = json.loads(carte.get("photos") or "[]")
        except ValueError:
            l = []
        if not isinstance(l, list) or len(l) < 2:
            return {"ok": False, "erreur": "Il faut le devant ET le dos pour les inverser"}
        l[0], l[1] = l[1], l[0]
        maj = {"id": cid, "photo": l[0], "photos": json.dumps(l)}
        try:
            o = json.loads(carte.get("photos_orig") or "[]")
        except ValueError:
            o = []
        if isinstance(o, list) and len(o) >= 2:
            o[0], o[1] = o[1], o[0]
            maj["photos_orig"] = json.dumps(o)
        self.carte_sauver(maj)
        return {"ok": True, "photo": l[0], "photos": l, "ebay": bool(carte.get("item_number")) and carte.get("statut") == "Listée"}

    def carte_photo_retirer(self, cid, index=1):
        """11 nov 2026 (Mathieu : « on peut meme pas la supprimer ») : retire une photo de la carte (le dos d'une autre carte).
        Il reste toujours au moins une photo."""
        import photos_cartes
        carte = self.carte_lire(cid)
        if not carte:
            return {"ok": False, "erreur": "Carte introuvable"}
        try:
            index = int(index)
            avant = json.loads(carte.get("photos") or "[]")
            avant = avant if isinstance(avant, list) else []
        except (TypeError, ValueError):
            return {"ok": False, "erreur": "Photo introuvable"}
        if len(avant) < 2 or not 0 <= index < len(avant):
            return {"ok": False, "erreur": "Il faut garder au moins une photo"}
        nouv = avant[:index] + avant[index + 1:]
        maj = {"id": cid, "photo": nouv[0], "photos": json.dumps(nouv)}
        try:
            orig = json.loads(carte.get("photos_orig") or "[]")
        except ValueError:
            orig = []
        jeter = [avant[index]]
        if isinstance(orig, list) and len(orig) > index:
            jeter.append(orig[index])
            maj["photos_orig"] = json.dumps(orig[:index] + orig[index + 1:])
        self.carte_sauver(maj)
        try:
            photos_cartes.supprimer([r for r in jeter if r and r not in nouv])
        except Exception:
            pass
        with self._PAIRES_VERROU:
            self._paires_cache().pop(str(cid), None)
        return {"ok": True, "photo": nouv[0], "photos": nouv}

    _PAIRES_VERROU = threading.Lock()

    def _paires_chemin(self):
        import comptes
        return os.path.join(comptes.dossier() or DOSSIER, "paires_verif.json")

    def _paires_cache(self):
        ch = self._paires_chemin()
        m = getattr(self, "_paires_mem", None)
        if m is None or m[0] != ch:
            try:
                with open(ch, encoding="utf-8") as f:
                    v = json.load(f)
            except (OSError, ValueError):
                v = {}
            self._paires_mem = m = (ch, v if isinstance(v, dict) else {})
        return m[1]

    def paires_verifier(self, d=None):
        """11 nov 2026 (Mathieu : 3 annonces en ligne avec le dos d'une autre carte ; « on doit flagger ») : chaque carte a 2
        photos est revue (le dos est-il bien celui de ce devant ?) ; le resultat est garde par carte et par photos (une seule
        verification payee). -> {ok, res: {id: {meme, devant, dos}}}"""
        import base64, io
        import photos_cartes
        ids = [str(x) for x in ((d or {}).get("ids") or [])][:60]
        if not ids:
            return {"ok": True, "res": {}}
        if not self.reglages_lire().get("ia_photos_ok"):
            return {"ok": False, "erreur": "Permission de lecture par l’IA requise", "consentement_requis": True}
        cache, res, a_faire = self._paires_cache(), {}, []
        for cid in ids:
            c = self.carte_lire(int(cid) if cid.isdigit() else cid)
            if not c:
                continue
            try:
                ph = json.loads(c.get("photos_orig") or "[]") or json.loads(c.get("photos") or "[]")
            except ValueError:
                ph = []
            if not isinstance(ph, list) or len(ph) < 2:
                continue
            sig = "|".join(str(x) for x in ph[:2])
            e = cache.get(cid)
            if e and e.get("sig") == sig:
                res[cid] = {k: e.get(k) for k in ("meme", "devant", "dos")}
            else:
                a_faire.append((cid, sig, ph[:2]))

        def petite(ref):
            ch = photos_cartes.chemin(ref)
            if not ch:
                return None
            from PIL import Image, ImageOps
            im = ImageOps.exif_transpose(Image.open(ch)).convert("RGB")
            im.thumbnail((640, 640))
            b = io.BytesIO()
            im.save(b, "JPEG", quality=80)
            return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()
        prets = []
        for cid, sig, ph in a_faire:
            try:
                a, b = petite(ph[0]), petite(ph[1])
            except Exception:
                a = b = None
            if a and b:
                prets.append((cid, sig, a, b))
        for i in range(0, len(prets), vision.MAX_PAIRES):
            lot = prets[i:i + vision.MAX_PAIRES]
            try:
                r = vision.verifier_paires([(a, b) for _, _, a, b in lot])
            except Exception as e:
                print("Paires : " + repr(e), flush=True)
                break
            with self._PAIRES_VERROU:
                for (cid, sig, _, _), x in zip(lot, r):
                    if x.get("meme") is None:
                        continue
                    res[cid] = x
                    cache[cid] = dict(x, sig=sig)
                ch = self._paires_chemin()
                try:
                    with open(ch + ".tmp", "w", encoding="utf-8") as f:
                        json.dump(cache, f, ensure_ascii=False)
                    os.replace(ch + ".tmp", ch)
                except OSError:
                    pass
        return {"ok": True, "res": res}

    def carte_photos_studio(self, cid, photos, v=None):
        """31 oct 2026 (Mathieu : « la photo est pas centree », puis « mauvais cropping de la photo de face ») : les cartes
        gardees avant la photo studio, ou recadrees par une version plus ancienne du recadrage (studio_v). L'ecran recadre
        dans le telephone A PARTIR DES ORIGINALES et envoie le resultat ici ; les originales restent gardees a cote."""
        import photos_cartes
        v = int(v or 1)
        carte = self.carte_lire(cid)
        if not carte:
            return {"ok": False, "erreur": "Carte introuvable"}
        if carte.get("photos_orig") and int(carte.get("studio_v") or 0) >= v:
            return {"ok": True, "deja": True}
        lire = lambda k: (lambda x: x if isinstance(x, list) else [])(json.loads(carte.get(k) or "[]"))
        try:
            avant, orig = lire("photos"), lire("photos_orig")
        except ValueError:
            avant, orig = [], []
        avant = avant or ([carte["photo"]] if carte.get("photo") else [])
        base = orig or avant
        photos = list(photos or [])[:len(base)]
        if not base or not photos:
            return {"ok": False, "erreur": "Aucune photo"}
        try:
            refs = photos_cartes.sauver(photos)
        except ValueError as e:
            return {"ok": False, "erreur": str(e)}
        if len(refs) != len(photos):
            return {"ok": False, "erreur": "Photo illisible"}
        refs += base[len(refs):]
        self.carte_sauver({"id": cid, "photo": refs[0], "photos": json.dumps(refs), "photos_orig": json.dumps(base), "studio_v": v})
        vieux = [x for x in avant if x not in refs and x not in base] if orig else []      # l'ancien recadrage seulement
        if vieux:
            try:
                photos_cartes.supprimer(vieux)
            except Exception:
                pass
        return {"ok": True, "photos": refs}

    _ETAT_EN_COURS = {}

    def carte_etat(self, cid, forcer=False, langue=None, d=None):
        """13 nov 2026 (Mathieu : « sorti de ma carte et rerentre, ca me laissait encore peser sur grader ; l'app ne doit pas
        permettre plusieurs requetes ; une barre de progression, et la meme si on quitte et revient, jusqu'a la fin ») :
        une seule analyse a la fois par carte ; la lecture dit qu'une analyse est en cours (et depuis quand). L'analyse
        continue au serveur meme si l'app se ferme : son resultat est garde avec la carte."""
        k = (comptes.courant() or "local", str(cid))
        if forcer is None:
            r = self._carte_etat(cid, None, langue, d)
            t0 = Api._ETAT_EN_COURS.get(k)
            if t0 and time.time() - t0 < 600 and isinstance(r, dict):
                r = dict(r, en_cours=True, depuis=int(time.time() - t0))
            return r
        with _verrou:
            t0 = Api._ETAT_EN_COURS.get(k)
            if t0 and time.time() - t0 < 600:
                return {"ok": False, "en_cours": True, "depuis": int(time.time() - t0), "erreur": "Analyse déjà en cours pour cette carte"}
            Api._ETAT_EN_COURS[k] = time.time()
        try:
            return self._carte_etat(cid, forcer, langue, d)
        finally:
            Api._ETAT_EN_COURS.pop(k, None)

    def _carte_etat(self, cid, forcer=False, langue=None, d=None):
        """L'etat estime d'une carte (pre-gradation). d (facultatif) = {photos: [devant, dos] (data URL : les photos
        d'EXAMEN prises pour l'occasion), quads: [coins devant, coins dos] (0..1000, trouves dans le telephone), rasante:
        data URL}. Sans photos : celles de la fiche (les originales : la photo studio met un halo qui cache les aretes).
        1er nov 2026 (Mathieu : « je veux qu'on soit PARFAIT ») : zooms des coins et des bords, centrage mesure, regles de
        coherence, calibration sur les vraies notes revenues de PSA, et ce que les utilisateurs ont confirme ou rejete."""
        import base64
        import etat_verite
        import photos_cartes
        d = dict(d or {})
        carte = self.carte_lire(cid)
        if not carte:
            return {"ok": False, "erreur": "Carte introuvable"}
        try:
            refs = json.loads(carte.get("photos_orig") or "[]") or json.loads(carte.get("photos") or "[]") or ([carte["photo"]] if carte.get("photo") else [])
        except ValueError:
            refs = []
        refs = [r for r in refs if photos_cartes.chemin(r)][:2]
        try:
            garde = json.loads(carte.get("etat_json") or "null")
        except ValueError:
            garde = None
        precision = etat_verite.precision()
        if forcer is None:                     # lecture seule (l'ecran demande ce qui est garde, sans payer une analyse)
            if garde and (garde.get("examen") or garde.get("photos") == refs):
                garde = self._recentrer(cid, garde)       # 2 nov 2026 : aretes et centrage refaits une fois (sans IA)
                try:                                      # 9 nov 2026 : les points des defauts sur la vraie arete
                    garde = self._caler_defauts(cid, garde)
                except Exception as e_:
                    print("Calage des defauts : " + repr(e_), flush=True)
                garde = self._sans_texture_relique(carte, garde)
                garde = self._coherent(garde)
                return {"ok": True, **garde, "le": carte.get("etat_le"), "precision": precision}
            try:
                q = vision.statut_etat()
            except Exception:
                q = {}
            return {"ok": True, "aucun": True, "photos_changees": bool(garde), "quota": q, "precision": precision}
        if not self.reglages_lire().get("ia_photos_ok"):
            return {"ok": False, "erreur": "Permission de lecture par l’IA requise", "consentement_requis": True}
        try:                                   # 3 nov 2026 (revue de securite) : le quota AVANT tout travail sur les images
            if vision.disponible():
                vision._verifier_etat()
        except vision.Erreur as e:
            return {"ok": False, "erreur": str(e)}
        examen_ = bool(d.get("photos"))
        nouveaux = []                          # 3 nov 2026 (revue) : les photos gardees par CET appel (effacees s'il echoue)
        _entrees = {str(x) for x in (d.get("photos") or []) + [d.get("rasante"), d.get("rasante2")]
                    + [g.get("photo") for g in (d.get("gros_plans") or []) if isinstance(g, dict)] if x}
        _neufs = lambda: [r for r in nouveaux if str(r).startswith("/mes-photos/") and str(r) not in _entrees]   # jamais une photo deja gardee
        if examen_:                            # photos d'examen : gardees a part (les photos de la fiche ne changent pas)
            try:
                refs = photos_cartes.sauver(list(d["photos"])[:2])
                nouveaux += [r for r in refs if r not in (garde or {}).get("photos", [])]
                ras_ref = photos_cartes.sauver([d["rasante"]] + ([d["rasante2"]] if d.get("rasante2") else [])) if d.get("rasante") else []
                nouveaux += ras_ref
                # 3 nov 2026 : les gros plans des coins (facultatifs), gardes avec l'examen
                import bareme as _b
                gps = []
                for g in (d.get("gros_plans") or [])[:8]:
                    if isinstance(g, dict) and g.get("photo") and g.get("coin") in _b.COINS and g.get("face") in ("devant", "dos") \
                            and not any(x["face"] == g["face"] and x["coin"] == g["coin"] for x in gps):
                        rr = photos_cartes.sauver([g["photo"]])
                        nouveaux += rr
                        if rr:
                            gps.append({"face": g["face"], "coin": g["coin"], "ref": rr[0]})
            except ValueError as e:
                photos_cartes.supprimer(_neufs())
                return {"ok": False, "erreur": str(e)}
        else:
            ras_ref, gps = [], []
        if not refs:
            return {"ok": False, "erreur": "Ajoute une photo de la carte (devant, et dos si possible)"}
        lire_b64 = lambda r: "data:image/jpeg;base64," + base64.b64encode(open(photos_cartes.chemin(r), "rb").read()).decode()
        photos = [lire_b64(r) for r in refs]
        quads = [q if isinstance(q, list) and len(q) == 4 else None for q in (d.get("quads") or [])][:2]
        quads = self._affiner_quads(refs, quads)         # 2 nov 2026 : les aretes ajustees sur la photo pleine resolution
        try:
            res = vision.etat(photos, langue or self.reglages_lire().get("langue") or "fr", quads=quads,
                              rasante=lire_b64(ras_ref[0]) if ras_ref else None,
                              rasante2=lire_b64(ras_ref[1]) if len(ras_ref) > 1 else None,
                              gros_plans=[{"face": g["face"], "coin": g["coin"], "photo": lire_b64(g["ref"])} for g in gps],
                              calibration=etat_verite.calibration(), regles=etat_verite.regles(),
                              contexte={"titre": carte.get("titre"), "relique": bool(carte.get("relique")) or bool(_RE_RELIQUE.search(str(carte.get("titre") or "") + " " + str(carte.get("parallele") or ""))),
                                        "auto": bool(carte.get("auto")), "slab": bool(d.get("slab"))})
        except vision.Erreur as e:
            photos_cartes.supprimer(_neufs())
            return {"ok": False, "erreur": str(e)}
        except Exception:
            photos_cartes.supprimer(_neufs())
            raise
        res = {k: v for k, v in res.items() if k not in ("ok", "cache")}
        qu = res.pop("quads_utilises", None) or []          # 3 nov 2026 (revue) : le contour trouve par l'app, s'il n'y en avait pas
        # 9 nov 2026 (Mathieu : « le cercle encercle rien ; c'est le coin qu'il faut encercler ») : le contour AFFINE par
        # l'examen (celui que l'IA a vu, aretes trouvees sur la photo pleine resolution) passe avant le contour approximatif du
        # telephone : les zooms des defauts tombent sur la vraie arete
        quads = [(qu[i] if i < len(qu) and qu[i] else q) for i, q in enumerate(quads + [None] * (len(refs) - len(quads)))][:len(refs)]
        res.update(photos=refs, quads=quads, examen=examen_, rasante=ras_ref[0] if ras_ref else None, rasante2=ras_ref[1] if len(ras_ref) > 1 else None)
        if gps:
            q_ = {(g.get("face"), g.get("coin")): g for g in res.pop("gros_plans_q", None) or []}
            res["gros_plans"] = [dict(g, net=(q_.get((g["face"], g["coin"])) or {}).get("net")) for g in gps]
        else:
            res.pop("gros_plans_q", None)
        # 3 nov 2026 : l'image du RELIEF (une photo rasante, ou la difference de deux eclairages), gardee pour l'ecran
        if ras_ref:
            try:
                import examen as _ex
                import mesures as _mz
                ims = [_ex.ouvrir(open(photos_cartes.chemin(r), "rb").read()) for r in ras_ref[:2]]
                rl = _mz.difference_eclairages(ims[0], ims[1]) if len(ims) > 1 else {"image": _mz.relief(ims[0])}
                if rl and rl.get("image") is not None:
                    res["relief_img"] = photos_cartes.sauver(["data:image/jpeg;base64," + base64.b64encode(_ex.jpeg(rl["image"], 1200, 85)).decode()])[0]
                    res["relief_deux"] = len(ims) > 1
            except Exception as x:
                print("Relief : " + repr(x), flush=True)
        res["centrage_vue"] = self._reperes_vue(self._centrage_vue(refs, quads), res.get("centrage_reperes"))
        res["centrage_algo"] = self.CENTRAGE_ALGO
        anciens = [v.get("img") for v in ((garde or {}).get("centrage_vue") or {}).values() if v.get("img")]
        if garde and garde.get("examen"):      # l'ancien examen : ses photos a lui ne servent plus
            anciens += [x for x in (garde.get("photos") or []) + [garde.get("rasante"), garde.get("rasante2"), garde.get("relief_img")]
                        + [g.get("ref") for g in garde.get("gros_plans") or []] if x and x not in refs]
        le = _maintenant()
        with _verrou:
            c = self._db()
            try:
                c.execute("UPDATE cartes SET etat_json=?, etat_le=? WHERE id=?", (json.dumps(res, ensure_ascii=False), le, cid))
                c.commit()
            finally:
                c.close()
        if anciens:
            try:
                photos_cartes.supprimer(anciens)
            except Exception:
                pass
        # 5 nov 2026 (Mathieu : « une fois la photo evaluee, reduire la qualite pour prendre moins de place ») : l'examen est
        # fait (zooms pleine resolution envoyes a l'IA) : les photos sont allegees en arriere-plan (2400 px ; gros plans 1800)
        try:
            f_ = [photos_cartes.chemin(r) for r in list(refs) + list(ras_ref)]
            g_ = [photos_cartes.chemin(g["ref"]) for g in gps]
            # 7 nov 2026 : le devant et le dos restent en pleine resolution (le zoom de la fiche) tant que le disque a de la place
            hd = photos_cartes.garder_hd()
            threading.Thread(target=lambda: ((None if hd else photos_cartes.alleger(f_)), photos_cartes.alleger(g_, cote=1800)), daemon=True).start()
        except Exception as x:
            print("Allegement : " + repr(x), flush=True)
        return {"ok": True, **res, "le": le, "precision": precision}

    CENTRAGE_ALGO = 6                 # 9 nov 2026 : + l axe de symetrie, largeurs l / r corrigees, > 80/20 a verifier

    @staticmethod
    def _coherent(e):
        """2 nov 2026 (Mathieu : « comment la note finale est 8-9 avec juste des 9 et 9,5 ? ») : un examen d'avant le bareme
        fixe : les sous-notes ramenees sur l'echelle PSA (pas de 9,5) et la note globale recalculee avec la meme regle que
        les nouveaux (bareme.globale). On dit que c'est une ancienne analyse : la refaire donne les raisons precises."""
        import bareme
        if not e or e.get("bareme") or not e.get("notes"):
            return e
        notes = {k: (bareme.psa(v) if isinstance(v, (int, float)) else None) for k, v in (e.get("notes") or {}).items()}
        # 3 nov 2026 : un centrage MESURE (ratios gardes) donne sa note par les tolerances PSA, pas l'estime de l'ancienne IA
        import examen
        ok_r = lambda r: r if re.fullmatch(r"\d{2}/\d{2}", str(r or "").strip()) else None
        gd, hb, ds = ok_r(e.get("centrage_gd")), ok_r(e.get("centrage_hb")), ok_r(e.get("centrage_dos"))
        if gd or hb:
            big = lambda r: (lambda a, b: f"{max(a, b)}/{min(a, b)}")(*map(int, r.split("/"))) if r else None
            nc = examen.note_centrage({"gd": big(gd), "hb": big(hb)}, {"gd": big(ds)} if ds else None)
            if nc is not None:
                notes["centrage"] = float(nc)
        vs = [v for v in notes.values() if v is not None]
        if not vs:
            return e
        g = min(vs)                                # l'ancienne IA mettait 9 par prudence, pas pour un defaut vu
        bas = g
        if any(d.get("gravite") == "a verifier" and not d.get("masque") for d in e.get("defauts") or []):
            bas = bareme.psa(g - 1)                # des points incertains : la note s'ils se confirment
        return dict(e, notes=notes, note_max=g, note_min=bas, ancienne=True)

    @staticmethod
    def _sans_texture_relique(carte, e):
        """2 nov 2026 (Mathieu : « ce n'est pas une scratch de surface, c'est une patch ») : un ancien examen d'une carte a
        patch : les « rayures / taches / autres » de surface incertaines ou legeres (la texture du tissu, d'avant la regle)
        ne sont plus montrees. Le prochain examen les classe lui-meme (sur_relique)."""
        if not e or not e.get("defauts") or e.get("regle_relique"):
            return e
        if not (carte.get("relique") or _RE_RELIQUE.search(str(carte.get("titre") or "") + " " + str(carte.get("parallele") or ""))):
            return e
        tex = lambda d: d.get("zone") == "surface" and d.get("type") in ("rayure", "tache", "autre", "ligne d'impression") \
            and d.get("gravite") in ("a verifier", "leger")
        if not any(tex(d) for d in e["defauts"]):
            return e
        return dict(e, defauts=[dict(d, masque=True) if tex(d) else d for d in e["defauts"]])     # les numeros (avis) restent

    def _recentrer(self, cid, e):
        """2 nov 2026 (Mathieu : « ameliorer la detection des rebords ») : un examen fait avec l'ancienne detection : les
        aretes ajustees sur la photo et le centrage remesure par symetrie, une seule fois, sans repayer l'IA. Jamais si
        l'utilisateur a deja ajuste le contour ou les lignes a la main."""
        import photos_cartes
        cv0 = e.get("centrage_vue") or {}
        if e.get("centrage_algo") == self.CENTRAGE_ALGO or e.get("contour_manuel") or any(v.get("manuel") for v in cv0.values()) \
                or not e.get("quads") or not e.get("photos"):
            return e
        try:
            refs = list(e["photos"])
            quads = self._affiner_quads(refs, list(e["quads"]))
            cv = self._centrage_vue(refs, quads)
        except Exception as x:
            print("Centrage (refait) : " + repr(x), flush=True)
            return e
        anciens = [v.get("img") for v in cv0.values() if v.get("img")]
        e = dict(e, quads=quads, centrage_vue=cv, centrage_algo=self.CENTRAGE_ALGO)
        if not e.get("mesures"):                           # 3 nov 2026 : les mesures de l'app, sans repayer l'IA
            m = self._mesures_photos(refs, quads)
            if m:
                e["mesures"] = m
        with _verrou:
            c = self._db()
            try:
                c.execute("UPDATE cartes SET etat_json=? WHERE id=?", (json.dumps(e, ensure_ascii=False), cid))
                c.commit()
            finally:
                c.close()
        if anciens:
            try:
                photos_cartes.supprimer(anciens)
            except Exception:
                pass
        for face in ("devant", "dos"):
            if (cv.get(face) or {}).get("gd") or (cv.get(face) or {}).get("hb"):
                r = self.carte_centrage(cid, face, None)
                if r.get("ok"):
                    e = {k: v for k, v in r.items() if k != "ok"}
        return e

    def _caler_defauts(self, cid, e):
        """9 nov 2026 : un examen enregistre avant le calage : ses defauts de coin et de bord recales sur la vraie arete
        (une seule fois, sans IA). Avant le 9 nov (13 h 45), la bande du bord GAUCHE etait tournee a l'envers : la position
        lue par l'IA etait inversee (haut <-> bas) ; elle est remise a l'endroit au passage."""
        import examen
        import photos_cartes
        import vision
        ds = e.get("defauts") or []
        # v3 (9 nov, 15 h) : aussi le long du bord, vers la tranche blanche ; refait meme si une version d'avant l'a cale
        a_caler = any(str(d.get("zone") or "").startswith(("coin ", "bord ")) and d.get("cale_v") != 4 for d in ds)
        if not e.get("contre_verif") or (not a_caler and e.get("centrage_assaini")):
            return e
        refs = list(e.get("photos") or [])
        quads = list(e.get("quads") or []) + [None] * max(0, len(refs) - len(e.get("quads") or []))
        if not refs:
            return e
        e = json.loads(json.dumps(e))
        # 9 nov 2026 (« Dos 88/12 » sur la Willander) : un centrage enregistre au-dela de 80/20 est un mauvais repere : retire
        # (montre « a verifier » dans la grille), jamais affiche comme une mesure
        r80 = lambda r_: bool(re.fullmatch(r"\d{2}/\d{2}", str(r_ or ""))) and max(int(v) for v in str(r_).split("/")) > 80
        for k in ("centrage_gd", "centrage_hb", "centrage_dos"):
            if r80(e.get(k)):
                e[k] = ""
        for fc, v in (e.get("centrage_vue") or {}).items():
            if not isinstance(v, dict) or v.get("manuel"):
                continue
            for ax, k1, k2 in (("gd", "l", "r"), ("hb", "t", "b")):
                a_, b_ = v.get(k1), v.get(k2)
                if a_ is not None and b_ is not None and (a_ + b_) > 0 and 100 * max(a_, b_) / (a_ + b_) > 80:
                    g_ = round(100 * max(a_, b_) / (a_ + b_))
                    v["verifier_" + ax] = f"{g_}/{100 - g_}"
                    v[k1] = v[k2] = v[ax] = None
        e["centrage_assaini"] = True
        ims = []
        for r in refs[:2]:
            ch = photos_cartes.chemin(r)
            try:
                with open(ch, "rb") as f:
                    ims.append(examen.ouvrir(f.read()))
            except Exception:
                ims.append(None)
        for j_, im_ in enumerate(ims):                       # pas de contour garde : l'app le trouve sur la photo
            if im_ is not None and j_ < len(quads) and not quads[j_]:
                try:
                    import mesures
                    q0 = mesures.trouver_carte(im_)
                    quads[j_] = examen.affiner_quad(im_, q0, 0.03) if q0 else None
                except Exception:
                    pass
        if not e.get("bandes_v2"):
            for d in e["defauts"]:
                q = quads[1 if d.get("photo") == 1 else 0] if quads else None
                if d.get("zone") == "bord gauche" and q and len(q) == 4:
                    # la position le long du bord gauche, de haut en bas (0..1) -> son miroir
                    y0, y1 = q[0][1], q[3][1]
                    t = (float(d.get("y") or 0) - y0) / ((y1 - y0) or 1)
                    t = 1 - max(0.0, min(1.0, t))
                    d["x"], d["y"] = vision._bil(q, 0.01, t)
                    d.pop("cale", None)
                    d.pop("cale_v", None)
                    a_caler = True
            e["bandes_v2"] = True
        if a_caler:
            vision.caler_defauts(e, ims, quads, refaire=True)
            if any(quads) and not any(e.get("quads") or []):
                e["quads"] = quads
            for d in e["defauts"]:                           # meme sans calage possible : une seule tentative (v2)
                if str(d.get("zone") or "").startswith(("coin ", "bord ")):
                    d["cale_v"] = 4
        c = self._db()
        try:
            c.execute("UPDATE cartes SET etat_json=? WHERE id=?", (json.dumps(e, ensure_ascii=False), cid))
            c.commit()
        finally:
            c.close()
        return e

    @staticmethod
    def _mesures_photos(refs, quads):
        """Les mesures de mesures.py (blanc aux coins et aux bords, qualite de la photo) d'apres les photos gardees."""
        import examen
        import photos_cartes
        out = {}
        for j, ref in enumerate(refs[:2]):
            q = quads[j] if j < len(quads) else None
            ch = photos_cartes.chemin(ref)
            if not q or not ch:
                continue
            try:
                with open(ch, "rb") as f:
                    im = examen.ouvrir(f.read())
                c = examen.redresser(im, q)
                z = examen.redresser(im, q, 0.03, examen.COTE_ZOOM)
                m = examen._mesurer(im, q, c, z) or {}
                u = m.get("usure") or {}
                out["devant" if j == 0 else "dos"] = {"coins": u.get("coins") or {}, "bords": u.get("bords") or {},
                                                      "px_mm": (m.get("qualite") or {}).get("px_mm"), "qualite": m.get("qualite"),
                                                      "silhouette": m.get("silhouette")}
            except Exception as e:
                print("Mesures (photos) : " + repr(e), flush=True)
        return out

    @staticmethod
    def _reperes_vue(cv, reperes):
        """2 nov 2026 (Mathieu : « on doit voir le centrage et tes points de repere : ecriture, bord de la patch ») : chaque axe
        de la grille porte le NOM de son repere. Mesure par l'app : le nom donne par l'IA si elle a vu le meme repere (a 3 %
        pres), sinon « ligne imprimee ». Pas mesure par l'app : le repere de l'IA (lu sur la regle de la carte redressee)."""
        import examen
        cv = dict(cv or {})
        for r in reperes or []:
            face = "devant" if r.get("photo") == 0 else "dos"
            v = dict(cv.get(face) or {})
            if not v.get("img"):
                continue
            a, b = r["debut"] / 1000, 1 - r["fin"] / 1000
            k1, k2 = ("l", "r") if r["axe"] == "gd" else ("t", "b")
            if v.get(k1) is None or v.get(k2) is None:
                v[k1], v[k2] = round(a, 4), round(b, 4)
                v["source_" + r["axe"]] = "ia"
                v["repere_" + r["axe"]] = r.get("element") or ""
            elif abs(v[k1] - a) <= 0.03 and abs(v[k2] - b) <= 0.03:
                v["repere_" + r["axe"]] = r.get("element") or ""
            v.update(examen.ratios(v.get("l"), v.get("r"), v.get("t"), v.get("b")))
            cv[face] = v
        for v in cv.values():
            for ax, k in (("gd", "l"), ("hb", "t")):
                if v.get(k) is not None:
                    v.setdefault("source_" + ax, "app")
                    if not v.get("repere_" + ax):
                        v["repere_" + ax] = "ligne imprimée"
        return cv

    @staticmethod
    def _affiner_quads(refs, quads, recherche=0.04, manuel=False):
        """2 nov 2026 (Mathieu : « ameliorer la detection des rebords ») : chaque contour envoye par le telephone, ajuste sur
        les vraies aretes de la photo (examen.affiner_quad). Un contour qu'on ne peut pas ameliorer reste tel quel."""
        import examen
        import photos_cartes
        if not examen.disponible():
            return quads
        out = []
        for j, q in enumerate(quads or []):
            ch = photos_cartes.chemin(refs[j]) if j < len(refs) else None
            if not q or not ch:
                out.append(q)
                continue
            try:
                with open(ch, "rb") as f:
                    im_ = examen.ouvrir(f.read())
                qa = examen.affiner_quad(im_, q, recherche)
                # 3 nov 2026 (Mathieu : le gros plan d'un coin montrait le fond) : si l'app trouve un contour qui tranche
                # nettement mieux (un vieux contour decale), elle le garde
                try:
                    import mesures
                    if not manuel:                   # 3 nov 2026 (revue) : un contour place a la main n'est jamais remplace
                        qa = mesures.meilleur_contour(im_, qa)
                except Exception as e2:
                    print("Contour (meilleur) : " + repr(e2), flush=True)
                out.append(qa)
            except Exception as e:
                print("Contour (ajuste) : " + repr(e), flush=True)
                out.append(q)
        return out

    @staticmethod
    def _centrage_vue(refs, quads):
        """La carte redressee de chaque face (gardee) et ses bordures trouvees : l'ecran trace la grille de centrage dessus."""
        import base64
        import examen
        import photos_cartes
        out = {}
        if not examen.disponible():
            return out
        for j, ref in enumerate(refs[:2]):
            q = quads[j] if j < len(quads) else None
            ch = photos_cartes.chemin(ref)
            if not q or not ch:
                continue
            try:
                with open(ch, "rb") as f:
                    c = examen.redresser(examen.ouvrir(f.read()), q)
                if c is None:
                    continue
                img = photos_cartes.sauver(["data:image/jpeg;base64," + base64.b64encode(examen.jpeg(c, 1200, 90)).decode()])
                det = dict(examen.centrage_detail(c) or {})
                # 3 nov 2026 (Mathieu : « les evaluations doivent etre plus precises ») : un axe sans bordure symetrique est
                # mesure par les paires d'elements imprimes en miroir (fiables, et pas un decentrage de design a verifier)
                try:
                    import mesures
                    mp = mesures.centrage(c) or {}
                    for ax, k1, k2, s1, s2 in (("gd", "l", "r", "l", "r"), ("hb", "t", "b", "t", "b_")):
                        x = mp.get(ax)
                        # 3 nov 2026 (pratique, Suzuki Orange Checkers : la symetrie lisait 62/38 en haut/bas, la carte est
                        # a ~52/48) : 2 paires ou plus d'accord l'emportent sur la symetrie ; sinon, seulement si rien d'autre
                        if not x or x.get("a_verifier") or x.get("fiabilite") not in ("haute", "moyenne"):
                            continue
                        if det.get(ax) and x.get("fiabilite") != "haute":
                            continue
                        det[k1], det[k2], det[ax] = round(x[s1], 4), round(x[s2], 4), x["ratio"]
                        det["source_" + ax] = "paires"
                    # un fort decentrage (> 60/40) mesure sur un element de design, pas sur une bordure unie : peut-etre le
                    # dessin de la carte -> pas compte dans la note, montre « a verifier »
                    for ax, k1, k2 in (("gd", "l", "r"), ("hb", "t", "b")):
                        g_ = det.get(ax)
                        # 9 nov 2026 : au-dela de 80/20, toujours a verifier (un mauvais repere, presque toujours)
                        if g_ and int(str(g_).split("/")[0]) > 60 and (int(str(g_).split("/")[0]) > 80 or (det.get("source_" + ax) != "paires"
                                and not mesures.bordure_unie(c, ax, det.get(k1), det.get(k2)))):
                            det["verifier_" + ax] = g_
                            det[ax] = det[k1] = det[k2] = None
                except Exception as e2:
                    print("Centrage (paires) : " + repr(e2), flush=True)
                out["devant" if j == 0 else "dos"] = {"img": img[0] if img else None, "ratio": round(c.size[0] / c.size[1], 4), **det}
            except Exception as e:
                print("Centrage (vue) : " + repr(e), flush=True)
        return out

    def carte_centrage(self, cid, face, d):
        """1er nov 2026 : la grille de centrage ajustee a la main (les 4 lignes sur le cadre imprime, en fraction de la carte)
        -> les ratios, la sous-note de centrage (tolerances PSA) et la fourchette, mis a jour."""
        import examen
        carte = self.carte_lire(cid)
        try:
            e = json.loads((carte or {}).get("etat_json") or "null")
        except ValueError:
            e = None
        if not e or face not in ("devant", "dos"):
            return {"ok": False, "erreur": "Aucun examen pour cette carte"}
        vue = e.setdefault("centrage_vue", {}).setdefault(face, {})
        if d is None:                                  # « remettre la mesure de l'app »
            vue.pop("manuel", None)
            for k in ("l", "r", "t", "b"):
                vue[k] = vue.pop("auto_" + k, vue.get(k))
        else:
            for k in ("l", "r", "t", "b"):
                v = _float((d or {}).get(k))
                if v is None or not 0 <= v <= 0.45:
                    return {"ok": False, "erreur": "Place les 4 lignes sur le cadre imprimé"}
                if not vue.get("manuel"):
                    vue["auto_" + k] = vue.get(k)
                vue[k] = round(v, 4)
            vue["manuel"] = True
        rt = examen.ratios(vue.get("l"), vue.get("r"), vue.get("t"), vue.get("b"))
        vue.update(rt)
        dev, dos = (e["centrage_vue"].get("devant") or {}), (e["centrage_vue"].get("dos") or {})
        n = examen.note_centrage({"gd": dev.get("gd"), "hb": dev.get("hb")} if dev.get("gd") or dev.get("hb") else None,
                                 {"gd": dos.get("gd"), "hb": dos.get("hb")} if dos.get("gd") or dos.get("hb") else None)
        if face == "devant":
            e["centrage_gd"], e["centrage_hb"] = rt["gd"] or "", rt["hb"] or ""
        else:
            e["centrage_dos"] = rt["gd"] or rt["hb"] or ""
        if n is not None:
            notes = e.setdefault("notes", {})
            notes["centrage"] = float(n)
            e["centrage_mesure"] = True
            qui = "ajusté par toi" if (dev.get("manuel") or dos.get("manuel")) else "mesuré par l’app"
            e.setdefault("explications", {})["centrage"] = qui + " : " + " · ".join(x for x in (dev.get("gd"), dev.get("hb")) if x) + \
                ((" · dos " + (dos.get("gd") or dos.get("hb"))) if (dos.get("gd") or dos.get("hb")) else "")
            # 3 nov 2026 (revue) : la fourchette refaite avec le bareme (la pire sous-note), pas seulement rabaissee : un
            # centrage corrige a la main peut aussi la remonter
            import bareme as _bar
            hi = _bar.globale(notes) or 9.0
            if any(d_.get("gravite") not in ("a verifier",) and not d_.get("masque") for d_ in e.get("defauts") or []):
                hi = min(hi, 9.0)
            bas_ = {**notes, **{k: v for k, v in (e.get("notes_bas") or {}).items() if v is not None}}
            lo = _bar.globale(bas_) or hi
            if not e.get("notes_bas") and any(d_.get("gravite") == "a verifier" and not d_.get("masque") for d_ in e.get("defauts") or []):
                lo = min(lo, _bar.psa(hi - 1))           # ancien examen sans bas de fourchette par categorie : la regle de _coherent
            e["note_max"] = hi
            e["note_min"] = min(lo, hi)
        with _verrou:
            c = self._db()
            try:
                c.execute("UPDATE cartes SET etat_json=? WHERE id=?", (json.dumps(e, ensure_ascii=False), cid))
                c.commit()
            finally:
                c.close()
        return {"ok": True, **e}

    def carte_contour(self, cid, face, quad):
        """2 nov 2026 (Mathieu : « les chiffres ne sont pas a la bonne place ») : le contour de la carte corrige a la main sur la
        photo d'examen (4 coins, 0..1000, haut-gauche puis sens horaire) -> la carte redressee de nouveau, le centrage remesure
        (sous-note et fourchette), les numeros replaces par l'ecran. Rien n'est repaye a l'IA."""
        import photos_cartes
        carte = self.carte_lire(cid)
        try:
            e = json.loads((carte or {}).get("etat_json") or "null")
        except ValueError:
            e = None
        if not e or face not in ("devant", "dos"):
            return {"ok": False, "erreur": "Aucun examen pour cette carte"}
        j = 0 if face == "devant" else 1
        refs = list(e.get("photos") or [])
        if j >= len(refs):
            return {"ok": False, "erreur": "Pas de photo pour ce côté"}
        try:
            q = [[max(0, min(1000, int(round(float(x))))), max(0, min(1000, int(round(float(y)))))] for x, y in quad][:4]
        except (TypeError, ValueError):
            q = []
        if len(q) != 4:
            return {"ok": False, "erreur": "Place les 4 coins sur la carte"}
        aire = abs(sum(q[i][0] * q[(i + 1) % 4][1] - q[(i + 1) % 4][0] * q[i][1] for i in range(4))) / 2
        if aire < 40000:                                   # moins de 4 % de la photo : un clic de travers
            return {"ok": False, "erreur": "Le contour est trop petit : place les coins sur ceux de la carte"}
        q = self._affiner_quads(refs[:j + 1], [None] * j + [q], 0.015, manuel=True)[j] or q      # colle aux aretes, a 1,5 % pres
        quads = list(e.get("quads") or [])
        while len(quads) <= j:
            quads.append(None)
        quads[j] = q
        e["quads"] = quads
        vue = self._centrage_vue(refs[:j + 1], [None] * j + [q]).get(face)
        ancienne = ((e.get("centrage_vue") or {}).get(face) or {}).get("img")
        cv = e.setdefault("centrage_vue", {})
        if vue:
            cv[face] = vue
        else:
            cv.pop(face, None)
        e["contour_manuel"] = sorted(set((e.get("contour_manuel") or []) + [face]))
        with _verrou:
            c = self._db()
            try:
                c.execute("UPDATE cartes SET etat_json=? WHERE id=?", (json.dumps(e, ensure_ascii=False), cid))
                c.commit()
            finally:
                c.close()
        if ancienne and ancienne != (vue or {}).get("img"):
            try:
                photos_cartes.supprimer([ancienne])
            except Exception:
                pass
        if vue:
            return self.carte_centrage(cid, face, None)       # ratios, sous-note de centrage et fourchette, remesures
        return {"ok": True, **e}

    def carte_etat_avis(self, cid, i, vrai):
        """Un defaut signale : l'utilisateur le voit (vrai) ou non (faux). Garde avec l'examen, et compte (sans photo, sans
        nom) dans ce que l'analyseur apprend : les defauts « a verifier » souvent rejetes deviennent plus exigeants."""
        import etat_verite
        carte = self.carte_lire(cid)
        try:
            e = json.loads((carte or {}).get("etat_json") or "null")
        except ValueError:
            e = None
        if not e:
            return {"ok": False, "erreur": "Aucun examen pour cette carte"}
        try:
            d = (e.get("defauts") or [])[int(i)]
        except (TypeError, ValueError, IndexError):
            return {"ok": False, "erreur": "Défaut introuvable"}
        avis = e.setdefault("avis", {})
        avant = avis.get(str(i))
        v = None if vrai is None else bool(vrai)
        if v is None:
            avis.pop(str(i), None)
        else:
            avis[str(i)] = v
        etat_verite.avis(d, avant, v)
        with _verrou:
            c = self._db()
            try:
                c.execute("UPDATE cartes SET etat_json=? WHERE id=?", (json.dumps(e, ensure_ascii=False), cid))
                c.commit()
            finally:
                c.close()
        if v is not None and self.reglages_lire().get("ia_entrainement_ok"):
            try:                                   # 3 nov 2026 : un defaut confirme / rejete = une etiquette pour l'entrainement
                import entrainement
                entrainement.ajouter(carte, e, raison="avis")
            except Exception as x:
                print("Entrainement (avis) : " + repr(x), flush=True)
        return {"ok": True, "avis": avis}

    # -- 1er nov 2026 (Mathieu : « les cartes de la collection qu'on envoie se faire grader, et celles qu'on envoie en
    # consignation : la carte va en encan, comme chez un consignataire ») : le SUIVI de l'envoi. La carte reste dans la
    # collection ; elle porte l'envoi (ou, quand, combien) et l'app avertit quand c'est en retard.
    COMPAGNIES = ("PSA", "BGS", "SGC", "CGC", "TAG", "Autre")

    # 20 nov 2026 (Mathieu : « il manque toute l'info de la carte » dans la liste de consignation) : chaque titre decode en colonnes
    # (saison, produit, numero, parallele, numerotee, gradation, auto, patch, recrue) ; ce que la carte enregistre a la priorite
    def consig_details(self, titres):
        out = []
        for t in list(titres or [])[:400]:
            t = str(t or "")[:200]
            try:
                d = cartes_match.cible_titre(t)
            except Exception:
                d = {}
            g = d.get("grade") or {}
            an = d.get("annee")
            n_ = " " + cartes_match.norm(t) + " "
            _CONNUS = ("sp authentic", "sp game used", "the cup", "young guns", "ultimate collection", "black diamond", "artifacts", "trilogy",
                       "premier", "splendor", "tableau", "stature", "ice", "spx", "allure", "credentials", "clear cut", "series 1", "series 2",
                       "extended series", "o-pee-chee platinum", "metal universe", "parkhurst", "synergy", "chronology", "mvp", "future watch")
            pr_ = [p_ for p_ in list(cartes_match.PRODUITS) + list(_CONNUS) if len(p_) >= 3 and " " + p_ + " " in n_]
            prod = (max(pr_, key=len) if pr_ else "").title().replace("Sp ", "SP ").replace("Spx", "SPx").replace("Mvp", "MVP").replace("O-Pee-Chee", "").strip()
            for mq, nom_ in (("o-pee-chee", "O-Pee-Chee"), ("opc", "O-Pee-Chee"), ("upper deck", "Upper Deck"), ("topps", "Topps"), ("panini", "Panini"), ("bowman", "Bowman")):
                if " " + mq + " " in n_ and nom_.lower() not in prod.lower():
                    prod = (nom_ + " " + prod).strip()
                    break
            out.append({"annee": (f"{an}-{str(an + 1)[2:]}" if isinstance(an, int) and an >= 1950 else ""), "produit": prod,
                        "numero": ("#" + str(d["num"])) if d.get("num") else "", "serie": ("/" + str(d["serie"])) if d.get("serie") else "",
                        "parallele": " ".join(sorted((d.get("paralleles") or set()) - set(d.get("produits") or []))).title(),
                        "grade": (str(g.get("cie") or "").upper() + " " + str(g.get("note") or "")).strip() if g else "",
                        "auto": bool(d.get("auto")), "patch": bool(d.get("patch")), "rc": bool(d.get("rc"))})
        return {"ok": True, "details": out}

    def carte_envoi(self, cid, d=None):
        """d = {type: 'gradation'|'encan', ...} pour envoyer ; d = None (ou {retour: ...}) pour la revenue."""
        carte = self.carte_lire(cid)
        if not carte:
            return {"ok": False, "erreur": "Carte introuvable"}
        d = dict(d or {})
        jour = lambda v: str(v)[:10] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v or "")[:10]) else None
        txt = lambda v, n: re.sub(r"\s+", " ", str(v or "")).strip()[:n] or None
        maj = {}
        if not d or d.get("retour") is not None:
            try:
                avant = json.loads(carte.get("envoi_json") or "null") or {}
            except ValueError:
                avant = {}
            r = d.get("retour") or {}
            # revenue du gradage : le cout de gradation s'ajoute au cout de la carte ; la note lue (si donnee) va dans la fiche
            if avant.get("type") == "gradation":
                try:                           # 1er nov 2026 : la vraie note, comparee a l'examen d'avant l'envoi
                    import etat_verite
                    etat_verite.noter(carte.get("etat_json"), r.get("grade"), avant.get("compagnie"), r.get("sous_notes"))
                except Exception:
                    pass
                # 3 nov 2026 : la banque d'entrainement (seulement avec le OUI) : photos d'examen + mesures + vraie note
                if (r.get("grade") or r.get("sous_notes")) and self.reglages_lire().get("ia_entrainement_ok"):
                    try:
                        import entrainement
                        entrainement.ajouter(carte, carte.get("etat_json"), {**r, "compagnie": avant.get("compagnie")})
                    except Exception as e:
                        print("Entrainement (retour) : " + repr(e), flush=True)
                if avant.get("cout") and r.get("garder_cout", True):
                    maj["cout"] = round((carte.get("cout") or 0) + float(avant["cout"]), 2)
                g = txt(r.get("grade"), 20)
                if g:
                    maj["grade"] = g
                    if r.get("cert"):
                        maj["cert"] = txt(r.get("cert"), 20)
            maj["envoi_json"] = None
        else:
            t = d.get("type")
            if t == "gradation":
                cie = d.get("compagnie") if d.get("compagnie") in self.COMPAGNIES else "PSA"
                e = {"type": t, "compagnie": cie, "service": txt(d.get("service"), 30), "soumission": txt(d.get("soumission"), 30),
                     "envoye_le": jour(d.get("envoye_le")) or datetime.now().strftime("%Y-%m-%d"), "retour_prevu": jour(d.get("retour_prevu")),
                     "cout": _float(d.get("cout"))}
            elif t == "encan":
                if not txt(d.get("chez"), 40):
                    return {"ok": False, "erreur": "Écris chez qui la carte est consignée"}
                com = _float(d.get("commission"))
                e = {"type": t, "chez": txt(d.get("chez"), 40), "envoye_le": jour(d.get("envoye_le")) or datetime.now().strftime("%Y-%m-%d"),
                     "commission": max(0.0, min(60.0, com)) if com is not None else None, "reserve": _float(d.get("reserve")),
                     "fin_encan": jour(d.get("fin_encan")), "lien": txt(d.get("lien"), 300) if str(d.get("lien") or "").startswith("https://") else None,
                     "alerte_jours": int(_float(d.get("alerte_jours")) or 45)}
            else:
                return {"ok": False, "erreur": "Type d'envoi inconnu"}
            maj["envoi_json"] = json.dumps({k: v for k, v in e.items() if v not in (None, "")}, ensure_ascii=False)
        with _verrou:
            c = self._db()
            try:
                c.execute("UPDATE cartes SET " + ", ".join(f"{k}=?" for k in maj) + " WHERE id=?", (*maj.values(), cid))
                c.commit()
            finally:
                c.close()
        return {"ok": True, "carte": self.carte_lire(cid)}

    # -- 1er nov 2026 (Mathieu : une app concurrente prepare les soumissions PSA ; « soumissions groupees ») : plusieurs
    # cartes de la collection -> UNE soumission (compagnie, service, numero, dates, cout par carte). La valeur declaree
    # (assurance) de chaque carte = sa valeur connue (sinon son cout). Liste exportable a recopier dans le formulaire de
    # la compagnie ; retour de toute la soumission d'un coup (notes et certificats).
    def _soumission_envoi(self, so, cid, valeur):
        return {"type": "gradation", "soumission_id": so["id"], "compagnie": so["compagnie"], "service": so.get("service"),
                "soumission": so.get("numero"), "envoye_le": so.get("envoyee_le"), "retour_prevu": so.get("retour_prevu"),
                "cout": so.get("cout_carte"), "valeur_declaree": valeur, "suivi": so.get("suivi"),
                "etape": "preparation" if so.get("statut") == "preparation" else None}

    def soumission_creer(self, d):
        d = dict(d or {})
        ids = []
        for x in d.get("cartes") or []:
            try:
                ids.append(int(x))
            except (TypeError, ValueError):
                continue
        ids = list(dict.fromkeys(ids))[:200]
        if not ids:
            return {"ok": False, "erreur": "Choisis au moins une carte"}
        jour = lambda v: str(v)[:10] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v or "")[:10]) else None
        txt = lambda v, n: re.sub(r"\s+", " ", str(v or "")).strip()[:n] or None
        so = {"compagnie": d.get("compagnie") if d.get("compagnie") in self.COMPAGNIES else "PSA", "service": txt(d.get("service"), 30),
              "numero": txt(d.get("numero"), 30), "envoyee_le": jour(d.get("envoyee_le")) or datetime.now().strftime("%Y-%m-%d"),
              "retour_prevu": jour(d.get("retour_prevu")), "cout_carte": _float(d.get("cout_carte")),
              "statut": "preparation" if d.get("preparation") else "envoyee", "mode": txt(d.get("mode"), 20)}
        if so["statut"] == "preparation" and not d.get("envoyee_le"):
            so["envoyee_le"] = None
        decl = d.get("valeurs") or {}
        with _verrou:
            c = self._db()
            try:
                cartes = {r["id"]: dict(r) for r in c.execute("SELECT id, valeur, cout, statut, grade, envoi_json FROM cartes WHERE id IN (%s)"
                                                              % ",".join("?" * len(ids)), ids)}
                pris = [i for i in ids if i in cartes and cartes[i]["statut"] != "Vendue" and not cartes[i]["envoi_json"]]
                if not pris:
                    return {"ok": False, "erreur": "Ces cartes sont déjà envoyées ou vendues"}
                cur = c.execute("INSERT INTO soumissions (compagnie, service, numero, envoyee_le, retour_prevu, cout_carte, statut, cree_le, mode) "
                                "VALUES (?,?,?,?,?,?,?,?,?)", (so["compagnie"], so["service"], so["numero"], so["envoyee_le"], so["retour_prevu"],
                                                               so["cout_carte"], so["statut"], _maintenant(), so["mode"]))
                so["id"] = cur.lastrowid
                vals = {}
                for i in pris:
                    v = _float(decl.get(str(i))) or cartes[i]["valeur"] or cartes[i]["cout"]
                    vals[str(i)] = round(v, 2) if v else None
                    e = {k: x for k, x in self._soumission_envoi(so, i, vals[str(i)]).items() if x not in (None, "")}
                    c.execute("UPDATE cartes SET envoi_json=?, soumission_id=? WHERE id=?", (json.dumps(e, ensure_ascii=False), so["id"], i))
                c.execute("UPDATE soumissions SET valeurs=? WHERE id=?", (json.dumps(vals), so["id"]))
                c.commit()
            finally:
                c.close()
        return {"ok": True, "id": so["id"], "n": len(pris), "ignorees": len(ids) - len(pris)}

    def _reparer_soumissions(self):
        """4 nov 2026 (Mathieu : « ca dit At grading mais j'ai rien rentre ») : fermer l'assistant a la derniere etape
        envoyait la soumission. Une soumission « envoyee » sans numero ni suivi n'a jamais ete envoyee : elle redevient
        « a soumettre » (et ses cartes aussi). Le bouton « C'est envoye » exige l'un des deux depuis toujours. Seulement les
        soumissions de l'assistant (mode choisi) : le formulaire simple peut enregistrer un envoi sans numero, expres."""
        with _verrou:
            c = self._db()
            try:
                try:
                    sos = _dicts(c.execute("SELECT * FROM soumissions WHERE statut='envoyee' AND COALESCE(numero,'')='' AND COALESCE(suivi,'')='' "
                                           "AND COALESCE(mode,'')<>''"))
                except sqlite3.OperationalError:
                    return 0
                for so in sos:
                    so = dict(so, statut="preparation", envoyee_le=None)
                    c.execute("UPDATE soumissions SET statut='preparation', envoyee_le=NULL WHERE id=?", (so["id"],))
                    try:
                        vals = json.loads(so.get("valeurs") or "{}") or {}
                    except ValueError:
                        vals = {}
                    for (cid,) in c.execute("SELECT id FROM cartes WHERE soumission_id=? AND envoi_json IS NOT NULL", (so["id"],)).fetchall():
                        e = {k: v for k, v in self._soumission_envoi(so, cid, vals.get(str(cid))).items() if v not in (None, "")}
                        c.execute("UPDATE cartes SET envoi_json=? WHERE id=?", (json.dumps(e, ensure_ascii=False), cid))
                if sos:
                    c.commit()
                return len(sos)
            finally:
                c.close()

    def soumissions_liste(self):
        self._reparer_soumissions()
        with _verrou:
            c = self._db()
            try:
                sos = _dicts(c.execute("SELECT * FROM soumissions ORDER BY id DESC LIMIT 60"))
                cartes = _dicts(c.execute("SELECT id, joueur, titre, annee, marque, set_nom, numero, parallele, tirage, auto, valeur, cout, grade, cert, "
                                          "photo, soumission_id, envoi_json, etat_json FROM cartes WHERE soumission_id IS NOT NULL"))
            finally:
                c.close()
        vals = {so["id"]: (json.loads(so.get("valeurs") or "{}") or {}) for so in sos}
        par = {}
        for x in cartes:
            sid = x["soumission_id"]
            try:
                et = json.loads(x.get("etat_json") or "null") or {}
            except ValueError:
                et = {}
            par.setdefault(sid, []).append({**{k: v for k, v in x.items() if k not in ("envoi_json", "soumission_id", "etat_json")},
                                            "valeur_declaree": (vals.get(sid) or {}).get(str(x["id"])), "revenue": not x.get("envoi_json"),
                                            "etat": {"min": et.get("note_min"), "max": et.get("note_max"), "n": len(et.get("defauts") or [])} if et.get("note_min") else None,
                                            "texte": self._texte_soumission(x)})
        auj = datetime.now().strftime("%Y-%m-%d")
        out = []
        for so in sos:
            l = par.get(so["id"], [])
            if not l:
                continue
            if so["statut"] == "annulee":
                continue
            out.append({**{k: v for k, v in so.items() if k != "valeurs"}, "cartes": l, "n": len(l), "valeur_declaree": round(sum(x.get("valeur_declaree") or 0 for x in l), 2),
                        "cout_total": round((so.get("cout_carte") or 0) * len(l), 2),
                        "retard": bool(so["statut"] == "envoyee" and so.get("retour_prevu") and so["retour_prevu"] < auj)})
        return {"ok": True, "soumissions": out}

    def soumission_maj(self, sid, d):
        """Change le numero, le service, les dates ou le cout d'une soumission (et de ses cartes)."""
        d = dict(d or {})
        l = next((x for x in self.soumissions_liste()["soumissions"] if x["id"] == int(sid)), None)
        if not l:
            return {"ok": False, "erreur": "Soumission introuvable"}
        jour = lambda v: str(v)[:10] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v or "")[:10]) else None
        txt = lambda v, n: re.sub(r"\s+", " ", str(v or "")).strip()[:n] or None
        so = {"id": l["id"], "compagnie": d.get("compagnie") if d.get("compagnie") in self.COMPAGNIES else l["compagnie"],
              "service": txt(d.get("service"), 30) if "service" in d else l.get("service"),
              "numero": txt(d.get("numero"), 30) if "numero" in d else l.get("numero"),
              "envoyee_le": jour(d.get("envoyee_le")) or l.get("envoyee_le"),
              "retour_prevu": jour(d.get("retour_prevu")) if "retour_prevu" in d else l.get("retour_prevu"),
              "cout_carte": _float(d.get("cout_carte")) if "cout_carte" in d else l.get("cout_carte"),
              "suivi": txt(d.get("suivi"), 40) if "suivi" in d else l.get("suivi"),
              "mode": txt(d.get("mode"), 20) if "mode" in d else l.get("mode"), "statut": l["statut"]}
        if d.get("envoyer") and l["statut"] == "preparation":       # l'assistant : « c'est parti »
            if not so.get("numero") and not so.get("suivi"):          # 4 nov 2026 : rien d'entre -> pas envoyee
                return {"ok": False, "erreur": "Entre au moins le numéro de soumission ou de suivi"}
            so["statut"] = "envoyee"
            so["envoyee_le"] = jour(d.get("envoyee_le")) or datetime.now().strftime("%Y-%m-%d")
        vals = {str(x["id"]): x.get("valeur_declaree") for x in l["cartes"]}
        for k, v in (d.get("valeurs") or {}).items():
            if str(k) in vals:
                vals[str(k)] = _float(v)
        with _verrou:
            c = self._db()
            try:
                c.execute("UPDATE soumissions SET compagnie=?, service=?, numero=?, envoyee_le=?, retour_prevu=?, cout_carte=?, suivi=?, mode=?, "
                          "statut=?, valeurs=? WHERE id=?",
                          (so["compagnie"], so["service"], so["numero"], so["envoyee_le"], so["retour_prevu"], so["cout_carte"], so["suivi"],
                           so["mode"], so["statut"], json.dumps(vals), so["id"]))
                for x in l["cartes"]:
                    if x.get("revenue"):
                        continue
                    e = {k: v for k, v in self._soumission_envoi(so, x["id"], vals.get(str(x["id"]))).items() if v not in (None, "")}
                    c.execute("UPDATE cartes SET envoi_json=? WHERE id=? AND envoi_json IS NOT NULL", (json.dumps(e, ensure_ascii=False), x["id"]))
                c.commit()
            finally:
                c.close()
        return {"ok": True}

    def soumission_annuler(self, sid):
        """Une soumission en preparation (rien d'envoye) : les cartes redeviennent libres. La soumission reste, marquee annulee."""
        l = next((x for x in self.soumissions_liste()["soumissions"] if x["id"] == int(sid)), None)
        if not l or l["statut"] != "preparation":
            return {"ok": False, "erreur": "Seule une soumission pas encore envoyée peut être annulée"}
        with _verrou:
            c = self._db()
            try:
                c.execute("UPDATE cartes SET envoi_json=NULL, soumission_id=NULL WHERE soumission_id=?", (int(sid),))
                c.execute("UPDATE soumissions SET statut='annulee' WHERE id=?", (int(sid),))
                c.commit()
            finally:
                c.close()
        return {"ok": True}

    @staticmethod
    def _texte_soumission(x):
        """La carte telle qu'on la cherche dans le formulaire de la compagnie : annee, marque, set, numero, joueur, variante."""
        t = " ".join(str(v) for v in (x.get("annee"), x.get("marque"), x.get("set_nom"), ("#" + str(x["numero"])) if x.get("numero") else None,
                                       x.get("joueur"), x.get("parallele"), ("/" + str(x["tirage"])) if x.get("tirage") else None,
                                       "Auto" if x.get("auto") else None) if v)
        return re.sub(r"\s+", " ", t).strip() or (x.get("titre") or "")

    def valeur_gradee(self, cid, note=None, compagnie="PSA"):
        """1er nov 2026 : PSA demande la valeur de la carte APRES gradation (« max insured value »). Les ventes reelles de la
        meme carte gradee a la note visee (l'etat estime, sinon 9). -> {valeur, n, note} ; valeur None si pas assez de ventes."""
        carte = self.carte_lire(cid)
        if not carte:
            return {"ok": False, "erreur": "Carte introuvable"}
        try:
            et = json.loads(carte.get("etat_json") or "null") or {}
        except ValueError:
            et = {}
        n = _float(note) or et.get("note_max") or 9
        n = 10 if n >= 9.75 else int(n) if float(n).is_integer() else n
        cie = compagnie if compagnie in ("PSA", "BGS", "SGC", "CGC", "TAG") else "PSA"
        import suivi_valeur
        t = suivi_valeur._titre(carte)
        if len(t) < 6:
            return {"ok": True, "valeur": None, "n": 0, "note": n}
        try:
            r = vendues.memes(f"{t} {cie} {n}", requete=False, n=24)
        except Exception as e:
            return {"ok": False, "erreur": str(e)}
        vs = [v for v in r.get("ventes") or [] if v.get("prix")]
        val = r.get("mediane")                   # 3 nov 2026 (revue) : seulement une valeur SURE (jamais la mediane d'une vente)
        return {"ok": True, "valeur": val, "n": len(vs), "note": n, "compagnie": cie, "sure": bool(r.get("mediane"))}

    def gradation_rentabilite(self, cid, compagnie="PSA", port=None):
        """3 nov 2026 (Mathieu : « on peut juste faire ca pour assister l'utilisateur pour grader avec PSA ? C'est pas
        assez ») : est-ce que ca vaut la peine de grader CETTE carte ? (gradation.py). Les ventes gradees de 2 a 4 notes,
        lues en parallele."""
        import gradation
        from concurrent.futures import ThreadPoolExecutor
        carte = self.carte_lire(cid)
        if not carte:
            return {"ok": False, "erreur": "Carte introuvable"}
        try:
            et = json.loads(carte.get("etat_json") or "null") or {}
        except ValueError:
            et = {}
        bas, haut = et.get("note_min"), et.get("note_max")
        if haut is None:
            return {"ok": True, "verdict": "examiner", "valeur_raw": carte.get("valeur")}
        notes = sorted(gradation.probas(bas, haut))
        with ThreadPoolExecutor(max_workers=4) as ex:
            # 3 nov 2026 (revue) : chaque fil garde le compte de la requete (sinon : la base du serveur, multi-comptes)
            import contextvars
            ctxs = {g: contextvars.copy_context() for g in notes}          # copies faites ICI (fil de la requete)
            res = dict(zip(notes, ex.map(lambda g: ctxs[g].run(self.valeur_gradee, cid, g, compagnie), notes)))
        vals = {g: {"valeur": r.get("valeur"), "n": r.get("n", 0)} for g, r in res.items() if r and r.get("ok")}
        rg = self.reglages_lire()
        taux = ebay_compte._taux_vers_cad("USD") or 1.38
        cie = "TAG" if str(compagnie or "").upper() == "TAG" else "PSA"
        out = gradation.calculer(_float(carte.get("valeur")), vals, bas, haut, taux, (rg["frais_ebay_pct"] or 0) / 100,
                                 rg["frais_ebay_fixe"] or 0, 1, _float(port), compagnie=cie, taxes_pct=_float(rg.get("taxes_pct")) or 0)
        out.update(valeur_raw=_float(carte.get("valeur")), bas=bas, haut=haut, compagnie=cie, ancienne=bool(et.get("ancienne") or not et.get("bareme")))
        return out

    def gradation_comparer(self, cid):
        """3 nov 2026 (Mathieu : « TAG aussi ; l'utilisateur choisit au debut ; un moyen leger de l'informer sur la meilleure
        decision ») : PSA et TAG cote a cote pour CETTE carte : gain attendu, cout, delai, et combien de ventes gradees
        appuient le calcul. Le meilleur choix : le plus gros gain attendu, a condition d'avoir assez de ventes."""
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as ex:
            import contextvars
            ctx = [contextvars.copy_context(), contextvars.copy_context()]
            r = dict(zip(("PSA", "TAG"), ex.map(lambda i_c: ctx[i_c[0]].run(self.gradation_rentabilite, cid, i_c[1]), enumerate(("PSA", "TAG")))))
        out = {}
        for c, x in r.items():
            if not x or not x.get("ok"):
                out[c] = {"ok": False}
                continue
            sv = x.get("service") or {}
            out[c] = {"ok": True, "verdict": x.get("verdict"), "gain": x.get("gain"), "cout": x.get("cout"), "service": sv.get("nom"),
                      "jours": sv.get("jours"), "valeur_esperee": x.get("valeur_esperee"), "ventes": sum(l.get("n") or 0 for l in x.get("lignes") or []),
                      "retour_prevu": x.get("retour_prevu")}
        ok = {c: v for c, v in out.items() if v.get("ok") and v.get("gain") is not None and v.get("verdict") not in ("pas_assez", "examiner")}
        meilleur = max(ok, key=lambda c: ok[c]["gain"]) if ok else None
        raison = None
        if meilleur and len(ok) == 2:
            autre = "TAG" if meilleur == "PSA" else "PSA"
            d = ok[meilleur]["gain"] - ok[autre]["gain"]
            raison = "gain" if d >= 15 else "egal"
            if raison == "egal":                       # a gain egal : la revente la plus sure (plus de ventes) ou le plus rapide
                meilleur = max(ok, key=lambda c: (ok[c]["ventes"], -((ok[c]["jours"] or [999])[0])))
                raison = "ventes"
        elif meilleur:
            raison = "seul"                            # l'autre n'a pas assez de ventes pour juger : revente moins sure
        return {"ok": True, "examiner": all(v.get("verdict") == "examiner" for v in out.values() if v.get("ok")), "compagnies": out,
                "meilleur": meilleur, "raison": raison, "valeur_raw": _float((self.carte_lire(cid) or {}).get("valeur"))}

    def soumission_retour(self, sid, notes=None):
        """Toute la soumission revient : chaque carte recoit sa note et son certificat (si donnes) ; le cout de gradation
        s'ajoute a son cout. notes = {id_carte: {grade, cert}}."""
        notes = notes or {}
        l = next((x for x in self.soumissions_liste()["soumissions"] if x["id"] == int(sid)), None)
        if not l:
            return {"ok": False, "erreur": "Soumission introuvable"}
        n = 0
        for x in l["cartes"]:
            if x.get("revenue"):
                continue
            r = notes.get(str(x["id"])) or {}
            if self.carte_envoi(x["id"], {"retour": {"grade": r.get("grade"), "cert": r.get("cert"), "sous_notes": r.get("sous_notes"),
                                                     "lien": r.get("lien")}}).get("ok"):
                n += 1
        with _verrou:
            c = self._db()
            try:
                c.execute("UPDATE soumissions SET statut='revenue', revenue_le=? WHERE id=?", (_maintenant(), int(sid)))
                c.commit()
            finally:
                c.close()
        return {"ok": True, "n": n}

    def soumission_csv(self, sid):
        """La liste a recopier dans le formulaire de la compagnie (CSV)."""
        import csv
        import io
        l = next((x for x in self.soumissions_liste()["soumissions"] if x["id"] == int(sid)), None)
        if not l:
            return {"ok": False, "erreur": "Soumission introuvable"}
        f = io.StringIO()
        w = csv.writer(f)
        w.writerow(["#", "Year", "Brand", "Set", "Card #", "Player", "Variety / Parallel", "Serial", "Declared value (CAD)"])
        for i, x in enumerate(l["cartes"], 1):
            w.writerow([i, x.get("annee") or "", x.get("marque") or "", x.get("set_nom") or "", x.get("numero") or "", x.get("joueur") or x.get("titre") or "",
                        x.get("parallele") or "", ("/" + str(x["tirage"])) if x.get("tirage") else "", x.get("valeur_declaree") or ""])
        nom = f"soumission-{l['compagnie']}-{l.get('numero') or l['id']}.csv"
        return {"ok": True, "csv": f.getvalue(), "nom": re.sub(r"[^A-Za-z0-9._-]+", "-", nom)}

    def envois_en_cours(self):
        """Les cartes au gradage ou en consignation, avec ce qui est en retard. -> {gradation: [...], encan: [...]}"""
        with _verrou:
            c = self._db()
            try:
                l = _dicts(c.execute("SELECT id, joueur, titre, valeur, envoi_json FROM cartes WHERE envoi_json IS NOT NULL AND statut != 'Vendue'"))
            finally:
                c.close()
        auj = datetime.now().strftime("%Y-%m-%d")
        out = {"gradation": [], "encan": []}
        for x in l:
            try:
                e = json.loads(x.pop("envoi_json") or "null") or {}
            except ValueError:
                continue
            if e.get("type") not in out:
                continue
            jours = (datetime.now() - datetime.fromisoformat(e.get("envoye_le") or auj)).days
            if e["type"] == "gradation":
                retard = bool(not e.get("etape") and e.get("retour_prevu") and e["retour_prevu"] < auj)
            else:
                retard = bool((e.get("fin_encan") and e["fin_encan"] < auj) or (not e.get("fin_encan") and jours > int(e.get("alerte_jours") or 45)))
            out[e["type"]].append({**x, **e, "jours": jours, "retard": retard})
        return {"ok": True, **out}

    # -- 10 nov 2026 (Mathieu : « plus facile que sur eBay ») : expedier et repondre aux offres depuis l'app -----------------
    _VENDEUR_GARDE = {}

    def _vendeur_compte(self, force=False, cache_seul=False):
        """{a_expedier, offres} gardes 10 min par compte (l'accueil s'ouvre souvent ; eBay n'est relu qu'aux 10 min).
        cache_seul (l'accueil) : jamais d'attente ; ce qu'on a, et la lecture d'eBay se fait a cote."""
        import comptes
        import vendeur_outils
        k = comptes.courant() or "local"
        g = self._VENDEUR_GARDE.get(k)
        if g and not force and time.time() - g[0] < 600:
            return g[1]
        if cache_seul:
            import contextvars
            import threading as _th
            if not (g and g[0] < 0):              # une lecture deja en cours (marque negative)
                self._VENDEUR_GARDE[k] = (-1.0, (g or (0, {}))[1])
                ctx = contextvars.copy_context()
                _th.Thread(target=lambda: ctx.run(self._vendeur_compte, True), daemon=True).start()
            return (g or (0, {}))[1]
        d = {"a_expedier": [], "offres": [], "erreur": None}
        if ebay_compte.statut().get("connecte"):
            try:
                d["a_expedier"] = vendeur_outils.a_expedier()
            except Exception as e:
                d["erreur"] = str(e)[:160]
            try:
                d["offres"] = vendeur_outils.offres_recues()
            except Exception as e:
                d["erreur"] = d["erreur"] or str(e)[:160]
        if len(self._VENDEUR_GARDE) > 2000:
            self._VENDEUR_GARDE.clear()
        self._VENDEUR_GARDE[k] = (time.time(), d)
        return d

    def vendeur_a_traiter(self, force=False):
        """Les commandes a expedier et les offres recues (Best Offers) du vendeur."""
        if not ebay_compte.statut().get("connecte"):
            return {"ok": False, "erreur": "Connecte ton compte eBay (Profil)", "ebay": False}
        d = self._vendeur_compte(force=bool(force))
        return {"ok": True, **d}

    def vendeur_expedier(self, commande, transporteur=None, suivi=None):
        import vendeur_outils
        try:
            r = vendeur_outils.marquer_expedie(commande, transporteur, suivi)
        except (ValueError, RuntimeError, OSError) as e:
            return {"ok": False, "erreur": str(e)[:200]}
        self._VENDEUR_GARDE.pop(__import__("comptes").courant() or "local", None)
        return r

    def vendeur_repondre_offre(self, item, offre, action, contre=None, devise=None, message=None):
        import vendeur_outils
        try:
            r = vendeur_outils.repondre_offre(item, offre, action, contre, message, devise or "CAD")
        except (ValueError, RuntimeError, OSError) as e:
            return {"ok": False, "erreur": str(e)[:200]}
        self._VENDEUR_GARDE.pop(__import__("comptes").courant() or "local", None)
        return r

    def _actions_envois(self):
        """Pour « A faire » : les envois en retard (gradation passee la date prevue ; encan termine ou trop long)."""
        out = []
        try:                                       # 10 nov 2026 : commandes a expedier et offres recues (eBay), en premier
            v = self._vendeur_compte(cache_seul=True) or {}
            if v.get("a_expedier"):
                n = len(v["a_expedier"])
                out.append({"cle": "a_expedier", "n": n, "titre": "À expédier", "montant": None,
                            "texte": "commande payée : expédie et ajoute le suivi en un tap", "lien": "#traiter", "ton": "or", "rang": 5})
            if v.get("offres"):
                out.append({"cle": "offres_recues", "n": len(v["offres"]), "titre": "Offres reçues", "montant": None,
                            "texte": "accepte, contre-offre ou refuse", "lien": "#traiter", "ton": "acc", "rang": 6})
        except Exception as e:
            print("A faire (eBay) : " + repr(e), flush=True)
        try:
            e = self.envois_en_cours()
        except Exception:
            return out
        g = [x for x in e["gradation"] if x["retard"]]
        if g:
            out.append({"cle": "gradation", "n": len(g), "titre": "Gradation en retard", "montant": None,
                        "texte": "date de retour passée : vérifie la soumission", "lien": "#inventaire/collection", "ton": "or", "rang": 30})
        p = {x.get("soumission_id") for x in e["gradation"] if x.get("etape") == "preparation"}
        if p:
            out.append({"cle": "a_soumettre", "n": len(p), "titre": "Soumission à finir", "montant": None,
                        "texte": "l’assistant t’attend : valeurs, emballage, envoi", "lien": "#inventaire/collection", "ton": "acc", "rang": 20})
        a = [x for x in e["encan"] if x["retard"]]
        if a:
            out.append({"cle": "encan", "n": len(a), "titre": "Encan à suivre", "montant": None,
                        "texte": "terminé ou trop long : vérifie la vente et le paiement", "lien": "#inventaire/collection", "ton": "or", "rang": 30})
        return out

    def carte_supprimer(self, cid):
        import photos_cartes
        refs = []
        for k in ("photos", "photos_orig"):
            try:
                x = json.loads((self.carte_lire(cid) or {}).get(k) or "[]")
            except ValueError:
                x = []
            refs += [r for r in (x if isinstance(x, list) else []) if r not in refs]
        try:                                       # 3 nov 2026 : les photos de l'examen aussi (rasantes, relief, gros plans, gabarits)
            e = json.loads((self.carte_lire(cid) or {}).get("etat_json") or "null") or {}
            refs += [r for r in (e.get("photos") or []) + [e.get("rasante"), e.get("rasante2"), e.get("relief_img")]
                     + [g.get("ref") for g in e.get("gros_plans") or []] + [v.get("img") for v in (e.get("centrage_vue") or {}).values() if isinstance(v, dict)]
                     if r and str(r).startswith("/mes-photos/") and r not in refs]
        except (ValueError, AttributeError):
            pass
        photos_cartes.supprimer(refs)
        with _verrou:
            c = self._db()
            try:
                c.execute("DELETE FROM cartes WHERE id=?", (cid,))
                # 20 nov 2026 : l'achat eBay d'une carte supprimee ne revient pas dans l'inventaire (-1 : retire par la personne ; un
                # numero de carte garde pouvait etre reutilise par la carte suivante et la relier par erreur)
                try:
                    c.execute("UPDATE achats_ebay SET carte_id=-1 WHERE carte_id=?", (cid,))
                except sqlite3.OperationalError:
                    pass
                c.commit()
            finally:
                c.close()
        return {"ok": True}

    def cartes_retirer(self, ids, ebay=True):
        """8 nov 2026 (Mathieu : « les cartes a retirer de mon inventaire devraient aussi se supprimer dans eBay, et je peux
        les selectionner dans l'app ») : retire une ou plusieurs cartes ; celles en vente sur eBay voient leur annonce
        terminee d'abord. Si eBay refuse, la carte RESTE (on ne perd pas la trace d'une annonce encore active).
        -> {ok, retirees, terminees, erreurs: [{id, titre, erreur}]}"""
        out = {"ok": True, "retirees": 0, "terminees": 0, "erreurs": []}
        for cid in list(dict.fromkeys(int(i) for i in (ids or []) if str(i).strip().lstrip("-").isdigit()))[:200]:
            c = self.carte_lire(cid)
            if not c:
                continue
            if ebay and c.get("item_number") and c.get("statut") == "Listée":
                r = self._ecrire_ebay("terminer", c["item_number"])
                if not r.get("ok"):
                    out["erreurs"].append({"id": cid, "titre": c.get("titre"), "erreur": r.get("erreur") or "eBay a refusé"})
                    continue
                out["terminees"] += 1
            self.carte_supprimer(cid)
            out["retirees"] += 1
        out["ok"] = not out["erreurs"] or out["retirees"] > 0
        return out

    def consig_fichier(self, lignes, maison=None, fmt="xlsx", photos=True, langue=None):
        """21 nov 2026 (Mathieu : « sur le cell, je suis incapable de creer le fichier Excel ou PDF ») : la liste de consignation
        fabriquee par le serveur (un vrai .xlsx, ou la page a imprimer), gardee 20 min derriere un lien impossible a deviner :
        l'app iPhone l'ouvre dans Safari (enregistrer, partager, imprimer). -> {ok, url, nom}"""
        import exports_temp
        en = (langue or self.reglages_lire().get("langue")) == "en"
        jour = date.today().isoformat()
        m = re.sub(r"[^\w]+", "-", str(maison or "")).strip("-").lower()[:40] or "liste"
        if not [x for x in (lignes or []) if isinstance(x, dict)]:
            return {"ok": False, "erreur": "Aucune carte"}
        try:
            if fmt == "html":
                nom, typ, octets = f"consignation-{m}-{jour}.html", "text/html; charset=utf-8", exports_temp.consig_html(lignes, maison, jour, bool(photos), en)
            else:
                nom = f"consignation-{m}-{jour}.xlsx"
                typ, octets = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", exports_temp.consig_xlsx(lignes, maison, jour, en)
        except Exception as e:
            print("Consignation (fichier) : " + repr(e)[:200], flush=True)
            return {"ok": False, "erreur": "Fichier impossible à créer"}
        return {"ok": True, "url": f"/x/{exports_temp.garder(nom, typ, octets)}/{nom}", "nom": nom}

    def break_fichier(self, lignes, produit=None, mode=None, resume=None, langue=None):
        """21 nov 2026 (Mathieu : « extraire un fichier Excel avec les prix pour les personnes qui runnent un break ») : les
        prix des places qu'il vient de calculer (ses propres chiffres : son cout, sa marge), en .xlsx. -> {ok, url, nom}"""
        import exports_temp
        en = (langue or self.reglages_lire().get("langue")) == "en"
        if not [x for x in (lignes or []) if isinstance(x, dict)]:
            return {"ok": False, "erreur": "Aucune place"}
        m = re.sub(r"[^\w]+", "-", str(produit or "")).strip("-").lower()[:50] or "break"
        try:
            nom = f"break-{m}-{date.today().isoformat()}.xlsx"
            octets = exports_temp.break_xlsx(lignes, produit, mode, resume, en)
        except Exception as e:
            print("Break (fichier) : " + repr(e)[:200], flush=True)
            return {"ok": False, "erreur": "Fichier impossible à créer"}
        return {"ok": True, "url": f"/x/{exports_temp.garder(nom, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', octets)}/{nom}", "nom": nom}

    def consig_retirer_ebay(self, ids):
        """21 nov 2026 (Mathieu : « les cartes affichees sur eBay doivent etre retirees d'eBay si on les envoie en consignation » ;
        l'app demande d'abord « es-tu sur ? ») : termine l'annonce eBay de chaque carte encore en vente et la remet « En stock »
        (la carte RESTE dans l'inventaire). Si eBay refuse une annonce, sa carte ne change pas. -> {ok, terminees, erreurs}"""
        out = {"ok": True, "terminees": 0, "erreurs": []}
        for cid in list(dict.fromkeys(int(i) for i in (ids or []) if str(i).strip().lstrip("-").isdigit()))[:200]:
            c = self.carte_lire(cid)
            if not c or not c.get("item_number") or c.get("statut") != "Listée":
                continue
            r = self._ecrire_ebay("terminer", c["item_number"])
            if not r.get("ok"):
                out["erreurs"].append({"id": cid, "titre": c.get("titre"), "erreur": r.get("erreur") or "eBay a refusé"})
                continue
            with _verrou:
                cx = self._db()
                try:
                    cx.execute("UPDATE cartes SET statut='En stock' WHERE id=? AND statut='Listée'", (cid,))
                    cx.commit()
                finally:
                    cx.close()
            out["terminees"] += 1
        out["ok"] = not out["erreurs"] or out["terminees"] > 0
        return out

    def carte_vendre(self, cid, d):
        """d : {canal: 'eBay'|'Magasin'|'Break'|'Autre', prix, port_paye, port_charge, frais (optionnel), date, client_id}"""
        d = d or {}
        r = self.reglages_lire()
        with _verrou:
            c = self._db()
            try:
                carte = c.execute("SELECT * FROM cartes WHERE id=?", (cid,)).fetchone()
                if not carte:
                    return {"ok": False, "erreur": "Carte introuvable"}
                prix = _float(d.get("prix")) or 0
                canal = d.get("canal") or "eBay"
                if canal == "eBay":
                    pv = calcul.profit_vente(prix, carte["cout"] or 0, _float(d.get("port_paye")) or 0, _float(d.get("port_charge")) or 0,
                                             r["frais_ebay_pct"] / 100, r["frais_ebay_fixe"])
                else:
                    frais = _float(d.get("frais")) or 0
                    net = prix - frais - (_float(d.get("port_paye")) or 0)
                    pv = {"frais": frais, "net": net, "profit": round(net - (carte["cout"] or 0), 2)}
                if carte["consignataire_id"]:
                    # carte en consignation : le profit de la boutique est sa commission
                    pv["profit"] = round(pv["net"] * self._pct_boutique(c, carte["consignataire_id"], r), 2)
                c.execute("UPDATE cartes SET statut='Vendue', canal=?, prix_vendu=?, frais=?, port_paye=?, port_charge=?, profit=?, "
                          "vendu_le=?, client_id=? WHERE id=?",
                          (canal, prix, pv["frais"], _float(d.get("port_paye")) or 0, _float(d.get("port_charge")) or 0, pv["profit"],
                           d.get("date") or _maintenant(), d.get("client_id"), cid))
                c.commit()
            finally:
                c.close()
        return {"ok": True, **pv}

    def importer_annonces_ebay(self, texte):
        """Rapport « All active listings » : cree ou met a jour les cartes « Listée »."""
        try:
            annonces = ebay_csv.lire_annonces(texte)
        except ValueError as e:
            return {"ok": False, "erreur": str(e)}
        return self._maj_annonces(annonces)

    def _maj_annonces(self, annonces):
        crees = maj = 0
        defaut_sport = self.reglages_lire().get("sport") or sports.DEFAUT
        with _verrou:
            c = self._db()
            try:
                vu = _maintenant()
                for a in annonces:
                    ex = c.execute("SELECT id FROM cartes WHERE item_number=?", (a["item_number"],)).fetchone()
                    if ex:
                        c.execute("UPDATE cartes SET prix_demande=?, statut=CASE WHEN statut='Vendue' THEN statut ELSE 'Listée' END, "
                                  "emplacement='eBay', debut=COALESCE(?, debut), watchers=COALESCE(?, watchers), "
                                  "categorie_ebay=COALESCE(?, categorie_ebay), photo=CASE WHEN photo_ebay_le IS NOT NULL AND COALESCE(photo,'')<>'' THEN photo ELSE COALESCE(?, photo) END, "
                                  "vu_actif_le=? WHERE id=?",
                                  (a["prix"], a.get("debut") or None, a.get("watchers"), a.get("categorie") or None,
                                   a.get("photo") or None, vu, ex["id"]))
                        maj += 1
                    else:
                        c.execute("INSERT INTO cartes (titre, prix_demande, item_number, sku, statut, emplacement, source, cree_le, "
                                  "debut, watchers, categorie_ebay, photo, vu_actif_le, sport) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                  (a["titre"], a["prix"], a["item_number"], a["sku"], "Listée", "eBay", "import eBay", _maintenant(),
                                   a.get("debut") or None, a.get("watchers"), a.get("categorie") or None, a.get("photo") or None, vu,
                                   sports.detecter(a["titre"], defaut=defaut_sport)))
                        crees += 1
                c.commit()
            finally:
                c.close()
        return {"ok": True, "crees": crees, "maj": maj, "lues": len(annonces), "vu": vu}

    def _annonces_terminees(self, vu, n_lues):
        """4 nov 2026 (revue) : une annonce terminee sans vente (plus dans les annonces actives d'eBay) restait « Listée »
        pour toujours. Apres une synchro complete : vue avant, plus vue maintenant, pas vendue -> de retour En stock.
        Prudent : rien en sandbox, rien si eBay n'a rendu aucune annonce (panne), ni s'il en manquerait plus que d'actives."""
        if not vu or ebay_compte.environnement() != "production":     # sandbox / donnees de test : jamais
            return 0
        with _verrou:
            c = self._db()
            try:
                # absente depuis plus de 24 h seulement : une vente met du temps a arriver dans les commandes d'eBay
                lim = (datetime.fromisoformat(str(vu)[:19]) - timedelta(hours=24)).isoformat(timespec="seconds")
                l = [r[0] for r in c.execute("SELECT id FROM cartes WHERE statut='Listée' AND item_number IS NOT NULL "
                                             "AND vu_actif_le IS NOT NULL AND vu_actif_le < ?", (lim,))]
                if not l or not n_lues or len(l) > max(2, n_lues):
                    return 0
                # le numero d'annonce reste (une vente en retard la retrouve) ; « Mettre en vente » accepte une carte En stock
                c.executemany("UPDATE cartes SET statut='En stock', emplacement='Réserve' WHERE id=? AND statut='Listée'", [(i,) for i in l])
                c.commit()
                return len(l)
            finally:
                c.close()

    def _maj_trafic(self, item_ids):
        """31 oct 2026 (Mathieu : « le nombre de vues et de likes de l'annonce : les plus populaires, et celles a liquider »).
        Les vues des 30 derniers jours (API Analytics d'eBay). Rien si le compte n'a pas donne l'acces : on garde les suivis."""
        t = ebay_compte.trafic(item_ids, 30)
        if not t:
            return 0
        with _verrou:
            c = self._db()
            try:
                le = _maintenant()
                for i, d in t.items():
                    c.execute("UPDATE cartes SET vues=?, impressions=?, trafic_le=? WHERE item_number=?",
                              (d.get("vues"), d.get("impressions"), le, str(i)))
                c.commit()
            finally:
                c.close()
        return len(t)

    def importer_ventes_ebay(self, texte):
        """Rapport « Orders » : marque les cartes vendues (par numero d'item),
        sans jamais compter deux fois la meme transaction."""
        try:
            ventes = ebay_csv.lire_ventes(texte)
        except ValueError as e:
            return {"ok": False, "erreur": str(e)}
        return self._maj_ventes(ventes)

    @staticmethod
    def _pct_boutique(c, cons_id, r):
        """La part de la boutique sur une carte en consignation (0..1) : celle du consignataire, sinon celle des reglages."""
        cons = c.execute("SELECT pct_boutique FROM consignataires WHERE id=?", (cons_id,)).fetchone()
        p = cons["pct_boutique"] if cons and cons["pct_boutique"] is not None else r.get("pct_consignation")
        return (_float(p) or 0) / 100

    def frais_calibrer(self):
        """9 nov 2026 (Mathieu : « toujours etre a jour sur les tarifs eBay, a tous les jours ») : le % des frais eBay de ce
        compte suit ce qu'eBay lui a VRAIMENT facture (frais de chaque commande, 120 derniers jours, 5 ventes au moins) :
        (frais - frais par commande) / (prix + port). Un % change a la main (Reglages) n'est plus touche (frais_auto)."""
        r = self.reglages_lire()
        lim = (datetime.now() - timedelta(days=120)).strftime("%Y-%m-%d")
        with _verrou:
            c = self._db()
            try:
                lignes = c.execute("SELECT base, frais FROM frais_observes WHERE le >= ? AND base > 0", (lim,)).fetchall()
            finally:
                c.close()
        fixe = float(r.get("frais_ebay_fixe") or 0.40)
        pcts = [(f - (fixe if b > 10 else 0.30)) / b for b, f in lignes if b <= 7500 and f is not None]
        pcts = [p for p in pcts if 0.03 <= p <= 0.30]
        if len(pcts) < 5:
            return {"ok": True, "n": len(pcts), "change": False}
        import statistics as _st
        pct = round(_st.median(pcts) * 100, 2)
        if not 5 <= pct <= 25:
            return {"ok": True, "n": len(pcts), "change": False, "suggere": pct}
        if not r.get("frais_auto", True):
            return {"ok": True, "n": len(pcts), "change": False, "suggere": pct, "manuel": True}
        if abs(pct - float(r.get("frais_ebay_pct") or 0)) < 0.1:
            return {"ok": True, "n": len(pcts), "change": False, "pct": pct}
        self.reglages_sauver({"frais_ebay_pct": pct, "frais_auto": True})
        return {"ok": True, "n": len(pcts), "change": True, "avant": r.get("frais_ebay_pct"), "pct": pct}

    def _defaire_ventes(self, annulees):
        """Une vente eBay annulee (acheteur qui n'a pas paye...) deja comptee : la carte redevient En stock (ou disparait si
        elle n'existait que par cette vente)."""
        n = 0
        with _verrou:
            c = self._db()
            try:
                for v in annulees or []:
                    if not v.get("item_number"):
                        continue
                    k = c.execute("SELECT id, source, vendu_le FROM cartes WHERE item_number=? AND statut='Vendue' AND canal='eBay' "
                                  "ORDER BY vendu_le DESC LIMIT 1", (v["item_number"],)).fetchone()
                    if not k:
                        continue
                    try:
                        ecart = abs((datetime.fromisoformat(str(k["vendu_le"] or "2000-01-01")[:10]) - datetime.fromisoformat(str(v.get("date") or _maintenant())[:10])).days)
                    except ValueError:
                        ecart = 0
                    if ecart > 7:
                        continue
                    if (k["source"] or "") == "import eBay":
                        c.execute("UPDATE cartes SET statut='Annulée' WHERE id=?", (k["id"],))
                    else:
                        c.execute("UPDATE cartes SET statut='En stock', prix_vendu=NULL, frais=NULL, profit=NULL, port_charge=NULL, vendu_le=NULL "
                                  "WHERE id=?", (k["id"],))
                    n += 1
                c.commit()
            finally:
                c.close()
        if n:
            print(f"[synchro] {n} ventes annulees defaites", flush=True)
        return n

    def _maj_ventes(self, ventes):
        r = self.reglages_lire()
        nouvelles = deja = sans_fiche = 0
        with _verrou:
            c = self._db()
            try:
                for v in ventes:
                    if v.get("frais_reels") is not None and (v.get("prix") or 0) > 0 and not v.get("annulee"):
                        # 9 nov 2026 : les frais REELS d'eBay de chaque commande (pour suivre ses tarifs : frais_calibrer)
                        c.execute("INSERT OR IGNORE INTO frais_observes VALUES (?,?,?,?)", (v["transaction_id"], (v.get("date") or _maintenant())[:10],
                                  round((v["prix"] or 0) + (v.get("port_charge") or 0), 2), v["frais_reels"]))
                    if c.execute("SELECT 1 FROM ventes_ebay_vues WHERE transaction_id=?", (v["transaction_id"],)).fetchone():
                        deja += 1
                        continue
                    carte = c.execute("SELECT * FROM cartes WHERE item_number=? AND statut!='Vendue' ORDER BY id LIMIT 1",
                                      (v["item_number"],)).fetchone()
                    # 22 oct 2026 - meme vente deja recue par l'autre source (Trading / commandes) : pas de doublon ;
                    # si celle-ci porte les frais reels, ils remplacent l'estimation.
                    if not carte and v["item_number"]:
                        dv = c.execute("SELECT * FROM cartes WHERE item_number=? AND statut='Vendue' AND canal='eBay' "
                                       "ORDER BY vendu_le DESC LIMIT 1", (v["item_number"],)).fetchone()
                        if dv and abs((datetime.fromisoformat((dv["vendu_le"] or "2000-01-01")[:10])
                                       - datetime.fromisoformat((v["date"] or _maintenant())[:10])).days) <= 7:
                            if v.get("frais_reels") is not None:
                                net = round((v["prix"] or 0) + (v["port_charge"] or 0) - v["frais_reels"], 2)
                                pr = round(net * self._pct_boutique(c, dv["consignataire_id"], r), 2) if dv["consignataire_id"] \
                                    else round(net - (dv["cout"] or 0), 2)
                                c.execute("UPDATE cartes SET frais=?, profit=? WHERE id=?", (v["frais_reels"], pr, dv["id"]))
                            c.execute("INSERT INTO ventes_ebay_vues VALUES (?)", (v["transaction_id"],))
                            deja += 1
                            continue
                    pv = calcul.profit_vente(v["prix"] or 0, (carte["cout"] if carte else 0) or 0, 0, v["port_charge"] or 0,
                                             r["frais_ebay_pct"] / 100, r["frais_ebay_fixe"])
                    if v.get("frais_reels") is not None:          # frais exacts d'eBay (API)
                        net = round((v["prix"] or 0) + (v["port_charge"] or 0) - v["frais_reels"], 2)
                        pv = {"frais": v["frais_reels"], "net": net, "profit": round(net - ((carte["cout"] if carte else 0) or 0), 2)}
                    if carte and carte["consignataire_id"]:      # 4 nov 2026 (revue) : synchro eBay / CSV aussi : la commission
                        pv["profit"] = round(pv["net"] * self._pct_boutique(c, carte["consignataire_id"], r), 2)
                    if carte:
                        c.execute("UPDATE cartes SET statut='Vendue', canal='eBay', prix_vendu=?, port_charge=?, frais=?, profit=?, "
                                  "vendu_le=? WHERE id=?", (v["prix"], v["port_charge"] or 0, pv["frais"], pv["profit"],
                                                           v["date"] or _maintenant(), carte["id"]))
                    else:
                        sans_fiche += 1
                        c.execute("INSERT INTO cartes (titre, item_number, statut, emplacement, canal, prix_vendu, port_charge, frais, "
                                  "profit, vendu_le, source, cree_le) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                                  (v["titre"], v["item_number"], "Vendue", "eBay", "eBay", v["prix"], v["port_charge"] or 0,
                                   pv["frais"], pv["profit"], v["date"] or _maintenant(), "import eBay", _maintenant()))
                    c.execute("INSERT INTO ventes_ebay_vues VALUES (?)", (v["transaction_id"],))
                    nouvelles += 1
                self._port_auto_appliquer(c, r)                  # 24 nov 2026 : l'envoi automatique des petites ventes, si le compte l'a regle
                c.commit()
            finally:
                c.close()
        return {"ok": True, "nouvelles": nouvelles, "deja": deja, "sans_fiche": sans_fiche}

    def exporter_brouillons(self, ids):
        ids = [int(i) for i in (ids or [])]
        if not ids:
            return {"ok": False, "erreur": "Choisis des cartes"}
        with _verrou:
            c = self._db()
            try:
                cartes = _dicts(c.execute(f"SELECT * FROM cartes WHERE id IN ({','.join('?' * len(ids))})", ids))
            finally:
                c.close()
        return {"ok": True, "csv": ebay_csv.fichier_brouillons(cartes, self.reglages_lire().get("description_ebay") or ""),
                "nom": f"brouillons_ebay_{datetime.now():%Y%m%d_%H%M}.csv", "nb": len(cartes)}

    # -- sante de l'inventaire (toutes categories) -----------------------------------------------
    def _annonces_actives(self, c):
        """Annonces vues actives a la derniere synchro (ou importees) - les autres sont terminees."""
        dern = c.execute("SELECT MAX(vu_actif_le) FROM cartes").fetchone()[0]
        if not dern:
            return []
        return _dicts(c.execute("SELECT * FROM cartes WHERE statut='Listée' AND item_number IS NOT NULL AND vu_actif_le >= ?",
                                (dern[:10],)))

    def sante_rafraichir(self, n=40):
        """Compare n annonces au marche (les jamais vues, puis les plus anciennes) et cherche
        les rachats possibles pour les articles bien vendus. 1 appel API par annonce."""
        with _verrou:
            c = self._db()
            try:
                actives = self._annonces_actives(c)
                vus = {r[0]: r[1] for r in c.execute("SELECT item_number, maj FROM sante")}
            finally:
                c.close()
        limite = (datetime.now() - timedelta(days=3)).isoformat()
        a_faire = sorted((a for a in actives if vus.get(a["item_number"], "") < limite), key=lambda a: vus.get(a["item_number"], ""))
        faits, erreur = 0, None
        import cartes_match
        import deals as _deals
        for a in a_faire[:max(0, min(60, int(n or 40)))]:   # 12 nov 2026 (revue) : 60 appels eBay au plus par tour
            carte = cartes_match.est_carte(a["titre"])                        # 24 oct 2026 : une carte -> seulement la MEME carte
            # 27 oct 2026 (Forsberg Fabrics AUTO compare a des Fabrics sans auto) : l'auto connue de la fiche compte meme si le
            # titre ne le dit pas
            import suivi_valeur as _sv
            titre_c = _sv._titre(a)                                          # 9 nov 2026 : + parallele et numerotation de la fiche
            q = (cartes_match.requete_ebay(cartes_match.cible_titre(titre_c, a.get("joueur"))) if carte else None) or sante.requete(a["titre"])
            try:
                res = ebay_compte.rechercher(q, a.get("categorie_ebay") or (CATEGORIE_CARTES if carte else None), limite=100)
            except (RuntimeError, OSError) as e:
                erreur = str(e)
                break
            if carte:
                _c, semblables, _e = cartes_match.filtrer_carte(titre_c, res, a.get("joueur"), exclure_id=a["item_number"])
                if a.get("id"):                  # 9 nov 2026 : le repere « annonces » de la carte, sans recherche de plus
                    try:
                        self._repere_annonces(a, titre_c, semblables)
                    except Exception:
                        pass
                # 27 oct 2026 (Mathieu : « pas de faux prix ») : le marche d'une carte = ses ventes reelles SURES, pas les prix demandes
                try:                         # 6 nov 2026 : 90 derniers jours, sans tes achats (comme l'inventaire)
                    vs = self._ventes_inventaire([v for v in (vendues.memes_annonce(titre_c, fond=True).get("ventes") or []) if v.get("prix")])
                except Exception:
                    vs = []
                sure = _deals.valeur_sure(vs, titre_c)[0] if len(vs) >= 2 else None
                # 23 nov 2026 : le repere = le plus haut de la derniere vente (3 mois) et de la mediane ponderee (sante.py)
                try:
                    _rec = sorted(vs, key=lambda v: str(v.get("le") or ""), reverse=True)
                    _der, _pon = (float(_rec[0]["prix"]) if _rec else None), _deals.mediane_recente(vs)
                except Exception:
                    _der = _pon = None
                ev = sante.evaluer_vendues(a["prix_demande"], sure, len(vs), sante.age_jours(a.get("debut")), a.get("watchers"),
                                           derniere=_der, ponderee=_pon)
            else:
                semblables = [x for x in res if x["item_id"] != str(a["item_number"])]
                # 10 nov 2026 (licence eBay §9.5) : sans accord d'eBay, les annonces pareilles ne donnent plus de verdict
                # ni de prix suggere (seulement « traine » : l'age de TON annonce) ; elles restent montrees
                ev = sante.evaluer(a["prix_demande"], semblables if prix_annonces_permis() else [], sante.age_jours(a.get("debut")), a.get("watchers"))
            totaux = [] if not prix_annonces_permis() else sorted(round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2) for x in semblables if x.get("prix_cad"))
            comps = sorted(({"titre": x["titre"], "total": round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2),
                             "photo": x.get("photo"), "url": x.get("url")} for x in semblables if x.get("prix_cad")), key=lambda x: x["total"])[:12]
            with _verrou:
                c = self._db()
                try:
                    c.execute("INSERT OR REPLACE INTO sante (item_number, maj, verdict, suggestion, mediane, n, ecart, requete, fait, comps, bas) "
                              "VALUES (?,?,?,?,?,?,?,?,0,?,?)", (a["item_number"], _maintenant(), ev["verdict"], ev["suggestion"], ev["mediane"],
                                                            ev["n"], ev["ecart"], q, json.dumps(comps, ensure_ascii=False),
                                                            totaux[0] if totaux else None))
                    c.commit()
                finally:
                    c.close()
            faits += 1
        rach = 0 if erreur else self._chercher_rachats(max(5, int(n) // 4))
        return {"ok": erreur is None, "evaluees": faits, "restantes": max(0, len(a_faire) - faits), "rachats": rach, "erreur": erreur}

    def _chercher_rachats(self, n):
        depuis = (datetime.now() - timedelta(days=180)).isoformat()
        with _verrou:
            c = self._db()
            try:
                vendues = _dicts(c.execute("SELECT titre, prix_vendu, categorie_ebay FROM cartes WHERE statut='Vendue' AND prix_vendu >= 20 "
                                           "AND vendu_le >= ? ORDER BY vendu_le DESC LIMIT 300", (depuis,)))
                vus = {r[0]: r[1] for r in c.execute("SELECT cle, maj FROM rachats_vus")}
                mes = {r[0] for r in c.execute("SELECT item_number FROM cartes WHERE item_number IS NOT NULL")}
            finally:
                c.close()
        limite = (datetime.now() - timedelta(hours=12)).isoformat()
        trouvees = 0
        faites = 0
        import cartes_match
        for v in vendues:
            carte = cartes_match.est_carte(v["titre"])
            q = (cartes_match.requete_ebay(cartes_match.cible_titre(v["titre"])) if carte else None) or sante.requete(v["titre"])
            if not q or vus.get(q, "") > limite:
                continue
            if faites >= n:
                break
            faites += 1
            try:
                res = ebay_compte.rechercher(q, v.get("categorie_ebay") or (CATEGORIE_CARTES if carte else None),
                                             prix_max=v["prix_vendu"] * sante.RACHAT_RATIO, recentes=True, limite=50)
            except (RuntimeError, OSError):
                break
            ref = v["prix_vendu"]
            if carte:
                _c, res, _e = cartes_match.filtrer_carte(v["titre"], res)
                # 26 oct 2026 : la reference = les ventes recentes de la meme carte (pas seulement notre vente d'avant,
                # qui peut etre un coup de chance) ; on garde la plus basse des deux
                try:
                    import vendues
                    vm = vendues.memes(v["titre"], requete=False, n=8, fond=True)
                    if (vm.get("nb") or 0) >= 3 and vm.get("mediane"):
                        ref = min(ref, vm["mediane"])
                except Exception:
                    pass
            ops = sante.opportunites(ref, res, exclure=mes)
            with _verrou:
                c = self._db()
                try:
                    c.execute("INSERT OR REPLACE INTO rachats_vus VALUES (?,?)", (q, _maintenant()))
                    for o in ops[:3]:
                        c.execute("INSERT OR IGNORE INTO opportunites (item_id, titre, total, url, photo, ref_titre, ref_prix, ratio, vu_le) "
                                  "VALUES (?,?,?,?,?,?,?,?,?)", (o["item_id"], o["titre"], o["total"], o["url"], o["photo"], v["titre"],
                                                                  ref, o["ratio"], _maintenant()))
                        trouvees += 1
                    c.commit()
                finally:
                    c.close()
        return trouvees

    def sante_resume(self):
        """Les 4 compteurs de l'accueil."""
        with _verrou:
            c = self._db()
            try:
                actives = {a["item_number"] for a in self._annonces_actives(c)}
                compte = {"baisser": 0, "monter": 0, "traine": 0, "ok": 0}
                for item, verdict, fait in c.execute("SELECT item_number, verdict, fait FROM sante"):
                    if item in actives and not fait and verdict in compte:
                        compte[verdict] += 1
                limite = (datetime.now() - timedelta(days=4)).isoformat()
                compte["racheter"] = c.execute("SELECT COUNT(*) FROM opportunites WHERE masque=0 AND vu_le >= ?", (limite,)).fetchone()[0]
                evaluees = c.execute("SELECT COUNT(*) FROM sante").fetchone()[0]
            finally:
                c.close()
        return {"compte": compte, "actives": len(actives), "evaluees": min(evaluees, len(actives)),
                "ebay": ebay_compte.statut().get("connecte"), "cles": ebay_compte.statut().get("cles_ok")}

    def sante_liste(self, verdict):
        if not ebay_prix_actif():
            return []
        with _verrou:
            c = self._db()
            try:
                if verdict == "racheter":
                    limite = (datetime.now() - timedelta(days=4)).isoformat()
                    return [o for o in _dicts(c.execute("SELECT * FROM opportunites WHERE masque=0 AND vu_le >= ? ORDER BY ratio LIMIT 100", (limite,)))
                            if _opp_ok(o.get("titre"))]
                actives = {a["item_number"]: a for a in self._annonces_actives(c)}
                out = []
                for s in _dicts(c.execute("SELECT * FROM sante WHERE verdict=? AND fait=0", (verdict,))):
                    a = actives.get(s["item_number"])
                    # 23 nov 2026 (la Misa a 55 $ dite « + 424 % » sur 3 ventes d'une autre version) : un repere douteux deja
                    # garde (passe d'avant) ne sort ni dans « Trop cheres » ni dans le mode Auto ; il sera rejuge a sa prochaine passe
                    if a and verdict == "baisser" and _float(s.get("mediane")) and _float(a.get("prix_demande")) \
                            and _float(a["prix_demande"]) > _float(s["mediane"]) * sante.DOUTE_FOIS and (s.get("n") or 0) < sante.DOUTE_N:
                        continue
                    if a:
                        out.append({**s, "titre": a["titre"], "prix": a["prix_demande"], "photo": a.get("photo"), "watchers": a.get("watchers"),
                                    "age": sante.age_jours(a.get("debut")), "carte_id": a["id"], "cout": a.get("cout")})
            finally:
                c.close()
        cle = {"baisser": lambda x: -(x.get("ecart") or 0), "monter": lambda x: x.get("ecart") or 0,
               "traine": lambda x: -(x.get("age") or 0)}.get(verdict, lambda x: 0)
        out = sorted(out, key=cle)
        import forfaits                          # 27 oct 2026 (revue) : Gratuit = le repere prix sur 3 cartes, ici aussi
        if not forfaits.est_pro():
            for x in out[forfaits.LIMITES["repere"]:]:
                for k in ("mediane", "suggestion", "ecart", "bas", "n"):
                    x.pop(k, None)
                x["marche_pro"] = True
        return out

    def sante_fait(self, item_number):
        """Le vendeur a traite la suggestion : cachee jusqu'a la prochaine evaluation."""
        with _verrou:
            c = self._db()
            try:
                c.execute("UPDATE sante SET fait=1 WHERE item_number=?", (str(item_number),))
                c.execute("UPDATE opportunites SET masque=1 WHERE item_id=?", (str(item_number),))
                c.commit()
            finally:
                c.close()
        return {"ok": True}

    # -- prix eBay en un tap, ou en automatique (27 oct 2026) ------------------------------------
    # Mathieu : « une maniere rapide de modifier ses prix, un clic par annonce ou toutes d'un coup, ou une solution cle en
    # main qui agit directement dans eBay ». « Tout appliquer » : l'ecran envoie chaque prix (ebay_changer_prix) apres UNE
    # confirmation. Mode Auto (Pro, choisi par le vendeur) : une fois par jour, les prix conseilles sont appliques dans
    # eBay, dans ses limites : jamais plus de max_pct % par jour, jamais sous son plancher ni sous son cout + marge,
    # au plus max_jour annonces ; chaque changement est note (journal) et il recoit un resume.
    PRIX_AUTO_DEFAUT = {"actif": False, "baisser": True, "monter": True, "max_pct": 15, "max_jour": 25, "plancher": 1.0, "marge_min_pct": 0}

    def _chemin_prix_auto(self):
        import comptes
        return os.path.join(comptes.dossier() or comptes.DONNEES, "prix_auto.json")

    def _prix_auto_etat(self):
        try:
            with open(self._chemin_prix_auto(), encoding="utf-8") as f:
                return json.load(f) or {}
        except (OSError, ValueError):
            return {}

    def prix_auto_lire(self):
        import forfaits
        r = self.reglages_lire().get("prix_auto")
        cfg = {**self.PRIX_AUTO_DEFAUT, **(r if isinstance(r, dict) else {})}
        e = self._prix_auto_etat()
        return {**cfg, "pro": forfaits.est_pro(), "dernier": e.get("dernier"), "journal": (e.get("journal") or [])[-30:][::-1]}

    def prix_auto_regler(self, d):
        d = d or {}
        cfg = {**self.PRIX_AUTO_DEFAUT, **{k: v for k, v in (self.reglages_lire().get("prix_auto") or {}).items() if k in self.PRIX_AUTO_DEFAUT}}
        borne = lambda v, a, b, defaut: max(a, min(b, _float(v) if _float(v) is not None else defaut))
        if "actif" in d:
            import forfaits
            if d["actif"] and not forfaits.est_pro():
                return {"ok": False, "erreur": "Le mode Auto des prix fait partie de Pro", "pro_requis": True}
            cfg["actif"] = bool(d["actif"])
            if cfg["actif"]:
                cfg["active_le"] = _maintenant()
        for k in ("baisser", "monter"):
            if k in d:
                cfg[k] = bool(d[k])
        if "max_pct" in d:
            cfg["max_pct"] = round(borne(d["max_pct"], 3, 30, 15))
        if "max_jour" in d:
            cfg["max_jour"] = int(borne(d["max_jour"], 1, 100, 25))
        if "plancher" in d:
            cfg["plancher"] = round(borne(d["plancher"], 0.99, 100000, 1.0), 2)
        if "marge_min_pct" in d:
            cfg["marge_min_pct"] = round(borne(d["marge_min_pct"], -50, 300, 0))
        self.reglages_sauver({"prix_auto": cfg})
        return {"ok": True, **self.prix_auto_lire()}

    @staticmethod
    def _prix_cible(a, cfg):
        """Le prix a mettre pour une annonce, dans les limites du vendeur (None = ne rien changer)."""
        avant, sug = _float(a.get("prix")), _float(a.get("suggestion"))
        if not avant or not sug or avant <= 0:
            return None
        m = cfg["max_pct"] / 100
        p = max(avant * (1 - m), min(avant * (1 + m), sug))
        cout = _float(a.get("cout"))
        plancher = max(cfg["plancher"], cout * (1 + cfg["marge_min_pct"] / 100) if cout else 0, 0.99)
        # 29 oct 2026 (Mathieu : « toujours des multiples de 5 ») : le multiple de 5 le plus proche, du meme cote du prix
        # actuel et dans la limite du jour ; aucun -> on ne change rien
        lo, hi = avant * (1 - m), avant * (1 + m)
        mult = [5.0 * k for k in range(max(1, math.ceil(lo / 5.0)), math.floor(hi / 5.0) + 1)]
        mult = [x for x in mult if (x < avant if p < avant else x > avant)]
        if not mult:
            return None
        p = min(mult, key=lambda x: abs(x - p))
        if p < plancher:
            p = max(5.0, 5.0 * math.ceil(plancher / 5.0))
        if abs(p - avant) < max(0.5, avant * 0.02):
            return None                                   # trop petit pour valoir un changement
        return p

    def prix_auto_appliquer(self, force=False):
        """Appele chaque heure par le serveur : au plus une fois par 20 h, seulement si le vendeur l'a choisi (et Pro)."""
        import forfaits
        cfg = {**self.PRIX_AUTO_DEFAUT, **(self.reglages_lire().get("prix_auto") or {})}
        if not cfg.get("actif") or not forfaits.est_pro():
            return {"ok": True, "faits": 0, "raison": "inactif"}
        e = self._prix_auto_etat()
        if not force and e.get("dernier") and (datetime.now() - datetime.fromisoformat(e["dernier"])).total_seconds() < 20 * 3600:
            return {"ok": True, "faits": 0, "raison": "deja fait aujourd'hui"}
        if not ebay_compte.statut().get("ecriture"):
            return {"ok": False, "faits": 0, "erreur": "Reconnecte eBay pour que le mode Auto change tes prix"}
        cands = (self.sante_liste("baisser") if cfg["baisser"] else []) + (self.sante_liste("monter") if cfg["monter"] else [])
        journal, faits = e.get("journal") or [], 0
        for a in cands:
            if faits >= cfg["max_jour"]:
                break
            p = self._prix_cible(a, cfg)
            if p is None:
                continue
            r = self.ebay_changer_prix(a["item_number"], p)
            journal.append({"le": _maintenant(), "item": a["item_number"], "titre": (a.get("titre") or "")[:80], "avant": a.get("prix"),
                            "apres": p, "ok": bool(r.get("ok")), "erreur": None if r.get("ok") else str(r.get("erreur") or "")[:120]})
            faits += 1 if r.get("ok") else 0
        e = {"dernier": _maintenant(), "journal": journal[-200:]}
        with open(self._chemin_prix_auto(), "w", encoding="utf-8") as f:
            json.dump(e, f)
        if faits:
            try:
                self._push("Prix ajustés sur eBay", f"SlabCoach a ajusté {faits} prix selon le marché, dans tes limites.", {"lien": "#sante/auto"})
            except Exception:
                pass
        return {"ok": True, "faits": faits}

    # -- offres aux acheteurs interesses (28 oct 2026, API Negotiation d'eBay) ------------------
    def offres_liste(self, force=False):
        """Les annonces qu'un acheteur surveille ou a laissees dans son panier, avec un rabais conseille.
        Rabais conseille : l'ecart avec le marche si l'annonce est trop chere (5 a 25 %), sinon 10 % ; jamais sous le cout."""
        import ebay_offres
        st = ebay_compte.statut()
        if not st.get("connecte"):
            return {"ok": False, "erreur": "Compte eBay non connecté", "items": []}
        r = ebay_offres.eligibles(force=bool(force))
        if not r.get("ok"):
            return {**r, "items": []}
        ids, recents = set(r.get("ids") or []), ebay_offres.recentes()
        with _verrou:
            c = self._db()
            try:
                actives = {a["item_number"]: a for a in self._annonces_actives(c)}
                sante_ = {x["item_number"]: x for x in _dicts(c.execute("SELECT item_number, verdict, suggestion, mediane FROM sante"))}
            finally:
                c.close()
        rg = self.reglages_lire()
        fp, ff = (rg.get("frais_ebay_pct") or 0) / 100, rg.get("frais_ebay_fixe") or 0
        items = []
        for i in ids:
            a = actives.get(i)
            if not a or i in recents:
                continue
            prix, cout0 = _float(a.get("prix_demande")), _float(a.get("cout"))
            # 4 nov 2026 (revue) : « jamais sous le cout » apres les frais eBay (le prix qu'il faut pour recuperer le cout)
            cout = round((cout0 + ff) / (1 - fp), 2) if cout0 and fp < 1 else cout0
            s_ = sante_.get(i) or {}
            pct = 10.0
            if prix and _float(s_.get("suggestion")) and s_["suggestion"] < prix:
                pct = max(5.0, min(25.0, round(100 * (1 - s_["suggestion"] / prix))))
            if prix and cout and prix * (1 - pct / 100) < cout:
                pct = max(5.0, int(1000 * (1 - cout / prix)) / 10) if cout < prix * 0.95 else None
            items.append({"item_number": i, "titre": a.get("titre"), "prix": prix, "photo": a.get("photo"), "watchers": a.get("watchers"),
                          "cout": cout0, "carte_id": a.get("id"), "pct": pct, "mediane": s_.get("mediane"),
                          "sous_cout": pct is None})
        items.sort(key=lambda x: (x["sous_cout"], -(x.get("watchers") or 0), -(x.get("prix") or 0)))
        return {"ok": True, "items": items, "marche": r.get("marche"), "le": r.get("le"), "n_ebay": len(ids)}

    def offres_envoyer(self, item_number, pct, message=None):
        """Un tap = une offre a TOUS les acheteurs interesses d'une annonce (eBay les previent). Gratuit : 3 par jour."""
        import ebay_offres
        import forfaits
        try:
            forfaits.verifier("offres_jour")
        except forfaits.LimiteAtteinte as e:
            return {"ok": False, "erreur": str(e), "pro_requis": True}
        if not ebay_compte.statut().get("ecriture"):
            return {"ok": False, "erreur": "Reconnecte eBay pour envoyer des offres depuis l'app."}
        r = ebay_offres.envoyer(item_number, pct, message)
        if r.get("ok"):
            forfaits.compter("offres_jour")
        return r

    def offres_compte(self):
        """Pour l'accueil : combien d'annonces ont des acheteurs interesses (garde d'une heure, aucun appel eBay ici)."""
        import ebay_offres
        g = (ebay_offres._lire().get("eligibles") or {})
        rec = ebay_offres.recentes()
        return {"n": len([i for i in g.get("ids") or [] if i not in rec]), "le": g.get("le")}

    # -- compte eBay (OAuth officiel) -----------------------------------------------------------
    def ebay_statut(self):
        return ebay_compte.statut()

    def ebay_cles_sauver(self, d):
        d = d or {}
        return ebay_compte.sauver_cles(d.get("app_id"), d.get("cert_id"), d.get("runame"))

    def ebay_url_connexion(self):
        try:
            return ebay_compte.url_connexion()
        except RuntimeError as e:
            return {"ok": False, "erreur": str(e)}

    # 2 nov 2026 (Mathieu : « un utilisateur doit voir la meme chose sur son ordi que sur son cell ») ------------------------
    def code_appareil(self):
        """Un code a 6 chiffres (10 min) qui ouvre CE compte sur un autre appareil (slabcoach.com/auth/code)."""
        cid = comptes.courant()
        if not cid or not comptes.MULTI:
            return {"ok": False, "erreur": "Connexion requise"}
        return {"ok": True, "code": comptes.code_creer(cid), "expire_s": 600}

    def connexions(self):
        """Les facons d'ouvrir ce compte : Apple, Google, eBay (sans rien montrer d'autre que oui / non et le courriel)."""
        cid = comptes.courant()
        if not cid:
            return {"ok": False, "erreur": "Connexion requise"}
        e = comptes.info(cid)
        ids = set(e.get("identites") or [])
        env = str(e.get("env") or "")
        out = {"apple": env == "apple" or any(x.startswith("apple:") for x in ids),
               "google": env == "google" or any(x.startswith("google:") for x in ids),
               "ebay": bool(e.get("ebay_user_id")) or env in ("production", "sandbox"),
               "courriel": e.get("courriel") or None}
        try:
            import auth_tiers
            out["offerts"] = [f for f in ("apple", "google") if f in auth_tiers.actifs()]
        except Exception:
            out["offerts"] = []
        return {"ok": True, **out}

    def connexion_jeton_lier(self, fournisseur):
        """Un jeton a usage unique (10 min) pour relier Apple ou Google a CE compte (/auth/<fournisseur>?lier=...)."""
        if fournisseur not in ("apple", "google"):
            return {"ok": False, "erreur": "Connexion inconnue"}
        r = self.ebay_jeton_lier()
        if not r.get("ok"):
            return r
        return {"ok": True, "jeton": r["jeton"], "url": f"/auth/{fournisseur}?lier={r['jeton']}"}

    def ebay_jeton_lier(self):
        """28 oct 2026 : un jeton a usage unique (10 min) pour relier eBay dans le navigateur securise de l'iPhone."""
        cid = comptes.courant()
        if not cid:
            return {"ok": False, "erreur": "Connexion requise"}
        import secrets as _s
        import time as _t
        for k in [k for k, v in LIER.items() if _t.time() - v[1] > 600]:
            LIER.pop(k, None)
        j = _s.token_urlsafe(24)
        LIER[j] = (cid, _t.time())
        return {"ok": True, "jeton": j}

    def ebay_terminer(self, texte, etat=None):
        try:
            return ebay_compte.terminer_connexion(texte, etat)
        except RuntimeError as e:
            return {"ok": False, "erreur": str(e)}

    def ebay_deconnecter(self):
        return ebay_compte.deconnecter()

    # -- 21 oct 2026 : sandbox / production + ecriture eBay (toujours un tap du vendeur) -------
    def ebay_environnement(self, env):
        r = ebay_compte.changer_environnement(env)
        with _verrou:
            _connecter(self.chemin_db).close()
        return r

    def _ecrire_ebay(self, fn, *args, **kw):
        import importlib
        import ebay_ecriture
        mod, nom = (importlib.import_module(fn.split(".")[0]), fn.split(".")[1]) if "." in fn else (ebay_ecriture, fn)
        try:
            r = getattr(mod, nom)(*args, **kw)
        except (RuntimeError, ValueError, OSError) as e:
            r = {"ok": False, "erreur": str(e)}
        except Exception as e:                      # jamais une erreur muette
            r = {"ok": False, "erreur": f"{type(e).__name__} : {e}"}
        # journal des ecritures eBay (diagnostic) : ni jeton ni cle, seulement le resultat
        try:
            import comptes
            with open(os.path.join(comptes.dossier() or DOSSIER, "ebay_ecriture_journal.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps({"le": _maintenant(), "env": ebay_compte.environnement(), "action": fn,
                                    "ok": r.get("ok"), "erreur": r.get("erreur"), "item_id": r.get("item_id"),
                                    "creees": r.get("creees"), "erreurs": (r.get("erreurs") or [])[:5]},
                                   ensure_ascii=False) + "\n")
        except OSError:
            pass
        return r

    def ebay_publier(self, cid, prix=None, verifier=False):
        """Met UNE carte de l'inventaire en vente (photo de la fiche, details deja remplis)."""
        import forfaits
        try:                                     # 27 oct 2026 (revue) : meme limite du Gratuit que l'ecran Vendre
            forfaits.verifier("annonces_mois")
        except forfaits.LimiteAtteinte as e:
            return {"ok": False, "erreur": str(e), "pro_requis": True}
        with _verrou:
            c = self._db()
            try:
                carte = c.execute("SELECT * FROM cartes WHERE id=?", (cid,)).fetchone()
            finally:
                c.close()
        if not carte:
            return {"ok": False, "erreur": "Carte introuvable"}
        carte = dict(carte)
        if carte.get("item_number") and carte.get("statut") == "Listée":   # 4 nov 2026 : une annonce terminee se remet en vente
            return {"ok": False, "erreur": "Déjà sur eBay"}
        prix = _float(prix) or carte.get("prix_demande") or carte.get("valeur")
        if not prix:
            return {"ok": False, "erreur": "Indique un prix"}
        r_ = self.reglages_lire()
        carte["sport"] = carte.get("sport") or self.sport_de(carte)          # 23 oct 2026 - Sport / League eBay
        photos = [carte["photo"]] if str(carte.get("photo") or "").startswith("https://") else []
        sku = carte.get("sku") or f"LR-{carte['id']}"
        r = self._ecrire_ebay("publier", carte, prix, photos, r_.get("description_ebay") or "",
                              expedition=r_.get("expedition_ebay") or None, sku=sku, verifier_seulement=bool(verifier))
        if r.get("ok") and r.get("item_id"):
            forfaits.compter("annonces_mois")
            with _verrou:
                c = self._db()
                try:
                    c.execute("UPDATE cartes SET item_number=?, sku=?, statut='Listée', prix_demande=?, debut=?, vu_actif_le=NULL WHERE id=?",
                              (r["item_id"], sku, prix, _maintenant(), cid))
                    c.commit()
                finally:
                    c.close()
        return r

    # -- « Vendre » (24 oct 2026) : une annonce complete a partir des photos (voir annonces.py) ----------
    def annonce_preparer(self, champs, langue=None):
        """Champs de la carte (lus sur la photo ou tapes) -> titre, prix suggere (memes cartes), description, details.
        Rien n'est publie ni enregistre ici."""
        import annonces
        import cartes_match
        import forfaits
        try:                                     # 27 oct 2026 (revue) : le quota eBay est partage par tous les comptes
            forfaits.verifier("preparer_jour")
        except forfaits.LimiteAtteinte as e:
            return {"ok": False, "erreur": str(e), "pro_requis": True}
        forfaits.compter("preparer_jour")
        c = {k: v for k, v in (champs or {}).items() if not str(k).startswith("_")}
        c["sport"] = c.get("sport") or self.sport_de(c)
        titre = annonces.titre_optimise(c) if (c.get("joueur") or c.get("set_nom")) else str(c.get("titre") or "")[:80]
        r = self.reglages_lire()
        modele = annonces.modele(r.get("modele_annonce"))
        fp, ff = (r["frais_ebay_pct"] or 0) / 100, r["frais_ebay_fixe"] or 0
        prix, comps, n, note, source, vendues_l = None, [], 0, None, None, []
        tp = [time.time(), 0.0, 0.0, 0.0]        # 23 nov 2026 : debut, puis fin des ventes, des cartes proches, des annonces
        bassin_v = []                            # 10 nov 2026 : les ventes deja lues, pour les cartes similaires
        vendu, affiche = None, None             # 30 oct 2026 : les 2 reperes montres au vendeur (ventes et annonces)
        # 30 oct 2026 (Mathieu : « proposer un prix selon les last sold ») : d'abord les VENTES reelles de la meme carte
        # (SoldComps, cache 3 jours : souvent gratuit) ; les annonces en vente seulement s'il n'y a aucune vente
        if titre and ebay_prix_actif():
            try:
                import vendues
                vs = vendues.memes(titre, requete=False, fond=False, n=24)
                brutes = [v for v in vs.get("ventes") or [] if v.get("prix")]
                bassin_v = list(brutes)
                # 8 nov 2026 (Mathieu : « le 25 $ de ma Anders Lee, c'est MA carte ») : jamais tes propres achats eBay (ni la
                # vente au prix paye pour cette carte), et les 90 derniers jours seulement, comme la valeur de l'inventaire
                try:
                    carte_i = self.carte_lire(int(c["id"])) if str(c.get("id") or "").isdigit() else None
                except Exception:
                    carte_i = None
                ventes = self._ventes_inventaire(brutes, carte_i or None)
                vendues_l = [{"titre": v.get("titre"), "prix": v.get("prix"), "le": v.get("le"), "url": v.get("url"), "photo": v.get("photo")} for v in ventes[:10]]
                sure = len(ventes) >= 3 and len(ventes) == len(brutes) and bool(vs.get("mediane"))
                base = (vs.get("mediane") if sure else None) or (cartes_match.mediane_robuste([v["prix"] for v in ventes[:5]])[0] if ventes else None)
                if ventes:
                    vendu = {"mediane": round(base, 2) if base else None, "n": len(ventes), "sure": sure}
                if base:
                    m_ = sante.prix_rond(base)
                    prix = {"marche": m_, "vite": max(5.0, sante.prix_rond(base * 0.90, plafond=m_)), "haut": max(m_ + 5, sante.prix_rond(base * 1.10)),
                            "mediane": round(base, 2), "bas": min(v["prix"] for v in ventes[:12]), "max": max(v["prix"] for v in ventes[:12])}
                    n, source = len(ventes), ("vendues" if sure else "vendues_peu")
            except Exception as e:
                note = str(e)[:120]
        tp[1] = time.time()
        if titre and not prix and ebay_prix_actif():
            # 10 nov 2026 (Mathieu : « c'est le prix suggere qui va etre difficile », licence eBay §9.5 : les annonces lues
            # par l'API ne doivent pas servir a modeliser un prix) : sans ventes de LA carte, les VENTES des cartes proches
            # d'abord (saisons voisines, autre numerotation ou parallele, inscription), dites comme telles
            try:
                ap = self._prix_similaires(titre, c.get("joueur"), bassin_v)
                if ap:
                    val, src_, n_, vv = ap
                    m_ = sante.prix_rond(val)
                    prix = {"marche": m_, "vite": max(5.0, sante.prix_rond(val * 0.90, plafond=m_)), "haut": max(m_ + 5, sante.prix_rond(val * 1.10)),
                            "mediane": round(val, 2), "bas": min(v["prix"] for v in vv), "max": max(v["prix"] for v in vv)}
                    n, source = n_, "similaires"
                    vendu = {"mediane": round(val, 2), "n": n_, "sure": False, "similaires": src_}
                    vendues_l = [{k: v.get(k) for k in ("titre", "prix", "le", "url", "photo", "note")} for v in vv[:10]]
            except Exception as e:
                print("Preparer (similaires) : " + repr(e), flush=True)
        tp[2] = time.time()
        if titre:
            try:
                cib = cartes_match.cible_titre(titre, c.get("joueur"))
                res = ebay_compte.rechercher(cartes_match.requete_ebay(cib) or titre, categorie=CATEGORIE_CARTES, limite=100, fond=False)
                _c, gardees, _e = cartes_match.filtrer_carte(titre, res, c.get("joueur"))
                tot = [round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2) for x in gardees if x.get("prix_cad")]
                med, garde = cartes_match.mediane_robuste(tot)
                if med and prix_annonces_permis():
                    affiche = {"mediane": round(med, 2), "bas": round(min(tot), 2), "n": len(tot)}
                if med and not prix and prix_annonces_permis():   # aucune vente : les memes cartes en vente
                    # 8 nov 2026 (Mathieu : « si aucun autre comp, mettre 10 % moins cher que la mediane des memes cartes
                    # affichees ») : les annonces demandent souvent trop ; le marche = leur mediane moins 10 %
                    n = len(garde)
                    b_ = round(med * (1 - RABAIS_ANNONCES), 2)
                    m_ = sante.prix_rond(b_)
                    prix = {"marche": m_, "vite": max(5.0, sante.prix_rond(b_ * 0.90, plafond=m_)), "haut": max(m_ + 5, sante.prix_rond(b_ * 1.10)),
                            "mediane": b_, "bas": garde[0], "max": garde[-1], "annonces_mediane": round(med, 2)}
                    source = "annonces"
                comps = sorted(({"titre": x["titre"], "total": round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2),
                                 "photo": x.get("photo"), "url": x.get("url")} for x in gardees if x.get("prix_cad")),
                               key=lambda x: abs(x["total"] - (med or 0)))[:8]
            except Exception as e:               # 9 nov 2026 (Mathieu : « erreur de serveur » apres le titre) : eBay qui
                note = str(e)[:120]              # repond mal ne bloque jamais la vente : pas de comps, l'annonce continue
                print("Preparer (annonces eBay) : " + repr(e), flush=True)
        tp[3] = time.time()
        if tp[3] - tp[0] > 8:
            print(f"Preparer lent : {tp[3] - tp[0]:.1f} s (ventes {tp[1] - tp[0]:.1f} · cartes proches {tp[2] - tp[1]:.1f} · annonces eBay {tp[3] - tp[2]:.1f}) · source {source}", flush=True)
        franco = (langue or r.get("langue") or "fr") != "en"
        desc = annonces.description(c, titre, franco, modele["etat"], r.get("nom_boutique"), modele["retours"], modele["expedition"])
        # 30 oct 2026 : une description par livraison (l'ecran montre celle qui partira vraiment : politique eBay, suivi > 30 $...)
        descs = {k: annonces.description(c, titre, franco, modele["etat"], r.get("nom_boutique"), modele["retours"], k)
                 for k in ("lettre", "suivi", "gratuit", "politique")}
        try:
            jetons = ebay_compte._lire(ebay_compte.chemin_jetons())
        except Exception:
            jetons = {}
        if not ebay_prix_actif():                # interrupteur : pas de prix suggere pour une annonce eBay
            prix, n, comps, note = None, 0, [], "Choisis ton prix"
        # 11 nov 2026 (Mathieu : « quand l'app reconnait une carte deja achetee, proposer un prix de vente qui fait un bon
        # profit ») : ton achat eBay de la MEME carte (prix paye, date) ; l'ecran calcule le prix pour ta marge
        achat = None
        try:
            memes, _ids, _ex = self._mes_achats_titre(titre)
            a0 = next((a for a in memes if a.get("cout")), None)
            if a0:
                achat = {"cout": a0["cout"], "date": a0.get("date"), "titre": a0.get("titre"), "item_id": a0.get("item_id"), "n": len(memes)}
        except Exception as e:
            print("Vendre (achat de la carte) : " + repr(e), flush=True)
        return {"ok": True, "achat": achat, "titre": titre, "carte": c, "prix": prix, "n": n, "comps": comps, "note": note, "description": desc, "descriptions": descs,
                "source_prix": source, "vendues": vendues_l, "vendu": vendu, "affiche": affiche,
                "specifiques": annonces.specifiques(c), "modele": modele, "frais_pct": r["frais_ebay_pct"], "frais_fixe": ff,
                "etats": {k: v[2] if franco else v[1] for k, v in annonces.ETATS_BRUTS.items()},
                "net_marche": round(prix["marche"] * (1 - fp) - ff, 2) if prix else None,
                "promotion_ok": annonces.SCOPE_MARKETING in ((jetons or {}).get("scopes") or []), "psa_ok": __import__("psa").actif()}

    def _prix_similaires(self, titre, joueur=None, ventes=None):
        """10 nov 2026 : la valeur d'une carte SANS ventes, a partir des ventes des cartes proches (jamais des annonces) :
        nos archives du joueur (un an), le bassin des deals s'il est deja en memoire, puis UNE recherche large (joueur +
        produit) si rien. Memes regles prudentes que les deals (saisons voisines -20 %, similaires -25 %, inscription :
        la carte sans inscription comme plancher). -> (valeur, source, n, ventes) ou None."""
        import cartes_match
        import deals as _d
        cib = cartes_match.cible_titre(titre, joueur)
        if cib.get("exclu") or not cib.get("joueur"):
            return None
        a = {"titre": titre}
        pool = list(ventes or []) + vendues.archives_joueur(cib["joueur"])
        b = _d._BASSIN.get("b")                  # jamais rebati ici (250 000 ventes : trop long pour un geste)
        if b is not None:
            try:
                pool += b.candidats(_d.cible_large(dict(cib, annee=None)))
            except Exception:
                pass

        def essai(p):
            return _d.valeur_autre_saison(a, p, cib) or _d.valeur_unique(a, p, cib) or _d.valeur_autre_note(a, p, cib) or _d.valeur_approx(a, p, cib)
        va = essai(pool)
        if not va:
            q = cartes_match.requete_ebay(_d.cible_large(dict(cib, inscr=False) if cib.get("inscr") else cib))
            if q:
                r = vendues.rechercher(q, fond=False)
                if r.get("ventes"):
                    va = essai(pool + list(r["ventes"]))
        if not va or not va[0] or not va[3]:
            return None
        return va

    def annonce_publier(self, d, verifier=False):
        """La carte + l'annonce : photos chez eBay, verification (frais), puis creation sur un 2e tap.
        La carte entre dans l'inventaire (Listée) ; promotion % ensuite si choisie."""
        import annonces
        import forfaits
        d = dict(d or {})
        try:
            forfaits.verifier("annonces_mois")
        except forfaits.LimiteAtteinte as e:
            return {"ok": False, "erreur": str(e), "pro_requis": True}
        st = ebay_compte.statut()
        if not st.get("connecte"):
            return {"ok": False, "erreur": "Compte eBay non connecté"}
        if not st.get("ecriture"):
            return {"ok": False, "erreur": "Reconnecte eBay pour mettre en vente et changer tes prix depuis l'app."}
        prix = _float(d.get("prix"))
        if not prix or prix < 0.99:
            return {"ok": False, "erreur": "Indique un prix"}
        titre = re.sub(r"\s+", " ", str(d.get("titre") or "")).strip()[:80]
        if len(titre) < 10:
            return {"ok": False, "erreur": "Ajoute un titre"}
        carte = {k: v for k, v in (d.get("carte") or {}).items() if k in self.CHAMPS_CARTE}
        carte["sport"] = carte.get("sport") or self.sport_de(carte)
        r_ = self.reglages_lire()
        exp = r_.get("expedition_ebay") if isinstance(r_.get("expedition_ebay"), dict) else {}
        cp = exp.get("code_postal") or "H2X 1Y4"
        try:
            photos = annonces.photos_ebay(d.get("photos") or [])
        except (RuntimeError, ValueError, OSError) as e:
            return {"ok": False, "erreur": str(e)}
        if not photos:
            return {"ok": False, "erreur": "Ajoute une photo de la carte"}
        sku = d.get("sku") or ("LR-" + secrets.token_hex(4))
        opts = {**annonces.MODELE_DEFAUT, **{k: d[k] for k in annonces.MODELE_DEFAUT if k in d}}
        try:                                          # 29 oct 2026 : publication programmee (ScheduleTime d'eBay)
            debut_utc = annonces.debut_programme(d.get("debut"))
        except ValueError as e:
            return {"ok": False, "erreur": str(e)}
        donnees = {**opts, "carte": carte, "titre": titre, "prix": prix, "description": annonces.texte_html(d.get("description")) or titre, "sku": sku,
                   "debut_utc": debut_utc}
        r = self._ecrire_ebay("annonces.publier", donnees, photos, cp, verifier_seulement=bool(verifier))
        r["photos"] = photos                          # deja chez eBay : renvoyees au 2e tap (pas televersees deux fois)
        r["sku"] = sku
        if not r.get("ok") or verifier:
            return r
        if r.get("item_id"):
            forfaits.compter("annonces_mois")
            champs = {**carte, "titre": titre, "prix_demande": prix, "statut": "Listée", "item_number": r["item_id"], "sku": sku,
                      "photo": photos[0], "cout": _float(d.get("cout"))}
            if d.get("cid"):
                champs["id"] = d["cid"]
            rs_ = self.carte_sauver({k: v for k, v in champs.items() if v not in (None, "")})
            r["achat_lie"] = self._lier_achat_choisi(rs_.get("id"), d.get("achat"))
            with _verrou:
                c = self._db()
                try:
                    c.execute("UPDATE cartes SET debut=? WHERE item_number=?", (debut_utc or _maintenant(), r["item_id"]))
                    c.commit()
                finally:
                    c.close()
            pct = _float(d.get("promotion")) or 0
            r["debut"] = debut_utc
            if pct > 0 and debut_utc:
                # 29 oct 2026 : une annonce programmee n'est pas encore active : la promotion s'ajoute toute seule quand
                # elle passe en ligne (boucle de l'heure)
                # 11 nov 2026 (Mathieu : « la promotion de 2 % n'etait pas appliquee, j'ai du la mettre moi-meme ») : eBay
                # accepte la promotion d'une annonce programmee : on l'essaie TOUT DE SUITE ; refusee, elle attend la mise en ligne
                p = self._ecrire_ebay("annonces.promouvoir", r["item_id"], pct)
                if p.get("ok"):
                    r["promotion"] = p.get("promotion") or pct
                else:
                    self._promo_attente(r["item_id"], pct, debut_utc)
                    r["promotion"] = pct
                    r["promotion_attente"] = True
            elif pct > 0:
                p = self._ecrire_ebay("annonces.promouvoir", r["item_id"], pct)
                r["promotion"] = p.get("promotion") if p.get("ok") else None
                if not p.get("ok"):
                    r.setdefault("avertissements", []).append(p.get("erreur"))
                elif p.get("avertissement"):
                    r.setdefault("avertissements", []).append(p["avertissement"])
            if d.get("memoriser", True):
                self.reglages_sauver({"modele_annonce": {k: opts[k] for k in annonces.MODELE_DEFAUT}})
        return r

    # -- 29 oct 2026 (Mathieu : « le bon shipping policy, 250 g 16 x 23 x 3 cm, promo 2 %, offres, description… et les
    # ceduler sur une vingtaine de jours, une apres l'autre, pour ne pas toutes les mettre en meme temps ») --
    def ebay_politiques(self, force=False):
        """Les politiques d'expedition / retours / paiement du vendeur chez eBay (Business Policies)."""
        import annonces
        if not ebay_compte.statut().get("connecte"):
            return {"ok": False, "erreur": "Compte eBay non connecté"}
        try:
            return annonces.politiques(bool(force))
        except (RuntimeError, OSError) as e:
            return {"ok": False, "erreur": str(e)}

    def _serie_chemin(self):
        import comptes
        return os.path.join(comptes.dossier() or DOSSIER, "serie_annonces.json")

    def serie_candidates(self):
        """Les cartes pretes a publier : en stock (pas sur eBay, pas vendues), avec un titre, un prix et une photo."""
        # 23 nov 2026 (Mathieu : « c'est quand meme long ce processus » ; journal du serveur : 10,0 s pour cet ecran) : on lisait
        # TOUT l'inventaire (les cartes vendues et en ligne aussi, avec leur examen) pour n'en garder que quelques-unes
        out = []
        for c in self.inventaire_liste({"a_programmer": True}) or []:
            if c.get("statut") in ("Vendue", "Listée") or c.get("item_number"):
                continue
            try:
                ph = json.loads(c.get("photos") or "[]") or ([c["photo"]] if c.get("photo") else [])
            except ValueError:
                ph = [c["photo"]] if c.get("photo") else []
            prix = c.get("prix_demande") or (sante.prix_rond(c["valeur"]) if c.get("valeur") else None)
            try:
                orig = json.loads(c.get("photos_orig") or "[]")
            except ValueError:
                orig = []
            out.append({"id": c["id"], "titre": c.get("titre") or ebay_csv.titre_annonce(c), "prix": prix, "photo": c.get("photo"),
                        "cout": c.get("cout"),          # 13 dec 2026 : le prix paye, montre sous la case du prix de vente
                        "nb_photos": len(ph), "emplacement": c.get("emplacement"),
                        # 11 nov 2026 (Mathieu : « le cadre flou n'a pas ete mis autour de celle-ci ») : l'app refait le fond flou
                        # des cartes qui ne l'ont pas encore, avant de les programmer
                        "photos": ph[:2], "orig": orig[:2], "studio_v": c.get("studio_v") or 0,
                        "manque": [m for m, ok in (("prix", bool(prix)), ("photo", bool(ph)), ("titre", len(str(c.get("titre") or "")) >= 10)) if not ok]})
        return {"ok": True, "cartes": out, "modele": __import__("annonces").modele(self.reglages_lire().get("modele_annonce"))}

    def programmees_dates(self):
        """12 nov 2026 (Mathieu : « l'app doit voir qu'il y a deja des annonces en attente et programmer apres la derniere ;
        au bout, recommencer au debut ») : les heures de mise en ligne deja prevues (annonces eBay programmees, a venir)."""
        with _verrou:
            c = self._db()
            try:
                l = [r[0] for r in c.execute("SELECT debut FROM cartes WHERE debut IS NOT NULL AND statut != 'Vendue' AND item_number IS NOT NULL")]
            finally:
                c.close()
        now = datetime.now(timezone.utc)
        out = set()
        for d in l:
            try:
                t = datetime.fromisoformat(str(d).replace("Z", "+00:00"))
            except ValueError:
                continue
            t = t if t.tzinfo else t.replace(tzinfo=timezone.utc)
            if t > now:
                out.add(t.astimezone(timezone.utc).isoformat())
        return {"ok": True, "dates": sorted(out)[:400]}

    def serie_programmer(self, ids, debut, ecart_h=24, modele=None, debuts=None, politiques=None):
        """Programme les cartes choisies sur eBay, une apres l'autre : la 1re a « debut », puis une toutes les ecart_h
        heures. Chaque annonce : titre, prix, photos, description, details, politiques eBay, colis, offres, promotion
        (le modele d'annonce). Tout se fait en arriere-plan ; serie_etat() suit l'avancement."""
        import annonces
        import comptes
        import threading
        from datetime import datetime as _dt, timedelta as _td, timezone as _tz
        st = ebay_compte.statut()
        if not st.get("connecte") or not st.get("ecriture"):
            return {"ok": False, "erreur": "Reconnecte eBay pour publier depuis l'app."}
        e = self.serie_etat()
        if e.get("en_cours"):
            return {"ok": False, "erreur": "Une série est déjà en cours"}
        ids = [int(i) for i in (ids or [])][:200]
        if not ids:
            return {"ok": False, "erreur": "Choisis au moins une carte"}
        # 13 dec 2026 (Mathieu, 12 cartes refusees a la fin : « il faut qu'il sache au debut ; faut pas qu'il fasse tout le
        # processus, puis a la fin ca dit non ») : la limite du forfait se verifie ICI, avant de lancer quoi que ce soit, pour
        # toute la serie. Avant, chaque carte la decouvrait une par une en arriere-plan, et l'ecran disait « refusee par eBay ».
        import forfaits
        if not forfaits.est_pro():
            lim_a = forfaits.LIMITES["annonces_mois"]
            reste_a = lim_a - forfaits.utilise("annonces_mois")
            if reste_a <= 0:
                return {"ok": False, "erreur": str(forfaits.LimiteAtteinte("annonces_mois", lim_a)), "pro_requis": True, "limite": "annonces_mois", "reste": 0}
            if len(ids) > reste_a:
                return {"ok": False, "limite": "annonces_mois", "reste": reste_a,
                        "erreur": f"Ton forfait permet encore {reste_a} annonce{'s' if reste_a > 1 else ''} ce mois-ci : choisis {reste_a} carte{'s' if reste_a > 1 else ''} au plus."}
        try:
            ecart = max(0.25, float(ecart_h or 24))
            t0 = _dt.fromisoformat(str(debut).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            return {"ok": False, "erreur": "Date de départ invalide"}
        if t0.tzinfo is None:
            t0 = t0.replace(tzinfo=_tz.utc)
        heures = [t0 + _td(hours=ecart * i) for i in range(len(ids))]
        # 5 nov 2026 (Mathieu : « une journee entre chaque carte et, au bout du maximum d'eBay, on recommence au debut ») :
        # le calendrier « etale » est calcule dans l'app (une carte par jour sur les 21 jours, puis un 2e tour plus tot
        # dans la journee...) ; ici on verifie chaque heure
        if debuts:
            try:
                hs = [_dt.fromisoformat(str(x).replace("Z", "+00:00")) for x in list(debuts)[:len(ids)]]
            except (TypeError, ValueError):
                return {"ok": False, "erreur": "Calendrier invalide"}
            if len(hs) != len(ids):
                return {"ok": False, "erreur": "Calendrier incomplet"}
            heures = [h if h.tzinfo else h.replace(tzinfo=_tz.utc) for h in hs]
            try:
                for h in heures:
                    annonces.debut_programme(h.isoformat())
            except ValueError as x:
                return {"ok": False, "erreur": str(x)}
        try:
            annonces.debut_programme(min(heures).isoformat())
            annonces.debut_programme(max(heures).isoformat())
        except ValueError as x:
            n_ok = int((_dt.now(_tz.utc) + _td(days=annonces.PROGRAMME_MAX_J) - t0).total_seconds() // (ecart * 3600)) + 1
            return {"ok": False, "erreur": str(x) + (f" : à ce rythme, {max(0, n_ok)} cartes au plus dans cette série" if n_ok < len(ids) else "")}
        r_ = self.reglages_lire()
        mod = annonces.modele(r_.get("modele_annonce"), modele)
        if modele:
            self.reglages_sauver({"modele_annonce": {k: mod[k] for k in annonces.MODELE_DEFAUT}})
        # 11 nov 2026 (Mathieu : « selectionner une policy differente si certaines cartes du lot sont d'une categorie de prix
        # differente ») : {id carte: id de la politique d'expedition eBay} ; sinon celle du modele pour toutes
        pol_c = {}
        for k, v in (politiques or {}).items() if isinstance(politiques, dict) else []:
            try:
                pol_c[int(k)] = str(v or "")[:40]
            except (TypeError, ValueError):
                continue
        plan = [{"id": i, "debut": h.astimezone(_tz.utc).isoformat(), **({"politique_exp": pol_c[i]} if pol_c.get(i) else {})}
                for i, h in zip(ids, heures)]
        etat = {"en_cours": True, "total": len(plan), "faites": 0, "erreurs": [], "plan": plan, "lance_le": _maintenant()}
        self._serie_ecrire(etat)
        compte = comptes.courant()

        verrou_e = threading.Lock()

        def tache():
            # 11 nov 2026 (Mathieu : « c'est long pareil vs une carte ») : 3 annonces a la fois (et leurs photos en parallele)
            from concurrent.futures import ThreadPoolExecutor
            import contextvars
            with comptes.utiliser(compte):
                with ThreadPoolExecutor(max_workers=3) as ex:
                    for f_ in [ex.submit(contextvars.copy_context().run, une, p) for p in plan]:
                        try:
                            f_.result()
                        except Exception:
                            pass
                etat["en_cours"] = False
                etat["fini_le"] = _maintenant()
                self._serie_ecrire(etat)

        def une(p):
            with comptes.utiliser(compte):
                franco = (r_.get("langue") or "fr") != "en"
                if True:
                    c = self.carte_lire(p["id"])
                    err = None
                    if not c:
                        err = "carte introuvable"
                    elif c.get("statut") in ("Vendue", "Listée"):
                        err = "déjà sur eBay ou vendue"
                    else:
                        try:
                            ph = json.loads(c.get("photos") or "[]") or ([c["photo"]] if c.get("photo") else [])
                        except ValueError:
                            ph = [c["photo"]] if c.get("photo") else []
                        titre = (c.get("titre") or ebay_csv.titre_annonce(c) or "")[:80]
                        prix = c.get("prix_demande") or (sante.prix_rond(c["valeur"]) if c.get("valeur") else None)
                        mod_c = dict(mod, politique_exp=p["politique_exp"]) if p.get("politique_exp") else mod
                        if p.get("politique_exp") and not mod_c.get("politique_ret"):
                            mod_c["politique_ret"] = ""
                        desc = annonces.description(c, titre, franco, mod_c["etat"], r_.get("nom_boutique"), mod_c["retours"], mod_c["expedition"])
                        d = {**mod_c, "carte": {k: v for k, v in c.items() if k in self.CHAMPS_CARTE}, "titre": titre, "prix": prix,
                             "description": desc, "photos": ph, "cid": c["id"], "cout": c.get("cout"), "sku": c.get("sku"),
                             "debut": p["debut"], "memoriser": False}
                        try:
                            r = self.annonce_publier(d)
                            if not r.get("ok"):
                                err = r.get("erreur") or "eBay"
                            else:
                                p["item_id"] = r.get("item_id")
                        except Exception as x:
                            err = f"{type(x).__name__} : {x}"
                    with verrou_e:
                        etat["faites"] += 1
                        if err:
                            etat["erreurs"].append({"id": p["id"], "titre": (c or {}).get("titre"), "erreur": str(err)[:200]})
                        self._serie_ecrire(etat)
        threading.Thread(target=tache, daemon=True, name="serie-annonces").start()
        return {"ok": True, **etat}

    def annonce_reviser(self, cid, d):
        """Modifier une annonce deja chez eBay (programmee ou en ligne) : titre, prix, heure de mise en ligne."""
        import annonces
        c = self.carte_lire(cid)
        if not c or not c.get("item_number"):
            return {"ok": False, "erreur": "Cette carte n'a pas d'annonce eBay"}
        d = d or {}
        titre = re.sub(r"\s+", " ", str(d.get("titre") or "")).strip()[:80] or None
        prix = _float(d.get("prix"))
        try:
            debut_utc = annonces.debut_programme(d.get("debut")) if d.get("debut") else None
        except ValueError as e:
            return {"ok": False, "erreur": str(e)}
        if titre is not None and len(titre) < 10:
            return {"ok": False, "erreur": "Ajoute un titre"}
        r = self._ecrire_ebay("annonces.reviser", c["item_number"], titre, prix, debut_utc)
        if r.get("ok"):
            ch = {"id": cid}
            if titre:
                ch["titre"] = titre
            if prix:
                ch["prix_demande"] = prix
            if len(ch) > 1:
                self.carte_sauver(ch)
            if debut_utc:
                cx = self._db()
                try:
                    cx.execute("UPDATE cartes SET debut=? WHERE id=?", (debut_utc, cid))
                    cx.commit()
                finally:
                    cx.close()
        return r

    def serie_etat(self):
        try:
            with open(self._serie_chemin(), encoding="utf-8") as f:
                e = json.load(f)
        except (OSError, ValueError):
            return {"ok": True, "en_cours": False}
        if e.get("en_cours") and str(e.get("lance_le") or "") < (datetime.now() - timedelta(hours=3)).isoformat():
            e["en_cours"] = False                      # redemarrage du serveur pendant une serie
        return {"ok": True, **e}

    def _serie_ecrire(self, e):
        p = self._serie_chemin()
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(e, f, ensure_ascii=False)
        os.replace(p + ".tmp", p)

    # -- 31 oct 2026 (Mathieu : « la promotion de 2 % pour eBay n'a pas fonctionne pour Mercer ») --------------------
    def annonce_promotion(self, cid, pct=None):
        """La promotion eBay d'une carte en vente : son etat chez eBay (pct=None), ou la promouvoir au % choisi."""
        c = self._db()
        try:
            r = c.execute("SELECT item_number, debut FROM cartes WHERE id=?", (int(cid),)).fetchone()
        finally:
            c.close()
        if not r or not r[0]:
            return {"ok": False, "erreur": "Cette carte n'est pas en vente sur eBay"}
        item_id = str(r[0])
        if not ebay_compte.statut().get("connecte"):
            return {"ok": False, "erreur": "Compte eBay non connecté"}
        attente = None
        c = self._db()
        try:
            c.execute(self._PROMOS)
            a = c.execute("SELECT pct, debut, essais FROM promos_attente WHERE item_id=?", (item_id,)).fetchone()
            attente = {"pct": a[0], "debut": a[1], "essais": a[2]} if a else None
        finally:
            c.close()
        if pct is not None:
            pct = _float(pct) or 0
            p = self._ecrire_ebay("annonces.promouvoir", item_id, pct) if pct > 0 else {"ok": True}
            if r[1] and str(r[1]) > datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S") and not (pct > 0 and p.get("ok")):
                self._promo_attente(item_id, pct, r[1])                   # pas encore en ligne et refusee : a la mise en ligne
                return {"ok": True, "item_id": item_id, "attente": {"pct": pct, "debut": r[1], "essais": 0}, "promue": False}
            if not p.get("ok"):
                return {"ok": False, "erreur": p.get("erreur") or "Promotion refusée par eBay"}
            c = self._db()
            try:
                c.execute(self._PROMOS)
                c.execute("DELETE FROM promos_attente WHERE item_id=?", (item_id,))
                c.commit()
            finally:
                c.close()
            attente = None
        s_ = self._ecrire_ebay("annonces.promo_statut", item_id)
        if not s_.get("ok"):
            return {"ok": False, "erreur": s_.get("erreur") or "eBay injoignable"}
        s_["attente"] = attente
        if pct is not None and p.get("avertissement"):
            s_["avertissement"] = p["avertissement"]
        return s_

    _PROMOS = "CREATE TABLE IF NOT EXISTS promos_attente (item_id TEXT PRIMARY KEY, pct REAL, debut TEXT, essais INTEGER DEFAULT 0)"

    def _promo_attente(self, item_id, pct, debut):
        c = self._db()
        try:
            c.execute(self._PROMOS)
            c.execute("INSERT OR REPLACE INTO promos_attente (item_id, pct, debut, essais) VALUES (?,?,?,0)", (str(item_id), pct, debut))
            c.commit()
        finally:
            c.close()

    def promos_attente_appliquer(self):
        """Boucle de l'heure : la promotion des annonces programmees qui sont maintenant en ligne (6 essais au plus)."""
        maint = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        c = self._db()
        try:
            c.execute(self._PROMOS)
            # 11 nov 2026 : les annonces encore programmees sont essayees UNE fois tout de suite (essais = -1 ensuite) ;
            # celles qui sont en ligne, jusqu'a 6 fois
            lst = [dict(x) for x in c.execute("SELECT * FROM promos_attente WHERE debut <= ? OR essais = 0", (maint,))]
        finally:
            c.close()
        faits = 0
        for x in lst:
            futur = str(x["debut"] or "") > maint
            p = self._ecrire_ebay("annonces.promouvoir", x["item_id"], x["pct"])
            c = self._db()
            try:
                if futur and not p.get("ok"):
                    c.execute("UPDATE promos_attente SET essais=-1 WHERE item_id=?", (x["item_id"],))
                elif p.get("ok") or x["essais"] >= 5:
                    c.execute("DELETE FROM promos_attente WHERE item_id=?", (x["item_id"],))
                    faits += 1 if p.get("ok") else 0
                    if not p.get("ok"):
                        print("Promotion programmee abandonnee :", x["item_id"], p.get("erreur"), flush=True)
                else:
                    c.execute("UPDATE promos_attente SET essais=essais+1 WHERE item_id=?", (x["item_id"],))
                c.commit()
            finally:
                c.close()
        return faits

    def ebay_changer_prix(self, item_number, prix):
        r = self._ecrire_ebay("changer_prix", item_number, prix)
        if r.get("ok"):
            with _verrou:
                c = self._db()
                try:
                    c.execute("UPDATE cartes SET prix_demande=? WHERE item_number=?", (r["prix"], str(item_number)))
                    c.execute("UPDATE sante SET fait=1 WHERE item_number=?", (str(item_number),))
                    c.commit()
                finally:
                    c.close()
        return r

    def ebay_prix_lot(self, items):
        """29 oct 2026 (Mathieu : « un moyen rapide de corriger le prix des annonces sur eBay, tres rapide et efficace ») :
        plusieurs prix changes d'un geste (l'ecran « Corriger mes prix »), 4 a la fois. Seul le prix change ; une annonce
        programmee (pas encore en ligne) passe par la revision. -> {ok, faits, resultats:[{item_number, ok, prix, erreur}]}"""
        import contextvars
        from concurrent.futures import ThreadPoolExecutor
        lst = []
        for x in (items or [])[:60]:
            if not isinstance(x, dict):
                continue
            iid, p = str(x.get("item_number") or "").strip(), _float(x.get("prix"))
            if iid and p:
                lst.append((iid, round(p, 2), x.get("id") if x.get("programmee") else None))
        if not lst:
            return {"ok": False, "erreur": "Aucun prix à changer", "faits": 0, "resultats": []}

        def un(t):
            iid, p, cid = t
            try:
                r = self.annonce_reviser(cid, {"prix": p}) if cid else self.ebay_changer_prix(iid, p)
            except Exception as e:                       # jamais une erreur muette
                r = {"ok": False, "erreur": f"{type(e).__name__} : {e}"}
            return {"item_number": iid, "ok": bool(r.get("ok")), "prix": p, "erreur": None if r.get("ok") else str(r.get("erreur") or "eBay")[:160]}
        with ThreadPoolExecutor(max_workers=4) as ex:     # chaque appel garde le compte de l'utilisateur (contexte copie)
            taches = [(contextvars.copy_context(), t) for t in lst]          # copie faite ICI (fil de la requete)
            res = list(ex.map(lambda j: j[0].run(un, j[1]), taches))
        return {"ok": True, "faits": sum(1 for r in res if r["ok"]), "resultats": res}

    # 1er dec 2026 (Mathieu : « le loading arrete quand je sors de l'application ; je reviens, il est encore a la meme place ») : la
    # boucle tournait dans l'app (iOS la met en pause en arriere-plan). Le serveur fait maintenant le travail : l'app lance le lot,
    # puis lit ou il en est ; il continue meme app fermee. Un lot par compte a la fois ; garde 1 h en memoire apres la fin.
    _LOTS_PRIX = {}
    _LOTS_PRIX_VERROU = threading.Lock()

    def ebay_prix_lancer(self, items):
        import contextvars
        import secrets
        lst = []
        for x in (items or [])[:300]:
            if not isinstance(x, dict):
                continue
            iid, p = str(x.get("item_number") or "").strip()[:30], _float(x.get("prix"))
            if iid and p and p > 0:
                lst.append((iid, round(p, 2)))
        if not lst:
            return {"ok": False, "erreur": "Aucun prix à changer"}
        qui = str(comptes.courant() if comptes.MULTI else "local")
        with Api._LOTS_PRIX_VERROU:
            maint = time.time()
            for k in [k for k, v in Api._LOTS_PRIX.items() if v["fini_le"] and maint - v["fini_le"] > 3600]:
                Api._LOTS_PRIX.pop(k, None)
            cours = next((k for k, v in Api._LOTS_PRIX.items() if v["qui"] == qui and not v["fini_le"]), None)
            if cours:
                return {"ok": True, "id": cours, "deja": True}
            jid = secrets.token_urlsafe(9)
            L = Api._LOTS_PRIX[jid] = {"qui": qui, "n": len(lst), "ok": 0, "ko": 0, "i": 0, "item": None, "fini_le": None,
                                       "refus": [], "debut": maint}

        def travail():
            for k, (iid, p) in enumerate(lst):
                L["i"], L["item"] = k, iid
                try:
                    r = self.ebay_changer_prix(iid, p)
                except Exception as e:                   # jamais une erreur muette
                    r = {"ok": False, "erreur": f"{type(e).__name__} : {e}"}
                if r.get("ok"):
                    L["ok"] += 1
                else:
                    L["ko"] += 1
                    L["refus"].append({"item_number": iid, "erreur": str(r.get("erreur") or "eBay")[:160]})
            L["item"], L["fini_le"] = None, time.time()

        ctx = contextvars.copy_context()                  # le compte de l'utilisateur suit le travail
        threading.Thread(target=lambda: ctx.run(travail), daemon=True, name="ebay-prix-lot").start()
        return {"ok": True, "id": jid, "n": len(lst)}

    def ebay_prix_suivi(self, jid=None):
        qui = str(comptes.courant() if comptes.MULTI else "local")
        with Api._LOTS_PRIX_VERROU:
            L = Api._LOTS_PRIX.get(str(jid or ""))
            if L is None and not jid:
                L = next((v for v in sorted(Api._LOTS_PRIX.values(), key=lambda v: -v["debut"]) if v["qui"] == qui), None)
            if not L or L["qui"] != qui:
                return {"ok": False, "inconnu": True}
            return {"ok": True, "n": L["n"], "faits": L["ok"], "refuses": L["ko"], "item": L["item"], "fini": bool(L["fini_le"]),
                    "refus": L["refus"][-20:]}

    def ebay_miser(self, item_id, montant):
        """Mise MAXIMUM sur une enchere. Un tap = une mise ; jamais programmee ni automatique."""
        return self._ecrire_ebay("miser", item_id, montant)

    def ebay_appels(self):
        """Appels eBay du jour (toute l'application) face aux limites, et efficacite du cache."""
        import appels_ebay
        if comptes.MULTI and not self._est_admin():        # 12 nov 2026 (revue) : les chiffres de toute l'app : l'admin seulement
            return {}
        return appels_ebay.resume()

    def ebay_avis_statut(self):
        import ebay_avis
        return ebay_avis.statut()

    def ebay_avis_regler(self, adresse):
        import ebay_avis
        a = str(adresse or "").strip()
        if a and not a.startswith("https://"):
            return {"ok": False, "erreur": "L'adresse doit commencer par https:// (eBay l'exige)"}
        ebay_avis.reglage(a)
        return {"ok": True, **ebay_avis.statut()}

    def ebay_avis_jeton(self):
        """Pour le coller dans developer.ebay.com (bouton Copier) : jamais affiche en clair."""
        import ebay_avis
        return {"ok": True, "jeton": ebay_avis.reglage()["jeton"]}

    def ebay_donnees_test(self, n=20):
        """Lance la creation en arriere-plan (une seule a la fois) ; suivre avec ebay_donnees_test_etat."""
        # 3 nov 2026 (revue de securite) : l'etat de la tache est celui du COMPTE (pas de l'objet partage par tous), et la
        # tache garde le compte (contexte copie)
        import contextvars
        etats = self.__dict__.setdefault("_test_etats", {})
        k = comptes.courant() or "local"
        e = etats.get(k)
        if e and e.get("actif"):
            return {"ok": True, "deja": True, **e}
        etats[k] = e = {"actif": True, "faits": 0, "total": max(1, min(50, int(n or 20))), "creees": 0, "erreurs": []}
        ctx = contextvars.copy_context()

        def tache():
            ctx.run(_tache)

        def _tache():
            try:
                def prog(i, total):
                    e.update(faits=i, total=total)
                r = self._ecrire_ebay("donnees_test", int(n or 20), progression=prog)
                e.update(creees=r.get("creees") or 0, erreurs=r.get("erreurs") or ([r["erreur"]] if r.get("erreur") else []),
                         faits=e["total"])
                if r.get("creees"):
                    s = self.ebay_synchroniser(30)
                    e["synchro"] = {k: s.get(k) for k in ("annonces", "ventes")}
            finally:
                e["actif"] = False
        threading.Thread(target=tache, daemon=True, name="annonces_test").start()
        return {"ok": True, **e}

    def ebay_livraison_us_tests(self):
        """Sandbox : ajoute la livraison vers les E.-U. aux annonces de test deja en ligne."""
        return self._ecrire_ebay("livraison_us_tests")

    def ebay_donnees_test_etat(self):
        return dict((self.__dict__.get("_test_etats") or {}).get(comptes.courant() or "local") or {"actif": False})

    HISTO_JOURS = 729                    # 20 nov 2026 : eBay donne les ventes de 2 ans au plus (Fulfillment getOrders)

    def ebay_synchroniser(self, jours=90):
        """Annonces actives + ventes des `jours` derniers jours, avec les frais reels.
        20 nov 2026 (Mathieu : « a la premiere connexion, aller chercher leurs achats et leurs ventes le plus loin possible ») : la
        1re synchro d'un compte (et une fois pour les comptes deja la) va chercher 2 ans de ventes ; les achats : 90 jours (eBay)."""
        histo = not self.reglages_lire().get("histo_complet_le")
        if histo:
            jours = max(int(jours or 90), self.HISTO_JOURS)
        try:
            annonces = ebay_compte.annonces_actives()
            tout_c = ebay_compte.commandes(int(jours or 90))
            # 18 nov 2026 (Mathieu : « l'acheteur n'a pas paye, remis en vente ») : une vente n'est comptee que PAYEE ; une
            # commande annulee apres coup (acheteur qui ne paie pas) defait la vente deja comptee
            annulees = [v for v in tout_c if v.get("annulee")]
            ventes = [v for v in tout_c if not v.get("annulee") and _payee(v)]
        except (RuntimeError, OSError, ValueError) as e:
            return {"ok": False, "erreur": str(e)}
        # 22 oct 2026 - 2e source (API Trading) : une vente que la nouvelle API n'a pas encore transmise
        # arrive quand meme ; les doublons entre les deux sources sont ecartes dans _maj_ventes.
        trading_ok = True
        try:
            tr_ = ebay_compte.ventes_trading(min(30, int(jours or 30)))
            annulees += [v for v in tr_ if v.get("annulee")]
            ventes += [v for v in tr_ if not v.get("annulee") and _payee(v)]
        except (RuntimeError, OSError, ValueError) as e:
            trading_ok = False
            print(f"[synchro] ventes Trading ignorees : {e}", flush=True)
        a = self._maj_annonces(annonces)
        try:                                     # 31 oct 2026 - les vues de chaque annonce (30 j), si le compte a donne l'acces
            # 20 nov 2026 (revue de lancement : un « HTTP 429 » a chaque synchro, plusieurs par minute) : la limite d'eBay
            # pour les vues est atteinte -> on attend 1 h avant de redemander (les vues bougent lentement)
            if time.time() >= _TRAFIC_PAUSE["jusqu"]:
                self._maj_trafic([x["item_number"] for x in annonces if x.get("item_number")])
        except Exception as e:
            if "429" in str(e):
                _TRAFIC_PAUSE["jusqu"] = time.time() + 3600
            print(f"[synchro] vues des annonces : {e}", flush=True)
        v = self._maj_ventes(ventes)
        try:                                     # 2 dec 2026 - « Livraison que tu as payee » : les etiquettes achetees sur eBay
            if ebay_compte.statut().get("finances"):
                v["etiquettes"] = self._maj_etiquettes(ebay_compte.etiquettes_envoi(min(int(jours or 90), 90)), tout_c)
        except Exception as e:
            print(f"[synchro] etiquettes d'envoi : {e}", flush=True)
        try:
            v["annulees"] = self._defaire_ventes(annulees)
        except Exception as e:
            print(f"[synchro] ventes annulees : {e}", flush=True)
        try:
            a["terminees"] = self._annonces_terminees(a.get("vu"), len(annonces)) if trading_ok else 0
        except Exception as e:
            print(f"[synchro] annonces terminees : {e}", flush=True)
        try:                                     # 25 oct 2026 - le cout d'achat : les achats eBay du compte
            cx = self.couts_depuis_achats()
        except Exception as e:
            cx = {"relies": 0}
            print(f"[synchro] couts depuis les achats eBay : {e}", flush=True)
        try:                                     # 15 nov 2026 - les photos des cartes en vente = celles de l'annonce eBay
            n_ph = self._photos_annonces()
            if n_ph:
                print(f"[synchro] photos d'annonces mises a jour : {n_ph}", flush=True)
        except Exception as e:
            print(f"[synchro] photos des annonces : {e}", flush=True)
        try:                                     # 24 oct 2026 - « mettre des images sur les sold aussi »
            self._photos_vendues(25)
        except Exception as e:
            print(f"[synchro] photos des ventes : {e}", flush=True)
        bilan = {"annonces": a.get("lues"), "nouvelles_annonces": a.get("crees"), "ventes": v.get("nouvelles"),
                 "deja": v.get("deja"), "couts_relies": cx.get("relies"), "achats_ajoutes": cx.get("ajoutes"), "le": _maintenant(),
                 "ventes_jours": int(jours or 90)}
        if histo:
            self.reglages_sauver({"histo_complet_le": _maintenant()})
        ebay_compte.noter_synchro(bilan)
        return {"ok": True, **bilan}

    def _maj_etiquettes(self, etiquettes, lignes_commandes):
        """2 dec 2026 (Mathieu : « aussitot que la connexion est faite, elle override ce que la personne ecrit puis elle met
        exactement la vraie chose » ; la case doit etre « barree et grise ») : le cout de l'etiquette d'envoi achetee sur eBay
        EST l'envoi paye de la vente : il remplace tout montant (tape a la main ou envoi automatique), il est garde dans
        port_ebay (la case se verrouille dans l'app ; carte_sauver ne le change plus) et le profit est refait. Commande de
        plusieurs cartes : partage egal. Etiquette remboursee en entier : la case se deverrouille. Une vente sans etiquette
        eBay (timbre, vieille vente, PayPal) reste libre. Ventes eBay hors consignation. -> nombre de cartes changees."""
        par_cmd = {}
        for v in lignes_commandes or []:
            m = re.match(r"api:([^:]+):", str(v.get("transaction_id") or ""))
            if m and v.get("item_number"):
                par_cmd.setdefault(m.group(1), []).append(str(v["item_number"]))
        total = {}
        for e in etiquettes or []:
            total[e["commande"]] = round(total.get(e["commande"], 0) + float(e["montant"] or 0), 2)    # achat - remboursement
        faits = 0
        with _verrou:
            c = self._db()
            try:
                for cmd, montant in total.items():
                    items = par_cmd.get(cmd)
                    if not items:
                        continue
                    part = round(montant / len(items), 2) if montant > 0 else None
                    for it in items:
                        for cid, pe in c.execute("SELECT id, port_ebay FROM cartes WHERE item_number=? AND statut='Vendue' "
                                                 "AND COALESCE(canal,'eBay')='eBay' AND consignataire_id IS NULL", (it,)).fetchall():
                            if part is None:
                                if pe is None:
                                    continue
                                c.execute("UPDATE cartes SET port_ebay=NULL, port_paye=0 WHERE id=?", (cid,))
                            elif pe is not None and abs(pe - part) < 0.005:
                                continue
                            else:
                                c.execute("UPDATE cartes SET port_ebay=?, port_paye=? WHERE id=?", (part, part, cid))
                            self._profit_juste(c, cid)
                            faits += 1
                c.commit()
            finally:
                c.close()
        return faits

    def ebay_alertes_abonner(self, base_publique, maint=None):
        """2 dec 2026 : abonne le compte eBay aux alertes d'encans (depasse, gagne) ; refait aux 30 jours (eBay peut les oublier)."""
        if not ebay_compte.statut().get("connecte"):
            return {"ok": True, "abonne": False, "raison": "eBay pas connecte"}
        cid = comptes.courant()
        if not cid:
            return {"ok": True, "abonne": False, "raison": "pas de compte"}
        t = maint or time.time()
        if t - float(comptes.info(cid).get("alertes_ebay_t") or 0) < 30 * 86400:
            return {"ok": True, "abonne": False, "raison": "deja"}
        try:
            ok = ebay_compte.abonner_notifications(base_publique)
        except Exception:
            comptes.maj(cid, alertes_ebay_t=t - 29 * 86400)         # un refus d'eBay : on reessaie demain, pas chaque heure
            raise
        if ok:
            comptes.maj(cid, alertes_ebay_t=t)
        return {"ok": True, "abonne": bool(ok)}

    def ebay_alerte_recue(self, n):
        """Un avis d'encan d'eBay, deja lu (ebay_compte.lire_notification), pour le compte courant -> notification iPhone."""
        en = (self.reglages_lire().get("langue") or "fr") == "en"
        titre_c = re.sub(r"\s+", " ", str(n.get("titre") or ""))[:60]
        prix = ""
        if n.get("prix") is not None:
            p = n["prix"]
            dv = "" if (n.get("devise") or "CAD") == "CAD" else " " + str(n.get("devise"))
            prix = (f"${p:,.2f}{dv}" if en else f"{p:,.2f}".replace(",", " ").replace(".", ",") + " $" + dv)
        if n["evenement"] == "OutBid":
            t = "You've been outbid" if en else "Tu t'es fait dépasser"
            x = (f"{titre_c} is now at {prix}. Bid again?" if en else f"{titre_c} : la mise est rendue à {prix}. Tu remises ?") if prix \
                else (f"{titre_c}: bid again?" if en else f"{titre_c} : tu remises ?")
        else:
            t = "Auction won" if en else "Encan gagné"
            x = (f"{titre_c} for {prix}. Pay for it on eBay." if en else f"{titre_c} pour {prix}. Paie-la sur eBay.") if prix \
                else (f"{titre_c}: pay for it on eBay." if en else f"{titre_c} : paie-la sur eBay.")
        return {"ok": True, "appareils": self._push(t, x, {"lien": "#deals"})}

    def guide_donnees(self):
        """25 oct 2026 - pour le guide du hobby : les joueurs les plus recherches (indice de demande SlabCoach)
        et les recrues de la saison (le produit le plus recent du catalogue, ses Young Guns les plus chers)."""
        d = valeurs._charger() or {}
        top = sorted((d.get("joueurs") or {}).items(), key=lambda kv: -float(kv[1] or 0))[:12]
        prods = sorted(catalogue.liste(), key=lambda p: str(p.get("saison") or "") + str(p.get("sortie") or ""), reverse=True)
        recrues, nom_prod = [], None
        for p in prods[:3]:
            try:
                prod = catalogue.charger(p["id"])
            except Exception:
                continue
            se = {x["nom"]: x for x in prod.get("sous_ensembles") or []}
            yg = [c for c in prod.get("cartes") or [] if (se.get(c.get("sous_ensemble")) or {}).get("groupe") == "recrue"
                  and not (se.get(c.get("sous_ensemble")) or {}).get("parallele_de") and c.get("joueur")]
            if not yg:
                continue
            taux = prod.get("_taux") or {}
            cache, vals = {}, {}
            for c in yg:
                v, _m = valeurs.valeur_carte(prod, c["sous_ensemble"], c["joueur"], se, taux, cache)
                if v > vals.get(c["joueur"], (0, ""))[0]:
                    vals[c["joueur"]] = (round(v, 2), c.get("equipe") or "", c["sous_ensemble"], _m)
            recrues = [{"joueur": j, "valeur": v[0], "equipe": v[1], "carte": v[2], "mesuree": v[3]}
                       for j, v in sorted(vals.items(), key=lambda kv: (-kv[1][0], -valeurs.demande(kv[0])))[:10]]
            nom_prod = prod["nom"]
            break
        return {"ok": True, "joueurs": [{"joueur": j, "demande": round(float(v), 2)} for j, v in top], "recrues": recrues, "produit": nom_prod}

    # -- 26 oct 2026 : fiche joueur, alertes, tendances, collection, calendrier (marche.py) ---------------------------
    def joueur_fiche(self, nom):
        try:                                     # 11 nov 2026 : un signal de la communaute (sa fiche ouverte)
            import communaute
            communaute.noter(nom, "fiche")
        except Exception:
            pass
        # 13 nov 2026 (Mathieu : « on devrait TOUJOURS avoir toute l'info » ; « Alexei Semenov BAP ») : le nom nettoye des mots
        # de set colles, et la carriere LNH + quelques lignes de bio pour TOUS les joueurs (actifs ou retraites)
        import nhl
        nom = nhl.nom_propre(nom)
        r = marche.fiche_joueur(self, nom)
        if isinstance(r, dict) and r.get("ok"):
            try:
                r["carriere"] = nhl.carriere(nom)
            except Exception as e:
                print("Carriere joueur : " + repr(e), flush=True)
        if isinstance(r, dict) and r.get("ok") and not comps_permis(self):
            # 10 nov 2026 (comps = admin seulement) : le joueur, ses cartes (tirage, groupe), sa recrue, ses alertes ; sans
            # valeur ni vente ni tendance de prix, ni deal
            for c_ in r.get("cartes") or []:
                c_.pop("valeur", None)
                c_.pop("mesuree", None)
            r.update(ventes=[], points=[], mediane=None, nb_ventes=0, tendance=None, deals=[], demande=None, coupe=True)
            return r
        try:                                            # 5 nov 2026 : son indice de ventes repetees (indices.py)
            import indices
            i = indices.joueur((r or {}).get("joueur") or nom) if isinstance(r, dict) and r.get("ok") else None
            if i:
                r["indice_rs"] = {**{k: i[k] for k in ("v4", "v13", "v52", "n_paires", "n_cartes", "fin", "confiance")}, "points": i["points"][-53:]}
        except Exception as e:
            print("Indice joueur : " + repr(e), flush=True)
        return r

    _RADAR = {}
    RADAR_GARDE_S = 300

    def _pastilles_radar(self, r):
        """19 nov 2026 (Mathieu : « comprendre en 1 seconde, visuellement leger ») : deux petites pastilles sur la photo.
        « Culte » / « Carte cle » (sets tres collectionnes) et la chance de series de l'equipe (series.py) : pour tous
        (21 nov 2026) ; l'effet a la revente reste admin et Platine. Ne touche pas au score SlabIQ."""
        if not isinstance(r, dict):
            return r
        try:
            import sets_cultes
            import series
            import tendance_sortes
            ser = comps_permis(self)
            items = [x for k in ("deals", "petits", "suivis", "pres", "a_la_une", "recherchees") for x in (r.get(k) or []) if isinstance(x, dict)]
            items += [x for k in ("pour_toi", "decouvrir", "chauds", "creux", "chasses", "types", "vendeurs", "cibles")
                      for g in (r.get(k) or []) if isinstance(g, dict) for x in (g.get("annonces") or []) if isinstance(x, dict)]
            for x in items:
                j = x.get("joueur_n") or x.get("joueur")
                hockey = str(x.get("sport") or "hockey") == "hockey"          # les sets cultes et les series : la LNH
                if "culte" not in x:
                    x["culte"] = sets_cultes.info(x.get("titre") or "", j) if hockey else None
                # 21 nov 2026 (Mathieu : « mettre le % des series de l'equipe dans le slab comme dans admin et Platine ») :
                # la chance de series vient du classement public de la LNH : pour tous. L'effet a la revente (« +x % »),
                # lui, est tire de nos ventes : admin et Platine seulement (licence eBay), comme avant.
                # 1er dec 2026 : l'equipe du joueur (« Mon radar » : les cartes de ses equipes, meme sans le nom du club au titre)
                if j and hockey and not x.get("eq"):
                    eq_ = series.equipe_de(j)
                    if eq_:
                        x["eq"] = eq_
                se = series.pour_joueur(j) if (j and hockey) else None
                if se and not ser:
                    se = {k: v for k, v in se.items() if k != "effet"}
                if se:
                    x["series"] = se
                elif "series" in x:
                    x.pop("series", None)
                # 25 nov 2026 (Mathieu : « la tendance par sorte de carte, sur les tuiles du Radar ») : la sorte mesuree de
                # l'annonce (un indice et un %, jamais un prix : pour tous), refaite aux 3 jours sur nos ventes
                if hockey and "tend" not in x:
                    x["tend"] = tendance_sortes.de_titre(x.get("titre") or "", j)
        except Exception as e:
            print("Pastilles radar : " + repr(e), flush=True)
        return r

    # 24 nov 2026 (vitesse du Radar, lu dans le journal : deux « Radar (temps) : 20 s » finis a la meme seconde) : l'accueil et le
    # Radar demandent chacun le meme calcul au meme moment, et un seul serveur faisait donc deux fois les memes recherches
    # eBay. Un seul calcul a la fois par compte : le deuxieme attend le resultat du premier (45 s au plus) et en recoit une
    # copie ; si le premier echoue ou tarde trop, il calcule lui-meme, comme avant.
    _RADAR_UN = {}
    _RADAR_UN_VERROU = threading.Lock()
    RADAR_ATTENTE_S = 45

    def mes_deals(self, frais=False):
        cle = (self.chemin_db, self._cle_tout())
        with Api._RADAR_UN_VERROU:
            e = Api._RADAR_UN.get(cle)
            premier = e is None
            if premier:
                e = Api._RADAR_UN[cle] = (threading.Event(), [])
        if not premier:
            e[0].wait(self.RADAR_ATTENTE_S)
            if e[1]:
                import copy as _copie
                return _copie.deepcopy(e[1][0])
            return self._mes_deals1(frais)
        try:
            r = self._mes_deals1(frais)
            if isinstance(r, dict) and r.get("ok") is not False:
                e[1].append(r)
            return r
        finally:
            with Api._RADAR_UN_VERROU:
                Api._RADAR_UN.pop(cle, None)
            e[0].set()

    def _mes_deals1(self, frais=False):
        r = self._filtrer_provenance(self._mes_deals0(frais))
        r = self._pastilles_radar(r)
        try:
            if not forfaits.est_pro() and not self._est_admin():
                r = self._radar_gratuit(r)
        except Exception as e:
            print("Radar gratuit : " + repr(e), flush=True)
        return self._radar_compter(r)

    # 24 nov 2026 (Mathieu : « pourquoi 99+ dans la page Radar et 11 dans la page d'accueil ? ») : UN seul nombre. Deux causes :
    # 1) le compte de l'accueil oubliait les deux rangees du haut (« A la une » depuis le 19 nov, « Tres recherchees » depuis
    #    aujourd'hui) ; 2) il etait range sous une cle (compte + provenance + forfait) et relu sous une autre (sans le forfait) :
    #    l'accueil retombait sur la longueur de son carrousel (24 au plus). Maintenant : le nombre est compte ICI, a chaque Radar
    #    envoye, sur les memes rangees que l'app (son « Tout » : chaque annonce une fois), avec l'heure du serveur ; l'accueil
    #    relit ce nombre-la, et l'app garde le plus recent des deux (tout_le / nb_deals_le).
    _TOUT_PLATES = ("a_la_une", "recherchees", "deals", "petits")
    _TOUT_GROUPES = ("pour_toi", "types", "chasses", "chauds", "creux", "decouvrir", "vendeurs")

    @staticmethod
    def _radar_tout(r):
        """Le « Tout » du Radar : chaque annonce de chaque rangee, une seule fois (ce que l'app affiche)."""
        vus = set()
        if not isinstance(r, dict):
            return 0
        for k in Api._TOUT_PLATES:
            v = r.get(k) or []
            v = (v.get("annonces") or []) if isinstance(v, dict) else v
            vus.update(str(x.get("item_id")) for x in v if isinstance(x, dict) and x.get("item_id"))
        for k in Api._TOUT_GROUPES:
            for g in r.get(k) or []:
                if isinstance(g, dict):
                    vus.update(str(x.get("item_id")) for x in (g.get("annonces") or []) if isinstance(x, dict) and x.get("item_id"))
        return len(vus)

    def _cle_tout(self):
        import comptes
        return (comptes.courant() or "local") + ":" + ",".join(self._provenance()) + (":pro" if forfaits.est_pro() else ":gratuit")

    def _radar_compter(self, r):
        if not isinstance(r, dict) or not r.get("ok"):
            return r
        try:
            n, le = self._radar_tout(r), round(time.time(), 2)
            if len(self._MES_DEALS_N) > 4000:
                self._MES_DEALS_N.clear()
            self._MES_DEALS_N[self._cle_tout()] = (n, le)
            return {**r, "tout_n": n, "tout_le": le}
        except Exception as e:
            print("Radar (total) : " + repr(e), flush=True)
            return r

    # 19 nov 2026 (Mathieu : « quand je cherche Gridin dans le Radar je ne trouve rien, mais sur eBay oui ; ca doit etre le cas
    # de plusieurs joueurs » ; « si l'utilisateur cherche un joueur, toutes ses cartes qui entrent dans notre bareme doivent
    # sortir cotees et etre enregistrees pour les autres utilisateurs, pour ne pas payer deux fois les credits ») : la
    # recherche du Radar ne filtre plus seulement les cartes deja chargees ; elle cherche aussi sur eBay (prix fixe et encans),
    # note chaque carte (SlabIQ) et garde ce qui passe le bareme du Radar. Une recherche sert tout le monde : la reponse
    # d'eBay est dans le cache partage (appels_ebay, des heures) et la liste notee reste RECH_S en memoire ; les cartes A et
    # A+ entrent dans la vitrine (« A la une » de tous). Admin et Platine : la valeur des ventes deja en cache (aucun credit).
    RECH_S = 1800
    _RECH = {}
    _RECH_VERROU = threading.Lock()

    def radar_chercher(self, q):
        q = re.sub(r"\s+", " ", str(q or "")).strip()[:60]
        if len(re.sub(r"[^\w]", "", q)) < 3:
            return {"ok": True, "q": q, "annonces": []}
        try:
            permis = forfaits.est_pro() or self._est_admin()
        except Exception:
            permis = False
        if not permis:
            # 21 nov 2026 (Mathieu : « 20 recherches max par semaine dans le Radar » en Gratuit ; avant : aucune)
            try:
                forfaits.verifier("radar_semaine")
            except forfaits.LimiteAtteinte as e:
                return {"ok": False, "pro": True, "limite": True, "erreur": str(e), "q": q, "annonces": []}
            forfaits.compter("radar_semaine")
        pays = self._pays_radar()
        k = (" ".join(unicodedata.normalize("NFKD", q).encode("ascii", "ignore").decode().lower().split()), pays)
        e = Api._RECH.get(k)
        if e and time.time() - e[0] < Api.RECH_S:
            base = e[1]
        else:
            try:
                base = self._radar_annonces(q, None, None, None, limite=300)
            except Exception as ex:
                print("Recherche Radar : " + repr(ex)[:160], flush=True)
                return {"ok": False, "q": q, "annonces": [], "erreur": "eBay ne répond pas en ce moment"}
            for x in base:                       # le joueur se lit dans le titre (« gridin » -> Matvei Gridin) : la bonne note
                x.pop("joueur", None)
            try:
                score_slab.annoter_lot(base)
            except Exception as ex:
                print("Recherche Radar (notes) : " + repr(ex)[:120], flush=True)
            try:
                import vitrine
                vitrine.ajouter([dict(x) for x in base])
            except Exception as ex:
                print("Recherche Radar (vitrine) : " + repr(ex)[:120], flush=True)
            with Api._RECH_VERROU:
                if len(Api._RECH) > 400:
                    for z in sorted(Api._RECH, key=lambda z: Api._RECH[z][0])[:200]:
                        Api._RECH.pop(z, None)
                Api._RECH[k] = (time.time(), base)
        prof = {}
        try:
            prof = self.deals_profil_lire() or {}
        except Exception:
            pass
        _pm = _float(prof.get("prix_min")) if isinstance(prof, dict) else None
        _iq = prof.get("iq_min") if isinstance(prof, dict) else None
        cp = comps_permis(self)
        l = []
        for x in base:
            x = dict(x)
            # une recherche choisie : toutes ses cartes du bareme (B et plus, ou la note minimum choisie ; jamais une base,
            # jamais sous 10 $ ou son minimum) ; chacune avec sa lettre
            # 19 nov 2026 (Mathieu, une Sittler Hockey Heroes Clear Cut a 7 $ : « pas une carte recherchee ca ») : la recherche suit
            # EXACTEMENT le bareme du Radar (A- et plus, A et plus a prix fixe sans comps, 30 $ et plus ou le minimum choisi)
            if not Api._radar_digne(x, _pm, _iq, not cp):
                continue
            try:
                self._frais_reels(x, pays, self._province())
            except Exception:
                pass
            if cp:
                v = self._valeur_en_cache(x)
                if v:
                    x["valeur"], x["n"] = round(v[0], 2), v[1]
                    if x.get("total"):
                        x["rabais"] = round(100 * (1 - x["total"] / v[0]))
            x["recherche"] = True
            x.setdefault("joueur_n", x.get("joueur"))
            l.append(x)
        l.sort(key=lambda x: (-(x.get("score") or 0), 0 if x.get("encan") else 1, str(x.get("fin") or "")))
        r = self._pastilles_radar({"ok": True, "q": q, "a_la_une": l})
        return {"ok": True, "q": q, "annonces": r.get("a_la_une") or [], "trouvees": len(base)}

    # 13 nov 2026 (Mathieu : « limiter le Radar en mode gratuit pour donner envie d'aller Pro ; le gratuit doit donner un
    # accrochage et ne pas vraiment laisser le choix ») : en Gratuit (apres l'essai), le Radar trouve TOUT comme en Pro, mais
    # montre seulement RADAR_GRATUIT cartes : sa meilleure (la preuve que SlabIQ trouve de bonnes cartes) et quelques
    # cartes ordinaires. Les meilleures (score SlabIQ 75 et plus) restent en vue, floues et verrouillees : on voit leur score
    # et combien il y en a, jamais leur titre, leur prix ni leur lien (rien a contourner : le serveur ne les envoie pas).
    # 21 nov 2026 (Mathieu : « c'est trop peu ») : 15 cartes au lieu de 6, dont ses 3 meilleures au lieu d'une seule
    RADAR_GRATUIT, RADAR_GRATUIT_SEUIL, RADAR_GRATUIT_VERROUS, RADAR_GRATUIT_TOP = 15, 75, 30, 3

    def _radar_gratuit(self, r):
        import hashlib
        if not isinstance(r, dict) or not r.get("ok"):
            return r
        secs = ("pour_toi", "decouvrir", "chauds", "creux", "chasses", "types", "vendeurs", "cibles")
        tous = {}
        for x in list(r.get("deals") or []) + list(r.get("a_la_une") or []) + list(r.get("recherchees") or []) + list(r.get("petits") or []) + [y for k in secs for g in (r.get(k) or [])
                                                                              for y in ((g or {}).get("annonces") or [])]:
            if isinstance(x, dict) and x.get("item_id") and x["item_id"] not in tous:
                tous[x["item_id"]] = x
        l = sorted(tous.values(), key=lambda x: -(x.get("score") or 0))
        nt = self.RADAR_GRATUIT_TOP
        vis = l[:nt] + [x for x in l[nt:] if (x.get("score") or 0) < self.RADAR_GRATUIT_SEUIL][:self.RADAR_GRATUIT - nt]
        vis_ids = {x["item_id"] for x in vis}
        verrous = [x for x in l if x["item_id"] not in vis_ids][:self.RADAR_GRATUIT_VERROUS]
        ver_ids = {x["item_id"] for x in verrous}

        def bout(x):
            if x["item_id"] in vis_ids:
                return x
            if x["item_id"] not in ver_ids:
                return None
            return {"item_id": "L" + hashlib.sha1(str(x["item_id"]).encode()).hexdigest()[:12], "verrou": True, "score": x.get("score"),
                    "photo": x.get("photo"), "encan": bool(x.get("encan")), "fin": x.get("fin")}

        def filtre(lst):
            return [y for y in (bout(x) for x in lst or [] if isinstance(x, dict) and x.get("item_id")) if y]
        out = dict(r)
        out["deals"] = filtre(r.get("deals"))
        out["petits"] = filtre(r.get("petits"))
        out["a_la_une"] = filtre(r.get("a_la_une"))
        out["recherchees"] = filtre(r.get("recherchees"))
        for k in secs:
            out[k] = [dict(g, annonces=filtre(g.get("annonces"))) if isinstance(g, dict) else g for g in (r.get(k) or [])]
        out["gratuit"] = {"trouvees": len(l), "visibles": len(vis), "verrouillees": len(l) - len(vis),
                          "meilleures": sum(1 for x in l if (x.get("score") or 0) >= self.RADAR_GRATUIT_SEUIL),
                          "seuil": self.RADAR_GRATUIT_SEUIL}
        return out

    def _provenance(self):
        p = self.reglages_lire().get("provenance")
        p = [str(x).upper() for x in p] if isinstance(p, list) else []
        p = [x for x in p if x in ("CA", "US")]
        return p or ["CA", "US"]

    @staticmethod
    def _requete_vendues(titre, c, q):
        """15 nov 2026 (Mathieu : « le texte de recherche n'est pas bon » : « skybox metal universe pmg scott red » ramenait la
        Scott MORROW) : le lien « Voir les ventes sur eBay » est lu par une personne : le nom COMPLET du joueur, l'annee et le
        numero de la carte, en plus des mots de la carte."""
        import cartes_match
        mots = str(q or "").split()
        j = str(cartes_match.joueur_du_titre(titre or "") or c.get("joueur") or "").lower().split()
        an = str(c.get("annee") or "")
        num = str(c.get("num") or "")
        tout = ([an] if an and an not in mots else []) + [w for w in j if w not in mots] + mots + ([num] if num and num not in mots else [])
        vus, out = set(), []
        for w in tout:
            if w and w not in vus:
                vus.add(w)
                out.append(w)
        return " ".join(out)[:100]

    ENCAN_SANS_MISE_MAX = 20.0          # $ : un encan sans mise qui demande plus que ca n'est pas montre

    @staticmethod
    def _encan_douteux(x, maint=None):
        """15 nov 2026 (Mathieu : « 95 % du temps, une enchere sans mise qui a deja un gros prix, ce n'est pas bon signe ;
        on devrait pouvoir enlever les 0 bids ») : un encan sans aucune mise dont le prix de depart depasse 20 $, ou un encan
        deja fini (« Ended » dans le Radar), n'est pas montre."""
        if not isinstance(x, dict) or not x.get("encan"):
            return False
        try:
            fin = datetime.fromisoformat(str(x.get("fin")).replace("Z", "+00:00")).timestamp() if x.get("fin") else None
        except ValueError:
            fin = None
        if fin and fin < (maint or time.time()):
            return True
        m = x.get("mises")
        try:
            m = int(m) if m not in (None, "") else None
        except (TypeError, ValueError):
            m = None
        return m == 0 and float(x.get("total") or 0) > Api.ENCAN_SANS_MISE_MAX

    def _filtrer_provenance(self, r):
        """11 nov 2026 : seulement les cartes expediees des pays choisis (une annonce sans pays connu reste).
        15 nov 2026 : et jamais un encan fini ni un encan sans mise a gros prix de depart (_encan_douteux)."""
        prov = self._provenance()
        if not isinstance(r, dict):
            return r
        maint = time.time()
        tous_pays = set(prov) >= {"CA", "US"}
        ok = lambda x: not Api._encan_douteux(x, maint) and (tous_pays or not str(x.get("lieu") or "").strip() or str(x.get("lieu")).upper()[:2] in prov)
        if tous_pays:                                # rien a filtrer (aucun encan douteux) : la reponse telle quelle
            items = [x for k in ("deals", "petits", "a_la_une", "recherchees") for x in (r.get(k) or []) if isinstance(x, dict)]
            items += [x for k in ("pour_toi", "decouvrir", "chauds", "creux", "chasses", "types", "vendeurs", "cibles")
                      for g in (r.get(k) or []) if isinstance(g, dict) for x in (g.get("annonces") or []) if isinstance(x, dict)]
            if not any(Api._encan_douteux(x, maint) for x in items):
                return r
        out = dict(r)
        for k in ("deals", "petits", "a_la_une", "recherchees"):
            if isinstance(out.get(k), list):
                out[k] = [x for x in out[k] if not isinstance(x, dict) or ok(x)]
        for k in ("pour_toi", "decouvrir", "chauds", "creux", "chasses", "types", "vendeurs", "cibles"):
            if isinstance(out.get(k), list):
                gs = []
                for g in out[k]:
                    if isinstance(g, dict) and isinstance(g.get("annonces"), list):
                        avant = len(g["annonces"])
                        g = dict(g, annonces=[x for x in g["annonces"] if ok(x)])
                        if avant and not g["annonces"]:
                            continue
                    gs.append(g)
                out[k] = gs
        out["provenance"] = prov
        return out

    def _mes_deals0(self, frais=False):
        """12 nov 2026 (Mathieu : « tout est ultralent dans le Radar ; ca doit etre beaucoup plus rapide ») : le Radar refait
        des dizaines de recherches eBay ; le meme Radar (meme compte, meme profil, memes prix cibles, meme pays, meme vue) est
        garde 5 min. Changer son profil, un prix cible ou le pays change la cle : le Radar se refait tout de suite.
        frais=True (tirer pour rafraichir) le refait quand meme."""
        import hashlib
        try:
            c = marche._cx(self)
            try:
                al = c.execute("SELECT id, q, prix_max FROM alertes WHERE actif=1 ORDER BY id DESC LIMIT 25").fetchall()
            finally:
                c.close()
            ch = self.chasses_liste().get("chasses") or []
            cle = (comptes.courant() or "local") + ":" + hashlib.md5(json.dumps(
                [[tuple(a) for a in al], self.deals_profil_lire(), self.reglages_lire().get("pays"), self._province(), self._est_admin(), vue_simulee(), ch,
                 [self.reglages_lire().get(k) for k in ("budget_mois", "objectif")], "score-v9"],                         # 18 nov 2026 : prix fixe A- (Pro) ; 16 nov 2026 : Radar a neuf (bareme A+ a E, petits vendeurs filtres, noms)
                sort_keys=True, default=str).encode()).hexdigest()
        except Exception:
            cle = None
        g = (Api._RADAR.get(cle) or self._radar_disque(cle)) if cle else None
        age = time.time() - g[0] if g else None
        if g and not frais and age < self.RADAR_GARDE_S:
            return {**g[1], "garde_s": int(age)}
        # 12 nov 2026 (« ca bloque sur Checking eBay for you ») : un Radar deja fait (moins de 6 h) s'affiche TOUT DE SUITE et le
        # nouveau se calcule a cote (un seul calcul a la fois par Radar) ; le prochain affichage le montre. Pas en vue simulee
        # (la tache de fond ne sait pas que l'admin regarde comme un utilisateur) : la, on calcule tout de suite.
        if g and not frais and age < 6 * 3600 and self.RADAR_GARDE_S:
            if cle not in Api._RADAR_EN_COURS and not vue_simulee():
                Api._RADAR_EN_COURS.add(cle)
                import contextvars
                ctx = contextvars.copy_context()

                def fond():
                    try:
                        self._radar_garder(cle, self._mes_deals_calcul())
                    except Exception as e:
                        print("Radar (fond) : " + repr(e), flush=True)
                    finally:
                        Api._RADAR_EN_COURS.discard(cle)
                threading.Thread(target=lambda: ctx.run(fond), daemon=True).start()
            return {**g[1], "garde_s": int(age), "maj_en_cours": True}
        r = self._mes_deals_calcul()
        # eBay lent ou en panne : le dernier bon Radar plutot qu'un ecran vide
        if g and r.get("partiel") and self._radar_n(r) < self._radar_n(g[1]) // 2:
            return {**g[1], "garde_s": int(age), "ebay_lent": True}
        self._radar_garder(cle, r)
        return r

    _RADAR_EN_COURS = set()

    @staticmethod
    def _radar_n(r):
        return sum(len(g.get("annonces") or []) for k in ("pour_toi", "decouvrir", "chauds", "creux", "chasses", "types", "vendeurs", "cibles")
                   for g in (r.get(k) or [])) + len(r.get("deals") or []) + len((r.get("petits") or {}).get("annonces") or [] if isinstance(r.get("petits"), dict) else r.get("petits") or [])

    @staticmethod
    def _radar_chemin(cle):
        d = os.path.join(DOSSIER, "radar_garde")
        return d, os.path.join(d, re.sub(r"[^A-Za-z0-9_-]", "_", cle)[:120] + ".json")

    def _radar_disque(self, cle):
        """12 nov 2026 (Mathieu : « pourquoi on n'a pas de memoire pour ne pas toujours tout recharger ? ») : le dernier Radar de
        chaque compte est aussi garde sur le disque du serveur : une mise a jour (redemarrage) ne le perd plus."""
        if not self.RADAR_GARDE_S:
            return None
        try:
            with open(self._radar_chemin(cle)[1], encoding="utf-8") as f:
                g = json.load(f)
            Api._RADAR[cle] = (float(g["le"]), g["r"])
            return Api._RADAR[cle]
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _radar_garder(self, cle, r):
        """Un Radar complet est garde 5 min ; un Radar partiel (une recherche trop lente) aussi, mais il est refait apres 2 min."""
        # 13 nov 2026 (Mathieu : « juste etre sur qu'on ne les manquera pas ») : chaque encan qu'un Radar Pro trouve est aussi
        # propose au chasseur admin (il le juge a son prochain tour, avec ses ventes) : le Radar admin voit tout ce que le Pro voit
        try:
            import deals as _dl
            _dl.proposer([a for k, v in (r or {}).items() if k in ("pour_toi", "decouvrir", "chauds", "creux", "chasses", "types", "vendeurs", "cibles", "petits", "deals")
                          for a in ((v.get("annonces") or []) if isinstance(v, dict) else
                                    [y for g in (v or []) for y in ((g.get("annonces") or []) if isinstance(g, dict) and "annonces" in g else [g])])])
        except Exception as e:
            print("Radar -> chasseur : " + repr(e)[:200], flush=True)
        if not cle or not (r or {}).get("ok") or not self.RADAR_GARDE_S:
            return
        # 13 nov 2026 (memoire depassee chez Render) : 500 Radars gardes en memoire (souvent 1 Mo chacun) -> 40 au plus, les
        # plus vieux sortent d'abord (la copie sur disque reste : il s'affiche quand meme tout de suite)
        if len(Api._RADAR) >= 40:
            for k_ in sorted(Api._RADAR, key=lambda k: Api._RADAR[k][0])[:len(Api._RADAR) - 39]:
                Api._RADAR.pop(k_, None)
        Api._RADAR[cle] = (time.time() - (self.RADAR_GARDE_S - 120 if r.get("partiel") else 0), r)
        try:
            d, ch = self._radar_chemin(cle)
            os.makedirs(d, exist_ok=True)
            tmp = ch + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"le": Api._RADAR[cle][0], "r": r}, f, default=str)
            os.replace(tmp, ch)
            if random.random() < 0.03:                # menage : les Radars de plus de 2 jours (profils changes depuis)
                for n in os.listdir(d):
                    f_ = os.path.join(d, n)
                    if time.time() - os.path.getmtime(f_) > 2 * 86400:
                        os.remove(f_)
        except (OSError, TypeError, ValueError) as e:
            print("Radar (disque) : " + repr(e), flush=True)

    def _mes_deals_calcul(self):
        """10 nov 2026 (Mathieu : « on doit trouver des deals quand meme », lancement 100 % legal) : le Radar. Les annonces eBay
        de la MEME carte que chaque prix cible (son prix decide), ses joueurs dans son budget, ses vendeurs, les sets qu'il
        chasse, les joueurs en feu, « a decouvrir ». Montrees telles quelles : aucun jugement de prix (licence eBay).
        10 nov 2026 (« Erreur du serveur » sur le Radar) : chaque recherche tourne a part, en parallele, avec une limite de
        temps ; une recherche qui echoue (quelle que soit l'erreur) laisse sa case vide sans faire tomber l'ecran."""
        import contextvars
        import cartes_match
        from concurrent.futures import ThreadPoolExecutor, wait
        t0 = time.time()
        # 24 nov 2026 (vitesse : un Radar de 29 s juste apres un push, 8 a 30 s dans la journee) : le temps de chaque etape,
        # ecrit dans le journal quand le Radar prend 4 s et plus (« Radar (temps) : ... »), et les 3 recherches les plus lentes
        _tm, _td = [("debut", t0)], {}

        def _marque(nom):
            _tm.append((nom, time.time()))
        c = marche._cx(self)
        try:
            al = marche._dicts(c.execute("SELECT id, q, prix_max FROM alertes WHERE actif=1 ORDER BY id DESC LIMIT 25"))
        finally:
            c.close()
        prof = self.deals_profil_lire()
        # 17 nov 2026 (audit, un debutant a 50 $ par mois) : sans maximum choisi pour le Radar, le budget du mois du questionnaire
        # sert de plafond par carte (une Young Guns de Bedard a 600 $ n'a rien a faire dans un Radar de 50 $ par mois)
        if not prof.get("prix_max"):
            try:
                _rg = self.reglages_lire()
                _bm = float(_rg.get("budget_mois") or 0)
                if 0 < _bm < 1300 and _rg.get("objectif") == "collection" and not self._est_admin(reel=True):
                    prof = {**prof, "prix_max": _bm}
            except Exception:
                pass
        pays = self.reglages_lire().get("pays") or "CA"
        fav = [f for f in (prof.get("favoris") or []) if isinstance(f, str) and f.strip()][:self.RADAR_MAX_JOUEURS if forfaits.est_pro() or self._est_admin() else 3]
        vendeurs = [v for v in (prof.get("vendeurs") or []) if v][:3]
        try:
            chasses_l = self.chasses_liste()["chasses"][:self.CHASSES_MAX_PRO]
        except Exception:
            chasses_l = []
        erreurs = []

        def une_alerte(a):
            res = ebay_compte.rechercher(a["q"], categorie=CATEGORIE_CARTES, limite=100, fond=False) or []
            res += ebay_compte.rechercher(a["q"], categorie=CATEGORIE_CARTES, limite=50, fond=False, encheres=True) or []
            _c, memes, _e = cartes_match.filtrer(a["q"], res)
            vus, l = set(), []
            pm = _float(a.get("prix_max")) or 0
            for x in memes:
                tot = round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2)
                iid = str(x.get("item_id") or "")
                if not tot or iid in vus or tot > pm:
                    continue
                vus.add(iid)
                l.append({"item_id": iid, "titre": x.get("titre"), "total": tot, "photo": x.get("photo"), "url": x.get("url"), "lieu": x.get("lieu"),
                          "encan": bool(x.get("encan")), "fin": x.get("fin"), "mises": x.get("mises"), "alerte_id": a["id"],
                          "q": a["q"], "prix_max": a["prix_max"], "sous_pct": round(100 * (1 - tot / pm)) if pm else 0})
            return l

        def un_vendeur(v):
            l = []
            for ench in (False, True):
                l += ebay_compte.rechercher("", categorie=CATEGORIE_CARTES, limite=24, fond=False, encheres=ench,
                                            recentes=not ench, flux=True, vendeurs=[v]) or []
            vus_v, ann = set(), []
            for x in l:
                iid = str(x.get("item_id") or "")
                if not iid or iid in vus_v:
                    continue
                vus_v.add(iid)
                ann.append({"item_id": iid, "titre": x.get("titre"), "total": round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2),
                            "photo": x.get("photo"), "url": x.get("url"), "encan": bool(x.get("encan")), "fin": x.get("fin"), "mises": x.get("mises"),
                            "lieu": x.get("lieu")})
            return {"vendeur": v, "annonces": ann[:24]}

        # 11 nov 2026 (Mathieu : « juste 80 cartes dans le Radar ? ») : chaque recherche eBay rapporte deja jusqu'a 200 annonces
        # (meme cout) ; on en garde beaucoup plus qu'avant (24 -> 60 par joueur, 12 -> 30 pour les rangees automatiques)
        # 16 nov 2026 (Mathieu : « impossible qu'il y ait juste 40 cartes dans le Radar ») : le filtre de qualite (B et plus)
        # passait APRES la coupe a 30-60 annonces (les encans qui finissent d'abord, souvent des bases) : il ne restait presque
        # rien. On garde maintenant toutes les annonces trouvees (meme cout eBay) ; la coupe se fait apres le filtre (« _cap »)
        # 19 nov 2026 (Mathieu : « pourquoi pas de meilleures cartes plus cheres ? elles arretent toutes a 100 ») : les recherches
        # Decouvrir / En feu / En creux n'ont plus de plafond de 100 $ (au test sur des ventes jamais vues, les A- de plus de
        # 100 $ ont garde leur valeur 64,9 % du temps contre 59,8 % sous 100 $) ; le budget choisi par l'utilisateur reste
        def un_joueur(f, budget_defaut=None, limite=60):
            l = self._radar_annonces(f, prof.get("collectionne"), prof.get("prix_min"), prof.get("prix_max") or budget_defaut,
                                     limite=limite if not Api.RADAR_FILTRE else 300)
            eq = Api.equipe_fav(f)
            if eq:                               # 15 nov 2026 : une equipe (pas de pastilles de joueur)
                return {"joueur": f, "equipe": eq["nom"], "annonces": l, "n": len(l), "pastilles": [], "indice": None, "semaine": None,
                        "_cap": limite}
            return {"joueur": f, "annonces": l, "n": len(l), "_cap": limite, **self._pastilles_joueur(f)}

        taches = [("alerte", a, lambda a=a: une_alerte(a)) for a in al]
        taches += [("vendeur", v, lambda v=v: un_vendeur(v)) for v in vendeurs]
        taches += [("joueur", f, lambda f=f: un_joueur(f)) for f in fav]
        taches += [("chasse", ch, lambda ch=ch: self._radar_une_chasse(ch, prof)) for ch in chasses_l]
        types_l = [k for k in (prof.get("collectionne") or []) if k in self.RADAR_TYPES][:4]
        taches += [("type", k, lambda k=k: self._radar_type(k, prof)) for k in types_l]
        decouvrir_noms = []
        if not al and not fav and not vendeurs and not types_l:
            try:
                decouvrir_noms = [x["nom"] for x in self._radar_top(4)]
            except Exception as e:
                erreurs.append("decouvrir : " + repr(e)[:120])
        taches += [("decouvrir", n, lambda n=n: un_joueur(n, None, 30)) for n in decouvrir_noms]
        try:
            import indice_joueurs
            deja = set(fav) | set(decouvrir_noms)
            chauds_noms = [x["nom"] for x in indice_joueurs.top(8, "en_feu", actifs=True) if x["nom"] not in deja][:4]
        except Exception:
            chauds_noms = []
        taches += [("chaud", n, lambda n=n: un_joueur(n, None, 30)) for n in chauds_noms]
        # 11 nov 2026 (Mathieu : « un tres bon jeune joueur en periode difficile, c'est un bon moment pour acheter ») : les
        # jeunes talents EN CREUX ou qui en sortent (stats LNH publiques, jamais un prix) ; « a surveiller », jamais « achete »
        try:
            import indice_joueurs
            deja2 = deja | set(chauds_noms)
            l_cx = indice_joueurs.top(12, "rebond", actifs=True) + indice_joueurs.top(12, "en_creux", actifs=True)
            creux_noms = [x["nom"] for x in l_cx if x["nom"] not in deja2][:3]
        except Exception:
            creux_noms = []
        taches += [("creux", n, lambda n=n: un_joueur(n, None, 30)) for n in creux_noms]
        taches.append(("petits", "tous", lambda: self._radar_petits(prof)))
        resultats, msgs = {}, []
        _marque("preparation")
        if taches:
            ex = ThreadPoolExecutor(max_workers=8)
            futurs = {}

            def _chrono(fn, nom):
                def f():
                    d0 = time.time()
                    try:
                        return fn()
                    finally:
                        _td[nom] = round(time.time() - d0, 1)
                return f
            for k, cle, fn in taches:
                ctx = contextvars.copy_context()          # le compte courant suit chaque recherche (quota par compte)
                futurs[ex.submit(ctx.run, _chrono(fn, f"{k} {cle if isinstance(cle, str) else ''}".strip()))] = (k, id(cle) if isinstance(cle, dict) else cle)
            fait, pas_fait = wait(list(futurs), timeout=max(5.0, float(os.environ.get("LR_RADAR_DELAI_S") or 15) - (time.time() - t0)))
            for fu in fait:
                k, cle = futurs[fu]
                try:
                    resultats[(k, cle)] = fu.result()
                except Exception as e:
                    erreurs.append(f"{k} {cle if not isinstance(cle, int) else ''} : {repr(e)[:160]}")
                    if isinstance(e, RuntimeError) and not msgs:
                        msgs.append(str(e)[:160])          # un message clair (ex. le quota eBay du compte), montre si rien d'autre
                    resultats[(k, cle)] = e
            for fu in pas_fait:
                k, cle = futurs[fu]
                erreurs.append(f"{k} {cle if not isinstance(cle, int) else ''} : trop long")
            ex.shutdown(wait=False, cancel_futures=True)
        _marque("recherches")
        out, groupes, a_la_une, recherchees = [], [], [], []
        for a in al:
            r = resultats.get(("alerte", id(a)))
            if isinstance(r, list):
                out += r
                groupes.append({**a, "n": len(r)})
            else:
                groupes.append({**a, "n": 0, "erreur": str(r)[:120] if isinstance(r, Exception) else "trop long"})
        out.sort(key=lambda x: (-x["sous_pct"], x["total"]))
        vend = [r for v in vendeurs for r in [resultats.get(("vendeur", v))] if isinstance(r, dict)]
        pour_toi = [r if isinstance(r, dict) else {"joueur": f, "annonces": [], "erreur": "indisponible"} for f in fav for r in [resultats.get(("joueur", f))]]
        chasses = [r for ch in chasses_l for r in [resultats.get(("chasse", id(ch)))] if isinstance(r, dict)]
        types = [r for k in types_l for r in [resultats.get(("type", k))] if isinstance(r, dict)]
        decouvrir = [r for n in decouvrir_noms for r in [resultats.get(("decouvrir", n))] if isinstance(r, dict) and r["annonces"]]
        chauds = [r for n in chauds_noms for r in [resultats.get(("chaud", n))] if isinstance(r, dict) and r["annonces"]]
        creux_l = [r for n in creux_noms for r in [resultats.get(("creux", n))] if isinstance(r, dict) and r["annonces"]]
        for g in creux_l:
            try:
                g["creux"] = (indice_joueurs.indice(g["joueur"]) or {}).get("creux")
            except Exception:
                pass
        r_p = resultats.get(("petits", "tous"))
        petits = (r_p or {}).get("annonces") or [] if isinstance(r_p, dict) else []
        chauds_creux = chauds + creux_l + ([{"annonces": petits}] if petits else [])
        for x in out + [y for g in pour_toi + decouvrir + chauds_creux + chasses + types for y in g.get("annonces") or []] \
                + [y for v in vend for y in v.get("annonces") or []]:
            try:
                self._frais_reels(x, pays, self._province())
            except Exception:
                pass
        _marque("frais")
        # 10 nov 2026 : le Score SlabCoach (le modele appris : titre sans le joueur + donnees publiques ; jamais le prix)
        score_slab.annoter_lot(out + [y for g in pour_toi + decouvrir + chauds_creux + chasses + types for y in g.get("annonces") or []]
                               + [y for v in vend for y in v.get("annonces") or []])
        _marque("scores")
        # 16 nov 2026 (Mathieu : « dire que SlabCoach x SlabIQ s'adapte a son utilisateur ; faire en sorte que ce soit le
        # cas ») : le score reste UN seul chiffre (le meme pour tout le monde) ; ce qui s'adapte, c'est l'ordre et le pourquoi :
        # ses joueurs suivis, les sortes de cartes qu'il collectionne et son budget poussent une annonce plus haut dans SON
        # Radar, avec la raison (« pour_moi »)
        try:
            self._pour_moi(out + [y for g in pour_toi + decouvrir + chauds_creux + chasses + types for y in g.get("annonces") or []]
                           + [y for v in vend for y in v.get("annonces") or []], prof)
        except Exception as e:
            print("Radar (pour moi) : " + repr(e)[:120], flush=True)
        try:
            self._indices_verifier(out + [y for g in pour_toi + decouvrir + chauds_creux + chasses + types for y in g.get("annonces") or []]
                                   + [y for v in vend for y in v.get("annonces") or []])
        except Exception as e:
            print("Radar (verifier) : " + repr(e)[:120], flush=True)
        _marque("pour moi et verification")
        # 16 nov 2026 (Mathieu : « genre de cartes de merde qui ne devraient pas etre dans le Radar », des D a 2-12 $) : le Radar
        # ne montre que des cartes qu'un expert regarderait : B et plus (C+ et plus pour SES joueurs suivis), jamais une base,
        # jamais sous 10 $ (ou sous le prix minimum choisi par l'utilisateur)
        try:
            try:
                with _verrou:
                    c_ = self._db()
                    try:
                        c_.execute("CREATE TABLE IF NOT EXISTS deals_masques (item_id TEXT PRIMARY KEY)")
                        _msq = {x[0] for x in c_.execute("SELECT item_id FROM deals_masques")}
                    finally:
                        c_.close()
            except Exception:
                _msq = set()
            _pm = _float(prof.get("prix_min")) if isinstance(prof, dict) else None
            _iq = prof.get("iq_min") if isinstance(prof, dict) else None
            _fx = not comps_permis(self)              # 18 nov 2026 : Pro et gratuit : prix fixe = A- et plus (admin, Platine : inchange)
            garde = (lambda l: [x for x in (l or []) if Api._radar_digne(x, _pm, _iq, _fx) and str(x.get("item_id")) not in _msq]) if Api.RADAR_FILTRE \
                else (lambda l: [x for x in (l or []) if str(x.get("item_id")) not in _msq])
            out = garde(out)
            petits = Api._grouper_memes(garde(petits))   # 16 nov 2026 : les petits vendeurs filtres ; une tuile par carte
            # 19 nov 2026 (Mathieu : « le Pro doit trouver les memes cartes que le Platine, ou presque ») : la vitrine (vitrine.py) :
            # les cartes A et A+ que le chasseur a vues dans son balayage (gros vendeurs, hits, categorie) ; aucune valeur
            try:
                import vitrine
                # 24 nov 2026 (Mathieu, 25 minutes apres le push de la regle « pas une carte neuve » : « presque pas de cartes
                # dans le Radar Pro, ca fait pas de sens ») : les annonces deja en vitrine n'avaient pas encore leur signal
                # (_vieux) et restaient cachees jusqu'au balayage suivant du chasseur, 400 a la fois : « A la une » etait VIDE
                # apres chaque mise en ligne. On les complete ici, toutes, avant de lire la liste (des lectures dans l'index :
                # rapide, et il n'y a plus rien a faire les fois suivantes).
                try:
                    vitrine._completer(vitrine.MAX)
                except Exception as e:
                    print("Radar (vitrine, completer) : " + repr(e)[:120], flush=True)
                une = vitrine.liste(90, prof.get("prix_min"), prof.get("prix_max"))
                # 24 nov 2026 (Mathieu, en vue Pro : « only 34 are showing » ; il choisit « deux rangees ») : sous « A la une »
                # (la regle prouvee, inchangee), « Tres recherchees » : les autres annonces dont la carte est A- ou mieux
                # (vitrine.recherchees), la meilleure note d'abord. Une carte deja « A la une » n'y revient pas.
                rech = vitrine.recherchees(Api.RADAR_RECHERCHEES_LUES, prof.get("prix_min"), prof.get("prix_max"))
                for x in une + rech:
                    try:
                        self._frais_reels(x, pays, self._province())
                    except Exception:
                        pass
                une_g = garde(une)
                ids_une = {str(x.get("item_id")) for x in une_g}
                tuiles = Api._grouper_memes(une_g + garde(rech))
                a_la_une = [t for t in tuiles if str(t.get("item_id")) in ids_une][:60]
                recherchees = [t for t in tuiles if str(t.get("item_id")) not in ids_une][:Api.RADAR_RECHERCHEES_MAX]
            except Exception as e:
                print("Radar (vitrine) : " + repr(e)[:120], flush=True)
            _suivies = {id(g) for g in pour_toi if isinstance(g, dict)}
            for g in pour_toi + decouvrir + chauds_creux + chasses + types + list(groupes or []):
                if isinstance(g, dict) and "annonces" in g:
                    cap_ = g.pop("_cap", None) or None
                    if id(g) in _suivies and Api.RADAR_FILTRE and _iq is None:       # 24 nov 2026 : SES joueurs, SES equipes : jamais vide
                        g["annonces"] = Api._radar_rangee_suivie(g.get("annonces"), garde(g.get("annonces")), _pm, _msq)[:cap_]
                    else:
                        g["annonces"] = Api._grouper_memes(garde(g.get("annonces")))[:cap_]
            for v in vend:
                if isinstance(v, dict) and "annonces" in v:
                    v["annonces"] = garde(v.get("annonces"))
            # une annonce rangee comme « autre annonce de la meme carte » ne revient pas en tuile dans une autre rangee
            sec = [g for g in pour_toi + decouvrir + chauds + creux_l + chasses + types if isinstance(g, dict) and "annonces" in g]
            caches = {str(a.get("item_id")) for g in sec for y in g["annonces"] for a in y.get("autres") or []} \
                | {str(a.get("item_id")) for y in petits for a in y.get("autres") or []}
            if caches:
                for g in sec:
                    g["annonces"] = [y for y in g["annonces"] if str(y.get("item_id")) not in caches or y.get("autres")]
                petits = [y for y in petits if str(y.get("item_id")) not in caches or y.get("autres")]
        except Exception as e:
            print("Radar (qualite) : " + repr(e)[:120], flush=True)
        _marque("filtre et vitrine")
        # 11 nov 2026 (Mathieu : « dans la version admin, le cout d'acquisition avec les ventes ; il y a juste moi ») : l'ADMIN
        # (verifie cote serveur, jamais en vue simulee) voit sur chaque annonce du Radar les ventes reelles de la meme carte
        # (cache et archives seulement : aucun appel) et sa mise max. Les autres comptes ne recoivent jamais ces champs.
        if self._est_admin() and ebay_prix_actif(self):
            self._radar_admin_vendu(out + [y for g in pour_toi + decouvrir + chauds_creux + chasses + types for y in g.get("annonces") or []]
                                    + [y for v in vend for y in v.get("annonces") or []], pays)
        _marque("ventes (admin)")
        try:
            import alarmes
            feu = bool(alarmes.reglages(self).get("en_feu"))
        except Exception:
            feu = False
        try:
            _tot = time.time() - t0
            if _tot >= float(os.environ.get("LR_RADAR_TEMPS_S") or 4):
                _et = " · ".join(f"{n} {round(b - a, 1)}" for (_, a), (n, b) in zip(_tm, _tm[1:]) if b - a >= 0.05)
                _lentes = ", ".join(f"{n} {d} s" for n, d in sorted(_td.items(), key=lambda x: -x[1])[:3])
                _nb = len(out) + sum(len(g.get("annonces") or []) for g in pour_toi + decouvrir + chauds + creux_l + chasses + types) + len(petits)
                print(f"Radar (temps) : {round(_tot, 1)} s = {_et} | {len(taches)} recherches, {sum(1 for e in erreurs if e.endswith('trop long'))} trop longues"
                      f" ; les plus lentes : {_lentes or 'aucune'} | {_nb} annonces gardees, {len(a_la_une) + len(recherchees)} de la vitrine", flush=True)
        except Exception as e:
            print("Radar (temps) : " + repr(e)[:120], flush=True)
        if erreurs:
            print(f"Radar ({round(time.time() - t0, 1)} s) : " + " | ".join(erreurs[:6]), flush=True)
            try:
                import admin
                admin.noter_erreur("radar", RuntimeError(" | ".join(erreurs[:6])))
            except Exception:
                pass
        return {"ok": True, "deals": out[:120], "a_la_une": a_la_une, "recherchees": recherchees, "cibles": groupes, "vendeurs": vend, "pour_toi": pour_toi,
                "decouvrir": decouvrir, "chauds": chauds, "creux": creux_l, "petits": petits, "chasses": chasses, "types": types, "alerte_feu": feu, "pays": pays, "province": self._province(),
                "profil": {k: prof.get(k) for k in ("collectionne", "favoris", "prix_min", "prix_max", "iq_min")},
                "profil_vide": not (prof.get("favoris") or prof.get("collectionne") or prof.get("prix_max")),
                "partiel": bool(erreurs), "erreur_txt": msgs[0] if msgs else None,
                "erreur_code": None if not erreurs or msgs else ("lent" if all(e.endswith("trop long") for e in erreurs) else "ebay"),
                "erreurs_detail": erreurs[:8] if self._est_admin(reel=True) else None,
                "duree_s": round(time.time() - t0, 1)}

    @staticmethod
    def _frais_reels(x, pays="CA", prov=None):
        """10 nov 2026 (Mathieu : « un bon plus sur notre app vs eBay ») : ce que l'acheteur paiera VRAIMENT, en $ CA : le
        prix + le port + les taxes de son pays, et les frais d'importation d'une carte qui vient d'ailleurs (estimes). Ce
        n'est pas un jugement du prix : c'est le calcul de la facture de CETTE annonce."""
        import deals as _dl
        try:
            t = _dl.taxe_de({**x, "_pays": pays, "_prov": prov}, total=x.get("total"))   # 24 nov 2026 : la taxe de SA province, au prix affiche
        except Exception:
            return x
        if x.get("total"):
            x["total_reel"] = round(float(x["total"]) * (1 + t), 2)
            x["etranger"] = _dl.etranger({**x, "_pays": pays}, pays)
        return x

    # -- 10 nov 2026 (Mathieu : « il te manque… ») : le Radar chasse les cartes qui manquent a un set de la collection ---
    CHASSES_MAX, CHASSES_MAX_PRO = 2, 6

    def chasses_liste(self):
        import forfaits
        l = [c for c in (self.reglages_lire().get("chasses") or []) if isinstance(c, dict) and c.get("pid") and c.get("sous")]
        return {"ok": True, "chasses": l, "max": self.CHASSES_MAX_PRO if forfaits.est_pro() else self.CHASSES_MAX}

    def chasse_ajouter(self, pid, sous, nom=None):
        import catalogue
        import forfaits
        prod = catalogue.charger(str(pid or ""))
        if not prod or not any(c.get("sous_ensemble") == sous for c in prod.get("cartes") or []):
            return {"ok": False, "erreur": "Set introuvable"}
        l = self.chasses_liste()["chasses"]
        l = [c for c in l if not (c["pid"] == prod["id"] and c["sous"] == sous)]
        mx = self.CHASSES_MAX_PRO if forfaits.est_pro() else self.CHASSES_MAX
        if len(l) >= mx:
            return {"ok": False, "erreur": f"{mx} sets chasses au plus" + ("" if forfaits.est_pro() else f" ({self.CHASSES_MAX_PRO} avec Pro)"),
                    "pro_requis": not forfaits.est_pro()}
        l.append({"pid": prod["id"], "sous": str(sous)[:80], "nom": str(nom or prod.get("nom") or "")[:80]})
        self.reglages_sauver({"chasses": l})
        return {"ok": True, "chasses": l}

    def chasse_retirer(self, pid, sous):
        l = [c for c in self.chasses_liste()["chasses"] if not (c["pid"] == pid and c["sous"] == sous)]
        self.reglages_sauver({"chasses": l})
        return {"ok": True, "chasses": l}

    def _radar_une_chasse(self, ch, prof):
        """Pour un set chasse : UNE recherche eBay du sous-ensemble (« 2025-26 Upper Deck Series 1 Young Guns »), puis on garde
        les annonces d'une carte qui manque (le nom du joueur et son numero dans le titre), dans le budget."""
        import catalogue
        import cartes_match
        import collection_sets
        ck = collection_sets.checklist(self, ch["pid"], ch["sous"])
        if not ck.get("ok"):
            return None
        manque = [x for x in ck["cartes"] if not x["a"]]
        if not manque:
            return {**ch, "manque": 0, "total": ck["total"], "annonces": []}
        prod = catalogue.charger(ch["pid"]) or {}
        q = re.sub(r"\s+", " ", f"{prod.get('nom') or ''} {ch['sous'] if cartes_match.norm(ch['sous']) not in cartes_match.norm(prod.get('nom') or '') else ''}").strip()[:100]
        res = []
        for ench in (False, True):
            res += ebay_compte.rechercher(q, categorie=CATEGORIE_CARTES, limite=100 if ench else 200, fond=False, encheres=ench,
                                          recentes=not ench, prix_max=prof.get("prix_max"), pays=self._pays_radar()) or []
        vus, l = set(), []
        for x in res:
            t = " " + cartes_match.norm(x.get("titre") or "") + " "
            tot = round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2)
            iid = str(x.get("item_id") or "")
            if not iid or iid in vus or not tot or (prof.get("prix_max") and tot > prof["prix_max"]):
                continue
            for m in manque:
                fam = cartes_match.norm(m.get("joueur") or "").split()[-1:] or [""]
                num = collection_sets._num(m.get("numero")).lower()
                if fam[0] and f" {fam[0]} " in t and num and re.search(r"(#|\s)0*" + re.escape(num) + r"\b", t):
                    if cartes_match._decoder_memo(x.get("titre") or "").get("exclu"):          # lot, reprint, custom
                        break
                    vus.add(iid)
                    l.append({"item_id": iid, "titre": x.get("titre"), "total": tot, "photo": x.get("photo"), "url": x.get("url"),
                              "encan": bool(x.get("encan")), "fin": x.get("fin"), "mises": x.get("mises"), "lieu": x.get("lieu"),
                              "numero": m.get("numero"), "joueur": m.get("joueur")})
                    break
        l.sort(key=lambda x: x["total"])
        return {**ch, "manque": len(manque), "total": ck["total"], "annonces": l[:24], "cartes_trouvees": len({x["numero"] for x in l})}

    def radar_alerte_feu(self, on=True):
        """La pastille « M'avertir quand mes joueurs sont en feu » du Radar (une alerte que l'utilisateur coche : App Store 4.5.4)."""
        import alarmes
        alarmes.regler(self, {"en_feu": bool(on)})
        return {"ok": True, "alerte_feu": bool(alarmes.reglages(self).get("en_feu"))}

    # ce que chaque sorte de collection ajoute a la recherche eBay (OU : une seule recherche par joueur)
    RADAR_MOTS = {"recrues": ("young guns", "rookie", "rc"), "hits": ("auto", "autograph", "patch", "relic"),
                  "autos": ("auto", "autograph"), "patchs": ("patch", "relic", "jersey"), "auto_patch": ("auto patch", "rpa"),
                  "numerotees": ("numbered", "/99", "/25", "/10"), "gradees": ("psa", "bgs", "sgc", "graded"), "veterans": (), "legendes": ()}
    # le Radar « large » : toutes les cartes d'une sorte, sans joueur (une case par sorte) ; la recherche eBay, puis le titre
    # verifie (une « auto » doit dire auto, une numerotee porter 12/99...), sans lots, reimpressions ni customs
    RADAR_TYPES = {"recrues": "(young guns, rookie, rc)", "autos": "(auto, autograph, autographed)", "patchs": "(patch, relic, jersey)",
                   "auto_patch": "auto (patch, rpa, relic)", "numerotees": "(/99, /75, /50, /49, /25, /10, /5, numbered)",
                   "gradees": "(psa, bgs, sgc, cgc)"}
    SPORT_ASPECT = {"hockey": "Sport:{Ice Hockey}", "basket": "Sport:{Basketball}", "baseball": "Sport:{Baseball}", "football": "Sport:{Football}"}

    def _radar_type(self, k, prof, limite=80):
        import cartes_match
        q = self.RADAR_TYPES.get(k)
        if not q:
            return None
        pmax = prof.get("prix_max") or 100
        pmin = prof.get("prix_min")
        asp = self.SPORT_ASPECT.get(self.reglages_lire().get("sport") or "hockey")
        res = []
        for ench in (False, True):
            res += ebay_compte.rechercher(q, categorie=CATEGORIE_CARTES, limite=100 if ench else 200, fond=False, encheres=ench,
                                          recentes=not ench, prix_max=pmax, prix_min=pmin, aspects=asp, pays=self._pays_radar()) or []

        def bon(t):
            d = cartes_match._decoder_memo(t)
            if d.get("exclu"):
                return False
            return {"recrues": d.get("rc"), "autos": d.get("auto"), "patchs": d.get("patch"), "auto_patch": d.get("auto") and d.get("patch"),
                    "numerotees": bool(d.get("serie")) or bool(cartes_match.numero_serie(t)), "gradees": bool(d.get("grade"))}.get(k, True)
        maint = time.time()
        vus, out = set(), []
        for x in res:
            iid = str(x.get("item_id") or "")
            tot = round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2)
            if not iid or iid in vus or not tot or tot > pmax * 1.0001 or (pmin and tot < pmin) or not bon(x.get("titre") or ""):
                continue
            if x.get("encan") and x.get("fin"):
                try:
                    if datetime.fromisoformat(str(x["fin"]).replace("Z", "+00:00")).timestamp() < maint:
                        continue
                except ValueError:
                    pass
            vus.add(iid)
            out.append({"item_id": iid, "titre": x.get("titre"), "total": tot, "photo": x.get("photo"), "url": x.get("url"),
                        "encan": bool(x.get("encan")), "fin": x.get("fin"), "mises": x.get("mises"), "lieu": x.get("lieu"),
                        **_vendeur_info(x)})
        out.sort(key=lambda x: (0, str(x.get("fin") or "")) if x["encan"] else (1, ""))
        return {"type": k, "annonces": out[:limite], "n": len(out)}

    # 11 nov 2026 (Mathieu : « on doit absolument capter tous les deals et encheres de petits vendeurs ») : les encans des
    # vendeurs avec peu d'evaluations (souvent mal titres, peu vus, peu de mises) dans le sport et le budget de l'utilisateur.
    # Montrer des annonces telles quelles : permis par la licence eBay ; aucun prix juge ici.
    PETITS_REQUETES = {"hockey": ("hockey card", "hockey rookie", "hockey auto", "upper deck hockey", "nhl card")}

    _PETITS_RES = {}

    def _radar_petits(self, prof, limite=100):
        import cartes_match
        sport = self.reglages_lire().get("sport") or "hockey"
        asp = self.SPORT_ASPECT.get(sport)
        pmax, pmin = prof.get("prix_max") or 100, prof.get("prix_min")
        # 12 nov 2026 (vitesse) : les memes recherches pour tous les comptes du meme sport, pays et fourchette : gardees 10 min
        pays_r = self._pays_radar()
        k = (sport, pays_r, pmax, pmin)
        g = Api._PETITS_RES.get(k)
        if g and self.RADAR_GARDE_S and time.time() - g[0] < 600:
            res = list(g[1])
        else:
            res = []
            for q in self.PETITS_REQUETES.get(sport, (sport + " card",)):
                try:
                    res += ebay_compte.rechercher(q, categorie=CATEGORIE_CARTES, limite=200, fond=False, encheres=True,
                                                  prix_max=pmax, prix_min=pmin, aspects=asp, pays=pays_r) or []
                except (RuntimeError, OSError, TypeError):
                    continue
            if res:
                if len(Api._PETITS_RES) > 200:
                    Api._PETITS_RES.clear()
                Api._PETITS_RES[k] = (time.time(), res)
        maint = time.time()
        vus, out = set(), []
        for x in res:
            iid = str(x.get("item_id") or "")
            tot = round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2)
            v = _vendeur_info(x)
            if not iid or iid in vus or not tot or tot > pmax * 1.0001 or (pmin and tot < pmin) or not v.get("petit_vendeur"):
                continue
            if cartes_match._decoder_memo(x.get("titre") or "").get("exclu"):
                continue
            try:
                if x.get("fin") and datetime.fromisoformat(str(x["fin"]).replace("Z", "+00:00")).timestamp() < maint:
                    continue
            except ValueError:
                pass
            vus.add(iid)
            out.append({"item_id": iid, "titre": x.get("titre"), "total": tot, "photo": x.get("photo"), "url": x.get("url"),
                        "encan": True, "fin": x.get("fin"), "mises": x.get("mises"), "lieu": x.get("lieu"), **v})
        out.sort(key=lambda x: str(x.get("fin") or ""))
        return {"annonces": out[:limite], "n": len(out)}
    RADAR_MAX_JOUEURS = 10

    def _province(self):
        """24 nov 2026 : la province de l'acheteur (la taxe de ses achats au Canada) ; vide si elle n'est pas choisie."""
        import deals as _dl
        k = str(self.reglages_lire().get("province") or "").strip().upper()
        return k if k in _dl.TAXES_PROVINCE else ""

    def _pays_radar(self):
        """11 nov 2026 (Mathieu : « l'option Canada / USA ») : le Radar cherche sur le eBay du pays de l'acheteur (port, taxes)."""
        return "US" if str(self.reglages_lire().get("pays") or "CA").upper() == "US" else "CA"

    def _radar_requete(self, nom, coll):
        mots = list(dict.fromkeys(m for k in (coll or []) for m in self.RADAR_MOTS.get(k, ())))
        return (nom + (" (" + ", ".join(mots) + ")" if mots else ""))[:100]

    _SURNOMS_2 = ("maple leafs", "red wings", "blue jackets", "golden knights", "hockey club")

    @staticmethod
    def equipe_fav(nom):
        """15 nov 2026 (Mathieu : « montrer les cartes des joueurs OU des equipes que le collectionneur a choisis ; mettre
        team aussi ») : un favori qui est une equipe LNH (nom complet, surnom ou abreviation : « Canadiens », « Habs »,
        « Montreal Canadiens », « MTL ») -> {abrev, nom, surnom} ; sinon None (un joueur)."""
        import indice_joueurs
        n = re.sub(r"\s+", " ", re.sub(r"[^a-z ]", " ", indice_joueurs._norm(nom or ""))).strip()
        if not n:
            return None
        if n == "habs":
            n = "canadiens"
        for full, ab in indice_joueurs.EQUIPES_ABREV.items():
            mots = full.split()
            sur = " ".join(mots[-2:]) if " ".join(mots[-2:]) in Api._SURNOMS_2 else mots[-1]
            if sur == "hockey club":
                sur = "utah"
            if n in (full, sur, ab.lower()):
                return {"abrev": ab, "nom": full.title(), "surnom": sur}
        return None

    def _joueurs_equipe(self, ab, n=5):
        """Les n joueurs les plus recherches (Indice SlabIQ) de l'equipe en ce moment."""
        try:
            import indice_joueurs
            I = indice_joueurs.lire().get("indice") or {}
            l = sorted([(k, v) for k, v in I.items() if v.get("equipe") == ab and v.get("actif") is not False and v.get("indice") is not None],
                       key=lambda kv: -kv[1]["indice"])
            return [k for k, _ in l[:n]]
        except Exception:
            return []

    def _radar_annonces(self, nom, coll, pmin=None, pmax=None, limite=40):
        """Les annonces d'un joueur (ou d'une equipe) : les plus recentes a prix fixe et les encans qui finissent bientot,
        dans le budget ; sans lots, reimpressions ni customs ; le nom doit etre dans le titre.
        15 nov 2026 : une EQUIPE -> son surnom OU ses 5 joueurs les plus recherches dans le titre (une seule recherche eBay)."""
        import cartes_match
        eq = Api.equipe_fav(nom)
        if eq:
            return self._radar_annonces_equipe(eq, coll, pmin, pmax, limite)
        q = self._radar_requete(nom, coll)
        res = []
        for ench in (False, True):
            try:
                res += ebay_compte.rechercher(q, categorie=CATEGORIE_CARTES, limite=100 if ench else 200, fond=False, encheres=ench,
                                              recentes=not ench, prix_max=pmax, prix_min=pmin, pays=self._pays_radar()) or []
            except TypeError:
                pass
        c = cartes_match.cible(nom)
        maint = time.time()
        vus, out = set(), []
        for x in res:
            iid = str(x.get("item_id") or "")
            tot = round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2)
            if not iid or iid in vus or not tot or (pmax and tot > pmax * 1.0001) or (pmin and tot < pmin):
                continue
            r = cartes_match.raisons_refus(c, x.get("titre") or "")
            if any(k.startswith(("lot", "autre carte", "checklist")) for k in r):
                continue
            if x.get("encan") and x.get("fin"):
                try:
                    if datetime.fromisoformat(str(x["fin"]).replace("Z", "+00:00")).timestamp() < maint:
                        continue
                except ValueError:
                    pass
            vus.add(iid)
            out.append({"item_id": iid, "titre": x.get("titre"), "total": tot, "photo": x.get("photo"), "url": x.get("url"),
                        "encan": bool(x.get("encan")), "fin": x.get("fin"), "mises": x.get("mises"), "joueur": nom, "lieu": x.get("lieu"),
                        **_vendeur_info(x)})
        # les encans qui finissent bientot d'abord, puis les nouvelles annonces
        out.sort(key=lambda x: (0, str(x.get("fin") or "")) if x["encan"] else (1, ""))
        return out[:limite]

    # 1er dec 2026 (Mathieu : « j'ai mis les Rangers, ca sort aucune carte ; Lafreniere, Gabe Perreault ? ») : une equipe, c'etait
    # UNE recherche des annonces les plus recentes de 5 joueurs (des cartes de base, notees C ou D : rien a B+), sans le filtre
    # hockey (« Rangers » ramenait aussi les Rangers du Texas). Maintenant : hockey seulement, 8 joueurs, et une 2e recherche des
    # cartes qui valent la peine (Young Guns, autos, patchs, numerotees, gradees) de ces joueurs, la ou se trouvent les B+ et mieux.
    EQUIPE_MOTS_BONS = ("young guns", "auto", "patch", "/99", "psa 10")

    def _radar_annonces_equipe(self, eq, coll, pmin, pmax, limite):
        import cartes_match
        joueurs = self._joueurs_equipe(eq["abrev"], 8)
        noms = [eq["surnom"]] + [j.split()[-1].lower() for j in joueurs]
        grp = "(" + ", ".join(dict.fromkeys(noms)) + ")"
        mots = list(dict.fromkeys(m for k in (coll or []) for m in self.RADAR_MOTS.get(k, ())))
        q = (grp + (" (" + ", ".join(mots) + ")" if mots else ""))[:100]
        asp = self.SPORT_ASPECT.get("hockey")
        bons = " (" + ", ".join(self.EQUIPE_MOTS_BONS) + ")"
        nj = []
        for j in [j.split()[-1].lower() for j in joueurs]:
            if len("(" + ", ".join(nj + [j]) + ")" + bons) > 100:
                break
            nj.append(j)
        q2 = ("(" + ", ".join(nj) + ")" + bons) if nj and not mots else None
        res = []
        for q_, ench in ((q, False), (q, True)) + (((q2, False), (q2, True)) if q2 else ()):
            try:
                res += ebay_compte.rechercher(q_, categorie=CATEGORIE_CARTES, limite=100 if ench else 200, fond=False, encheres=ench,
                                              recentes=not ench, prix_max=pmax, prix_min=pmin, aspects=asp, pays=self._pays_radar()) or []
            except TypeError:
                pass
            except Exception as e:
                print("Radar equipe : " + repr(e)[:160], flush=True)
        maint = time.time()
        vus, out = set(), []
        for x in res:
            iid = str(x.get("item_id") or "")
            t = str(x.get("titre") or "")
            tl = cartes_match.norm(t) if hasattr(cartes_match, "norm") else t.lower()
            tot = round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2)
            if not iid or iid in vus or not tot or (pmax and tot > pmax * 1.0001) or (pmin and tot < pmin):
                continue
            qui = next((j for j in joueurs if cartes_match.norm(j) in tl), None)
            if not qui and eq["surnom"] not in tl:
                continue                       # ni l'equipe ni un de ses joueurs dans le titre
            r = cartes_match.raisons_refus(cartes_match.cible(qui or eq["nom"]), t)
            if any(k.startswith(("lot", "checklist")) for k in r):
                continue
            if x.get("encan") and x.get("fin"):
                try:
                    if datetime.fromisoformat(str(x["fin"]).replace("Z", "+00:00")).timestamp() < maint:
                        continue
                except ValueError:
                    pass
            vus.add(iid)
            out.append({"item_id": iid, "titre": t, "total": tot, "photo": x.get("photo"), "url": x.get("url"),
                        "encan": bool(x.get("encan")), "fin": x.get("fin"), "mises": x.get("mises"), "joueur": qui or None,
                        "equipe": eq["nom"], "lieu": x.get("lieu"), **_vendeur_info(x)})
        out.sort(key=lambda x: (0, str(x.get("fin") or "")) if x["encan"] else (1, ""))
        # les cartes des bonnes recherches d'abord (sinon la limite les coupait derriere les cartes de base)
        bon = lambda x: any(m in cartes_match.norm(x["titre"]) for m in ("young guns", "auto", "patch", "psa 10", "/99", "/25", "/10"))
        out.sort(key=lambda x: 0 if bon(x) else 1)
        return out[:limite * 2 if q2 else limite]

    _TEND_IQ = {"le": 0.0, "v": None}

    # 23 nov 2026 (Mathieu : « pourquoi juste 10 et 18 ? Un top 25 dans chaque, du plus gros pourcentage au plus petit ; la meme
    # vue en Gratuit, avec seulement les 5 du bas debloques ») : « Au plus bas » et « Au plus haut » = les TEND_TOP plus gros ecarts
    # (vs la normale de 12 mois) parmi les bons joueurs dont le marche est a son plus bas / plus haut depuis 30 jours et plus.
    # En Gratuit, les TEND_GRATUIT derniers rangs se lisent ; les autres gardent leur rang, leur % et leur petite courbe, mais
    # ni le nom ni la fiche du joueur (rien a contourner : le serveur ne les envoie pas).
    # 26 nov 2026 (Mathieu, devant « See all 16 » : « juste 16 risers ? On devrait en avoir le top 100 pour les 2 ») : 100 au plus
    # dans chaque liste (joueurs et cartes). Le plafond monte, pas les regles : une liste reste plus courte quand moins de joueurs
    # ou de cartes passent les garde-fous (une hausse non confirmee n'est jamais ajoutee pour faire le compte).
    TEND_TOP, TEND_GRATUIT, TEND_PCT_MIN = 100, 5, 1

    def tendances_iq(self):
        r = self._tendances_iq0()
        try:                                    # 25 nov 2026 : les sortes de cartes en hausse et en baisse (indice et %, jamais un prix)
            import tendance_sortes
            so = tendance_sortes.page()
            if so and isinstance(r, dict) and r.get("ok"):
                r = {**r, "sortes": so}
        except Exception as e:
            print("Tendances (sortes) : " + repr(e), flush=True)
        try:                                    # 26 nov 2026 (Mathieu : « dans trend on devrait voir la liste du top 100 a grader qui se
            # refresh chaque semaine » ; « Admin seulement » pour commencer) : la liste porte des PRIX -> jamais envoyee a un autre
            # que l'admin (ni au Pro, ni a l'admin qui regarde l'app comme un client)
            if isinstance(r, dict) and r.get("ok"):
                import a_grader
                ag = a_grader.top_tendances()
                if ag.get("cartes"):
                    r = {**r, "a_grader": a_grader.pour_niveau(ag, self._niveau_ag())}       # 27 nov 2026 : Pro sans prix, gratuit verrouille
        except Exception as e:
            print("Tendances (a grader) : " + repr(e), flush=True)
        try:
            if isinstance(r, dict) and r.get("ok") and not forfaits.est_pro() and not self._est_admin():
                return self._tendances_gratuit(r)
        except Exception as e:
            print("Tendances gratuit : " + repr(e), flush=True)
        return r

    def _tendances_gratuit(self, r):
        cats, verrous = dict(r.get("cats") or {}), 0
        for k in ("bas", "haut"):
            L = cats.get(k) or []
            n = max(0, len(L) - self.TEND_GRATUIT)
            verrous += n
            cats[k] = [{"verrou": True, "marche": {c: (x.get("marche") or {}).get(c) for c in ("vs_mediane_pct", "courbe")}} for x in L[:n]] + L[n:]
        out = {**r, "cats": cats, "gratuit": {"verrous": verrous, "libres": self.TEND_GRATUIT, "top": self.TEND_TOP}}
        so = r.get("sortes")
        if isinstance(so, dict):                # les sortes : meme regle (les premieres verrouillees : le rang, le % et la courbe, sans le nom)
            so = dict(so)
            for k in ("hausses", "baisses"):
                L = so.get(k) or []
                n = max(0, len(L) - self.TEND_GRATUIT)
                so[k] = [{"verrou": True, "pct": x.get("pct"), "sens": x.get("sens"), "serie": x.get("serie")} for x in L[:n]] + L[n:]
            so["toutes"] = []
            so["par_joueur"] = []               # 26 nov 2026 : « Joueur + cartes » (toutes les cartes d'un joueur) : Pro
            so["joueurs"] = None                # (un chiffre par joueur, toutes ses cartes ensemble : Pro aussi)
            out["sortes"] = so
        return out

    def _tendances_iq0(self):
        """12 nov 2026 (Mathieu : « un onglet Tendances : les joueurs a surveiller, comment l'IA les a analyses, des stats, des
        graphiques ; le maximum legal ») : la page Tendances SlabIQ. Seulement des donnees publiques (stats LNH, recherches
        Wikipedia, nouvelles, palmares) et l'Indice SlabIQ du joueur avec ses criteres (0-100) ; jamais un prix eBay.
        Le meme pour tous ; garde 10 min."""
        m = time.time()
        if Api._TEND_IQ["v"] is not None and m - Api._TEND_IQ["le"] < 600:
            return Api._TEND_IQ["v"]
        import indice_joueurs
        d = indice_joueurs.lire() or {}
        I = d.get("indice") or {}
        actifs = sorted([(n, v) for n, v in I.items() if v.get("actif")], key=lambda kv: -kv[1]["indice"])
        rang = {n: k + 1 for k, (n, _) in enumerate(actifs)}

        # 16 nov 2026 (Mathieu : « pourquoi Matt Duchene est premier ? ») : l'Indice est la forme de la SEMAINE ; le top et
        # la lettre de chaque joueur suivent maintenant sa cote de COLLECTION (bareme de l'expert : popularite dans le hobby,
        # demande de ses cartes), plus un demi-cran s'il est en feu, comme pour ses cartes
        import bareme_iq as _bq

        def cote(nom, v):
            _c = (v or {}).get("criteres") or {}
            n = _bq.note_joueur(nom, _c, recrue=float(_c.get("recrue") or 0) >= 90)[0]       # 17 nov : une recrue jamais sous B
            return _bq.cran(n, 1 if "en_feu" in ((v or {}).get("pastilles") or []) else 0)    # 30 nov : B en feu -> B+, plus 72

        def fiche(nom, v):
            c = v.get("criteres") or {}
            w = v.get("semaine") or {}
            cx = v.get("creux") or None
            nc = cote(nom, v)
            return {"nom": nom, "equipe": v.get("equipe") or "", "indice": v.get("indice"), "rang": rang.get(nom), "sur": len(actifs),
                    "note": round(nc, 1), "lettre": _bq.lettre_joueur(nc),
                    "pastilles": [k for k in (v.get("pastilles") or []) if k in ("en_feu", "en_hausse", "recrue", "legende", "en_creux", "rebond", "buzz", "actu")],
                    "semaine": {"pts": w.get("pts"), "b": w.get("b"), "mj": w.get("mj")} if w.get("mj") else None,
                    "creux": {k: cx.get(k) for k in ("etat", "ppm", "avant_ppm", "ecart_pct", "age", "l5")} if cx else None,
                    "criteres": {k: round(float(c[k])) for k in ("forme", "ascension", "rythme", "buzz", "notoriete", "demande", "marche", "actu", "legende", "recrue") if c.get(k) is not None},
                    "actu": ((v.get("actu") or [None])[0]) if isinstance(v.get("actu"), list) else None,
                    "saison": {k: (v.get("saison") or {}).get(k) for k in ("cran", "raison", "rang", "pos")}
                    if (v.get("saison") or {}).get("cran") and not _bq.cotes_apprises().get(str(nom).lower()) else None}
        cats = {}
        # 28 nov 2026 (audit complet) : « 36 en feu cette semaine » en haut, mais la section « En feu » en montrait 30 : la liste
        # des joueurs en feu les prend maintenant tous (jusqu'a 60), le chiffre et la liste disent la meme chose
        for k, filtre, n in (("en_feu", "en_feu", 60), ("rebond", "rebond", 20), ("recrue", "recrue", 30), ("en_creux", "en_creux", 20),
                             ("buzz", "buzz", 20), ("en_hausse", "en_hausse", 20), ("legende", "legende", 20), ("top", None, 40)):
            if k == "top":                   # la cote de collection d'abord, puis la forme pour departager
                l = [{"nom": n_} for n_, _ in sorted(actifs, key=lambda kv: (-cote(kv[0], kv[1]), -(kv[1].get("indice") or 0)))[:n]]
            else:
                l = indice_joueurs.top(n, filtre, actifs=None if k == "legende" else True)
            cats[k] = [fiche(x["nom"], I[x["nom"]]) for x in l if x["nom"] in I]
        # 16 nov 2026 (Mathieu : « les joueurs cles quand leur marche est plus bas qu'a l'habitude ; dans le Trending ») : les
        # joueurs cles au marche bas (verifie contre le hasard, marche_cles) ; l'ecart en %, jamais un prix
        try:
            import marche_cles
            mb = []
            for x in marche_cles.liste_bas()[:20]:
                v = I.get(x["nom"]) or next((w for n_, w in I.items() if n_.lower() == x["nom"].lower()), None)
                f_ = fiche(x["nom"], v) if v else {"nom": x["nom"], "equipe": "", "indice": None, "rang": None, "sur": len(actifs),
                                                     "pastilles": [], "semaine": None, "creux": None, "criteres": {}, "actu": None}
                f_["pastilles"] = ["marche_bas"] + [k for k in f_["pastilles"] if k != "marche_bas"]
                f_["marche"] = {"ecart_pct": x["ecart_pct"]}
                mb.append(f_)
            cats["marche_bas"] = mb
        except Exception as e:
            print("Tendances (marche bas) : " + repr(e), flush=True)
            cats["marche_bas"] = []
        # 21 nov 2026 (Mathieu : « toujours sortir la liste des joueurs a acheter (creux) et a vendre (sommet temporaire) » ;
        # « bons joueurs, marche qui diminue, pas parce qu'ils produisent moins ») : marche_joueurs (verifie sur le passe a
        # chaque passe). A acheter : un joueur etabli, cote B et plus, PAS en creux sur la glace. Des ecarts en %, jamais un prix.
        preuve = {}
        try:
            import marche_joueurs
            preuve = marche_joueurs.preuve()
            Imin = {n_.lower(): (n_, w) for n_, w in I.items()}
            # « bas » (21 nov, soir) : un FAIT montre a tous (« au plus bas en 8 mois »), sans promesse ni barres ; meme filtre
            # « bon joueur » que l'achat (actif, pas en creux sur la glace, cote A ou B)
            # « haut » (23 nov ; Mathieu : « on a enleve "at their highest" ?! ») : le pendant de « bas », un FAIT (« au plus haut en
            # 12 mois »), sans conseil de vente ni preuve ; il prend la place de « A vendre » tant que la vente n'est pas prouvee
            for sig in ((("acheter", "vendre", "bas") if VENTE_PROUVEE else ("acheter", "bas", "haut")) if signaux_marche_actifs() else ()):
                l = []
                for x in (marche_joueurs.liste_bas(600, pct=-self.TEND_PCT_MIN) if sig == "bas" else marche_joueurs.liste_haut(600, pct=self.TEND_PCT_MIN) if sig == "haut"
                          else marche_joueurs.liste(sig, 80)):
                    nv = Imin.get(x["nom"].lower())
                    if not nv:
                        continue
                    f_ = fiche(nv[0], nv[1])
                    # « il joue bien » : un joueur ACTIF (jamais une legende a la retraite : Gordie Howe), pas en creux, cote A ou B
                    if sig in ("acheter", "bas") and (not nv[1].get("actif") or "en_creux" in f_["pastilles"] or str(f_.get("lettre") or "E")[:1] not in ("A", "B")):
                        continue
                    if sig == "haut" and (not nv[1].get("actif") or str(f_.get("lettre") or "E")[:1] not in ("A", "B")):      # un bon joueur actif, comme « bas »
                        continue
                    f_["marche"] = {k: x.get(k) for k in ("vs_mediane_pct", "sous_sommet_pct", "mois_pct", "taux", "mois", "gain", "bas_depuis_j", "haut_depuis_j", "hist_j", "courbe")}
                    l.append(f_)
                if sig in ("bas", "haut"):               # le plus gros ecart d'abord (− pour « bas », + pour « haut »), les 25 premiers
                    l.sort(key=lambda f: (f["marche"].get("vs_mediane_pct") or 0) * (1 if sig == "bas" else -1))
                    l = l[:self.TEND_TOP]
                cats[sig] = l[:self.TEND_TOP if sig in ("bas", "haut") else 40]
        except Exception as e:
            print("Tendances (acheter / vendre) : " + repr(e), flush=True)
            cats.setdefault("acheter", [])
            cats.setdefault("vendre", [])
        st = indice_joueurs.statut()
        r = {"ok": True, "cats": cats, "suivis": st.get("joueurs"), "actifs": len(actifs), "le": d.get("le"), "preuve": preuve,
             "compte": {**{k: sum(1 for v in I.values() if k in (v.get("pastilles") or [])) for k in ("en_feu", "rebond", "recrue", "en_creux", "buzz", "en_hausse", "legende")},
                        "marche_bas": len(cats.get("marche_bas") or []), "acheter": len(cats.get("acheter") or []), "bas": len(cats.get("bas") or []), "vendre": len(cats.get("vendre") or []), "haut": len(cats.get("haut") or [])}}
        # 17 nov 2026 (Mathieu : « un utilisateur devrait pouvoir chercher son joueur dans le Trending ») : tous les joueurs suivis
        # (nom, equipe, lettre), pour une recherche instantanee dans la page
        try:
            r["noms"] = sorted(([n_, (v or {}).get("equipe") or "", _bq.lettre_joueur(cote(n_, v))] for n_, v in I.items()), key=lambda x: x[0])
        except Exception as e:
            print("Tendances (noms) : " + repr(e), flush=True)
            r["noms"] = []
        try:
            b = indice_joueurs.creux_bilan()
            if b and (b.get("mesurables_30") or 0) >= 10:     # le suivi des creux (une part, jamais un prix)
                r["creux_bilan"] = {k: b.get(k) for k in ("signales", "mesurables_30", "remontes_30", "mesurables_60", "remontes_60")}
        except Exception:
            pass
        try:                                   # 12 nov 2026 : les types de cartes les plus recherches (classement, score ; aucun prix)
            import types_cartes
            r["types"] = types_cartes.classement(12)
        except Exception:
            r["types"] = []
        import bareme_iq as _bq                # 17 nov 2026 : les familles du bareme (la meme lettre que SlabIQ)
        r["familles"] = _bq.familles()
        Api._TEND_IQ.update(le=m, v=r)
        return r

    # 14 nov 2026 (Mathieu : « revoir la page d'accueil en format ordi : des bentos, grossir les annonces, ajouter un graph de
    # trend ou un tableau ») : le tableau des tendances de l'accueil ordi : les joueurs en tete de l'Indice SlabIQ et les plus
    # fortes hausses sur 30 jours, avec la courbe de leur Indice (une photo par jour, quoi_de_neuf). Jamais un prix.
    _ACC_TEND = {"le": 0.0, "v": None}

    def accueil_tendances(self, n=8):
        m = time.time()
        if Api._ACC_TEND["v"] is not None and m - Api._ACC_TEND["le"] < 600:
            return Api._ACC_TEND["v"]
        import indice_joueurs
        import quoi_de_neuf
        I = (indice_joueurs.lire() or {}).get("indice") or {}
        h = quoi_de_neuf.hist_lire() or {}
        jours = sorted(h)[-30:]
        actifs = sorted([(nom, v) for nom, v in I.items() if v.get("actif") and v.get("indice") is not None], key=lambda kv: -kv[1]["indice"])
        rang = {nom: k + 1 for k, (nom, _v) in enumerate(actifs)}

        def serie(nom):
            out = []
            for j in jours:
                x = (h.get(j) or {}).get(nom)
                out.append(round(float(x[0]), 1) if x and x[0] is not None else None)
            return out

        def ligne(nom, v):
            sr = serie(nom)
            pts = [x for x in sr if x is not None]
            w = v.get("semaine") or {}
            return {"nom": nom, "equipe": v.get("equipe") or "", "indice": round(float(v["indice"]), 1), "rang": rang.get(nom),
                    "pastilles": [k for k in (v.get("pastilles") or []) if k in ("en_feu", "en_hausse", "recrue", "en_creux", "rebond", "buzz",
                                                                               "honneur", "echange_baisse", "echange_hausse")],
                    "serie": sr, "ecart": round(float(v["indice"]) - pts[0], 1) if len(pts) >= 2 else None,
                    "semaine": {"pts": w.get("pts"), "mj": w.get("mj")} if w.get("mj") else None}
        top = [ligne(nom, v) for nom, v in actifs[:n]]
        tous = [ligne(nom, v) for nom, v in actifs[:250]]
        hausses = sorted([x for x in tous if x["ecart"] is not None and x["ecart"] > 0], key=lambda x: -x["ecart"])[:n]
        r = {"ok": True, "top": top, "hausses": hausses, "jours": len(jours), "sur": len(actifs)}
        Api._ACC_TEND.update(le=m, v=r)
        return r

    _WOW = {"le": 0.0, "v": None}

    def wow_actuel(self):
        """23 nov 2026 (Mathieu, Larkin a Montreal : « il devrait etre vu des l'ouverture du Radar, sans fucker tout l'ordre ») : le
        WOW du moment, pour UN bandeau au-dessus du Radar : un gros joueur echange vers ou depuis un gros marche (4 jours), puis
        les autres nouvelles WOW (Temple, grand honneur, trophee, exploit ; 48 h). Le meme pour tous ; 5 min. Aucun prix."""
        A = Api._WOW
        if A["v"] is not None and time.time() - A["le"] < 300:
            return A["v"]
        ech, autres = [], []
        try:
            import indice_joueurs as ij
            import nouvelles
            gros = nouvelles._gros_joueurs()
            lim = (date.today() - timedelta(days=4)).isoformat()
            for nom in (ij.lire().get("echanges") or {}):
                x = ij.echange_de(nom)
                if (not x or str(x.get("le") or "") < lim or x.get("sens") not in ("hausse", "baisse")
                        or x.get("source") in ("saisons", "alignements") or nouvelles.norm(nom) not in gros[0]):
                    continue
                ech.append({"id": f"ech:{nouvelles.norm(nom)}:{x.get('vers')}", "type": "echange", "joueur": nom, "sens": x["sens"],
                            "de": x.get("de_nom"), "vers": x.get("vers_nom"), "le": str(x["le"])[:10]})
            ech.sort(key=lambda e: e["le"], reverse=True)
            ech.sort(key=lambda e: e["sens"] != "hausse")              # celui qui ARRIVE dans un gros marche d'abord
            items = [dict(i) for i in (((nouvelles.lire_cache().get("sports") or {}).get("hockey")) or [])[:150]]
            for x in nouvelles.marquer_wow(items, "fr", gros):
                w = x["wow"]
                if w["type"] != "echange":
                    autres.append({"id": f"{w['type']}:{nouvelles.norm(w['joueur'])}:{str(x.get('date') or '')[:10]}", "type": w["type"],
                                   "joueur": w["joueur"], "titre": str(x.get("titre") or "")[:120], "le": str(x.get("date") or "")[:10]})
        except Exception as e:
            print("Wow : " + repr(e)[:160], flush=True)
        r = {"ok": True, "wow": (ech + autres)[:4]}
        A.update(le=time.time(), v=r)
        return r

    def signal_joueurs_admin(self):
        """23 nov 2026 (Mathieu : « go ») : ADMIN - le signal par joueur en direct (Achete / Vends / Attends), son journal et sa note."""
        if not self._est_admin(reel=True):
            return {"ok": False, "erreur": "Admin seulement"}
        import signal_joueurs
        return signal_joueurs.admin()

    def types_cartes_admin(self):
        """12 nov 2026 : ADMIN - le tableau complet des types de cartes (prime contre la carte typique du joueur, volume,
        fiabilite du classement)."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l’admin"}
        import types_cartes
        d = types_cartes.lire()
        return {"ok": True, "le": d.get("le"), "ventes": d.get("ventes"), "fiabilite": d.get("fiabilite"), "fiabilite_n": d.get("fiabilite_n"),
                "mesure": d.get("mesure"),
                "joueurs": len(d.get("joueurs") or {}), "types": types_cartes.classement(80, admin=True)}

    _IQ_CHIFFRES = {"le": 0.0, "v": None}

    # 11 nov 2026 (Mathieu : « predire la variation des cartes d'un joueur, jusqu'a 95 % de confiance ») : le test rejoue le
    # passe avec nos ventes, Wikipedia et la LNH (slabiq_test.py) ; admin seulement, en arriere-plan, en lecture seule
    def slabiq_test_lancer(self):
        if not self._est_admin(reel=True):
            return {"ok": False, "erreur": "Admin seulement"}
        import slabiq_test
        return slabiq_test.lancer()

    def sauvegarde_statut(self):
        """13 nov 2026 : la sauvegarde de nuit vers R2 (admin) : derniere reussite, taille, erreur, cles presentes ou non."""
        if not self._est_admin(reel=True):
            return {"ok": False, "erreur": "Admin seulement"}
        import sauvegarde
        return {"ok": True, **sauvegarde.statut()}

    def sauvegarde_lancer(self):
        if not self._est_admin(reel=True):
            return {"ok": False, "erreur": "Admin seulement"}
        import sauvegarde
        if not sauvegarde.actif():
            return {"ok": False, "erreur": "Ajoute d'abord les cles R2 dans Render (R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY)"}
        return sauvegarde.lancer()

    def slabiq_test_lire(self):
        if not self._est_admin(reel=True):
            return {"ok": False, "erreur": "Admin seulement"}
        import slabiq_test
        return slabiq_test.lire()

    # 20 nov 2026 (Mathieu : « un genre de Trivia Crack pour apprendre le monde de la carte sportive ; hockey d'abord ; dans
    # Admin pour que je le teste ») : 5 questions par jour, les memes pour tous ; seulement des faits verifies (trivia.py)
    def trivia_jour(self, sport="hockey", langue=None):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur (à l'essai)"}
        import trivia
        L = trivia.jour("en" if (langue or self.reglages_lire().get("langue")) == "en" else "fr", str(sport or "hockey"))
        return {"ok": True, "sport": sport or "hockey", "questions": L, "etat": self.reglages_lire().get("trivia") or {}}

    def trivia_fini(self, bonnes, total, sport="hockey"):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur (à l'essai)"}
        import trivia
        e = trivia.noter(self.reglages_lire().get("trivia") or {}, max(0, int(bonnes or 0)), max(1, int(total or 5)))
        self.reglages_sauver({"trivia": e})
        return {"ok": True, "etat": e}

    def slabiq_chiffres(self):
        """13 nov 2026 (Mathieu : « plus punchy et vendeur ; mettre des stats et infos wow ») : les vrais chiffres de SlabIQ pour
        sa fenetre : ventes apprises, precision mesuree sur des ventes jamais vues, date du dernier apprentissage, joueurs
        suivis, joueurs en feu, et le joueur #1 du moment (son Indice 0-100). Des comptes et un score : jamais un prix.
        Le meme pour tous ; garde 10 min."""
        m = time.time()
        if Api._IQ_CHIFFRES["v"] is not None and m - Api._IQ_CHIFFRES["le"] < 600:
            return Api._IQ_CHIFFRES["v"]
        r = {"ok": True}
        try:
            import score_appris
            mt = score_appris.lire_meta() or {}
            if mt.get("n"):
                r["ventes"] = int(mt["n"])
            mz = mt.get("mesure") or {}
            if mz.get("precision"):
                r["precision"] = round(float(mz["precision"]) * 100)
            if mt.get("le"):
                r["appris_le"] = str(mt["le"])[:10]
        except Exception:
            pass
        try:
            import indice_joueurs
            d = indice_joueurs.lire() or {}
            I = d.get("indice") or {}
            r["joueurs"] = len(I)
            r["en_feu"] = sum(1 for v in I.values() if v.get("actif") and "en_feu" in (v.get("pastilles") or []))
            r["recrues"] = sum(1 for v in I.values() if v.get("actif") and "recrue" in (v.get("pastilles") or []))
            t = indice_joueurs.top(1, "en_feu", actifs=True) or indice_joueurs.top(1, None, actifs=True)
            if t and t[0]["nom"] in I and I[t[0]["nom"]].get("indice") is not None:
                r["top"] = {"nom": t[0]["nom"], "indice": round(float(I[t[0]["nom"]]["indice"]))}
        except Exception:
            pass
        try:                                     # 20 nov 2026 : les chiffres du site, tels quels (iq_publie : une seule source)
            import iq_publie
            r["publie"] = iq_publie.publics()
        except Exception:
            r["publie"] = {}
        Api._IQ_CHIFFRES.update(le=m, v=r)
        return r

    _MOMENT = {"le": 0.0, "v": None}

    def joueurs_du_moment(self):
        """12 nov 2026 (nuit de revue : « punchy ; nos pastilles ; des titres colores ») : pour l'accueil, les joueurs du
        moment en pastilles : en feu (sa semaine), qui sortent de leur creux, les recrues. Des stats de la LNH et des
        recherches : jamais un prix (public). Cache 10 min (le meme pour tous)."""
        m = time.time()
        if Api._MOMENT["v"] is not None and m - Api._MOMENT["le"] < 600:
            return Api._MOMENT["v"]
        out, vus = [], set()
        try:
            import indice_joueurs
            for filtre, n in (("en_feu", 6), ("rebond", 3), ("recrue", 4), ("en_creux", 2)):
                for x in indice_joueurs.top(n + 4, filtre, actifs=True):
                    if x["nom"] in vus or sum(1 for y in out if y["pastille"] == filtre) >= n:
                        continue
                    vus.add(x["nom"])
                    w = x.get("semaine") or {}
                    out.append({"nom": x["nom"], "equipe": x.get("equipe") or "", "pastille": filtre,
                                "semaine": {"pts": w.get("pts"), "mj": w.get("mj")} if w.get("mj") else None})
        except Exception as e:
            print("Joueurs du moment : " + repr(e), flush=True)
        Api._MOMENT.update(le=m, v={"ok": True, "joueurs": out[:14]})
        return Api._MOMENT["v"]

    def quoi_de_neuf(self, forcer=False, langue=None):
        """12 nov 2026 (Mathieu : « bonjour M./Mme X, voici les nouvelles que tu as manquees depuis ta derniere visite ») :
        a l'ouverture apres 6 h d'absence, ce qui a change pour SES cartes : ses joueurs (echange, honneur, blessure,
        Indice SlabIQ), la valeur de sa collection, ses ventes, ses alertes. forcer = revoir le resume de cette visite."""
        import marche as _mq
        import quoi_de_neuf as qn
        r = self.reglages_lire()
        en = (langue or r.get("langue")) == "en"
        depuis, nouvelle, ecrire = qn.rouler_visite(r)
        with _verrou:
            c = self._db()
            try:
                stock = _dicts(c.execute("SELECT joueur, item_number, valeur, prix_demande, cout FROM cartes WHERE statut!='Vendue'"))
                med = {x["item_number"]: x["mediane"] for x in _dicts(c.execute("SELECT item_number, mediane FROM sante")) if x["mediane"]}
                vendues = _dicts(c.execute("SELECT prix_vendu FROM cartes WHERE statut='Vendue' AND vendu_le >= ?",
                                           (str(depuis or "9999")[:19],)))
            finally:
                c.close()
        valeur = sum((med.get(k.get("item_number")) or k.get("valeur") or k.get("prix_demande") or k.get("cout") or 0) for k in stock)
        hist = r.get("valeur_hist") if isinstance(r.get("valeur_hist"), dict) else {}
        va = qn.valeur_avant(hist, depuis) if depuis else None
        ecrire["valeur_hist"] = qn.valeur_noter(hist, valeur, len(stock))
        try:
            self.reglages_sauver(ecrire)
        except Exception as e:
            print("Quoi de neuf (visite) : " + repr(e), flush=True)
        if not depuis or not (nouvelle or forcer):
            return {"ok": True, "montrer": False}
        # les joueurs de SES cartes (les plus nombreux d'abord), puis ses joueurs suivis du Radar
        par = {}
        for k in stock:
            j = re.sub(r"\s+", " ", str(k.get("joueur") or "")).strip()
            if j:
                par[j] = par.get(j, 0) + 1
        try:
            p = r.get("deals_profil") if isinstance(r.get("deals_profil"), dict) else {}
            for f in p.get("favoris") or []:
                par.setdefault(str(f).strip(), 0)
        except Exception:
            pass
        noms = sorted(par.items(), key=lambda x: -x[1])[:150]
        items = []
        try:
            for it in qn.joueurs(noms, depuis, en):
                t, d, ton = qn.phrase(it, en)
                items.append({"sorte": it["sorte"], "joueur": it["joueur"], "titre": t, "detail": d, "ton": ton,
                              "lien": it.get("lien") if it.get("sorte") == "evenement" else None})
        except Exception as e:
            print("Quoi de neuf (joueurs) : " + repr(e), flush=True)
        # ailleurs dans la LNH (quand ses joueurs n'ont rien de neuf) : 2 joueurs du moment, en mots simples
        autres = []
        if len(items) < 2:
            try:
                for x in (self.joueurs_du_moment().get("joueurs") or [])[:6]:
                    if x["pastille"] == "en_feu" and x["nom"] not in par and len(autres) < 2:
                        w = x.get("semaine") or {}
                        autres.append({"joueur": x["nom"], "titre": (x["nom"] + (" is on fire" if en else " est en feu")),
                                       "detail": (f"{w.get('pts')} points " + ("in" if en else "en") + f" {w.get('mj')} " + ("games" if en else "matchs")) if w.get("mj") else "",
                                       "ton": "or"})
            except Exception:
                pass
        try:
            no = [n for n in _mq.alertes_liste(self).get("notifications") or [] if not n.get("lu") and str(n.get("le") or "") >= str(depuis)[:19]]
        except Exception:
            no = []
        out = {"ok": True, "montrer": True, "depuis": depuis, "heures": round(qn.heures_depuis(depuis) or 0),
               "joueurs": items, "autres": autres, "alertes": len(no),
               "ventes": {"n": len(vendues), "total": round(sum(v.get("prix_vendu") or 0 for v in vendues), 2)},
               # la variation seulement a nombre de cartes egal (des cartes ajoutees ou vendues ne sont pas le marche)
               "valeur": {"maintenant": round(valeur, 2), "nb": len(stock), "avant": va[0] if va else None,
                          "ecart": round(valeur - va[0], 2) if va and va[1] == len(stock) else None,
                          "ajoutees": (len(stock) - va[1]) if va and len(stock) > va[1] else 0}}
        ec = out["valeur"]["ecart"]
        if not (items or autres or no or vendues or (ec is not None and abs(ec) >= max(5, 0.02 * (va[0] or 0)))):
            out["montrer"] = bool(forcer)
        return out

    @staticmethod
    def _radar_top(n):
        """Les joueurs actifs du moment : l'Indice joueur de la semaine s'il est calcule, sinon la demande legale."""
        import demande_legale
        try:
            import indice_joueurs
            l = indice_joueurs.top(n, actifs=True)
            if len(l) >= n:
                return l
        except Exception:
            pass
        return demande_legale.populaires(n)

    def _radar_admin_vendu(self, items, pays="CA", delai_s=6.0):
        """ADMIN : x["admin_vendu"] = {med, nb, tend_pct, achat_max, ecart_pct} depuis les ventes deja connues de la MEME carte."""
        import deals as _dv
        t0, vus = time.time(), {}
        for x in items:
            if time.time() - t0 > delai_s:
                break
            t = str(x.get("titre") or "")
            if not t or "admin_vendu" in x:
                continue
            try:
                if t not in vus:
                    vus[t] = vendues.memes_cache(t, n=40, age_max=30 * 86400)
                vc = vus[t]
            except Exception:
                continue
            if not vc or not vc.get("nb") or not vc.get("mediane"):
                continue
            med = float(vc["mediane"])
            pts = [(str(a or "")[:10], float(b)) for a, b in (vc.get("points") or []) if b]
            j14 = (datetime.now() - timedelta(days=14)).strftime("%Y-%m-%d")
            j42 = (datetime.now() - timedelta(days=42)).strftime("%Y-%m-%d")
            rec, avant = [b for a, b in pts if a >= j14], [b for a, b in pts if j42 <= a < j14]
            tend = round(100 * (statistics.median(rec) / statistics.median(avant) - 1)) if len(rec) >= 2 and len(avant) >= 2 else None
            tot = x.get("total") or round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2)
            am = round(max(0.0, _dv.prix_max(med, taxe=_dv.taxe_de({**x, "_pays": pays}, valeur=med))), 2)
            x["admin_vendu"] = {"med": round(med, 2), "nb": vc["nb"], "tend_pct": tend, "achat_max": am,
                                "ecart_pct": round(100 * (tot / med - 1)) if tot and med else None}
        return items

    @staticmethod
    def _pastilles_joueur(nom):
        try:
            import indice_joueurs
            v = indice_joueurs.indice(nom) or {}
            return {"pastilles": v.get("pastilles") or [], "indice": v.get("indice"), "semaine": v.get("semaine")}
        except Exception:
            return {"pastilles": [], "indice": None, "semaine": None}

    # 10 nov 2026 (Mathieu : « montrer quand c'est plus vraiment un bon prix, sans leur dire quoi mettre ; subtilement ») :
    # la MEME carte en Achat immediat, de la moins chere a la plus chere. On montre des annonces telles quelles (chercher et
    # afficher : permis par la licence eBay) ; aucune moyenne, aucune mediane, aucun prix suggere. L'utilisateur juge.
    def _achat_immediat_meme(self, titre, item_id=None):
        import cartes_match
        titre = str(titre or "")[:200]
        if not titre.strip():
            return []
        c = cartes_match.cible_titre(titre)
        q = cartes_match.requete_ebay(c)
        if not q.strip():
            return []
        res = ebay_compte.rechercher(q, categorie=CATEGORIE_CARTES, limite=100, fond=False) or []
        _c, memes, _e = cartes_match.filtrer_carte(titre, res, exclure_id=item_id)
        vus, out = set(), []
        for x in memes:
            iid = str(x.get("item_id") or "")
            tot = round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2)
            if not iid or iid in vus or not tot or x.get("encan"):
                continue
            vus.add(iid)
            out.append({"item_id": iid, "titre": x.get("titre"), "total": tot, "photo": x.get("photo"), "url": x.get("url"), "lieu": x.get("lieu")})
        out.sort(key=lambda x: x["total"])
        pays = self.reglages_lire().get("pays") or "CA"
        for x in out:
            self._frais_reels(x, pays, self._province())
        return out

    def verifier_prix(self, item_id=None, titre=None):
        """10 nov 2026 (Mathieu : « verifier le prix le plus rapidement possible et legalement ») : un tap, trois blocs :
        1. la meme carte EN VENTE (Achat immediat, la moins chere d'abord, vrai total) ;
        2. les ENCANS EN COURS de la meme carte (mise actuelle, nombre de mises, fin) ;
        3. le lien vers les VENTES TERMINEES sur eBay (le site d'eBay lui-meme, recherche deja remplie).
        + son historique a lui (ce qu'il a paye ou vendu pour cette carte). Aucune moyenne, aucune mediane, aucun prix
        suggere : des annonces affichees telles quelles et un lien. L'utilisateur juge."""
        import cartes_match
        titre = str(titre or "")[:200]
        if not titre.strip():
            return {"ok": False, "erreur": "Quelle carte ?"}
        c = cartes_match.cible_titre(titre)
        q = cartes_match.requete_ebay(c)
        pays = self.reglages_lire().get("pays") or "CA"
        out = {"ok": True, "titre": titre, "q": q}
        try:
            out["en_vente"] = self._achat_immediat_meme(titre, item_id)[:12]
        except (RuntimeError, OSError) as e:
            out["en_vente"], out["erreur_vente"] = [], str(e)[:160]
        enc = []
        try:
            res = ebay_compte.rechercher(q, categorie=CATEGORIE_CARTES, limite=50, fond=False, encheres=True) or []
            _c, memes, _e = cartes_match.filtrer_carte(titre, res, exclure_id=item_id)
            maint = time.time()
            vus = set()
            for x in memes:
                iid = str(x.get("item_id") or "")
                tot = round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2)
                try:
                    fin_ts = datetime.fromisoformat(str(x.get("fin")).replace("Z", "+00:00")).timestamp() if x.get("fin") else None
                except ValueError:
                    fin_ts = None
                if not iid or iid in vus or not tot or (fin_ts and fin_ts < maint):
                    continue
                vus.add(iid)
                enc.append(self._frais_reels({"item_id": iid, "titre": x.get("titre"), "total": tot, "photo": x.get("photo"), "url": x.get("url"),
                                              "encan": True, "fin": x.get("fin"), "mises": x.get("mises"), "lieu": x.get("lieu")}, pays))
            enc.sort(key=lambda x: str(x.get("fin") or "9"))
        except (RuntimeError, OSError) as e:
            out["erreur_encans"] = str(e)[:160]
        out["encans"] = enc[:12]
        # 1er dec 2026 (Mathieu, « Jake Oettinger Artifacts /65 » tape a la main : 0 et 0, « marche pas fort ») : un TEXTE tape
        # est rarement aussi precis qu'un titre ; en plus de la meme carte, les annonces PROCHES du meme joueur (autres
        # paralleles, autres annees), telles qu'eBay les rend, pour qu'il dise « c'est celle-la ». Toujours aucun prix calcule.
        if not item_id:
            try:
                vus = {str(x.get("item_id")) for x in (out.get("en_vente") or []) + enc}
                jt = [w for w in str(c.get("joueur") or "").split() if len(w) > 1] or [w for w in (c.get("mots") or [])[:1]]
                res = ebay_compte.rechercher(q, categorie=CATEGORIE_CARTES, limite=100, fond=False) or []
                proches = []
                for x in res:
                    iid, tl = str(x.get("item_id") or ""), str(x.get("titre") or "").lower()
                    tot = round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2)
                    if not iid or iid in vus or not tot or not all(w in tl for w in jt):
                        continue
                    vus.add(iid)
                    proches.append(self._frais_reels({"item_id": iid, "titre": x.get("titre"), "total": tot, "photo": x.get("photo"), "url": x.get("url"),
                                                      "lieu": x.get("lieu")}, pays))
                    if len(proches) >= 16:
                        break
                out["proches"] = proches
            except (RuntimeError, OSError) as e:
                out["erreur_proches"] = str(e)[:160]
        dom = "www.ebay.com" if pays == "US" else "www.ebay.ca"
        out["lien_vendues"] = f"https://{dom}/sch/i.html?" + urllib.parse.urlencode(
            {"_nkw": self._requete_vendues(titre, c, q), "_sacat": CATEGORIE_CARTES, "LH_Sold": "1", "LH_Complete": "1", "_sop": "13"})
        # son historique a lui : ses cartes de la meme carte (cout, prix vendu)
        mien = []
        try:
            for k in self.inventaire_liste({}) or []:
                t = k.get("titre") or ""
                if t and not cartes_match.raisons_refus(c, t):
                    mien.append({"titre": t, "cout": k.get("cout"), "prix_vendu": k.get("prix_vendu"), "statut": k.get("statut"),
                                 "le": k.get("vendu_le") or k.get("cree_le")})
        except Exception:
            pass
        out["mien"] = mien[:10]
        return out

    def carte_histoire(self, titre=None, joueur=None):
        """13 nov 2026 (Mathieu : « quand tu cliques sur le score : pourquoi cette carte-la est interessante, surtout les cartes
        des annees 90 et debut 2000 ») : l'histoire de la carte (recherche web une fois par carte, gardee). Pro et admin."""
        import forfaits
        import histoire_carte
        try:
            pro = self._est_admin() or forfaits.est_pro()
        except Exception:
            pro = False
        if not pro:
            return {"ok": True, "pro": False}
        h = histoire_carte.generer(str(titre or "")[:200], (str(joueur or "")[:80] or None))
        return {"ok": True, "pro": True, "histoire": h if h.get("fr") else None, "raison": h.get("erreur")}

    def annonce_score(self, titre=None, joueur=None):
        """10 nov 2026 : le Score SlabCoach d'une annonce pour sa fiche publique (joueur + carte ; aucun prix)."""
        s = score_slab.score(str(titre or "")[:200], joueur)
        try:                                           # 25 nov 2026 : la tendance de sa sorte de carte (un indice et un %, jamais un prix)
            import tendance_sortes
            td = tendance_sortes.de_titre(str(titre or "")[:200], s.get("joueur") or joueur)
            if td:
                s["tend"] = td
        except Exception as e:
            print("Score annonce (tendance) : " + repr(e)[:120], flush=True)
        if s.get("joueur"):
            try:                                       # 13 nov 2026 : « Alexei Semenov BAP » -> « Alexei Semenov »
                import nhl
                s["joueur"] = nhl.nom_propre(s["joueur"])
            except Exception:
                pass
            # 28 nov 2026 (audit complet) : « connor mcdavid » mis en titre donnait « Connor Mcdavid » dans la fiche du Radar : le nom
            # tel que l'Indice l'ecrit, et toujours « McDavid », « McKenna » (l'affichage seulement ; le Score ne change pas)
            try:
                import indice_joueurs
                jl = s["joueur"].lower()
                s["joueur"] = next((k for k in ((indice_joueurs.lire() or {}).get("indice") or {}) if k.lower() == jl), s["joueur"])
                s["joueur"] = re.sub(r"\bMc([a-z])", lambda m_: "Mc" + m_.group(1).upper(), s["joueur"])
            except Exception:
                pass
            try:
                import indice_joueurs
                q = indice_joueurs.pourquoi(s["joueur"])
                s["rang"], s["sur"], s["actif"] = q.get("rang"), q.get("sur"), q.get("actif")
                s["pourquoi"] = q                   # 10 nov 2026 : les faits du joueur, pour guider vers « Verifier le prix »
            except Exception:
                pass
            # 13 nov 2026 (Mathieu : « les tres bons joueurs d'une longue carriere dans la meme equipe sont tres recherches, encore
            # plus si le club a un gros bassin de partisans ») : dit dans « Pourquoi ce score » (explication ; le score, lui, vient
            # des ventes : au banc, cette donnee n'ameliorait pas le modele, la memoire des ventes du joueur la porte deja)
            try:
                import demande_legale as dl
                import score_modele as sm
                base = (dl.lire() or {}).get("joueurs") or {}
                e = base.get(s["joueur"]) or base.get(next((k for k in base if dl._norm(k) == dl._norm(s["joueur"])), ""), {})
                eqs = ((e or {}).get("nhl") or {}).get("equipes") or []
                fi = sm.fidelite(eqs)
                if fi and fi[1] >= 0.75 and fi[2] >= 10:
                    nom_eq = next((t for _s, t, _g in sorted(eqs, key=lambda r: r[0] or 0, reverse=True) if (sm.FRANCHISES.get(t) or t) == fi[0]), fi[0])
                    s.setdefault("pourquoi", {})["fidelite"] = {"equipe": nom_eq, "saisons": fi[2], "toute": fi[1] >= 0.98,
                                                                "gros_marche": sm.MARCHES.get(fi[0], 0) >= 2}
            except Exception:
                pass
        return {"ok": True, **s}

    # 16 nov 2026 (Mathieu : « SlabIQ doit proposer exactement ce qu'un expert aurait achete, pour un flip ou pour garder ») :
    # l'admin juge des cartes du Radar (flip / garder / passe) ; SlabIQ se mesure et se regle contre ses jugements
    def expert_noter(self, item_id=None, titre=None, choix=None, joueur=None, prix=None, score=None, raison=None):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import slabiq_expert
        x = slabiq_expert.noter(item_id, titre, choix, joueur, _float(prix), score, raison)
        return {"ok": bool(x), "mesure": slabiq_expert.mesure()}

    def slabiq_signaler(self, item_id=None, titre=None, raison=None, joueur=None, score=None, note=None):
        """16 nov 2026 : « pas une bonne note » : la carte sort du Radar de ce compte, et le signalement va a l'expert."""
        import comptes
        import slabiq_expert
        if item_id:
            self.deal_masquer(item_id)
        x = slabiq_expert.signaler(item_id, titre, raison, joueur, score, note, str(comptes.courant() or "local"))
        return {"ok": bool(x)}

    def slabiq_questions(self, n=25):
        """17 nov 2026 (Mathieu : « l'algo doit trouver un moyen de valider sa cote et, s'il n'est pas sur, m'ecrire ») : les
        joueurs dont SlabIQ doute (ses signaux ne s'entendent pas), les plus en vue d'abord ; l'admin donne la vraie lettre."""
        if not self._est_admin(reel=True):
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import bareme_iq as _bq
        import indice_joueurs
        import score_slab
        import slabiq_expert
        try:
            I = (indice_joueurs.lire() or {}).get("indice") or {}
        except Exception:
            I = {}
        deja = {k.lower() for k in slabiq_expert.passes_recents()} | {k.lower() for k in _bq.cotes_apprises()}
        d_ = slabiq_expert.lire()
        # 1. les questions de la boucle de validation (le marche contredit la lettre), les plus solides d'abord
        # 16 dec 2026 (Mathieu : « Pas un joueur ca », devant « Montreal Canadiens ») : jamais une question sur une equipe
        Qm = [dict(q) for q in (d_.get("questions_marche") or [])
              if q.get("type") == "sorte" and q.get("nom") not in (d_.get("sortes") or {})
              or q.get("type") == "joueur" and str(q.get("nom") or "").lower() not in deja and indice_joueurs.est_joueur_possible(q.get("nom"))]
        for q in Qm:
            if q.get("type") == "sorte":
                import validation_iq
                q["libelle"], q["libelle_en"] = validation_iq.LIBELLES.get(q["nom"], (q["nom"], q["nom"]))
        vu_m = {str(q.get("nom") or "").lower() for q in Qm}
        Q = []
        for nom, v in I.items():
            if nom.lower() in deja or nom in _bq.JOUEURS_EXPERT or not indice_joueurs.est_joueur_possible(nom):
                continue
            c = (v or {}).get("criteres") or {}
            jeune = float(c.get("recrue") or 0) >= 90 or score_slab._jeune(nom)
            d = _bq.doute(nom, c, jeune=jeune)
            if d:
                vu = float(c.get("notoriete") or 0) + float(c.get("demande") or 0)
                Q.append({"nom": nom, "equipe": (v or {}).get("equipe") or "", "lettre": d[0], "raison": d[1], "raison_en": d[2],
                          "jeune": jeune, "vu": round(vu), "criteres": {k: round(float(c[k])) for k in ("demande", "notoriete", "buzz", "forme") if c.get(k) is not None}})
        Q.sort(key=lambda q: -q["vu"])
        # 18 nov 2026 (le point 1 « juste ») : un doute de SlabIQ (pas de ventes pour trancher) a une confiance moyenne ;
        # son impact = combien on le voit
        for q in Q:
            q.update(type="joueur", confiance=50, impact=q["vu"], priorite=round(q["vu"] * 0.5, 1),
                     preuves={"criteres": q.get("criteres")})
        Q = Qm + [q for q in Q if q["nom"].lower() not in vu_m]
        # au plus 10 questions par semaine : les 10 plus utiles sont choisies le lundi (ou a la 1re visite de la semaine) ;
        # une question repondue n'est pas remplacee avant la semaine suivante
        sem = datetime.now().strftime("%G-W%V")
        cle = lambda q: f"{q.get('type') or 'joueur'}:{str(q.get('nom') or '').lower()}"
        # 18 nov 2026 (Mathieu : « chaque jour, je vais voir si tu m'en donnes ») : les places libres de la semaine se remplissent
        # chaque jour avec les nouvelles questions (l'audit Pro tourne chaque jour) ; jamais plus de 10 par semaine
        s_ = d_.get("semaine_q") or {}
        if s_.get("semaine") != sem:
            s_ = {"semaine": sem, "cles": [], "doute": []}
        cles_ = list(s_.get("cles") or [])
        if s_.get("jour") != date.today().isoformat() and len(cles_) < self.SLABIQ_Q_SEMAINE:
            for q in Q:
                if len(cles_) >= self.SLABIQ_Q_SEMAINE:
                    break
                if cle(q) not in cles_:
                    cles_.append(cle(q))
                    if q not in Qm:
                        d_.setdefault("questions_doute", [])
                        d_["questions_doute"] = [x for x in d_["questions_doute"] if cle(x) != cle(q)] + [q]
            s_.update(cles=cles_, jour=date.today().isoformat())
            d_["semaine_q"] = s_
            slabiq_expert.ecrire(d_)
        garde = set(s_.get("cles") or [])
        Q = [q for q in Q if cle(q) in garde]
        v_ = d_.get("validation") or {}
        return {"ok": True, "n": len(Q), "questions": Q[:max(1, min(int(n or 25), 60))], "suivi": slabiq_expert.suivi(d_),
                "accord": v_.get("accord_global"), "rho": v_.get("rho"), "valide_le": v_.get("le"), "auto": v_.get("auto")}

    SLABIQ_Q_SEMAINE = 10

    def slabiq_coter(self, nom=None, lettre=None, type_=None):
        if not self._est_admin(reel=True):
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import bareme_iq as _bq
        import comptes
        import slabiq_expert
        if lettre and lettre not in _bq.NOTE:
            return {"ok": False, "erreur": "Lettre inconnue"}
        if type_ == "sorte":
            ok = slabiq_expert.coter_sorte(nom, lettre or None, str(comptes.courant() or "local"))
        else:
            ok = slabiq_expert.coter(nom, lettre or None, str(comptes.courant() or "local"))
        _bq._APPRIS["t"] = _bq._AUTO["t"] = _bq._SORTES["t"] = 0.0
        Api._TEND_IQ.update(le=0.0)
        return {"ok": bool(ok)}

    def soldcomps_blitz(self, action=None):
        """17 nov 2026 (« 25 k credits SoldComps qui finissent demain : goooo ») : lancer, suivre ou arreter le blitz (admin)."""
        if not self._est_admin(reel=True):
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import cote_marche
        if action == "lancer":
            return {"ok": True, "lance": cote_marche.blitz_lancer(), **cote_marche.blitz_etat()}
        if action == "reprendre":
            return {"ok": True, "lance": cote_marche.blitz_lancer(reprendre=True), **cote_marche.blitz_etat()}
        if action == "arreter":
            cote_marche._BLITZ["stop"] = True
        # 19 nov 2026 (Mathieu : « j'ai resume le blitz pour baseball ») : jamais les deux a la fois ; « Baseball maintenant »
        # met le hockey en pause (il reprend ou il etait) et le baseball part au prochain tour de la boucle (une minute)
        if action == "baseball":
            cote_marche.baseball_maintenant()
            return {"ok": True, "baseball": True, **cote_marche.blitz_etat()}
        if action == "arreter_baseball":
            cote_marche._BLITZ_BB["stop"] = True
        return {"ok": True, **cote_marche.blitz_etat()}

    def slabiq_valider(self):
        """17 nov 2026 : lancer la validation du bareme par le marche maintenant (admin), en arriere-plan."""
        if not self._est_admin(reel=True):
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import validation_iq
        if validation_iq._ETAT["en_cours"]:
            return {"ok": False, "en_cours": True}
        import cote_marche                    # la cote marche se refait d'abord (la validation la lit)
        cote_marche.balayer_si_besoin()       # et une tranche du balayage SoldComps tout de suite
        cote_marche.passe_si_besoin(forcer=True)
        try:                                  # 18 nov 2026 : et l'audit Pro (les annonces Pro contre leurs comps, en coulisse)
            Api.audit_pro_si_besoin(forcer=True)
        except Exception as e:
            print("Audit Pro : " + repr(e)[:160], flush=True)
        return {"ok": bool(validation_iq.passe_si_besoin(forcer=True))}

    @staticmethod
    def _comps_audit(titre):
        """Les ventes deja connues de la MEME carte (cache et archives : aucun appel) : pour l'audit Pro, jamais montrees."""
        return vendues.memes_cache(titre, n=40, age_max=30 * 86400)

    @staticmethod
    def audit_pro_si_besoin(forcer=False):
        """18 nov 2026 (Mathieu : « la cote de la Pro doit s'auto-reguler avec les comps, sans que le client voie le
        background ») : une fois par semaine, en coulisse (audit_pro)."""
        import audit_pro
        return audit_pro.passe_si_besoin(DOSSIER, Api._comps_audit, lambda x: Api._radar_digne(x, None, None, True), forcer=forcer)

    def expert_etat(self):
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import slabiq_expert
        d = slabiq_expert.lire()
        try:
            import evergreen
            ev = evergreen.liste(150)
        except Exception:
            ev = []
        return {"ok": True, "faits": sorted(slabiq_expert.faits()), "mesure": slabiq_expert.mesure(), "params": d.get("params") or {},
                "dernier_essai": (d.get("historique") or [None])[-1], "evergreen": ev,
                "signalements": list(reversed((d.get("signalements") or [])[-40:])),
                "validation": {k: v for k, v in (d.get("validation") or {}).items() if k != "sortes"},
                "audit_pro": {k: (d.get("audit_pro") or {}).get(k) for k in ("le", "verifiees", "encans_finis", "surpayees", "part", "corrigees", "baisses", "retours", "questions")},
                "cote_marche": (lambda c: {"le": c.get("le"), "joueurs": c.get("n"), "ventes": c.get("ventes")})(__import__("cote_marche").lire())}

    def comparer(self, item_id=None, titre=None):
        """La feuille « Comparer » : la meme carte en Achat immediat, la moins chere d'abord (12 au plus)."""
        try:
            l = self._achat_immediat_meme(titre, item_id)
        except (RuntimeError, OSError) as e:
            return {"ok": False, "erreur": str(e)[:160]}
        return {"ok": True, "annonces": l[:12], "n": len(l)}

    def comparer_lot(self, items=None):
        """Pour les encans a l'ecran (8 au plus) : la moins chere de la meme carte en Achat immediat, si elle existe."""
        out = {}
        for x in (items or [])[:8]:
            if not isinstance(x, dict):
                continue
            iid = re.sub(r"[^0-9|v]", "", str(x.get("item_id") or ""))[:40]
            if not iid:
                continue
            try:
                l = self._achat_immediat_meme(x.get("titre"), iid)
            except (RuntimeError, OSError):
                break
            if l:
                out[iid] = {"des": l[0]["total"], "n": len(l), "url": l[0]["url"]}
        return {"ok": True, "items": out}

    def radar_suggestions(self):
        """Les pastilles de joueurs du questionnaire du Radar : les plus demandes et les recrues du moment (donnees publiques)."""
        try:
            import demande_legale
            import indice_joueurs
            top = self._radar_top(12)
            rec = indice_joueurs.top(8, "recrue", actifs=True) or demande_legale.populaires(8, recrues=True)
            rec = [x for x in rec if x["nom"] not in {t["nom"] for t in top}]
        except Exception:
            top, rec = [], []
        return {"ok": True, "joueurs": [{"nom": x["nom"], "equipe": x.get("equipe"), "recrue": x.get("recrue"), "hausse": x.get("hausse")}
                                         for x in (top + rec)[:16]]}

    _MES_DEALS = {}

    _MES_DEALS_N = {}

    def _mes_deals_garde(self):
        """« Mes deals » pour l'accueil : garde 10 min par compte (l'accueil s'ouvre souvent ; eBay n'est relu qu'aux 10 min)."""
        k = self._cle_tout()
        g = self._MES_DEALS.get(k)
        if g and time.time() - g[0] < 600 and k in self._MES_DEALS_N:
            return g[1]
        # 11 nov 2026 (Mathieu : « regarde le nombre de deals du Radar sur l'accueil et le nombre reel ») : le nombre de
        # l'accueil = le « Tout » du Radar. 24 nov 2026 : il est compte dans mes_deals (_radar_compter), une seule fois.
        r = self.mes_deals() or {}
        l = list(r.get("deals") or [])
        if not l:                     # 10 nov 2026 : sans prix cible, les annonces de SES joueurs (ou « a decouvrir »)
            vus = set()
            for g in (r.get("pour_toi") or []) + (r.get("types") or []) + (r.get("chauds") or []) + (r.get("decouvrir") or []):
                for x in g.get("annonces") or []:
                    if x["item_id"] not in vus:
                        vus.add(x["item_id"])
                        l.append({**x, "pourtoi": True, "sous_pct": 0})
            l = l[:24]
        if len(self._MES_DEALS) > 2000:
            self._MES_DEALS.clear()
        self._MES_DEALS[k] = (time.time(), l)
        return l

    def _cote_joueur(self, nom):
        """18 nov 2026 : la cote SlabIQ d'un joueur (bareme) + sa cote marche (90 j de ventes) : lettres pour tous, montants admin."""
        out = {}
        try:
            import indice_joueurs
            import bareme_iq as _bq
            import score_slab as _ss
            _v = indice_joueurs.indice(nom) or {}
            _c = _v.get("criteres") or {}
            _n, _l, _src = _bq.note_joueur(nom, _c, recrue=float(_c.get("recrue") or 0) >= 90, jeune=_ss._jeune(nom))
            if "en_feu" in (_v.get("pastilles") or []):
                _n = _bq.cran(_n, 1)
                _l = _bq.lettre_joueur(_n)
            out.update(note=round(_n, 1), lettre=_l, equipe=_v.get("equipe"), source=_src)
            _sj = _v.get("saison") or {}
            if _sj.get("cran") and not _bq.cotes_apprises().get(str(nom).lower()):      # 30 nov 2026 : pourquoi la cote bouge
                out["saison"] = {k: _sj.get(k) for k in ("cran", "raison", "rang", "sur", "pos", "ppm", "ref", "mj")}
            import cote_marche as _cm
            _m = _cm.joueur(nom)
            if _m:
                out["marche"] = {k: _m.get(k) for k in ("lettre", "lettre_valeur", "lettre_liquidite", "tendance_pct")}
                try:                                   # 21 nov 2026 : la date du dernier calcul (« a jour le ... »)
                    out["marche"]["maj"] = str(_cm.lire().get("le") or "")[:10] or None
                except Exception:
                    pass
                if self._est_admin():
                    out["marche"].update({k: _m.get(k) for k in ("n", "moyenne", "mediane", "par_semaine")})
            # 21 nov 2026 (Mathieu : « il faut le voir sur des plus grands time frames » ; « comme sur Amazon, le plus bas depuis
            # X jours ») : son marche vs son niveau habituel de 12 mois, depuis quand il est aussi bas / aussi haut, et le signal
            # (a acheter : etabli, cote A ou B, pas en creux sur la glace). Des ecarts en %, jamais un prix.
            try:
                import marche_joueurs as _mj
                _e = _mj.etat(nom)
                if _e:
                    lg = {k: _e.get(k) for k in ("vs_mediane_pct", "sous_sommet_pct", "bas_depuis_j", "haut_depuis_j", "hist_j")}
                    sg_ = _e.get("signal")
                    if sg_ == "acheter" and (not _v.get("actif") or "en_creux" in (_v.get("pastilles") or []) or str(_l or "E")[:1] not in ("A", "B")):
                        sg_ = None
                    if sg_ == "acheter" and not ACHAT_PROUVE and not self._est_admin():
                        sg_ = None                     # pas prouve : l'admin seulement (a l'essai)
                    if sg_ == "vendre" and not VENTE_PROUVEE:
                        sg_ = None                     # 23 nov 2026 : pas prouve au prix reel : retire pour tous
                    if sg_:
                        lg.update(signal=sg_, taux=_e.get("taux"), mois=_e.get("mois"), gain=_e.get("gain"))
                    out.setdefault("marche", {})["long"] = lg
            except Exception:
                pass
        except Exception:
            pass
        return out

    def tendance_joueur(self, nom):
        """10 nov 2026 : la tendance d'un joueur avec des donnees publiques seulement : sa forme LNH (5 derniers matchs) et
        sa popularite (visites Wikipedia, 30 derniers jours contre les 60 d'avant)."""
        out = {"ok": True, "joueur": nom, **self._pastilles_joueur(nom)}
        try:
            import indice_joueurs
            out["pourquoi"] = indice_joueurs.pourquoi(nom)
        except Exception as e:
            print("Pourquoi : " + repr(e), flush=True)
        try:                                   # 12 nov 2026 : ses cartes qui comptent le plus (nos ventes ; jamais un prix au public)
            import types_cartes
            out["types"] = types_cartes.du_joueur(nom, admin=self._est_admin())
        except Exception:
            out["types"] = None
        try:
            import demande_legale
            out["popularite"] = demande_legale.tendance(nom)
        except Exception:
            out["popularite"] = None
        try:
            import nhl
            f = nhl.forme(nom)
            out["forme"] = f if isinstance(f, dict) else None
        except Exception:
            out["forme"] = None
        out["iq"] = self._cote_joueur(nom)        # 18 nov 2026 (Mathieu : « toujours sa cote, ses 5 derniers matchs, son trending »)
        # 13 nov 2026 (Mathieu : « pourquoi les mouvements et les spikes de ventes ») : ses mouvements de l'annee et leurs causes
        # possibles (admin : les prix viennent d'eBay)
        if self._est_admin():
            try:
                import mouvements
                out["mouvements"] = mouvements.analyser(nom)
            except Exception as e:
                print("Mouvements : " + repr(e)[:200], flush=True)
        return out

    _EFFETS = {"le": 0.0, "v": None}

    def mouvements_effets(self):
        """13 nov 2026 (admin) : ce que chaque type d'evenement fait aux cartes, en general (refait au plus une fois par jour)."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import mouvements
        if Api._EFFETS["v"] is None or time.time() - Api._EFFETS["le"] > 86400:
            Api._EFFETS.update(v=mouvements.effets(), le=time.time())
        return {"ok": True, "effets": Api._EFFETS["v"], "joueurs": len(mouvements.journal()),
                "evenements": sum(len(v) for v in mouvements.journal().values())}

    def baseball_statut(self):
        """13 nov 2026 (admin ; Mathieu : « on va y aller avec le baseball ») : ou en est le baseball : joueurs MLB connus,
        fiches lues, ventes dans sa base a lui, moisson du jour, credits CompSniper des autres sports."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import mlb
        import thecardapi
        import historique
        st = mlb.statut()
        top = []
        try:
            F = mlb.fiches()
            for k, n in mlb.noms_du_marche(jours=30)[:15]:
                f = F.get(k) or {}
                top.append({"nom": f.get("nom") or k.title(), "ventes": n, "equipe": f.get("equipe"), "pos": f.get("pos"),
                            "recrue": mlb.recrue(f) if f else None, "prospect": mlb.prospect(f) if f else None})
        except Exception as e:
            print("Baseball (top) : " + repr(e), flush=True)
        import sports
        return {"ok": True, **st, "top": top, "moteurs": {k: sorted(v) for k, v in sports.MOTEURS.items()},
                "moisson": {"aujourdhui": thecardapi.utilisees("moisson_baseball"), "part": thecardapi.part_baseball(),
                            "derniere": thecardapi._ETAT.get("derniere_baseball")},
                "compsniper": {"utilises": historique.utilises_sports(),
                               "plafond": int(historique.budget_mois() * historique.part_autres_sports())}}

    def baseball_joueurs(self, filtre=None):
        """13 nov 2026 (admin ; Mathieu : « un selecteur Hockey / Baseball ; chaque ecran baseball s'allume quand il est
        pret ») : les joueurs de baseball qui se vendent (nos ventes de baseball, 30 jours) avec leur fiche MLB.
        filtre : recrues | prospects | vedettes. Jamais un prix."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import mlb
        F = mlb.fiches()
        out = []
        for k, n in mlb.noms_du_marche(jours=30, n_min=2, max_=400):
            f = F.get(k)
            j = _bb_resume(f, k, n)
            if filtre == "recrues" and not j["recrue"]:
                continue
            if filtre == "prospects" and not j["prospect"]:
                continue
            if filtre == "vedettes" and not j["vedette"]:
                continue
            out.append(j)
        return {"ok": True, "joueurs": out[:150], "fiches": len(F), "saison": mlb.saison()}

    def baseball_joueur(self, nom):
        """13 nov 2026 (admin) : la fiche MLB d'un joueur (stats publiques, trophees, 6 dernieres saisons). Jamais un prix."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import mlb
        k = mlb._n(nom)
        f = mlb.fiches().get(k)
        n = dict(mlb.noms_du_marche(jours=30, n_min=1, max_=2000)).get(k, 0)
        if not f:
            return {"ok": True, "joueur": _bb_resume(None, k, n), "fiche": None}
        return {"ok": True, "joueur": _bb_resume(f, k, n), "fiche": {kk: f.get(kk) for kk in ("nom", "equipe", "equipe_nom", "niveau", "pos", "lanceur",
                "naissance", "pays", "debut", "chandail", "an_repech", "ronde", "repech", "trophees_c", "hof", "saisons", "carriere")},
                "saisons": (f.get("par_saison") or [])[-6:]}

    def sports_marche(self, refaire=False):
        """13 nov 2026 (admin ; Mathieu : « prendre le 2e sport le plus vendu au Canada ; fie-toi aux ventes ») : la part
        estimee de chaque sport dans les ventes au Canada. Mesure gardee ; « refaire » relit (au plus une fois par heure)."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'administrateur"}
        import sports_marche
        r = sports_marche.lire()
        if refaire or not r:
            if r and time.time() - (datetime.fromisoformat(r["le"]).timestamp() if r.get("le") else 0) < 3600:
                return {"ok": True, **r, "trop_tot": True}
            r = sports_marche.mesurer()
        return {"ok": True, **r}

    def alerte_ajouter(self, q, prix_max):
        return marche.alerte_ajouter(self, q, prix_max)

    def alertes_liste(self):
        return marche.alertes_liste(self)

    def alerte_supprimer(self, aid):
        return marche.alerte_supprimer(self, aid)

    def notifications_lues(self):
        return marche.notifications_lues(self)

    def alertes_verifier(self):
        import alarmes
        if not alarmes.reglages(self)["prix_cible"]:          # 29 oct 2026 : decochee dans « Mes alertes »
            return {"ok": True, "alertes": 0, "nouvelles": 0, "coupee": True}
        return marche.verifier_alertes(self)

    # 29 oct 2026 (Mathieu : « l'utilisateur doit pouvoir regler ses alarmes de maniere simple » ; « il peut les cocher »)
    def alarmes_lire(self):
        import alarmes
        return {"ok": True, "alarmes": alarmes.reglages(self), "vente_prouvee": VENTE_PROUVEE}

    def alarmes_regler(self, d=None):
        import alarmes
        return {"ok": True, "alarmes": alarmes.regler(self, d or {})}

    def alarmes_mes_joueurs(self):
        import alarmes
        return {"ok": True, "envoyees": alarmes.mes_joueurs(self)}

    def alarmes_verifier(self):
        import alarmes
        r = {"ok": True, "envoyees": alarmes.verifier(self)}
        try:                                    # 29 oct 2026 : la watchlist (le reste de l'heure ; les fins d'encans : boucle de 5 min)
            import watchlist
            r["watchlist"] = watchlist.verifier(self)
        except Exception as e:
            print("Watchlist : " + repr(e), flush=True)
        try:                                    # 20 nov 2026 : l'analyse de prix de l'inventaire (comps)
            r["comps_inv"] = self.comps_inventaire()
        except Exception as e:
            print("Comps de l'inventaire : " + repr(e), flush=True)
        try:                                    # 20 nov 2026 : le prix final des encans finis de la watchlist
            import watchlist
            r["watch_finales"] = watchlist.finales(self)
        except Exception as e:
            print("Watchlist (prix finals) : " + repr(e), flush=True)
        try:                                    # 29 oct 2026 : la promotion des annonces programmees passees en ligne
            r["promos"] = self.promos_attente_appliquer()
        except Exception as e:
            print("Promos programmees : " + repr(e), flush=True)
        try:                                    # 29 oct 2026 : l'alerte de valeur des cartes de la collection (chaque semaine par carte)
            import suivi_valeur
            r["valeur"] = suivi_valeur.verifier(self)
        except Exception as e:
            print("Suivi valeur : " + repr(e), flush=True)
        try:                                    # 3 nov 2026 : la variation du prix de chaque carte (une fois par jour, sans credit)
            import tendance_cartes
            r["tendances"] = tendance_cartes.maj(self)
        except Exception as e:
            print("Tendance des cartes : " + repr(e), flush=True)
        return r

    # -- 29 oct 2026 (Mathieu : « une alarme quand la carte de ma collection prend ou perd de la valeur ») --
    def valeur_suivi(self, cid, actif=None):
        import suivi_valeur
        if actif is None:
            return suivi_valeur.etat(self, cid)
        r = suivi_valeur.regler(self, cid, bool(actif))
        if actif and r.get("ok") and not r.get("reference"):
            import threading                          # pas encore de valeur : la premiere, tout de suite, en arriere-plan
            import contextvars
            ctx_ = contextvars.copy_context()                    # 3 nov 2026 (revue) : le fil garde le compte
            threading.Thread(target=lambda: ctx_.run(self._suivi_premier, cid), daemon=True).start()
        return r

    def carte_valeur(self, cid):
        """31 oct 2026 (Mathieu : « pourquoi on voit pas la valeur de ma carte (mediane des last sold) ») : la valeur d'une
        carte de la collection = ses ventes reelles (la meme carte : meme parallele, meme numerotation). Valeur sure (2 ventes
        et plus qui se tiennent) sinon la mediane de ce qu'on a, en disant combien de ventes. Gardee si la carte n'en avait pas."""
        import suivi_valeur
        carte = self.carte_lire(cid)
        if not carte:
            return {"ok": False, "erreur": "Carte introuvable"}
        t = suivi_valeur._titre(carte)
        if len(t) < 6:
            return {"ok": True, "valeur": None, "n": 0}
        try:
            r = vendues.memes_annonce(t, n=24)
        except Exception as e:
            return {"ok": False, "erreur": str(e)}
        vs = self._ventes_inventaire([v for v in (r.get("ventes") or []) if v.get("prix")], carte)
        if not vs and not r.get("erreur"):
            self._comps_garder(cid, None, 0, False)
        if not vs:                      # rien de neuf (ou recherche indisponible) : la derniere valeur connue reste, dite comme telle
            return {"ok": True, "valeur": carte.get("valeur"), "n": 0, "gardee": carte.get("valeur") is not None, "erreur": r.get("erreur"),
                    **self._repere_annonces(carte, t)}
        sure, _pv = deals.valeur_sure(vs, t)
        val = sure if sure else round(statistics.median(float(v["prix"]) for v in vs), 2)
        # 5 nov 2026 (comme la CL Value) : des ventes qui datent -> la valeur suit l'indice du joueur depuis (indices.py)
        val, ajust = self._valeur_vieillie(val, _pv if sure and isinstance(_pv, list) else vs, carte)
        # 20 nov 2026 (Mathieu : « calculee avec les last comps, ponderation plus elevee aux ventes recentes, puis la mediane ») :
        # la reference de la pastille de prix (Bon prix / Trop cher) = la mediane ponderee par la recence des ventes retenues
        cv = deals.mediane_recente(_pv if sure and isinstance(_pv, list) else vs)
        # 21 nov 2026 (Mathieu : « je ne suis pas trop cher : c'est normal d'etre egal au plus haut comp, ou 10-15 % au-dessus de
        # la mediane ») : la plus haute vente retenue (sans les prix aberrants) est gardee ; un prix a ce niveau n'est pas « trop cher »
        try:
            import cartes_match as _cmh
            _mh, _gh = _cmh.mediane_robuste([float(v["prix"]) for v in (_pv if sure and isinstance(_pv, list) else vs) if v.get("prix")])
            haut = round(float(_gh[-1]), 2) if _gh else None
        except Exception:
            haut = None
        self._comps_garder(cid, cv if cv is not None else val, len(vs), bool(sure), haut)
        # 9 nov 2026 (revue « aucun faux indice ») : une valeur tiree d'une ou deux ventes qui ne se tiennent pas n'est pas
        # gardee (elle donnerait un faux « trop cher » dans l'inventaire) ; seulement une valeur sure ou 3 ventes et plus
        if sure or (carte.get("valeur") is None and len(vs) >= 3):
            self.carte_sauver({"id": cid, "valeur": val})
        recentes = sorted(vs, key=lambda v: str(v.get("le") or ""), reverse=True)
        approx = self._repere_annonces(carte, t) if not (sure or len(vs) >= 3) else {}
        return {"ok": True, "valeur": val, "n": len(vs), "sure": bool(sure), "derniere": (recentes[0].get("le") or "")[:10] or None,
                "ajustee": ajust, **approx}

    def _comps_garder(self, cid, val, n, sure, haut=None):
        """20 nov 2026 (Mathieu : « en Platine, je devrais voir si ma carte est bien pricee avec les comps ; j'avais une Tua
        Tagovailoa a 120 qui en vaut 40 ») : le resultat des comps de la carte, garde a part de sa valeur (jamais confondu avec
        une valeur entree a la main), avec la date : l'analyse de prix de l'inventaire le lit."""
        with _verrou:
            c = self._db()
            try:
                c.execute("UPDATE cartes SET comps_valeur=?, comps_n=?, comps_sure=?, comps_le=?, comps_haut=? WHERE id=?",
                          (val, int(n or 0), 1 if sure else 0, datetime.now().isoformat(timespec="seconds"), haut, cid))
                c.commit()
            finally:
                c.close()

    COMPS_INV_HEURE = 12            # cartes analysees par heure (une recherche de ventes chacune, cache 30 min)
    COMPS_INV_JOURS = 7             # une analyse vaut une semaine

    def comps_inventaire(self, n=None):
        """20 nov 2026 : chaque heure, les cartes pas vendues (en stock ou sur eBay) sans analyse de prix de moins d'une
        semaine passent par leurs comps (carte_valeur). Admin et Platine seulement (les comps : comps_permis)."""
        if not comps_permis(self):
            return 0
        lim = (datetime.now() - timedelta(days=self.COMPS_INV_JOURS)).isoformat(timespec="seconds")
        with _verrou:
            c = self._db()
            try:
                ids = [r[0] for r in c.execute("SELECT id FROM cartes WHERE statut IN ('En stock', 'Listée') AND (comps_le IS NULL OR comps_le < ?) "
                                               "ORDER BY CASE WHEN statut='Listée' THEN 0 ELSE 1 END, COALESCE(prix_demande, 0) DESC LIMIT ?",
                                               (lim, int(n or self.COMPS_INV_HEURE)))]
            finally:
                c.close()
        fait = 0
        for i in ids:
            try:
                self.carte_valeur(i)
                fait += 1
            except Exception as e:
                print("Comps de l'inventaire : " + repr(e)[:160], flush=True)
        return fait

    def _repere_annonces(self, carte, titre=None, res=None):
        # 10 nov 2026 (Mathieu : « legaux a 100 % ») : licence de l'API eBay §9.5 : les annonces lues par l'API ne servent
        # plus a calculer un prix. Coupe par defaut ; LR_PRIX_ANNONCES=1 seulement avec l'accord ecrit d'eBay.
        if not prix_annonces_permis():
            return {}
        return self._repere_annonces0(carte, titre, res)

    def _repere_annonces0(self, carte, titre=None, res=None):
        """9 nov 2026 (Mathieu : « pourquoi on ne voit toujours pas si la carte est dans le bon range de prix ? ») : sans ventes
        reelles sures, le repere = la mediane des MEMES cartes en vente sur eBay moins 10 % (comme le prix suggere : les annonces
        demandent souvent trop), 3 annonces et plus. Garde sur la carte (dit comme tel dans l'app : « annonces »)."""
        import cartes_match
        import suivi_valeur
        t = titre or suivi_valeur._titre(carte)
        try:
            if res is None:
                if not cartes_match.est_carte(t):
                    return {}
                cib = cartes_match.cible_titre(t, carte.get("joueur"))
                res = ebay_compte.rechercher(cartes_match.requete_ebay(cib) or t, categorie=CATEGORIE_CARTES, limite=100, fond=False)
                _c, res, _e = cartes_match.filtrer_carte(t, res, carte.get("joueur"), exclure_id=carte.get("item_number"))
            tot = [round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2) for x in res if x.get("prix_cad")]
            med, garde = cartes_match.mediane_robuste(tot)
        except Exception as e:
            print("Repere annonces : " + repr(e), flush=True)
            return {}
        if not med or len(garde) < 3:
            return {}
        v = round(med * (1 - RABAIS_ANNONCES), 2)
        if carte.get("id"):
            c = self._db()
            try:
                c.execute("UPDATE cartes SET valeur_annonces=?, valeur_annonces_n=?, valeur_annonces_le=? WHERE id=?",
                          (v, len(garde), datetime.now().strftime("%Y-%m-%d"), carte["id"]))
                c.commit()
            finally:
                c.close()
        return {"approx": v, "n_annonces": len(garde)}

    JOURS_INVENTAIRE = 90

    def _ventes_inventaire(self, vs, carte=None, jours=None):
        """6 nov 2026 (Mathieu : « pour eviter de prendre mes achats en consideration et etre pres du marche actuel, prendre
        seulement les ventes des 3 derniers mois pour l'ajustement du prix des cartes dans l'inventaire ») : les ventes qui
        servent a la valeur d'une carte de l'inventaire : 90 jours au plus (meme un hit), et jamais un de tes achats eBay
        (son numero d'annonce ; pour la carte elle-meme, aussi la vente au prix paye, a 2 jours de son achat)."""
        jours = jours or self.JOURS_INVENTAIRE
        ids, propres = set(), []
        try:
            c = self._db()
            try:
                c.execute(self._SQL_ACHATS)
                for iid, cout, date, cid in c.execute("SELECT item_id, cout, date, carte_id FROM achats_ebay"):
                    if iid:
                        ids.add(str(iid))
                    if carte and cid is not None and cid == carte.get("id") and cout and date:
                        propres.append((str(date)[:10], float(cout)))
            finally:
                c.close()
        except Exception as e:
            print("Ventes inventaire (achats) : " + repr(e), flush=True)

        def mon_achat(v):
            iv = str(v.get("item_id") or "") or vendues._id_vente(v) or ""
            if iv and iv in ids:
                return True
            try:
                p, d = float(v.get("prix")), datetime.fromisoformat(str(v.get("le"))[:10])
            except (TypeError, ValueError):
                return False
            for da, cout in propres:
                try:
                    if abs((d - datetime.fromisoformat(da)).days) <= 2 and abs(p - cout) <= max(1.0, 0.05 * cout):
                        return True
                except ValueError:
                    pass
            return False
        return [v for v in vs or [] if deals._jours(v) <= jours and not mon_achat(v)]

    @staticmethod
    def _valeur_vieillie(val, ventes, carte):
        """La valeur des ventes, ajustee par l'indice du joueur si ces ventes datent (mediane des dates > 14 jours)."""
        try:
            import indices
            ds = sorted(str(v.get("le") or "")[:10] for v in ventes or [] if v.get("le"))
            if not ds or not val:
                return val, None
            return indices.ajuster(val, ds[len(ds) // 2], (carte or {}).get("joueur"), (carte or {}).get("sport"))
        except Exception as e:
            print("Valeur vieillie : " + repr(e), flush=True)
            return val, None

    def _suivi_premier(self, cid):
        import suivi_valeur
        try:
            carte = self.carte_lire(cid)
            v = suivi_valeur.valeur_actuelle(carte, api=self) if carte else None
            if v:
                suivi_valeur._maj(self, cid, reference=v, derniere=v, verifie_le=datetime.now().isoformat(timespec="seconds"))
                c = self._db()
                try:
                    c.execute("UPDATE cartes SET valeur=? WHERE id=? AND valeur IS NULL", (v, cid))
                    c.commit()
                finally:
                    c.close()
        except Exception as e:
            print("Suivi valeur (1re) : " + repr(e), flush=True)

    # -- 29 oct 2026 (Mathieu : « une etoile pour l'enregistrer dans une watchlist ») --
    def watch_ajouter(self, x):
        import watchlist
        r = watchlist.ajouter(self, x)
        try:                                     # 11 nov 2026 : un signal de la communaute (une carte suivie)
            import communaute
            if isinstance(x, dict) and (not isinstance(r, dict) or r.get("ok", True)):
                communaute.noter_titre(x.get("titre"), "watch")
        except Exception:
            pass
        return r

    def watch_retirer(self, item_id):
        import watchlist
        return watchlist.retirer(self, item_id)

    def watch_retirer_lot(self, item_ids=None):
        import watchlist
        return watchlist.retirer_lot(self, item_ids)

    def watch_liste(self):
        import watchlist
        return watchlist.liste(self)

    def watch_regler(self, d):
        import watchlist
        return watchlist.regler(self, d)

    def watch_vers_ebay(self, ids=None):
        """31 oct 2026 : envoie la watchlist de l'app dans la watchlist eBay du compte connecte (un geste de l'utilisateur)."""
        import watchlist
        return watchlist.vers_ebay(self, ids)

    def watch_gixen(self):
        """31 oct 2026 : les mises rapides (Gixen), pour l'admin seulement."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l'admin"}
        import watchlist
        return watchlist.gixen(self)

    def watch_preparer(self):
        """31 oct 2026 (Mathieu : « SlabCoach prepare la mise ; l'utilisateur entre son montant, ca ouvre eBay ; il lui
        reste juste a dire oui ») : les encans de la watchlist prets a miser (pour tous ; rien n'est mise par SlabCoach)."""
        import watchlist
        return watchlist.preparer(self)

    def watch_mise_max(self, item_id, valeur=None, montant=None, devise=None, leger=False):
        import watchlist
        return watchlist.mise_max(self, item_id, valeur, montant, devise, liste_=not leger)

    def watch_proches(self):
        """Boucle du serveur (5 min) : les encans suivis qui finissent bientot, relus sur eBay."""
        import watchlist
        return {"ok": True, "envoyees": watchlist.verifier(self, proches=True)}

    _TENDANCES = {"le": 0.0, "v": None}
    _DEMARRE = time.time()                                  # 3 nov 2026 : le demarrage du serveur (le calme des 3 premieres minutes)
    _TENDANCES_VERROU = threading.Lock()

    def tendances(self):
        """28 oct 2026 (vitesse) : 2 a 6 s de calcul, le meme resultat pour tous les comptes : garde 15 min."""
        if not comps_permis(self):              # 10 nov 2026 : comps = admin seulement (lancement)
            return {"ok": True, "coupe": True, "hausses": [], "baisses": [], "plus_vendues": [], "indice": None}
        # 3 nov 2026 (Render : « health check timed out ») : le calcul (plusieurs secondes, 1 seul serveur) ne bloque plus une
        # requete : la derniere version est servie tout de suite et la nouvelle se calcule a cote, une seule a la fois
        import threading as _th
        import time as _t
        import comptes as _cp
        T = Api._TENDANCES
        ch = os.path.join(_cp.DONNEES, "tendances_cache.json")
        if T["v"] is None:                                   # au demarrage : la derniere version gardee sur le disque
            with Api._TENDANCES_VERROU:
                if T["v"] is None:
                    try:
                        with open(ch, encoding="utf-8") as f:
                            g = json.load(f)
                        T["v"], T["le"] = g["v"], float(g.get("le") or 0)
                    except (OSError, ValueError, KeyError, TypeError):
                        pass
        # 3 nov 2026 (Mathieu : « tellement long apres une mise a jour ») : le calcul complet (toute la base des ventes) est
        # lourd ; aux 60 min (une tendance sur 14 jours ne bouge pas en 15 min), et jamais dans les 3 minutes apres un
        # demarrage si une version est deja gardee
        calme = T["v"] is not None and _t.time() - Api._DEMARRE < deals.CALME_S
        # 12 dec 2026 (serveur plein a 4,0 Go : le Radar mettait des minutes) : le calcul roule dans un processus enfant
        # (enfant.tendances_passe) qui ecrit le fichier ; ici on le RELIT quand l'enfant a fini. Un essai rate (pas assez de
        # memoire libre, erreur) n'est pas retente avant 10 minutes : la derniere version reste servie.
        if (T["v"] is None or _t.time() - T["le"] > 3600) and not T.get("calcul") and not calme and _t.time() - T.get("essai_le", 0) > 600:
            T["calcul"] = True
            import enfant as _enf
            tache = _enf.tendances_passe()

            def fini():
                try:
                    with open(ch, encoding="utf-8") as f:
                        g = json.load(f)
                    if float(g.get("le") or 0) > T["le"]:
                        T["v"], T["le"] = g["v"], float(g["le"])
                except (OSError, ValueError, KeyError, TypeError):
                    pass
                T["essai_le"] = _t.time()
                T["calcul"] = False

            def refaire():                   # sans enfant (tests, Windows) : le meme calcul dans un fil, puis la relecture
                try:
                    tache()
                except Exception as e:
                    print("Tendances : " + repr(e), flush=True)
                finally:
                    fini()
            _enf.fil(refaire, "tendances", "enfant", "tendances_enfant", fin=fini, mo_min=_enf.TENDANCES_MO)
        if T["v"] is None:                                   # le tout premier calcul : l'ecran dit d'attendre un peu
            return {"ok": False, "hausses": [], "baisses": [], "plus_vendues": [], "records": [], "calcul": True}
        return T["v"]

    def pouls(self, langue=None):
        """27 oct 2026 : le pouls du hobby (segments qui chauffent, mesures sur ventes reelles)."""
        if not comps_permis(self):              # 10 nov 2026 : comps = admin seulement (lancement)
            return {"ok": True, "coupe": True, "segments": []}
        import pouls
        return pouls.resume(langue or self.reglages_lire().get("langue") or "fr")

    def astuces_baseball(self, langue=None):
        """18 nov 2026 : les astuces du baseball (sources verifiees), pour l'apercu baseball."""
        import astuces
        return {"ok": True, "astuces": astuces.astuces_baseball("en" if langue == "en" else "fr")}

    def astuces(self, force=False, langue=None):
        """26 oct 2026 - « Le savais-tu ? » : astuces verifiees (calculees sur les vraies ventes ou sourcees), pour l'accueil."""
        import astuces
        rg = self.reglages_lire()
        l = astuces.liste(self, rg.get("niveau"), bool(force), "en" if (langue or rg.get("langue")) == "en" else "fr")
        if not comps_permis(self):
            # 10 nov 2026 (lancement 100 % legal) : pour le public, seulement les astuces qui ne viennent PAS des ventes ni des
            # annonces eBay : LNH, checklists et cotes du fabricant, tirages, tes reglages, articles de presse cites
            def legale(x):
                src = (str(x.get("source") or "") + " " + str(x.get("texte") or "")).lower()
                return not any(m in src for m in ("soldcomps", "ebay", "ventes réelles", "real sales", "real ebay"))
            l = [x for x in l if legale(x)]
        return {"ok": True, "astuces": l}

    def collection(self):
        return marche.collection(self)

    # 1er nov 2026 (Mathieu : « CollX et Collectr, on doit etre mieux ») : la collection par sets, sa valeur dans le temps, l'export
    def collection_sets(self):
        import collection_sets
        return collection_sets.sets(self)

    # 20 nov 2026 (guide docs/GUIDE_ACCROCHE.md, Mathieu : « va s'y Picasso ») : ce qui fait rester, en vrai.
    #  - « Pour bien partir » : 5 etapes ; celles deja faites sont cochees (le compte, eBay relie) : on part a 2/5, pas a 0
    #    (progres offert, Nunes et Dreze 2006). Rien de faux : chaque coche est un etat reel.
    #  - le set le plus proche d'etre complet : « il te manque 3 cartes » (plus on est pres du but, plus on accelere ; Kivetz 2006)
    _PROGRES = {}

    def accueil_progres(self):
        import forfaits
        cle = self.chemin_db
        r = self.reglages_lire()
        try:
            eb = bool(ebay_compte.statut().get("connecte"))
        except Exception:
            eb = False
        c = self._db()
        try:
            nb = c.execute("SELECT COUNT(*) FROM cartes").fetchone()[0]
        finally:
            c.close()
        p = r.get("deals_profil") if isinstance(r.get("deals_profil"), dict) else {}
        etapes = [{"k": "compte", "fait": True}, {"k": "ebay", "fait": eb}, {"k": "carte", "fait": nb > 0},
                  {"k": "joueurs", "fait": bool(p.get("favoris") or p.get("collectionne"))},
                  {"k": "budget", "fait": float(r.get("budget_mois") or 0) > 0}]
        out = {"ok": True, "etapes": etapes, "faites": sum(1 for e in etapes if e["fait"]), "total": len(etapes),
               "cache": bool(r.get("depart_cache")), "set": None}
        m = Api._PROGRES.get(cle)                   # le set le plus proche : calcul plus lourd, garde 5 min ; les etapes : toujours fraiches
        if m and time.time() - m[0] < 300:
            out["set"] = m[1]
            return out
        try:
            import collection_sets
            best = None
            for pr in collection_sets.sets(self).get("produits") or []:
                for so in pr.get("sous") or []:
                    manque = so["total"] - so["possedees"]
                    # loin du but, ca decourage (Cao, Reimann, Brucks 2025) : seulement a 50 % et plus, ou 10 cartes ou moins
                    if so["possedees"] >= 3 and 0 < manque and so["total"] >= 5 and (so["pct"] >= 50 or manque <= 10):
                        k = (so["possedees"] / so["total"], -manque)
                        if not best or k > best[0]:
                            best = (k, {"pid": pr["id"], "produit": pr["nom"], "sous": so["nom"], "possedees": so["possedees"],
                                        "total": so["total"], "manque": manque, "pct": so["pct"]})
            out["set"] = best[1] if best else None
        except Exception as e:
            print("Progres (sets) : " + repr(e)[:160], flush=True)
        Api._PROGRES[cle] = (time.time(), out["set"])
        return out

    def depart_cacher(self):
        self.reglages_sauver({"depart_cache": True})
        return {"ok": True}

    def collection_checklist(self, pid, sous):
        import collection_sets
        return collection_sets.checklist(self, pid, sous)

    def collection_valeur(self):
        if not comps_permis(self):              # 10 nov 2026 : comps = admin seulement (lancement)
            return {"ok": True, "coupe": True}
        import collection_sets
        return collection_sets.valeur(self)

    def collection_csv(self):
        import collection_sets
        return collection_sets.csv_texte(self)

    def calendrier(self):
        return marche.calendrier()

    def conseils(self, force=False, langue=None):
        """26 oct 2026 - la zone Conseils de l'accueil (IA, 6 h par compte ; sinon par regles)."""
        import conseils
        r = self.reglages_lire()
        return conseils.obtenir(self, mode=r.get("mode") or "vendeur", langue=langue or r.get("langue") or "fr", force=bool(force))

    def budget_etat(self):
        """25 oct 2026 (Mathieu : « qu'il fasse un choix éclairé avec ses sous durement gagnés tout en s'assurant qu'il
        ne dépasse pas son budget ») : budget du mois, ce qui est deja depense (achats eBay du compte, synchro) et le reste."""
        r = self.reglages_lire()
        budget = float(r.get("budget_mois") or 0)
        m0 = datetime.now().strftime("%Y-%m")
        c = self._db()
        try:
            c.execute("CREATE TABLE IF NOT EXISTS achats_ebay (item_id TEXT, n INTEGER, titre TEXT, cout REAL, devise TEXT, "
                      "date TEXT, carte_id INTEGER, PRIMARY KEY (item_id, n))")
            l = _dicts(c.execute("SELECT titre, cout, date FROM achats_ebay WHERE date LIKE ? ORDER BY date DESC", (m0 + "%",)))
            l = [x for x in l if cartes_match.est_carte(x.get("titre"))]
        finally:
            c.close()
        dep = round(sum(x["cout"] or 0 for x in l), 2)
        return {"ok": True, "mois": m0, "budget": budget, "depense": dep, "reste": round(budget - dep, 2) if budget else None,
                "nb_achats": len(l), "achats": l[:8], "pct": round(100 * dep / budget) if budget else None}

    def couts_depuis_achats(self, achats=None):
        """25 oct 2026 - le cout d'acquisition des cartes ACHETEES sur eBay (comme Hall of Cardz) : chaque achat
        (role acheteur, 90 jours) est relie a la carte de l'inventaire qui lui ressemble le plus (meme joueur, meme
        carte, mise en vente apres l'achat), et son cout reel paye devient le cout de la carte. Une carte achetee
        ailleurs : l'utilisateur entre son cout lui-meme. Jamais un cout deja entre n'est remplace."""
        import difflib
        if achats is None:
            try:
                achats = ebay_compte.achats(90)
            except RuntimeError as e:             # 24 nov 2026 (audit) : « Compte eBay non connecté » arrivait en « Erreur du serveur »
                return {"ok": False, "erreur": str(e)[:200], "achats": 0, "relies": 0}
        taux = 1 / float(self.taux_change().get("usd") or 0.72)                  # 1 $ US -> $ CA
        res = {"achats": len(achats), "relies": 0}
        with _verrou:
            c = self._db()
            try:
                c.execute("CREATE TABLE IF NOT EXISTS achats_ebay (item_id TEXT, n INTEGER, titre TEXT, cout REAL, devise TEXT, "
                          "date TEXT, carte_id INTEGER, PRIMARY KEY (item_id, n))")
                for x in achats:
                    if x.get("cout_total") is None or not cartes_match.est_carte(x.get("titre")):
                        continue                               # 18 nov 2026 : seulement les cartes (pas un cadre, des sleeves)
                    cout = x["cout_total"] / max(1, x.get("quantite") or 1)
                    cout = round(cout * (taux if (x.get("devise") or "CAD") == "USD" else 1.0), 2)
                    for k in range(max(1, x.get("quantite") or 1)):
                        c.execute("INSERT OR IGNORE INTO achats_ebay (item_id, n, titre, cout, devise, date) VALUES (?,?,?,?,?,?)",
                                  (str(x["item_id"]), k, x.get("titre") or "", cout, "CAD", x.get("date")))
                libres = _dicts(c.execute("SELECT rowid AS rid, * FROM achats_ebay WHERE carte_id IS NULL"))
                cartes = _dicts(c.execute("SELECT id, titre, joueur, cree_le, debut FROM cartes WHERE COALESCE(cout, 0) = 0 "
                                          "AND COALESCE(titre, '') <> ''"))
                pris = {r[0] for r in c.execute("SELECT carte_id FROM achats_ebay WHERE carte_id IS NOT NULL")}
                for a in sorted(libres, key=lambda z: str(z.get("date") or "")):
                    cib = cartes_match.cible_titre(a["titre"])
                    meilleur, score_m = None, 0.0
                    for k in cartes:
                        if k["id"] in pris:
                            continue
                        quand = str(k.get("debut") or k.get("cree_le") or "")[:10]
                        if quand and a.get("date") and quand < str(a["date"])[:10]:
                            continue                                   # mise en vente avant l'achat : pas cette carte
                        if cartes_match.raisons_refus(cib, k["titre"]):
                            continue
                        sc = difflib.SequenceMatcher(None, cartes_match.norm(a["titre"]), cartes_match.norm(k["titre"])).ratio()
                        if sc > score_m:
                            meilleur, score_m = k, sc
                    if meilleur and score_m >= 0.45:
                        c.execute("UPDATE cartes SET cout=?, note=TRIM(COALESCE(note,'') || ' Coût : achat eBay #' || ?) WHERE id=? "
                                  "AND COALESCE(cout,0)=0", (a["cout"], a["item_id"], meilleur["id"]))
                        c.execute("UPDATE achats_ebay SET carte_id=? WHERE rowid=?", (meilleur["id"], a["rid"]))
                        self._profit_juste(c, meilleur["id"])
                        pris.add(meilleur["id"])
                        res["relies"] += 1
                c.commit()
            finally:
                c.close()
        try:                                             # 14 nov 2026 : puis les cartes qui ont deja un cout (vendues, sur eBay)
            res["relies"] += self.lier_achats_auto(force=True)
        except Exception as e:
            print("Achats relies tout seuls : " + repr(e)[:160], flush=True)
        try:                                             # 20 nov 2026 : le reste entre tout seul dans l'inventaire
            res["ajoutes"] = self.achats_ajouter_auto()
        except Exception as e:
            print("Achats ajoutes tout seuls : " + repr(e)[:160], flush=True)
        return {"ok": True, **res}

    # 20 nov 2026 (Mathieu : « les cartes achetees sont necessairement dans ton inventaire : le bouton Ajouter fait juste du bruit ;
    # tout doit etre automatise, pour les utilisateurs aussi ») : chaque achat eBay (une carte) qui n'est relie a aucune carte
    # devient une carte de l'inventaire, avec le vrai prix paye. Un collectionneur (mode acheteur ou objectif collection) : dans sa
    # Collection ; un vendeur : en Reserve. Une carte supprimee par la personne ne revient pas (l'achat garde son lien).
    def _reparer_collection_fusion(self):
        """30 nov 2026 (la carte d'Austin Wolf) : une fois par compte : une carte qui etait dans la Collection d'un compte fusionne
        ici, et qui s'est retrouvee dans « Achetees » apres la fusion (la correction du 20 nov refaite par erreur), retourne dans
        la Collection. La meme carte = meme titre et meme photo ; rien n'est efface."""
        import sqlite3
        cible = comptes.courant()
        n = 0
        for autre in comptes.par_champ("fusionne_dans", cible) if cible else []:
            with comptes.utiliser(autre):
                ch = self.chemin_db
            if not os.path.isfile(ch):
                continue
            cx = sqlite3.connect(ch, timeout=30)
            try:
                coll = {(r[0] or "", r[1] or "") for r in cx.execute(
                    "SELECT titre, photo FROM cartes WHERE emplacement='Collection' AND statut='En stock'")}
            except sqlite3.OperationalError:
                coll = set()
            finally:
                cx.close()
            if not coll:
                continue
            with _verrou:
                c = self._db()
                try:
                    for cid_, t, ph in c.execute("SELECT id, titre, photo FROM cartes WHERE emplacement='Réserve' AND statut='En stock' "
                                                 "AND source='achat eBay'").fetchall():
                        if (t or "", ph or "") in coll:
                            n += c.execute("UPDATE cartes SET emplacement='Collection' WHERE id=?", (cid_,)).rowcount
                    c.commit()
                finally:
                    c.close()
        if n:
            print(f"Collection : {n} carte(s) remise(s) dans la Collection apres la fusion", flush=True)
        self.reglages_sauver({"fusion_coll_reparee": True})
        return n

    def achats_ajouter_auto(self):
        # 20 nov 2026 (Mathieu : « ou sont tous mes cartes ?! ») : un achat eBay arrive dans « Achetees » (la Reserve), pour tout
        # le monde. Avant, en mode collection, il allait direct dans la Collection et disparaissait de « Achetees ».
        rg = self.reglages_lire()
        emp = "Réserve"
        if not rg.get("fusion_coll_reparee"):
            try:
                self._reparer_collection_fusion()
            except Exception as e:
                print("Collection (fusion) : " + repr(e)[:160], flush=True)
        with _verrou:
            c = self._db()
            try:
                self._achats_table(c)
                # une seule fois par compte : les copies automatiques deja rangees dans la Collection reviennent dans « Achetees »
                if not rg.get("auto_coll_corrige"):
                    cols_ = {r[1] for r in c.execute("PRAGMA table_info(cartes)")}
                    if "source" in cols_ and "emplacement" in cols_:
                        # 30 nov 2026 : seulement les copies d'AVANT le 21 nov (l'ancien comportement) ; une carte ajoutee ensuite
                        # et rangee dans la Collection par la personne y reste
                        cur = c.execute("UPDATE cartes SET emplacement='Réserve' WHERE source='achat eBay' AND emplacement='Collection' "
                                        "AND statut='En stock' AND COALESCE(item_number,'')='' AND COALESCE(cree_le,'') < '2026-11-21' "
                                        "AND id IN (SELECT carte_id FROM achats_ebay WHERE carte_id IS NOT NULL)")
                        if cur.rowcount:
                            print(f"Achats : {cur.rowcount} copie(s) automatique(s) remise(s) dans Achetees", flush=True)
                        c.commit()
                n_ph = Api._photo_achat_vers_carte(c)          # 21 nov 2026 : les cartes deja ajoutees sans photo recoivent celle de leur achat
                if n_ph:
                    print(f"Achats : {n_ph} carte(s) ont recu la photo de leur achat", flush=True)
                # les liens vers une carte qui n'existe plus (supprimee avant le 20 nov 2026) : retires, jamais reajoutes
                c.execute("UPDATE achats_ebay SET carte_id=-1 WHERE carte_id > 0 AND carte_id NOT IN (SELECT id FROM cartes)")
                c.commit()
                # 20 nov 2026 (Mathieu : « c'est pas une carte, c'est un cadre signe ; faut un garde-fou pour pas que le monde
                # importe des tables de cuisine et des chaudrons dans leurs cartes ») : seules les CARTES entrent toutes seules
                # (cartes_match.est_carte : un cadre, une photo 8x10, une rondelle, un chandail, des toploaders : non)
                libres = [(r[0], r[1]) for r in c.execute("SELECT item_id, n, titre FROM achats_ebay WHERE carte_id IS NULL ORDER BY date")
                          if cartes_match.est_carte_seule(r[2])]
                # une seule fois : les objets deja entres tout seuls (jamais touches, jamais en vente) ressortent de l'inventaire
                if not rg.get("non_cartes_retires"):
                    faux = [r for r in c.execute("SELECT k.id, k.titre, a.rowid FROM cartes k JOIN achats_ebay a ON a.carte_id = k.id "
                                                 "WHERE k.source = 'achat eBay' AND k.statut = 'En stock' AND COALESCE(k.item_number, '') = ''")
                            if not cartes_match.est_carte_seule(r[1])]
                    for kid, _t, rid in faux:
                        c.execute("DELETE FROM cartes WHERE id=?", (kid,))
                        c.execute("UPDATE achats_ebay SET carte_id=NULL WHERE rowid=?", (rid,))
                    if faux:
                        print(f"Achats : {len(faux)} objet(s) qui ne sont pas des cartes retire(s) de l'inventaire", flush=True)
                    c.commit()
            finally:
                c.close()
        if not rg.get("non_cartes_retires"):
            try:
                self.reglages_sauver({"non_cartes_retires": True})
            except Exception as e:
                print("Achats (reglage) : " + repr(e)[:120], flush=True)
        if not rg.get("auto_coll_corrige"):
            try:
                self.reglages_sauver({"auto_coll_corrige": True})
            except Exception as e:
                print("Achats (reglage) : " + repr(e)[:120], flush=True)
        n = 0
        for item_id, k in libres:
            r = self.achat_vers_inventaire(item_id, k, emp)
            n += 1 if r.get("ok") and not r.get("deja") else 0
        if n:
            print(f"Achats ajoutes tout seuls a l'inventaire : {n}", flush=True)
        try:
            self.achats_fusionner_doublons()
        except Exception as e:
            print("Achats (doublons) : " + repr(e)[:160], flush=True)
        return n

    # 20 nov 2026 : une carte ajoutee toute seule depuis un achat eBay, puis la meme carte creee a la main (une photo pour la vendre,
    # un scan) : l'app garde la carte creee par la personne, lui donne le prix paye et l'achat, et retire la copie automatique.
    # Prudent : la copie n'a jamais ete mise en vente, c'est la MEME carte (cartes_match), creee apres l'achat, du meme joueur.
    def achats_fusionner_doublons(self):
        import difflib
        with _verrou:
            c = self._db()
            try:
                self._achats_table(c)
                auto = _dicts(c.execute("SELECT k.id, k.titre, k.cout, a.item_id, a.n, a.date, a.rowid AS rid FROM cartes k JOIN achats_ebay a ON a.carte_id = k.id "
                                        "WHERE k.source = 'achat eBay' AND k.statut = 'En stock' AND COALESCE(k.item_number, '') = ''"))
                if not auto:
                    return 0
                autres = _dicts(c.execute("SELECT id, titre, joueur, cout, cree_le FROM cartes WHERE COALESCE(source, '') <> 'achat eBay' "
                                          "AND statut IN ('En stock', 'Listée', 'Vendue') AND COALESCE(titre, '') <> ''"))
                pris = {r[0] for r in c.execute("SELECT carte_id FROM achats_ebay WHERE carte_id IS NOT NULL")}
            finally:
                c.close()
        autres = [k for k in autres if k["id"] not in pris]
        faits, groupes = [], {}
        for a in auto:
            cib = cartes_match.cible_titre(a["titre"] or "")
            j = cartes_match.norm(cib.get("joueur") or "")
            if not j:
                continue
            cands = [k for k in autres
                     if str(k.get("cree_le") or "")[:10] >= str(a.get("date") or "")[:10]
                     and j.split()[-1] in cartes_match.norm(k.get("joueur") or k["titre"])
                     and not (k.get("cout") and abs(float(k["cout"]) - float(a["cout"] or 0)) > max(1.0, 0.05 * float(a["cout"] or 0)))
                     and not cartes_match.raisons_refus(cib, k["titre"])
                     and difflib.SequenceMatcher(None, cartes_match.norm(a["titre"]), cartes_match.norm(k["titre"])).ratio() >= 0.45]
            if cands:
                groupes.setdefault(frozenset(k["id"] for k in cands), []).append(a)
        # une seule carte possible : reliee ; des copies identiques (2 achats, 2 cartes faites a la main) : reliees une a une
        for ids, l in groupes.items():
            if len(l) == len(ids):
                faits += list(zip(sorted(l, key=lambda a: str(a.get("date") or "")), sorted(ids)))
        for a, cid in faits:
            with _verrou:
                c = self._db()
                try:
                    c.execute("UPDATE achats_ebay SET carte_id=? WHERE rowid=?", (cid, a["rid"]))
                    c.execute("UPDATE cartes SET cout=?, note=TRIM(COALESCE(note,'') || ' Coût : achat eBay #' || ?) WHERE id=? AND COALESCE(cout,0)=0",
                              (a["cout"], a["item_id"], cid))
                    self._profit_juste(c, cid)
                    c.commit()
                finally:
                    c.close()
            self.carte_supprimer(a["id"])
        if faits:
            print(f"Achats : {len(faits)} copie(s) automatique(s) fusionnee(s) avec la carte creee a la main", flush=True)
        return len(faits)

    # 14 nov 2026 (Mathieu : « dans l'onglet Bought, quand la carte est liee a une vente, elle doit etre retiree, c'est un
    # doublon ; l'app doit faire les ajustements ») : un achat eBay pas encore relie dont la carte est DEJA dans l'inventaire
    # (en stock, sur eBay ou vendue) se relie tout seul a elle : il sort de « Achetees » (une carte vendue ou sur eBay n'y est
    # pas) et la carte garde le vrai prix paye. Prudent : la MEME carte (cartes_match), mise en vente apres l'achat, un cout
    # vide ou egal au prix paye (5 %), et UNE seule carte possible (deux copies identiques : on ne devine pas).
    _LIER_AUTO_LE = 0.0

    def lier_achats_auto(self, force=False):
        if not force and time.time() - Api._LIER_AUTO_LE < 600:
            return 0
        Api._LIER_AUTO_LE = time.time()
        n = self._lier_achats_libres()
        # 20 nov 2026 : la copie ajoutee toute seule dont la carte est arrivee autrement (vendue, creee a la main) : une seule carte
        try:
            n += self.achats_fusionner_doublons()
        except Exception as e:
            print("Achats fusionnes : " + repr(e)[:160], flush=True)
        return n

    def _lier_achats_libres(self):
        import difflib
        with _verrou:
            c = self._db()
            try:
                self._achats_table(c)
                libres = _dicts(c.execute("SELECT rowid AS rid, item_id, n, titre, cout, date FROM achats_ebay WHERE carte_id IS NULL"))
                if not libres:
                    return 0
                pris = {r[0] for r in c.execute("SELECT carte_id FROM achats_ebay WHERE carte_id IS NOT NULL")}
                cols = {r[1] for r in c.execute("PRAGMA table_info(cartes)")}
                cartes = _dicts(c.execute("SELECT id, titre, joueur, cout, statut, cree_le" + (", debut" if "debut" in cols else "") +
                                          " FROM cartes WHERE COALESCE(titre, '') <> '' AND statut IN ('En stock', 'Listée', 'Vendue')"))
            finally:
                c.close()
        cartes = [k for k in cartes if k["id"] not in pris]
        # un index par nom de famille (le dernier mot du joueur) : on ne compare que les cartes du meme joueur
        idx = {}
        for k in cartes:
            j = cartes_match.norm(k.get("joueur") or (cartes_match.cible_titre(k["titre"]).get("joueur") or ""))
            if j:
                idx.setdefault(j.split()[-1], []).append(k)
        choix = {}
        for a in libres:
            cib = cartes_match.cible_titre(a["titre"] or "")
            j = cartes_match.norm(cib.get("joueur") or "")
            if not j:
                continue
            cands = []
            for k in idx.get(j.split()[-1], []):
                quand = str(k.get("debut") or k.get("cree_le") or "")[:10]
                if quand and a.get("date") and quand < str(a["date"])[:10]:
                    continue                                   # deja dans l'inventaire avant l'achat : pas cette carte
                if k.get("cout") and a.get("cout") and abs(float(k["cout"]) - float(a["cout"])) > max(1.0, 0.05 * float(a["cout"])):
                    continue                                   # un autre cout : une autre copie
                if cartes_match.raisons_refus(cib, k["titre"]):
                    continue
                if difflib.SequenceMatcher(None, cartes_match.norm(a["titre"]), cartes_match.norm(k["titre"])).ratio() < 0.35:
                    continue
                cands.append(k["id"])
            if len(cands) == 1:
                choix.setdefault(cands[0], []).append(a)
        n = 0
        with _verrou:
            c = self._db()
            try:
                for cid, l in choix.items():
                    if len(l) != 1:
                        continue                               # deux achats pour la meme carte : on ne devine pas
                    a = l[0]
                    c.execute("UPDATE achats_ebay SET carte_id=? WHERE rowid=? AND carte_id IS NULL", (cid, a["rid"]))
                    c.execute("UPDATE cartes SET cout=?, note=TRIM(COALESCE(note,'') || ' Coût : achat eBay #' || ?) WHERE id=? "
                              "AND COALESCE(cout,0)=0", (a["cout"], a["item_id"], cid))
                    self._profit_juste(c, cid)
                    n += 1
                c.commit()
            finally:
                c.close()
        if n:
            print(f"Achats relies tout seuls : {n}", flush=True)
        return n

    # 30 oct 2026 (Mathieu : « relie a mon inventaire : j'ai des cartes d'inventaire reliees a mes achats ») : sur la fiche
    # d'une carte, l'achat eBay qui lui est relie (date, cout, lien) ; sinon les achats non relies qui lui ressemblent, un
    # tap pour relier (le cout paye devient le cout de la carte). Les achats : 90 jours (limite d'eBay), lus a la synchro.
    _SQL_ACHATS = ("CREATE TABLE IF NOT EXISTS achats_ebay (item_id TEXT, n INTEGER, titre TEXT, cout REAL, devise TEXT, "
                   "date TEXT, carte_id INTEGER, PRIMARY KEY (item_id, n))")

    def achats_carte(self, carte_id):
        import difflib
        cid = int(carte_id or 0)
        c = self._db()
        try:
            c.execute(self._SQL_ACHATS)
            k = c.execute("SELECT id, titre, joueur FROM cartes WHERE id=?", (cid,)).fetchone()
            vide = not c.execute("SELECT 1 FROM achats_ebay LIMIT 1").fetchone()
        finally:
            c.close()
        if not k:
            return {"ok": False, "erreur": "Carte introuvable"}
        if vide and ebay_compte.statut().get("connecte"):
            try:                                          # premiere fois : on lit les achats tout de suite (un appel Trading)
                self.couts_depuis_achats()
            except Exception:
                pass
        c = self._db()
        try:
            self._achats_table(c)
            lie = _dicts(c.execute("SELECT item_id, n, titre, cout, date, photo FROM achats_ebay WHERE carte_id=?", (cid,)))
            # 20 nov 2026 : les achats ajoutes tout seuls (copie pas encore en vente) restent proposes : la carte choisie la remplace
            libres = _dicts(c.execute("SELECT a.item_id, a.n, a.titre, a.cout, a.date, a.photo FROM achats_ebay a LEFT JOIN cartes k ON k.id = a.carte_id "
                                      "WHERE a.carte_id IS NULL OR (a.carte_id <> ? AND k.source = 'achat eBay' AND k.statut = 'En stock' "
                                      "AND COALESCE(k.item_number, '') = '') ORDER BY a.date DESC", (cid,)))
            nb = c.execute("SELECT COUNT(*) FROM achats_ebay").fetchone()[0]
        finally:
            c.close()
        t = cartes_match.norm(k[1] or "")
        cib = cartes_match.cible_titre(k[1] or "", k[2] or None) if (k[1] or k[2]) else None
        fam = (cartes_match.norm(k[2] or "") or (cib or {}).get("joueur") or "").split()[-1:] 
        for a in libres:                                   # le meme joueur d'abord, puis la meme carte, puis le titre
            ta = cartes_match.norm(a["titre"] or "")
            joueur_ = bool(fam and re.search(r"\b" + re.escape(fam[0]) + r"\b", ta))
            # 5 nov 2026 (Mathieu : « l'app doit reconnaitre si la carte a deja ete achetee et demander de la matcher ») :
            # la MEME carte (meme joueur et aucune raison de refus) : l'app pose la question elle-meme
            a["meme_carte"] = bool(joueur_ and cib and not cartes_match.raisons_refus(cib, a["titre"] or ""))
            a["photo"] = a["photo"] if a.get("photo") and a["photo"] != "-" else None
            a["score"] = round((0.5 if joueur_ else 0)
                               + (0.3 if a["meme_carte"] else 0)
                               + 0.2 * difflib.SequenceMatcher(None, t, ta).ratio(), 3)
        libres.sort(key=lambda a: -a["score"])
        # 10 nov 2026 (Mathieu : « j'ai bien plus que 30 cartes achetees ») : la liste n'est plus coupee a 30
        return {"ok": True, "lie": lie[0] if lie else None, "suggestions": libres[:400], "nb_achats": nb, "nb_libres": len(libres),
                "ebay": bool(ebay_compte.statut().get("connecte"))}

    def achat_relier(self, carte_id, item_id, n=0):
        cid = int(carte_id or 0)
        with _verrou:
            c = self._db()
            try:
                c.execute(self._SQL_ACHATS)
                a = c.execute("SELECT cout, carte_id FROM achats_ebay WHERE item_id=? AND n=?", (str(item_id), int(n or 0))).fetchone()
                if not a:
                    return {"ok": False, "erreur": "Achat introuvable"}
                copie = None
                if a[1] and a[1] > 0 and a[1] != cid:
                    # 20 nov 2026 : relie a la copie ajoutee toute seule (pas encore en vente) : la carte choisie la remplace
                    if c.execute("SELECT 1 FROM cartes WHERE id=? AND source='achat eBay' AND statut='En stock' "
                                 "AND COALESCE(item_number,'')=''", (a[1],)).fetchone():
                        copie = a[1]
                    else:
                        return {"ok": False, "erreur": "Cet achat est déjà relié à une autre carte"}
                if not c.execute("SELECT 1 FROM cartes WHERE id=?", (cid,)).fetchone():
                    return {"ok": False, "erreur": "Carte introuvable"}
                c.execute("UPDATE achats_ebay SET carte_id=NULL WHERE carte_id=?", (cid,))
                c.execute("UPDATE achats_ebay SET carte_id=? WHERE item_id=? AND n=?", (cid, str(item_id), int(n or 0)))
                c.execute("UPDATE cartes SET cout=? WHERE id=?", (a[0], cid))
                self._profit_juste(c, cid)                    # 14 nov 2026 : une carte deja vendue : son profit suit
                c.commit()
            finally:
                c.close()
        if copie:
            self.carte_supprimer(copie)
        return {"ok": True, "cout": a[0]}

    # 14 dec 2026 (Mathieu : « pourquoi les cartes que j'ai programmees sur eBay sont encore dans mon inventaire ? […] il faut que
    # ce soit parfait ») : « Mes cartes » montre chaque carte UNE fois. Un achat eBay importe devient une fiche (« achat eBay ») ;
    # la meme carte photographiee puis mise en vente en fait une 2e. achats_rapprocher les ramene a une : les achats deviennent
    # des cartes, ceux dont la carte existe deja s'y relient tout seuls (regles prudentes de lier_achats_auto : meme joueur, meme
    # carte, cout compatible, UNE seule carte possible), et les paires pas assez sures sont rendues pour que la personne tranche,
    # une fois (doublon_regler). Jamais de fusion devinee : une carte ne disparait pas sur un doute.
    _RAPPROCHER_LE = {}

    def achats_rapprocher(self):
        import comptes
        k = (comptes.courant() if comptes.MULTI else None) or "_solo"
        n = 0

        def empreinte():                                               # ce qui change quand une carte s'ajoute, se relie ou part
            with _verrou:
                c = self._db()
                try:
                    self._achats_table(c)
                    return (c.execute("SELECT COUNT(*), COALESCE(SUM(id), 0) FROM cartes").fetchone(),
                            c.execute("SELECT COUNT(*), COALESCE(SUM(carte_id), 0) FROM achats_ebay WHERE carte_id IS NOT NULL").fetchone())
                finally:
                    c.close()
        if time.time() - Api._RAPPROCHER_LE.get(k, 0) >= 60:          # au plus une passe par minute et par compte
            Api._RAPPROCHER_LE[k] = time.time()
            if len(Api._RAPPROCHER_LE) > 5000:
                Api._RAPPROCHER_LE.clear()
            avant = empreinte()
            for f in (self.achats_ajouter_auto, self._lier_achats_libres, self.achats_fusionner_doublons):
                try:
                    f()
                except Exception as e:
                    print("Achats rapproches (" + f.__name__ + ") : " + repr(e)[:160], flush=True)
            n = int(empreinte() != avant)
        try:
            a_voir = self._doublons_a_voir()
        except Exception as e:
            print("Doublons a voir : " + repr(e)[:160], flush=True)
            a_voir = []
        return {"ok": True, "changes": n, "a_voir": a_voir}

    def _doublons_a_voir(self):
        """Les copies « achat eBay » (en stock, pas sur eBay) dont une AUTRE carte est la meme selon notre comparateur (meme joueur,
        AUCUNE raison de refus dans les deux sens, titre proche) mais qui n'a pas ete fusionnee seule (un cout different,
        plusieurs cartes possibles). -> [{copie, carte}] (5 au plus)"""
        import difflib
        non = {str(x) for x in (self.reglages_lire().get("doublons_non") or [])}
        with _verrou:
            c = self._db()
            try:
                self._achats_table(c)
                cols = {r[1] for r in c.execute("PRAGMA table_info(cartes)")}
                copies = _dicts(c.execute("SELECT k.id, k.titre, k.joueur, k.cout, k.photo, a.date FROM cartes k JOIN achats_ebay a ON a.carte_id = k.id "
                                          "WHERE k.source = 'achat eBay' AND k.statut = 'En stock' AND COALESCE(k.item_number, '') = '' "
                                          "AND COALESCE(k.emplacement, '') <> 'Collection' ORDER BY k.id DESC LIMIT 400"))
                if not copies:
                    return []
                autres = _dicts(c.execute("SELECT id, titre, joueur, cout, photo, statut, item_number" + (", debut" if "debut" in cols else "") +
                                          " FROM cartes WHERE COALESCE(source, '') <> 'achat eBay' AND statut IN ('En stock', 'Listée') "
                                          "AND COALESCE(titre, '') <> '' AND id NOT IN (SELECT carte_id FROM achats_ebay WHERE carte_id IS NOT NULL)"))
            finally:
                c.close()
        idx = {}
        for k in autres:
            j = cartes_match.norm(k.get("joueur") or (cartes_match.cible_titre(k["titre"]).get("joueur") or ""))
            if j:
                idx.setdefault(j.split()[-1], []).append(k)
        out, prises = [], set()
        for a in copies:
            cib = cartes_match.cible_titre(a["titre"] or "")
            j = cartes_match.norm(a.get("joueur") or cib.get("joueur") or "")
            if not j:
                continue
            meil, sc_m = None, 0.0
            for k in idx.get(j.split()[-1], []):
                if k["id"] in prises or f"{a['id']}:{k['id']}" in non:
                    continue
                ck = cartes_match.cible_titre(k["titre"])
                if cib.get("annee") and ck.get("annee") and cib["annee"] != ck["annee"]:
                    continue
                # 14 dec 2026, 14 h 21 (Mathieu : « toutes les cartes que tu me demandes si elles sont identiques sont completement
                # differentes » : une Clear Cut Canvas Signatures /63 et une Metal Universe Gold Bullion du meme joueur) : le
                # meme joueur ne suffit JAMAIS. On ne demande que pour une paire que notre comparateur tient pour LA MEME carte
                # (aucune raison de refus, dans les deux sens : ni autre serie, ni autre variante, ni autre numero) et qui
                # n'a pas ete reliee seule pour une raison douce (un cout tape different, plusieurs cartes possibles).
                if cartes_match.raisons_refus(cib, k["titre"]) or cartes_match.raisons_refus(ck, a["titre"] or ""):
                    continue
                sc = difflib.SequenceMatcher(None, cartes_match.norm(a["titre"]), cartes_match.norm(k["titre"])).ratio()
                if sc > sc_m:
                    meil, sc_m = k, sc
            if not meil or sc_m < 0.45:
                continue
            prises.add(meil["id"])
            ph = lambda v: v if str(v or "").startswith(("http", "/mes-photos/")) else None
            out.append({"copie": {"id": a["id"], "titre": a["titre"], "photo": ph(a.get("photo")), "cout": a.get("cout"), "achete_le": str(a.get("date") or "")[:10] or None},
                        "carte": {"id": meil["id"], "titre": meil["titre"], "photo": ph(meil.get("photo")), "cout": meil.get("cout"),
                                  "sur_ebay": meil["statut"] == "Listée" or bool(meil.get("item_number")), "debut": meil.get("debut")}})
            if len(out) >= 5:
                break
        return out

    def doublon_regler(self, copie_id, carte_id, meme):
        """La personne tranche : la MEME carte -> l'achat passe a sa carte (qui prend le vrai prix paye) et la copie part ;
        deux cartes differentes -> on ne redemande plus pour cette paire."""
        copie_id, carte_id = int(copie_id or 0), int(carte_id or 0)
        if not copie_id or not carte_id or copie_id == carte_id:
            return {"ok": False, "erreur": "Paire invalide"}
        if not meme:
            non = [str(x) for x in (self.reglages_lire().get("doublons_non") or [])]
            cle = f"{copie_id}:{carte_id}"
            if cle not in non:
                self.reglages_sauver({"doublons_non": (non + [cle])[-500:]})
            return {"ok": True, "meme": False}
        with _verrou:
            c = self._db()
            try:
                self._achats_table(c)
                a = c.execute("SELECT a.item_id, a.n FROM achats_ebay a JOIN cartes k ON k.id = a.carte_id WHERE a.carte_id=? AND k.source='achat eBay' "
                              "AND k.statut='En stock' AND COALESCE(k.item_number,'')=''", (copie_id,)).fetchone()
            finally:
                c.close()
        if not a:
            return {"ok": False, "erreur": "Cette carte n'est plus une copie d'achat"}
        r = self.achat_relier(carte_id, a[0], a[1] or 0)
        return {**r, "meme": True} if isinstance(r, dict) else {"ok": False}

    def achat_delier(self, carte_id):
        with _verrou:
            c = self._db()
            try:
                c.execute(self._SQL_ACHATS)
                c.execute("UPDATE achats_ebay SET carte_id=NULL WHERE carte_id=?", (int(carte_id or 0),))
                c.commit()
            finally:
                c.close()
        return {"ok": True}

    # 5 nov 2026 (Mathieu : « quand je gagne des cartes, elles devraient se retrouver dans une zone achats de l'inventaire ;
    # quand je mets en ligne une carte achetee avant, elle est reliee directement ») : la liste des achats eBay (90 jours,
    # lus a chaque synchro), un tap pour en faire une carte de l'inventaire (cout = le vrai prix paye) ; et a la vente,
    # les achats qui ressemblent a la carte, un tap pour les relier.
    def _lier_achat_choisi(self, cid, achat):
        if not cid or not isinstance(achat, dict) or not achat.get("item_id"):
            return None
        r = self.achat_relier(cid, achat.get("item_id"), achat.get("n") or 0)
        return {"cout": r.get("cout")} if r.get("ok") else None

    def _achats_photos(self, l, n=12):
        """Les photos des achats qui n'en ont pas (GetItem, en fond, quelques-unes a la fois)."""
        manque = [a for a in l if not a.get("photo")][:n]
        if not manque or not ebay_compte.statut().get("connecte"):
            return
        import contextvars
        ctx = contextvars.copy_context()

        def tache():
            for a in manque:
                # 14 nov 2026 (Mathieu : « les images ne loadent pas toutes ») : une erreur passagere d'eBay (delai, quota) ne
                # marque plus l'achat « sans photo » pour toujours ; seul « eBay n'a pas de photo » le fait. On reessaie plus tard.
                try:
                    ph = ebay_compte.photo_item(a["item_id"]) or ebay_compte.photo_heritee(a["item_id"]) or "-"
                except Exception as e:
                    print("Photo d'achat " + str(a.get("item_id")) + " : " + repr(e)[:120], flush=True)
                    continue
                with _verrou:
                    c = self._db()
                    try:
                        c.execute("UPDATE achats_ebay SET photo=? WHERE item_id=?", (ph if isinstance(ph, str) else (ph[0] if ph else "-"), str(a["item_id"])))
                        Api._photo_achat_vers_carte(c, a["item_id"])
                        c.commit()
                    finally:
                        c.close()
        threading.Thread(target=lambda: ctx.run(tache), daemon=True, name="photos-achats").start()

    @staticmethod
    def _photo_achat_vers_carte(c, item_id=None):
        """La photo d'un achat eBay va sur la carte creee toute seule a partir de lui, si elle n'en a pas (jamais par-dessus une
        photo). item_id=None : toutes les cartes concernees (rattrapage)."""
        try:
            if "photo" not in {r[1] for r in c.execute("PRAGMA table_info(cartes)")}:
                return 0
            q = ("UPDATE cartes SET photo=(SELECT a.photo FROM achats_ebay a WHERE a.carte_id = cartes.id AND a.photo LIKE 'https://%' LIMIT 1) "
                 "WHERE source='achat eBay' AND COALESCE(photo,'')='' AND id IN (SELECT carte_id FROM achats_ebay WHERE photo LIKE 'https://%'"
                 + (" AND item_id=?" if item_id is not None else "") + ")")
            return c.execute(q, (str(item_id),) if item_id is not None else ()).rowcount
        except sqlite3.Error as e:
            print("Photo d'achat vers la carte : " + repr(e)[:120], flush=True)
            return 0

    def _achats_table(self, c):
        c.execute(self._SQL_ACHATS)
        if "photo" not in {r[1] for r in c.execute("PRAGMA table_info(achats_ebay)")}:
            c.execute("ALTER TABLE achats_ebay ADD COLUMN photo TEXT")

    def achats_liste(self, force=False):
        """-> {achats: [{item_id, n, titre, cout, date, photo, carte_id, carte_titre, carte_statut}], a_ajouter, ebay, maj}"""
        if force and ebay_compte.statut().get("connecte"):
            try:
                self.couts_depuis_achats()
            except Exception as e:
                print("Achats eBay : " + repr(e), flush=True)
        with _verrou:
            c = self._db()
            try:
                self._achats_table(c)
                vide = not c.execute("SELECT 1 FROM achats_ebay LIMIT 1").fetchone()
            finally:
                c.close()
        if vide and not force and ebay_compte.statut().get("connecte"):
            return self.achats_liste(True)
        if not force:                            # 20 nov 2026 : un achat pas encore dans l'inventaire y entre tout seul
            try:
                self.achats_ajouter_auto()
            except Exception as e:
                print("Achats ajoutes tout seuls : " + repr(e)[:160], flush=True)
        c = self._db()
        try:
            self._achats_table(c)
            l = _dicts(c.execute("SELECT a.item_id, a.n, a.titre, a.cout, a.date, a.photo, a.carte_id, k.titre AS carte_titre, "
                                 "k.statut AS carte_statut FROM achats_ebay a LEFT JOIN cartes k ON k.id = a.carte_id "
                                 "WHERE COALESCE(a.carte_id, 0) <> -1 ORDER BY (a.carte_id IS NOT NULL), a.date DESC LIMIT 400"))
        finally:
            c.close()
        for a in l:
            if a.get("carte_id") and not a.get("carte_titre"):
                a["carte_id"] = None                    # la carte a ete effacee : l'achat redevient libre
            if a.get("photo") == "-":
                a["photo"] = None
        self._achats_photos([a for a in l if not a.get("carte_id")])
        # 20 nov 2026 : eBay ne donne les achats que des 90 derniers jours : l'app dit a partir de quand entrer les autres a la main
        return {"ok": True, "achats": l, "a_ajouter": sum(1 for a in l if not a.get("carte_id")),
                "ebay": bool(ebay_compte.statut().get("connecte")), "depuis": (datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d")}

    def achat_sortie(self, item_id, n=0, prix=0.0, raison="donnee"):
        """18 nov 2026 (Mathieu : « je l'ai donnee, donc vendue ; pas moyen de la cocher vendue ») : un achat qui n'est plus a
        lui (donne, vendu ailleurs) : il devient une carte VENDUE (canal « Autre »), cout = le prix paye, prix = ce qu'il a recu
        (0 si donnee) ; le profit est juste et la carte sort de « Achetees »."""
        r = self.achat_vers_inventaire(item_id, n)
        if not r.get("ok") or not r.get("id"):
            return r
        try:
            p = max(0.0, float(prix or 0))
        except (TypeError, ValueError):
            p = 0.0
        with _verrou:
            c = self._db()
            try:
                k = c.execute("SELECT cout FROM cartes WHERE id=?", (int(r["id"]),)).fetchone()
                cout = float((k["cout"] if k else 0) or 0)
                c.execute("UPDATE cartes SET statut='Vendue', canal=?, prix_vendu=?, frais=0, port_charge=0, profit=?, vendu_le=? WHERE id=?",
                          ("Donnée" if raison == "donnee" or not p else "Autre", p, round(p - cout, 2), _maintenant(), int(r["id"])))
                c.commit()
            finally:
                c.close()
        return {"ok": True, "id": r["id"]}

    def vente_annuler(self, cid):
        """18 nov 2026 (Mathieu : « l'acheteur n'a pas paye, donc remis en vente ; faire attention a ce genre de situation ») :
        une vente qui n'a pas eu lieu : la carte redevient En stock (le prix, les frais et le profit de la vente s'effacent)."""
        with _verrou:
            c = self._db()
            try:
                c.execute("UPDATE cartes SET statut='En stock', prix_vendu=NULL, frais=NULL, profit=NULL, port_charge=NULL, vendu_le=NULL "
                          "WHERE id=? AND statut='Vendue'", (int(cid),))
                c.commit()
            finally:
                c.close()
        return {"ok": True}

    def achat_vers_inventaire(self, item_id, n=0, emplacement=None):
        """Un achat eBay -> une carte de l'inventaire (En stock), cout = le prix paye, titre et photo de l'annonce."""
        with _verrou:
            c = self._db()
            try:
                self._achats_table(c)
                a = c.execute("SELECT titre, cout, date, photo, carte_id FROM achats_ebay WHERE item_id=? AND n=?",
                              (str(item_id), int(n or 0))).fetchone()
            finally:
                c.close()
        if not a:
            return {"ok": False, "erreur": "Achat introuvable"}
        if a["carte_id"] and self.carte_lire(a["carte_id"]):
            return {"ok": True, "id": a["carte_id"], "deja": True}
        titre = re.sub(r"\s+", " ", str(a["titre"] or "")).strip()[:80] or "Carte achetée sur eBay"
        d = {"titre": titre, "cout": a["cout"], "statut": "En stock", "source": "achat eBay",
             "emplacement": emplacement if emplacement in ("Collection", "Réserve", "Magasin") else "Réserve",
             "joueur": cartes_match.joueur_du_titre(titre) or None, "note": f"Achat eBay #{item_id} ({a['date'] or ''})".strip()}
        ph = a["photo"]
        if not ph:
            # 21 nov 2026 (Mathieu : « la photo doit etre importee directement aussi ») : la carte arrivait sans photo quand
            # l'achat n'avait pas encore la sienne (elle venait plus tard, mais restait sur l'achat, pas sur la carte)
            try:
                if ebay_compte.statut().get("connecte"):
                    ph = ebay_compte.photo_item(item_id) or ebay_compte.photo_heritee(item_id)
                    ph = ph if isinstance(ph, str) or not ph else ph[0]
                    if ph:
                        with _verrou:
                            c = self._db()
                            try:
                                c.execute("UPDATE achats_ebay SET photo=? WHERE item_id=?", (ph, str(item_id)))
                                c.commit()
                            finally:
                                c.close()
            except Exception as e:
                print("Photo d'achat " + str(item_id) + " : " + repr(e)[:120], flush=True)
                ph = None
        if ph and ph != "-" and str(ph).startswith("https://"):
            d["photo"] = ph
        r = self.carte_sauver({k: v for k, v in d.items() if v not in (None, "")})
        with _verrou:
            c = self._db()
            try:
                c.execute("UPDATE achats_ebay SET carte_id=? WHERE item_id=? AND n=?", (r["id"], str(item_id), int(n or 0)))
                c.commit()
            finally:
                c.close()
        return {"ok": True, "id": r["id"]}

    # 14 nov 2026 (Mathieu : « un onglet pour les cartes achetees avec toute l'info : le score SlabIQ en pastille avec les photos
    # de l'annonce originale, comme les pastilles de l'inventaire, avec le prix paye et propose pour le profit ; je n'ai pas de
    # visibilite sur ce que j'ai achete et qui n'est pas encore sur eBay ; je dois savoir quand les mettre : 3 mois minimum
    # apres l'achat, et surtout si le score SlabIQ est haut (forte demande, en feu...) ») : les cartes achetees PAS ENCORE sur
    # eBay (achats eBay pas encore ajoutes + cartes de l'inventaire achetees, en stock), chacune avec son score SlabIQ, les
    # pastilles du joueur, le prix paye, le prix propose, le profit et QUAND la mettre en vente.
    _ACH_PH_LE = 0.0
    _PH_SEM = {}                           # 14 nov 2026 : la photo semblable trouvee pour un achat (item_id -> photo)
    _PH_SEM_FOND = set()                   # 15 nov 2026 : les bases dont la recherche de photos tourne en fond
    PH_SEM_PAR_TOUR = 60                   # recherches eBay (Browse) par tour de fond, au plus
    PH_SEM_REESSAI_J = 7                   # une carte sans photo trouvee : on reessaie apres 7 jours
    ACHETEES_FORT = 80                     # un score SlabIQ de 80 et plus : forte demande
    ACHETEES_PASTILLES_FORTES = ("en_feu", "en_hausse", "honneur", "buzz", "echange_hausse", "rebond")

    _PH_ACH_VUS = {}                               # {base du compte: {item_id: quand on l'a cherche dans les archives}}

    def _photos_achats_locales(self, ids, attendre=False):
        """14 nov 2026 (Mathieu : « pourquoi on n'a pas les photos ? on doit aller les chercher », dans « Achetees ») : eBay ne
        rend plus la photo d'une annonce terminee depuis plus de 90 jours. On la cherche chez nous, par son numero d'annonce :
        la watchlist, le Radar, les deals vus par le chasseur, nos archives de ventes (ta carte achetee est une vente).
        -> {item_id: photo}"""
        ids = [str(i) for i in ids if i and re.fullmatch(r"\d{9,15}", str(i))]
        out = {}
        if not ids:
            return out
        ok = lambda u: isinstance(u, str) and u.startswith("http")
        try:
            c = self._db()
            try:
                for t in ("watchlist", "opportunites"):
                    try:
                        for i, ph in c.execute(f"SELECT item_id, photo FROM {t} WHERE item_id IN ({','.join('?' * len(ids))})", ids):
                            if ok(ph):
                                out.setdefault(str(i), ph)
                    except sqlite3.Error:
                        pass
            finally:
                c.close()
        except Exception:
            pass
        reste = [i for i in ids if i not in out]
        if reste:
            try:
                import deals as _dl
                d = _dl.lire_vite() or {}
                for k in ("deals", "suivis", "pres", "petits"):
                    for x in d.get(k) or []:
                        if isinstance(x, dict) and str(x.get("item_id")) in reste and ok(x.get("photo")):
                            out.setdefault(str(x["item_id"]), x["photo"])
            except Exception:
                pass
        # 21 nov 2026 (vitesse : 2 a 4 s a CHAQUE ouverture d'« Achetees ») : chercher 60 numeros dans 800 000 archives lit toute
        # la table ; un numero deja cherche sans succes n'est recherche qu'aux 6 heures (les archives grossissent 1 fois/jour)
        # 28 nov 2026 (nuit : encore 5 a 9 s par ouverture d'Inventaire apres chaque mise a jour, lu dans les piles) : cette lecture
        # se fait maintenant EN FOND ; une photo trouvee est gardee avec l'achat et l'onglet se redessine seul (photos_en_route)
        vus = Api._PH_ACH_VUS.setdefault(self.chemin_db, {})
        m_ = time.time()
        reste = [i for i in ids if i not in out and m_ - vus.get(i, 0) > 6 * 3600][:60]
        for i in reste:
            vus[i] = m_
        if reste and attendre:
            out.update(self._photos_achats_archives(reste))
        elif reste:
            import comptes
            comptes.fil(self._photos_achats_archives, reste, nom="photos-achats")
        if out:                                        # trouvee : gardee avec l'achat (plus besoin de chercher)
            try:
                with _verrou:
                    c = self._db()
                    try:
                        self._achats_table(c)
                        c.executemany("UPDATE achats_ebay SET photo=? WHERE item_id=? AND (photo IS NULL OR photo='' OR photo='-')",
                                      [(ph, i) for i, ph in out.items()])
                        c.commit()
                    finally:
                        c.close()
            except Exception:
                pass
        return out

    def _photos_achats_archives(self, reste):
        """La photo d'achats introuvables ailleurs, cherchee dans nos archives de ventes par numero d'annonce (en fond)."""
        ok = lambda u: isinstance(u, str) and u.startswith("http")
        out = {}
        try:
            import base_ventes
            c = base_ventes._cx()
            try:
                q = " OR ".join("url LIKE ?" for _ in reste)
                for url, ph in c.execute(f"SELECT url, photo FROM ventes WHERE photo IS NOT NULL AND photo <> '' AND ({q}) LIMIT 200",
                                         [f"%{i}%" for i in reste]):
                    for i in reste:
                        if i in str(url or "") and ok(ph):
                            out.setdefault(i, ph)
            finally:
                c.close()
        except Exception as e:
            print("Photos d'achats (archives) : " + repr(e)[:120], flush=True)
        if out:
            try:
                with _verrou:
                    c = self._db()
                    try:
                        self._achats_table(c)
                        c.executemany("UPDATE achats_ebay SET photo=? WHERE item_id=? AND (photo IS NULL OR photo='' OR photo='-')",
                                      [(ph, i) for i, ph in out.items()])
                        c.commit()
                    finally:
                        c.close()
            except Exception:
                pass
        return out

    # 15 nov 2026 (Mathieu : « essaye d'aller chercher toutes les photos manquantes ») : avant, 8 recherches par ouverture,
    # gardees en memoire (perdues au redemarrage). Maintenant : TOUTES les cartes sans photo, cherchees en fond (60 par tour),
    # au Canada puis aux Etats-Unis, a prix fixe puis en encan, toujours la MEME carte (cartes_match) ; le resultat est garde
    # dans la base (une carte introuvable est reessayee apres 7 jours). L'onglet se redessine seul quand elles arrivent.
    def _ph_sem_table(self, c):
        c.execute("CREATE TABLE IF NOT EXISTS photos_semblables (cle TEXT PRIMARY KEY, photo TEXT, le REAL)")

    def _ph_sem_lire(self):
        """-> {cle: (photo ou '-', le)}"""
        try:
            c = self._db()
            try:
                self._ph_sem_table(c)
                return {str(k): (ph, le or 0) for k, ph, le in c.execute("SELECT cle, photo, le FROM photos_semblables")}
            finally:
                c.close()
        except Exception as e:
            print("Photos semblables (lecture) : " + repr(e)[:120], flush=True)
            return {}

    def _ph_sem_garder(self, cle, photo):
        try:
            with _verrou:
                c = self._db()
                try:
                    self._ph_sem_table(c)
                    c.execute("INSERT OR REPLACE INTO photos_semblables (cle, photo, le) VALUES (?,?,?)", (str(cle), photo or "-", time.time()))
                    c.commit()
                finally:
                    c.close()
        except Exception as e:
            print("Photos semblables (garde) : " + repr(e)[:120], flush=True)

    @staticmethod
    def _ph_sem_chercher(titre):
        """La photo d'une annonce eBay de la MEME carte (CA puis US ; prix fixe puis encan), ou None.
        Leve une erreur si AUCUNE recherche n'a marche (eBay ferme, cles manquantes) : rien n'est garde, on reessaiera."""
        cib = cartes_match.cible_titre(titre)
        q = (cartes_match.requete_ebay(cib) or titre)[:100]
        err = None
        for pays, enc in (("CA", False), ("US", False), ("CA", True), ("US", True)):
            try:
                L = ebay_compte.rechercher(q, limite=50, fond=True, pays=pays, encheres=enc) or []
                err = False if err is None else err
            except Exception as e:
                err = e if err is None else err
                continue
            for it in L:
                if str(it.get("photo") or "").startswith("http") and not cartes_match.raisons_refus(cib, it.get("titre") or ""):
                    return it["photo"]
        if err:
            raise err
        return None

    def _photos_heritees_fond(self, ids):
        """Les achats qu'eBay dit « sans photo » (plus de 90 jours) : la photo par numero d'annonce, un essai chacun.
        Trouvee -> la VRAIE photo de l'achat (achats_ebay.photo)."""
        base = "h:" + self.chemin_db
        if not ids or base in Api._PH_SEM_FOND:
            return False
        Api._PH_SEM_FOND.add(base)

        def tour():
            n = 0
            try:
                for i in ids[:150]:
                    try:
                        u = ebay_compte.photo_heritee(i)
                    except Exception as e:                   # reseau : on arrete, rien de garde
                        print("Photos d'achats (CDN eBay) : " + repr(e)[:120], flush=True)
                        break
                    self._ph_sem_garder("h:" + str(i), u)
                    if u:
                        n += 1
                        with _verrou:
                            c = self._db()
                            try:
                                c.execute("UPDATE achats_ebay SET photo=? WHERE item_id=?", (u, str(i)))
                                Api._photo_achat_vers_carte(c, i)
                                c.commit()
                            finally:
                                c.close()
                print(f"Photos d'achats (CDN eBay) : {n} trouvees sur {min(len(ids), 150)}", flush=True)
            finally:
                Api._PH_SEM_FOND.discard(base)
        import comptes                                  # 20 nov 2026 : le fil garde le compte (il ecrivait dans la base racine)
        comptes.fil(tour, nom="photos-heritees")
        return True

    def _photos_semblables_fond(self, items):
        """items : [(cle, titre)] ; un seul tour a la fois par base."""
        base = self.chemin_db
        if not items or base in Api._PH_SEM_FOND:
            return False
        Api._PH_SEM_FOND.add(base)

        def tour():
            n = 0
            try:
                for cle, titre in items[:self.PH_SEM_PAR_TOUR]:
                    try:
                        ph = self._ph_sem_chercher(titre)
                    except Exception as e:                   # eBay ne repond pas : on arrete ce tour, rien de garde
                        print("Photos semblables (eBay) : " + repr(e)[:120], flush=True)
                        break
                    self._ph_sem_garder(cle, ph)
                    if ph:
                        Api._PH_SEM[str(cle)] = ph
                        n += 1
                    time.sleep(0.2)
                print(f"Photos semblables : {n} trouvees sur {min(len(items), self.PH_SEM_PAR_TOUR)}", flush=True)
            finally:
                Api._PH_SEM_FOND.discard(base)
        import comptes                                  # 20 nov 2026 : le fil garde le compte (il ecrivait dans la base racine)
        comptes.fil(tour, nom="photos-semblables")
        return True

    # 4 dec 2026, 12 h 40 (Mathieu, capture « Your bought cards… 94 % » : « c'est long en maudit ») : le journal montrait 11 a 22 s,
    # et 3 ou 4 appels IDENTIQUES en meme temps (chacun refaisait tout : liaison des achats, doublons, ventes de chaque carte).
    # (1) Un seul calcul a la fois par compte : les appels qui arrivent pendant qu'il roule attendent et recoivent le meme resultat.
    # (2) Le prix propose tire des ventes : 3 s au plus dans la requete ; les cartes qui restent se calculent en fond et sont
    # gardees 30 min (_ACH_PROP) : la prochaine ouverture est instantanee.
    _ACH_VOL = {}
    _ACH_VOL_V = threading.Lock()
    _ACH_PROP = {}
    _ACH_PROP_S = 1800.0
    _ACH_CHAUFFE = [False]

    def achetees_tableau(self):
        import comptes
        k = (comptes.courant() if comptes.MULTI else None) or "_solo"
        with Api._ACH_VOL_V:
            v = Api._ACH_VOL.get(k)
            chef = v is None
            if chef:
                v = Api._ACH_VOL[k] = {"ev": threading.Event(), "r": None}
        if not chef:
            if v["ev"].wait(90) and v["r"] is not None:
                return json.loads(json.dumps(v["r"], default=str))
            return self._achetees_tableau0()
        try:
            r = self._achetees_tableau0()
            v["r"] = r
            return r
        finally:
            v["ev"].set()
            with Api._ACH_VOL_V:
                if Api._ACH_VOL.get(k) is v:
                    Api._ACH_VOL.pop(k, None)

    @classmethod
    def _ach_prop_lire(cls, titre):
        e = cls._ACH_PROP.get(str(titre or ""))
        return e[1] if e and time.time() - e[0] < cls._ACH_PROP_S else None

    @classmethod
    def _ach_prop_chauffer(cls, titres):
        """Les prix proposes qui n'ont pas eu le temps d'etre calcules : en fond, gardes 30 min (une seule chauffe a la fois)."""
        titres = [t for t in dict.fromkeys(titres) if t and cls._ach_prop_lire(t) is None][:300]
        if not titres or cls._ACH_CHAUFFE[0]:
            return
        cls._ACH_CHAUFFE[0] = True

        def tache():
            try:
                for t in titres:
                    try:
                        vc = vendues.memes_cache(t, n=40, age_max=30 * 86400)
                        cls._ACH_PROP[t] = (time.time(), {"mediane": vc.get("mediane"), "nb": vc.get("nb")})
                    except Exception:
                        pass
                    if len(cls._ACH_PROP) > 20000:
                        cls._ACH_PROP.clear()
            finally:
                cls._ACH_CHAUFFE[0] = False
        import contextvars
        ctx = contextvars.copy_context()
        threading.Thread(target=ctx.run, args=(tache,), daemon=True, name="achetees-prix").start()

    def _achetees_tableau0(self):
        """-> {cartes: [{cle, carte_id, item_id, n, titre, photo, cout, achete_le, jours, score, joueur, pastilles, propose,
        source_prix, profit, quand, jours_restants, fort}], resume}"""
        import score_slab
        auj = datetime.now()
        try:
            lies_auto = self.lier_achats_auto()
        except Exception as e:
            print("Achats relies tout seuls : " + repr(e)[:160], flush=True)
            lies_auto = 0
        try:                                                 # 20 nov 2026 : les achats arrivent ici, meme sans synchro
            self.achats_ajouter_auto()
        except Exception as e:
            print("Achats (ajout auto) : " + repr(e)[:160], flush=True)
        with _verrou:
            c = self._db()
            try:
                self._achats_table(c)
                achats = _dicts(c.execute("SELECT item_id, n, titre, cout, date, photo, carte_id FROM achats_ebay ORDER BY date DESC LIMIT 1500"))
                achats = [x for x in achats if x.get("carte_id") or cartes_match.est_carte(x.get("titre"))]   # 18 nov : les deja importes aussi
                cols = {r[1] for r in c.execute("PRAGMA table_info(cartes)")}
                cartes = _dicts(c.execute("SELECT * FROM cartes WHERE statut='En stock' AND consignataire_id IS NULL"))
                libres_inv = _dicts(c.execute("SELECT id, titre, joueur, statut, item_number, photo, cout FROM cartes WHERE statut IN "
                                              "('En stock', 'Listée') AND COALESCE(titre,'') <> '' AND id NOT IN "
                                              "(SELECT carte_id FROM achats_ebay WHERE carte_id IS NOT NULL)"))
            finally:
                c.close()
        # 14 nov 2026 (Mathieu : « la meme carte : dans Bought, on doit avoir une icone On eBay ou Not listed yet ; faut le
        # savoir ») : un achat pas relie dont une carte de l'inventaire SEMBLE etre la meme (meme joueur, titre proche, pas
        # assez sur pour la relier seule) : on le dit (« Sur eBay ? » / « Dans l'inventaire ? »), sa photo a toi, et un tap relie.
        import difflib
        idx_inv = {}
        for k in libres_inv:
            j = cartes_match.norm(k.get("joueur") or (cartes_match.cible_titre(k["titre"]).get("joueur") or ""))
            if j:
                idx_inv.setdefault(j.split()[-1], []).append(k)

        def peut_etre(titre):
            cib = cartes_match.cible_titre(titre or "")
            j = cartes_match.norm(cib.get("joueur") or "")
            if not j:
                return None
            meil, sc_m = None, 0.0
            for k in idx_inv.get(j.split()[-1], []):
                ck = cartes_match.cible_titre(k["titre"])
                if cib.get("annee") and ck.get("annee") and cib["annee"] != ck["annee"]:
                    continue
                sc = difflib.SequenceMatcher(None, cartes_match.norm(titre), cartes_match.norm(k["titre"])).ratio()
                if not cartes_match.raisons_refus(cib, k["titre"]):
                    sc += 0.3
                if sc > sc_m:
                    meil, sc_m = k, sc
            if not meil or sc_m < 0.42:
                return None
            return {"carte_id": meil["id"], "titre": meil["titre"], "statut": meil["statut"],
                    "sur_ebay": meil["statut"] == "Listée" or bool(meil.get("item_number")),
                    "photo": meil.get("photo") if str(meil.get("photo") or "").startswith("http") else None}
        par_carte = {}
        for a in achats:
            if a.get("carte_id"):
                p = par_carte.setdefault(a["carte_id"], a)
                if str(a.get("date") or "") < str(p.get("date") or ""):
                    par_carte[a["carte_id"]] = {**a, "photo": a.get("photo") or p.get("photo")}
        ids = {k["id"] for k in cartes}
        out = []
        for a in achats:                                     # 1. achetees sur eBay, pas encore dans l'inventaire
            if a.get("carte_id") and a["carte_id"] in ids:
                continue
            if a.get("carte_id"):
                continue                                     # reliee a une carte vendue, listee ou en collection
            out.append({"cle": f"a:{a['item_id']}:{a.get('n') or 0}", "carte_id": None, "item_id": a["item_id"], "n": a.get("n") or 0,
                        "titre": a.get("titre") or "", "photo": a.get("photo") if a.get("photo") not in (None, "", "-") else None,
                        "cout": a.get("cout"), "achete_le": str(a.get("date") or "")[:10] or None, "a_ajouter": True,
                        "_ph_x": a.get("photo") == "-"})
            try:
                pe = peut_etre(a.get("titre"))
            except Exception:
                pe = None
            x_ = out[-1]
            x_["ebay_etat"] = ("sur_ebay" if pe["sur_ebay"] else "inventaire") if pe else "pas_liste"
            if pe:
                x_["peut_etre"] = pe
                if not x_["photo"] and pe.get("photo"):
                    x_["photo"] = pe["photo"]                 # ta propre photo de la meme carte
        for k in cartes:                                     # 2. dans l'inventaire, en stock, pas sur eBay
            # 15 nov 2026 (Mathieu : « une carte achetee peut etre envoyee chez PSA ou une autre compagnie de gradation ») : elle
            # RESTE dans « Achetees », marquee « Au gradage · PSA » (elle sera a vendre a son retour) ; une consignation (un encan
            # qui la vend) en sort ; la Collection aussi (on la garde)
            env = None
            if "envoi_json" in cols and k.get("envoi_json"):
                try:
                    env = json.loads(k["envoi_json"]) or None
                except ValueError:
                    env = None
                if not env or env.get("type") != "gradation":
                    continue
            if (k.get("emplacement") or "") in ("Collection", "eBay") or k.get("item_number"):
                continue
            a = par_carte.get(k["id"])
            if not a and not (k.get("cout") or 0) > 0:
                continue                                     # ni achat relie ni cout : pas une carte achetee
            ph_a = a.get("photo") if a and a.get("photo") not in (None, "", "-") else None
            out.append({"cle": f"c:{k['id']}", "carte_id": k["id"], "item_id": a.get("item_id") if a else None, "n": a.get("n") if a else None,
                        "titre": k.get("titre") or (a or {}).get("titre") or "", "joueur": k.get("joueur"),
                        "photo": ph_a or k.get("photo"), "cout": k.get("cout") if k.get("cout") is not None else (a or {}).get("cout"),
                        "achete_le": str((a or {}).get("date") or k.get("date_achat") or k.get("cree_le") or "")[:10] or None,
                        # 4 dec 2026 (Mathieu : « pourquoi tu marques que je l'ai achetee il y a 14 jours ? » : eBay ne rend les achats
                        # que sur 90 jours ; une carte achetee en juillet n'a pas d'achat relie, la date etait celle de son AJOUT
                        # dans l'app) : on dit d'ou vient la date ; l'ecran ecrit « Ajoutee il y a » au lieu de « Achetee il y a »
                        "date_ajout": not (a or {}).get("date") and not k.get("date_achat"),
                        "valeur_carte": k.get("valeur"), "prix_demande": k.get("prix_demande"),
                        "a_finir": bool("a_finir_le" in cols and k.get("a_finir_le")), "_ph_x": bool(a and a.get("photo") == "-"),
                        "ebay_etat": "pas_liste"})
            if env:
                out[-1]["envoi"] = {c_: env.get(c_) for c_ in ("compagnie", "etape", "retour_prevu", "envoye_le")}
            elif k.get("source") == "achat eBay" and a:
                # 20 nov 2026 : la copie ajoutee toute seule : une carte de l'inventaire qui SEMBLE la meme (sur eBay ?) est
                # signalee, un tap relie (la copie disparait)
                try:
                    pe = peut_etre(k.get("titre"))
                except Exception:
                    pe = None
                if pe:
                    out[-1]["ebay_etat"] = "sur_ebay" if pe["sur_ebay"] else "inventaire"
                    out[-1]["peut_etre"] = pe
                    if not out[-1]["photo"] and pe.get("photo"):
                        out[-1]["photo"] = pe["photo"]
        try:
            score_slab.annoter_lot(out)
        except Exception as e:
            print("Achetees (scores) : " + repr(e), flush=True)
        # les photos qui manquent : d'abord chez nous (numero d'annonce), puis eBay (90 jours), sinon la photo d'une vente
        # de la MEME carte (dite « photo semblable »)
        loc = self._photos_achats_locales([x["item_id"] for x in out if x.get("item_id") and not x.get("photo")])
        for x in out:
            if not x.get("photo") and loc.get(str(x.get("item_id"))):
                x["photo"], x["_ph_x"] = loc[str(x["item_id"])], False
        manque = [{"item_id": x["item_id"]} for x in out if x.get("item_id") and not x.get("photo") and not x.get("_ph_x")]
        if manque and time.time() - Api._ACH_PH_LE > 90:          # les photos qui manquent, en fond (40 a la fois)
            Api._ACH_PH_LE = time.time()
            self._achats_photos(manque, n=40)
        comps = comps_permis(self)
        t0 = time.time()
        sem = self._ph_sem_lire()
        a_chercher, heritees, a_chauffer = [], [], []
        for x in out:
            try:
                j = (auj - datetime.fromisoformat(x["achete_le"])).days if x.get("achete_le") else None
            except ValueError:
                j = None
            x["jours"] = j
            past = list(x.pop("pastilles_j", None) or [])
            x["pastilles"] = past
            # le prix propose : l'admin, la valeur des ventes de la MEME carte deja connues (aucun appel, aucun credit) ;
            # sinon le prix que tu as mis sur la carte
            prop, src = None, None
            if comps:
                vc = Api._ach_prop_lire(x["titre"])
                if vc is None and time.time() - t0 < 3:
                    try:
                        vc = vendues.memes_cache(x["titre"], n=40, age_max=30 * 86400)
                        Api._ACH_PROP[str(x["titre"] or "")] = (time.time(), {"mediane": vc.get("mediane"), "nb": vc.get("nb")})
                    except Exception:
                        vc = None
                elif vc is None:
                    a_chauffer.append(x["titre"])
                if vc and vc.get("mediane"):
                    prop, src = float(vc["mediane"]), "ventes"
                    x["nb_ventes"] = vc.get("nb")
            if prop is None and (x.get("prix_demande") or x.get("valeur_carte")):
                prop, src = float(x.get("prix_demande") or x.get("valeur_carte")), "ton prix"
            x["propose"] = round(prop, 2) if prop else None
            # (admin seulement : une photo tiree des ventes = des comps, licence eBay)
            # 15 nov 2026 (Mathieu : « pourquoi tu ne mets pas la photo de MA carte ? celle-la est inventee ») : d'abord SA vraie
            # photo, a l'adresse par numero d'annonce chez eBay (l'API ne rend plus rien apres 90 jours) ; une semblable ensuite
            if not x.get("photo") and x.get("item_id") and (x.get("_ph_x") or (x.get("jours") or 0) > 85):
                h_ = sem.get("h:" + str(x["item_id"]))
                if h_ and str(h_[0] or "").startswith("http"):
                    x["photo"] = h_[0]
                elif not h_:
                    heritees.append(str(x["item_id"]))
                    x["_attente_h"] = True
            if comps and not x.get("photo") and not x.get("_attente_h") and (x.get("_ph_x") or (x.get("jours") or 0) > 85 or not x.get("item_id")):
                try:                                   # eBay n'a plus la photo : celle d'une vente de la MEME carte
                    ph = None
                    if time.time() - t0 < 4:
                        vs = vendues.memes_cache(x["titre"], n=12, age_max=365 * 86400)
                        ph = next((v.get("photo") for v in (vs.get("ventes") or []) if str(v.get("photo") or "").startswith("http")), None)
                    # 14 nov 2026 (Mathieu : « je parle de la photo de la carte ») : pas de vente connue de la MEME carte ->
                    # une annonce de la MEME carte sur eBay, cherchee en fond et gardee dans la base (15 nov : toutes)
                    k_ = str(x.get("item_id") or x["cle"])
                    if not ph:
                        ph = Api._PH_SEM.get(k_)
                    if not ph:
                        g = sem.get(k_)
                        if g and str(g[0] or "").startswith("http"):
                            ph = g[0]
                        elif not g or time.time() - (g[1] or 0) > self.PH_SEM_REESSAI_J * 86400:
                            a_chercher.append((k_, x["titre"]))
                    if ph:
                        x["photo"], x["photo_semblable"] = ph, True
                except Exception as e:
                    print("Achetees (photo semblable) : " + repr(e)[:120], flush=True)
            x["source_prix"] = src
            cout = x.get("cout")
            x["profit"] = round(_net_rev(prop) - float(cout), 2) if prop and cout is not None else None
            # QUAND la mettre en vente : 3 mois minimum ; plus vite parmi les pretes si la demande est forte
            sc = x.get("score")
            fort = bool((sc is not None and sc >= self.ACHETEES_FORT) or set(past) & set(self.ACHETEES_PASTILLES_FORTES))
            x["fort"] = fort
            reste = None if j is None else max(0, AFFICHER_APRES_J - j)
            x["jours_restants"] = reste
            if x.get("envoi"):
                x["quand"] = "au_gradage"                     # pas avant son retour (avec sa note, sa valeur change)
            elif reste is None:
                x["quand"] = "inconnu"
            elif reste > 0:
                x["quand"] = "attendre_3mois"
            elif "en_creux" in past and not fort:
                x["quand"] = "attendre_creux"                 # un bon joueur en creux : ses cartes remontent souvent
            elif fort:
                x["quand"] = "maintenant"
            else:
                x["quand"] = "prete"
        ordre = {"maintenant": 0, "prete": 1, "attendre_creux": 2, "attendre_3mois": 3, "au_gradage": 4, "inconnu": 5}
        out.sort(key=lambda x: (ordre[x["quand"]], -(x.get("score") or 0) if x["quand"] in ("maintenant", "prete") else (x.get("jours_restants") or 0)))
        for x in out:
            for k in ("valeur_carte", "prix_demande", "_ph_x", "_attente_h"):
                x.pop(k, None)
        resume = {"n": len(out), "maintenant": sum(1 for x in out if x["quand"] == "maintenant"),
                  "pretes": sum(1 for x in out if x["quand"] in ("maintenant", "prete")),
                  "a_ajouter": sum(1 for x in out if x.get("a_ajouter")),
                  "paye": round(sum(float(x["cout"]) for x in out if x.get("cout") is not None), 2),
                  "propose": round(sum(x["propose"] for x in out if x.get("propose")), 2),
                  "profit": round(sum(x["profit"] for x in out if x.get("profit") is not None), 2),
                  "apres_j": AFFICHER_APRES_J, "comps": comps, "lies_auto": lies_auto,
                  "photos_en_route": sum(1 for x in out if x.get("item_id") and not x.get("photo") and not x.get("_ph_x"))}
        if a_chauffer:
            Api._ach_prop_chauffer(a_chauffer)
        if heritees:
            self._photos_heritees_fond(heritees)
            resume["photos_en_route"] += len(heritees[:150])
        if a_chercher:
            self._photos_semblables_fond(a_chercher)
            resume["photos_en_route"] += len(a_chercher[:self.PH_SEM_PAR_TOUR])
            resume["photos_cherchees"] = len(a_chercher)
        if not comps:
            for x in out:
                if x.get("source_prix") == "ventes":
                    x["propose"] = x["profit"] = None
            # 16 nov 2026 (« des references a la version Platine ») : les totaux suivent (sinon le profit estime tire des
            # ventes passait quand meme dans la tuile)
            resume["propose"] = round(sum(x["propose"] for x in out if x.get("propose")), 2)
            resume["profit"] = round(sum(x["profit"] for x in out if x.get("profit") is not None), 2)
        return {"ok": True, "cartes": out, "resume": resume, "ebay": bool(ebay_compte.statut().get("connecte"))}

    def _achats_par_item(self):
        """26 nov 2026, 21 h 50 (Mathieu, la watchlist : « devrait etre marque celle qu'on gagne ») : les achats eBay du compte par
        numero d'annonce : {numero: {« cout », « devise », « date »}}. {} si aucun achat ou si la table ne se lit pas."""
        try:
            c = self._db()
            try:
                self._achats_table(c)
                rows = c.execute("SELECT item_id, SUM(cout), MAX(devise), MAX(date) FROM achats_ebay WHERE item_id IS NOT NULL AND item_id <> '' GROUP BY item_id").fetchall()
            finally:
                c.close()
        except Exception as e:
            print("Achats par annonce : " + repr(e)[:120], flush=True)
            return {}
        return {str(r[0]): {"cout": r[1], "devise": r[2], "date": r[3]} for r in rows}

    def _mes_achats_titre(self, titre, item_id=None):
        """9 nov 2026 (Mathieu : « quand j'affiche une carte, l'app doit chercher si on l'a deja achetee : pour le prix paye
        (profit) et pour ne pas prendre notre achat dans les comps, tout sauf notre deal ») : (achats de la MEME carte, les 3
        plus recents ; numeros d'annonce de TOUS tes achats ; cette annonce-ci est un de tes achats)."""
        t = str(titre or "").strip()
        try:
            c = self._db()
            try:
                self._achats_table(c)
                tous = _dicts(c.execute("SELECT item_id, n, titre, cout, date, photo, carte_id FROM achats_ebay ORDER BY date DESC LIMIT 3000"))
            finally:
                c.close()
        except Exception as e:
            print("Mes achats : " + repr(e), flush=True)
            return [], set(), False
        ids = {str(a["item_id"]) for a in tous if a.get("item_id")}
        exact = bool(item_id) and str(item_id) in ids
        memes = []
        if len(t) >= 6:
            cib = cartes_match.cible_titre(t)
            nom = (cib.get("joueur") or "").split()[-1:]
            for a in tous:
                ta = cartes_match.norm(a["titre"] or "")
                if str(a.get("item_id")) == str(item_id or "-") or (nom and re.search(r"\b" + re.escape(nom[0]) + r"\b", ta)
                                                                   and not cartes_match.raisons_refus(cib, a["titre"] or "")):
                    a["photo"] = a["photo"] if a.get("photo") and a["photo"] != "-" else None
                    a["cette_annonce"] = str(a.get("item_id")) == str(item_id or "-")
                    memes.append(a)
                    if len(memes) >= 3:
                        break
        return memes, ids, exact

    @staticmethod
    def _sans_mes_achats(vs, memes, ids):
        """Les comps sans tes achats : son numero d'annonce, ou (achat de la meme carte) une vente au prix paye a 2 jours."""
        def mien(v):
            iv = str(v.get("item_id") or "") or (vendues._id_vente(v) or "")
            if iv and iv in ids:
                return True
            try:
                p, d = float(v.get("prix")), datetime.fromisoformat(str(v.get("le"))[:10])
            except (TypeError, ValueError):
                return False
            for a in memes:
                try:
                    if a.get("cout") and abs((d - datetime.fromisoformat(str(a["date"])[:10])).days) <= 2 \
                            and abs(p - float(a["cout"])) <= max(1.0, 0.05 * float(a["cout"])):
                        return True
                except (TypeError, ValueError):
                    pass
            return False
        out = [v for v in vs or [] if not mien(v)]
        return out, len(vs or []) - len(out)

    def achats_suggerer(self, titre):
        """A la vente : les achats pas encore relies qui ressemblent a ce titre (meme carte d'abord). -> {achats: [...]}"""
        import difflib
        t = str(titre or "").strip()
        if len(t) < 6:
            return {"ok": True, "achats": []}
        c = self._db()
        try:
            self._achats_table(c)
            # 20 nov 2026 : un achat ajoute tout seul (copie pas encore en vente) reste propose : la carte choisie la remplace
            libres = _dicts(c.execute("SELECT a.item_id, a.n, a.titre, a.cout, a.date, a.photo FROM achats_ebay a LEFT JOIN cartes k ON k.id = a.carte_id "
                                      "WHERE a.carte_id IS NULL OR (k.source = 'achat eBay' AND k.statut = 'En stock' AND COALESCE(k.item_number, '') = '') "
                                      "ORDER BY a.date DESC LIMIT 400"))
        finally:
            c.close()
        cib = cartes_match.cible_titre(t)
        nom = (cib.get("joueur") or "").split()[-1:]
        out = []
        for a in libres:
            ta = cartes_match.norm(a["titre"] or "")
            if nom and not re.search(r"\b" + re.escape(nom[0]) + r"\b", ta):
                continue                                 # pas le meme joueur : jamais propose
            meme = not cartes_match.raisons_refus(cib, a["titre"] or "")
            a["meme_carte"] = meme
            a["photo"] = a["photo"] if a.get("photo") and a["photo"] != "-" else None
            a["score"] = round((0.6 if meme else 0) + 0.4 * difflib.SequenceMatcher(None, cartes_match.norm(t), ta).ratio(), 3)
            out.append(a)
        out.sort(key=lambda a: -a["score"])
        return {"ok": True, "achats": out[:4]}

    # -- comptoir (boutique physique) -----------------------------------------------------------
    def comptoir_vente(self, d):
        """d : {lignes: [{carte_id?, description, prix}], paiement, client_id, taxes (bool), credit_utilise}"""
        d = d or {}
        r = self.reglages_lire()
        lignes = [l for l in (d.get("lignes") or []) if _float(l.get("prix")) is not None]
        if not lignes:
            return {"ok": False, "erreur": "Panier vide"}
        sous_total = round(sum(_float(l["prix"]) for l in lignes), 2)
        taxes = round(sous_total * r["taxes_pct"] / 100, 2) if d.get("taxes", True) else 0.0
        total = round(sous_total + taxes, 2)
        credit = max(0.0, min(_float(d.get("credit_utilise")) or 0, total))
        with _verrou:
            c = self._db()
            try:
                # 4 nov 2026 (revue) : le credit utilise ne depasse pas celui du client (et il faut un client)
                if credit:
                    cl = c.execute("SELECT credit FROM clients WHERE id=?", (d.get("client_id"),)).fetchone() if d.get("client_id") else None
                    credit = round(min(credit, max(0.0, (cl["credit"] or 0) if cl else 0.0)), 2)
                vid = c.execute("INSERT INTO ventes_comptoir (le, sous_total, taxes, total, paiement, client_id, lignes) VALUES (?,?,?,?,?,?,?)",
                                (_maintenant(), sous_total, taxes, total, d.get("paiement") or "Comptant", d.get("client_id"),
                                 json.dumps(lignes))).lastrowid
                if credit and d.get("client_id"):
                    c.execute("UPDATE clients SET credit = MAX(0, COALESCE(credit,0) - ?) WHERE id=?", (credit, d["client_id"]))
                c.commit()
            finally:
                c.close()
        for l in lignes:
            if l.get("carte_id"):
                self.carte_vendre(l["carte_id"], {"canal": "Magasin", "prix": l["prix"], "client_id": d.get("client_id")})
        return {"ok": True, "id": vid, "sous_total": sous_total, "taxes": taxes, "total": total, "a_payer": round(total - credit, 2)}

    def rachat_calculer(self, valeurs):
        r = self.reglages_lire()
        paliers = [(float(s), float(p) / 100) for s, p in r["paliers_rachat"]]
        return calcul.offre_rachat(valeurs or [], paliers, r["bonus_credit"] / 100)

    def rachat_accepter(self, d):
        """d : {lignes: [{titre, joueur, valeur}], mode: 'comptant'|'credit', client_id}. Les cartes
        entrent en inventaire avec leur cout = l'offre payee."""
        d = d or {}
        lignes = d.get("lignes") or []
        offre = self.rachat_calculer([l.get("valeur") for l in lignes])
        credit = d.get("mode") == "credit"
        if credit and not d.get("client_id"):            # 4 nov 2026 (revue) : un credit va a quelqu'un
            return {"ok": False, "erreur": "Choisis le client qui reçoit le crédit"}
        facteur = (offre["credit"] / offre["comptant"]) if (credit and offre["comptant"]) else 1.0
        with _verrou:
            c = self._db()
            try:
                c.execute("INSERT INTO rachats (le, client_id, valeur, offre, mode, lignes) VALUES (?,?,?,?,?,?)",
                          (_maintenant(), d.get("client_id"), offre["valeur"], offre["credit"] if credit else offre["comptant"],
                           "credit" if credit else "comptant", json.dumps(lignes)))
                if credit and d.get("client_id"):
                    c.execute("UPDATE clients SET credit = COALESCE(credit,0) + ? WHERE id=?", (offre["credit"], d["client_id"]))
                c.commit()
            finally:
                c.close()
        for l, o in zip(lignes, offre["lignes"]):
            self.carte_sauver({"titre": l.get("titre") or l.get("joueur") or "Carte rachetée", "joueur": l.get("joueur"),
                               "valeur": o["valeur"], "cout": round(o["offre"] * facteur, 2), "source": "rachat",
                               "emplacement": "Magasin", "client_id": d.get("client_id")})
        return {"ok": True, **offre, "paye": offre["credit"] if credit else offre["comptant"], "mode": "credit" if credit else "comptant"}

    def clients_liste(self):
        with _verrou:
            c = self._db()
            try:
                return _dicts(c.execute("SELECT * FROM clients ORDER BY nom"))
            finally:
                c.close()

    def client_sauver(self, d):
        d = d or {}
        with _verrou:
            c = self._db()
            try:
                if d.get("id"):
                    c.execute("UPDATE clients SET nom=?, contact=?, note=? WHERE id=?", (d.get("nom"), d.get("contact"), d.get("note"), d["id"]))
                    cid = d["id"]
                else:
                    cid = c.execute("INSERT INTO clients (nom, contact, note, credit, cree_le) VALUES (?,?,?,0,?)",
                                    (d.get("nom") or "Client", d.get("contact"), d.get("note"), _maintenant())).lastrowid
                c.commit()
            finally:
                c.close()
        return {"ok": True, "id": cid}

    def consignataires_liste(self):
        """Avec le montant du (cartes vendues pas encore payees)."""
        r = self.reglages_lire()
        with _verrou:
            c = self._db()
            try:
                out = _dicts(c.execute("SELECT * FROM consignataires ORDER BY nom"))
                for k in out:
                    pct = (k["pct_boutique"] if k["pct_boutique"] is not None else r["pct_consignation"]) / 100
                    vendues = _dicts(c.execute("SELECT prix_vendu, frais, port_paye FROM cartes WHERE consignataire_id=? "
                                               "AND statut='Vendue' AND consignation_payee=0", (k["id"],)))
                    k["du"] = round(sum(((v["prix_vendu"] or 0) - (v["frais"] or 0) - (v["port_paye"] or 0)) * (1 - pct) for v in vendues), 2)
                    k["nb_vendues"] = len(vendues)
                    k["nb_en_vente"] = c.execute("SELECT COUNT(*) FROM cartes WHERE consignataire_id=? AND statut!='Vendue'",
                                                 (k["id"],)).fetchone()[0]
            finally:
                c.close()
        return out

    def consignataire_sauver(self, d):
        d = d or {}
        with _verrou:
            c = self._db()
            try:
                if d.get("id"):
                    c.execute("UPDATE consignataires SET nom=?, contact=?, pct_boutique=? WHERE id=?",
                              (d.get("nom"), d.get("contact"), _float(d.get("pct_boutique")), d["id"]))
                    cid = d["id"]
                else:
                    cid = c.execute("INSERT INTO consignataires (nom, contact, pct_boutique, cree_le) VALUES (?,?,?,?)",
                                    (d.get("nom") or "Consignataire", d.get("contact"), _float(d.get("pct_boutique")), _maintenant())).lastrowid
                c.commit()
            finally:
                c.close()
        return {"ok": True, "id": cid}

    def consignation_payer(self, cons_id):
        du = next((k["du"] for k in self.consignataires_liste() if k["id"] == cons_id), 0)
        with _verrou:
            c = self._db()
            try:
                c.execute("UPDATE cartes SET consignation_payee=1 WHERE consignataire_id=? AND statut='Vendue'", (cons_id,))
                c.execute("INSERT INTO paiements_consignation (consignataire_id, montant, le) VALUES (?,?,?)", (cons_id, du, _maintenant()))
                c.commit()
            finally:
                c.close()
        return {"ok": True, "paye": du}

    # -- depenses et bilan ---------------------------------------------------------------------------
    def depense_ajouter(self, d):
        d = d or {}
        with _verrou:
            c = self._db()
            try:
                c.execute("INSERT INTO depenses (le, categorie, montant, note) VALUES (?,?,?,?)",
                          (d.get("le") or _maintenant()[:10], d.get("categorie") or "Autre", _float(d.get("montant")) or 0, d.get("note")))
                c.commit()
            finally:
                c.close()
        return {"ok": True}

    def bilan(self, mois=None):
        """mois « AAAA-MM » (defaut : ce mois-ci). Revenus et profit par canal.
        17 nov 2026 (Mathieu : « pourquoi le profit n'est pas le meme ? » accueil vs Vendues) : le profit ne compte que les
        ventes dont le cout est connu (comme l'onglet Vendues) ; une vente sans prix d'achat n'est pas 100 % de profit."""
        mois = mois or datetime.now().strftime("%Y-%m")
        out = {"mois": mois, "canaux": {}, "depenses": 0.0}
        with _verrou:
            c = self._db()
            try:
                # 16 nov 2026 (Mathieu : « pas sur de comprendre cette page ; revoir comment l'info est presentee ») : ou va
                # l'argent (cout des cartes, frais, livraison), les ventes sans cout connu et le mois d'avant pour comparer
                det = {"couts": 0.0, "frais": 0.0, "port": 0.0, "sans_cout": 0}
                for canal, rev, prof, nb, co, fr, pp, pc, sc in c.execute(
                        "SELECT canal, SUM(prix_vendu), SUM(CASE WHEN cout IS NOT NULL OR consignataire_id IS NOT NULL THEN profit ELSE 0 END), COUNT(*), SUM(COALESCE(cout,0)), SUM(COALESCE(frais,0)), "
                        "SUM(COALESCE(port_paye,0)), SUM(COALESCE(port_charge,0)), SUM(CASE WHEN cout IS NULL THEN 1 ELSE 0 END) "
                        "FROM cartes WHERE statut='Vendue' AND substr(vendu_le,1,7)=? GROUP BY canal", (mois,)):
                    out["canaux"][canal or "Autre"] = {"revenus": round(rev or 0, 2), "profit": round(prof or 0, 2), "nb": nb}
                    det["couts"] += co or 0
                    det["frais"] += fr or 0
                    det["port"] += (pp or 0) - (pc or 0)
                    det["sans_cout"] += sc or 0
                out["detail"] = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in det.items()}
                try:
                    y_, m_ = (int(x) for x in mois.split("-"))
                    prec = f"{y_ - 1}-12" if m_ == 1 else f"{y_}-{m_ - 1:02d}"
                    rv_, pf_, n_ = c.execute("SELECT COALESCE(SUM(prix_vendu),0), COALESCE(SUM(CASE WHEN cout IS NOT NULL OR consignataire_id IS NOT NULL THEN profit ELSE 0 END),0), COUNT(*) FROM cartes "
                                             "WHERE statut='Vendue' AND substr(vendu_le,1,7)=?", (prec,)).fetchone()
                    out["precedent"] = {"mois": prec, "revenus": round(rv_, 2), "profit": round(pf_, 2), "nb": n_}
                except (ValueError, TypeError):
                    pass
                ventes_libres = c.execute("SELECT lignes FROM ventes_comptoir WHERE substr(le,1,7)=?", (mois,)).fetchall()
                libre = sum(_float(l.get("prix")) or 0 for (lj,) in ventes_libres for l in json.loads(lj) if not l.get("carte_id"))
                if libre:
                    m = out["canaux"].setdefault("Magasin", {"revenus": 0.0, "profit": 0.0, "nb": 0})
                    m["revenus"] = round(m["revenus"] + libre, 2)
                    m["profit"] = round(m["profit"] + libre, 2)       # article sans cout connu
                taxes = c.execute("SELECT COALESCE(SUM(taxes),0) FROM ventes_comptoir WHERE substr(le,1,7)=?", (mois,)).fetchone()[0]
                out["taxes_percues"] = round(taxes, 2)
                out["depenses"] = round(c.execute("SELECT COALESCE(SUM(montant),0) FROM depenses WHERE substr(le,1,7)=?",
                                                  (mois,)).fetchone()[0], 2)
                out["rachats"] = round(c.execute("SELECT COALESCE(SUM(offre),0) FROM rachats WHERE substr(le,1,7)=? AND mode='comptant'",
                                                 (mois,)).fetchone()[0], 2)
            finally:
                c.close()
        brk = [b for b in self.breaks_liste() if str(b["cree_le"] or "")[:7] == mois]
        if brk:
            out["canaux"]["Breaks"] = {"revenus": round(sum(b["revenus"] for b in brk), 2),
                                       "profit": round(sum(b["profit"] for b in brk), 2), "nb": len(brk)}
        out["revenus"] = round(sum(v["revenus"] for v in out["canaux"].values()), 2)
        out["profit"] = round(sum(v["profit"] for v in out["canaux"].values()) - out["depenses"], 2)
        out["nb"] = sum(v["nb"] for v in out["canaux"].values())
        return out

    def ventes_analyse(self, periode="90"):
        """5 nov 2026 (Mathieu : « une section pour mes solds et faire une analyse profit ») : les cartes vendues sur une
        periode (« 30 », « 90 », « 365 », « tout » ou « AAAA-MM ») : revenus, profit, marge, retour sur le cout, delai de
        vente, profit par mois (12 mois), par type (gradee / raw), sport, canal, joueur ; meilleures ventes et pertes.
        Le profit ne compte que les ventes dont le cout est connu (les autres sont comptees a part : a relier)."""
        p = str(periode or "90").strip()
        if re.fullmatch(r"\d{4}-\d{2}", p):
            cond, args = "substr(vendu_le,1,7)=?", [p]
        elif p == "tout":
            cond, args = "1=1", []
        else:
            j = int(p) if p.isdigit() and 0 < int(p) <= 3650 else 90
            p = str(j)
            cond, args = "date(substr(vendu_le,1,10)) >= date('now', ?)", [f"-{j} days"]
        c = self._db()
        try:
            self._achats_table(c)
            cols = {r[1] for r in c.execute("PRAGMA table_info(cartes)")}
            sp = "sport" if "sport" in cols else "NULL AS sport"
            sel = (f"SELECT id, titre, joueur, annee, set_nom, parallele, tirage, auto, grade, {sp}, cout, prix_vendu, frais, profit, canal, "
                   "cree_le, vendu_le, photo, COALESCE((SELECT MIN(date) FROM achats_ebay a WHERE a.carte_id=cartes.id), date_achat) AS achete_le "
                   "FROM cartes WHERE statut='Vendue' AND vendu_le IS NOT NULL")
            l = _dicts(c.execute(sel + f" AND {cond} ORDER BY vendu_le DESC", args))
            douze = _dicts(c.execute("SELECT substr(vendu_le,1,7) AS m, COUNT(*) AS nb, SUM(prix_vendu) AS rev, "
                                     "SUM(CASE WHEN cout IS NOT NULL THEN profit END) AS prof FROM cartes WHERE statut='Vendue' "
                                     "AND date(substr(vendu_le,1,10)) >= date('now','start of month','-11 months') GROUP BY m ORDER BY m"))
        finally:
            c.close()

        def jour(x):
            try:
                return datetime.fromisoformat(str(x)[:10])
            except (TypeError, ValueError):
                return None
        for v in l:
            v["sans_cout"] = v.get("cout") is None
            if v["sans_cout"]:
                v["profit"] = None
            d0, d1 = jour(v.get("achete_le") or v.get("cree_le")), jour(v.get("vendu_le"))
            v["jours"] = (d1 - d0).days if d0 and d1 and d1 >= d0 else None

        def resume(g):
            ac = [v for v in g if not v["sans_cout"]]
            rev = round(sum(_float(v.get("prix_vendu")) or 0 for v in g), 2)
            rev_c = sum(_float(v.get("prix_vendu")) or 0 for v in ac)
            cout = sum(_float(v.get("cout")) or 0 for v in ac)
            prof = round(sum(_float(v.get("profit")) or 0 for v in ac), 2)
            return {"nb": len(g), "revenus": rev, "profit": prof, "avec_cout": len(ac),
                    "marge": round(100 * prof / rev_c, 1) if rev_c > 0 else None,
                    "roi": round(100 * prof / cout, 1) if cout > 0 else None}

        def par(cle, n=8):
            grp = {}
            for v in l:
                grp.setdefault(cle(v) or "Autre", []).append(v)
            out = [{"nom": k, **resume(g)} for k, g in grp.items()]
            out.sort(key=lambda x: (-(x["profit"] or 0), -x["revenus"]))
            return out[:n]
        k = resume(l)
        ac = [v for v in l if not v["sans_cout"]]
        js = sorted(v["jours"] for v in l if v["jours"] is not None)
        k.update(frais=round(sum(_float(v.get("frais")) or 0 for v in l), 2),
                 cout=round(sum(_float(v.get("cout")) or 0 for v in ac), 2),
                 profit_moyen=round(k["profit"] / len(ac), 2) if ac else None,
                 jours_median=js[len(js) // 2] if js else None,
                 sans_cout=sum(1 for v in l if v["sans_cout"]),
                 revenus_sans_cout=round(sum(_float(v.get("prix_vendu")) or 0 for v in l if v["sans_cout"]), 2),
                 pertes=sum(1 for v in ac if (_float(v.get("profit")) or 0) < 0))
        champs = ("id", "titre", "joueur", "annee", "set_nom", "parallele", "grade", "sport", "cout", "prix_vendu", "frais", "profit",
                  "canal", "vendu_le", "photo", "jours", "sans_cout")
        court = lambda v: {x: v.get(x) for x in champs}
        tri = sorted(ac, key=lambda v: -(_float(v.get("profit")) or 0))
        return {"ok": True, "periode": p, "kpis": k,
                "par_mois": [{"mois": m["m"], "nb": m["nb"], "revenus": round(m["rev"] or 0, 2), "profit": round(m["prof"] or 0, 2)} for m in douze],
                "par_type": par(lambda v: "Gradée" if str(v.get("grade") or "").strip() else "Raw", 2),
                "par_sport": par(lambda v: v.get("sport")),
                "par_canal": par(lambda v: v.get("canal")),
                "par_joueur": [x for x in par(lambda v: v.get("joueur"), 40) if x["nom"] != "Autre"][:8],
                "meilleures": [court(v) for v in tri[:5] if (_float(v.get("profit")) or 0) > 0],
                "pertes": [court(v) for v in reversed(tri[-5:]) if (_float(v.get("profit")) or 0) < 0],
                "liste": [court(v) for v in l[:500]], "total_liste": len(l)}

    def bilan_csv(self, mois=None):
        mois = mois or datetime.now().strftime("%Y-%m")
        s = io.StringIO()
        w = csv.writer(s)
        w.writerow(["Date", "Canal", "Description", "Revenu", "Frais", "Coût", "Profit"])
        with _verrou:
            c = self._db()
            try:
                for v in c.execute("SELECT * FROM cartes WHERE statut='Vendue' AND substr(vendu_le,1,7)=? ORDER BY vendu_le", (mois,)):
                    w.writerow([v["vendu_le"][:10], v["canal"], v["titre"], v["prix_vendu"], v["frais"], v["cout"], v["profit"]])
                # 4 nov 2026 (revue) : les ventes au comptoir sans fiche (une ligne ecrite a la main) comptent aussi
                for vc in c.execute("SELECT le, lignes FROM ventes_comptoir WHERE substr(le,1,7)=? ORDER BY le", (mois,)):
                    try:
                        lg = json.loads(vc["lignes"] or "[]")
                    except ValueError:
                        lg = []
                    for l in lg:
                        if not l.get("carte_id") and _float(l.get("prix")) is not None:
                            w.writerow([str(vc["le"])[:10], "Magasin", l.get("description") or "Vente au comptoir", _float(l["prix"]), 0, "", _float(l["prix"])])
                for d in c.execute("SELECT * FROM depenses WHERE substr(le,1,7)=?", (mois,)):
                    w.writerow([d["le"], "Dépense", f"{d['categorie']} {d['note'] or ''}".strip(), "", "", d["montant"], -d["montant"]])
            finally:
                c.close()
        for b in self.breaks_liste():
            if str(b["cree_le"] or "")[:7] == mois:
                w.writerow([b["cree_le"][:10], "Break", b["nom"], b["revenus"], b["frais"], b["cout"], b["profit"]])
        return {"ok": True, "csv": s.getvalue(), "nom": f"bilan_{mois}.csv"}

    # -- accueil « faire de l'argent » (22 oct 2026) ----------------------------------------------
    # Etudes dashboard : 3-5 chiffres en haut, chacun avec sa comparaison ; puis les actions
    # classees par $ ; le detail est un tap plus loin. Un vendeur veut savoir : combien je fais,
    # est-ce mieux qu'avant, et quoi faire MAINTENANT pour en faire plus.
    def _serie_profit(self, c, mois):
        """Profit cumule jour par jour du mois (cartes vendues + breaks - depenses)."""
        jours = {}
        for d, p in c.execute("SELECT substr(vendu_le,9,2), SUM(CASE WHEN cout IS NOT NULL OR consignataire_id IS NOT NULL THEN profit ELSE 0 END) FROM cartes WHERE statut='Vendue' "
                              "AND substr(vendu_le,1,7)=? GROUP BY 1", (mois,)):
            jours[int(d or 1)] = jours.get(int(d or 1), 0) + (p or 0)
        for d, m in c.execute("SELECT substr(le,9,2), SUM(montant) FROM depenses WHERE substr(le,1,7)=? GROUP BY 1", (mois,)):
            jours[int(d or 1)] = jours.get(int(d or 1), 0) - (m or 0)
        return jours

    def activites(self):
        """Onglets a montrer : ce que le vendeur fait vraiment (reglage, sinon deduit de ses donnees)."""
        r = self.reglages_lire().get("activites")
        if isinstance(r, dict):
            return {"breaks": bool(r.get("breaks")), "magasin": bool(r.get("magasin"))}
        with _verrou:
            c = self._db()
            try:
                brk = c.execute("SELECT COUNT(*) FROM breaks").fetchone()[0]
                mag = c.execute("SELECT (SELECT COUNT(*) FROM ventes_comptoir) + (SELECT COUNT(*) FROM rachats) "
                                "+ (SELECT COUNT(*) FROM consignataires) + (SELECT COUNT(*) FROM clients)").fetchone()[0]
            finally:
                c.close()
        return {"breaks": brk > 0, "magasin": mag > 0}

    # -- 22 oct 2026 (Mathieu : « la meme app, tu choisis l'option vendeur ou acheteur pour separer
    # les fonctions et alleger le tout ; ca doit etre sexy et simple ») - volet ACHETEUR ------------
    # -- 23 oct 2026 : accueil « plein controle » (nouvelles + pouls des mises a jour), repris de Hall of Cardz --
    def accueil_live(self, langue=None):
        import nouvelles
        try:
            nouvelles.rafraichir_si_besoin()
        except Exception:
            pass
        r = self.reglages_lire()
        principal = sports.valide(r.get("sport"))
        with _verrou:
            c = self._db()
            try:
                lignes = _dicts(c.execute("SELECT titre, joueur, equipe, set_nom, marque, sport FROM cartes "
                                          "WHERE statut!='Vendue' ORDER BY id DESC LIMIT 1500"))
                sante_maj = (c.execute("SELECT MAX(maj) FROM sante").fetchone() or [None])[0]
                opp_maj = (c.execute("SELECT MAX(vu_le) FROM opportunites").fetchone() or [None])[0]
            finally:
                c.close()
        compte = {}
        joueurs = []
        for k in lignes:
            sp = k.get("sport") or sports.detecter(k.get("titre"), k.get("equipe"), k.get("set_nom"), k.get("marque"), defaut=principal)
            compte[sp] = compte.get(sp, 0) + 1
            if k.get("joueur") and k["joueur"] not in joueurs:
                joueurs.append(k["joueur"])
        ordre = sorted(compte, key=lambda x: -compte[x])
        if principal not in ordre:
            ordre.insert(0, principal)
        lg = langue if langue in ("fr", "en") else (r.get("langue") or "fr")
        try:                                     # les nouvelles ne doivent jamais bloquer l'accueil
            n = nouvelles.pour(ordre[:3], joueurs[:300], langue=lg)
        except Exception as e:
            print("Nouvelles accueil : " + repr(e), flush=True)
            n = {"items": [], "maj": None}
        try:                                     # 18 nov 2026 : les sorties de produits (Upper Deck au hockey, Topps au baseball)
            import sorties
            prod = sorties.annonces(principal, lg)
            if prod:
                n = dict(n, items=prod + [x for x in (n.get("items") or []) if x.get("titre") not in {p_["titre"] for p_ in prod}])
        except Exception as e:
            print("Sorties (nouvelles) : " + repr(e)[:160], flush=True)
        st = ebay_compte.statut()
        pouls = []
        if st.get("connecte"):
            pouls.append({"id": "ebay", "nom": "eBay", "dernier": st.get("derniere_synchro"), "freq_min": 60,
                          "href": "#reglages", "note": "annonces, ventes, frais"})
        if st.get("cles_ok"):
            pouls.append({"id": "sante", "nom": "Tes prix", "dernier": sante_maj, "freq_min": 60, "href": "#sante"})
            pouls.append({"id": "deals", "nom": "Deals", "dernier": opp_maj, "freq_min": 60, "href": "#deals"})
        auto = True                              # 27 oct 2026 : recalculees chaque jour depuis les ventes SoldComps
        pouls.append({"id": "valeurs", "nom": "Joueurs", "dernier": valeurs.statut().get("maj"), "freq_min": 1440 if auto else 10080,
                      "href": "#reglages", "note": "chaque jour" if auto else "chaque semaine"})
        pouls.append({"id": "nouvelles", "nom": "Infos", "dernier": n.get("maj"), "freq_min": 120, "href": "#accueil"})
        for p in pouls:
            p["dernier"] = str(p["dernier"])[:19] if p.get("dernier") else None
        return {"ok": True, "nouvelles": n["items"], "sports": ordre[:3], "pouls": pouls,
                "maintenant": datetime.now().isoformat(timespec="seconds")}

    # -- deals (24 oct 2026) : les tiens (rachats de ce que tu as vendu) + ceux du chasseur partage (deals.py) --
    _ETIQ = {}
    _VAL_CACHE = {}

    @classmethod
    def _valeur_en_cache(cls, x, calculer=True):
        """30 oct 2026 (Mathieu : « les cartes de Savage n'ont pas de % ni de comps ») : un encan garde sans valeur prend
        celle des ventes deja connues de LA MEME carte (le cache des ventes : 3 jours, aucun credit). -> (valeur, n) | None.
        Garde 15 min par annonce."""
        import deals as _dl
        import vendues
        k = str(x.get("item_id"))
        e = cls._VAL_CACHE.get(k)
        if e and time.time() - e[0] < cls.VAL_CACHE_S:
            return e[1]
        if not calculer:
            # 4 nov 2026 (vitesse) : perimee -> l'ancienne valeur tout de suite (recalculee en fond par l'appelant)
            return e[1] if e else None
        r = None
        try:
            cib = cartes_match.cible_titre(x.get("titre") or "")
            q = (cartes_match.requete_ebay(cib) or "").strip()
            v = vendues.en_cache(q) if q else None
            if v:
                va = _dl.valeur_ou_saison({"titre": x.get("titre"), "item_id": k}, v, [], cib=cib)
                if va:
                    r = (va[0], va[2])
        except Exception:
            r = None
        if len(cls._VAL_CACHE) > 20000:                  # la plus vieille moitie, pas tout d'un coup
            for z in list(cls._VAL_CACHE)[:10000]:
                cls._VAL_CACHE.pop(z, None)
        cls._VAL_CACHE[k] = (time.time(), r)
        return r

    # 31 oct 2026 (Mathieu : « Server error » sur Deals, « tres tres lent ») : l'ecran Deals calculait la valeur de CHAQUE encan
    # suivi sans valeur (jusqu'a 2 500) pendant la requete : 18 s sur un ordinateur rapide, plus d'une minute sur Render,
    # et la requete tombait. Maintenant : au plus VAL_BUDGET_S de calcul par requete ; le reste se calcule en arriere-plan
    # (un seul fil, doucement) et apparait a la prochaine ouverture. Les valeurs sont gardees 1 h (ventes en cache : 3 jours).
    VAL_CACHE_S = 3600
    VAL_BUDGET_S = 0.0                 # 4 nov 2026 (vitesse) : le reste se calcule en fond. 28 nov 2026 : rien dans la requete (un seul
    #                                    calcul prenait parfois 3 s) ; server._radar_chaud les prepare toutes les 5 minutes
    _VAL_FIL = {"en_cours": False}

    @classmethod
    def _valeurs_en_fond(cls, items):
        if cls._VAL_FIL["en_cours"] or not items:
            return
        cls._VAL_FIL["en_cours"] = True

        def tache():
            try:
                for x in items:
                    cls._valeur_en_cache(x)
                    time.sleep(0.01)                     # laisse passer les ecrans des utilisateurs
            finally:
                cls._VAL_FIL["en_cours"] = False
        threading.Thread(target=tache, daemon=True, name="valeurs-suivis").start()

    @classmethod
    def _etiquette_deal(cls, titre, joueur=None):
        """« 2025-26 Tim Hortons Next Gen Phenoms Michael Misa #NG-7 San Jose » -> (« Michael Misa », « 2025-26 Tim Hortons
        Next Gen Phenoms »). Le joueur reconnu, sinon (None, titre)."""
        r = cls._ETIQ.get((titre, joueur))
        if r is None:
            j = cartes_match.joueur_du_titre(titre, joueur)
            if not joueur and j and (set(j.split()) & _MOTS_INSERTS or len(j.split()) < 2):
                j = _nom_majuscules(titre) or j            # 3 nov 2026 : « COSMIC », « BEAM » : un nom d'insert, pas un joueur
            cap = lambda w: re.sub(r"^(Mc|O')([a-z])", lambda m: m.group(1) + m.group(2).upper(), w.capitalize()) if len(w) > 3 else w.capitalize()
            nom = " ".join(cap(w) for w in j.split()) if j and len(j) < 40 else None
            reste = titre
            if nom:
                reste = re.sub(r"(?i)\b" + r"\s+".join(re.escape(w) for w in j.split()) + r"\b", " ", titre)
            reste = re.sub(r"#\s*\S+", " ", reste)
            if cartes_match._EQUIPES_MOTS["t"] is None:
                cartes_match._EQUIPES_MOTS["t"] = cartes_match._mots_equipes()
            eq = cartes_match._EQUIPES_MOTS["t"] | {"st.", "st"}
            mots = re.sub(r"\s+", " ", reste).strip(" -·,").split()
            while len(mots) > 2 and cartes_match.norm(mots[-1]) in eq:     # l'equipe en fin de titre (San Jose Sharks)
                mots.pop()
            reste = " ".join(mots)
            r = cls._ETIQ[(titre, joueur)] = (nom, reste[:60])
            if len(cls._ETIQ) > 20000:
                cls._ETIQ.clear()
        return r

    @staticmethod
    def _ramasser(x, chez):
        """30 oct 2026 (Mathieu : « Remi, Savage et CF31, je peux aller pick up sur place ») : chez un vendeur ou
        l'utilisateur ramasse, le port ne compte pas : prix, rabais et mise max sans livraison."""
        if not chez or str(x.get("vendeur") or "").lower() not in chez:
            return x
        port = float(x.get("port") or 0)
        y = dict(x, ramassage=True, port=0.0)
        if port:
            y["total"] = round(max(0.0, (x.get("total") or 0) - port), 2)
            if y.get("valeur"):
                y["ratio"] = round(y["total"] / y["valeur"], 3)
            if y.get("mise_max") is not None:
                y["mise_max"] = round(y["mise_max"] + port, 2)
        return y

    def _chez_ramassage(self):
        return {str(v).strip().lower() for v in (self.reglages_lire().get("ramassage") or []) if str(v).strip()}

    def _deals_fusion(self):
        if not ebay_prix_actif():              # 10 nov 2026 : les deals calcules = admin (licence eBay) ; partout (accueil...)
            return []
        import deals
        try:
            deals.chasser_si_besoin()
        except Exception:
            pass
        r = self.reglages_lire()
        fp, ff = (r["frais_ebay_pct"] or 0) / 100, r["frais_ebay_fixe"] or 0
        pays = str(r.get("pays") or "CA").upper()
        pays = pays if pays in deals.PAYS else "CA"
        limite = (datetime.now() - timedelta(days=4)).isoformat()
        with _verrou:
            c = self._db()
            try:
                c.execute("CREATE TABLE IF NOT EXISTS deals_masques (item_id TEXT PRIMARY KEY)")
                masques = {x[0] for x in c.execute("SELECT item_id FROM deals_masques")}
                # 26 oct 2026 (Mathieu : « les faux deals sont encore presents ?? ») : les « rachats » (une annonce comparee a
                # TA vente d'avant, pas aux ventes eBay de la meme carte) ne sont plus des deals : ils restent dans Sante
                opps = []
            finally:
                c.close()
        out = {}
        for o in opps:
            out[o["item_id"]] = {"item_id": o["item_id"], "titre": o["titre"], "total": o["total"], "photo": o.get("photo"), "url": o["url"],
                                 "valeur": o.get("ref_prix"), "ratio": o.get("ratio") or 1, "encan": False, "fin": None, "vu_le": o.get("vu_le"),
                                 "sport": sports.detecter(o.get("titre"), defaut=r.get("sport") or sports.DEFAUT), "source": "ventes",
                                 "comps": json.loads(o["comps"]) if o.get("comps") else [], "ref_titre": o.get("ref_titre")}
        maint_utc = datetime.utcnow().isoformat()
        for g in deals.lire_vite().get("deals") or []:
            if not deals.valide(g):
                continue
            if g.get("encan") and not (maint_utc < str(g.get("fin") or "").replace("Z", "") and deals.encan_admis(g)):
                continue                       # fini, trop loin (7 nov : 24 h, 5 jours chez Savage, Remi, CF31) ou sans mise
            out.setdefault(g["item_id"], {**g, "source": "marche"})
        lst = []
        chez = self._chez_ramassage()
        for x in out.values():
            if x["item_id"] in masques:
                continue
            x = self._ramasser(x, chez)
            x["_pays"] = pays                     # 9 nov 2026 : taxes et douanes du pays de l'acheteur
            # 26 oct 2026 : « −96 % » sur une carte a prix fixe = presque toujours une autre carte (pas la meme parallele,
            # pas le patch) : trop beau pour etre vrai, on ne le montre pas
            if not x.get("encan") and (x.get("ratio") or 1) < (0.25 if (x.get("valeur") or 0) >= 400 else 0.15):
                continue                     # 5 nov 2026 (Fantilli Signature Materials a 253 $ « vaut 1 393 $ ») : une carte de 400 $+
                                             # a prix fixe sous 25 % de sa valeur, c'est presque toujours une autre carte
            x["gain"] = round(_net_rev(x.get("valeur") or 0) - _paye(x.get("total") or 0, x), 2)
            x["taxe_achat"] = deals.taxe_de(x)                 # 8 nov 2026 : l'ecran compte les memes frais (importation)
            if not x.get("encan") and x["gain"] <= 1:          # 26 oct 2026 : pas de profit apres les frais : pas un deal
                continue
            x["rabais"] = round(100 * (1 - (x.get("ratio") or 1)))
            lst.append(x)
        return lst

    # 11 nov 2026 (Mathieu : « j'ai besoin d'un visuel de TOUS les deals en ce moment, avec ces vendeurs-la, pour l'admin ;
    # on en avait avant, la juste 13 : il s'est passe quelque chose ») : tout ce que le chasseur a garde, montre ou pas, et
    # pour chaque carte cachee, la regle qui la cache. Admin seulement.
    RAISONS_CACHE = {"fini": "Encan fini", "vieux": "Pas revu sur eBay depuis 6 h", "encan": "Encan : plus de 24 h ou sans mise",
                     "monte": "Prix ou mise au-dessus du max", "invalide": "Annonce invalide", "masque": "Retiré (« pas un deal »)",
                     "trop_beau": "Trop beau (autre carte ?)", "sans_profit": "Plus de profit", "sans_valeur": "Sans valeur calculée"}

    def deals_admin_tout(self, d=None):
        if not self._est_admin() or not ebay_prix_actif():
            return {"ok": False, "erreur": "Admin seulement"}
        import deals as _dl
        dd = _dl.lire_vite()
        maint = datetime.now(timezone.utc)
        lim6 = (maint - timedelta(hours=6)).isoformat()
        with _verrou:
            c = self._db()
            try:
                c.execute("CREATE TABLE IF NOT EXISTS deals_masques (item_id TEXT PRIMARY KEY)")
                masques = {x[0] for x in c.execute("SELECT item_id FROM deals_masques")}
            finally:
                c.close()
        ret = dd.get("retires") or {}
        vus, out, compte = set(), [], {}
        sources = [(g, False) for g in dd.get("deals") or []] + [(g, True) for g in dd.get("suivis") or []]
        for g, suivi in sources:
            k = str(g.get("item_id") or "")
            if not k or k in vus:
                continue
            vus.add(k)
            x = _dl.a_jour(dict(g))
            r = None
            if k in masques or k in ret:
                r = "masque"
            elif not _dl.encore_ouvert(x, maint):
                r = "fini"
            elif str(x.get("vu_le") or "") < lim6:
                r = "vieux"
            elif not _dl.encan_admis(x, maint):
                r = "encan"
            elif suivi and not x.get("valeur"):
                r = "sans_valeur"
            elif not suivi and not _dl.valide(x):
                r = "invalide"
            elif x.get("valeur") and x.get("total") is not None:
                pm = _dl.prix_max(x["valeur"], taxe=_dl.taxe_de(x, valeur=x["valeur"]))
                if (not x.get("encan") and x["total"] > pm) or (x.get("encan") and x.get("mise_max") is not None
                                                               and float(x["total"]) - float(x.get("port") or 0) > float(x["mise_max"]) + 0.5) \
                        or (suivi and x["total"] > pm):
                    r = "monte"
                elif not x.get("encan") and (x.get("ratio") or 1) < (0.25 if x["valeur"] >= 400 else 0.15):
                    r = "trop_beau"
            if x.get("valeur") and x.get("total") is not None:
                x["gain"] = round(_net_rev(x["valeur"]) - _paye(x.get("total") or 0, x), 2)
                x["rabais"] = round(100 * (1 - (x.get("total") or 0) / x["valeur"]))
                x["taxe_achat"] = _dl.taxe_de(x)
                if r is None and not x.get("encan") and x["gain"] <= 1:
                    r = "sans_profit"
            x["cache"] = r
            x["source"] = "marche"
            v = str(x.get("vendeur") or "").lower()
            x["groupe"] = v if v in _dl.VENDEURS_LONGS else ("fin" if _dl.rang_vendeur(v) in (3, 7) else ("petits" if _dl.rang_honnete(x) == 0 else "autres"))
            compte[r or "visible"] = compte.get(r or "visible", 0) + 1
            out.append(x)
        out.sort(key=lambda x: (0 if not x["cache"] else 1, _dl.rang_ordre(x.get("vendeur")), str(x.get("fin") or "9")))
        for x in out[:900]:
            if "joueur_n" not in x:
                x["joueur_n"], x["carte_n"] = self._etiquette_deal(x.get("titre") or "", None)
        return {"ok": True, "deals": out[:900], "n": len(out), "compte": compte, "raisons": self.RAISONS_CACHE,
                "maj": dd.get("maj")}

    @staticmethod
    def _gain_affiche(x, fp=None, ff=None):
        """Le profit que l'ecran affiche : un encan, a la mise max (port compris) ; un prix fixe, au prix demande."""
        if x.get("encan") and x.get("mise_max") is not None and x.get("valeur") and fp is not None:
            import deals as _dlg
            return _net_rev(x["valeur"]) - _paye(float(x["mise_max"]) + _dlg.port_eff(x.get("port")), x)
        return x.get("gain") or 0

    @staticmethod
    def _deals_filtrer(lst, f):
        """prix_min / prix_max (total, $ CA), rabais_min (%), gain_min ($), valeur_min ($), joueurs [..] (un des noms),
        sortes [recrue, auto, patch, numerotee, gradee, brute] (toutes demandees), avec_mise (encans avec au moins 1 mise)."""
        n = lambda k: _float(f.get(k))
        pmin, pmax, rmin, gmin, vmin = n("prix_min"), n("prix_max"), n("rabais_min"), n("gain_min"), n("valeur_min")
        joueurs = [cartes_match.norm(j) for j in (f.get("joueurs") or []) if str(j).strip()][:20]
        sortes = [x for x in (f.get("sortes") or []) if x in ("recrue", "auto", "patch", "numerotee", "gradee", "brute", "veteran", "hit")]
        # 9 nov 2026 (Mathieu : « dans nos filtres, ne pas mettre un pays x ou y ») : les pays de provenance exclus
        exclus = {str(p_).upper()[:2] for p_ in (f.get("pays_exclus") or []) if re.fullmatch(r"[A-Za-z]{2}", str(p_ or ""))}
        out = []
        for x in lst:
            if exclus and str(x.get("lieu") or "").upper()[:2] in exclus:
                continue
            if pmin is not None and (x.get("total") or 0) < pmin or pmax is not None and (x.get("total") or 0) > pmax:
                continue
            if rmin is not None and (x.get("rabais") or 0) < rmin:
                continue
            if gmin is not None and Api._gain_affiche(x, f.get("_fp"), f.get("_ff")) < gmin:
                continue
            if vmin is not None and (x.get("valeur") or 0) < vmin:
                continue
            if f.get("avec_mise") and x.get("encan") and not x.get("mises"):
                continue
            t = cartes_match.norm(x.get("titre") or "")
            if joueurs and not any(j in t or j.split()[-1] in t.split() for j in joueurs):
                continue
            if sortes:
                d = cartes_match._decoder_memo(x.get("titre") or "")
                a = {"recrue": bool(d.get("rc")) or "young guns" in t or "rookie" in t, "auto": bool(d.get("auto")),
                     "patch": bool(d.get("patch")), "numerotee": d.get("serie") is not None, "gradee": bool(d.get("grade")),
                     "brute": not d.get("grade")}
                # 28 oct 2026 (Mathieu : « encore que des rookies ») : veterans / legendes (pas une recrue) et hits
                # 29 oct 2026 (« pas juste des rookies premiere annee ») : une RC vintage de legende ou une Young Guns de
                # 2023-24 (joueur de 3e/4e annee) compte comme veteran / legende ; seulement les recrues de l'annee n'y sont pas
                import deals as _dlr
                a["veteran"] = not _dlr.recrue_recente(t, d.get("rc"), d.get("annee"))
                a["hit"] = a["auto"] or a["patch"] or (d.get("serie") is not None and int(d["serie"]) <= 99)
                if not all(a[s_] for s_ in sortes):
                    continue
            out.append(x)
        return out

    _AG_ANN = {}
    AG_ANN_S = 1800                               # 30 minutes (deux appels eBay par carte ; jamais garde plus de 24 h)

    def a_grader_annonces(self, q, annee=None, num=None, serie=None):
        """27 nov 2026, 12 h 23 (Mathieu : « quand on clique sur les cartes a grader, on verrait toutes les raw, les moins cheres a
        vendre en ce moment, pour qu'on puisse aller les voir rapidement puis decider de les acheter ; en encan ou en vente
        directe »). Les annonces eBay EN COURS de la MEME carte (a_grader.classer : meme joueur, sorte, saison, /N, numero), RAW
        seulement (jamais une gradee), la moins chere d'abord (prix + port). ADMIN seulement, comme la liste."""
        if self._niveau_ag() == "gratuit":                       # 27 nov 2026 : Pro, Platine et admin (des annonces eBay en cours)
            return {"ok": False, "raison": "pro"}
        import a_grader
        q = re.sub(r"\s+", " ", str(q or "")).strip().lower()[:80]
        if len(q.split()) < 3:
            return {"ok": False, "raison": "carte"}
        try:
            an = int(annee) if annee not in (None, "") else None
            se = int(serie) if serie not in (None, "") else None
        except (TypeError, ValueError):
            return {"ok": False, "raison": "carte"}
        num = re.sub(r"[^a-z0-9]", "", str(num or "").lower()) or None
        pays = self._pays_radar()
        k = (q, an, se, num, str(pays))
        e = Api._AG_ANN.get(k)
        if e and time.time() - e[0] < Api.AG_ANN_S:
            return {"ok": True, "annonces": e[1], "le": e[2]}
        res = []
        for ench in (False, True):
            try:
                res += ebay_compte.rechercher(q + (f" /{se}" if se else ""), categorie=CATEGORIE_CARTES, limite=100 if ench else 200, fond=False,
                                              encheres=ench, recentes=not ench, pays=pays) or []
            except TypeError:
                pass
            except Exception as ex:
                print("A grader (annonces) : " + repr(ex)[:160], flush=True)
                return {"ok": False, "erreur": "eBay ne répond pas en ce moment"}
        maint, vus, out = time.time(), set(), []
        for x in res:
            iid = str(x.get("item_id") or "")
            tot = round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2)
            if not iid or iid in vus or not tot:
                continue
            try:
                c = a_grader.classer(x.get("titre") or "")
            except Exception:
                c = None
            if not c or c[1] != "raw":
                continue
            j_, q_, an_, se_, num_ = c[0]
            if q_ != q or se_ != se or (an is not None and an_ != an) or (num and num_ and num_ != num):
                continue
            if x.get("encan") and x.get("fin"):
                try:
                    if datetime.fromisoformat(str(x["fin"]).replace("Z", "+00:00")).timestamp() < maint:
                        continue
                except ValueError:
                    pass
            vus.add(iid)
            out.append({"item_id": iid, "titre": x.get("titre"), "total": tot, "photo": x.get("photo"), "url": x.get("url"),
                        "encan": bool(x.get("encan")), "fin": x.get("fin"), "mises": x.get("mises"), "lieu": x.get("lieu")})
        out.sort(key=lambda x: x["total"])
        out = out[:24]
        le = datetime.now().isoformat(timespec="seconds")
        with Api._RECH_VERROU:
            if len(Api._AG_ANN) > 300:
                for z in sorted(Api._AG_ANN, key=lambda z: Api._AG_ANN[z][0])[:150]:
                    Api._AG_ANN.pop(z, None)
            Api._AG_ANN[k] = (time.time(), out, le)
        return {"ok": True, "annonces": out, "le": le}

    def _niveau_ag(self):
        """27 nov 2026 (Mathieu : « go pousse tout dans Pro, Platine et admin ; pour le free on doit limiter » ; son choix : la pastille
        visible, le detail pour Pro) : « comps » (admin, Platine : les montants), « pro » (la pastille et sa confiance, jamais un
        prix), « gratuit » (la pastille seule ; la toucher ouvre Passe a Pro)."""
        if comps_permis(self):
            return "comps"
        try:
            return "pro" if forfaits.est_pro() else "gratuit"
        except Exception:
            return "gratuit"

    def mediane_3mois(self, q):
        """27 nov 2026, 22 h 13 (Mathieu : « une mediane du prix des ventes des 3 derniers mois » ; « on y va pour Pro, on doit jouer le
        plus possible sur la limite le temps de l'obtention de l'accord ») : UN chiffre (la mediane des 90 derniers jours de la carte, a
        sa note) et le nombre de ventes ; jamais la liste des ventes. Pro, Platine et admin."""
        if self._niveau_ag() == "gratuit":
            return {"ok": False, "raison": "pro"}
        q = re.sub(r"\s+", " ", str(q or "")).strip()[:200]
        if len(q) < 6:
            return {"ok": False, "raison": "carte"}
        import statistics
        import vendues
        try:
            # 27 nov, 22 h 38 : le verrou des comps coupait la recherche d'un compte Pro (rien ne sortait) ; ouvert pour ce geste
            with _comp_pro_ouvert():
                r = vendues.par_gradation(q, requete=True, fond=False, jours=120)
        except Exception as e:
            return {"ok": False, "erreur": type(e).__name__}
        m = re.search(r"\b(psa|bgs|sgc|cgc)\s*(10|9\.5|9|8)\b", q, re.I)
        voulue = f"{m.group(1).lower()} {m.group(2)}" if m else "brute"
        S_ = {s.get("cle"): s for s in (r or {}).get("series") or []}
        s = S_.get(voulue)
        if not s:
            return {"ok": False, "raison": "peu de ventes"}
        d0 = (datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d")
        p = [float(x[1]) for x in s.get("points") or [] if str(x[0])[:10] >= d0 and x[1]]
        if len(p) < 2:
            return {"ok": False, "raison": "peu de ventes"}
        return {"ok": True, "mediane": round(statistics.median(p), 2), "n": len(p), "note": s.get("nom") or voulue}

    def comp_rapide(self, q):
        """27 nov 2026, 22 h 38 (Mathieu, l'ecran apres un scan : « trop d'info, doit fitter dans une fenetre et on doit voir le prix des
        last comps de maniere zone grise avec eBay ; on skip l'etape de cliquer sur le lien vers eBay, on leur montre direct une fenetre ;
        si rien vendu dans les 3 derniers mois on fonce CompSniper ; encore plus rapide ») : UN appel : la mediane des 90 derniers jours
        de la carte (a sa note), ses dernieres ventes (prix, date, titre, lien), et l'annee de CompSniper quand rien n'est vendu en 3 mois.
        Pro, Platine et admin (decision de Mathieu, en attendant l'accord d'eBay) ; le compte gratuit : rien."""
        if self._niveau_ag() == "gratuit":
            return {"ok": False, "raison": "pro"}
        q = re.sub(r"\s+", " ", str(q or "")).strip()[:200]
        if len(q) < 6:
            return {"ok": False, "raison": "carte"}
        import vendues
        try:
            with _comp_pro_ouvert():
                return vendues.comp_rapide(q)
        except Exception as e:
            return {"ok": False, "erreur": type(e).__name__}

    def _a_grader_type_de(self, annonces, cle="item_id", titre=lambda x: x.get("titre")):
        """27 nov 2026 (Mathieu : « la Clear Cut va suivre la base ») : pour une carte raw PAS mesuree, le fait de son type (« les Young
        Guns valent x14 en PSA 10, mediane de 120 cartes ») ; Pro, Platine et admin ; jamais un prix."""
        try:
            if self._niveau_ag() == "gratuit":
                return {}
            import a_grader
            o = {}
            for x in annonces or []:
                k = x.get(cle)
                if k is None or str(k) in o or a_grader.mesure(titre(x), x.get("joueur")):
                    continue
                t = a_grader.type_de(titre(x), x.get("joueur"))
                if t:
                    o[str(k)] = {"nom": t.get("nom"), "m": t.get("m"), "n": t.get("n")}
            return o
        except Exception as e:
            print("A grader (type) : " + repr(e)[:160], flush=True)
            return {}

    def _a_grader_de(self, annonces, cle="item_id", titre=lambda x: x.get("titre")):
        """27 nov 2026 (Mathieu : « une pastille dans Radar [...] tres, tres simple pour le end user de comprendre rapidement
        qu'est-ce qui est a grader ou non ») : {identifiant: la pastille « A grader »} pour les cartes NON gradees de la liste
        (a_grader.pastille : meme joueur, meme sorte, meme saison). ADMIN seulement pour l'instant (la pastille de l'admin porte
        des prix) ; envoyee A COTE des annonces, jamais ecrite dedans (elles sont partagees entre les comptes)."""
        try:
            niv = self._niveau_ag()
            import a_grader
            o = {}
            for x in annonces or []:
                k = x.get(cle)
                if k is None or str(k) in o:
                    continue
                e = a_grader.pastille(titre(x), x.get("joueur"))
                if e:
                    o[str(k)] = a_grader.pour_client(e, prix=niv == "comps", verrou=niv == "gratuit")
            return o
        except Exception as e:
            print("A grader (pastille) : " + repr(e)[:160], flush=True)
            return {}

    _ENT_LE = [0.0]

    def deals_liste(self, f=None):
        def _ts(v):
            try:
                return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
            except ValueError:
                return 0.0
        """Filtres : sports [..], type fixe|encan, tri rabais|fin|prix|gain|recent. Gratuit : les 5 meilleurs."""
        import forfaits
        f = f or {}
        if not ebay_prix_actif():
            return {"ok": True, "deals": [], "pres": [], "n": 0, "total": 0, "pro": forfaits.est_pro(), "limite": None,
                    "secours": False, "sports": {}, "coupe": True}
        import deals as _dl
        # 27 oct 2026 (revue) : verifie AUSSI a la lecture (meme si le chasseur est en panne) : vu il y a 6 h au plus, encan pas fini
        lim_l = (datetime.now(timezone.utc) - timedelta(hours=6)).isoformat()
        # 10 dec 2026 (Mathieu, capture du Radar : « juste 6 deals ? », alors que le serveur en garde 344 en stock) : l'entonnoir. A
        # chaque etape, combien il en reste ; ecrit au journal pour l'admin (une fois par 5 minutes) : on sait OU les deals partent
        ent_ = []
        tout = self._deals_fusion()
        ent_.append(("en stock", len(tout)))
        tout = [x for x in tout if _dl.encore_ouvert(x) and (x.get("source") != "marche" or str(x.get("vu_le") or "") >= lim_l)]
        ent_.append(("ouverts, vus < 6 h", len(tout)))
        # 6 nov 2026 (Mathieu : « mettre a jour les max bid au plus vite ») : la mise max de chaque deal refaite a la lecture
        # avec la regle d'aujourd'hui (30 % de profit net) ; un prix fixe qui ne laisse plus ce profit n'est plus un deal
        tout = [_dl.a_jour(x) for x in tout if _dl.encan_admis(x)]        # 7 nov : 24 h et une mise (sauf Savage, Remi, CF31)
        ent_.append(("encans admis", len(tout)))
        prov_ = self._provenance()                                        # 11 nov 2026 : les pays d'expedition choisis
        if not set(prov_) >= {"CA", "US"}:
            tout = [x for x in tout if not str(x.get("lieu") or "").strip() or str(x.get("lieu")).upper()[:2] in prov_]
        rg = self.reglages_lire()
        pays = str(rg.get("pays") or "CA").upper()
        pays = pays if pays in _dl.PAYS else "CA"
        ent_.append(("pays choisis", len(tout)))
        tout = [x for x in tout if x.get("encan") or not (x.get("valeur") and x.get("total") and x["total"] > _dl.prix_max(x["valeur"], taxe=_dl.taxe_de(x, valeur=x["valeur"])))]
        ent_.append(("prix fixe sous le prix max", len(tout)))
        # 2 nov 2026 (Mathieu : « quand le prix suggere est depasse par le bid actuel, ce n'est plus un deal, il ne devrait plus
        # etre la ») : la mise du moment (hors port) au-dessus de la mise max -> hors des deals, tout de suite a la lecture
        tout = [x for x in tout if not (x.get("encan") and x.get("mise_max") is not None and x.get("total")
                                        and float(x["total"]) - float(x.get("port") or 0) > float(x["mise_max"]) + 0.5)]
        ent_.append(("mise sous la mise max", len(tout)))
        fp_, ff_ = (rg["frais_ebay_pct"] or 0) / 100, rg["frais_ebay_fixe"] or 0
        # 4 nov 2026 (Mathieu : « pourquoi je vois encore les cartes en bas du montant du filtre ») : le profit minimum d'un
        # encan se compare au profit AFFICHE (a la mise max), pas a celui de la mise du moment (1 $ : toujours enorme)
        f = dict(f, _fp=fp_, _ff=ff_)
        # 8 nov 2026 (Mathieu : « prioriser les deals canadiens pour un Canadien et americains pour un Americain, a cause des
        # tarifs douaniers ») : les taxes et frais d'importation de SON pays, et la mise max qui va avec
        for x in tout:
            x["_pays"] = pays
            x["etranger"] = _dl.etranger(x)
            if pays != "CA" and x.get("encan") and x.get("valeur") and not x.get("mise_perso"):
                x["mise_max"] = round(_dl.prix_max(x["valeur"], taxe=_dl.taxe_de(x, valeur=x["valeur"])) - _dl.port_eff(x.get("port")), 2)
            x["taxe_achat"] = _dl.taxe_de(x)
        for x in tout:
            if x.get("valeur") and x.get("total") is not None:
                x["gain"] = round(_net_rev(x["valeur"]) - _paye(x.get("total") or 0, x), 2)
                x["rabais"] = round(100 * (1 - (x.get("total") or 0) / x["valeur"]))
        par_sport = {}
        for x in tout:
            par_sport[x.get("sport") or "hockey"] = par_sport.get(x.get("sport") or "hockey", 0) + 1
        par_pays = {}                                     # 9 nov 2026 : les pays de provenance (le filtre « pas ce pays »)
        for x in tout:
            p_ = str(x.get("lieu") or "").upper()[:2]
            if re.fullmatch(r"[A-Z]{2}", p_):
                par_pays[p_] = par_pays.get(p_, 0) + 1
        lst = [x for x in tout if not f.get("sports") or (x.get("sport") or "hockey") in f["sports"]]
        if f.get("type") == "fixe":
            lst = [x for x in lst if not x.get("encan")]
        elif f.get("type") == "encan":
            lst = [x for x in lst if x.get("encan")]
        # 25 oct 2026 (Mathieu : « une option de tri/filtre pour que l'utilisateur puisse customizer ses deals »)
        ent_.append(("sport et type", len(lst)))
        lst = self._deals_filtrer(lst, f)
        ent_.append(("filtres de l'ecran", len(lst)))
        # 11 nov 2026 (Mathieu : « ou sont tous mes deals ?! dans admin ») : l'admin voit TOUT (la chance reste dans la fiche)
        adm_ = self._est_admin()
        n_caches = [0]
        lst = self._avec_chances(lst, cacher=not adm_, compte=n_caches)
        ent_.append(("chance de gagner", len(lst)))
        if f.get("vendeurs"):                     # 29 oct 2026 : « tous les deals des gros vendeurs »
            lst = [x for x in lst if x.get("flux") == "vendeurs"]
        tri = f.get("tri") or "rabais"
        # 26 oct 2026 (Mathieu : « ca ne fonctionne pas quand je selectionne biggest profit, price, ending soon ») : un
        # commentaire avalait les tris « prix » et « gain » (tout retombait sur « meilleur deal »)
        cles = {"rabais": lambda x: (1 if x.get("encan") else 0, x.get("ratio") or 1),     # prix fixe d'abord : la mise d'un encan monte
                "prix": lambda x: (x.get("total") or 0, x.get("ratio") or 1),
                "gain": lambda x: (-Api._gain_affiche(x, fp_, ff_), x.get("ratio") or 1),       # le profit affiche
                "recent": lambda x: str(x.get("vu_le") or ""),
                "fin": lambda x: (0, str(x.get("fin")), 0) if x.get("encan") else (1, "", -_ts(x.get("vu_le")))}
        lst.sort(key=cles.get(tri, cles["rabais"]), reverse=(tri == "recent"))
        if tri == "rabais" and not f.get("sortes") and not f.get("joueurs"):
            lst = _dl.melanger(lst)                # 28 oct 2026 : pas un mur de Young Guns
        if tri == "rabais":
            # 29 oct 2026 (Mathieu : « as-tu priorise les vendeurs qu'on a mentionnes, et apres le reste ? ») : leurs deals d'abord
            # 30 oct 2026 : Savage, Remi, CF31, Slab Sharks, puis les autres vendeurs suivis, puis le reste
            ram_ = self._chez_ramassage() or None
            lst = sorted(lst, key=lambda x: _dl.rang_ordre(x.get("vendeur"), ram_) if x.get("flux") == "vendeurs" else 6)
        # 2 nov 2026 (Mathieu : « favoriser les places honnetes et les petits vendeurs ; Probstein et DC Sports en dernier ») :
        # dans chaque tri, les petits vendeurs d'abord, les maisons a volume a la toute fin (l'ordre du tri est garde a
        # l'interieur de chaque groupe)
        if tri in ("rabais", "gain"):
            lst = sorted(lst, key=lambda x: (_dl.rang_honnete(x) == 3, _dl.rang_honnete(x) if not (x.get("flux") == "vendeurs" and _dl.rang_vendeur(x.get("vendeur")) <= 3) else 0))
        else:
            lst = sorted(lst, key=lambda x: _dl.rang_honnete(x) == 3)
        for x in lst:
            x["recrue"] = _dl.est_recrue(x.get("titre"))
        if tri == "rabais" and not f.get("sortes"):
            # 31 oct 2026 (Mathieu : « je mets plus gros profit et je me retrouve avec des gros profits dans le bas ») :
            # en « profit » et en « prix », un seul classement, tout melange ; les veterans d'abord : le tri par defaut seulement
            # 29 oct 2026 (Mathieu : « encore que des caliss de rookies dans tes deals ») : veterans, legendes et jeunes de
            # 2e a 4e annee d'abord (hits compris) ; les recrues de l'annee ensuite (le chip « Recrues » les montre seules)
            lst = [x for x in lst if not x["recrue"]] + [x for x in lst if x["recrue"]]
        elif tri in ("fin", "recent") and not f.get("sortes") and not f.get("joueurs"):
            # 3 nov 2026 (Mathieu : « que des rookies ou Young Guns dans les deals... ENCORE », en « Finit bientot ») : en
            # « finit bientot » et « nouveaux » aussi (pas en profit ni en prix : la, un seul classement, comme demande), une recrue de l'annee n'en suit jamais une autre tant qu'il reste un veteran ou une legende
            # (l'ordre du tri est garde dans chaque groupe ; les maisons a volume restent a la fin)
            def entrelacer(l):
                v, r, out = [x for x in l if not x["recrue"]], [x for x in l if x["recrue"]], []
                while v or r:
                    if v:
                        out.append(v.pop(0))
                    if r:
                        out.append(r.pop(0))
                return out
            fin = [x for x in lst if _dl.rang_honnete(x) == 3]
            # 3 nov 2026 (revue) : en « finit bientot », les encans restent devant les prix fixes (entrelaces chacun de son cote)
            par = (lambda l: entrelacer([x for x in l if x.get("encan")]) + entrelacer([x for x in l if not x.get("encan")])) if tri == "fin" else entrelacer
            lst = par([x for x in lst if _dl.rang_honnete(x) != 3]) + par(fin)
        if tri in ("rabais", "gain", "recent"):
            lst = [x for x in lst if not x.get("etranger")] + [x for x in lst if x.get("etranger")]    # 8 nov : son pays d'abord
        prof = self._profil_deals()                      # 30 oct 2026 : mon profil de deals (Reglages)
        if adm_ and prof:                                # 11 nov 2026 (« ou sont tous mes deals ? dans admin ») : l'admin voit
            prof = {"favoris": prof.get("favoris")} if prof.get("favoris") else None     # tout ; ses favoris restent devant
        lst = self._appliquer_profil(lst, prof)
        ent_.append(("profil", len(lst)))
        if tri == "rabais":
            lst = self._varier_deals(lst)                # 9 nov 2026 : chacun son ordre (et ses joueurs a lui d'abord)
        lst = self._objectif_deals(lst, f)
        ent_.append(("objectif", len(lst)))
        # 15 nov 2026 (Mathieu : « SlabIQ doit aider a choisir quelle carte acheter, a quel moment et pourquoi » ; « itere
        # jusqu'a ce que le gain soit reel ») : le MOMENT du joueur lu sur sa Young Guns (banque YG, ventes = admin) croise
        # avec le rabais : Feu vert (rabais fort + creux), Bon moment, Attendre (apres une flambee). En tri par defaut, les
        # Feux verts d'abord et les « Attendre » a la fin (l'ordre est garde dans chaque groupe). Chaque signal va au journal
        # en direct, verifie 60 jours plus tard.
        if comps_permis(self):
            try:
                import cartes_match
                import moment_yg
                for x in lst:
                    if not x.get("joueur"):
                        x["joueur"] = cartes_match.joueur_du_titre(x.get("titre") or "") or None
                    moment_yg.annoter(x)
                    # 15 nov 2026 (Mathieu : « un nouveau produit est gonfle ; au fil du temps il rejoint le prix des anciens ») :
                    # une carte d'un produit sorti il y a moins de 60 jours : pas de Feu vert, « attendre la fin de la vague »
                    vg = moment_yg.vague_de(x.get("titre"))
                    if vg:
                        x["vague"] = vg
                        if x.get("moment"):
                            x["moment"]["verdict"] = {"niveau": 0, "cle": "sortie"}
                if tri == "rabais":
                    def _rang_m(x):
                        v = (x.get("moment") or {}).get("verdict") or {}
                        if x.get("vague"):
                            return 3
                        return {3: 0, 2: 1}.get(v.get("niveau"), 3 if v.get("cle") in ("flambee", "sortie", "retombee") else 2)
                    lst = sorted(lst, key=_rang_m)
                moment_yg.journal_noter(lst)
            except Exception as e:
                print("Moment YG : " + repr(e)[:160], flush=True)
        n = len(lst)
        pro = forfaits.est_pro()
        if not pro:
            lst = lst[:forfaits.LIMITES["deals"]]
        import deals as _d
        # 27 oct 2026 (Mathieu : « les users doivent TOUJOURS voir quelque chose, sinon ils vont decrocher ») :
        #   - pas de deal en ce moment : la derniere bonne liste (secours), encore fraiche (6 h) et revalidee ;
        #   - « a surveiller » : 15 a 30 % sous la valeur (meme valeur sure), jamais affiche comme un deal.
        dd = _d.lire_vite()
        secours = False
        if not tout and (dd.get("secours") or {}).get("deals"):
            lim6 = (datetime.now(timezone.utc) - timedelta(hours=6)).isoformat()
            ret = dd.get("retires") or {}            # 27 oct 2026 (revue) : ni vendu / retire, ni encan fini
            sec = [dict(x, source="marche") for x in dd["secours"]["deals"] if str(x.get("vu_le") or "") >= lim6 and _d.valide(x)
                   and str(x.get("item_id")) not in ret and _d.encore_ouvert(x)]
            for x in sec:
                x["gain"] = round(_net_rev(x.get("valeur") or 0) - _paye(x.get("total") or 0, x), 2)
                x["rabais"] = round(100 * (1 - (x.get("ratio") or 1)))
            sec = [x for x in self._deals_filtrer(sec, f) if x.get("encan") or x["gain"] > 1]
            if sec:
                lst, n, secours = sec, len(sec), True
                if not pro:
                    lst = lst[:forfaits.LIMITES["deals"]]
        pres = []
        ret_p = dd.get("retires") or {}
        for x in dd.get("pres") or []:
            if str(x.get("item_id")) in _d._bannis() or str(x.get("item_id")) in ret_p or not _d.encore_ouvert(x) or not _d.encan_admis(x):
                continue
            x = _dl.a_jour(x)
            y = dict(x, source="marche", gain=round(_net_rev(x.get("valeur") or 0) - _paye(x.get("total") or 0, x), 2),
                     rabais=round(100 * (1 - (x.get("ratio") or 1))))
            pres.append(y)
        pres = self._appliquer_profil([x for x in self._deals_filtrer(pres, f) if not f.get("sports") or (x.get("sport") or "hockey") in f["sports"]], prof)[:24 if pro else 6]
        # 29 oct 2026 (Mathieu : « je ne vois toujours pas les cartes non rookie ») : les encans de veterans et de legendes
        # des vendeurs suivis (Savage, Remi, Slab Sharks...), meme sans valeur verifiee ; jamais montres comme un deal
        ids_d = {str(x.get("item_id")) for x in lst}
        lim_s = (datetime.now(timezone.utc) - timedelta(hours=6)).isoformat()
        suivis, chez_s = [], self._chez_ramassage()
        fin_calcul, plus_tard = time.time() + self.VAL_BUDGET_S, []
        for x in dd.get("suivis") or []:
            if str(x.get("item_id")) in ids_d or str(x.get("item_id")) in ret_p or str(x.get("item_id")) in _d._bannis() \
                    or not _d.encore_ouvert(x) or not _d.encan_admis(x) or str(x.get("vu_le") or "") < lim_s:
                continue
            if not x.get("valeur"):
                vc = self._valeur_en_cache(x, calculer=time.time() < fin_calcul)
                e_ = self._VAL_CACHE.get(str(x.get("item_id")))
                if not e_ or time.time() - e_[0] >= self.VAL_CACHE_S:      # absente ou perimee : en fond
                    plus_tard.append(x)
                if vc:
                    x = dict(x, valeur=vc[0], n=vc[1], mise_max=round(_dl.prix_max(vc[0], taxe=_dl.taxe_de(x, valeur=vc[0])) - _dl.port_eff(x.get("port")), 2))
            y = self._ramasser(dict(_dl.a_jour(x), source="marche", recrue=bool(x.get("recrue"))), chez_s)
            # 5 nov 2026 (Mathieu : « il doit toujours y avoir une analyse si elle est dans les deals ») : un encan sans valeur
            # (ses ventes se calculent en fond) n'est pas montre ; il arrive dans les deals des que sa valeur est connue
            if not y.get("valeur"):
                continue
            if y.get("valeur"):
                y["gain"] = round(_net_rev(y["valeur"]) - _paye(y.get("total") or 0, y), 2)
                y["taxe_achat"] = _dl.taxe_de(y)
                y["rabais"] = round(100 * (1 - (y.get("total") or 0) / y["valeur"]))
                # 31 oct 2026 (Mathieu : « se faire retirer du dashboard si ce n'est plus un deal ») : valeur connue et mise
                # au-dessus de 70 % de celle-ci -> pas un deal : hors de l'ecran Deals (la watchlist, elle, le montre en rouge)
                if (y.get("total") or 0) > _dl.prix_max(y["valeur"], taxe=_dl.taxe_de(y, valeur=y["valeur"])):
                    continue
            suivis.append(y)
        self._valeurs_en_fond(plus_tard)
        # 31 oct 2026 (Mathieu : « assure-toi que le filtre fonctionne lorsqu'applique ») : TOUS les filtres s'appliquent aussi
        # aux encans des gros vendeurs : rabais minimum (un encan sans valeur verifiee n'a pas de rabais -> cache), une mise
        # au moins, prix fixe seulement (-> aucun encan)
        f_s = {k: v for k, v in f.items() if k in ("joueurs", "sortes", "prix_min", "prix_max", "rabais_min", "avec_mise", "gain_min", "_fp", "_ff")}
        if _float(f.get("rabais_min")) or _float(f.get("gain_min")):
            suivis = [x for x in suivis if x.get("valeur")]
        if f.get("type") == "fixe":
            suivis = []
        suivis = [x for x in self._deals_filtrer(suivis, f_s) if not f.get("sports") or (x.get("sport") or "hockey") in f["sports"]]
        suivis = self._avec_chances(suivis, cacher=not adm_, compte=n_caches)
        ram_s = self._chez_ramassage() or None
        suivis.sort(key=lambda x: (0 if (x.get("sport") or "hockey") == "hockey" else 1, _dl.rang_ordre(x.get("vendeur"), ram_s), str(x.get("fin"))))
        suivis = self._appliquer_profil(suivis, prof)
        suivis = self._objectif_deals(suivis, f)
        suivis = suivis[:_dl._env_int("LR_SUIVIS_ECRAN", 300) if pro else 6]
        # 30 oct 2026 (Mathieu : « l'etiquette du deal : le nom du joueur en haut, son % sous la mediane des dernieres ventes
        # et le prix actuel, comme ces slabs ») : le joueur et la carte, separes, pour l'etiquette
        for x in [*lst[:240], *suivis, *pres]:
            if "joueur_n" not in x:
                # 2 nov 2026 (« COSMIC » au lieu de LeBron James) : le joueur connu du deal d'abord, s'il est dans le titre
                jd = str(x.get("joueur") or "").strip()
                x["joueur_n"], x["carte_n"] = self._etiquette_deal(x.get("titre") or "", jd if jd and cartes_match.norm(jd) in cartes_match.norm(x.get("titre") or "") else None)
        # 12 nov 2026 (Mathieu : « payer 50 % d'une carte d'un joueur en pente descendante, ce n'est pas un deal si on veut la
        # vendre dans 3 mois ; il faut des joueurs stables ou qui montent, ou des bons joueurs en slump ») : ADMIN, le Score
        # SlabIQ du joueur et son sens sur chaque deal ; un joueur qui descend (pas un bon joueur en creux) passe apres
        try:                                     # 14 nov 2026 : le score SlabIQ de la carte, en coin (le meme slab partout)
            import score_slab
            score_slab.annoter_lot([x for x in [*lst[:240], *suivis, *pres] if x.get("score") is None])
        except Exception as e:
            print("Score (deals) : " + repr(e), flush=True)
        # 16 nov 2026 (Mathieu : « l'Eichel est toujours la, et ce genre de carte ne devrait pas se retrouver dans le Radar » :
        # des cartes de base a 7-19 $, valeur « Estimé », SlabIQ 11-30, profit de +21 a +75 $) : un deal du Radar = une carte
        # RECHERCHEE (SlabIQ >= 35 : la liquidite d'abord) dont la valeur vient des ventes de la MEME carte (pas une estimation),
        # et que ses ventes connues (meme vieilles) ne contredisent pas (valeur 2,5 fois leur mediane)
        try:
            lst, pres = self._deals_qualite(lst), self._deals_qualite(pres)
        except Exception as e:
            print("Deals (qualite) : " + repr(e)[:120], flush=True)
        ent_.append(("qualite (SlabIQ, vraies ventes)", len(lst)))
        if adm_ and time.time() - Api._ENT_LE[0] > 300:
            Api._ENT_LE[0] = time.time()
            fl_ = {k: v for k, v in (f or {}).items() if v and not str(k).startswith("_")}
            print("Radar (entonnoir) : " + " > ".join(f"{k} {v}" for k, v in ent_) + f" · presque {len(pres)} · filtres {json.dumps(fl_, ensure_ascii=False)[:200]}", flush=True)
        if adm_:
            # 15 nov 2026 (Mathieu : « meme si c'est un deal et que je fais beaucoup de profit, le profit va des fois vers le bas
            # parce que le joueur est mauvais ; SlabIQ doit m'aider a choisir ») : le Score SlabIQ de chaque deal porte le
            # moment de la Young Guns du joueur (points mesures chaque semaine ; la carte seule reste dans score_carte)
            try:
                import moment_yg
                for x in [*lst[:240], *suivis, *pres]:
                    if "moment" not in x and x.get("joueur"):
                        moment_yg.annoter(x)
                    if "vague" not in x:
                        vg = moment_yg.vague_de(x.get("titre"))
                        if vg:
                            x["vague"] = vg
                    p_ = (x["vague"]["points"] if x.get("vague") else (x.get("moment") or {}).get("points")) or 0
                    if p_ and x.get("score") is not None and "score_carte" not in x:
                        x["score_carte"] = x["score"]
                        x["score"] = int(max(0, min(100, x["score"] + p_)))
            except Exception as e:
                print("Moment YG (score) : " + repr(e)[:160], flush=True)
            try:
                self._iq_deals([*lst[:240], *suivis, *pres])
                lst = [x for x in lst if not (x.get("iq") or {}).get("risque")] + [x for x in lst if (x.get("iq") or {}).get("risque")]
                suivis = [x for x in suivis if not (x.get("iq") or {}).get("risque")] + [x for x in suivis if (x.get("iq") or {}).get("risque")]
            except Exception as e:
                print("SlabIQ (deals) : " + repr(e), flush=True)
        # 31 oct 2026 (Mathieu : « les deals n'apparaissent pas au fur et a mesure, ca reste a 35 ») : un encan d'un gros vendeur
        # qui vient de recevoir sa valeur et qui est a 70 % ou moins de celle-ci est un deal : il compte dans le nombre
        n_su = sum(1 for x in suivis if x.get("valeur") and (x.get("total") or 0) <= _dl.prix_max(x["valeur"], taxe=_dl.taxe_de(x, valeur=x["valeur"])))
        return self._pastilles_radar({"ok": True, "deals": lst[:240], "a_grader": self._a_grader_de([*lst[:240], *suivis, *pres]), "a_grader_type": self._a_grader_type_de([*lst[:240], *suivis, *pres]), "n": n + n_su, "n_encans_valorises": n_su, "pro": pro, "limite": None if pro else forfaits.LIMITES["deals"],
                "suivis": suivis,
                "pres": pres, "secours": secours, "secours_le": (dd.get("secours") or {}).get("le") if secours else None,
                "sports": par_sport, "pays_dispo": par_pays, "maj": dd.get("maj"), "ebay": ebay_compte.statut().get("cles_ok"),
                "diag": _d.diagnostic(dd), "total": len(tout), "bassin": dd.get("bassin"), "nb_flux": len(_d.flux_liste()),
                "watch": self._watch_ids(), "caches_chance": n_caches[0] if adm_ else None})

    def aubaines_manquees(self):
        """25 nov 2026 (Mathieu : « on ne devrait jamais manquer ce genre de deal-la ») : ADMIN. Dans nos ventes, les cartes
        vendues au prix max du chasseur ou moins : montrees avant la fin ou non, et pourquoi (manquees.py). Aucun credit."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l’admin"}
        import manquees
        return {"ok": True, **manquees.resume(), "valeur_min": manquees.VALEUR_MIN, "tard_h": manquees.TARD_H}

    def vendeurs_rapport(self):
        """12 nov 2026 (Mathieu : « un rapport des vendeurs avec lesquels les ventes finissent le plus sous la mediane des last
        sold ») : ADMIN. Chaque vendeur dont on connait des encans finis (45 derniers jours) : prix final / valeur, cout avec le
        port (0 chez un vendeur ou l'on ramasse), part sous la valeur, part sous notre mise max. Du meilleur pour nous au pire."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l’admin"}
        import chances
        import deals as _dl
        ram = self._chez_ramassage() or set(_dl.RAMASSAGE_DEFAUT)
        p = chances.perf_vendeurs(ram)
        suivis = {v.lower() for v in _dl.vendeurs_suivis()}
        l = [{"vendeur": v, **x, "suivi": v in suivis, "prioritaire": v in _dl.VENDEURS_PRIORITE, "volume": v in _dl.vendeurs_dernier()}
             for v, x in (p.get("vendeurs") or {}).items()]
        l.sort(key=lambda x: (x["n"] < _dl.PERF_N_MIN, x["score"]))
        a = chances._lire()
        return {"ok": True, "vendeurs": l, "moyenne": p.get("moyenne"), "encans": p.get("encans"), "n_min": _dl.PERF_N_MIN,
                "aubaine": chances.AUBAINE, "moitie": chances.MOITIE,
                "archives": len(a.get("encans") or {}), "le": a.get("le"), "ramassage": sorted(ram),
                "ordre_priorite": _dl.ordre_priorite(ram)}

    RAISONS_SUIVI = {
        "prix_fixe": "C’est un prix fixe (chez les vendeurs suivis, le chasseur garde leurs encans).",
        "joueur_inconnu": "Le joueur n’est pas reconnu dans le titre, ou la carte est exclue (lot, reproduction…).",
        "ordinaire": "Carte jugée ordinaire (ni hit, ni numérotée, ni gradée, ni recrue).",
        "abimee": "Carte abîmée selon le titre, ou vendeur à risque.",
        "pas_hockey": "Pas reconnue comme une carte de hockey.",
        "fin": "Hors de la fenêtre d’encan (fin trop loin, déjà finie, ou pas de mise chez un vendeur non prioritaire).",
        "base": "Carte de base à petit prix : pas montrée."}

    def deal_pourquoi(self, lien, chercher=False):
        """12 nov 2026 (Mathieu : une Hasek Premier Focus Auto Gold /15 de Savage, 92 $, 16 mises : « pas dans notre radar, elle
        devrait etre la ») : ADMIN, une annonce eBay -> ce que le chasseur en fait, etape par etape, et pourquoi elle n'est pas a
        l'ecran. chercher = aller chercher ses ventes (1 recherche SoldComps) si aucune n'est en cache."""
        if not self._est_admin():
            return {"ok": False, "erreur": "Réservé à l’admin"}
        import deals as _dl
        import vendues
        lien = str(lien or "").strip()
        m = re.search(r"(?:/itm/(?:[^/?#]*/)?|^|\D)(\d{9,15})(?:\D|$)", lien)
        if not m and re.match(r"https://(ebay\.us|(www\.)?ebay\.(ca|com))/", lien):
            try:                                   # le lien court de l'app eBay (ebay.us/m/...) : on suit la redirection (verifiee)
                import reseau_sur
                m = re.search(r"/itm/(?:[^/?#]*/)?(\d{9,15})", reseau_sur.suivre(lien, hotes=("ebay.us", "ebay.ca", "ebay.com")))
            except Exception:
                m = None
        if not m:
            return {"ok": False, "erreur": "Colle le lien eBay de l'annonce (ou son numéro)"}
        iid = m.group(1)
        try:
            a = ebay_compte.article(iid, fond=False, frais=True)
        except (RuntimeError, OSError) as e:
            return {"ok": False, "erreur": "eBay : " + str(e)[:160]}
        x = {"item_id": iid, "titre": a.get("titre"), "encan": bool(a.get("encan")), "fin": a.get("fin"), "mises": a.get("mises"),
             "vendeur": a.get("vendeur"), "vendeur_score": a.get("vendeur_score"), "prix_cad": a.get("prix_cad"), "port_cad": a.get("port_cad"),
             "url": a.get("url"), "photo": a.get("photo"), "lieu": a.get("lieu")}
        E = []

        def etape(ok, t):
            E.append({"ok": ok, "t": t})
        maint = datetime.now(timezone.utc)
        v_ = str(x["vendeur"] or "").lower()
        suivi = v_ in {s.lower() for s in _dl.vendeurs_suivis()}
        etape(suivi, ("Vendeur suivi" + (" (prioritaire)" if v_ in _dl.VENDEURS_PRIORITE else "")) if suivi
              else "Vendeur pas dans la liste des vendeurs suivis : seul le balayage general peut la trouver")
        dd = _dl.lire_vite()
        ou = [k for k in ("deals", "suivis", "pres", "secours") if any(str(y.get("item_id")) == iid for y in
                                                                     ((dd.get(k) or {}).get("deals") if k == "secours" else dd.get(k)) or [])]
        etape(bool(ou), ("Vue par le chasseur : " + ", ".join(ou)) if ou else "Pas (encore) vue par le dernier tour du chasseur")
        if iid in (dd.get("retires") or {}):
            etape(False, "Retirée par le chasseur (vendue, finie ou plus un deal) : " + str((dd.get("retires") or {}).get(iid))[:120])
        if iid in _dl._bannis():
            etape(False, "Signalée « pas un deal » : bannie")
        try:
            with _verrou:
                c = self._db()
                try:
                    c.execute("CREATE TABLE IF NOT EXISTS deals_masques (item_id TEXT PRIMARY KEY)")
                    if c.execute("SELECT 1 FROM deals_masques WHERE item_id=?", (iid,)).fetchone():
                        etape(False, "Masquée par toi (bouton masquer)")
                finally:
                    c.close()
        except Exception:
            pass
        r_s = _dl._noter_suivi({}, x, None, maint)
        etape(r_s in ("ok", "ok_recrue"), "Gardée comme encan d'un vendeur suivi" if r_s in ("ok", "ok_recrue")
              else self.RAISONS_SUIVI.get(r_s, r_s))
        if x["encan"]:
            etape(_dl.encan_admis(x, maint), "Encan admis (fin et mises)" if _dl.encan_admis(x, maint) else "Encan pas admis : fin trop loin ou pas de mise")
        cib = cartes_match.cible_titre(x["titre"] or "")
        q = (cartes_match.requete_ebay(cib) or "").strip()
        ventes = vendues.en_cache(q) if q else None
        cherche = False
        if chercher and q:
            if ventes is None:
                r_v = vendues.rechercher(q, fond=False, usage="prio")
                ventes, cherche = r_v.get("ventes") or [], True
                if r_v.get("erreur"):
                    etape(False, "Recherche des ventes : " + str(r_v["erreur"]))
            # 12 nov 2026 : eBay ne garde que 90 jours ; nos archives et l'historique d'un an (CompSniper) pour les cartes rares
            if len(_dl.memes_ventes(cib, ventes or [])) < 2:
                plus = list(vendues.archives(cib, jours=_dl.JOURS_MAX_HITS) or [])
                try:
                    import historique
                    if historique.actif():
                        plus += list(historique.carte(cib) or [])
                except Exception:
                    pass
                if plus:
                    ventes = list(ventes or []) + plus
                    etape(True, f"Ventes de plus de 90 jours ajoutées (archives, historique d’un an) : {len(plus)}")
        etape(ventes is not None, (f"Ventes en mémoire pour « {q} » : {len(ventes)}" + (" (cherchées maintenant)" if cherche else ""))
              if ventes is not None else f"Aucune vente en mémoire pour « {q} » : la valeur attend une recherche (budget du jour)")
        va = _dl.valeur_ou_saison({"titre": x["titre"], "item_id": iid}, ventes or [], [], cib=cib) if ventes else None
        valeur = va[0] if va else None
        etape(bool(valeur), (f"Valeur : {valeur:.0f} $ ({va[2]} ventes)" if valeur else
                             "Pas de valeur sûre : pas assez de ventes de CETTE carte (même série, même numérotation)"))
        mise = (x["prix_cad"] or 0)
        mm = round(_dl.prix_max(valeur, taxe=_dl.taxe_de(x, valeur=valeur)) - _dl.port_eff(x.get("port_cad")), 2) if valeur else None
        if mm is not None:
            etape(mise <= mm + 0.5, f"Mise actuelle {mise:.0f} $ contre mise max {mm:.0f} $" + ("" if mise <= mm + 0.5 else " : déjà trop haute, plus un deal"))
        try:
            import chances
            ch = chances.chance({**x, "valeur": valeur, "recrue": bool(_dl.est_recrue(x["titre"]))}) if valeur else None
            if ch and chances.a_cacher({**x, "valeur": valeur}, ch):
                etape(False, f"Ce genre d'encan finit presque toujours au-dessus de la mise max ({round(100 * ch[0])} % sous) : caché")
        except Exception:
            pass
        bloque = next((e["t"] for e in E[2:] if not e["ok"]), None)
        return {"ok": True, "item_id": iid, "titre": x["titre"], "vendeur": x["vendeur"], "mise": mise, "valeur": valeur, "mise_max": mm,
                "q": q, "etapes": E, "verdict": bloque or ("Elle devrait être dans le Radar au prochain tour" if valeur else "Elle attend sa valeur"),
                "peut_chercher": not valeur and bool(q) and not chercher}

    IQ_BAISSE_PTS = 8.0          # l'Indice qui perd 8 points en ~4 semaines : une pente descendante
    IQ_PREV_RANG = 0.15          # une prevision du modele parmi ses 15 % les plus sures
    IQ_PREV_CONF = 0.55

    @staticmethod
    def _iq_un(nom, I=None):
        """Le Score SlabIQ d'un joueur et son sens : {s, sens (hausse|stable|baisse|creux), risque, pq}. None si inconnu."""
        import indice_joueurs
        v = (I or {}).get(nom) or indice_joueurs.indice(nom)
        if not v or v.get("indice") is None:
            return None
        past = set(v.get("pastilles") or [])
        try:
            import slabiq_test
            pv = slabiq_test.prevision(nom)
        except Exception:
            pv = None
        sur = bool(pv and pv.get("rang") is not None and pv["rang"] <= Api.IQ_PREV_RANG and pv["confiance"] >= Api.IQ_PREV_CONF)
        try:
            import quoi_de_neuf
            a = quoi_de_neuf.avant(nom, (datetime.now() - timedelta(days=28)).strftime("%Y-%m-%d"))
            d = round(v["indice"] - a[0], 1) if a and a[0] is not None else None
        except Exception:
            d = None
        bon_creux = "occasion" in past or ("en_creux" in past and "legende" in past)
        ex = v.get("echange") or {}
        ech = {"de": ex.get("de_nom"), "vers": ex.get("vers_nom")} if ex else None
        if "echange_baisse" in past:                   # 14 nov 2026 (Knies, Toronto -> Columbus)
            sens, pq = "baisse", "echange_baisse"
        elif "en_creux" in past or "occasion" in past:
            sens, pq = ("creux", "creux_bon") if bon_creux else ("baisse", "creux")
        elif sur and pv["sens"] == "baisse" or (d is not None and d <= -Api.IQ_BAISSE_PTS) or "mauvaise" in past:
            sens = "baisse"
            pq = ("prev_baisse" if sur and pv["sens"] == "baisse" else
                  "indice_baisse" if d is not None and d <= -Api.IQ_BAISSE_PTS else "mauvaise")
        elif "echange_hausse" in past:
            sens, pq = "hausse", "echange_hausse"
        elif sur and pv["sens"] == "hausse" or past & {"en_feu", "en_hausse", "rebond", "honneur"} or (d is not None and d >= Api.IQ_BAISSE_PTS):
            sens = "hausse"
            pq = ("prev_hausse" if sur and pv["sens"] == "hausse" else
                  "feu" if "en_feu" in past else "rebond" if "rebond" in past else "honneur" if "honneur" in past else "hausse")
        elif "echange" in past:
            sens, pq = "stable", "echange"
        else:
            sens, pq = "stable", "stable"
        # 15 nov 2026 (Mathieu : « on ne doit pas creer un autre SlabIQ, c'est juste SlabIQ qui fait tout » ; « la Young Guns
        # est la carte mere ») : le MOMENT lu sur la Young Guns du joueur (18 mois de ventes, regles remesurees chaque semaine)
        # passe devant pour le timing : au creux -> « creux », apres une flambee -> « flambee » (attendre). Ventes = admin.
        # 15 nov 2026 (« le score SlabIQ tient-il compte de l'etude Young Guns ? c'est vraiment important ») : le NOMBRE aussi :
        # les points du moment (ou va sa YG dans 2 mois dans cette situation, mesure chaque semaine) s'ajoutent au score
        yg, pts = None, 0
        if comps_permis():
            try:
                import moment_yg
                m = moment_yg.etat(nom)
                if m and m["etat"] != "inconnu":
                    pts, der = moment_yg.points_de(nom)
                    yg = {"etat": m["etat"], "raisons": m["raisons"][:2], "points": pts, "derive_pct": der}
                    if m["etat"] in ("creux", "creux_fort", "flambee", "sortie", "retombee"):
                        sens, pq = {"flambee": ("flambee", "yg_flambee"), "sortie": ("sortie", "yg_sortie"),
                                    "retombee": ("flambee", "yg_retombee")}.get(m["etat"], ("creux", "yg_creux"))
            except Exception:
                yg, pts = None, 0
        return {"s": int(max(0, min(100, round(v["indice"] + pts)))), "sens": sens, "risque": sens in ("baisse", "flambee", "sortie"), "pq": pq, **({"ech": ech} if ech else {}),
                **({"yg": yg} if yg else {}),
                **({"prev": pv} if pv else {}), **({"ecart_28j": d} if d is not None else {})}

    def _iq_deals(self, items):
        """Sur place : x["iq"] pour chaque deal dont le joueur est connu de l'Indice (un calcul par joueur)."""
        import indice_joueurs
        I = indice_joueurs.lire().get("indice") or {}
        memo = {}
        for x in items:
            nom = str(x.get("joueur") or x.get("joueur_n") or "").strip()
            if not nom:
                continue
            if nom not in memo:
                k = indice_joueurs._norm(nom)
                vrai = nom if nom in I else next((n for n in I if indice_joueurs._norm(n) == k), nom)
                memo[nom] = self._iq_un(vrai, I)
            if memo[nom]:
                x["iq"] = memo[nom]

    @staticmethod
    def _avec_chances(lst, cacher=True, compte=None):
        """5 nov 2026 (Mathieu : « je perds mon temps a miser sur des cartes qui montent en fou ; subtilement ») : un encan
        dont le genre finit presque toujours au-dessus de la mise max n'est pas montre ; les autres gardent leur chance
        (une ligne dans la fiche). Rien ne change tant qu'on n'a pas assez d'encans finis (chances.py)."""
        try:
            import chances
        except Exception:
            return lst
        import deals as _dl
        out = []
        for x in lst:
            if x.get("encan") and x.get("mise_max") is not None:
                c = chances.chance(x)
                # 11 nov 2026 (Mathieu : « demain c'est la fin de Savage, Remi et CF31 vendredi et y'a rien ») : leurs encans
                # finissent presque tous au-dessus de la mise max, alors tout leur groupe etait cache. Les gros vendeurs
                # suivis ne sont JAMAIS caches : la fiche dit leur chance, l'utilisateur decide.
                # 11 nov 2026 : cache seulement sur le GENRE precis de l'encan (jamais tout un groupe de vendeurs d'un coup)
                if c and c[2] == "genre" and chances.a_cacher(x, c) and not _dl.rang_vendeur(x.get("vendeur")) < len(_dl.VENDEURS_PRIORITE):
                    if compte is not None:
                        compte[0] += 1
                    if cacher:
                        continue
                if c:
                    x = dict(x, chance={"p": c[0], "n": c[1], "niveau": c[2]})
            out.append(x)
        return out

    DESIR_COLLECTION = 45            # en mode collection : la carte doit etre au moins « recherchee » (score 45/100)
    REVENTE_VENTES_MIN = 4           # en mode revente : au moins 4 ventes reelles de la meme carte (elle se vend souvent)

    def _objectif_deals(self, lst, f):
        """31 oct 2026 (Mathieu : « la difference entre un inventaire a vendre rapidement et un inventaire de collection ») :
        revente = ce qui se revend vite (assez de ventes de la meme carte), le plus gros profit d'abord ;
        collection = ce qui est rare et recherche (score de desirabilite), le plus desirable d'abord. Sans objectif : tout,
        avec le score affiche."""
        import desirabilite
        obj = (f or {}).get("objectif") or ""
        out = []
        for x in lst:
            # le nombre de ventes de la meme carte qui ont servi a sa valeur (le chasseur les a deja comptees : rien a relire)
            nv = x.get("n") or len(x.get("vendues") or [])
            d = desirabilite.score(x.get("titre") or "", valeur=x.get("valeur"), ventes=nv if x.get("valeur") else None)
            y = dict(x, desir=d["score"], desir_raisons=d["raisons"])
            if obj == "collection" and d["score"] < self.DESIR_COLLECTION:
                continue
            if obj == "revente" and x.get("valeur") and (x.get("n") or 0) < self.REVENTE_VENTES_MIN:
                continue
            out.append(y)
        tri = (f or {}).get("tri") or "rabais"
        if obj == "collection" and tri == "rabais":
            out.sort(key=lambda x: -x["desir"])
        elif obj == "revente" and tri == "rabais":
            out.sort(key=lambda x: -(x.get("gain") or 0))
        return out

    def inventaire_tableaux(self):
        """31 oct 2026 : deux tableaux, deux facons de penser.
        A vendre : combien, ce que ca vaut, le temps reel pour vendre (tes ventes des 6 derniers mois), ce qui dort (60 j+).
        Collection : la valeur et son evolution (3, 6, 12 mois quand l'historique les couvre), son Score SlabIQ moyen et ses
        meilleures cartes, les plus fortes hausses (suivi de valeur)."""
        maint = datetime.now()
        with _verrou:
            c = self._db()
            try:
                dispo = _dicts(c.execute("SELECT * FROM cartes WHERE statut IN ('En stock','Listée')"))
                vendues = _dicts(c.execute("SELECT COALESCE(date_achat, cree_le) AS cree_le, vendu_le FROM cartes WHERE statut='Vendue' AND vendu_le >= ?",
                                           ((maint - timedelta(days=183)).strftime("%Y-%m-%d"),)))
                try:
                    hist = _dicts(c.execute("SELECT jour, valeur FROM valeur_historique ORDER BY jour"))
                except Exception:
                    hist = []
                try:
                    suivis = _dicts(c.execute("SELECT carte_id, reference, derniere FROM suivi_valeur WHERE actif=1 AND reference > 0 AND derniere > 0"))
                except Exception:
                    suivis = []
            finally:
                c.close()
        coll = [x for x in dispo if (x.get("emplacement") or "") == "Collection"]
        av = [x for x in dispo if (x.get("emplacement") or "") not in ("Collection",)]
        jours = []
        for x in vendues:
            try:
                d = (datetime.fromisoformat(str(x["vendu_le"])[:19]) - datetime.fromisoformat(str(x["cree_le"])[:19])).days
                if d >= 0:
                    jours.append(d)
            except (TypeError, ValueError):
                continue
        lim = (maint - timedelta(days=60)).isoformat()
        dorment = sorted((x for x in av if x.get("cree_le") and str(x["cree_le"]) < lim), key=lambda x: str(x["cree_le"]))
        vente = {"n": len(av), "valeur": round(sum((x.get("prix_demande") or x.get("valeur") or 0) for x in av), 2),
                 "delai_median": round(statistics.median(jours)) if len(jours) >= 3 else None, "n_vendues": len(jours),
                 "dorment": len(dorment), "dorment_ids": [x["id"] for x in dorment[:1500]]}
        vente.update(popularite(av, maint))
        try:
            vente["analytics"] = ebay_compte.a_analytics()
        except Exception:
            vente["analytics"] = False
        var = {}
        if hist:
            der = hist[-1]
            for k, j in (("3m", 91), ("6m", 182), ("12m", 365)):
                ref = next((h for h in hist if h["jour"] >= (maint - timedelta(days=j)).strftime("%Y-%m-%d")), None)
                if ref and ref["valeur"] and (datetime.fromisoformat(der["jour"]) - datetime.fromisoformat(ref["jour"])).days >= j * 0.8:
                    var[k] = round(100 * (der["valeur"] / ref["valeur"] - 1), 1)
        # 20 nov 2026 (Mathieu : « la collection donne un chiffre ?! doit etre une lettre ») : la tuile de la collection prend le
        # Score SlabIQ, le meme que la pastille de chaque carte (avant : une « rarete » /100 d'un autre calcul, qui ne
        # correspondait pas aux lettres des cartes). L'app l'affiche en lettre.
        try:
            sc = self.inventaire_scores().get("scores") or {}
        except Exception:
            sc = {}
        scores = sorted(({"id": x["id"], "joueur": x.get("joueur") or x.get("titre"), "score": sc[str(x["id"])]}
                         for x in coll if sc.get(str(x["id"])) is not None), key=lambda s_: -s_["score"])
        par_id = {x["id"]: x for x in coll}
        hausses = sorted(({"id": s["carte_id"], "joueur": (par_id.get(s["carte_id"]) or {}).get("joueur"),
                           "pct": round(100 * (s["derniere"] / s["reference"] - 1))} for s in suivis if s["carte_id"] in par_id),
                         key=lambda h: -h["pct"])
        collection = {"n": len(coll), "valeur": round(sum((x.get("valeur") or 0) for x in coll), 2),
                      "cout": round(sum((x.get("cout") or 0) for x in coll), 2), "variation": var,
                      "iq": round(statistics.mean([s_["score"] for s_ in scores])) if scores else None,
                      "top": scores[:3], "hausses": [h for h in hausses if h["pct"] > 0][:3]}
        return {"ok": True, "vente": vente, "collection": collection}

    def _watch_ids(self):
        try:
            import watchlist
            return watchlist.ids(self)
        except Exception:
            return []

    def annonce_detail(self, item_id, titre=None, rapide=False, q=None):
        r = self._annonce_detail0(item_id, titre=titre, rapide=rapide, q=q)
        try:
            self._sync_watch(item_id, r, rapide)
        except Exception as e:
            print("Watchlist (fiche) : " + repr(e)[:160], flush=True)
        return r

    def _sync_watch(self, item_id, r, rapide):
        """27 nov 2026 (Mathieu, la Heiskanen Shutter Speed Auto /99 : la fiche disait mise max et profit « — » (une seule vente),
        la watchlist « mise max 7 $, profit +14 $ » ; « ca fait pas de sens sachant que j'ai coche le vendeur comme pick up
        local »). La fiche COMPLETE est la reference : quand elle a relu les ventes et ne trouve pas de valeur sure (une seule
        vente, ventes trop vieilles), la carte de la watchlist n'en a plus non plus (sa mise max par defaut part ; une mise
        ecrite a la main reste) ; le vendeur lu dans la fiche est garde (le ramassage en depend)."""
        if rapide or not isinstance(r, dict) or not r.get("ok") or not comps_permis(self):
            return
        import watchlist
        a = r.get("article") or {}
        lue = isinstance(r.get("ventes"), list) and not (r.get("ventes_lentes") or r.get("chargement") or r.get("ventes_attente"))
        watchlist.sync_fiche(self, item_id, vendeur=a.get("vendeur"), sans_valeur=lue and not r.get("valeur"))

    def _annonce_detail0(self, item_id, titre=None, rapide=False, q=None):
        """26 oct 2026 (Mathieu : « beaucoup trop long à charger ») : l'ecran demande d'abord la version rapide
        (annonce + memes cartes en vente, sans les ventes), puis la complete (+ ventes reelles) qui la remplace."""
        """24 oct 2026 (Mathieu : « comme Hall of Cardz, une fenetre dans l'app qui ouvre avec l'annonce eBay et les comps
        sous celle-ci avec leurs images ») : l'annonce (photos, prix, vendeur, fin) + les MEMES cartes en vente."""
        import cartes_match
        t0_ = time.time()
        a = None
        if titre and rapide:                     # 11 nov 2026 : un signal de la communaute (une fois par ouverture : la version rapide)
            try:
                import communaute
                communaute.noter_titre(titre, "annonce")
            except Exception:
                pass
        try:
            # 7 nov 2026 (Mathieu : « pourquoi les prix ne se mettent pas a jour quand je refresh ? ») : la fiche ouverte par
            # l'utilisateur relit l'annonce sur eBay (cache de 3 min au lieu d'une heure : la mise d'un encan bouge)
            a = ebay_compte.article(item_id, frais=True)
        except (RuntimeError, OSError) as e:
            a = {"item_id": str(item_id), "titre": titre or "", "photos": [], "erreur": str(e)}
        if rapide and a.get("prix_cad"):          # 13 nov 2026 : la watchlist prend le prix qu'on vient de lire sur eBay
            try:
                import watchlist
                a["watch_maj"] = watchlist.rafraichir(self, item_id, a)
            except Exception as e:
                print("Watchlist (fiche) : " + repr(e), flush=True)
        t = a.get("titre") or titre or ""
        titre_corr = None
        try:                                     # 13 nov 2026 : le code de la carte contredit le produit du titre
            t, titre_corr = cartes_match.corriger_produit(t)
        except Exception:
            pass
        if a.get("prix_cad") and a.get("port_cad") is None:     # 3 nov 2026 (revue) : port pas affiche -> estime, comme les deals
            import deals as _dlp
            a["port_cad"], a["port_estime"] = _dlp.PORT_INCONNU, True
        comps, med, n = [], None, 0
        if t:
            try:
                carte = cartes_match.est_carte(t)
                cib = cartes_match.cible_titre(t) if carte else None
                q = (cartes_match.requete_ebay(cib) if cib else None) or sante.requete(t)
                res = ebay_compte.rechercher(q, categorie=CATEGORIE_CARTES if carte else None, limite=100, fond=False)
                if carte:
                    _c, memes, _e = cartes_match.filtrer_carte(t, res, exclure_id=item_id)
                else:
                    memes = [x for x in res if str(x.get("item_id")) != str(item_id)]
                tot = lambda x: round((x.get("prix_cad") or 0) + (x.get("port_cad") or 0), 2)
                med, garde = cartes_match.mediane_robuste([tot(x) for x in memes])
                n = len(garde)
                comps = sorted(({"item_id": x["item_id"], "titre": x["titre"], "total": tot(x), "photo": x.get("photo"), "url": x.get("url"),
                                 "encan": x.get("encan"), "fin": x.get("fin")} for x in memes if x.get("prix_cad")),
                               key=lambda x: abs(x["total"] - (med or 0)))[:12]
            except (RuntimeError, OSError) as e:
                a.setdefault("erreur_comps", str(e))
        total = round((a.get("prix_cad") or 0) + (a.get("port_cad") or 0), 2) if a.get("prix_cad") else None
        # 2 nov 2026 (Mathieu : « le prix doit updater dans les 2 affichages ») : le prix lu en direct remplace celui du deal
        maj_deal = None
        if total and not a.get("erreur"):
            try:
                import deals as _dl0
                maj_deal = _dl0.maj_prix(item_id, total, a.get("port_cad"), a.get("mises"), a.get("fin"), achat_=_dl0.achat(a), encan=a.get("encan"))
            except Exception as e:
                print("Deals (prix fiche) : " + repr(e), flush=True)
        r = self.reglages_lire()
        fp, ff = (r["frais_ebay_pct"] or 0) / 100, r["frais_ebay_fixe"] or 0
        if isinstance(a, dict) and str(r.get("pays") or "CA").upper() == "US":
            a = dict(a, _pays="US")                    # 9 nov 2026 : un acheteur aux Etats-Unis (taxes et douanes de son pays)
        # 25 oct 2026 (Mathieu : « montre les last sold comps avec leurs photos aussi et le prix suggere »)
        try:
            if rapide:
                # 8 nov 2026 (« accelerer la vitesse a laquelle on voit les comps ») : les ventes deja connues tout de suite
                # (cache et archives, aucun appel) ; la recherche fraiche suit et les remplace
                vc = dict(vendues.memes_cache(t, q=q) if t else {"ventes": []}, attente=True)
            else:                                          # 26 oct 2026 : les ventes de CETTE carte (pas de toute la recherche)
                vc = vendues.memes_annonce(t, q=q, n=16) if t else {"ventes": []}
        except Exception:
            vc = {"ventes": []}
        mes_achats, mes_ids, deja_achetee = self._mes_achats_titre(t, item_id) if t else ([], set(), False)
        if vc.get("ventes"):                   # 9 nov 2026 : tes achats ne sont jamais des comps (« tout sauf notre deal »)
            vc["ventes"], n_mes = self._sans_mes_achats(vc["ventes"], mes_achats, mes_ids)
            if n_mes:
                vc["nb"] = max(0, (vc.get("nb") or 0) - n_mes)
                vc["mes_retirees"] = n_mes
        ventes = vc.get("ventes") or (self._mes_ventes_pareilles(t, item_id) if t else [])
        # 25 oct 2026 : la valeur = les ventes reelles (3 ou plus), sinon les annonces en vente
        # 26 oct 2026 (Mathieu : « encore pas un deal » : 6 annonces a 21 $, 1 vente a 3 $) : les annonces sont un PLAFOND ;
        # 1 ou 2 ventes : on les croit plus que les prix demandes ; aucune vente : pas de verdict deal / bon prix
        nb_v = vc.get("nb") or 0
        # 27 oct 2026 : pas (ou presque pas) de ventes de CETTE carte : celles de la meme carte par d'autres joueurs, en repere
        autres = None
        # 7 nov 2026 (la fiche qui « reste a charger ») : les ventes d'autres joueurs (une recherche de plus) seulement s'il
        # reste du temps : la fiche doit revenir en moins de 30 s
        if not rapide and t and nb_v < 2 and time.time() - t0_ < 12:
            try:
                autres = vendues.autres_joueurs(t)
            except Exception:
                autres = None
        # 27 oct 2026 (Mathieu : « pas de faux deals ni de faux prix ») : une valeur SEULEMENT si les ventes reelles de
        # CETTE carte sont sures (deals.valeur_sure) ; les annonces ne font que la plafonner. Sinon : aucun « vaut ».
        import deals as _deals
        # 30 oct 2026 (Mathieu : « les comps n'ont toujours pas update ») : on dit POURQUOI il n'y a pas de valeur (aucune
        # vente trouvee, ventes trop vieilles, trop differentes...) au lieu d'un « pas assez de ventes » pour tout
        # 26 nov 2026, 21 h 21 (Mathieu, les fiches Michkov Credentials /99 et Perreault Ice Premieres /25 : « explique-moi ou est le
        # profit » ; son « oui » aux 3 regles) : (3) une vente ne compte qu'une fois ; (2) quand la recherche de la carte n'a aucune
        # vente depuis 30 jours, nos autres ventes de la meme carte, plus recentes, s'y ajoutent (deals.avec_ventes_du_joueur)
        try:
            import cartes_match as _cmf
            _cibf = _cmf.cible_titre(t or "")
            _av = _deals.sans_doublons([x for x in (vc.get("ventes") or []) if x.get("prix")])
            _ap = _deals.avec_ventes_du_joueur({"titre": t, "item_id": item_id}, _cibf, _av) if t else _av
            if len(_ap) != len(vc.get("ventes") or []):
                _ap.sort(key=lambda x: str(x.get("le") or ""), reverse=True)
                vc = dict(vc, ventes=_ap, nb=len(_ap))
                ventes = _ap
                nb_v = len(_ap)
        except Exception as e_:
            print("Fiche (ventes du joueur) : " + repr(e_)[:120], flush=True)
        vs_ = _deals.valeur_sure([x for x in (vc.get("ventes") or []) if x.get("prix")], t or "") if nb_v >= 2 else (None, "pas assez de ventes")
        vm = vs_[0]
        # 7 nov 2026 (Mathieu : « utiliser l'API seulement pour les cartes sans comps de 3 mois ») : pas de valeur sure avec les
        # 90 jours d'eBay -> l'historique d'un an (CompSniper, budget du mois), une seule fois par carte (cache 14 jours)
        hist_ = []
        if not vm and not rapide and t and time.time() - t0_ < 18:
            try:
                import historique
                if historique.actif():
                    hist_ = historique.carte(t)
                    cib_h = cartes_match.cible_titre(t)
                    memes_h = [x for x in hist_ if x.get("prix") and not cartes_match.raisons_refus(cib_h, x.get("titre") or "")]
                    if memes_h:
                        vus_h = {str(x.get("url") or "") for x in ventes if x.get("url")}
                        tout_h = [x for x in (vc.get("ventes") or []) if x.get("prix")] + [x for x in memes_h if str(x.get("url") or "") not in vus_h]
                        vs_ = _deals.valeur_sure(tout_h, t)
                        vm = vs_[0]
                        ventes = sorted(tout_h, key=lambda x: str(x.get("le") or ""), reverse=True)[:16]
                        nb_v = len(tout_h)
            except Exception as e:
                print("Historique (fiche) : " + repr(e), flush=True)
        pourquoi = None if vm else (vc.get("erreur") or (vs_[1] if isinstance(vs_[1], str) else None))
        # 14 nov 2026 (Knies a Columbus) : le joueur vient de changer d'equipe ; la valeur le dit (ventes d'avant ramenees)
        ech_v = _deals.echange_carte(t) if t else None
        src_vm = "echange" if vm and isinstance(vs_[1], list) and any(isinstance(x, dict) and x.get("_ech") for x in vs_[1]) else "vendues"
        if vm and med and n >= 3:                 # 3 nov 2026 (revue) : le meme plafond que le chasseur (deals.valeur_annonce)
            vm = min(vm, round(med * 0.85, 2))
        # 26 nov 2026 (Mathieu, Josh Doan Violet Pixels /65 et Porter Martone Auto Patch /175 : « mets une regle pour ne plus
        # que ca arrive ») : la meme regle que le chasseur : le meme titre exact deja vendu dans les 60 jours plafonne la
        # valeur, et cette vente passe en tete des ventes montrees (deals.plafonner_meme_titre)
        if vm:
            pm_ = _deals.plafonner_meme_titre({"titre": t, "item_id": item_id}, (vm, src_vm, len(ventes or []), list(ventes or [])))
            if pm_ and pm_[0] < vm:
                moi_ = pm_[3][0]
                vm = pm_[0]
                ventes = [moi_] + [x for x in (ventes or []) if not (str(x.get("le") or "")[:10] == moi_["le"] and abs(float(x.get("prix") or 0) - moi_["prix"]) < 0.01)]
        valeur = vm
        juger = bool(vm)
        # 7 nov 2026 (Mathieu : « la Ron Francis : mettre les annees a cote pour la meme carte, montrer les cartes similaires
        # mais dire a l'utilisateur qu'il n'y a pas de comp ») : aucune vente sure de SA saison -> les saisons voisines
        saison_v = None
        if not vm and not rapide and t and not (vc.get("erreur_ebay") or vc.get("erreur")) and time.time() - t0_ < 22:
            try:
                saison_v = vendues.autres_saisons(t, extra=hist_)
            except Exception as e:
                print("Ventes (autres saisons) : " + repr(e), flush=True)
            if saison_v:
                valeur, juger = saison_v[0], True
                ventes = saison_v[3]
                pourquoi = None
        # 7 nov 2026 (« les no sales : analyser les cartes similaires et donner un prix approximatif ») : ensuite, les cartes
        # similaires du meme joueur (meme produit, autre numerotation / annee / parallele)
        if not vm and not saison_v and not rapide and t and not (vc.get("erreur_ebay") or vc.get("erreur")) and time.time() - t0_ < 22:
            try:
                saison_v = vendues.similaires(t, extra=hist_)
            except Exception as e:
                print("Ventes (similaires) : " + repr(e), flush=True)
            if saison_v:
                valeur, juger = saison_v[0], True
                ventes = saison_v[3]
                pourquoi = None
        # 13 nov 2026 (Mathieu : « une 2 couleurs vaut a peu pres 60 % d'une 4 couleurs ; on doit en tenir compte ») : une
        # patch : chaque vente est ramenee aux couleurs de CETTE patch (titre, sinon photo lue une fois), la valeur suit
        patch_info = None
        if valeur and juger and not rapide and ventes and time.time() - t0_ < 30:
            try:
                import patchs
                if patchs.est_patch(t):
                    ph0 = (a.get("photos") or [None])[0] or a.get("photo")
                    rp, n_cp, ventes_p = patchs.ajuster(t, ph0, ventes)
                    ventes = ventes_p
                    if n_cp:
                        patch_info = {"couleurs": n_cp, "ratio": rp,
                                      "lues": sum(1 for v in ventes_p if v.get("couleurs")), "ventes": len(ventes_p)}
                        if abs(rp - 1) >= 0.03:
                            # 7 dec 2026 (la Nazar The Cup /249, « 25 ?? ») : une patch pauvre ne descend pas sous la vente la moins
                            # chere de la meme carte (patchs.plancher) ; le « ratio » montre devient celui qui a vraiment servi
                            v0_ = valeur
                            valeur, pl_ = patchs.valeur_ajustee(valeur, rp, n_cp, ventes_p)
                            if pl_ and v0_:
                                patch_info.update(plancher=pl_, ratio=round(valeur / v0_, 3))
                            if saison_v:
                                saison_v = (valeur,) + tuple(saison_v[1:])
            except Exception as e:
                print("Patchs (fiche) : " + repr(e)[:200], flush=True)
        suggere = None
        if saison_v:
            suggere = {"vente": valeur, "achat_max": round(max(0.0, _deals.prix_max(valeur, taxe=_deals.taxe_de(a, valeur=valeur))), 2), "source": saison_v[1]}
        elif valeur and (vm or n >= 3):
            pv = sorted((x.get("prix_patch") or x["prix"]) for x in ventes if x.get("prix")) if vm else sorted(x["total"] for x in comps)
            vente = pv[max(0, int(len(pv) * 0.6) - 1)] if len(pv) >= 3 else valeur     # vendues : un peu au-dessus du milieu
            suggere = {"vente": round(vente if vm else min(vente, valeur), 2),
                       # 2 nov 2026 (« pourquoi le max bid change ? ») : la meme regle que les deals et la watchlist (70 %)
                       "achat_max": round(max(0.0, _deals.prix_max(valeur, taxe=_deals.taxe_de(a, valeur=valeur))), 2), "source": "vendues" if vm else "annonces"}
        # 26 oct 2026 (Mathieu : « les deals sont pas bons avec les last sold ») : la fenetre a les ventes de CETTE carte ;
        # si elles disent que ce n'est pas un deal, l'annonce sort des deals de tout le monde (et sa valeur est corrigee)
        # 3 nov 2026 : ventes PAS LUES (SoldComps en panne, budget du jour) : on ne corrige rien (avant : le deal etait retire
        # pour tout le monde a la moindre panne) ; et la fiche reprend la valeur que le chasseur avait trouvee avec les ventes
        panne = bool(vc.get("erreur_ebay") or vc.get("erreur"))        # eBay pas lu (meme avec une vente SlabCoach)
        chasseur = None
        if panne and not juger:
            try:
                import deals as _dl1
                x_ = next((g for g in (_dl1.lire().get("deals") or []) if str(g.get("item_id")) == str(item_id) and g.get("valeur")), None)
                if x_:
                    chasseur = {"valeur": x_["valeur"], "le": x_.get("vu_le")}
                    valeur, juger = x_["valeur"], True
                    suggere = {"vente": valeur, "achat_max": round(max(0.0, _deals.prix_max(valeur, taxe=_deals.taxe_de(a, valeur=valeur))), 2), "source": "chasseur"}
            except Exception as e:
                print("Deals (valeur du chasseur) : " + repr(e), flush=True)
        corr = None
        if not rapide and total and not panne:
            try:
                import deals as _dl
                gain_v = round(_net_rev(valeur) - _paye(total, a), 2) if valeur and juger else None
                src_v = "vendues" if vm else saison_v[1] if saison_v else "annonces"
                corr = _dl.corriger(item_id, valeur if juger else None, gain_v, total, source=src_v)
            except Exception:
                pass
        if valeur and juger:                     # 5 nov 2026 : la valeur trouvee ici sert aussi a la watchlist (sa mise max)
            try:
                import watchlist as _wl
                # 6 nov 2026 (« les mises sont hautes vis-a-vis la mediane des last sold ») : des ventes relues a l'instant
                # remplacent l'ancienne valeur ; celle du chasseur (ventes pas relues) ne remplit qu'une valeur manquante
                _wl.valeur_trouvee(self, item_id, valeur, remplacer=bool(vm) and not panne)
            except Exception as e:
                print("Watchlist (valeur de la fiche) : " + repr(e), flush=True)
        # 7 nov 2026 (Mathieu : « pourquoi il prend en consideration le shipping ? c'est CF31 ») : chez un vendeur ou tu
        # ramasses (Reglages des deals), la fiche compte comme la tuile : sans le port (prix, rabais, profit, mise max).
        # Le deal partage (corriger, maj_prix) garde le vrai port : les autres comptes ne ramassent pas.
        ram = bool(a.get("vendeur")) and str(a.get("vendeur")).lower() in self._chez_ramassage()
        if ram and total:
            port_r = float(a.get("port_cad") or 0)
            a = dict(a, port_cad=0.0, port_estime=False, ramassage=True, port_reel=port_r)
            total = round(max(0.0, total - port_r), 2)
        if not ebay_prix_actif():                # interrupteur : l'annonce seule, sans valeur ni rabais
            # 10 nov 2026 : la fiche publique montre ce qu'il paiera vraiment (taxes, importation) : la facture, pas un jugement
            pays_ = self.reglages_lire().get("pays") or "CA"
            return {"ok": True, "article": {**a, "total": total}, "comps": [], "n": 0, "coupe": True,
                    "taxe_achat": _deals.taxe_de({**a, "_pays": pays_}, total=total), "etranger": _deals.etranger({**a, "_pays": pays_}, pays_),
                    "mes_achats": mes_achats, "deja_achetee": deja_achetee}
        # (1) la fraicheur : la vente comparable la plus recente a plus de 45 jours -> pas de valeur, donc ni mise max ni profit ;
        # la fiche garde ses ventes et dit leur age (« derniere vente il y a 94 jours : prix a verifier »)
        perimees = None
        try:
            age_ = _deals.age_ventes(ventes)
            src_ = "chasseur" if chasseur else src_vm if vm else saison_v[1] if saison_v else "annonces"
            # seulement une valeur dite sure (les ventes de la carte) ; une valeur « Estimé » garde ses regles (deals.fraiche)
            # (la valeur du chasseur, gardee quand les ventes ne se lisent pas, a deja passe sa propre regle de fraicheur ; les
            # 2 ventes d'un an d'une carte rare, comptees a la plus basse moins 10 %, aussi : voir deals.fraiche)
            if valeur and src_ in ("vendues", "echange") and age_ is not None and age_ > _deals.JOURS_FRAIS and len(ventes or []) != 2:
                perimees, valeur, vm, chasseur, saison_v, suggere = (age_ if age_ is not None else 999), None, None, None, None, None
        except Exception as e_:
            print("Fiche (fraicheur) : " + repr(e_)[:120], flush=True)
        if perimees:
            return {"ok": True, "article": {**a, "total": total}, "comps": comps, "mediane": med, "n": n, "deal_retire": bool(maj_deal and maj_deal.get("retire")) or bool(isinstance(corr, dict) and corr.get("retire")),
                    "suggere": None, "ventes": ventes, "mediane_vendue": None, "nb_vendues": len(ventes or []), "valeur": None, "valeur_source": "perimee",
                    "ventes_perimees": perimees, "ventes_attente": False, "valeur_chasseur": None, "ventes_panne": panne, "vieux_cache": bool(vc.get("vieux_cache")),
                    "peu_de_ventes": True, "pourquoi": None, "nb_trouvees": nb_v, "mes_achats": mes_achats, "deja_achetee": deja_achetee}
        return {"ok": True, "article": {**a, "total": total}, "comps": comps, "mediane": med, "n": n, "deal_retire": bool(maj_deal and maj_deal.get("retire")) or bool(isinstance(corr, dict) and corr.get("retire")),
                "suggere": suggere, "ventes": ventes, "mediane_vendue": None if saison_v else vc.get("mediane"),
                "nb_vendues": len(ventes) if saison_v else vc.get("nb") or len(ventes),
                "valeur": valeur, "valeur_source": "chasseur" if chasseur else src_vm if vm else saison_v[1] if saison_v else "annonces",
                "echange": {k: ech_v.get(k) for k in ("de_nom", "vers_nom", "le", "sens")} if ech_v else None,
                "patch": patch_info, "titre_corrige": titre_corr,
                "saisons": sorted({v.get("saison") for v in (saison_v or [0, 0, 0, []])[3] if v.get("saison")}) or None,
                "saison_carte": _deals.saison(cartes_match.cible_titre(t or "").get("annee")) if saison_v else None,
                "ventes_attente": bool(vc.get("attente")),
                "valeur_chasseur": chasseur, "ventes_panne": panne, "vieux_cache": bool(vc.get("vieux_cache")),
                "points": vc.get("points") or [], "tendance": vc.get("tendance"), "autres_joueurs": autres,
                "rabais": round(100 * (1 - total / valeur)) if total and valeur and juger else None,
                # 24 nov 2026 : hors Canada, la surtaxe ne touche pas le port : un encan se juge a sa mise max, un prix fixe a son prix
                "taxe_achat": _deals.taxe_de(a, valeur=valeur) if a.get("encan") and valeur else _deals.taxe_de(a, total=total),
                "etranger": _deals.etranger(a),
                "gain": round(_net_rev(valeur) - _paye(total, a), 2) if total and valeur and juger else None,
                "peu_de_ventes": not juger, "pourquoi": pourquoi if not juger else None, "nb_trouvees": nb_v,
                "mes_achats": mes_achats, "deja_achetee": deja_achetee, "mes_retirees": vc.get("mes_retirees") or 0}

    def _mes_ventes_pareilles(self, titre, item_id=None, n=8):
        """Les MEMES cartes deja vendues par ce compte (vraies ventes, avec photo) : {titre, prix, le, photo}."""
        nom = str(cartes_match.joueur_du_titre(titre) or "").split()[-1:] or [""]
        nom = nom[0]
        if not nom or len(nom) < 3:
            return []
        c = self._db()
        try:
            l = _dicts(c.execute("SELECT id, titre, joueur, prix_vendu, port_charge, vendu_le, photo, item_number FROM cartes "
                                 "WHERE statut='Vendue' AND prix_vendu > 0 AND (titre LIKE ? OR joueur LIKE ?) ORDER BY vendu_le DESC LIMIT 200",
                                 (f"%{nom}%", f"%{nom}%")))
        except sqlite3.Error:
            return []
        finally:
            c.close()
        _c, memes, _e = cartes_match.filtrer_carte(titre, [{**x, "item_id": x.get("item_number") or ("c" + str(x["id"])), "titre": x.get("titre") or x.get("joueur") or ""} for x in l],
                                                   exclure_id=item_id)
        return [{"titre": x["titre"], "prix": round((x.get("prix_vendu") or 0) + (x.get("port_charge") or 0), 2), "le": x.get("vendu_le"),
                 "photo": x.get("photo") if str(x.get("photo") or "") not in ("", "-") else None} for x in memes[:n]]

    def deal_masquer(self, item_id):
        with _verrou:
            c = self._db()
            try:
                c.execute("CREATE TABLE IF NOT EXISTS deals_masques (item_id TEXT PRIMARY KEY)")
                c.execute("INSERT OR IGNORE INTO deals_masques VALUES (?)", (str(item_id),))
                c.execute("UPDATE opportunites SET masque=1 WHERE item_id=?", (str(item_id),))
                c.commit()
            finally:
                c.close()
        return {"ok": True}

    def deal_signaler(self, d):
        """26 oct 2026 (Mathieu : « encore pas un deal ... une option pas un deal : l'annonce disparait et ca nous laisse
        savoir quoi modifier ») : masque l'annonce, et la signale a l'admin avec tout le calcul (l'agent l'analyse).
        Signale par l'admin : retiree des deals de TOUT le monde."""
        import comptes
        import deals
        import demandes
        d = d or {}
        iid = str(d.get("item_id") or "")
        if not iid:
            return {"ok": False, "erreur": "Annonce inconnue"}
        self.deal_masquer(iid)
        g = next((x for x in deals.lire_vite().get("deals") or [] if str(x.get("item_id")) == iid), {})
        ctx = {"item_id": iid, "titre": d.get("titre") or g.get("titre"), "prix": d.get("total") or g.get("total"),
               "valeur_calculee": d.get("valeur") or g.get("valeur"), "source_valeur": d.get("valeur_source") or g.get("valeur_source"),
               "nb": d.get("n") or g.get("n"), "recherche": g.get("q") or d.get("q"), "url": (d.get("url") if re.match(r"https://([a-z0-9-]+\.)*ebay\.[a-z.]+/", str(d.get("url") or "")) else None) or g.get("url"),
               "ventes": [{k: v.get(k) for k in ("titre", "prix", "le")} for v in (d.get("ventes") or g.get("vendues") or [])[:8]],
               "annonces": [{k: v.get(k) for k in ("titre", "total")} for v in (d.get("comps") or g.get("comps") or [])[:8]]}
        raison = str(d.get("raison") or "").strip()[:300]
        texte = f"Pas un deal ({raison or 'sans raison'}) : {str(ctx['titre'] or '')[:140]} à {ctx['prix']} $ « vaut » {ctx['valeur_calculee']} $ ({ctx['source_valeur'] or '?'})"
        cid = comptes.courant() if comptes.MULTI else "local"
        info = comptes.info(cid) if comptes.MULTI else {}
        r = demandes.envoyer("pas_deal", texte, cid, (info or {}).get("username"), self.reglages_lire().get("langue") or "fr", "deals",
                             contexte=ctx)
        if self._est_admin():
            deals.bannir(iid)
        return {"ok": True, "signale": bool(r.get("ok"))}

    def demandes_mes(self):
        import comptes
        import demandes
        return {"ok": True, "items": demandes.mes_demandes(comptes.courant() if comptes.MULTI else "local")}

    def acheteur_accueil(self):
        """Deals a acheter (annonces bien sous ce que la carte vaut), achats du mois, valeur du stock achete."""
        maint = datetime.now()
        m0 = maint.strftime("%Y-%m")
        r = self.reglages_lire()
        fp, ff = (r["frais_ebay_pct"] or 0) / 100, r["frais_ebay_fixe"] or 0
        with _verrou:
            c = self._db()
            try:
                achats = _dicts(c.execute("SELECT * FROM cartes WHERE cout IS NOT NULL AND substr(cree_le,1,7)=?", (m0,)))
                dep = c.execute("SELECT COALESCE(SUM(montant),0) FROM depenses WHERE substr(le,1,7)=? AND categorie='achats'", (m0,)).fetchone()[0]
            finally:
                c.close()
        deals = self._deals_fusion()                  # 24 oct 2026 - tes rachats + le chasseur partage
        if not ebay_prix_actif():
            # 10 nov 2026 (Mathieu : « dans la vue Pro on doit garder les slabs ») : le carrousel de l'accueil montre « Mes deals »
            # (les annonces a TON prix cible), le rabais = sous ton prix ; aucun gain calcule par SlabCoach
            try:
                deals = [dict(x, rabais=x.get("sous_pct") or 0, gain=0, mes=True) for x in self._mes_deals_garde()]
            except Exception as e:
                print("Accueil (mes deals) : " + repr(e), flush=True)
                deals = []
        for d_ in deals:
            d_["ref_prix"] = d_.get("valeur")
        deals.sort(key=lambda d: -d["gain"])
        depense = round(sum(a["cout"] or 0 for a in achats) + (dep or 0), 2)
        valeur = round(sum((a.get("valeur") or a.get("prix_demande") or 0) for a in achats), 2)
        # 28 oct 2026 (vitesse) : l'accueil en montre au plus 24 ; avant, les ~800 deals partaient a chaque ouverture (1,6 Mo)
        try:                                          # 31 oct 2026 : + les encans des gros vendeurs valorises sous 70 %
            if not ebay_prix_actif():
                raise ValueError("public")            # 10 nov 2026 : pas les encans valorises du chasseur (admin)
            import deals as _dv
            ids_ = {str(x.get("item_id")) for x in deals}
            n_su = sum(1 for x in (_dv.lire_vite().get("suivis") or []) if x.get("valeur") and str(x.get("item_id")) not in ids_
                       and _dv.encore_ouvert(x) and (x.get("total") or 0) <= _dv.prix_max(x["valeur"], taxe=_dv.taxe_de(x, valeur=x["valeur"])))
        except Exception:
            n_su = 0
        n_tot, n_le = len(deals) + n_su, None
        if not ebay_prix_actif():
            tn = self._MES_DEALS_N.get(self._cle_tout())          # 24 nov 2026 : le nombre du dernier Radar envoye a ce compte
            if tn:
                n_tot, n_le = tn
        try:                                          # 14 nov 2026 : le meme slab partout (joueur, carte, score SlabIQ en coin)
            import score_slab
            score_slab.annoter_lot([x for x in deals[:24] if x.get("score") is None])
            for x in deals[:24]:
                if not x.get("joueur_n"):
                    x["joueur_n"], x["carte_n"] = self._etiquette_deal(x.get("titre") or "", None)
        except Exception as e:
            print("Accueil (slabs) : " + repr(e), flush=True)
        return {"mois": m0, "deals": deals[:24], "nb_deals": n_tot, "nb_deals_le": n_le, "gain_deals": round(sum(max(0, d["gain"]) for d in deals), 2),
                "achats": {"n": len(achats), "depense": depense, "valeur": valeur,
                           "latent": round(sum(((a.get("valeur") or a.get("prix_demande") or 0) * (1 - fp) - ff - (a["cout"] or 0))
                                             for a in achats if a.get("valeur") or a.get("prix_demande")), 2)},
                "cles": ebay_compte.statut().get("cles_ok"), "ebay": ebay_compte.statut().get("connecte"),
                "nom_boutique": r["nom_boutique"], "actions": self._actions_envois()}

    def carte_gradations(self, texte, requete=True):
        """8 nov 2026 : la variation de prix en % de la MEME carte, par gradation (brute, PSA 10, 9, 8...), pour la fiche."""
        texte = re.sub(r"\s+", " ", str(texte or "")).strip()[:200]
        if len(texte) < 3:
            return {"ok": False, "erreur": "Carte inconnue"}
        try:
            return vendues.par_gradation(texte, requete=bool(requete), fond=False)
        except Exception as e:
            return {"ok": False, "erreur": type(e).__name__}

    def carte_grader(self, titre, note=None):
        """17 nov 2026 : « Grader ? » : vaut-il la peine de faire grader cette carte brute (grader.py). Regle des comps : admin
        et Platine pour l'instant (le reste : rien)."""
        import grader
        titre = re.sub(r"\s+", " ", str(titre or "")).strip()[:200]
        if len(titre) < 3 or grader.gradee(titre):
            return {"ok": False, "raison": "gradee"}
        if not comps_permis(self):
            # 27 nov 2026 : le Pro recoit la reponse de la liste « A grader », SANS AUCUN PRIX (regle des comps)
            try:
                import a_grader
                e = a_grader.mesure(titre) if self._niveau_ag() == "pro" else None
                if e:
                    return {"ok": True, "source": "liste", "verdict": "oui" if e.get("ok") else "non", "seuil_10": e.get("s"), "rendement": e.get("r"),
                            "chance_10": None, "jours": e.get("jours"), "seuil_max": a_grader.PROMESSE, "confiance": e.get("c"), "confiance_min": a_grader.CONFIANCE_MIN,
                            "pourquoi": a_grader.pourquoi_non(e)}
            except Exception as ex:
                print("A grader (fiche Pro) : " + repr(ex)[:160], flush=True)
            return {"ok": False, "raison": "comps"}
        # 27 nov 2026 (la pastille « A grader ») : une carte MESUREE par la liste (raw, PSA 10 et PSA 9 de la meme carte, ventes
        # reelles) recoit la MEME reponse que sa pastille : jamais « A grader » sur la tuile et « Non » dans la fiche
        try:
            import a_grader
            e = a_grader.mesure(titre)
            if e:
                return {"ok": True, "source": "liste", "verdict": "oui" if e.get("ok") else "non", "gain": e.get("g10"), "psa10": e.get("p10"),
                        "psa9": e.get("p9"), "brute": e.get("raw"), "seuil_10": e.get("s"), "chance_10": None, "rendement": e.get("r"),
                        "frais": a_grader.frais_psa(), "jours": e.get("jours"), "profit_min": a_grader.PASTILLE_PROFIT, "seuil_max": a_grader.PROMESSE,
                        "confiance": e.get("c"), "confiance_min": a_grader.CONFIANCE_MIN, "pourquoi": a_grader.pourquoi_non(e)}
        except Exception as ex:
            print("A grader (fiche) : " + repr(ex)[:160], flush=True)
        try:
            g = vendues.par_gradation(titre, requete=False, fond=False, force=True)
        except Exception as e:
            return {"ok": False, "erreur": type(e).__name__}
        r = self.reglages_lire()
        try:
            fpsa = float(r.get("frais_psa") or grader.FRAIS_PSA)
        except (TypeError, ValueError):
            fpsa = grader.FRAIS_PSA
        res = grader.calculer((g or {}).get("series"), note, (r.get("frais_ebay_pct") or 13.25) / 100, r.get("frais_ebay_fixe") or 0.40, fpsa)
        # 27 nov 2026, 12 h 06 (Mathieu : « oui go » a : une carte PAS mesuree par la liste ne dit plus « Oui » ; elle dit « pas
        # assez de ventes pour etre sur »). L'ancien calcul suppose une chance de 10 : jamais un « Oui » que les ventes ne
        # prouvent pas. Son « Non » quand meme un 10 ne paie pas reste (il ne depend d'aucune chance).
        if isinstance(res, dict) and res.get("verdict") in ("oui", "peut-etre") and not note:
            res = {**res, "verdict": "incertain", "gain": None, "source": "estime"}
        return res

    JOUEUR_SEUL_MIN = 20.0

    @staticmethod
    def _joueur_seul(q, c=None):
        """Le nom du joueur si la recherche n'est QUE ce nom (« cole caufield », « caufield »), sinon None."""
        import cartes_match
        c = c or cartes_match.cible(q)
        if any(c.get(k) for k in ("annee", "rc", "auto", "patch", "serie", "grade", "veut_grade", "num", "inscr")) or c.get("paralleles"):
            return None
        j = cartes_match.joueur_du_titre(q) or ""
        jt = set(cartes_match.norm(j).split())
        mots = [m for m in (c.get("mots") or []) if m]
        if not jt or not mots or not set(mots) <= jt:
            return None
        try:
            import nhl
            j = nhl.nom_propre(j)
        except Exception:
            pass
        return " ".join(w[:1].upper() + w[1:] for w in j.split())

    def valeur_carte(self, q):
        """« Combien vaut cette carte ? » : annonces actives a prix fixe (eBay Browse, cache partage).
        24 oct 2026 : seulement la MEME carte (cartes_match : variante, gradation, auto, patch, numerotation,
        lots ecartes) ; prix median sans les extremes ; le prix a ne pas depasser pour revendre (70 %)."""
        import cartes_match
        import forfaits
        q = re.sub(r"\s+", " ", str(q or "")).strip()
        if len(q) < 3:
            return {"ok": False, "erreur": "Écris le joueur et la carte (ex. Bedard Young Guns)."}
        try:
            forfaits.verifier("valeur_jour")
        except forfaits.LimiteAtteinte as e:
            return {"ok": False, "erreur": str(e), "pro_requis": True}
        c = cartes_match.cible(q)
        q_ebay = cartes_match.requete_ebay(c) or q
        joueur_seul = self._joueur_seul(q, c)
        try:
            # un joueur seul : ses annonces de 20 $ et plus d'abord (eBay trie par pertinence : les cartes a 2 $ passaient devant)
            res = ebay_compte.rechercher(q_ebay, categorie=CATEGORIE_CARTES, limite=200, fond=False,
                                         **({"prix_min": self.JOUEUR_SEUL_MIN} if joueur_seul else {}))
            if joueur_seul and len(res or []) < 6:
                res = ebay_compte.rechercher(q_ebay, categorie=CATEGORIE_CARTES, limite=200, fond=False)
        except (RuntimeError, OSError) as e:
            return {"ok": False, "erreur": str(e)}
        r = self.reglages_lire()
        fp, ff = (r["frais_ebay_pct"] or 0) / 100, r["frais_ebay_fixe"] or 0
        lst = []
        for a in res or []:
            total = round((a.get("prix_cad") or 0) + (a.get("port_cad") or 0), 2)
            if total > 0:
                lst.append({**a, "total": total})
        # 13 nov 2026 (Mathieu : « cole caufield » -> seulement des cartes a 2 $ et un score de 2 « peu recherchee ») : un nom de
        # joueur SEUL n'est pas une carte. Avant : lu comme « base, non gradee » (les autos, patchs, gradees, numerotees
        # ecartees) et trie du moins cher. Maintenant : toutes ses cartes, les plus recherchees d'abord (hits, puis prix), le
        # score SlabIQ du JOUEUR (pas celui de la carte la moins chere), et aucune « valeur » melangee.
        if joueur_seul:
            nom_j = joueur_seul
            dern = nom_j.lower().split()[-1]
            gardees, ecartees = [], []
            for x in lst:
                t_ = x.get("titre") or ""
                ct = cartes_match.cible_titre(t_)
                if dern in cartes_match.norm(t_).split() and not ct.get("exclu") and cartes_match.est_carte(t_):
                    x["hit"] = bool(ct.get("auto") or ct.get("patch") or ct.get("serie") or ct.get("grade"))
                    gardees.append(x)
                else:
                    ecartees.append({**x, "raison": "autre joueur ou lot"})
            # 12 nov 2026 (Mathieu : « une Young Guns PSA 10 avant une Dazzler PSA 10 ») : les types de cartes qui comptent le
            # plus POUR CE JOUEUR (nos ventes ; sinon le classement general) passent devant ; ensuite les hits, puis le prix
            try:
                import types_cartes
                tj = types_cartes.du_joueur(nom_j)
                ordre = {t["type"]: t["rang"] for t in tj["types"]} if tj["source"] == "joueur" else {}
                gen = {t["type"]: t["score"] for t in types_cartes.classement(200)}
            except Exception:
                tj, ordre, gen = None, {}, {}
            for x in gardees:
                k = None
                try:
                    k = types_cartes.type_de(x.get("titre") or "") if gen else None
                except Exception:
                    pass
                x["prio"] = (100 - 4 * ordre[k]) if k in ordre else (0.8 * gen[k]) if k in gen else (40 if x.get("hit") else 10)
                if k and (k in ordre or k in gen):
                    x["type_nom"] = types_cartes.nom_type(k)
            gardees.sort(key=lambda x: (-x.get("prio", 0), not x.get("hit"), -x["total"]))
            # « de base, on ne devrait pas voir des cartes de 5 $ » : sous 20 $, seulement s'il n'y a presque rien d'autre
            if sum(1 for x in gardees if x["total"] >= self.JOUEUR_SEUL_MIN) >= 6:
                ecartees += [{**x, "raison": "moins de 20 $"} for x in gardees if x["total"] < self.JOUEUR_SEUL_MIN]
                gardees = [x for x in gardees if x["total"] >= self.JOUEUR_SEUL_MIN]
        else:
            _c, gardees, ecartees = cartes_match.filtrer(q, lst)
            gardees.sort(key=lambda x: x["total"])
        compris = [joueur_seul] if joueur_seul else cartes_match.resume(c)
        raisons = {}
        for x in ecartees:
            raisons[x["raison"]] = raisons.get(x["raison"], 0) + 1
        base = {"ok": True, "q": q, "compris": compris, "n_ecartees": len(ecartees),
                "raisons": sorted(raisons.items(), key=lambda kv: -kv[1])[:6],
                "ecartees": [{k: x.get(k) for k in ("item_id", "titre", "total", "photo", "url", "raison")} for x in ecartees[:30]]}
        forfaits.compter("valeur_jour")
        if joueur_seul:
            try:
                import indice_joueurs
                ij = indice_joueurs.pourquoi(joueur_seul) or {}
            except Exception:
                ij = {}
            # 17 nov 2026 (audit) : la lettre du joueur = sa cote de collection du bareme (la meme qu'au Radar et dans Tendances)
            jiq = {k: ij.get(k) for k in ("indice", "rang", "sur", "pastilles", "actif")}
            jiq.update(self._cote_joueur(joueur_seul))
            return {**base, "joueur_seul": joueur_seul, "joueur_iq": jiq,
                    "types": (tj or {}).get("types") if (tj or {}).get("source") == "joueur" else None,
                    "n": len(gardees), "annonces": gardees[:40], "vendues": {"ventes": [], "nb": 0, "mediane": None},
                    "valeur": None, "valeur_source": None, "bon_prix": None, "mes_achats": []}
        # 25 oct 2026 (Mathieu : « base-toi toujours sur les last sold ») : la valeur = ventes reelles
        try:
            base["vendues"] = vendues.memes(q, requete=True, n=24)
        except Exception as e:
            base["vendues"] = {"ventes": [], "mediane": None, "nb": 0, "erreur": type(e).__name__}
        # 27 oct 2026 (Mathieu : « pas de faux prix ») : une valeur SEULEMENT si les ventes reelles sont sures (deals.valeur_sure :
        # numeros speciaux ecartes, ventes recentes, coherentes). Jamais une valeur tiree des prix demandes.
        import deals as _deals
        # 9 nov 2026 (Mathieu : « tout sauf notre deal ») : tes achats de cette carte : montres a part, jamais dans les comps
        mes_achats, mes_ids, _ex = self._mes_achats_titre(q)
        base["mes_achats"] = mes_achats
        if base["vendues"].get("ventes"):
            base["vendues"]["ventes"], n_mes = self._sans_mes_achats(base["vendues"]["ventes"], mes_achats, mes_ids)
            if n_mes:
                base["vendues"]["nb"] = len(base["vendues"]["ventes"])
                base["vendues"]["mes_retirees"] = n_mes
                pr = sorted(float(v["prix"]) for v in base["vendues"]["ventes"] if v.get("prix"))
                base["vendues"]["mediane"] = (pr[len(pr) // 2] if len(pr) % 2 else round((pr[len(pr) // 2 - 1] + pr[len(pr) // 2]) / 2, 2)) if pr else None
        vs = [v for v in (base["vendues"].get("ventes") or []) if v.get("prix")]
        vm = _deals.valeur_sure(vs, q)[0] if len(vs) >= 2 else None
        base["valeur_sure"] = bool(vm)
        if not gardees:
            return {**base, "n": 0, "annonces": [], "valeur": vm, "valeur_source": "vendues" if vm else None,
                    "bon_prix": round(vm * sante.RACHAT_RATIO, 2) if vm else None}
        med, garde = cartes_match.mediane_robuste([x["total"] for x in gardees])
        valeur = vm
        bon = round(valeur * sante.RACHAT_RATIO, 2) if valeur else None
        for x in gardees:
            x["deal"] = bool(bon) and x["total"] <= bon
            x["bon"] = bool(valeur) and (not x["deal"]) and x["total"] <= valeur          # « bon prix » : sous la valeur vendue
            x["gain"] = round(_net_rev(valeur) - _paye(x["total"], x), 2) if valeur else None
            x["hors_norme"] = x["total"] not in garde
        if not prix_annonces_permis():          # 10 nov 2026 (licence eBay §9.5) : aucun chiffre tire des annonces
            for x in gardees:
                x.pop("hors_norme", None)
            return {**base, "n": len(gardees), "mediane": None, "valeur": valeur, "valeur_source": "vendues" if vm else None,
                    "bon_prix": bon, "min": None, "max": None, "annonces": gardees[:40]}
        return {**base, "n": len(gardees), "mediane": med, "valeur": valeur, "valeur_source": "vendues" if vm else None,
                "bon_prix": bon, "min": garde[0], "max": garde[-1], "annonces": gardees[:40]}

    def valeur_signaler(self, q, item_id, titre, bonne=False):
        """« Pas la bonne carte » (ou « c'est la bonne ») : l'app apprend, pour tout le monde."""
        import cartes_match
        import comptes
        return cartes_match.apprendre(q, item_id, titre, bool(bonne), votant=comptes.courant(),
                                      confiance=(not comptes.MULTI) or self._est_admin())

    def accueil(self):
        maint = datetime.now()
        m0 = maint.strftime("%Y-%m")
        m1 = (maint.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
        r = self.reglages_lire()
        fp, ff = (r["frais_ebay_pct"] or 0) / 100, r["frais_ebay_fixe"] or 0
        b0, b1 = self.bilan(m0), self.bilan(m1)
        brk = self.breaks_liste()
        with _verrou:
            c = self._db()
            try:
                s0, s1 = self._serie_profit(c, m0), self._serie_profit(c, m1)
                for b in brk:
                    mo, j = str(b["cree_le"] or "")[:7], int(str(b["cree_le"] or "0000-00-01")[8:10] or 1)
                    if mo in (m0, m1):
                        cible = s0 if mo == m0 else s1
                        cible[j] = cible.get(j, 0) + (b["profit"] or 0)
                actives = self._annonces_actives(c)
                sante_ = {x["item_number"]: x for x in _dicts(c.execute("SELECT * FROM sante"))}
                limite = (maint - timedelta(days=4)).isoformat()
                opps = [o for o in _dicts(c.execute("SELECT * FROM opportunites WHERE masque=0 AND vu_le >= ?", (limite,))) if _opp_ok(o.get("titre"))]
                stock = _dicts(c.execute("SELECT * FROM cartes WHERE statut!='Vendue'"))
                d30 = (maint - timedelta(days=30)).isoformat()
                d90 = (maint - timedelta(days=90)).isoformat()
                vendues90 = _dicts(c.execute("SELECT * FROM cartes WHERE statut='Vendue' AND vendu_le >= ?", (d90,)))
            finally:
                c.close()

        # -- courbe : cumul du mois vs le mois passe, et l'ecart « a pareille date »
        def cumul(jours, n):
            t, out = 0.0, []
            for j in range(1, n + 1):
                t += jours.get(j, 0)
                out.append(round(t, 2))
            return out
        auj = maint.day
        nb1 = (maint.replace(day=1) - timedelta(days=1)).day
        c0, c1 = cumul(s0, auj), cumul(s1, nb1)
        pareil = c1[min(auj, nb1) - 1] if c1 else 0
        hero = {"profit": b0["profit"], "revenus": b0["revenus"], "mois": m0, "mois_passe": m1,
                "profit_passe": b1["profit"], "pareille_date": round(pareil, 2),
                "ecart": round(b0["profit"] - pareil, 2), "courbe": c0, "courbe_passe": c1,
                "nb_ventes": sum(v["nb"] for v in b0["canaux"].values()),
                "marge": round(100 * b0["profit"] / b0["revenus"]) if b0["revenus"] else None}

        # -- stock : valeur marche, gain latent, argent qui dort
        act = {a["item_number"]: a for a in actives}
        valeur = cout = latent = 0.0
        sans_cout = 0
        ages = {"frais": [0, 0.0], "moyen": [0, 0.0], "vieux": [0, 0.0]}
        for k in stock:
            sv = sante_.get(k.get("item_number")) or {}
            v = sv.get("mediane") or k.get("valeur") or k.get("prix_demande") or k.get("cout") or 0
            valeur += v
            if k.get("cout"):
                cout += k["cout"]
                latent += v * (1 - fp) - ff - k["cout"]
            elif k.get("item_number") in act:
                sans_cout += 1
        for a in actives:
            age = sante.age_jours(a.get("debut") or a.get("cree_le"))
            cle = "frais" if age is None or age < 30 else ("moyen" if age < 90 else "vieux")
            ages[cle][0] += 1
            ages[cle][1] += a.get("prix_demande") or 0

        # -- vitesse de vente (eBay) : taux d'ecoulement 30 j et delai median
        v30 = [v for v in vendues90 if str(v.get("vendu_le") or "") >= d30]
        delais = sorted(d for d in (self._delai(v) for v in vendues90) if d is not None)
        vitesse = {"ventes_30j": len(v30), "actives": len(actives),
                   "ecoulement": round(100 * len(v30) / (len(v30) + len(actives))) if (v30 or actives) else None,
                   "delai_median": delais[len(delais) // 2] if delais else None}

        # -- actions classees par argent
        def somme(lst, f):
            return round(sum(f(x) for x in lst), 2)
        par = {"baisser": [], "monter": [], "traine": []}
        for it, sv in sante_.items():
            if it in act and not sv.get("fait") and sv.get("verdict") in par:
                par[sv["verdict"]].append({**sv, "prix": act[it].get("prix_demande") or 0})
        actions = []
        a_env = sum(x["a_envoyer"] for x in brk)
        if a_env:
            actions.append({"cle": "envoyer", "n": a_env, "titre": "À envoyer", "montant": None, "texte": "acheteurs qui attendent",
                            "lien": "#breaks/liste", "ton": "rouge", "rang": 1e9})
        if par["baisser"]:
            m = somme(par["baisser"], lambda x: x["prix"])
            actions.append({"cle": "baisser", "n": len(par["baisser"]), "titre": "Trop chères", "montant": m,
                            "texte": "à débloquer en baissant", "lien": "#sante/baisser", "ton": "rouge", "rang": m})
        if par["monter"]:
            m = somme(par["monter"], lambda x: max(0, (x.get("suggestion") or 0) - x["prix"]))
            actions.append({"cle": "monter", "n": len(par["monter"]), "titre": "Sous le marché", "montant": m,
                            "texte": "de plus en montant", "lien": "#sante/monter", "ton": "vert", "rang": m * 3})
        if opps:
            m = somme(opps, lambda o: max(0, (o.get("ref_prix") or 0) * (1 - fp) - ff - (o.get("total") or 0)))
            actions.append({"cle": "racheter", "n": len(opps), "titre": "Bonnes affaires", "montant": m,
                            "texte": "à gagner en revendant", "lien": "#sante/racheter", "ton": "acc", "rang": m * 2})
        if par["traine"]:
            m = somme(par["traine"], lambda x: x["prix"])
            actions.append({"cle": "traine", "n": len(par["traine"]), "titre": "Ça dort", "montant": m,
                            "texte": "immobilisés, à relancer", "lien": "#sante/traine", "ton": "or", "rang": m * 0.5})
        # 28 oct 2026 : une carte de collection (gardee, pas a vendre) n'est jamais « a mettre en ligne »
        a_lister = [k for k in stock if k.get("statut") == "En stock" and (k.get("emplacement") or "") not in ("Magasin", "Collection")]
        if a_lister:
            m = somme(a_lister, lambda k: k.get("valeur") or k.get("cout") or 0)
            actions.append({"cle": "lister", "n": len(a_lister), "titre": "Pas en vente", "montant": m or None,
                            "texte": "de stock à mettre en ligne", "lien": "#inventaire/stock", "ton": "acc", "rang": m})
        du = round(sum(k["du"] for k in self.consignataires_liste()), 2)
        if du > 0:
            actions.append({"cle": "consignation", "n": None, "titre": "Consignation", "montant": du, "texte": "à payer aux consignataires",
                            "lien": "#comptoir/consignation", "ton": "", "rang": 0})
        if sans_cout:
            actions.append({"cle": "couts", "n": sans_cout, "titre": "Coût manquant", "montant": None,
                            "texte": "ajoute-le : profit exact", "lien": "#inventaire/sans-cout", "ton": "", "rang": -1})
        try:                                     # 28 oct 2026 : acheteurs interesses (API Negotiation, garde d'une heure)
            no = self.offres_compte()["n"]
            if no:
                actions.append({"cle": "offres", "n": no, "titre": "Acheteurs intéressés", "montant": None,
                                "texte": "envoie-leur une offre en un tap", "lien": "#offres", "ton": "vert", "rang": 50})
        except Exception:
            pass
        actions += self._actions_envois()
        actions.sort(key=lambda a: -a["rang"])

        # -- meilleurs coups (30 j) : ce qui marche, pour en racheter
        coups = []
        for v in v30:
            if v.get("profit") is None:
                continue
            coups.append({"titre": v["titre"], "profit": round(v["profit"], 2), "prix": v.get("prix_vendu"),
                          "roi": round(100 * v["profit"] / v["cout"]) if v.get("cout") else None,
                          "jours": self._delai(v), "photo": v.get("photo"), "id": v["id"]})
        coups.sort(key=lambda x: -x["profit"])

        try:                                     # 26 oct 2026 : la valeur de la collection, un point par jour
            marche.noter_collection(self, valeur, cout, len(stock))
        except Exception:
            pass
        try:                                     # 1er nov 2026 : la valeur de la COLLECTION seule, un point par jour
            import collection_sets
            collection_sets.noter(self)
        except Exception:
            pass
        analysees = sum(1 for it in act if it in sante_)
        derniere = max((sv.get("maj") or "" for it, sv in sante_.items() if it in act), default=None)
        # 28 oct 2026 (Mathieu : « donner des infos sur la valeur de sa collection et si le joueur est en feu », mais simple) :
        # UN seul indice, le joueur de TES cartes qui est le plus en feu (LNH, 5 derniers matchs)
        chaud = None
        try:
            import nhl
            mes = {}
            for k in stock:
                j = cartes_match.norm(k.get("joueur") or "")
                if j:
                    mes[j] = mes.get(j, 0) + 1
            for f in nhl.chauds():
                n = mes.get(cartes_match.norm(f["joueur"]))
                if n:
                    chaud = {"joueur": f["joueur"], "points": f["points"], "matchs": f["matchs"], "n": n}
                    break
        except Exception:
            chaud = None
        coll_n = sum(1 for k in stock if k.get("statut") == "En stock" and (k.get("emplacement") or "") == "Collection")
        return {"hero": hero, "actions": actions, "coups": coups[:3], "chaud": chaud, "collection_n": coll_n,
                "stock": {"valeur": round(valeur, 2), "cout": round(cout, 2), "latent": round(latent, 2), "nb": len(stock),
                          "ages": {k: {"n": v[0], "montant": round(v[1], 2)} for k, v in ages.items()}},
                "vitesse": vitesse, "analyse": {"actives": len(actives), "analysees": analysees, "maj": derniere},
                "breaks_ouverts": [x for x in brk if x["statut"] != "ferme"][:5], "a_envoyer": a_env,
                "activites": self.activites(), "nom_boutique": r["nom_boutique"],
                "ebay": ebay_compte.statut().get("connecte"), "cles": ebay_compte.statut().get("cles_ok")}

    @staticmethod
    def _delai(v):
        try:
            # 24 oct 2026 : seulement la vraie date de mise en vente (cree_le = date d'import -> « vend en 0 j »)
            a = datetime.fromisoformat(str(v.get("debut"))[:19].replace("Z", ""))
            b = datetime.fromisoformat(str(v.get("vendu_le"))[:19].replace("Z", ""))
            return (b - a).days if b >= a else None
        except (TypeError, ValueError):
            return None


def random_ordre(lots, graine):
    import random
    l = list(lots)
    random.Random(graine + ":reste").shuffle(l)
    return l
