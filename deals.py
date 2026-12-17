"""
LOCKERROOM - les deals pour les acheteurs (24 oct 2026).

Mathieu : « revoir la page deal ... ajouter des filtres au debut pour le/les sports choisis, deal se finissant
le plus tot, meilleur deal etc. Comme dans hall of cardz, on doit pouvoir voir les comp en cliquant sur la
pastille du deal ».

Un chasseur partage par tout le serveur (les deals sont les memes pour tous) : chaque heure, quelques
recherches eBay (joueurs les plus demandes x cartes recrues du catalogue), prix fixe ET encans qui finissent
bientot. Une annonce est un deal si elle coute 70 % ou moins de la mediane des MEMES cartes (cartes_match).
Chaque deal garde ses comparables (pour la pastille). Budget : ~15 recherches par heure.
"""
import re
import statistics
import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone

RATIO_DEAL = 0.70                # (ancien seuil, garde pour les statistiques) ; le prix max d'un deal : prix_max()
# 6 nov 2026 (Mathieu : « on devrait avoir minimum 25-30 % de profit apres tous les frais ») : le plus qu'on peut payer
# (port compris) laisse PROFIT_MIN de profit sur ce qu'on paie, apres les frais eBay de la revente (13,25 % + 0,40 $) et
# le materiel d'envoi (toploader, enveloppe : le port de la revente est paye par l'acheteur). Avant : 70 % de la valeur
# (environ 16 % de profit).
PROFIT_MIN = 0.30
# 7 nov 2026 (Mathieu, une vraie vente : 35 $ + 17 $ de port + 3,89 $ de taxe -> frais de transaction 6,67 $, annonce
# promotionnelle 1,08 $, gains 44,25 $) : eBay prend ses frais sur TOUT (la carte, le port, la taxe de l'acheteur), et la
# pub aussi : 7,75 $ sur 52 $ = 14,9 % de (prix + port). Le port charge a l'acheteur paie l'etiquette, mais ses frais
# restent a toi. -> frais de revente = FRAIS_PCT x (prix + PORT_REVENTE) + FRAIS_FIXE (avant : 13,25 % du prix + 0,40 $)
def _env_f(nom, defaut):
    try:
        return float(os.environ.get(nom, defaut))
    except ValueError:
        return float(defaut)


FRAIS_PCT = _env_f("LR_FRAIS_REVENTE_PCT", 14.9) / 100      # transaction (12,8 %) + pub (2,1 %), taxe de l'acheteur comprise
FRAIS_FIXE = _env_f("LR_FRAIS_REVENTE_FIXE", 0.0)
# 7 nov 2026 (Mathieu : « 10 $ pour les envois au Canada et 20 $ pour les USA ») : le port charge a l'acheteur (les frais
# s'y appliquent aussi), la moyenne des deux (PART_USA des ventes vers les USA)
PORT_CANADA = _env_f("LR_PORT_CANADA", 10.0)
PORT_USA = _env_f("LR_PORT_USA", 20.0)
PART_USA = min(1.0, max(0.0, _env_f("LR_PART_USA", 0.5)))
PORT_REVENTE = round(PORT_CANADA * (1 - PART_USA) + PORT_USA * PART_USA, 2)
ENVOI_NET = 1.50


def frais_revente(valeur, port=None):
    """Les frais eBay de la revente d'une carte qui se vend « valeur » (frais de transaction et pub, sur prix + port)."""
    try:
        v = float(valeur or 0)
    except (TypeError, ValueError):
        return 0.0
    return round(FRAIS_PCT * (v + (PORT_REVENTE if port is None else port)) + FRAIS_FIXE, 2) if v > 0 else 0.0


def net_revente(valeur):
    """Ce qui te reste de la revente : le prix, moins les frais eBay (sur prix + port) et le materiel d'envoi."""
    try:
        v = float(valeur or 0)
    except (TypeError, ValueError):
        return 0.0
    return v - FRAIS_PCT * (v + PORT_REVENTE) - FRAIS_FIXE - ENVOI_NET if v > 0 else 0.0


# 7 nov 2026 (Mathieu : « pour les cartes a plus bas prix il faut augmenter la marge : 20 % sur une grosse carte c'est
# interessant, mais 8 $ sur une carte a 27 $ ce n'est pas assez ; la Alex Bump Clear Cut, je ne voudrais pas payer plus que
# 20 $ avec les taxes ») : le profit est AU MOINS PROFIT_MIN_D dollars (le % ne joue que sur les cartes de 80 $ et plus) et
# ce que tu paies compte les taxes sur l'achat (eBay percoit la TPS + TVQ : 14,975 % au Quebec)
PROFIT_MIN_D = 15.0
try:
    TAXE_ACHAT = float(os.environ.get("LR_TAXE_ACHAT", "14.975")) / 100
except ValueError:
    TAXE_ACHAT = 0.14975


# 8 nov 2026 (Mathieu : « frais d'importation a considerer », sa commande d'une carte aux USA par le programme eBay
# International Shipping : 106,17 $ US + 18,58 $ de port, puis 8,89 $ de TPS/TVH et 53,09 $ de FRAIS D'IMPORTATION, soit
# +49,7 % au lieu de +14,975 % au Canada) : ce que coute un achat hors Canada.
#  - l'annonce relue (getItem) donne ses frais d'importation (eBay les calcule pour le Canada) : on prend ceux-la, + la taxe
#    percue a part (TAXE_IMPORT, 7,13 % dans sa commande) ;
#  - relue sans frais d'importation (le vendeur expedie lui-meme) : les taxes comme au Canada ;
#  - pas encore relue (resultat de recherche seulement) : IMPORT_DEFAUT, prudent (sa commande).
def _env_pct(nom, defaut):
    try:
        return float(os.environ.get(nom, defaut)) / 100
    except ValueError:
        return float(defaut) / 100


TAXE_IMPORT = _env_pct("LR_TAXE_IMPORT", "7.13")
IMPORT_DEFAUT = _env_pct("LR_IMPORT_DEFAUT", "49.7")

# 24 nov 2026 (audit des calculs ; Mathieu : « ce sont les tarifs, on doit en tenir compte. Renseigne-toi ») : verifie aux
# sources officielles, lues ce jour-la.
#  - Tarif des douanes du Canada 2026, chapitre 49 : le numero 4911.91.00.30 nomme les « cartes a collectionner » (cartes
#    de baseball, de hockey, de football et similaires) ;
#  - Finances Canada, liste en vigueur le 8 septembre 2026 (Decret de surtaxe visant les Etats-Unis (2026)) : le numero
#    4911.91.00 est a 50 % ;
#  - ASFC, Avis des douanes 26-23 : la surtaxe vise aussi les achats personnels, SANS montant minimum ; elle se calcule
#    sur la valeur de la marchandise (le prix, pas le port) et la TPS se calcule sur la valeur + la surtaxe.
# Sa commande du 8 novembre le confirme au cent : 53,09 = 50 % de 106,17 (le prix seul) ; 8,89 = 5 % de (106,17 + 18,58 +
# 53,09). Avant : +49,7 % de (prix + port) pour toute carte hors Canada pas encore relue. C'etait juste pour SA commande
# (un port de 15 % du total), mais 8 points trop bas pour une carte chere au port gratuit (+57,5 %) et deux fois trop
# haut pour une carte de 10 $ au port de 20 $. Maintenant : la surtaxe sur le PRIX, la taxe sur le tout.
# Non mesure (une seule commande, au Quebec) : eBay y a percu la TPS seule (pas la TVQ) ; dans une province a TVH, la
# loi fait percevoir la TVH. Si la surtaxe est levee : LR_SURTAXE_US=0 sur Render, ou la veille (veille_ebay) la suit
# d'elle-meme des que 15 annonces relues donnent un autre taux.
SURTAXE_US = _env_pct("LR_SURTAXE_US", "50")
TPS_IMPORT = _env_pct("LR_TPS_IMPORT", "5")
PROV_TVH = ("ON", "NS", "NB", "NL", "PE")


def etranger(x, pays=None):
    """Hors du pays de l'acheteur (Canada par defaut ; « _pays » : celui de l'acheteur, pose par l'ecran Deals)."""
    x = x or {}
    lieu = str(x.get("lieu") or "").strip().upper()
    return bool(lieu) and lieu != str(pays or x.get("_pays") or "CA").upper()


# 8 nov 2026 (Mathieu : « prioriser les deals canadiens pour un Canadien et americains pour un Americain, a cause des tarifs
# douaniers ») : un acheteur aux Etats-Unis paie la taxe de vente de son Etat (environ 7 %) sur un achat americain, et des
# frais d'importation sur une carte venue du Canada (estimes : eBay ne nous les donne que pour un acheteur canadien)
# 24 nov 2026 (audit des calculs avant le lancement) : la taxe d'un achat au Canada etait celle du QUEBEC (14,975 %) pour TOUT
# le monde : le « Total » d'une carte montre a un acheteur de l'Alberta (5 %) etait gonfle de pres de 10 %, celui d'un
# Ontarien (13 %) de 2 %. La taxe suit maintenant la province de l'acheteur (reglage « province », choisi dans Mes deals ›
# J'achete depuis). Sans province : le Quebec, comme avant. Taux de 2026 (TPS ou TVH + taxe provinciale ; taxtips.ca, revise
# le 28 aout 2026 ; la Nouvelle-Ecosse est a 14 % depuis le 1er avril 2025).
TAXES_PROVINCE = {"AB": 5.0, "BC": 12.0, "MB": 12.0, "NB": 15.0, "NL": 15.0, "NS": 14.0, "NT": 5.0, "NU": 5.0, "ON": 13.0,
                  "PE": 15.0, "QC": 14.975, "SK": 11.0, "YT": 5.0}


def taxe_province(prov=None):
    """La taxe de vente (fraction) d'un achat livre dans cette province ; province inconnue ou vide : TAXE_ACHAT (Quebec)."""
    k = str(prov or "").strip().upper()
    return round(TAXES_PROVINCE[k] / 100, 5) if k in TAXES_PROVINCE else TAXE_ACHAT


TAXE_US = _env_pct("LR_TAXE_US", "7")
IMPORT_US = _env_pct("LR_IMPORT_US", "15")
PAYS = ("CA", "US")


def taxe_import(prov=None):
    """La taxe percue a l'importation (fraction) : la TVH dans une province a TVH, la TPS (5 %) ailleurs."""
    k = str(prov or "").strip().upper()
    return round(TAXES_PROVINCE[k] / 100, 5) if k in PROV_TVH else TPS_IMPORT


def _port_de(x):
    port = x.get("port_cad") if x.get("port_cad") is not None else x.get("port")
    try:
        return max(0.0, float(port_eff(port)))
    except (TypeError, ValueError):
        return PORT_INCONNU


def _total_de(x):
    """Le total (prix + port) d'une annonce, ou 0 s'il n'est pas connu."""
    try:
        t = float(x.get("total") or 0)
        if t <= 0 and x.get("prix_cad"):
            t = float(x["prix_cad"]) + _port_de(x)
        return max(0.0, t)
    except (TypeError, ValueError):
        return 0.0


def _taux_import(x):
    """Les frais d'importation d'une annonce hors Canada -> (s, plat). s : la surtaxe en fraction du PRIX de la carte
    (annonce relue : ce qu'eBay a facture, 0 si le vendeur expedie lui-meme ; pas relue, aux Etats-Unis : SURTAXE_US).
    plat : des frais lus dont on ne connait que la part du total. (None, None) : inconnu."""
    if x.get("import_lu"):
        if x.get("import_taux") is not None:
            try:
                return max(0.0, min(1.0, float(x["import_taux"]))), None
            except (TypeError, ValueError):
                pass
        pct = _pct_import(x)
        if pct <= 0:
            return 0.0, None
        try:
            imp = float(x.get("import_cad") or 0)
            if imp > 0:
                if x.get("import_pct"):                       # garde avec le deal : le prix du moment de la lecture
                    prix0 = imp / float(x["import_pct"]) - float(x.get("port_cad") or x.get("port") or 0)
                else:
                    prix0 = float(x.get("prix_cad") or 0)
                if prix0 > 0 and 0.02 <= imp / prix0 <= 1.0:
                    return round(imp / prix0, 4), None
        except (TypeError, ValueError, ZeroDivisionError):
            pass
        return None, pct
    if str(x.get("lieu") or "").strip().upper() == "US":
        return SURTAXE_US, None
    return None, None


def _frac_import(total, port, s, t):
    """Surtaxe et taxe en fraction du total (prix + port) : la surtaxe sur le prix seul, la taxe sur le tout."""
    return (1 + t) * (total + s * max(0.0, total - port)) / total - 1


def _total_max(budget, port, s, t):
    """Le plus haut total (prix + port) dont la facture, surtaxe et taxe comprises, tient dans « budget »."""
    tot = (budget + (1 + t) * s * port) / ((1 + t) * (1 + s))
    return tot if tot > port else budget / (1 + t)


def taxe_de(x, pays=None, total=None, valeur=None):
    """Les taxes et frais sur l'achat d'une annonce (fraction du prix + port) pour un acheteur au Canada (la taxe de sa
    province ; hors Canada, la surtaxe et la taxe d'importation) ou aux Etats-Unis (pays="US"). Un chiffre deja calcule
    (« taxe ») est garde. Hors Canada, la fraction depend du prix (la surtaxe ne touche pas le port) : elle est calculee
    pour « total » s'il est donne, sinon pour le plus haut prix payable de « valeur » (ou de la valeur d'un encan : la
    mise max), sinon pour le total de l'annonce."""
    x = x or {}
    pays = pays or x.get("_pays")
    if pays and str(pays).upper() == "US":
        lieu = str(x.get("lieu") or "").strip().upper()
        return TAXE_US if not lieu or lieu == "US" else round(TAXE_US + IMPORT_US, 4)
    if x.get("taxe") is not None:
        try:
            return float(x["taxe"])
        except (TypeError, ValueError):
            pass
    chez_moi = taxe_province(x.get("_prov")) if x.get("_prov") else TAXE_ACHAT      # 24 nov 2026 : la province de l'acheteur
    if not etranger(x):
        return chez_moi
    s, plat = _taux_import(x)
    t = taxe_import(x.get("_prov"))
    if plat is not None:
        return round(plat + t * (1 + plat), 4)
    if s is None:
        return IMPORT_DEFAUT
    if s <= 0:
        return chez_moi                                   # relue, sans frais d'importation : le vendeur expedie lui-meme
    port, tot = _port_de(x), 0.0
    try:
        if total is not None:
            tot = float(total)
        else:
            v = valeur if valeur is not None else (x.get("valeur") if x.get("encan") else None)
            b = _budget(v) if v else 0.0
            tot = _total_max(b, port, s, t) if b > 0 else _total_de(x)
    except (TypeError, ValueError):
        tot = 0.0
    if tot <= 0:
        return IMPORT_DEFAUT                              # ni prix ni valeur : le chiffre prudent
    return round(_frac_import(tot, port, s, t), 4)


def _pct_import(a):
    """Les frais d'importation en fraction de (prix + port), au moment de la lecture (ils suivent le prix)."""
    if a.get("import_pct") is not None:
        try:
            return float(a["import_pct"])
        except (TypeError, ValueError):
            return 0.0
    try:
        imp = float(a.get("import_cad") or 0)
        sub = float(a.get("total") or ((a.get("prix_cad") or 0) + (a.get("port_cad") or a.get("port") or 0)))
    except (TypeError, ValueError):
        return 0.0
    return round(imp / sub, 4) if imp > 0 and sub > 0 else 0.0


def achat(a):
    """Ce qu'une annonce lue dit de l'achat (lieu, frais d'importation) : a garder avec le deal. Les frais d'une annonce
    relue (getItem) ne sont pas effaces par un simple resultat de recherche (qui ne les donne pas)."""
    a = a or {}
    out = {}
    if a.get("lieu"):
        out["lieu"] = a["lieu"]
    if a.get("import_lu"):
        out.update(import_lu=True, import_cad=a.get("import_cad"), import_pct=_pct_import(a), taxe=None)
        s, _ = _taux_import(a)                               # 24 nov 2026 : la surtaxe en fraction du PRIX (elle suit la mise)
        if s is not None:
            out["import_taux"] = s
    return out


def cout_achat(total, taxe=None):
    """Ce que tu paies vraiment pour un total (mise ou prix + port) : les taxes (et frais d'importation) comprises."""
    try:
        return round(float(total or 0) * (1 + (TAXE_ACHAT if taxe is None else float(taxe))), 2)
    except (TypeError, ValueError):
        return 0.0


def prix_max(valeur, profit_min=None, min_dollars=None, taxe=None):
    """Le plus a payer (port compris, AVANT les taxes de l'achat) pour une carte qui se revend « valeur » et garder
    profit_min de profit (sur ce que tu paies, taxes comprises), et au moins min_dollars, apres les frais eBay et l'envoi."""
    try:
        v = float(valeur or 0)
    except (TypeError, ValueError):
        return 0.0
    if v <= 0:
        return 0.0
    return _budget(v, profit_min, min_dollars) / (1 + (TAXE_ACHAT if taxe is None else float(taxe)))


def _budget(valeur, profit_min=None, min_dollars=None):
    """Ce que tu peux payer EN TOUT (taxes et frais d'importation compris) pour garder le profit voulu a la revente."""
    try:
        v = float(valeur or 0)
    except (TypeError, ValueError):
        return 0.0
    if v <= 0:
        return 0.0
    p = PROFIT_MIN if profit_min is None else float(profit_min)
    dm = PROFIT_MIN_D if min_dollars is None else float(min_dollars)
    net = net_revente(v)
    return max(0.0, min(net / (1 + p), net - dm))
RATIO_PRES = 0.85                # 27 oct 2026 : « a surveiller » = 70 a 85 % de la valeur (jamais affiche comme un deal)
PAR_TOUR_ENCANS = 30             # 26 oct 2026 (Mathieu : « aucune enchere se terminant ? ») : 30 recherches d encans par heure
VERSION = 4                      # 27 oct 2026 : valeur SURE (numeros speciaux, recence, coherence), vendeur, etat (v4)
ENCAN_SUIVI_H = 120              # 29 oct 2026 (Mathieu : « deux jours avant les encheres, chez Savage, Remi, CF31, Slab Sharks,
                                 # DC Sports… plusieurs cartes sont supposees sortir dans les deals ») : leurs encans de 5 jours et moins
PAGES_FIXE_SUIVIS = 3
PAGES_SUIVIS = 10                # et jusqu'a 10 pages de 200 encans par groupe de vendeurs (2 000)
# 7 nov 2026 (Mathieu : « pour les deals on peut reduire a 24 h pour les autres places que Remi, CF31 et Savage ; aussi il
# faut au moins que la carte ait une enchere pour etre consideree a 24 h et moins ») : les encans de ces 3 vendeurs : 5 jours
# (ENCAN_SUIVI_H), sans condition ; tous les autres (Slab Sharks compris) : 24 h et moins, avec au moins une mise
ENCAN_H = 24                     # avant : 48 h (26 oct) ; 6 h au tout debut
VENDEURS_LONGS = ("savage.cards", "remi-card-trader", "cf31_sports_cards")
MISES_MIN = 1
ENCAN_VERIF_H = 6                # une recherche de ventes ciblee pour un encan : seulement s'il finit dans 6 h (la mise monte)
# 13 nov 2026 (Mathieu : la Caufield Emerald Surge 1/10 PSA 8 a 115 $, les ventes autour de 1 000 $, fin dans moins de 48 h,
# pas dans nos deals) : un encan RARE (auto ou patch /25 et moins, ou un 1/1), chez n'importe quel vendeur, est admis et
# verifie jusqu'a 72 h de la fin, meme sans mise : ces cartes-la sont trop rares pour attendre les 24 dernieres heures
ENCAN_RARE_H = 72
PAGES_ENCANS = 3                 # flux d'encans : jusqu'a 3 pages de 200 (les plus proches de la fin d'abord)
PAR_TOUR = 20                    # requetes prix fixe par tour (les plus recentes d'abord) : la liste entiere en 6 h
FRAICHEUR_S = 3600
_verrou = threading.Lock()
_ETAT = {"en_cours": False}


# 29 oct 2026 (Mathieu : « quand je vais voir mes deals a jour ? c'est un probleme de pas savoir, pour l'admin ») :
# l'admin voit ou en est le tour (etape, progression, fin estimee) et quand vient le prochain.
ETAPES = {"revue": (1, "Deals revus sur eBay"), "flux": (2, "Vendeurs suivis et flux"), "encans": (3, "Encans par joueur"),
          "chasser": (4, "Prix fixe par joueur")}


def _progres(etape=None, detail=None):
    if etape:
        _ETAT["etape"] = etape
    _ETAT["detail"] = detail


def _chemin():
    import comptes
    return os.path.join(comptes.DONNEES, "deals_globaux.json")


_VERROU_F = {}


def _prendre_tour():
    """29 oct 2026 (« il ne faut plus que cela arrive ») : un seul chasseur a la fois sur le disque, meme si deux
    processus tournent (mise a jour Render : l'ancien et le nouveau serveur se chevauchent quelques minutes)."""
    try:
        import fcntl
    except ImportError:                       # Windows (PC) : un seul processus
        return True
    try:
        f = open(_chemin() + ".verrou", "a+")
        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        try:
            f.close()
        except Exception:
            pass
        return False
    _VERROU_F["f"] = f
    return True


def _rendre_tour():
    f = _VERROU_F.pop("f", None)
    if f:
        try:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        except Exception:
            pass
        f.close()


def lire():
    try:
        with open(_chemin(), encoding="utf-8") as f:
            return json.load(f) or {}
    except (OSError, ValueError):
        return {}


_LU = {"cle": None, "d": {}}


def lire_vite():
    """28 oct 2026 (Mathieu : « c'est tres lent de changer de page ») : LECTURE SEULE (ne pas modifier le resultat).
    Le fichier des deals (plusieurs Mo) n'est relu que s'il a change : l'ecran Deals le lisait 4 fois par appel."""
    try:
        st = os.stat(_chemin())
    except OSError:
        return {}
    cle = (st.st_mtime_ns, st.st_size)
    if _LU["cle"] != cle:
        _LU.update(cle=cle, d=lire())
    return _LU["d"]


def _ecrire(d):
    """31 oct 2026 (Mathieu : « doit faire 1 min que ca load », « Server error ») : le fichier (plusieurs Mo) est reecrit
    aux 30 s pendant un tour ; chaque ecran le relisait alors en entier (lire_vite voyait un fichier change) et le petit
    serveur saturait. Maintenant ce qu'on vient d'ecrire devient tout de suite la copie en memoire : aucune relecture.
    Ecriture compacte (sans espaces) : un fichier plus petit, plus vite ecrit et lu."""
    tmp = _chemin() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, _chemin())
    try:
        st = os.stat(_chemin())
        _LU.update(cle=(st.st_mtime_ns, st.st_size), d=d)
    except OSError:
        pass


_VALIDES = {}
_BANNIS = {"mt": None, "s": set()}


def _bannis():
    # 28 oct 2026 (vitesse) : un seul coup d'oeil au fichier par seconde (avant : un par deal, ~1 900 par ecran)
    if time.time() - _BANNIS.get("vu", 0) < 1.0:
        return _BANNIS["s"]
    _BANNIS["vu"] = time.time()
    try:
        mt = os.path.getmtime(_chemin())
    except OSError:
        return _BANNIS["s"]
    if mt != _BANNIS["mt"]:
        d = lire_vite()
        _BANNIS.update(mt=mt, s=set(d.get("bannis") or []))
    return _BANNIS["s"]


def corriger(item_id, valeur, gain, total, source=None):
    """26 oct 2026 - la fenetre d'une annonce a recalcule sa valeur avec les ventes de la meme carte : pas assez de
    ventes, ou plus sous 70 % de la valeur, ou pas de profit -> retiree ; sinon sa valeur est mise a jour.
    13 nov 2026 (Mathieu : la Gretzky « ≈ 81 $ » sur la tuile, 4 vraies ventes a 67 $ dans la fiche) : la source suit
    (une valeur estimee devient une valeur de ventes reelles) et le profit aussi. -> {"trouve", "retire"}"""
    iid = str(item_id)
    d = lire()
    # 30 oct 2026 (Mathieu : « Stankoven : il y a des comps mais le dashboard ne le montre pas ») : l'encan d'un vendeur
    # suivi, garde sans valeur, prend la valeur que la fenetre vient de trouver (ventes reelles de la meme carte)
    # 6 nov 2026 (« les mises sont hautes vis-a-vis la mediane des last sold ») : et celui qui en avait une plus vieille
    if valeur and any(str(g.get("item_id")) == iid and g.get("valeur") != valeur for g in d.get("suivis") or []):
        with _verrou:
            d = lire()
            for g in d.get("suivis") or []:
                if str(g.get("item_id")) == iid:
                    g.update(valeur=valeur, mise_max=round(prix_max(valeur, taxe=taxe_de(g, valeur=valeur)) - port_eff(g.get("port")), 2))
            _ecrire(d)
    l = d.get("deals") or []
    x = next((g for g in l if str(g.get("item_id")) == iid), None)
    if not x:
        return {"trouve": False, "retire": False}
    with _verrou:
        d = lire()
        l = d.get("deals") or []
        retirer = not valeur or (gain is not None and gain <= 1) or (total and total > prix_max(valeur, taxe=taxe_de(x, valeur=valeur)) and not x.get("encan"))
        if not retirer:
            for g in l:
                if str(g.get("item_id")) == iid:
                    g.update(valeur=valeur, ratio=round(total / valeur, 3) if total else g.get("ratio"),
                             corrige_le=datetime.now(timezone.utc).isoformat(timespec="seconds"))
                    if source:
                        g["valeur_source"] = source
                    if gain is not None:
                        g["gain"] = gain
                    if g.get("encan"):          # 27 oct 2026 (revue) : la mise max suit la nouvelle valeur
                        g["mise_max"] = round(prix_max(valeur, taxe=taxe_de(g, valeur=valeur)) - port_eff(g.get("port")), 2)
                        if g["mise_max"] <= (g.get("total") or 0) - (g.get("port") or 0):
                            retirer = True
        if retirer:
            d["deals"] = [g for g in l if str(g.get("item_id")) != iid]
            _noter_retires(d, [iid])            # un tour de chasse deja commence ne le remettra pas
        _ecrire(d)
    return {"trouve": True, "retire": retirer}


RETIRES_JOURS = 7


def _noter_retires(d, ids):
    """27 oct 2026 (revue) : annonces retirees (vendues, corrigees, plus un deal) : elles ne reviennent ni dans la liste,
    ni dans « a surveiller », ni dans la liste de secours."""
    maint = datetime.now(timezone.utc)
    r = {k: v for k, v in (d.get("retires") or {}).items() if str(v) >= (maint - timedelta(days=RETIRES_JOURS)).isoformat()}
    for i in ids:
        r[str(i)] = maint.isoformat(timespec="seconds")
    d["retires"] = r
    return r


def bannir(item_id):
    """26 oct 2026 - « pas un deal » signale par l'admin : retire pour tout le monde."""
    with _verrou:
        d = lire()
        d["bannis"] = (list(d.get("bannis") or []) + [str(item_id)])[-3000:]
        d["deals"] = [x for x in d.get("deals") or [] if str(x.get("item_id")) != str(item_id)]
        _ecrire(d)
    return {"ok": True}


# 2 nov 2026 (Mathieu : « Beckett Sennecke Young Guns #701 » a -83 % : la photo montre la Young Guns CHECKLIST Sennecke /
# Catton, le titre ne le dit pas) : un deal a 50 % de sa valeur ou moins est verifie sur sa PHOTO (vision), une seule fois par
# annonce ; une autre carte (checklist, autre joueur, autre numero, autre version, gradee, reimpression, abimee) -> refuse.
PHOTO_RATIO = 0.50
_PHOTOS = {}


def _chemin_photos():
    return os.path.join(os.path.dirname(_chemin()), "deals_photos.json")


def photo_refusee(item_id, photo, titre, attendu=None):
    """True si la photo montre une autre carte. Pas de verdict (pas de cle, budget) -> False (le deal reste)."""
    k = str(item_id or "")
    if not k or not photo:
        return False
    with _verrou:
        if not _PHOTOS:
            try:
                with open(_chemin_photos(), encoding="utf-8") as f:
                    _PHOTOS.update(json.load(f) or {})
            except (OSError, ValueError):
                _PHOTOS["_"] = {}
        v = _PHOTOS.get(k)
    if v is None:
        try:
            import vision
            v = vision.verifier_deal(photo, titre, attendu)
        except Exception as e:
            print("Deals (photo) : " + repr(e), flush=True)
            v = None
        if v is None:
            return False
        v["le"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with _verrou:
            _PHOTOS[k] = v
            garder = dict(sorted(((a, b) for a, b in _PHOTOS.items() if a != "_"), key=lambda x: str(x[1].get("le") or ""))[-4000:])
            try:
                tmp = _chemin_photos() + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(garder, f, ensure_ascii=False)
                os.replace(tmp, _chemin_photos())
            except OSError:
                pass
        if not v.get("meme_carte"):
            print(f"Deals : photo refusee {k} ({v.get('probleme')}) {v.get('detail')}", flush=True)
    return not v.get("meme_carte", True)


def maj_prix(item_id, total, port=None, mises=None, fin=None, achat_=None, encan=None):
    """2 nov 2026 (Mathieu : « le prix doit updater dans les 2 affichages ») : la fiche d'une annonce lit eBay en direct ; ce
    prix remplace celui du deal garde (tuile et fiche disent la meme chose). Au-dessus de 70 % de la valeur -> il sort des
    deals. -> {"deal": x mis a jour | None, "retire": bool}"""
    k = str(item_id or "")
    if not k or not total:
        return {"deal": None, "retire": False}
    maint = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _verrou:
        d = lire()
        x = next((y for y in d.get("deals") or [] if str(y.get("item_id")) == k), None)
        sv = next((y for y in d.get("suivis") or [] if str(y.get("item_id")) == k), None)
        if not x and not sv:
            return {"deal": None, "retire": False}
        retire = False
        for y in (x, sv):
            if not y:
                continue
            y.update(total=round(float(total), 2), vu_le=maint, prix_lu_le=maint)
            if port is not None:
                y["port"] = port
            if mises is not None:
                y["mises"] = mises
            if fin:
                y["fin"] = fin
            if encan is not None:                        # 13 nov 2026 (Weber The Cup : encan a 183 $ garde « Buy now 91 $ »)
                y["encan"] = bool(encan)
            if achat_:
                y.update(achat_)                         # 8 nov 2026 : lieu et frais d'importation lus par la fiche
            if y.get("valeur"):
                y["ratio"] = round(y["total"] / y["valeur"], 3)
                if y.get("encan"):
                    y["mise_max"] = round(prix_max(y["valeur"], taxe=taxe_de(y, valeur=y["valeur"])) - port_eff(y.get("port")), 2)
        if x and x.get("valeur") and x["total"] > prix_max(x["valeur"], taxe=taxe_de(x, valeur=x["valeur"])):
            d["deals"] = [y for y in d.get("deals") or [] if str(y.get("item_id")) != k]
            _noter_retires(d, [k])
            retire = True
        _ecrire(d)
    return {"deal": None if retire else x, "retire": retire}


REVALIDE_V = 17                  # 16 (7 nov) : le sport de tous les deals refait (Ace Bailey « hockey ») ; (approx : cartes similaires, 7 nov) 15 (7 nov) : saisons voisines, Exquisite, hits 365 j ; 14 (7 nov) : inscriptions a part ; 13 (7 nov) : port 10 $ / 20 $ ; 12 (7 nov) : frais reels (14,9 % de prix + port) ; 11 (7 nov) : 15 $ de profit au moins, taxes de l'achat ; 10 (6 nov) : mises max refaites sur TOUS les deals gardes ; 9 (6 nov) : prix max a 30 % de profit net (avant : 70 % de la valeur) ; 2 : « checklist » ; 3 : Bowman U = football ; 4 : la F1 ; 5 : « Beckett » prenom (pas gradee) ; 6 : Signature Materials ; 7 : « Draft » ; 8 : « Beam Team » (4 nov)


def _revalider_un(x):
    """La valeur d'un deal / encan suivi, refaite avec ses ventes gardees de LA MEME carte seulement. -> x (mis a jour),
    ou None si ce n'est plus un deal (deals) / x sans valeur (suivis)."""
    import cartes_match
    vs = [v for v in x.get("vendues") or [] if v.get("prix")]
    if not vs:
        return x
    cib = cartes_match.cible_titre(x.get("titre") or "")
    bons = [v for v in vs if not cartes_match.raisons_refus(cib, v.get("titre") or "")]
    if len(bons) == len(vs):
        return x
    m, _pv = valeur_sure(sans_doublons(bons), x.get("titre") or "")
    if m and (age_ventes(_pv) is None or age_ventes(_pv) > JOURS_FRAIS):
        m = None                                     # 26 nov 2026 : plus aucune vente de 45 jours ou moins
    if not m or not x.get("total") or x["total"] > prix_max(m, taxe=taxe_de(x, valeur=m)):
        return None
    x.update(valeur=m, vendues=bons, ratio=round(x["total"] / m, 3))
    if x.get("encan"):
        x["mise_max"] = round(prix_max(m, taxe=taxe_de(x, valeur=m)) - port_eff(x.get("port")), 2)
    return x


def a_jour(x):
    """6 nov 2026 (Mathieu : « mettre a jour les max bid dans ma watchlist au plus vite et dans les deals », une Hughes
    Young Guns a 74 $ de mise max sur la tuile, 43 $ dans sa fiche) : un deal garde avant la regle des 30 % gardait sa
    vieille mise max. -> une copie avec la valeur jamais au-dessus de la mediane des 3 dernieres ventes gardees (la meme
    regle que valeur_sure) et la mise max refaite avec la regle d'aujourd'hui (prix_max, moins le port)."""
    if not x.get("valeur"):
        return x
    y = dict(x)
    vs = sorted([v for v in y.get("vendues") or [] if v.get("prix")], key=lambda v: str(v.get("le") or ""), reverse=True)[:3]
    if len(vs) == 3:
        try:
            m3 = statistics.median(float(v["prix"]) for v in vs)
        except (TypeError, ValueError):
            m3 = None
        if m3 and m3 < float(y["valeur"]) - 0.5:
            y["valeur"] = round(m3, 2)
            if y.get("total"):
                y["ratio"] = round(float(y["total"]) / y["valeur"], 3)
    if y.get("encan"):
        y["mise_max"] = round(prix_max(y["valeur"], taxe=taxe_de(y, valeur=y["valeur"])) - port_eff(y.get("port")), 2)
    return y


def reestimer_approx(max_n=400):
    """17 nov 2026 (Mathieu : la Misa Blue PMG /50 « estimee 627 $ » avec des cartes similaires, alors que ses vraies ventes
    existent : « PMG » et « Precious Gems » n'etaient pas reconnus, la recherche exigeait « Skybox ») : chaque deal ou encan
    suivi qui n'a qu'une valeur ESTIMEE (cartes similaires, autre saison) est rejuge avec nos archives (le blitz SoldComps les
    remplit) et la recherche corrigee deja en cache : ses vraies ventes trouvees -> sa vraie valeur. Aucun appel."""
    import cartes_match
    import vendues
    with _verrou:
        d = lire()
        cibles = [x for cle in ("deals", "suivis") for x in (d.get(cle) or [])
                  if x.get("valeur") and x.get("valeur_source") in ("approx", "autre_saison", "autre_note")][:max_n]
    trouves = {}
    for x in cibles:
        try:
            cib = cartes_match.cible_titre(x.get("titre") or "")
            q = (cartes_match.requete_ebay(cib) or "").strip()
            base = list(vendues.en_cache(q) or []) + list(vendues.archives(cib, jours=JOURS_MAX_HITS) or [])
            va = valeur_ou_saison(x, base, [], cib=cib) if base else None
            # une vraie valeur, ou une estimation refaite avec de meilleures ventes (la Misa : 627 $ -> 285 $, ses vraies ventes)
            if va and (va[1] in ("vendues", "echange", "unique") or abs(float(va[0]) - float(x["valeur"])) >= 0.05 * float(x["valeur"])):
                trouves[str(x.get("item_id"))] = va
        except Exception as e:
            print("Reestimer (approx) : " + repr(e)[:160], flush=True)
    if not trouves:
        return 0
    maint_ = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _verrou:
        d = lire()
        n = 0
        for cle in ("deals", "suivis"):
            for g in d.get(cle) or []:
                va = trouves.get(str(g.get("item_id")))
                if va and g.get("valeur_source") in ("approx", "autre_saison", "autre_note"):
                    g.pop("gain", None)
                    g.update(valeur=va[0], n=va[2], vendues=va[3], valeur_source=va[1], corrige_le=maint_,
                             mise_max=round(prix_max(va[0], taxe=taxe_de(g, valeur=va[0])) - port_eff(g.get("port")), 2))
                    n += 1
        _ecrire(d)
    _VALIDES.clear()
    print(f"Deals : {n} valeurs estimees remplacees par leurs vraies ventes", flush=True)
    return n


def revalider_produits():
    """31 oct 2026 (une Bedard « 08-09 UD Retro » PSA 10 a -59 %, « vaut 908 $ » = les ventes de SA Young Guns de base ;
    la fiche, elle, disait 282 $) : une seule fois apres la mise a jour, les deals et les encans suivis gardes sont rejuges
    avec la regle « meme produit » (cartes_match.raisons_refus). Les faux deals disparaissent tout de suite."""
    with _verrou:
        d = lire()
        if d.get("revalide_v") == REVALIDE_V:
            return {"fait": False}
        n_d, n_s = 0, 0
        garde_ = []
        for x in d.get("deals") or []:
            y = _revalider_un(x)
            if y is None:
                n_d += 1
            else:
                garde_.append(y)
        d["deals"] = garde_
        if (d.get("secours") or {}).get("deals"):
            d["secours"]["deals"] = [y for y in (_revalider_un(x) for x in d["secours"]["deals"]) if y is not None]
        for x in d.get("suivis") or []:
            if x.get("valeur") and _revalider_un(x) is None:
                for k in ("valeur", "n", "vendues", "mise_max"):
                    x.pop(k, None)
                n_s += 1
        # 6 nov 2026 : la valeur et la mise max refaites avec la regle des 30 % (une valeur changee est datee : la
        # watchlist la reprend) ; un prix fixe qui ne laisse plus ce profit sort des deals
        maint_ = datetime.now(timezone.utc).isoformat(timespec="seconds")
        for cle in ("deals", "suivis", "pres"):
            l2 = []
            for x in d.get(cle) or []:
                y = a_jour(x)
                if y.get("valeur") and x.get("valeur") and abs(float(y["valeur"]) - float(x["valeur"])) >= 0.5:
                    y["corrige_le"] = maint_
                if cle == "deals" and not y.get("encan") and y.get("total") and y.get("valeur") and y["total"] > prix_max(y["valeur"], taxe=taxe_de(y, valeur=y["valeur"])):
                    n_d += 1
                    continue
                l2.append(y)
            d[cle] = l2
        import sports
        for l in (d.get("deals") or [], d.get("suivis") or [], d.get("pres") or []):
            for x in l:
                x["sport"] = sports.detecter(x.get("titre") or "", defaut=x.get("sport"))       # 7 nov : tous (Ace Bailey)
        d["revalide_v"] = REVALIDE_V
        _ecrire(d)
    _VALIDES.clear()
    print(f"Deals : revalides (meme produit) : {n_d} deals retires, {n_s} encans suivis sans valeur", flush=True)
    return {"fait": True, "deals_retires": n_d, "suivis": n_s}


def _rejuger(x):
    """27 oct 2026 (Mathieu : « les users doivent TOUJOURS voir quelque chose ») : un deal d'une version d'avant n'est
    plus efface d'un coup ; il est rejuge avec les regles d'aujourd'hui sur ses ventes gardees. S'il passe, il reste."""
    import cartes_match
    if cartes_match.abimee(x.get("titre") or ""):
        return False
    m, _pv = valeur_sure(sans_doublons([v for v in x.get("vendues") or [] if v.get("prix")]), x.get("titre") or "")
    if not m or not x.get("total") or x["total"] > prix_max(m, taxe=taxe_de(x, valeur=m)):
        return False
    x.update(valeur=m, ratio=round(x["total"] / m, 3), v=VERSION)
    if x.get("encan"):
        x["mise_max"] = round(prix_max(m, taxe=taxe_de(x, valeur=m)) - port_eff(x.get("port")), 2)
    return True


def valide(x):
    """La carte passe-t-elle les regles ACTUELLES du filtre ? (une ancienne version est rejugee, pas effacee)."""
    import cartes_match
    if str(x.get("item_id")) in _bannis():
        return False
    k = (x.get("item_id"), x.get("q"), x.get("titre"))
    if int(x.get("v") or 0) < VERSION:
        kr = ("rejuge",) + k                   # 4 nov 2026 (vitesse) : un refus n'est plus recalcule a chaque ecran
        if _VALIDES.get(kr) is False:
            return False
        if not _rejuger(x):
            _VALIDES[kr] = False
            return False
    if k not in _VALIDES:
        if len(_VALIDES) > 8000:               # la plus vieille moitie, pas tout d'un coup
            for z in list(_VALIDES)[:4000]:
                _VALIDES.pop(z, None)
        _VALIDES[k] = not x.get("q") or not cartes_match.raisons_refus(cartes_match.cible(x["q"]), x.get("titre") or "")
    return _VALIDES[k]


def requetes():
    """Les cartes que les acheteurs cherchent : recrues des produits du catalogue, joueurs les plus demandes d'abord."""
    import catalogue
    import valeurs
    dem = (valeurs._charger() or {}).get("joueurs") or {}
    out = []
    for p in catalogue.liste():
        try:
            prod = catalogue.charger(p["id"])
        except Exception:
            continue
        nom = str(prod.get("nom") or "")
        insert = "young guns" if "series" in nom.lower() or "extended" in nom.lower() else \
                 "future watch" if "sp authentic" in nom.lower() else "rookie"
        for c in prod.get("cartes") or []:
            if not c.get("recrue") or not c.get("joueur"):
                continue
            j = str(c["joueur"]).split("/")[0].strip()
            out.append({"q": f"{j} {insert}", "joueur": j, "sport": prod.get("sport") or "hockey",
                        "poids": float(dem.get(j) or 1.0)})
    vus, uniq = set(), []
    for r in sorted(out, key=lambda x: -x["poids"]):
        if r["q"].lower() not in vus:
            vus.add(r["q"].lower())
            uniq.append(r)
    uniq = uniq[:110]
    # 28 oct 2026 (Mathieu : « les deals sont presque juste des Future Watch et des Young Guns ; ou sont les auto patch de
    # veterans ou de legendes ? ») : les veterans et les legendes aussi, en autos et en patchs, intercales avec les recrues
    # (1 pour 1) : le meme nombre de recherches par heure, mieux reparties
    ved = []
    for j in VEDETTES:
        for genre in ("auto", "patch"):
            q = f"{j} {genre}"
            if q.lower() not in vus:
                vus.add(q.lower())
                ved.append({"q": q, "joueur": j, "sport": "hockey", "poids": float(dem.get(j) or 1.0), "vedette": True})
    mix, i, k = [], 0, 0
    while i < len(uniq) or k < len(ved):         # 29 oct : 2 vedettes pour 1 recrue (les flux couvrent deja les recrues)
        mix += ved[k:k + 2]
        k += 2
        mix += uniq[i:i + 1]
        i += 1
    return mix[:260]


# 28 oct 2026 : veterans et legendes de la LNH dont les autos et patchs se vendent bien (noms seulement, rien d'autre)
_VEDETTES_28 = ["Wayne Gretzky", "Mario Lemieux", "Sidney Crosby", "Connor McDavid", "Alex Ovechkin", "Patrick Roy", "Bobby Orr",
            "Jaromir Jagr", "Steve Yzerman", "Joe Sakic", "Nathan MacKinnon", "Auston Matthews", "Cale Makar", "Carey Price",
            "Mark Messier", "Guy Lafleur", "Martin Brodeur", "Nikita Kucherov", "Leon Draisaitl", "Nicklas Lidstrom",
            "Gordie Howe", "Teemu Selanne", "Evgeni Malkin", "Jack Hughes", "Cole Caufield", "Nick Suzuki", "Mike Bossy",
            "Jean Beliveau", "Ray Bourque", "Marc-Andre Fleury"]
# 29 oct 2026 (Mathieu : « des legendes puis des veterans aux deuxieme, troisieme, quatrieme annee ») : plus de legendes,
# les vedettes d'aujourd'hui et les jeunes de 2e a 4e annee (plus des recrues de l'annee : les flux les couvrent deja)
_LEGENDES_29 = ["Maurice Richard", "Bobby Hull", "Brett Hull", "Pavel Bure", "Peter Forsberg", "Ken Dryden", "Dominik Hasek",
                "Eric Lindros", "Paul Kariya", "Phil Esposito", "Luc Robitaille", "Mats Sundin", "Henrik Lundqvist", "Patrick Kane",
                "Jonathan Toews", "Marcel Dionne", "Bryan Trottier", "Denis Savard", "Pierre Turgeon", "Vincent Lecavalier"]
_ETOILES_29 = ["Kirill Kaprizov", "Quinn Hughes", "David Pastrnak", "Jason Robertson", "Mitch Marner", "William Nylander",
               "Igor Shesterkin", "Brady Tkachuk", "Matthew Tkachuk", "Jack Eichel", "Elias Pettersson", "Tim Stutzle"]
_JEUNES_29 = ["Connor Bedard", "Macklin Celebrini", "Matvei Michkov", "Adam Fantilli", "Lane Hutson", "Leo Carlsson",
              "Logan Cooley", "Cutter Gauthier", "Will Smith", "Luke Hughes", "Wyatt Johnston", "Juraj Slafkovsky",
              "Mason McTavish", "Matty Beniers", "Moritz Seider", "Lucas Raymond", "Owen Power", "Shane Wright"]


def _intercaler(*listes):
    out, vus = [], set()
    for k in range(max(len(x) for x in listes)):
        for l in listes:
            if k < len(l) and l[k].lower() not in vus:
                vus.add(l[k].lower())
                out.append(l[k])
    return out


VEDETTES = _intercaler(_VEDETTES_28, _JEUNES_29, _LEGENDES_29, _ETOILES_29)


PORT_INCONNU = 15.0              # 27 oct 2026 : port non affiche (calcule a l'adresse) -> on compte 15 $ pour ne pas surestimer le deal


def port_eff(port):
    """3 nov 2026 (revue) : le port pour les calculs : inconnu -> PORT_INCONNU, comme le total (avant : 0 dans la mise max,
    15 $ dans le total : la mise max etait surestimee de 15 $ quand le port n'etait pas affiche)."""
    return PORT_INCONNU if port is None else (port or 0)


def _total(a):
    port = a.get("port_cad")
    return round((a.get("prix_cad") or 0) + (PORT_INCONNU if port is None and a.get("prix_cad") else (port or 0)), 2)


_RE_ITEM = re.compile(r"/itm/(?:[^/?#]*/)?(\d{9,14})")


def cle_vente(v):
    """Ce qui identifie UNE vente : son numero d'item eBay (dans le lien), sinon son titre et sa date."""
    m = _RE_ITEM.search(str(v.get("url") or ""))
    if m:
        return "i" + m.group(1)
    if v.get("item_id") or v.get("cle"):
        return "i" + str(v.get("item_id") or v.get("cle"))
    return "t" + " ".join(str(v.get("titre") or "").lower().split()) + "|" + str(v.get("le") or "")[:10]


def sans_doublons(ventes):
    """26 nov 2026, 21 h 18 (Mathieu, la fiche Gabe Perreault Ice Premieres Patch /25 : chaque vente montree DEUX fois, et une
    mise max de 31 $ tiree d'une seule vraie vente ; son « oui » aux 3 regles a 21 h 21). Une vente ne compte qu'une fois, meme
    si elle nous arrive par deux recherches (le prix converti differe de quelques sous, le lien aussi) : le meme numero d'item,
    ou le meme titre vendu le meme jour a 3 % pres."""
    vus, par_jour, out = set(), {}, []
    for v in ventes or []:
        if not v.get("prix"):
            continue
        k = cle_vente(v)
        if k[0] == "i" and k in vus:                 # le meme numero d'item ; sans numero, c'est le prix du meme jour qui tranche
            continue
        t = " ".join(str(v.get("titre") or "").lower().split()) + "|" + str(v.get("le") or "")[:10]
        try:
            px = float(v["prix"])
        except (TypeError, ValueError):
            continue
        if any(abs(px - q) <= 0.03 * max(px, q) for q in par_jour.get(t, ())):
            continue
        vus.add(k)
        par_jour.setdefault(t, []).append(px)
        out.append(v)
    return out


def memes_ventes(cib, ventes):
    """Les ventes de la MEME carte (sans doublons : une vente vue par deux recherches ne compte qu'une fois)."""
    import cartes_match
    return [v for v in sans_doublons(ventes) if not cartes_match.raisons_refus(cib, v.get("titre") or "")]


# 27 oct 2026 (Mathieu : « quand on va etre live, je veux pas que les utilisateurs aient de faux deals ou de faux prix »)
# Une valeur ne sert a juger un deal que si elle est SURE :
#   - les numeros speciaux (1/99, 99/99, 1/1) ne comparent jamais une copie ordinaire ;
#   - les ventes recentes d'abord (60 jours si on en a 3), et la tendance : si les 3 dernieres ventes sont plus basses,
#     c'est elles qui comptent (une recrue qui baisse) ;
#   - 3 ventes au moins, ou 2 ventes recentes (45 jours) qui se ressemblent (ecart de 35 % au plus) ;
#   - des ventes coherentes entre elles : trop d'ecart = on ne sait pas -> pas de deal.
MIN_VENTES_SURES = 3
JOURS_RECENTS = 60
JOURS_MAX = 90                   # 27 oct 2026 : comme le dit la page Support (« les 90 derniers jours »)
JOURS_MAX_HITS = 365              # 7 nov 2026 (une Reinhart Exquisite Endorsements Auto /50 a 19 $ chez CF31, sans valeur : une
                                 # seule vente en 180 jours) : un hit (auto, patch, /99 et moins) se vend rarement ; ses ventes
                                 # d'un an comptent (la valeur reste la plus basse : mediane, puis les 3 dernieres) ; avant : 180


def _jours(v, maint=None):
    try:
        d = datetime.fromisoformat(str(v.get("le"))[:10])
    except ValueError:
        return 999
    return ((maint or datetime.now()).replace(tzinfo=None) - d).days


# 14 nov 2026 (Mathieu : « Matthew Knies echange en debut de saison a Columbus ; la valeur de ses cartes a drastiquement
# diminue ; SlabIQ aurait du le capter ») : apres un changement d'equipe (indice_joueurs.detecter_echange), les ventes
# d'AVANT ne disent plus ce que la carte vaut. Assez de ventes depuis (2) : seulement elles. Sinon les ventes d'avant
# comptent moins : 70 % s'il a quitte Toronto ou Montreal (Knies -50 %, Robertson -47 % dans nos ventes), 90 % pour un autre
# changement (plus d'ecart, sans sens net) ; arrive a Toronto ou Montreal : telles quelles (elles sous-estiment : prudent).
ECHANGE_FACTEURS = {"baisse": 0.70, "neutre": 0.90, "hausse": 1.0}


def echange_carte(titre):
    """Le changement d'equipe recent du joueur d'un titre (indice_joueurs) ; None sinon (ou si l'indice est illisible)."""
    if not titre:
        return None
    try:
        import indice_joueurs
        return indice_joueurs.echange_titre(titre)
    except Exception:
        return None


def ventes_echange(pv, ex):
    """Les ventes d'avant le changement d'equipe ramenees a leur facteur (copies marquees _ech, prix_reel garde)."""
    f = ECHANGE_FACTEURS.get((ex or {}).get("sens"), 0.9)
    if not ex or f >= 1:
        return list(pv)
    le = str(ex.get("le") or "")
    return [v if v.get("_ech") or not v.get("prix") or str(v.get("le") or "")[:10] >= le
            else {**v, "prix": round(float(v["prix"]) * f, 2), "prix_reel": v["prix"], "_ech": f} for v in pv]


# 20 nov 2026 (Mathieu : « la pastille Trop cher doit absolument etre calculee avec les last comps, avec notre ponderation plus
# elevee aux ventes plus recentes, et ensuite le prix est la mediane ») : la reference de l'analyse de prix de l'inventaire =
# la MEDIANE PONDEREE par la recence des ventes de la carte : chaque vente pese 0,5 ^ (son age / la demi-vie) ; les prix
# aberrants (moins du tiers ou plus du triple de la mediane, mediane_robuste) sont ecartes d'abord. La demi-vie : celle que le
# banc de validation a adoptee (banc.recette « demi_vie »), sinon 15 jours (une vente d'il y a 15 jours pese moitie moins
# qu'une vente d'aujourd'hui, une de 30 jours un quart).
# 20 nov 2026 (outils/banc_valeur.py : 27 436 tests sur 10 395 cartes ; la verite = la mediane des ventes des 14 jours suivants) :
# a +/- 25 %, 15 jours bat 30 jours (+0,28 pt, IC 95 % [+0,08 ; +0,49]) et la mediane simple de 90 jours (+0,92 pt) ; 10 a 15
# jours forment un plateau (5 et 20 jours : moins bien). Le biais aussi baisse (+0,3 % contre +2,9 % pour la mediane simple).
DEMI_VIE_COMPS = 15


def demi_vie_comps():
    try:
        import banc
        return float(banc.recette().get("demi_vie") or DEMI_VIE_COMPS)
    except Exception:
        return float(DEMI_VIE_COMPS)


def mediane_recente(ventes, demi_vie=None, maint=None):
    """La mediane ponderee par la recence de [{prix, le}] (voir plus haut), ou None."""
    import cartes_match
    pv = [v for v in ventes or [] if v.get("prix")]
    if not pv:
        return None
    _m, garde = cartes_match.mediane_robuste([float(v["prix"]) for v in pv])
    if not garde:
        return None
    dv = float(demi_vie or demi_vie_comps())
    pw = sorted((float(v["prix"]), 0.5 ** (max(0, _jours(v, maint)) / dv)) for v in pv if garde[0] <= float(v["prix"]) <= garde[-1])
    tot = sum(w for _x, w in pw)
    if tot <= 0:
        return round(statistics.median(garde), 2)
    acc = 0.0
    for x, w in pw:
        acc += w
        if acc >= tot / 2 - 1e-12:
            return round(x, 2)
    return round(pw[-1][0], 2)


def valeur_sure(pv, titre_annonce=""):
    """(valeur, ventes retenues) ou (None, raison). Un joueur qui vient de changer d'equipe : voir ECHANGE_FACTEURS."""
    ex = echange_carte(titre_annonce)
    if not ex:
        return _valeur_sure0(pv, titre_annonce)
    le = str(ex.get("le") or "")
    apres = [v for v in pv if str(v.get("le") or "")[:10] >= le]
    if len(apres) >= 2:
        r = _valeur_sure0(apres, titre_annonce)
        if r[0] is not None:
            return r
    return _valeur_sure0(ventes_echange(pv, ex), titre_annonce)


def _valeur_sure0(pv, titre_annonce=""):
    """(valeur, ventes retenues) ou (None, raison)."""
    import cartes_match
    if not cartes_match.serie_speciale(titre_annonce):
        pv = [v for v in pv if not cartes_match.serie_speciale(v.get("titre") or "")]
    pv = [v for v in pv if not cartes_match.abimee(v.get("titre") or "")]
    # 27 oct 2026 (revue) : jamais des ventes trop vieilles : 90 jours, 180 pour un hit (numerotee /99 ou moins, auto,
    # patch : ca se vend moins souvent)
    jm = JOURS_MAX
    if titre_annonce:
        dc = cartes_match.decoder(titre_annonce)
        if dc.get("auto") or dc.get("patch") or (dc.get("serie") and dc["serie"] <= 99):
            jm = JOURS_MAX_HITS
    # 10 nov 2026 (banc de validation) : la recette gagnante du backtest quotidien (banc.recette) remplace les reglages
    try:
        import banc
        rc = banc.recette()
    except Exception:
        rc = {}
    ms, jr = int(rc.get("min_sures") or MIN_VENTES_SURES), int(rc.get("jours_recents") or JOURS_RECENTS)
    if jm == JOURS_MAX and rc.get("jours_max"):
        jm = int(rc["jours_max"])
    pv = [v for v in pv if _jours(v) <= jm]
    recentes = [v for v in pv if _jours(v) <= jr]
    if len(recentes) >= ms:
        pv = recentes
    if len(pv) < 2:
        return None, "pas assez de ventes"
    prix = sorted(float(v["prix"]) for v in pv)
    if len(pv) == 2:
        # 7 nov 2026 (une Nazar Future Watch Auto Inscribed : 2 ventes a 500 $ il y a 7 mois) : un hit se vend rarement ;
        # ses 2 ventes d'un an comptent, la plus basse moins 10 % si elles ont plus de 45 jours
        vieilles = any(_jours(v) > 45 for v in pv)
        if prix[1] > prix[0] * 1.35 or (vieilles and jm != JOURS_MAX_HITS):
            return None, "2 ventes trop differentes ou trop vieilles"
        return round(prix[0] * (0.9 if vieilles else 1), 2), pv          # 2 ventes : la plus basse
    m, garde = cartes_match.mediane_robuste(prix)
    if len(garde) < ms:
        return None, "ventes trop dispersees"
    if len(garde) >= 4:
        q1, _q2, q3 = statistics.quantiles(garde, n=4)
    if len(garde) >= 4 and (q3 - q1) > max(0.9 * m, 3.0):      # 3 $ : une carte a 1-3 $ varie toujours un peu
        return None, "ventes trop dispersees"
    if len(garde) == 3 and garde[-1] > garde[0] * 2.5:
        return None, "ventes trop dispersees"
    if rc.get("demi_vie"):                       # 10 nov 2026 : la recette du banc ponderee par la recence
        pw = sorted((float(v["prix"]), 0.5 ** (_jours(v) / float(rc["demi_vie"]))) for v in pv if garde[0] <= float(v["prix"]) <= garde[-1])
        tot, acc = sum(w for _x, w in pw), 0.0
        for x, w in pw:
            acc += w
            if acc >= tot / 2:
                m = x
                break
    dernieres = sorted(pv, key=lambda v: str(v.get("le") or ""), reverse=True)[:3]
    if len(dernieres) == 3 and rc.get("dernieres3", True):
        m = min(m, statistics.median(float(v["prix"]) for v in dernieres))
    return round(m, 2), pv


def _annonces_permis():
    return os.environ.get("LR_PRIX_ANNONCES") == "1"


# 26 nov 2026, 19 h 16 – 20 h 03 (Mathieu, deux fiches du Radar : la Josh Doan O-Pee-Chee Platinum Rookie Auto Violet Pixels /65
# annoncee 128 $ alors que LE MEME titre, du meme vendeur, s'etait vendu 26 $ le 5 nov ; la Porter Martone Team Canada Juniors
# Auto Patch /175 annoncee 356 $ alors que le meme titre s'etait vendu 83 $ le 19 nov : « c'est inacceptable » ; « mets une
# regle pour ne plus que ca arrive »). Les ventes etaient dans nos archives, mais sous une AUTRE recherche (« josh doan rookie
# auto », « porter martone ») que celle de la carte, et une vente sous le tiers de la mediane est ecartee comme aberrante.
# LA REGLE : quand le meme titre exact (le meme vendeur qui remet sa carte en vente) s'est deja vendu dans les 60 derniers
# jours, n'importe ou dans nos archives du joueur, la valeur ne DEPASSE PAS cette derniere vente, et la fiche la montre en
# premier. Mesure avant de livrer (2 500 ventes recentes cachees, 323 cas ou le meme titre s'etait deja vendu) : annonces
# 1,5 fois trop hautes 6,2 % -> 3,8 % ; justes a +/- 25 % : 57 % -> 53 % (on annonce plus souvent trop bas : le prix de la
# prudence). Trois regles plus larges ont ete essayees et REJETEES par le meme banc : « la derniere vente basse fixe la
# valeur » (la vente suivante remonte 9 fois sur 10), « toutes les ventes du joueur » et un tri assoupli (annee, numero).
MEME_TITRE_J = 60
_MEME = {}                           # joueur -> (heure, {titre normalise: [(date, prix, cle, photo, url)]})
_MEME_S = 30 * 60
_verrou_meme = threading.Lock()


def _titre_exact(t):
    return " ".join(str(t or "").lower().split())


ARCHIVES_J = 90                      # ce qu'on relit des archives d'un joueur (le meme titre : 60 jours ; les ventes recentes : 90)
RECHERCHE_VIEILLE_J = 30             # la recherche de la carte n'a aucune vente depuis 30 jours : on ajoute nos autres ventes du joueur


def _archives_joueur(cib, maint=None):
    """Nos ventes des ARCHIVES_J derniers jours pour ce joueur, toutes recherches (« q » commence par son nom) :
    [(date, prix, cle, photo, lien, titre)], la plus vieille d'abord. [] si le joueur est inconnu ou la base occupee."""
    import cartes_match
    j = cartes_match.norm((cib or {}).get("joueur") or "")
    if len(j.split()) < 2:
        return []
    t = time.time()
    with _verrou_meme:
        e = _MEME.get(j)
    if e and t - e[0] <= _MEME_S:
        return e[1]
    par = {}
    try:
        import sqlite3
        import base_ventes
        depuis = ((maint or datetime.now()) - timedelta(days=ARCHIVES_J)).strftime("%Y-%m-%d")
        c = base_ventes._cx()
        try:
            # 16 dec 2026 (p224 : cette requete prenait 23 s sur la fiche d'un deal) : avec l'index (q, le), la date se lit dans
            # l'index, et SQLite ne va plus chercher sur le disque chaque vieille vente du joueur (base_ventes.index_joueur_*)
            ix = (" INDEXED BY " + base_ventes.INDEX_Q_LE) if base_ventes.index_joueur_present() else ""
            sql = "SELECT cle, prix, le, photo, url, titre FROM ventes{} WHERE q >= ? AND q < ? AND le >= ?"
            try:
                lus = c.execute(sql.format(ix), (j, j + "{", depuis)).fetchall()
            except sqlite3.OperationalError as ex:           # la base a ete remplacee par une copie sans l'index : comme avant
                if not ix or "no such index" not in str(ex):
                    raise
                base_ventes._INDEX_VU.clear()
                lus = c.execute(sql.format(""), (j, j + "{", depuis)).fetchall()
            for cle, prix, le, photo, url, tv in lus:
                if prix and prix > 0:
                    par[str(cle)] = (str(le)[:10], float(prix), str(cle), photo, url, tv)
        finally:
            c.close()
    except Exception as ex:                      # sqlite3.Error, base absente : les regles se taisent
        print("Deals (archives du joueur) : " + repr(ex)[:120], flush=True)
        return []
    lignes = sorted(par.values())
    with _verrou_meme:
        if len(_MEME) > 250:
            _MEME.clear()
        _MEME[j] = (t, lignes)
    return lignes


def _ventes_meme_titre(a, cib, maint=None):
    """Les ventes du MEME titre exact que l'annonce, dans nos archives du joueur, depuis MEME_TITRE_J jours : la plus recente
    en dernier. [] si le titre est trop court, le joueur inconnu ou la base occupee : jamais d'attente, jamais d'erreur."""
    titre = _titre_exact(a.get("titre"))
    if len(titre) < 20 or (a.get("sport") or "hockey") != "hockey":
        return []
    depuis = ((maint or datetime.now()) - timedelta(days=MEME_TITRE_J)).strftime("%Y-%m-%d")
    moi = str(a.get("item_id") or "")
    return [v[:5] for v in _archives_joueur(cib, maint) if v[0] >= depuis and v[2] != moi and _titre_exact(v[5]) == titre]


def avec_ventes_du_joueur(a, cib, pv, maint=None):
    """26 nov 2026, 21 h 18 (Mathieu, la fiche Matvei Michkov Credentials Debut Ticket Access Auto /99 : « mise max 70 $ [...]
    explique-moi ou est le profit » ; son « oui » a 21 h 21). La valeur (127 $) venait de 8 ventes de fevrier a aout : la
    recherche de la carte n'avait rien lu de plus recent, alors que nos archives du meme joueur, sous d'autres recherches,
    avaient 143 $ (14 nov), 59 $ (15 oct) et 83 $ (8 oct). Quand la recherche de la carte n'a aucune vente depuis
    RECHERCHE_VIEILLE_J jours, on y AJOUTE nos autres ventes de la meme carte, plus recentes que sa derniere (le meme tri :
    cartes_match). Refait sur la copie des archives : valeur 127 $ -> 83 $, mise max 70 $ -> 45 $."""
    pv = list(pv or [])
    if (a.get("sport") or "hockey") != "hockey":
        return pv
    try:
        dernier = max((str(v.get("le") or "")[:10] for v in pv), default="")
        limite = ((maint or datetime.now()) - timedelta(days=RECHERCHE_VIEILLE_J)).strftime("%Y-%m-%d")
        if dernier >= limite:
            return pv
        moi = str(a.get("item_id") or "")
        plus = [{"titre": tv, "prix": prix, "le": le, "photo": photo, "url": url, "item_id": cle, "_arch": True}
                for le, prix, cle, photo, url, tv in _archives_joueur(cib, maint) if le > dernier and cle != moi]
        return memes_ventes(cib, pv + plus) if plus else pv
    except Exception as ex:
        print("Deals (ventes du joueur) : " + repr(ex)[:120], flush=True)
        return pv


SOURCES_SURES = ("vendues", "echange")


def fraiche(va, maint=None):
    """26 nov 2026, 21 h 21 (son « oui ») : pas de mise max ni de profit si la vente comparable la plus recente a plus de
    JOURS_FRAIS (45) jours. Le chasseur l'appliquait deja a ses deals (18 nov) ; pas les encans suivis (Savage, Remi...), ni la
    fiche, ni la watchlist : la Michkov etait un encan suivi. Mesure (1 500 ventes cachees) : une valeur dont la derniere vente
    a plus de 30 jours est 1,5 fois trop haute 21 % du temps, contre 9 % sinon. -> la valeur, ou None si elle est perimee."""
    if not va or not va[0]:
        return va
    # La regle vise une valeur ANNONCEE comme sure (« Se vend X $ », la mediane des ventes de la carte). Les valeurs dites
    # « Estimé » (une autre saison, une vente unique d'une carte rare, une autre note, une carte similaire) gardent leurs
    # propres regles, decidees par Mathieu avec leur rabais de prudence : la Luke Hughes Honorable Numbers /43 (16 nov), la
    # Kaprizov The Cup /35 chez Remi (14 nov : « oui go »), les saisons voisines (7 nov).
    if len(va) > 1 and va[1] not in SOURCES_SURES:
        return va
    # ... et les 2 ventes d'un an d'une carte rare (auto, patch, /99 et moins), deja comptees a la plus basse moins 10 %
    # (7 nov, la Nazar Future Watch Auto Inscribed). La Perreault du 26 nov n'en etait pas : c'etait UNE vente vue deux fois.
    if len(va) > 2 and va[2] == 2:
        return va
    return va if any(_jours(v, maint) <= JOURS_FRAIS for v in ((va[3] if len(va) > 3 else None) or [])) else None


def age_ventes(ventes, maint=None):
    """L'age (en jours) de la vente la plus recente, ou None."""
    return min((_jours(v, maint) for v in ventes or [] if v.get("le")), default=None)


def plafonner_meme_titre(a, va, cib=None, maint=None):
    """La valeur d'une annonce (le resultat de valeur_annonce et des autres) ne depasse pas la derniere vente du meme titre
    exact (60 jours) ; cette vente passe en tete des ventes montrees, marquee « meme »."""
    if not va or not va[0]:
        return va
    try:
        import cartes_match
        cib = cib or cartes_match.cible_titre(a.get("titre") or "")
        memes = _ventes_meme_titre(a, cib, maint)
    except Exception as ex:
        print("Deals (meme titre) : " + repr(ex)[:120], flush=True)
        return va
    if not memes:
        return va
    le, prix, cle, photo, url = memes[-1]
    if prix >= va[0]:
        return va
    montrees = list(va[3] or []) if len(va) > 3 else []
    if montrees and montrees[0].get("meme"):
        return va
    moi = {"titre": a.get("titre"), "le": le, "photo": photo, "url": url, "prix": prix, "meme": True}
    reste = [v for v in montrees if not (str(v.get("le") or "")[:10] == le and abs(float(v.get("prix") or 0) - prix) < 0.01)]
    return (round(prix, 2),) + tuple(va[1:3]) + ([moi] + reste[:5],) + tuple(va[4:])


def valeur_annonce(a, ventes, actives, cib=None):
    return plafonner_meme_titre(a, _valeur_annonce0(a, ventes, actives, cib=cib), cib=cib)


def _valeur_annonce0(a, ventes, actives, cib=None):
    """La valeur de LA carte d'une annonce : ventes de la meme carte, seulement si elle est SURE (valeur_sure) ; les
    autres annonces de la meme carte (moins 15 %) ne servent que de plafond. -> (valeur, source, n, ventes) ou None."""
    import cartes_match
    cib = cib or cartes_match.cible_titre(a.get("titre") or "")
    pv = avec_ventes_du_joueur(a, cib, memes_ventes(cib, ventes))
    if len(pv) < 2:
        return None
    m, pv = valeur_sure(pv, a.get("titre") or "")
    if m is None:
        return None
    # 10 nov 2026 (licence eBay §9.5) : les autres annonces ne plafonnent plus la valeur (un prix tire des annonces)
    pa = [_total(x) for x in actives or [] if x.get("item_id") != a.get("item_id")
          and not cartes_match.raisons_refus(cib, x.get("titre") or "")] if _annonces_permis() else []
    if len(pa) >= 3:
        m = min(m, cartes_match.mediane_robuste(pa)[0] * 0.85)
    pv.sort(key=lambda v: str(v.get("le") or ""), reverse=True)
    ech = any(v.get("_ech") for v in pv)              # 14 nov 2026 : des ventes d'avant un changement d'equipe, ramenees
    return round(m, 2), "echange" if ech else "vendues", len(pv), \
        [{**{k: v.get(k) for k in ("titre", "le", "photo", "url")}, "prix": v.get("prix_reel") or v.get("prix")} for v in pv[:6]]


SAISONS_ECART = 2                # 7 nov 2026 : les saisons voisines (2 de chaque cote) pour une carte sans ventes
RABAIS_SAISON = 0.80             # une autre saison n'est pas la meme carte : 20 % de prudence


def saison(an):
    """2024 -> « 2024-25 »."""
    try:
        a = int(an)
    except (TypeError, ValueError):
        return None
    return f"{a}-{(a + 1) % 100:02d}"


_AN_RC = {}


def annee_recrue(joueur):
    """L'annee de debut (2024 pour 2024-25) de la saison recrue LNH d'un joueur (sa 1re saison avec des matchs), ou None."""
    j = str(joueur or "").strip().lower()
    if not j:
        return None
    if j in _AN_RC:
        return _AN_RC[j]
    r = None
    try:
        import demande_legale
        J = (demande_legale.lire() or {}).get("joueurs") or {}
        e = J.get(j.title()) or next((v for k, v in J.items() if k.lower() == j), None) or {}
        s = sorted(int(x["s"]) for x in ((e.get("nhl") or {}).get("par_saison") or []) if x.get("l") == "NHL" and x.get("s") and (x.get("gp") or 0) > 0)
        r = s[0] // 10000 if s else None
    except Exception:
        r = None
    if len(_AN_RC) > 5000:
        _AN_RC.clear()
    _AN_RC[j] = r
    return r


def valeur_autre_saison(a, ventes, cib=None):
    """7 nov 2026 (Mathieu : la Ron Francis « 2024-25 UD Clear Cut Outburst Auto /25 », aucune vente ; seulement la 2023-24 :
    « mettre les annees a cote pour la meme carte, montrer les cartes similaires, mais dire a l'utilisateur qu'il n'y a pas
    de comp ») : la meme carte des saisons voisines (2 de chaque cote), jamais pour une recrue (la recrue d'une autre annee
    est une autre carte), seulement pour un hit, une vedette ou une vintage. Valeur prudente : la plus basse des medianes
    (de toutes ces ventes et des 3 dernieres), moins 20 %. -> (valeur, « autre_saison », n, ventes) ou None."""
    import cartes_match
    cib = cib or cartes_match.cible_titre(a.get("titre") or "")
    an = cib.get("annee")
    if not an or cib.get("rc") or cib.get("yg") or not _precieuse(cib):
        return None
    sans_an = dict(cib, annee=None)
    # 13 nov 2026 (Mathieu : Celebrini Stature Orange 2025-26 estimee avec ses Stature 2024-25 : « l'annee rookie vs non
    # rookie ; le prix change en maudit ») : une carte de son annee RECRUE ne sert jamais a estimer une autre annee (ni
    # l'inverse). On l'ecarte si le titre le dit (RC, Rookie, Young Guns) ou si c'est sa saison recrue dans la LNH.
    an_rc = annee_recrue(cib.get("joueur"))
    pv = []
    for v in memes_ventes(sans_an, ventes):
        av = cartes_match._decoder_memo(v.get("titre") or "")["annee"]
        if av and av != an and abs(int(av) - int(an)) <= SAISONS_ECART:
            cv = cartes_match.cible_titre(v.get("titre") or "")
            if cv.get("rc") or cv.get("yg") or (an_rc and int(av) == an_rc):
                continue
            pv.append(dict(v, saison=saison(av)))
    titre = a.get("titre") or ""
    if not cartes_match.serie_speciale(titre):
        pv = [v for v in pv if not cartes_match.serie_speciale(v.get("titre") or "")]
    pv = [v for v in pv if not cartes_match.abimee(v.get("titre") or "") and _jours(v) <= JOURS_MAX_HITS]
    if not pv:
        return None
    prix = sorted(float(v["prix"]) for v in pv)
    m = statistics.median(prix)
    if len(prix) >= 3:
        m = min(cartes_match.mediane_robuste(prix)[0] or m, m)
        dern = sorted(pv, key=lambda v: str(v.get("le") or ""), reverse=True)[:3]
        m = min(m, statistics.median(float(v["prix"]) for v in dern))
    pv.sort(key=lambda v: str(v.get("le") or ""), reverse=True)
    return (round(m * RABAIS_SAISON, 2), "autre_saison", len(pv),
            [{k: v.get(k) for k in ("titre", "prix", "le", "photo", "url", "saison")} for v in pv[:6]])


JOURS_FRAIS = 45                 # 18 nov 2026 : une valeur doit avoir au moins une vente de 45 jours ou moins
_VERIF_FORCE = {}                # le verificateur du tour (pour aller chercher les ventes d'aujourd'hui d'une valeur perimee)
RABAIS_APPROX = 0.75             # 7 nov 2026 : une carte SIMILAIRE n'est pas la carte : 25 % de prudence
_REFUS_DURS = ("autre joueur", "plusieurs joueurs", "lot", "checklist", "gradée", "pas gradée", "autre gradation", "autographe",
               "sans autographe", "patch", "sans patch", "inscription", "sans inscription", "pas le produit", "écartée")


def _mots_carte(cib):
    """Les mots qui disent quelle carte c'est (produit, insert, parallele), sans le joueur."""
    j = set((cib.get("joueur") or "").split())
    m = set(cib.get("ident") or ()) | {w for x in cib.get("mots") or [] for w in x.split()} | {w for x in cib.get("paralleles") or () for w in x.split()}
    return {w for w in m - j if len(w) >= 3 and not w.isdigit()}


def cible_large(cib):
    """La recherche des cartes SIMILAIRES : le joueur, le produit / l'insert, auto, patch, inscription ; sans l'annee, la
    numerotation ni le parallele (« ron francis clear cut auto »)."""
    j = [w for w in (cib.get("joueur") or "").split() if w]
    prod = [w for w in (cib.get("mots") or []) if w not in j][:2] or sorted(_mots_carte(cib))[:2]
    # 13 nov 2026 : toutes les notes (une carte rare gradee n'a presque jamais une vente de SA note ; valeur_approx les ramene)
    return dict(cib, mots=j + prod, paralleles=set(), serie=None, veut_serie=False, q_plus=[], ident=set(cib.get("ident") or ()),
                grade=None, veut_grade=False)


def valeur_inscr_plancher(a, ventes, cib=None):
    """8 nov 2026 (Mathieu : « la Poitras aurait du sortir », une SP Authentic Future Watch Auto INSCRIBED /999, 15 mises ;
    « les inscribed valent beaucoup plus ») : une carte avec inscription sans aucune vente avec inscription n'avait AUCUNE
    valeur (les ventes sans inscription etaient refusees, meme comme cartes similaires) -> pas un deal. Maintenant : les
    ventes de LA MEME carte sans inscription (seule difference) donnent un plancher (une inscription vaut plus, jamais
    moins), sans rabais. -> (valeur, « inscr_plancher », n, ventes) ou None."""
    import cartes_match
    cib = cib or cartes_match.cible_titre(a.get("titre") or "")
    if not cib.get("inscr") or cib.get("exclu") or not cib.get("joueur"):
        return None
    gard, vus = [], set()
    for v in ventes or []:
        t = v.get("titre") or ""
        k = v.get("url") or f"{t}|{v.get('le')}|{v.get('prix')}"
        if not v.get("prix") or k in vus or cartes_match.abimee(t) or _jours(v) > JOURS_MAX_HITS:
            continue
        vus.add(k)
        if cartes_match.raisons_refus(cib, t) == ["sans inscription"]:
            gard.append(v)
    if len(gard) < 2:
        return None
    gard.sort(key=lambda v: str(v.get("le") or ""), reverse=True)
    prix = [float(v["prix"]) for v in gard[:9]]
    m = cartes_match.mediane_robuste(prix)[0] if len(prix) >= 3 else statistics.median(prix)
    if not m:
        return None
    return (round(m, 2), "inscr_plancher", len(gard),
            [{**{k: v.get(k) for k in ("titre", "prix", "le", "photo", "url")}, "note": "sans inscription", "similaire": True} for v in gard[:6]])


_GRADES = ("gradée", "pas gradée", "autre gradation")
# 13 nov 2026 (Mathieu : une Caufield OPC Platinum Rookie Auto Emerald Surge /10 PSA 8 « doit absolument se retrouver dans nos
# deals ») : une carte rare gradee n'a presque jamais une vente de SA note ; une vente d'une autre note est ramenee a la
# sienne par ce bareme (part du prix d'une 10), plus 10 % de prudence. Brute : environ le prix d'une 8,5.
NOTE_PART = {10: 1.0, 9.5: 0.85, 9: 0.6, 8.5: 0.5, 8: 0.45, 7.5: 0.38, 7: 0.33, 6: 0.25}
BRUTE_PART = 0.5


def _part_note(g):
    if not g:
        return BRUTE_PART
    try:
        n = float(str(g.get("note") or "").replace(",", "."))
    except ValueError:
        return None
    if not n:
        return None
    return next((v for k, v in sorted(NOTE_PART.items(), reverse=True) if n >= k), 0.2)


# 19 nov 2026 (Mathieu : « compare les prix de la meme carte autour des memes dates en PSA, KSA, TAG, BGS ») : mesure sur
# nos ventes (meme carte, meme note, a 45 jours d'une PSA ; 1 357 paires) : une BGS se vend 84 % du prix PSA, TAG 79 %,
# SGC 62 %, CGC 56 %, KSA 40 %. Les petites compagnies (pas assez de ventes) : comme KSA.
PART_CIE = {"psa": 1.0, "bgs": 0.84, "beckett": 0.84, "tag": 0.79, "sgc": 0.62, "cgc": 0.56, "ksa": 0.40}
PART_CIE_AUTRES = 0.40


def _part_cie(g):
    if not g:
        return 1.0                       # une brute : sa part est dans BRUTE_PART (_part_note)
    return PART_CIE.get(str(g.get("cie") or "").lower(), PART_CIE_AUTRES)


def _facteur_note(g_cible, g_vente):
    """Ce qu'il faut multiplier le prix d'une vente (sa note, sa compagnie) pour l'avoir a la note de la carte ; None = inconnu."""
    import cartes_match
    if not g_cible and g_vente:                  # 22 nov 2026 (Mathieu) : une brute ne se compare jamais a un 9 ou un 10 ramene ;
        return 1.0 if cartes_match.grade_bas(g_vente) else None      # une vente sous 9 vaut une brute telle quelle
    p0, p1 = _part_note(g_cible), _part_note(g_vente)
    if not p0 or not p1:
        return None
    return min(3.0, max(0.3, (p0 * _part_cie(g_cible)) / (p1 * _part_cie(g_vente))))


AUTRE_NOTE_PRUDENCE = 0.90       # plusieurs ventes de LA carte, a une autre note ou compagnie
AUTRE_NOTE_PRUDENCE_1 = 0.80     # une seule


def valeur_autre_note(a, ventes, cib=None):
    """19 nov 2026 (Mathieu, la Jack Hughes The Cup Rookie Gear Auto Patch /24 PSA 9 : « pourquoi on la trouve pas ? » ; on
    l'estimait 1 838 $ avec des cartes semblables, alors qu'elle s'etait vendue 615 $ en BGS 9 le 5 nov.) : avant les cartes
    semblables, les ventes de LA MEME carte a une autre note ou chez une autre compagnie, ramenees a la note de la carte
    (NOTE_PART x PART_CIE). Un an (18 mois pour un hit /50 et moins) ; prudence 90 % (80 % pour une seule vente).
    -> (valeur, « autre_note », n, ventes) ou None."""
    import cartes_match
    cib = cib or cartes_match.cible_titre(a.get("titre") or "")
    titre = a.get("titre") or ""
    jmax = UNIQUE_JOURS_LARGE if (cib.get("serie") and cib["serie"] <= UNIQUE_SERIE_MAX_LARGE and (cib.get("auto") or cib.get("patch"))) else JOURS_MAX_HITS
    out, vus = [], set()
    for v in ventes or []:
        t = v.get("titre") or ""
        k = v.get("url") or f"{t}|{v.get('le')}|{v.get('prix')}"
        if not v.get("prix") or k in vus:
            continue
        vus.add(k)
        r = cartes_match.raisons_refus(cib, t)
        if not r or any(x not in _GRADES for x in r):
            continue                       # la meme note (deja vue ailleurs), ou pas la meme carte
        if _jours(v) > jmax or cartes_match.abimee(t) or (cartes_match.serie_speciale(t) and not cartes_match.serie_speciale(titre)):
            continue
        dv = cartes_match._decoder_memo(t)
        f = _facteur_note(cib.get("grade"), dv.get("grade"))
        if not f:
            continue
        g = dv.get("grade") or {}
        note = (f"{g.get('cie', '').upper()} {g.get('note') or ''}".strip() if g else "brute")
        out.append((float(v["prix"]) * f, dict(v, note=note, prix_ramene=round(float(v["prix"]) * f, 2))))
    if not out:
        return None
    prix = sorted(x[0] for x in out)
    m = cartes_match.mediane_robuste(prix)[0] if len(prix) >= 3 else statistics.median(prix)
    pru = AUTRE_NOTE_PRUDENCE if len(prix) >= 2 else AUTRE_NOTE_PRUDENCE_1
    vs = sorted((x[1] for x in out), key=lambda v: str(v.get("le") or ""), reverse=True)
    return (round(m * pru, 2), "autre_note", len(out),
            [{k: v.get(k) for k in ("titre", "prix", "le", "photo", "url", "note")} for v in vs[:6]])


def valeur_approx(a, ventes, cib=None):
    """(13 nov 2026) Sans assez de ventes de la meme note : une 2e passe accepte les autres notes, ramenees a celle de la
    carte (NOTE_PART), avec 10 % de prudence de plus."""
    import cartes_match
    cib = cib or cartes_match.cible_titre(a.get("titre") or "")
    return _valeur_approx(a, ventes, cib) or _valeur_approx(a, ventes, cib, notes=True)


def _valeur_approx(a, ventes, cib=None, notes=False):
    """7 nov 2026 (Mathieu : « regarde tous les no sales : on doit analyser les cartes similaires et donner un prix
    approximatif ») : aucune vente de LA carte (ni de ses saisons voisines) -> les ventes du MEME joueur, meme produit /
    insert, memes auto, patch, inscription et gradation, dont l'annee, la numerotation ou le parallele different. Le prix
    de chaque vente est ramene a la numerotation de la carte (plus rare : plus cher, borne), puis la mediane des plus
    ressemblantes, moins 25 %. Jamais pour une carte de base (un hit, une vedette ou une vintage seulement).
    -> (valeur, « approx », n, ventes) ou None."""
    import cartes_match
    cib = cib or cartes_match.cible_titre(a.get("titre") or "")
    pl = valeur_inscr_plancher(a, ventes, cib)          # 8 nov 2026 : une inscription sans ses ventes : la carte sans inscription
    if pl:
        return pl
    j = (cib.get("joueur") or "").split()
    if not j or not _precieuse(cib) or cib.get("exclu"):
        return None
    toks = _mots_carte(cib)
    if not toks:
        return None
    s0 = cib.get("serie")
    # 13 nov 2026 (Mathieu : « annee rookie vs non rookie ») : une carte de l'annee recrue n'est jamais « similaire » a une
    # carte d'une autre annee (et l'inverse) : RC / Rookie / Young Guns dans le titre, ou la saison recrue LNH du joueur
    an_rc = annee_recrue(cib.get("joueur"))
    est_rc = lambda c, an: (int(an) == an_rc) if (an_rc and an) else bool(c.get("rc") or c.get("yg"))
    rc0 = est_rc(cib, cib.get("annee"))
    out, vus = [], set()
    for v in ventes or []:
        t = v.get("titre") or ""
        k = v.get("url") or f"{t}|{v.get('le')}|{v.get('prix')}"
        if not v.get("prix") or k in vus:
            continue
        vus.add(k)
        nt = cartes_match.norm(t)
        if not cartes_match._a_mot(nt, j[-1]) or cartes_match.abimee(t) or _jours(v) > JOURS_MAX_HITS:
            continue
        # 16 nov 2026 (Luke Hughes comparee a des ventes de Jack Hughes) : un nom de famille partage (Hughes, Tkachuk, Sedin...)
        # -> le prenom doit y etre
        if len(j) >= 2 and not cartes_match._nom_unique(j[-1], " ".join(j)) and not cartes_match._a_mot(nt, j[0]):
            continue
        r = cartes_match.raisons_refus(cib, t)
        dv = cartes_match._decoder_memo(t)
        if dv.get("annee") and cib.get("annee") and dv["annee"] != cib["annee"] and est_rc(cartes_match.cible_titre(t), dv["annee"]) != rc0:
            continue                                      # une autre annee, et l'une des deux est l'annee recrue
        fg = 1.0
        if notes and any(x in _GRADES for x in r):
            f0 = _facteur_note(cib.get("grade"), dv.get("grade"))      # 19 nov 2026 : la note ET la compagnie
            if not f0:
                continue
            fg = min(2.5, f0) * 0.9
            r = [x for x in r if x not in _GRADES]
        if any(x.startswith(_REFUS_DURS) for x in r):
            continue
        sim = len(toks & set(nt.split())) / len(toks)
        if sim < 0.5:
            continue
        s1 = dv.get("serie")
        f = fg
        rare = bool(s0 and s0 <= 25)                           # 13 nov 2026 : /25 et moins, la rarete pese plus (Emerald /10)
        if s0 and s1:
            f *= min(3.0 if rare else 1.8, max(0.6, (s1 / s0) ** (0.4 if rare else 0.3)))   # /25 vs une vente /99 : x 1,5
        elif s0 and not s1:
            f *= 2.0 if rare else 1.3
        elif s1 and not s0:
            f *= 0.8
        gtxt = (f"{(dv.get('grade') or {}).get('cie', '').upper()} {(dv.get('grade') or {}).get('note', '')}".strip() or "brute") if fg != 1.0 else ""
        note = " · ".join(x for x in ((f"/{s1}" if s1 else ""), (saison(dv.get("annee")) if dv.get("annee") and dv.get("annee") != cib.get("annee") else ""), gtxt) if x)
        out.append((sim, float(v["prix"]) * f, dict(v, similaire=True, note=note or None, prix_ramene=round(float(v["prix"]) * f, 2))))
    if len(out) < 2:
        return None
    best = max(x[0] for x in out)
    sel = [x for x in out if x[0] >= best - 0.15]
    if len(sel) < 2:
        sel = sorted(out, key=lambda x: -x[0])[:2]
    prix = sorted(x[1] for x in sel)
    m = cartes_match.mediane_robuste(prix)[0] if len(prix) >= 3 else statistics.median(prix)
    ventes_s = sorted((x[2] for x in sel), key=lambda v: str(v.get("le") or ""), reverse=True)
    return (round(m * RABAIS_APPROX, 2), "approx", len(sel),
            [{k: v.get(k) for k in ("titre", "prix", "le", "photo", "url", "note", "similaire")} for v in ventes_s[:6]])


def valeur_ou_saison(a, ventes, actives, cib=None):
    """La valeur de la carte (ses propres ventes) ; sinon celle des saisons voisines (valeur_autre_saison), dite comme telle."""
    # 16 nov 2026 (Mathieu, Luke Hughes Honorable Numbers /43 : « faut pas que ca arrive, surtout quand on a les comps ») :
    # UNE vente de LA carte passe avant les cartes similaires
    return fraiche(valeur_annonce(a, ventes, actives, cib=cib)) or plafonner_meme_titre(a, valeur_autre_saison(a, ventes, cib=cib) or valeur_unique(a, ventes, cib=cib)
                                                                                        or valeur_autre_note(a, ventes, cib=cib) or valeur_approx(a, ventes, cib=cib), cib=cib)


UNIQUE_SERIE_MAX = 25            # 12 nov 2026 : une carte numerotee /25 ou moins...
UNIQUE_PRUDENCE = 0.75           # ... avec UNE seule vente d'un an : 75 % de cette vente, dite « estimee »
# 14 nov 2026 (Mathieu : la Kaprizov The Cup Scripted Swatches Auto Patch /35 chez Remi, une seule vente en 15 mois : « oui
# go ») : l'exception s'elargit aux autos et patchs /50 et moins, avec UNE vente jusqu'a 18 mois, a 60 % (plus vieille,
# plus de prudence). Toujours « estimee ».
UNIQUE_SERIE_MAX_LARGE = 50
UNIQUE_JOURS_LARGE = 548
UNIQUE_PRUDENCE_LARGE = 0.60
# 16 nov 2026 (Mathieu : la Luke Hughes Honorable Numbers /43 vendue 316 $ en fevrier, estimee 237 $) : une vente de LA carte
# dans l'annee (/50 et moins) vaut 80 % ; plus vieille (jusqu'a 18 mois), 65 %
UNIQUE_PRUDENCE_AN = 0.80
UNIQUE_PRUDENCE_VIEILLE = 0.65


def valeur_unique(a, ventes, cib=None):
    """12 nov 2026 (Mathieu : la Hasek Premier Focus Auto Gold /15 : 2 ventes en 9 mois, une seule retrouvee) : un hit tres
    rare (/25 et moins, auto ou patch) se vend parfois une fois par an. Sa seule vente de l'annee (meme carte, pas un numero
    special, pas abimee) donne une valeur PRUDENTE (75 %), toujours affichee « estimee ». -> (valeur, « unique », 1, [vente])."""
    import cartes_match
    cib = cib or cartes_match.cible_titre(a.get("titre") or "")
    if not (cib.get("serie") and cib["serie"] <= UNIQUE_SERIE_MAX_LARGE and (cib.get("auto") or cib.get("patch"))):
        return None
    titre = a.get("titre") or ""
    pv = [v for v in memes_ventes(cib, ventes) if _jours(v) <= UNIQUE_JOURS_LARGE and not cartes_match.abimee(v.get("titre") or "")
          and (cartes_match.serie_speciale(titre) or not cartes_match.serie_speciale(v.get("titre") or ""))]
    if len(pv) != 1:
        return None
    v = pv[0]
    pru = UNIQUE_PRUDENCE_AN if _jours(v) <= JOURS_MAX_HITS else UNIQUE_PRUDENCE_VIEILLE
    return round(float(v["prix"]) * pru, 2), "unique", 1, [{k: v.get(k) for k in ("titre", "prix", "le", "photo", "url")}]


def _diag(d, **k):
    """26 oct 2026 (Mathieu : « sommes-nous certains ? ») : ce que le chasseur a vraiment verifie, heure par heure."""
    h = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H")
    g = d.setdefault("diag", {})
    b = g.setdefault(h, {})
    for c, v in k.items():
        b[c] = b.get(c, 0) + v
    for c in sorted(g)[:-30]:
        g.pop(c, None)


def diagnostic(d=None):
    """Les 24 dernieres heures : recherches, annonces de la bonne carte, encans finissant dans 48 h, refus par raison."""
    d = d or lire()
    lim = (datetime.now(timezone.utc) - timedelta(hours=24)).strftime("%Y-%m-%dT%H")
    tot = {}
    for h, b in (d.get("diag") or {}).items():
        if h >= lim:
            for c, v in b.items():
                tot[c] = tot.get(c, 0) + v
    return tot


_BASSIN = {"b": None, "le": 0.0}
_verrou_bassin = threading.Lock()
BASSIN_PARTAGE_S = 90 * 60


def bassin_partage(neuf=False):
    """31 oct 2026 (Mathieu : « doit faire 1 min que ca load », « Server error ») : UN seul bassin en memoire pour tout le
    processus. Avant, chaque etape (tour, encans aux 15 min, fin d'encan...) rebatissait le sien : 150 000 ventes relues
    et indexees a chaque fois, parfois deux a la fois, et le petit serveur Render saturait (memoire et calcul).
    neuf=True (debut d'un tour) : rebati ; sinon celui de moins de 90 min sert."""
    with _verrou_bassin:
        b = _BASSIN["b"]
        if neuf or b is None or time.time() - _BASSIN["le"] > BASSIN_PARTAGE_S:
            _BASSIN["b"] = None                          # l'ancien libere avant de batir le nouveau (memoire)
            b = Bassin()
            _BASSIN.update(b=b, le=time.time())
        return b


class Bassin:
    """26 oct 2026 (Mathieu : « on doit trouver le maximum ») : TOUTES les ventes deja connues (base des ventes + cache
    SoldComps des 3 derniers jours), indexees par mot. La valeur d'une annonce se cherche dans toutes ces ventes, pas
    seulement dans celles de sa recherche : beaucoup plus d'annonces ont leurs 2 ventes de la meme carte, sans appel de plus.
    Memoire bornee : les MAX ventes les plus recentes des `jours` derniers jours, en tuples compacts."""
    MAX = 250000                     # 31 oct 2026 : serveur Standard (2 Go) : 250 000 ventes connues (~70 Mo)

    def __init__(self, jours=365, charger=True):     # 7 nov 2026 : un an (les hits ; toujours borne a MAX, les plus recentes d'abord)
        self.par_mot, self.vus, self.n = {}, set(), 0
        self.depuis = (datetime.now() - timedelta(days=jours)).strftime("%Y-%m-%d")
        if charger:
            self._charger()

    def ajouter(self, ventes):
        import cartes_match
        for v in ventes or []:
            if self.n >= self.MAX or not v.get("prix") or not v.get("titre") or str(v.get("le") or "9")[:10] < self.depuis:
                continue
            k = v.get("url") or f"{v['titre']}|{v.get('le')}|{v['prix']}"
            if k in self.vus:
                continue
            self.vus.add(k)
            self.n += 1
            if self.n % 500 == 0:
                time.sleep(0.004)            # 31 oct 2026 : plus souvent (les ecrans passent entre deux paquets)            # 28 oct 2026 (vitesse) : laisse respirer les requetes des utilisateurs (meme processus)
            tl = cartes_match._norm(v["titre"])     # sans la memoire de norm() : 150 000 titres vus une seule fois
            e = (" " + tl + " ", v["titre"], float(v["prix"]), v.get("le"), v.get("photo"), v.get("url"))
            for w in set(tl.split()):
                if len(w) >= 4 and w.isalpha():
                    self.par_mot.setdefault(w, []).append(e)

    def _charger(self):
        import sqlite3
        try:
            import vendues
            c = vendues._cx()
            try:
                # 31 oct 2026 : les 3 derniers jours seulement (comme dit plus haut), et on arrete une fois plein. Avant, TOUT
                # le cache etait relu (des milliers de lignes apres une grosse soiree) : minutes de calcul, serveur sature
                for (brut,) in c.execute("SELECT ventes FROM cache WHERE le >= ? ORDER BY le DESC", (time.time() - 3 * 86400,)):
                    if self.n >= self.MAX:
                        break
                    try:
                        self.ajouter(json.loads(brut))
                    except ValueError:
                        pass
            finally:
                c.close()
        except sqlite3.Error:
            pass
        try:
            import base_ventes
            c = base_ventes._cx()
            try:
                self.ajouter([{"titre": a, "prix": b, "le": cc, "photo": d, "url": e} for a, b, cc, d, e in
                              c.execute("SELECT titre, prix, le, photo, url FROM ventes WHERE le >= ? ORDER BY le DESC LIMIT ?",
                                        (self.depuis, self.MAX))])
            finally:
                c.close()
        except (sqlite3.Error, ImportError):
            pass

    def candidats(self, cib):
        """Les ventes qui ont le mot le plus rare du joueur et tous les mots exiges (ensuite raisons_refus garde la meme carte)."""
        mots = [m for m in (cib.get("joueur") or "").split() + list(cib.get("mots") or []) if len(m) >= 4 and m.isalpha()]
        if not mots:
            return []
        cle = min(mots, key=lambda m: len(self.par_mot.get(m, ())))
        req = [" " + w + " " for m in cib.get("mots") or [] for w in m.split() if len(w) >= 2]
        # meme carte : la plupart de ses mots d'identite (produit, insert), autographe et gradation pareils
        ident = [" " + w + " " for w in cib.get("ident") or ()]
        tol = len(ident) // 3
        auto, grade = bool(cib.get("auto")), bool(cib.get("grade") or cib.get("veut_grade"))
        out = []
        for tl, ti, p, le, ph, u in self.par_mot.get(cle, ()):
            if not all(w in tl for w in req):
                continue
            if ident and sum(1 for w in ident if w not in tl) > tol:
                continue
            if not auto and (" auto " in tl or "autograph" in tl):
                continue                                # vente d'une auto, notre carte n'en est pas une
            if not grade and _RE_GRADE_V.search(tl):
                continue
            out.append({"titre": ti, "prix": p, "le": le, "photo": ph, "url": u})
            if len(out) >= 300:                         # les plus recentes suffisent pour la mediane
                break
        return out


import re as _re
_RE_GRADE_V = _re.compile(r" (psa|bgs|sgc|cgc|beckett|csg|gma|isa|ags|mnt|tag|ksa|hga) ?\d")
VERIF_JOUR = 40                  # recherches SoldComps ciblees par jour pour confirmer une annonce prometteuse
PART_HITS = 0.85                 # 28 oct 2026 : la part gardee pour les hits (0,6 -> 0,85 : « encore juste des Young Guns » ; les YG ont deja leurs ventes connues)


def _minuit_mtl():
    """Le prochain minuit a Montreal (le budget SoldComps repart), en ISO."""
    try:
        from zoneinfo import ZoneInfo
        m = datetime.now(ZoneInfo("America/Toronto"))
    except Exception:
        return (datetime.now(timezone.utc) + timedelta(days=1)).replace(hour=4, minute=0, second=0, microsecond=0).isoformat()
    return (m + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0).isoformat()


def _jour_mtl():
    """(jour, heure decimale) a Montreal : le budget de verification suit la journee des acheteurs."""
    try:
        from zoneinfo import ZoneInfo
        m = datetime.now(ZoneInfo("America/Toronto"))
    except Exception:
        m = datetime.now(timezone.utc) - timedelta(hours=4)
    return m.strftime("%Y-%m-%d"), m.hour + m.minute / 60


def _verificateur(d, st, bassin):
    """Une annonce qui a l'air d'un deal mais sans 2 ventes connues de la MEME carte : une recherche SoldComps de CETTE
    carte (budget : LR_DEALS_VERIF_JOUR, 40 par jour par defaut), puis on la juge sur ses vraies ventes."""
    import cartes_match
    import vendues
    try:
        max_ = int(os.environ.get("LR_DEALS_VERIF_JOUR") or VERIF_JOUR)
    except ValueError:
        max_ = VERIF_JOUR
    max_ = vendues.budget_du_jour(max_)                # 3 nov 2026 : plus le jeudi (beaucoup d'encans finissent), meme total/semaine
    jour, heure = _jour_mtl()
    v = d.setdefault("verif", {})
    if v.get("jour") != jour:
        v.clear()
        v.update(jour=jour, n=0)
    # 28 oct 2026 (« vraiment tous les deals, pas juste Future Watch et Young Guns ») : le budget du jour (journee de
    # Montreal) est etale : il en reste toujours pour le soir, quand finissent la plupart des encans
    rythme = max_ * min(1.0, (heure + 4) / 24)
    faites = set()

    def f(cib, prio=False):
        q = (cartes_match.requete_ebay(cib) or "").strip()
        if not q or q in faites:
            return None
        # 29 oct 2026 : une carte deja verifiee (ventes en cache, 3 jours) ne coute rien : jamais bloquee par le budget
        # (avant : budget epuise = ses ventes connues ignorees, et le deal disparaissait au tour suivant)
        deja = vendues.en_cache(q)
        if deja is not None:
            faites.add(q)
            st["verifs_cache"] = st.get("verifs_cache", 0) + 1
            bassin.ajouter(deja)
            st["_dern_verif"] = {"q": q, "n": len(deja), "cache": True}
            return deja
        # 29 oct 2026 (Mathieu : « il ne faut plus que cela arrive », SoldComps 706 credits en 3 h) : le budget se compte
        # sur le compteur PERSISTANT de SoldComps (credits reels, partage, survit aux redemarrages et aux mises a jour),
        # plus sur un compteur en memoire qu'un redemarrage effacait
        if prio and prio_ok(heure):                # 30 oct 2026 : la reserve des 4 vendeurs prioritaires
            faites.add(q)
            r = vendues.rechercher(q, fond=True, usage="prio")
            if r.get("erreur"):
                k = _cle_erreur(r["erreur"])
                st[k] = st.get(k, 0) + 1
                return None
            st["prio_verifs"] = st.get("prio_verifs", 0) + 1
            st["_dern_verif"] = {"q": q, "n": len(r.get("ventes") or []), "cache": bool(r.get("cache"))}
            bassin.ajouter(r.get("ventes"))
            return r.get("ventes") or []
        if prio:
            # 31 oct 2026 (Mathieu : « que toutes les cartes des gros vendeurs soient TOUTES analysees avant de passer au
            # reste ») : la reserve est vide -> la carte prend le budget du chasseur, AVANT les autres cartes
            st["prio_budget"] = st.get("prio_budget", 0) + 1
        n_reel = vendues.utilises_aujourdhui("verif")
        if n_reel >= max_ or n_reel >= rythme:
            st["verif_budget"] = st.get("verif_budget", 0) + 1
            return None
        if prio:
            faites.add(q)
            r = vendues.rechercher(q, fond=True, usage="verif")
            if r.get("erreur"):
                k = _cle_erreur(r["erreur"])
                st[k] = st.get(k, 0) + 1
                return None
            if not r.get("cache"):
                v["n"] += 1
            st["prio_debord"] = st.get("prio_debord", 0) + 1
            st["_dern_verif"] = {"q": q, "n": len(r.get("ventes") or []), "cache": bool(r.get("cache"))}
            bassin.ajouter(r.get("ventes"))
            return r.get("ventes") or []
        # 28 oct 2026 : 60 % du budget du jour est garde pour les hits (autos, patchs, /99) : les Young Guns ont deja
        # beaucoup de ventes connues, les hits de veterans et de legendes ont besoin de la verification
        hit = _precieuse(cib)               # 29 oct : une Gretzky OPC PSA 8 compte comme un hit (pas la part des cartes ordinaires)
        if not hit and v.get("n_std", 0) >= max_ * (1 - PART_HITS):
            st["verif_budget"] = st.get("verif_budget", 0) + 1
            return None
        # 29 oct 2026 (Mathieu : « encore juste des callistes de Young Guns et de Future Watch ») : une auto Future Watch
        # est aussi un « hit » et mangeait le budget des hits. Les hits de RECRUES ont au plus 35 % du budget jusqu'a
        # 18 h (Montreal) : la moitie du budget reste aux veterans et aux legendes ; le soir, ce qui reste va a tous
        rec = hit and _recrue(cib)
        if rec and heure < 18 and v.get("n_rh", 0) >= max_ * PART_HITS_RECRUES:
            st["verif_budget_recrues"] = st.get("verif_budget_recrues", 0) + 1
            return None
        faites.add(q)
        r = vendues.rechercher(q, fond=True, usage="verif")
        if r.get("erreur"):
            k = _cle_erreur(r["erreur"])
            st[k] = st.get(k, 0) + 1
            return None
        if not r.get("cache"):
            v["n"] += 1
            if not hit:
                v["n_std"] = v.get("n_std", 0) + 1
            elif rec:
                v["n_rh"] = v.get("n_rh", 0) + 1
        if hit:
            st["hits_verifies"] = st.get("hits_verifies", 0) + 1
            if not rec:
                st["vedettes_verifiees"] = st.get("vedettes_verifiees", 0) + 1
        st["_dern_verif"] = {"q": q, "n": len(r.get("ventes") or []), "cache": bool(r.get("cache"))}
        st["verifs"] = st.get("verifs", 0) + 1
        bassin.ajouter(r.get("ventes"))
        return r.get("ventes") or []
    return f


PART_HITS_RECRUES = 0.35         # 29 oct 2026 : hits de recrues (auto Future Watch, YG patch...) : 35 % du budget avant 18 h
# 30 oct 2026 (Mathieu : « toutes les cartes de Savage n'ont pas de comp ») : une reserve de verifications SoldComps pour les
# 4 vendeurs prioritaires (Savage, Remi, CF31, Slab Sharks), cartes de 10 $ et plus, en plus des 40 du chasseur. Toujours
# sous le plafond total (LR_SOLDCOMPS_JOUR) ; compteur persistant a part (usage « prio »). LR_DEALS_VERIF_PRIO pour changer.
PRIO_VERIF_JOUR = 250
PRIO_MIN = 0.0                   # 31 oct 2026 : TOUTES les cartes des 4 vendeurs (les plus cheres d'abord) ; avant : 10 $ et plus
PRIO_SOIR = 0.20                 # 31 oct 2026 : plus de rythme : 80 % de la reserve tout de suite, 20 % gardes pour apres 16 h
PRIO_SOIR_H = 16


def prio_ok(heure=None):
    """La reserve des 4 vendeurs a encore de la place ? (sans rythme ; 20 % gardes pour le soir, quand les encans finissent)"""
    import vendues
    if heure is None:
        heure = _jour_mtl()[1]
    n_p, m = vendues.utilises_aujourdhui("prio"), prio_max()
    return n_p < m and (heure >= PRIO_SOIR_H or n_p < m * (1 - PRIO_SOIR))


def prio_max():
    import vendues
    try:
        b = max(0, int(os.environ.get("LR_DEALS_VERIF_PRIO") or PRIO_VERIF_JOUR))
    except ValueError:
        b = PRIO_VERIF_JOUR
    return vendues.budget_du_jour(b) if b else 0


def _prio(a):
    return rang_vendeur(a.get("vendeur")) < len(VENDEURS_PRIORITE)


def saison_recrues():
    """L'annee de depart la plus ancienne des recrues « de l'annee » : en oct. 2026, les produits 2025-26 et 2026-27."""
    m = datetime.now()
    return m.year - 1 if m.month >= 7 else m.year - 2


def recrue_recente(texte, rc=False, annee=None):
    """29 oct 2026 (Mathieu : « pas juste des rookies premiere annee ») : une RC de Lemieux 1985 ou une Young Guns de Bedard
    2023-24 n'est plus une « recrue » : ce sont des legendes et des joueurs de 2e a 4e annee. Seulement les recrues de
    l'annee (et les cartes de recrue sans annee)."""
    t = " " + str(texte or "").lower() + " "
    if not (rc or any(m in t for m in (" young guns", " future watch", " rookie", " rc ", " 1st "))):
        return False
    return annee is None or int(annee) >= saison_recrues()


def _recrue(cib):
    """Une carte de recrue de l'annee : pour garder le budget des veterans, des legendes et des jeunes de 2e a 4e annee."""
    return recrue_recente(cib.get("texte"), cib.get("rc"), cib.get("annee"))


_NOMS_VEDETTES = None


def _precieuse(cib):
    """29 oct 2026 : vaut une verification meme sans auto ni patch : un hit, une carte gradee d'avant 2015, une vintage
    (avant 1995) ou une carte d'une vedette (veteran, legende, jeune de 2e a 4e annee)."""
    global _NOMS_VEDETTES
    if _hit(cib):
        return True
    an = cib.get("annee")
    if an and (int(an) < 1995 or (cib.get("grade") and int(an) < 2015)):
        return True
    if _NOMS_VEDETTES is None:
        _NOMS_VEDETTES = {_cle_nom(n) for n in VEDETTES}
    return _cle_nom(cib.get("joueur")) in _NOMS_VEDETTES


def _cle_nom(n):
    """29 oct 2026 : « Alex Ovechkin » (liste) et « Alexander Ovechkin » (titre) sont le meme joueur : initiale + nom."""
    p = str(n or "").lower().replace(".", " ").split()
    return (p[0][:1] + " " + p[-1]) if len(p) > 1 else " ".join(p)


VERIF_TARD_H = 30                # 27 oct 2026 : un encan de hit qui finit dans 6 a 30 h est verifie a la fin du tour, s'il reste du budget
HIT_MIN = 25.0                   # 27 oct 2026 : un hit (auto, patch, numerotee /99 et moins) de 25 $ et plus (port compris) vaut une verification


def _cle_historique(t):
    """12 nov 2026 : l'ordre des recherches d'historique (CompSniper, quelques-unes par jour) : les plus rares d'abord (/25 et
    moins), les autos, puis le meilleur joueur (Indice SlabIQ), puis celui qui finit le plus tot."""
    x, cib = t[0], t[1]
    serie = cib.get("serie") or 9999
    try:
        import indice_joueurs
        ij = (indice_joueurs.indice(cib.get("joueur") or "") or {}).get("indice") or 0
    except Exception:
        ij = 0
    return (0 if serie <= 25 else 1 if serie <= 99 else 2, 0 if cib.get("auto") else 1, -ij, str(x.get("fin") or ""))


def _hit(cib):
    s = cib.get("serie")
    return bool(cib.get("auto") or cib.get("patch") or (s and int(s) <= 99))


def _prometteuse(a, t, pv, pa, maint, cib=None):
    """Vaut une recherche de ventes ? une seule vente connue et le prix est sous 70 % de celle-ci, ou 3 annonces de la
    meme carte et le prix est sous 60 % de leur mediane. Encan : seulement s'il finit dans 6 h (la mise monte).
    27 oct 2026 (Mathieu : la Pride of a Nation Stutzle /99 a 101 $ « devrait etre dans notre radar ») : un ENCAN de hit
    (auto, patch ou /99 et moins) de 25 $ et plus (port compris) qui finit dans 6 h, meme sans aucune vente connue."""
    import cartes_match
    if a.get("encan"):
        try:
            if datetime.fromisoformat(str(a.get("fin")).replace("Z", "+00:00")) - maint > timedelta(hours=ENCAN_RARE_H if (_rare(cib) or hit_fort(a.get("titre"))) else ENCAN_VERIF_H):
                return False
        except ValueError:
            return False
    if len(pv) == 1 and t <= prix_max(pv[0]["prix"], taxe=taxe_de(a, valeur=pv[0]["prix"])):
        return True
    if a.get("encan") and not pv and cib and _hit(cib) and (t >= HIT_MIN or hit_fort(a.get("titre"))):     # 13 nov : la mise de 1 $ d'un gros hit ne dit rien
        return True
    return len(pa) >= 3 and t <= (cartes_match.mediane_robuste(pa)[0] or 0) * 0.6


def vendeur_risque(a):
    """Vendeur sans historique ou mal note : le « deal » est trop souvent une arnaque ou une contrefacon."""
    pct, score = a.get("vendeur_pct"), a.get("vendeur_score")
    try:
        return (pct not in (None, "") and float(pct) < 97) or (score not in (None, "") and int(score) < 10)
    except (TypeError, ValueError):
        return False


JOURNAL_MAX = 200                # 29 oct 2026 : les dernieres verifications SoldComps (admin)


# 13 nov 2026 (Mathieu : « une carte en encan 7 jours, scannee, pas un deal : a la 2e passe, j'espere que tu ne repasses pas
# dessus ; le prix n'aura pas descendu. Juste passer les nouvelles ») : chaque annonce jugee est retenue (item, prix, valeur,
# verdict). Un ENCAN juge trop cher ne coute plus jamais de credit (une mise ne fait que monter) ; un prix fixe, seulement si
# son prix a baisse ; une carte sans ventes connues, pas avant 4 jours. Avant : la recherche etait gardee 3 jours, puis une
# 2e recherche (un 2e credit) pour la meme carte, deja ecartee.
JUGEES_SANS_VENTES_J = 4
JUGEES_GARDE_J = 14
_JUG = {"d": None}
_JUG_VERROU = threading.Lock()


def _jugees_chemin():
    import comptes
    return os.path.join(comptes.DONNEES, "deals_jugees.json")


def jugees():
    if _JUG["d"] is None:
        try:
            with open(_jugees_chemin(), encoding="utf-8") as f:
                _JUG["d"] = json.load(f) or {}
        except (OSError, ValueError):
            _JUG["d"] = {}
    return _JUG["d"]


def noter_jugee(a, res, ratio):
    iid = str(a.get("item_id") or "")
    t = _total(a) or a.get("total")
    if not iid or not res or not t:
        return
    maint = datetime.now(timezone.utc)
    with _JUG_VERROU:
        d = jugees()
        d[iid] = {"le": maint.isoformat(timespec="seconds"), "res": res, "total": round(float(t), 2), "encan": bool(a.get("encan")),
                  "valeur": round(float(t) / float(ratio), 2) if ratio else None, "fin": a.get("fin")}
        lim = (maint - timedelta(days=JUGEES_GARDE_J)).isoformat()
        for k in [k for k, v in d.items() if str(v.get("le") or "") < lim or (v.get("fin") and str(v["fin"]).replace("Z", "+00:00") < maint.isoformat())]:
            d.pop(k, None)
        try:
            with open(_jugees_chemin() + ".tmp", "w", encoding="utf-8") as f:
                json.dump(d, f, separators=(",", ":"))
            os.replace(_jugees_chemin() + ".tmp", _jugees_chemin())
        except OSError:
            pass


def deja_jugee(a, t=None, maint=None):
    """True : cette annonce a deja ete jugee et rien n'a change qui pourrait en faire un deal (pas de credit)."""
    j = jugees().get(str(a.get("item_id") or ""))
    if not j:
        return False
    t = t if t is not None else (_total(a) or a.get("total") or 0)
    if j.get("res") in ("trop_cher", "pres", "photo"):
        if a.get("encan"):
            return True                                   # la mise ne fait que monter
        return t >= (j.get("total") or 0) - 0.5           # prix fixe : seulement si le prix a baisse
    if j.get("res") == "sans_ventes":
        maint = maint or datetime.now(timezone.utc)
        try:
            return maint - datetime.fromisoformat(j["le"]) < timedelta(days=JUGEES_SANS_VENTES_J)
        except (KeyError, ValueError):
            return False
    return False


def _noter_journal(st, a, r, cib, dv):
    """29 oct 2026 (Mathieu : « je suis pas capable de voir ce que tu as cherche avec mes credits ») : chaque
    verification SoldComps, sa carte, son prix et le resultat (deal, trop cher, pas assez de ventes)."""
    res, ratio = st.pop("_res", (None, None))
    try:
        noter_jugee(a, res or "sans_ventes", ratio)
    except Exception as e:
        print("Deals (jugees) : " + repr(e)[:200], flush=True)
    try:
        import credits
        credits.noter(cib, a.get("vendeur"), _total(a), res or "sans_ventes", ratio, cache=dv.get("cache", False), n_ventes=dv.get("n", 0),
                      encan=bool(a.get("encan")))
    except Exception as e:
        print("Credits (registre) : " + repr(e)[:200], flush=True)
    st.setdefault("_journal", []).append({
        "le": datetime.now(timezone.utc).isoformat(timespec="seconds"), "titre": str(a.get("titre") or "")[:140],
        "total": _total(a), "url": a.get("url"), "encan": bool(a.get("encan")), "q": dv.get("q"), "ventes": dv.get("n", 0),
        "cache": dv.get("cache", False), "res": res or "sans_ventes", "ratio": ratio,
        "genre": "recrue" if _recrue(cib) else ("vedette" if _hit(cib) else "autre"),
        "source": "joueur" if r.get("vedette") else ("vendeur" if r.get("suivi") else ("flux" if r.get("flux") else "joueur"))})


def _juger(a, r, brut_v, actives, maint, deals, st, ventes_requete=None, comps=None, bassin=None, verif=None):
    """Une annonce : deal ou non (et pourquoi). Les memes regles pour le prix fixe, les encans et les flux."""
    st.pop("_dern_verif", None)
    st.pop("_res", None)
    st.pop("_sortie", None)
    deja = a.get("item_id") in (st.get("_vus") or ())
    _juger0(a, r, brut_v, actives, maint, deals, st, ventes_requete, comps, bassin, verif)
    # 25 nov 2026 (Mathieu : « on ne devrait jamais manquer ce genre de deal-la ») : chaque annonce jugee laisse une ligne au
    # registre des aubaines manquees (manquees.py) : quand on l'a vue, et ce qu'on en a conclu. Aucun credit, aucun appel.
    sortie = st.pop("_sortie", None)
    if not deja and _total(a):
        try:
            import manquees
            res_, ratio_ = st.get("_res") or (None, None)
            manquees.noter(a, res_ or sortie or "autre", maint, valeur=(_total(a) / ratio_) if ratio_ else None)
        except Exception as e:
            print("Manquees (noter) : " + repr(e)[:200], flush=True)
    dv = st.pop("_dern_verif", None)
    if dv:
        import cartes_match
        _noter_journal(st, a, r, cartes_match.cible_titre(a.get("titre") or ""), dv)


def _juger0(a, r, brut_v, actives, maint, deals, st, ventes_requete=None, comps=None, bassin=None, verif=None):
    import cartes_match
    t = _total(a)
    if not t or a.get("item_id") in st.setdefault("_vus", set()):
        return
    st["_vus"].add(a.get("item_id"))
    fin = a.get("fin")
    if a.get("encan"):
        try:
            fin_dt = datetime.fromisoformat(str(fin).replace("Z", "+00:00"))
        except ValueError:
            return
        if fin_dt < maint or not encan_admis(a, maint):      # 7 nov : Savage, Remi, CF31 : 5 jours ; les autres : 24 h et une mise
            st["_sortie"] = "fenetre"
            return
    cib = cartes_match.cible_titre(a.get("titre") or "")
    if cib.get("exclu") or not cib.get("joueur"):
        st["_sortie"] = "joueur"
        return                                                                  # lot, ou on ne sait pas quel joueur
    if cartes_match.abimee(a.get("titre") or "") or vendeur_risque(a):
        st["ecartees"] = st.get("ecartees", 0) + 1                              # abimee, douteuse, ou vendeur sans historique
        deals.pop(a.get("item_id"), None)
        st["_sortie"] = "ecartee"
        return
    if r.get("suivi") and not sport_carte(a.get("titre"), cib):
        st["_sortie"] = "sport"
        return                                                                  # 29 oct : vendeurs suivis : pas de soccer, tennis...
    if not _sport_servi(a, r, cib):
        st["autre_sport"] = st.get("autre_sport", 0) + 1                        # 13 nov : un sport que le chasseur ne sert pas
        st["_sortie"] = "sport"
        return
    st["annonces"] = st.get("annonces", 0) + 1
    if a.get("encan"):
        st["encans_fen"] = st.get("encans_fen", 0) + 1
    est_hit = _hit(cib)
    if est_hit:
        st["hits_vus"] = st.get("hits_vus", 0) + 1
    tout_v = list(brut_v or []) + (bassin.candidats(cib) if bassin else [])
    va = valeur_annonce(a, tout_v, actives, cib=cib)
    nv_, verifiee = [], False
    # 12 nov 2026 (Mathieu : « limiter le gaspillage de credit [...] rien savoir des cartes en bas de 30 $ ») : une carte ne
    # coute un credit que si elle en vaut la peine (credits.note : profit attendu par credit de sa categorie, joueur, vendeur)
    if not va and verif and deja_jugee(a, t, maint):
        verif = None                                    # 13 nov 2026 : deja jugee, rien n'a change : pas un 2e credit
        st["deja_jugees"] = st.get("deja_jugees", 0) + 1
    if not va and verif:
        try:
            import credits
            pv0 = [v.get("prix") for v in memes_ventes(cib, tout_v) if v.get("prix")]
            if not credits.vaut(cib, t, a.get("vendeur"), connue=statistics.median(pv0) if pv0 else None, annonce=a):
                verif = None
                st["credits_sautes"] = st.get("credits_sautes", 0) + 1
        except Exception as e:
            print("Credits (note) : " + repr(e)[:200], flush=True)
    if not va and verif:
        pv = memes_ventes(cib, tout_v)
        pa = [_total(x) for x in actives or [] if x.get("item_id") != a.get("item_id")
              and not cartes_match.raisons_refus(cib, x.get("titre") or "")] if _annonces_permis() else []   # 10 nov : §9.5
        if _prometteuse(a, t, pv, pa, maint, cib):
            nv = verif(cib)
            verifiee = nv is not None                   # la recherche a vraiment eu lieu (pas refusee par le budget)
            if nv:
                nv_ = list(nv)
                va = valeur_annonce(a, tout_v + nv, actives, cib=cib)
    # 28 oct 2026 (Mathieu : « les deals affichent toujours la meme cochonnerie » ; admin : 7 407 hits vus, 14 verifies) :
    # un hit avec 1 ou 2 ventes connues (pas assez pour une valeur sure) n'etait JAMAIS verifie ; maintenant oui
    peu_ventes = len(memes_ventes(cib, tout_v)) < 3
    if not va and verif and a.get("encan") and (t >= HIT_MIN or hit_fort(a.get("titre"))) and _precieuse(cib) and peu_ventes and not r.get("suivi"):
        try:
            if datetime.fromisoformat(str(fin).replace("Z", "+00:00")) - maint <= timedelta(hours=ENCAN_RARE_H if (_rare(cib) or hit_fort(a.get("titre"))) else VERIF_TARD_H):
                st.setdefault("_tard", []).append((a, r, cib))      # verifie a la fin du tour (budget restant)
        except ValueError:
            pass
    # 29 oct 2026 (Mathieu : « les deals montrent encore juste des Young Guns et des Future Watch ») : un hit a PRIX FIXE
    # (auto, patch, /99) sans vente connue de sa carte etait toujours ecarte. Maintenant il est verifie en fin de tour
    # (apres les encans, avec le budget qui reste) s'il a l'air bas : 25 % sous les memes cartes en vente, ou une
    # vedette (veteran / legende) de 40 $ et plus.
    # 30 oct 2026 (Mathieu : « y'en a encore plein marques Auction ») : un encan a 2 jours de la fin a souvent une mise de
    # 3 $ : c'est la carte qui compte, pas la mise -> tous les encans des 4 vendeurs ; le prix fixe a partir de 10 $
    # 31 oct 2026 (Mathieu : « pour les gros vendeurs, analyse seulement les encheres ; leurs prix fixes ne sont pas des deals,
    # sinon ils sortiront dans nos recherches ») : la reserve ne sert qu'aux ENCANS des 4 vendeurs
    elif not va and verif and r.get("suivi") and peu_ventes and _prio(a) and a.get("encan"):
        st.setdefault("_tard", []).append((a, dict(r, prio=True), cib))     # 30 oct : reserve Savage, Remi, CF31, Slab Sharks
    elif not va and verif and r.get("suivi") and peu_ventes and (t >= HIT_MIN or (a.get("encan") and _precieuse(cib))):
        # 29 oct 2026 : un encan d'un vendeur suivi a 2 jours de la fin a souvent une mise de 5 $ : c'est la carte qui compte
        st.setdefault("_tard", []).append((a, r, cib))           # 29 oct : vendeur suivi, toutes ses cartes de 25 $ et plus
    elif not va and verif and not a.get("encan") and t >= HIT_MIN and _precieuse(cib) and peu_ventes:
        pa2 = [_total(x) for x in actives or [] if x.get("item_id") != a.get("item_id")
               and not cartes_match.raisons_refus(cib, x.get("titre") or "")] if _annonces_permis() else []   # 10 nov : §9.5
        bas = bool(pa2) and t <= (cartes_match.mediane_robuste(pa2)[0] or 0) * 0.75
        if bas or (r.get("vedette") and t >= 40) or t >= 60:     # 28 oct : tout hit de 60 $ et plus (le budget est plus gros)
            st.setdefault("_tard", []).append((a, r, cib))
    if not va:                                        # 7 nov 2026 : sans ventes de SA saison : les saisons voisines
        va = valeur_autre_saison(a, tout_v + nv_, cib)
    if not va:                                        # 16 nov 2026 : UNE vente de LA carte avant les similaires
        va = valeur_unique(a, tout_v + nv_, cib)
    if not va:                                        # 19 nov 2026 : LA carte, a une autre note ou compagnie
        va = valeur_autre_note(a, tout_v + nv_, cib)
    if not va:                                        # 7 nov 2026 : puis les cartes similaires (prix approximatif)
        va = valeur_approx(a, tout_v + nv_, cib)
        if not va and verifiee and verif and _hit(cib) and t >= 10:
            # la recherche large (joueur + produit + auto), une fois par carte ; une inscription : sans le mot « inscribed »
            # (8 nov 2026 : les ventes de la meme carte sans inscription, le plancher)
            nl = verif(cible_large(dict(cib, inscr=False) if cib.get("inscr") else cib))
            if nl:
                va = valeur_approx(a, tout_v + nv_ + list(nl), cib)
    if not va:
        st["_res"] = ("sans_ventes", None)
        st["sans_ventes"] = st.get("sans_ventes", 0) + 1
        deals.pop(a["item_id"], None)                 # revue : plus un deal (encan dont la mise a monte...)
        return
    # 18 nov 2026 (Mathieu : « ou sont les comps recentes ?! » : une Misa PMG Blue /50 jugee « +122 $ » sur deux ventes de
    # juillet et aout, ramenees -25 % ; 130point montrait 477 $ CA le 1er oct. et 283 $ CA le 15 oct.) : une valeur sans
    # AUCUNE vente de la carte (ou de sa similaire) dans les 45 derniers jours n'est pas une valeur : on va chercher les
    # ventes d'aujourd'hui (une recherche, meme deja jugee) ; toujours rien de recent -> pas un deal
    if not any(_jours(v, maint) <= JOURS_FRAIS for v in (va[3] or [])):
        st["comps_vieilles"] = st.get("comps_vieilles", 0) + 1
        vf = verif or _VERIF_FORCE.get("f")
        nv2 = vf(cib) if vf and not verifiee else None
        if nv2:
            st["comps_rafraichies"] = st.get("comps_rafraichies", 0) + 1
            nv_ += list(nv2)
            va = plafonner_meme_titre(a, valeur_annonce(a, tout_v + nv_, actives, cib=cib) or valeur_autre_saison(a, tout_v + nv_, cib)
                                      or valeur_unique(a, tout_v + nv_, cib) or valeur_autre_note(a, tout_v + nv_, cib) or valeur_approx(a, tout_v + nv_, cib), cib=cib)
        if not va or not any(_jours(v, maint) <= JOURS_FRAIS for v in (va[3] or [])):
            st["_res"] = ("comps_vieilles", None)
            deals.pop(a["item_id"], None)
            return
    med_a, source_a, n_a, ventes_a = va
    # 13 nov 2026 (Mathieu : « une 2 couleurs vaut a peu pres 60 % d'une 4 couleurs ») : une patch qui a l'air d'un deal :
    # ses ventes ramenees aux couleurs de SA patch (titres, sinon photos lues une fois, budget du jour) avant de juger
    if ventes_a and t <= prix_max(med_a, taxe=taxe_de(a, valeur=med_a)):
        try:
            import patchs
            if patchs.est_patch(a.get("titre")):
                rp, n_cp, ventes_a = patchs.ajuster(a.get("titre"), a.get("photo"), ventes_a)
                if n_cp and abs(rp - 1) >= 0.03:
                    med_a = patchs.valeur_ajustee(med_a, rp, n_cp, ventes_a)[0]      # 7 dec 2026 : avec le plancher d'une patch pauvre
        except Exception as e:
            print("Patchs (chasseur) : " + repr(e)[:200], flush=True)
    if t > prix_max(med_a, taxe=taxe_de(a, valeur=med_a)):
        st["_res"] = ("pres" if t <= med_a * RATIO_PRES and not a.get("encan") else "trop_cher", round(t / med_a, 3))
        st["trop_cher"] = st.get("trop_cher", 0) + 1
        deals.pop(a["item_id"], None)
        if t <= med_a * RATIO_PRES and not a.get("encan"):      # a surveiller : sous la valeur, pas encore un deal
            st.setdefault("_pres", {})[a["item_id"]] = {"item_id": a["item_id"], "titre": a["titre"], "total": t, "photo": a.get("photo"),
                                                         "url": a.get("url"), "valeur": med_a, "ratio": round(t / med_a, 3), "encan": False,
                                                         "joueur": r.get("joueur"), "q": _q_deal(r), "vedette": bool(r.get("vedette")), "flux": r.get("flux"), "n": n_a,
                                                         "vendues": ventes_a or [], "sport": _sport_titre(a.get("titre"), r.get("sport")),
                                                         "vu_le": maint.isoformat(timespec="seconds"), "v": VERSION, "palier": "pres"}
        return
    if t <= med_a * PHOTO_RATIO and photo_refusee(a.get("item_id"), a.get("photo"), a.get("titre"), _q_deal(r)):
        st["_res"] = ("photo", round(t / med_a, 3))
        st["photo_refus"] = st.get("photo_refus", 0) + 1
        deals.pop(a["item_id"], None)
        return
    st["_res"] = ("deal", round(t / med_a, 3))
    st["deals"] = st.get("deals", 0) + 1
    if est_hit:
        st["hits_deals"] = st.get("hits_deals", 0) + 1
        if not _recrue(cib):
            st["vedettes_deals"] = st.get("vedettes_deals", 0) + 1
    import sports
    joueur = r.get("joueur") or " ".join(w.capitalize() for w in cib["joueur"].split())
    sport = (_sport_titre(a.get("titre"), r.get("sport")) if r.get("sport") else None) or (sport_carte(a.get("titre"), cib) if r.get("suivi") else None) \
        or sports.detecter(a.get("titre") or "", defaut="hockey")
    deals[a["item_id"]] = {"item_id": a["item_id"], "titre": a["titre"], "total": t, "photo": a.get("photo"), "url": a.get("url"),
                           "valeur": med_a, "ratio": round(t / med_a, 3), "encan": bool(a.get("encan")), "fin": fin,
                           "mises": a.get("mises"), "sport": sport, "joueur": joueur, "q": _q_deal(r), "vedette": bool(r.get("vedette")), "flux": r.get("flux"),
                           "n": n_a, "valeur_source": source_a, "vendues": ventes_a or ventes_requete or [],
                           # 7 nov 2026 : valeur des saisons voisines (pas de comps de SA saison) : dit a l'utilisateur
                           **({"saisons": sorted({v.get("saison") for v in ventes_a or [] if v.get("saison")})} if source_a == "autre_saison" else {}),
                           # 27 oct 2026 : encan - la mise maximale pour que ca reste un deal (70 % de la valeur, port compris)
                           "port": a.get("port_cad"), "mise_max": round(prix_max(med_a, taxe=taxe_de(a, valeur=med_a)) - port_eff(a.get("port_cad")), 2) if a.get("encan") else None,
                           "comps": comps or [], "vu_le": maint.isoformat(timespec="seconds"), "v": VERSION,
                           "vendeur": a.get("vendeur"), "vendeur_score": a.get("vendeur_score"), **achat(a),
                           # 13 nov 2026 : titre au mauvais produit (le code de la carte le dit) : juge avec le bon
                           **({"titre_corrige": cartes_match.corriger_produit(a.get("titre") or "")[1]}
                              if cartes_match.corriger_produit(a.get("titre") or "")[1] else {}),
                           # 5 nov 2026 : une pepite (nom mal ecrit sur eBay) : la faute et le titre tel qu'ecrit
                           **({"faute": r["faute"], "titre_ebay": a.get("titre_ebay")} if r.get("faute") else {})}


SUIVIS_MAX = 1000                # 29 oct 2026 : encans de veterans / legendes des vendeurs suivis gardes pour l'ecran


_HORS_SPORTS = re.compile(r"\b(world cup|fifa|uefa|premier league|serie a|la liga|bundesliga|ligue 1|mls|soccer|futbol|tennis|atp|wta|golf|pga|"
                          r"formula 1|\bf1\b|ufc|mma|wwe|wrestling|boxing|nascar|pok[eé]mon|yu-?gi-?oh|magic the gathering|one piece|lorcana)\b", re.I)
_JOUEURS_HOCKEY = None


def _sport_servi(a, r, cib=None):
    """13 nov 2026 (Mathieu : « bien separer les sports ; tout melanger serait une catastrophe ») : le chasseur ne juge (et
    ne depense un credit) que pour un sport qu'il sert (sports.MOTEURS["deals"]). Une carte de baseball chez Savage n'est
    ni evaluee avec les regles du hockey, ni payee avec les credits du hockey."""
    import sports
    sp = sport_carte(a.get("titre"), cib) if r.get("suivi") else sports.sport_de(a.get("titre") or "", (cib or {}).get("joueur"))
    return sports.sert("deals", sp or sports.DEFAUT)


def _sport_titre(titre, sport):
    """7 nov 2026 (Mathieu : « Ace Bailey n'est pas un joueur de hockey ») : le sport de la recherche (le balayage des petits
    vendeurs cherche « Ice Hockey », mais des vendeurs classent mal leurs cartes) ; le titre gagne s'il dit nettement un
    autre sport (equipe NBA, Topps 2025-26...)."""
    import sports
    return sports.detecter(titre or "", defaut=sport or "hockey")


def cartes_match_a_mot(t, m):
    import cartes_match
    return cartes_match._a_mot(cartes_match.norm(t), m)


def sport_carte(titre, cib=None):
    """29 oct 2026 (Mathieu : « pour les legendes on dirait tout sauf du hockey ») : le sport d'une carte des vendeurs
    suivis, avec une PREUVE : hockey si le titre le dit (set, equipe LNH...) ou si le joueur est un joueur de hockey connu ;
    un autre sport de l'app (NFL, NBA, MLB) s'il gagne nettement. Soccer, tennis, Pokemon... et les cartes sans preuve :
    None (pas montrees)."""
    global _JOUEURS_HOCKEY
    import sports
    t = str(titre or "")
    if _HORS_SPORTS.search(t):
        return None
    sc = sports.scores(t)
    if _JOUEURS_HOCKEY is None:
        try:
            import valeurs
            _JOUEURS_HOCKEY = {str(j).lower() for j in ((valeurs._charger() or {}).get("joueurs") or {})} | {v.lower() for v in VEDETTES}
        except Exception:
            _JOUEURS_HOCKEY = {v.lower() for v in VEDETTES}
    j = str((cib or {}).get("joueur") or "").lower()
    # 16 nov 2026 : « Benoit Paire » (tennis, Topps Chrome) lu comme Simon Benoit : sans son prenom, le nom seul ne prouve le
    # hockey que si aucun autre sport n'est signale (« UD Crosby Auto » oui ; « Topps Chrome Benoit Paire » non)
    if j and len(j.split()) >= 2 and not cartes_match_a_mot(t, j.split()[0]) and any(v > 0 for k, v in sc.items() if k != "hockey"):
        j = ""
    if (j and j in _JOUEURS_HOCKEY) or (sc.get("hockey", 0) >= 2 and sc["hockey"] >= max(sc.values())):
        return "hockey"
    m = max(sc.values())
    gagnants = [k for k, v in sc.items() if v == m]
    return gagnants[0] if m >= 2 and len(gagnants) == 1 else None


def _noter_suivi(st, a, bassin, maint):
    """29 oct 2026 (Mathieu : « je ne vois toujours pas les cartes non rookie » ; « chez Savage, Remi, Slab Sharks… je les
    veux TOUS ») : chaque ENCAN d'un vendeur suivi qui est une carte de veteran, de legende ou de jeune de 2e a 4e annee
    (pas une recrue de l'annee) et qui vaut la peine (hit, gradee, vintage, vedette) est garde pour l'ecran Deals, MEME
    sans valeur verifiee : « Encans de vétérans et légendes ». Sa valeur s'affiche seulement si elle est sure (ventes
    reelles de la meme carte) ; sinon « valeur à vérifier ». Aucun credit SoldComps."""
    import cartes_match
    if not a.get("encan") or not a.get("item_id"):
        return "prix_fixe"
    cib = cartes_match.cible_titre(a.get("titre") or "")
    if cib.get("exclu") or not cib.get("joueur"):
        return "joueur_inconnu"
    # 30 oct 2026 (Mathieu : « on doit voir tous les deals, rookie pas rookie, chez les gros vendeurs surtout ») : les
    # recrues de l'annee sont gardees aussi (classees apres les veterans a l'ecran)
    rec = bool(_recrue(cib))
    if not (_precieuse(cib) or cib.get("rc") or cib.get("yg")):
        return "ordinaire"                           # 29 oct : la recrue d'un veteran (Ovechkin YG 2005) compte aussi
    if cartes_match.abimee(a.get("titre") or "") or vendeur_risque(a):
        return "abimee"
    sport = sport_carte(a.get("titre"), cib)
    if not sport:
        return "pas_hockey"                                      # soccer, tennis, sans preuve : pas dans SlabCoach (hockey d'abord)
    import sports
    if not sports.sert("deals", sport):
        return "autre_sport"                                     # 13 nov : une carte de baseball n'entre pas dans les deals du hockey
    f = a.get("fin")
    fd = None
    try:
        fd = datetime.fromisoformat(str(f).replace("Z", "+00:00"))
    except ValueError:
        return "fin"
    if fd < maint or fd - maint > timedelta(hours=ENCAN_SUIVI_H) or not encan_admis(a, maint):
        return "fin"                                 # 7 nov : les autres vendeurs : 24 h et au moins une mise
    t = _total(a)
    an = cib.get("annee")
    if not (_hit(cib) or cib.get("grade") or (an and int(an) < 1995) or t >= 20):
        return "base"                                # une carte de base d'une vedette a 3 $ : pas un encan a montrer
    va = valeur_ou_saison(a, bassin.candidats(cib) if bassin else [], [], cib=cib)
    st.setdefault("_suivis", {})[str(a["item_id"])] = {
        "item_id": str(a["item_id"]), "titre": a.get("titre"), "total": t, "photo": a.get("photo"), "url": a.get("url"),
        "encan": True, "fin": f, "mises": a.get("mises"), "port": a.get("port_cad"), "vendeur": a.get("vendeur"), "vendeur_score": a.get("vendeur_score"), **achat(a),
        "valeur": va[0] if va else None, "n": va[2] if va else 0, "vendues": va[3] if va else [],
        "mise_max": round(prix_max(va[0], taxe=taxe_de(a, valeur=va[0])) - port_eff(a.get("port_cad")), 2) if va else None,
        "sport": sport, "vu_le": maint.isoformat(timespec="seconds"), "v": VERSION, "suivi": True, "recrue": rec}
    return "ok_recrue" if rec else "ok"


def _q_deal(r):
    """29 oct 2026 (Mathieu : « on voit encore juste des Young Guns et des Future Watch ») : une recherche de vedette
    (« Wayne Gretzky auto ») trouve TOUTES les cartes du joueur (patchs, /25, /99...). Le deal gardait cette requete, et
    valide() comparait la carte a « Wayne Gretzky auto » : un patch ou une numerotee etait refuse a la sauvegarde. Tous les
    deals de veterans et de legendes trouves par joueur etaient jetes. Le deal ne garde donc pas la requete d'une vedette
    (comme les flux) : il est juge sur SA carte."""
    return None if r.get("vedette") else r.get("q")


def _cle_erreur(err):
    """29 oct 2026 (Mathieu : « 31 000 refusées ?! ») : le plafond du jour de SlabCoach (aucun appel, aucun credit) n'est pas
    une erreur de SoldComps ; les deux sont comptes a part dans l'admin."""
    return "verif_plafond" if str(err) in ("plafond du jour", "inactif") else "erreurs_ventes"


def _ventes(q, cache_seul=False):
    """Les ventes SoldComps d'une recherche (3 jours en cache). cache_seul : jamais d'appel (passe des encans)."""
    import cartes_match
    import vendues
    q_v = cartes_match.requete_ebay(cartes_match.cible(q)) or q
    if cache_seul:
        return vendues.en_cache(q_v), None
    r = vendues.rechercher(q_v, fond=True)
    return r.get("ventes") or [], r.get("erreur")


# 27 oct 2026 - licence API eBay (§8.1(c)) : une annonce affichee n'a jamais plus de 6 h de retard sur eBay.
# Un deal (achat immediat OU encan) qui n'a pas ete revu sur eBay depuis 6 h sort de la liste.
FRAICHEUR_EBAY_H = 5             # 5 h + 1 h au plus entre deux tours = jamais plus de 6 h


def _ranger(d, deals, maint):
    limite = (maint - timedelta(hours=FRAICHEUR_EBAY_H)).isoformat()
    garde_ = []
    for x in deals.values():
        if x.get("encan"):
            try:
                if datetime.fromisoformat(str(x.get("fin")).replace("Z", "+00:00")) < maint:
                    continue
            except ValueError:
                continue
        if str(x.get("vu_le") or "") < limite:
            continue
        if not valide(x):
            continue
        garde_.append(x)
    garde_.sort(key=lambda x: x["ratio"])
    return garde_[:800]


def vendeur_long(x):
    """Savage, Remi, CF31 : leurs encans comptent 5 jours avant la fin, meme sans mise."""
    return str((x or {}).get("vendeur") or "").lower() in VENDEURS_LONGS


def _rare(cib):
    """Une carte rare : auto ou patch numerotee /25 et moins, ou un 1/1."""
    se = (cib or {}).get("serie")
    try:
        se = int(se) if se else None
    except (TypeError, ValueError):
        se = None
    return bool(se and (se == 1 or (se <= 25 and (cib.get("auto") or cib.get("patch")))))


# 13 nov 2026 (Mathieu : les Lundell The Cup RPA /249 et Signature Materials /99 a 1 $, la Dach Honorable Numbers /77 : « on les
# trouve dans le Radar Pro mais pas dans admin ! ») : un encan d'un GROS hit (auto-patch, ou auto / patch /99 et moins, ou une
# carte mythique des annees 90 comme une Precious Metal Gems) d'un bon joueur (ou moyen) est admis et verifie jusqu'a 72 h de
# la fin, chez n'importe quel vendeur, meme sans mise. Avant : 24 h et une mise. Chaque annonce n'est verifiee qu'une fois.
ENCAN_HIT_H = 72
_HIT_FORT = {}


def hit_fort(titre):
    t = str(titre or "")
    if t in _HIT_FORT:
        return _HIT_FORT[t]
    ok = False
    try:
        import cartes_match
        d = cartes_match._decoder_memo(t)
        se = d.get("serie")
        try:
            se = int(se) if se else None
        except (TypeError, ValueError):
            se = None
        gros = (d.get("auto") and d.get("patch")) or ((d.get("auto") or d.get("patch")) and se and se <= 99)
        if not gros:
            try:
                import score_slab
                k = score_slab._savoir(t)
                gros = bool(k and k.get("niveau") in ("graal", "chasse"))
            except Exception:
                gros = False
        if gros and not d.get("exclu"):
            import credits
            ok = credits.calibre(cartes_match.joueur_du_titre(t) or "") in ("bon", "moyen")
    except Exception:
        ok = False
    if len(_HIT_FORT) > 20000:
        _HIT_FORT.clear()
    _HIT_FORT[t] = ok
    return ok


def rare_titre(titre):
    import cartes_match
    try:
        return _rare(cartes_match._decoder_memo(str(titre or "")))
    except Exception:
        return False


def encan_admis(x, maint=None):
    """7 nov 2026 : un encan peut-il etre un deal ? Savage, Remi, CF31 : fin dans 5 jours et moins ; les autres : fin dans
    24 h et moins ET au moins une mise (MISES_MIN). Un prix fixe : toujours."""
    if not (x or {}).get("encan"):
        return True
    maint = maint or datetime.now(timezone.utc)
    try:
        f = datetime.fromisoformat(str(x.get("fin")).replace("Z", "+00:00"))
    except ValueError:
        return False
    if f.tzinfo is None:
        f = f.replace(tzinfo=timezone.utc)
    if f < maint:
        return False
    if vendeur_long(x):
        return f - maint <= timedelta(hours=ENCAN_SUIVI_H)
    if f - maint <= timedelta(hours=ENCAN_RARE_H) and rare_titre(x.get("titre")):
        return True
    if f - maint <= timedelta(hours=ENCAN_HIT_H) and hit_fort(x.get("titre")):
        return True
    try:
        mises = int(x.get("mises") or 0)
    except (TypeError, ValueError):
        mises = 0
    return f - maint <= timedelta(hours=ENCAN_H) and mises >= MISES_MIN


def encore_ouvert(x, maint=None):
    """Un encan dont la fin est passee n'est plus un deal."""
    if not x.get("encan"):
        return True
    try:
        return datetime.fromisoformat(str(x.get("fin")).replace("Z", "+00:00")) > (maint or datetime.now(timezone.utc))
    except ValueError:
        return False


def _ordre_tard(x, maint):
    """12 nov 2026 : (groupe du vendeur, -note de la carte) ; un encan qui finit dans 6 h : note x 1,3."""
    a, _r, cib = x
    u = 1.0
    if a.get("encan"):
        try:
            if datetime.fromisoformat(str(a.get("fin")).replace("Z", "+00:00")) - maint <= timedelta(hours=6):
                u = 1.3
        except ValueError:
            pass
    try:
        import credits
        return credits.cle_ordre(cib, _total(a), a.get("vendeur"), annonce=a, urgence=u)
    except Exception:
        return (9, 0.0)


def _verifier_tard(st, deals, maint, bassin, verif, d=None):
    """27 oct 2026 (Mathieu : la Savoie Draft Day Marks /35 a 50 $, qui finit dans 25 h) : les encans de hits sans ventes
    connues qui finissent dans 6 a 30 h, verifies a la fin du tour avec le budget qui reste, les plus proches de la fin d'abord."""
    tard = st.pop("_tard", [])
    # les encans d'abord (le plus proche de la fin), puis les prix fixes (le plus cher d'abord : plus de profit possible)
    # 29 oct 2026 : dans chaque groupe, les veterans et les legendes passent avant les recrues
    # 29 oct 2026 (Mathieu : « on doit passer toutes les cartes de ces vendeurs, ensuite on analyse le reste ») : les vendeurs
    # suivis d'abord (encans puis prix fixe), ensuite le reste
    tard.sort(key=lambda x: (0 if x[1].get("suivi") else 1, 0, 1 if _recrue(x[2]) else 0, 0 if _precieuse(x[2]) else 1, str(x[0].get("fin")), 0)
              if x[0].get("encan") else (0 if x[1].get("suivi") else 1, 1, 1 if _recrue(x[2]) else 0, 0 if _precieuse(x[2]) else 1, "", -(_total(x[0]) or 0)))
    tard.sort(key=lambda x: 0 if x[1].get("prio") else 1)                    # 30 oct : la reserve d'abord (tri stable)
    tard.sort(key=lambda x: (rang_ordre(x[0].get("vendeur")), 0 if x[0].get("encan") else 1, str(x[0].get("fin") or ""), -(_total(x[0]) or 0))
              if x[1].get("prio") else (9,))
    # 12 nov 2026 (Mathieu : « y aller par ordre pour limiter le gaspillage de credit » ; « nos meilleurs vendeurs et les
    # petits vendeurs, ensuite les moins bons, Probstein en dernier ; on priorise le Canada ») : la reserve d'abord (vendeur par vendeur, puis la note), puis par
    # groupe de vendeur (prioritaires, petits suivis, autres, maisons a volume) et, dans chaque groupe, la carte qui rapporte
    # le plus par credit (credits.note : auto-patch et gradees de bons joueurs, puis les numerotees... ; une carte des
    # Etats-Unis x 0,45 : ses frais de 50 %), un peu plus pour un encan qui finit dans 6 h. L'ordre d'avant departage.
    tard.sort(key=lambda x: (0, rang_ordre(x[0].get("vendeur"))) + _ordre_tard(x, maint)[1:] if x[1].get("prio")
              else (1, 0.0) + _ordre_tard(x, maint))
    # 30 oct : dans la reserve, par vendeur (Savage d'abord), les encans qui finissent le plus tot d'abord
    fini = {"prio": False, "std": False}
    for a, r, cib in tard:
        k = "prio" if r.get("prio") else "std"
        if fini[k]:
            continue
        avant = st.get("verif_budget", 0)
        st.pop("_dern_verif", None)
        nv = verif(cib, prio=True) if k == "prio" else verif(cib)
        if st.get("verif_budget", 0) > avant:
            # 31 oct : le budget du chasseur est epuise : les autres cartes s'arretent ; une carte des 4 vendeurs aussi
            # (sa reserve est deja vide, sinon elle n'aurait pas touche au budget du chasseur)
            fini["std"] = True
            if k == "prio":
                fini["prio"] = True
            continue
        # 7 nov 2026 (« utiliser l'API seulement pour les cartes sans comps de 3 mois ») : un hit des gros vendeurs (ou de 25 $
        # et plus) sans valeur sure dans les 90 jours d'eBay -> l'historique d'un an (CompSniper, quelques-unes par jour)
        if nv is not None and _hit(cib) and not valeur_annonce(a, list(nv) + (bassin.candidats(cib) if bassin else []), [], cib=cib) \
                and (k == "prio" or (_total(a) or 0) >= 25):
            try:
                import historique
                if historique.actif():
                    hv = historique.carte(cib, chasseur=True)
                    if hv:
                        nv = list(nv) + hv
                        if bassin:
                            bassin.ajouter(hv)
                        st["historique"] = st.get("historique", 0) + 1
            except Exception as e:
                print("Historique (chasseur) : " + repr(e), flush=True)
        # 7 nov 2026 (« regarde tous les no sales ») : aucune vente de LA carte -> la recherche des cartes similaires
        if nv is not None and _hit(cib) and not valeur_ou_saison(a, list(nv) + (bassin.candidats(cib) if bassin else []), [], cib=cib):
            nl = verif(cible_large(cib), prio=True) if k == "prio" else verif(cible_large(cib))
            if nl:
                nv = list(nv) + list(nl)
        if k == "prio" and nv is not None:
            st.setdefault("_prio_cov", {})[str(a.get("item_id"))] = True
        dv = st.pop("_dern_verif", None)
        st["_vus"].discard(a.get("item_id"))
        _juger(a, r, nv or [], [], maint, deals, st, bassin=bassin, verif=None)
        if d is not None:
            _publier(d, deals, maint, st)
        # 30 oct 2026 : l'encan d'un vendeur suivi, deja garde sans valeur, prend la valeur trouvee
        s_ = (st.get("_suivis") or {}).get(str(a.get("item_id")))
        if s_ is not None and not s_.get("valeur"):
            va = valeur_ou_saison(a, (nv or []) + (bassin.candidats(cib) if bassin else []), [], cib=cib)
            if va:
                s_.update(valeur=va[0], n=va[2], vendues=va[3], mise_max=round(prix_max(va[0], taxe=taxe_de(a, valeur=va[0])) - port_eff(a.get("port_cad")), 2))
        if dv:
            _noter_journal(st, a, r, cib, dv)


def _noter_couverture(st, maint):
    """31 oct 2026 : combien de cartes des 4 vendeurs ont ete analysees ce tour (valeur trouvee ou ventes cherchees)."""
    cov, vend = st.get("_prio_cov") or {}, st.get("_prio_v") or {}
    par = {}
    for k, ok in cov.items():
        p = par.setdefault(vend.get(k) or "?", [0, 0])
        p[1] += 1
        p[0] += 1 if ok else 0
    st["_couverture"] = {"le": maint.isoformat(timespec="seconds"), "total": len(cov), "faites": sum(1 for v in cov.values() if v),
                         "par_vendeur": par, "ids": {k: [vend.get(k) or "?", bool(ok)] for k, ok in cov.items()}}


def _recompter_couverture(cov):
    """7 nov 2026 (« 442 / 442 · 100 % » en haut, « cf31 291/321 · remi 97/104 » dessous) : le total et le detail par
    vendeur se refont des memes cartes (ids), jamais comptees deux fois."""
    ids = cov.get("ids") or {}
    if not ids:
        return cov
    par = {}
    for v, ok in ids.values():
        p = par.setdefault(v or "?", [0, 0])
        p[1] += 1
        p[0] += 1 if ok else 0
    cov.update(total=len(ids), faites=sum(1 for _v, ok in ids.values() if ok), par_vendeur=par)
    return cov


def _sauver(d, deals, maint, st, **champs):
    garde_ = _ranger(d, deals, maint)
    st.pop("_vus", None)
    st.pop("_tard", None)
    nouveaux_pres = st.pop("_pres", {})
    nouveaux_retires = st.pop("_retires", [])
    journal = st.pop("_journal", [])
    nouveaux_suivis = st.pop("_suivis", None)
    st.pop("_dern_verif", None)
    st.pop("_res", None)
    st.pop("_sortie", None)
    try:                                             # 25 nov 2026 : le registre des annonces jugees (aubaines manquees)
        import manquees
        manquees.vider()
    except Exception as e:
        print("Manquees (vider) : " + repr(e)[:200], flush=True)
    couverture = st.pop("_couverture", None)
    st.pop("_prio_cov", None)
    st.pop("_prio_v", None)
    with _verrou:
        d2 = lire()
        if couverture:
            d2["prio_couverture"] = couverture
        retires = _noter_retires(d2, nouveaux_retires)
        garde_ = [x for x in _garder_lu(d2, garde_) if str(x["item_id"]) not in retires]
        ids = {x["item_id"] for x in garde_}
        pres = {x["item_id"]: x for x in d2.get("pres") or []}
        pres.update(nouveaux_pres)
        lim = (maint - timedelta(hours=FRAICHEUR_EBAY_H)).isoformat()
        pres_l = sorted((x for k, x in pres.items() if k not in ids and str(k) not in retires and str(x.get("vu_le") or "") >= lim),
                        key=lambda x: x["ratio"])[:300]
        d2.update(deals=garde_, pres=pres_l, **champs)
        if len(garde_) >= 5:                              # la derniere bonne liste, en secours
            d2["secours"] = {"le": maint.isoformat(timespec="seconds"), "deals": garde_[:120]}
        elif d2.get("secours"):                           # 27 oct 2026 (revue) : le secours perd ses annonces finies / retirees
            d2["secours"]["deals"] = [x for x in d2["secours"].get("deals") or [] if str(x.get("item_id")) not in retires and encore_ouvert(x, maint)]
        if "verif" in d:
            d2["verif"] = d["verif"]
        if journal:
            d2["journal"] = ((d2.get("journal") or []) + journal)[-JOURNAL_MAX:]
        if nouveaux_suivis is not None:                  # 29 oct : les encans de veterans des vendeurs suivis (ce tour-ci)
            vieux = {str(x.get("item_id")): x for x in d2.get("suivis") or [] if encore_ouvert(x, maint)
                     and str(x.get("vu_le") or "") >= (maint - timedelta(hours=FRAICHEUR_EBAY_H)).isoformat()}
            for k, x in nouveaux_suivis.items():
                vieux[str(k)] = _fusion_suivi(vieux.get(str(k)), x)
            # 30 oct 2026 : la limite garde d'abord Savage, Remi, CF31 et Slab Sharks (Slab Sharks a enormement d'encans)
            d2["suivis"] = sorted((x for k, x in vieux.items() if k not in ids and str(k) not in retires),
                                  key=lambda x: (rang_ordre(x.get("vendeur")), str(x.get("fin"))))[:_env_int("LR_SUIVIS_MAX", SUIVIS_MAX)]
        _diag(d2, **st)
        _ecrire(d2)
    try:                                                 # 5 nov 2026 : les encans suivis, pour apprendre la chance de les gagner
        import chances
        chances.archiver([x for x in garde_ if x.get("encan")] + [x for x in d2.get("suivis") or [] if x.get("valeur")])
    except Exception as e:
        print("Chances (archive) : " + repr(e), flush=True)
    return garde_


PUBLIER_S = 30


def _garder_lu(d2, garde_):
    """3 nov 2026 (revue) : pendant un tour du chasseur (sa copie date du debut), une fiche a pu lire le prix en direct
    (maj_prix) ou corriger la valeur (corriger) : ces chiffres plus recents ne sont pas ecrases par la copie du chasseur."""
    frais = {str(y.get("item_id")): y for y in d2.get("deals") or []}
    for x in garde_:
        y = frais.get(str(x.get("item_id")))
        if not y:
            continue
        if y.get("prix_lu_le") and str(y["prix_lu_le"]) >= str(x.get("vu_le") or "") and y.get("prix_lu_le") != x.get("prix_lu_le"):
            for k in ("total", "port", "mises", "fin", "prix_lu_le"):
                if y.get(k) is not None:
                    x[k] = y[k]
        if y.get("corrige_le") and str(y["corrige_le"]) >= str(x.get("vu_le") or "") and y.get("valeur"):
            x.update(valeur=y["valeur"], corrige_le=y["corrige_le"])
        if x.get("valeur") and (y.get("prix_lu_le") or y.get("corrige_le")):
            x["ratio"] = round((x.get("total") or 0) / x["valeur"], 3)
            if x.get("encan") and not x.get("mise_perso"):
                x["mise_max"] = round(prix_max(x["valeur"], taxe=taxe_de(x, valeur=x["valeur"])) - port_eff(x.get("port")), 2)
    return garde_


def _fusion_suivi(vieux, x):
    """31 oct 2026 : un encan suivi deja valorise (entre deux tours) garde sa valeur, mais prend la mise, le port et la fin
    du moment (avant : la nouvelle mise etait ignoree, ou la valeur effacee a la fin du tour)."""
    if vieux and vieux.get("valeur") and not x.get("valeur"):
        y = dict(x)
        for k in ("valeur", "n", "vendues"):
            y[k] = vieux.get(k)
        y["mise_max"] = round(prix_max(vieux["valeur"], taxe=taxe_de(x, valeur=vieux["valeur"])) - port_eff(x.get("port")), 2)
        return y
    return x


def _publier(d, deals, maint, st, force=False):
    """30 oct 2026 (Mathieu : « les deals doivent arriver aussitot qu'ils sont calcules, pas en mega batch aux heures ») :
    pendant un tour, les deals et les encans des gros vendeurs trouves jusqu'ici sont publies (au plus aux 30 s), sans
    attendre la fin de l'etape. La fin de l'etape (_sauver) fait le reste (retraits, journal, statistiques)."""
    if not force and time.time() - st.get("_pub_le", 0) < PUBLIER_S:
        return False
    st["_pub_le"] = time.time()
    garde_ = _ranger(d, deals, maint)
    ns = dict(st.get("_suivis") or {})
    with _verrou:
        d2 = lire()
        retires = {str(k) for k in (d2.get("retires") or {})}
        d2["deals"] = [x for x in _garder_lu(d2, garde_) if str(x["item_id"]) not in retires]
        if ns:
            ids = {str(x["item_id"]) for x in d2["deals"]}
            vieux = {str(x.get("item_id")): x for x in d2.get("suivis") or [] if encore_ouvert(x, maint)}
            for k, x in ns.items():
                vieux[str(k)] = _fusion_suivi(vieux.get(str(k)), x)
            d2["suivis"] = sorted((x for k, x in vieux.items() if k not in ids and k not in retires),
                                  key=lambda x: (rang_ordre(x.get("vendeur")), str(x.get("fin"))))[:_env_int("LR_SUIVIS_MAX", SUIVIS_MAX)]
        _ecrire(d2)
    return True


def _memes(r, annonces):
    """Les annonces a juger pour une requete. Recrue : la carte exacte de la requete. Vedette (« Gretzky auto ») : toutes
    les cartes de ce joueur (autos, patchs, numerotees...) ; chacune est jugee sur les ventes de SA carte, comme les flux."""
    import cartes_match
    if not r.get("vedette"):
        return cartes_match.filtrer(r["q"], annonces)
    nom = cartes_match.norm(r.get("joueur") or "") if hasattr(cartes_match, "norm") else str(r.get("joueur") or "").lower()
    der = nom.split()[-1] if nom else ""
    l = [a for a in annonces if der and der in (a.get("titre") or "").lower() and cartes_match.est_carte(a.get("titre") or "")]
    return None, l, []


def chasser(n=PAR_TOUR, rechercher=None, bassin=None, vedettes=False):
    """Prix fixe : n requetes joueur (on reprend la ou on etait), les annonces les plus RECENTES d'abord (les bons prix
    partent vite) ; deals gardes 48 h."""
    import cartes_match
    import ebay_compte
    rechercher = rechercher or ebay_compte.rechercher
    bassin = bassin if bassin is not None else bassin_partage()
    d = lire()
    reqs = requetes()
    cle = "curseur"
    if vedettes:                                         # 29 oct 2026 : admin « Chasser veterans et legendes maintenant »
        reqs, cle = [r for r in reqs if r.get("vedette")], "curseur_v"
    if not reqs:
        return {"ok": True, "deals": 0}
    i0 = int(d.get(cle) or 0) % len(reqs)
    lot = (reqs[i0:] + reqs[:i0])[:n]
    maint = datetime.now(timezone.utc)
    deals = {x["item_id"]: x for x in d.get("deals") or []}
    st = {}
    verif = _verificateur(d, st, bassin)
    _VERIF_FORCE["f"] = verif                      # 18 nov 2026 : pour rafraichir une valeur perimee (JOURS_FRAIS)
    for i_r, r in enumerate(lot):
        _progres(detail=f"{i_r + 1}/{len(lot)}")
        try:
            fixes = rechercher(r["q"], categorie="261328", limite=100, fond=True, recentes=True)
        except (RuntimeError, OSError):
            st["erreurs_ebay"] = st.get("erreurs_ebay", 0) + 1
            break
        st["requetes"] = st.get("requetes", 0) + 1
        _c, memes, _e = _memes(r, fixes)
        # chaque annonce a SA valeur, celle des ventes de la MEME carte (2 au moins), sinon pas de deal
        # 29 oct 2026 : « Wayne Gretzky auto » melange toutes ses cartes : une recherche SoldComps pour ca ne sert a rien
        # (credits perdus). Les vedettes : ventes en cache seulement ; chaque carte a sa verification ciblee au besoin
        brut_v, err = _ventes(r["q"], cache_seul=bool(r.get("vedette")))
        if err:
            k = _cle_erreur(err)
            st[k] = st.get(k, 0) + 1
        bassin.ajouter(brut_v)
        med = cartes_match.mediane_robuste([_total(x) for x in memes])[0] if memes else None
        comps = sorted(({"titre": x["titre"], "total": _total(x), "photo": x.get("photo"), "url": x.get("url")} for x in memes),
                       key=lambda x: abs(x["total"] - (med or 0)))[:8]
        if r.get("vedette"):
            comps = []                                   # des cartes differentes du meme joueur : pas des comparables
        for a in memes:
            _juger(a, r, brut_v, memes, maint, deals, st, comps=comps, bassin=bassin, verif=verif)
        _publier(d, deals, maint, st)
    _verifier_tard(st, deals, maint, bassin, verif, d)          # 29 oct : les hits a prix fixe des vedettes aussi
    garde_ = _sauver(d, deals, maint, st, **{cle: (i0 + len(lot)) % len(reqs)}, maj=maint.isoformat(timespec="seconds"))
    return {"ok": True, "deals": len(garde_), "nouveaux": st.get("deals", 0), "stats": st}


def encans(n=PAR_TOUR_ENCANS, rechercher=None, bassin=None, vedettes=False):
    """26 oct 2026 (Mathieu : « aucune enchere se terminant ? ») : chaque heure, n recherches d'ENCANS (ceux qui finissent
    le plus tot, 48 h et moins) : toute la liste en 3 h. La valeur vient des ventes
    deja connues (le bassin) et, pour un encan prometteur qui finit dans 3 h, d'une recherche ciblee."""
    import ebay_compte
    rechercher = rechercher or ebay_compte.rechercher
    bassin = bassin if bassin is not None else bassin_partage()
    d = lire()
    reqs = requetes()
    cle = "curseur_e"
    if vedettes:
        reqs, cle = [r for r in reqs if r.get("vedette")], "curseur_ev"
    if not reqs:
        return {"ok": True}
    i0 = int(d.get(cle) or 0) % len(reqs)
    lot = (reqs[i0:] + reqs[:i0])[:n]
    maint = datetime.now(timezone.utc)
    deals = {x["item_id"]: x for x in d.get("deals") or []}
    st = {}
    verif = _verificateur(d, st, bassin)
    _VERIF_FORCE["f"] = verif                      # 18 nov 2026 : pour rafraichir une valeur perimee (JOURS_FRAIS)
    for i_r, r in enumerate(lot):
        _progres(detail=f"{i_r + 1}/{len(lot)}")
        try:
            ench = rechercher(r["q"], categorie="261328", limite=100, fond=True, encheres=True)
        except (RuntimeError, OSError):
            st["erreurs_ebay"] = st.get("erreurs_ebay", 0) + 1
            break
        st["requetes_encans"] = st.get("requetes_encans", 0) + 1
        _c, memes_e, _e = _memes(r, ench)
        if not memes_e:
            continue
        brut_v, _err = _ventes(r["q"], cache_seul=True)
        for a in memes_e:
            _juger(a, r, brut_v or [], [], maint, deals, st, bassin=bassin, verif=verif)
        _publier(d, deals, maint, st)
    _verifier_tard(st, deals, maint, bassin, verif, d)
    garde_ = _sauver(d, deals, maint, st, **{cle: (i0 + len(lot)) % len(reqs)})
    return {"ok": True, "deals": len(garde_), "stats": st}


# 26 oct 2026 (Mathieu : « on doit trouver le maximum ») : en plus des recherches par joueur, des FLUX larges : toutes les
# nouvelles annonces et tous les encans qui finissent de ces familles de cartes, chaque heure (200 annonces par appel).
# Chaque annonce est jugee sur les ventes de SA carte (le bassin), comme les autres.
FLUX = [("young guns", "hockey"), ("young guns canvas", "hockey"), ("young guns exclusives", "hockey"),
        ("upper deck rookie auto", "hockey"), ("rookie patch auto hockey", "hockey"), ("future watch auto", "hockey"),
        ("sp authentic rookie", "hockey"), ("the cup rookie", "hockey"), ("o-pee-chee platinum rookie", "hockey"),
        ("psa 10 rookie hockey", "hockey"), ("upper deck ice rookie", "hockey"), ("artifacts rookie", "hockey"),
        ("black diamond rookie", "hockey"), ("synergy rookie", "hockey"), ("upper deck numbered rookie", "hockey"),
        ("mcdavid", "hockey"), ("bedard", "hockey"),
        ("prizm rookie", None), ("topps chrome rookie", None), ("bowman chrome 1st auto", None)]


# 27 oct 2026 (Mathieu : « pourquoi c'est juste des Young Guns ? ») : les hits des autres produits (autos, patchs,
# numerotees). 5 flux par heure en rotation : chacun revient aux 3 h, l'appel eBay le plus cher reste borne.
FLUX_HITS = [("ud black auto", "hockey"), ("spx auto patch", "hockey"), ("patch auto /99 hockey", "hockey"),
             ("auto patch /49 hockey", "hockey"), ("auto /25 hockey", "hockey"), ("1/1 hockey card", "hockey"),
             ("the cup auto patch", "hockey"), ("sp game used auto", "hockey"), ("premier auto patch", "hockey"),
             ("ice auto patch", "hockey"), ("artifacts auto patch", "hockey"), ("trilogy auto", "hockey"),
             ("ultimate collection auto", "hockey"), ("black diamond auto", "hockey"), ("synergy auto", "hockey"),
             # 28 oct 2026 (Mathieu : « ou sont les cartes auto patch de veterans ou de legendes ? »)
             ("legends auto hockey", "hockey"), ("legends patch hockey", "hockey"), ("veteran auto patch hockey", "hockey"),
             ("game used auto patch hockey", "hockey"), ("sp legendary signatures", "hockey"), ("ud legends auto", "hockey"),
             ("signature moments auto", "hockey"), ("the cup legends", "hockey"), ("sp signature edition auto", "hockey"),
             ("leaf auto hockey", "hockey"), ("tag patch hockey", "hockey"), ("letter patch hockey", "hockey"),
             ("gretzky auto", "hockey"), ("lemieux auto", "hockey"), ("crosby auto", "hockey"), ("ovechkin auto", "hockey"),
             ("patrick roy auto", "hockey"), ("mcdavid auto patch", "hockey"),
             # 13 nov 2026 : la Lundell Metal Universe Precious Metal Gems Red /100, vue dans le Radar Pro seulement
             ("precious metal gems hockey", "hockey"), ("signature materials hockey", "hockey"), ("honorable numbers", "hockey")]
HITS_PAR_TOUR = 16               # 28 oct (soir) : 16 par heure : tous les flux de hits en ~2 h


def flux_hits(curseur):
    """Les flux de hits de ce tour, et le curseur du prochain."""
    if os.environ.get("LR_DEALS_FLUX") or not FLUX_HITS:
        return [], 0
    i0 = int(curseur or 0) % len(FLUX_HITS)
    return (FLUX_HITS[i0:] + FLUX_HITS[:i0])[:HITS_PAR_TOUR], (i0 + HITS_PAR_TOUR) % len(FLUX_HITS)


# 29 oct 2026 (Mathieu : « au moins une centaine de deals autres que des Young Guns en encheres, comme chez savage, remi,
# cf_31, dc sports 87, slab shark et d'autres particuliers. Je les veux TOUS ») : des vendeurs suivis. Chaque heure : leurs
# encans qui finissent dans 48 h (toutes cartes, pas seulement des recrues) et leurs nouvelles annonces a prix fixe.
# La liste se regle dans la console admin (pseudos eBay exacts) ou avec LR_DEALS_VENDEURS (« a;b;c »).
# 29 oct 2026 (Mathieu : « on doit passer toutes les cartes de ces vendeurs et des autres gros vendeurs de cartes de hockey,
# ensuite on analyse le reste ») : pseudos verifies sur eBay le 29 oct. CF31 = « cf31_sports_cards » (pas « cf_31 »).
# Groupe 1 : les specialistes du hockey ; groupe 2 : les mega-vendeurs multi-sports (leurs cartes de hockey seulement).
# 16 nov 2026 (Mathieu : « ajouter ce vendeur dans les suivis comme Savage, CF31 », THE HOBBY SPOT and QCB, Canada, 24K
# ventes ; pseudo lu dans « A propos » de sa boutique)
# 25 nov 2026 (Mathieu : « Minting, est-ce qu'on les regarde ? », photo « Mintink Trading Cards (13997) ») : pseudo « mintink »,
# lu sur sa boutique eBay (ebay.ca/str/mintink, lien « _ssn=mintink ») ; Vaughan / Toronto, 58 000 ventes, des encans
VENDEURS_DEFAUT = ["savage.cards", "remi-card-trader", "cf31_sports_cards", "slabsharksinc", "wests01", "thehobbyspot_dot_ca",     # hockey
                   "mintink",
                   "ultsportscards", "rakesecret", "sforget76", "dcsports87", "probstein123"]                 # + mega-vendeurs
# 30 oct 2026 (Mathieu : « toujours passer le scan avec Savage en premier, ensuite Remi, ensuite CF31, Slab Sharks et le
# reste ») : ces 4 vendeurs sont cherches SEULS (chacun ses pages d'encans, jamais noyes dans un groupe), dans cet ordre,
# avant tous les autres ; leurs deals et leurs encans passent aussi devant a l'ecran, dans le meme ordre.
VENDEURS_PRIORITE = ["savage.cards", "remi-card-trader", "cf31_sports_cards", "slabsharksinc"]


# 2 nov 2026 (Mathieu : « les pages comme Probstein et DC Sports : on les considere en dernier, si on n'a rien trouve
# d'autre ; on doit favoriser les places honnetes et les petits vendeurs, c'est la que les deals sont ») : les maisons
# d'encans a tres gros volume (consignation) passent en dernier. Raison : leurs encans finissent pres du prix du marche
# (beaucoup d'acheteurs), et des accusations d'encheres gonflees ont circule dans le hobby (non prouvees). On ne les
# montre jamais aux utilisateurs avec une etiquette : elles sont seulement classees apres tout le reste.
# LR_DEALS_DERNIER (separes par ;) remplace la liste sans toucher au code.
VENDEURS_DERNIER = ["probstein123", "dcsports87"]
GROS_VENDEUR = 200_000                   # evaluations eBay : au-dela, une maison d'encans / de consignation
PETIT_VENDEUR = 5_000                    # en dessous : un petit vendeur (la ou sont les deals)


def vendeurs_dernier():
    e = os.environ.get("LR_DEALS_DERNIER")
    l = [x.strip() for x in e.split(";")] if e else VENDEURS_DERNIER
    return {x.lower() for x in l if x}


def rang_honnete(x):
    """0 petit vendeur, 1 moyen ou inconnu, 2 tres gros vendeur, 3 dernier recours (maisons a volume)."""
    v = str(x.get("vendeur") or "").lower()
    if v and v in vendeurs_dernier():
        return 3
    try:
        sc = int(x.get("vendeur_score")) if x.get("vendeur_score") not in (None, "") else None
    except (TypeError, ValueError):
        sc = None
    if sc is None:
        return 1
    return 0 if sc < PETIT_VENDEUR else 2 if sc >= GROS_VENDEUR else 1


def rang_vendeur(v):
    """0 Savage, 1 Remi, 2 CF31, 3 Slab Sharks, 4 les autres vendeurs suivis, 5 le reste, 7 les maisons a volume."""
    v = str(v or "").lower()
    if v in vendeurs_dernier():
        return 7
    if v in VENDEURS_PRIORITE:
        return VENDEURS_PRIORITE.index(v)
    return 4 if v and v in {x.lower() for x in vendeurs_suivis()} else 5


# 12 nov 2026 (Mathieu : « les vendeurs dont les encans finissent le plus sous la mediane des last sold : on passe toutes
# leurs annonces avant les autres ; Savage, Remi et CF31 : pas de port, on ramasse ») : l'ORDRE des vendeurs suit leurs
# encans finis (chances.perf_vendeurs : prix final + port, contre la valeur), le moins cher pour nous d'abord. Rien a l'ecran.
RAMASSAGE_DEFAUT = ("savage.cards", "remi-card-trader", "cf31_sports_cards")
PERF_N_MIN = 5


def _perf(v, ramassage=None):
    try:
        import chances
        x = (chances.perf_vendeurs(RAMASSAGE_DEFAUT if ramassage is None else ramassage).get("vendeurs") or {}).get(str(v or "").lower())
    except Exception:
        return None
    return x["score"] if x and x["n"] >= PERF_N_MIN else None


def ordre_priorite(ramassage=None):
    """Les vendeurs prioritaires, du moins cher au plus cher pour nous (sans donnees : la moyenne, dans l'ordre d'origine)."""
    try:
        import chances
        moy = chances.perf_vendeurs(RAMASSAGE_DEFAUT if ramassage is None else ramassage).get("moyenne") or 1.0
    except Exception:
        moy = 1.0
    cle = {v: (_perf(v, ramassage) if _perf(v, ramassage) is not None else moy, i) for i, v in enumerate(VENDEURS_PRIORITE)}
    return sorted(VENDEURS_PRIORITE, key=lambda v: cle[v])


def rang_ordre(v, ramassage=None):
    """La cle de tri d'un vendeur : les prioritaires d'abord (dans l'ordre de leurs encans), puis les vendeurs suivis et le
    reste, chacun du moins cher au plus cher pour nous ; les maisons a volume en dernier."""
    v = str(v or "").lower()
    r = rang_vendeur(v)
    if r >= 7:
        return 7.0
    if r < len(VENDEURS_PRIORITE):
        return float(ordre_priorite(ramassage).index(v))
    s = _perf(v, ramassage)
    return r + (min(0.98, max(0.0, s - 0.4)) if s is not None else 0.99)


def groupes_vendeurs(vs=None):
    """Les recherches de vendeurs, dans l'ordre : chaque prioritaire seul, puis les autres par groupes de 5."""
    vs = list(vs if vs is not None else vendeurs_suivis())
    prio = [v for p in ordre_priorite() for v in vs if v.lower() == p]
    autres = sorted([v for v in vs if v.lower() not in VENDEURS_PRIORITE and v.lower() not in vendeurs_dernier()], key=rang_ordre) \
        + [v for v in vs if v.lower() in vendeurs_dernier()]                   # 2 nov 2026 : les maisons a volume en dernier
    return [[v] for v in prio] + [autres[k:k + VENDEURS_PAR_APPEL] for k in range(0, len(autres), VENDEURS_PAR_APPEL)]
VENDEURS_PAR_APPEL = 5                   # 5 vendeurs par recherche : chaque groupe a ses 10 pages d'encans (2 000)
VENDEURS_V = 4                  # 25 nov 2026 : + mintink ; 16 nov : + thehobbyspot_dot_ca (ajoutes aux listes deja reglees)


def vendeurs_suivis():
    e = os.environ.get("LR_DEALS_VENDEURS")
    if e:
        return [x.strip() for x in e.split(";") if x.strip()]
    d = lire_vite()
    v = d.get("vendeurs")
    if not isinstance(v, list):
        return list(VENDEURS_DEFAUT)
    if int(d.get("vendeurs_v") or 0) < VENDEURS_V:
        # 29 oct 2026 : une liste reglee avant : « cf_31 » corrige, et les nouveaux gros vendeurs de hockey ajoutes
        v = ["cf31_sports_cards" if x.lower() == "cf_31" else x for x in v]
        v += [x for x in VENDEURS_DEFAUT if x.lower() not in {y.lower() for y in v}]
        ordre = {x.lower(): i for i, x in enumerate(VENDEURS_DEFAUT)}
        v.sort(key=lambda x: ordre.get(x.lower(), len(ordre)))
    return list(v)


def tester_vendeurs(rechercher=None, maint=None):
    """29 oct 2026 (Mathieu : « Top vendeurs : toujours rien ») : l'admin voit, vendeur par vendeur, ce qu'eBay renvoie
    MAINTENANT (encans et prix fixe de la categorie des cartes) et pourquoi chaque encan est garde ou non. 2 recherches
    eBay par vendeur, aucun credit SoldComps."""
    import cartes_match
    import ebay_compte
    rechercher = rechercher or ebay_compte.rechercher
    maint = maint or datetime.now(timezone.utc)
    out = []
    for v in vendeurs_suivis()[:12]:
        x = {"vendeur": v, "encans": 0, "prix_fixe": 0, "gardes": 0, "raisons": {}, "exemples": [], "erreur": None}
        for ench in (True, False):
            try:
                l = rechercher("", categorie="261328", limite=200, fond=False, encheres=ench, recentes=not ench, flux=True, vendeurs=[v])
            except (RuntimeError, OSError, TypeError) as e:
                x["erreur"] = str(e)[:200]
                break
            x["encans" if ench else "prix_fixe"] = len(l)
            if not ench:
                continue
            st = {}
            for a in l:
                k = (_noter_suivi(st, a, None, maint) or "ok") if cartes_match.est_carte(a.get("titre") or "") else "pas_carte"
                x["raisons"][k] = x["raisons"].get(k, 0) + 1
                if k == "ok":
                    x["gardes"] += 1
                    if len(x["exemples"]) < 3:
                        x["exemples"].append(a.get("titre") or "")
        out.append(x)
    d = lire_vite()
    lim = (maint - timedelta(hours=6)).isoformat()
    return {"ok": True, "vendeurs": out, "suivis_fichier": len(d.get("suivis") or []),
            "suivis_frais": sum(1 for y in d.get("suivis") or [] if str(y.get("vu_le") or "") >= lim),
            "deals_vendeurs": sum(1 for y in d.get("deals") or [] if y.get("flux") == "vendeurs")}


VENDEURS_PERSO_MAX = 3            # 30 oct 2026 : « mes vendeurs a moi » (Pro), par compte
VENDEURS_PERSO_TOTAL = 30         # tous comptes confondus : le budget eBay du chasseur


def regler_vendeurs_perso(compte, liste):
    """Les vendeurs ajoutes par un compte : chasses avec les vendeurs suivis (apres eux). -> la liste gardee."""
    l = []
    for x in liste or []:
        x = re.sub(r"[^A-Za-z0-9._-]", "", str(x).strip().lstrip("@"))[:64].lower()
        if x and x not in l:
            l.append(x)
    l = l[:VENDEURS_PERSO_MAX]
    with _verrou:
        d = lire()
        p = d.get("vendeurs_perso") if isinstance(d.get("vendeurs_perso"), dict) else {}
        if l:
            p[str(compte)] = l
        else:
            p.pop(str(compte), None)
        d["vendeurs_perso"] = p
        _ecrire(d)
    return l


def vendeurs_perso():
    """Les vendeurs ajoutes par les comptes (sans les suivis), les plus demandes d'abord, 30 au plus."""
    p = lire_vite().get("vendeurs_perso") or {}
    suivis = {v.lower() for v in vendeurs_suivis()}
    compte = {}
    for l in p.values():
        for v in l or []:
            if v.lower() not in suivis:
                compte[v.lower()] = compte.get(v.lower(), 0) + 1
    return [v for v, _n in sorted(compte.items(), key=lambda kv: -kv[1])][:VENDEURS_PERSO_TOTAL]


def groupes_chasse():
    """Toutes les recherches de vendeurs d'un tour : les suivis (prioritaires seuls d'abord), puis les vendeurs ajoutes
    par les comptes, en leurs propres groupes de 5."""
    pv = vendeurs_perso()
    return groupes_vendeurs(vendeurs_suivis()) + [pv[k:k + VENDEURS_PAR_APPEL] for k in range(0, len(pv), VENDEURS_PAR_APPEL)]


# 11 nov 2026 (Mathieu : « comme on a discute mille et une fois : l'app passe d'abord au travers de TOUTES les annonces de
# Savage, Remi et CF31 ; ensuite tout le reste, les petits vendeurs ; a la fin, Slab Sharks, Probstein, puis DC Sports ») :
# les trois phases du tour de chasse
VENDEURS_FIN = ["slabsharksinc"]          # avec les maisons a volume (VENDEURS_DERNIER), dans cet ordre, a la toute fin


def phases_chasse():
    """-> (debut, milieu, fin) : listes de groupes de vendeurs. Debut : Savage, Remi, CF31 (chacun seul). Fin : Slab Sharks,
    Probstein, DC Sports (chacun seul). Milieu : les autres vendeurs suivis et ceux ajoutes par les comptes (groupes de 5)."""
    vs, pv = vendeurs_suivis(), vendeurs_perso()
    der = vendeurs_dernier()
    ordre_fin = VENDEURS_FIN + [x for x in VENDEURS_DERNIER if x in der] + sorted(x for x in der if x not in VENDEURS_DERNIER)
    tous = vs + [v for v in pv if v.lower() not in {x.lower() for x in vs}]
    debut = [[v] for p in VENDEURS_LONGS for v in tous if v.lower() == p]
    fin = [[v] for p in ordre_fin for v in tous if v.lower() == p]
    pris = {g[0].lower() for g in debut + fin}
    autres = [v for v in tous if v.lower() not in pris]
    return debut, [autres[k:k + VENDEURS_PAR_APPEL] for k in range(0, len(autres), VENDEURS_PAR_APPEL)], fin


def regler_vendeurs(liste):
    l = []
    for x in liste or []:
        x = re.sub(r"[^A-Za-z0-9._-]", "", str(x).strip().lstrip("@"))[:64]
        if x and x.lower() not in [y.lower() for y in l]:
            l.append(x)
    with _verrou:
        d = lire()
        d["vendeurs"] = l[:40]
        d["vendeurs_v"] = VENDEURS_V
        _ecrire(d)
    return l[:40]


# 7 nov 2026 (Mathieu : « on doit s'assurer de capter toutes les ventes fixes et encheres des petits vendeurs eBay, les deals
# sont surtout la ») : chaque tour, un BALAYAGE de toute la categorie hockey (sans mot-cle), apres Savage, Remi et CF31 et
# avant les flux de recrues et de hits : les nouvelles annonces a prix fixe depuis le dernier tour (jusqu'a
# BALAYAGE_PAGES_FIXE pages de 200) et les encans qui finissent le plus tot (BALAYAGE_PAGES_ENCANS pages de 200, 24 h et
# moins). Les maisons a volume et les tres gros vendeurs sont sautes (deja couverts ailleurs).
BALAYAGE_PAGES_FIXE = 5
BALAYAGE_PAGES_ENCANS = 5
BALAYAGE_ASPECT = "Sport:{Ice Hockey}"
# 8 nov 2026 (Mathieu : « on devrait l'avoir cette carte », une Poitras Future Watch Auto Inscribed /999 a 19 h de la fin,
# 15 mises) : les 1 000 encans hockey qui finissent le plus tot ne couvrent que quelques heures (des milliers de cartes a 1 $).
# Un 2e passage, les encans dont la mise est deja de 30 $ et plus, couvre les 24 h entieres (les cartes qui comptent)
# 8 nov 2026 (une Martone Young Guns finie a 28 $, 2 mises, pas vue) : 15 $ et plus, jusqu'a 10 pages (2 000 encans)
BALAYAGE_PRIX_MIN = 15
BALAYAGE_PAGES_GROS = 10


def petit_ou_moyen(a):
    """Un vendeur qui n'est ni une maison a volume, ni un tres gros vendeur (200 000 evaluations et plus)."""
    return rang_honnete(a) < 2


def balayer(rechercher, bassin, d, deals, st, maint, verif):
    """Le balayage des petits vendeurs (prix fixe recents + encans qui finissent). -> nombre d'annonces jugees."""
    import cartes_match
    r = {"q": None, "flux": "petits vendeurs", "sport": "hockey", "joueur": None}
    juges = set()
    dernier = str(d.get("balayage_le") or "")
    limite_fin = (maint + timedelta(hours=ENCAN_H)).isoformat().replace("+00:00", "Z")
    n = 0
    pf, pe = _env_int("LR_BALAYAGE_FIXE", BALAYAGE_PAGES_FIXE), _env_int("LR_BALAYAGE_ENCANS", BALAYAGE_PAGES_ENCANS)
    for ench, page in [(False, k) for k in range(pf)] + [(True, k) for k in range(pe)]:
        if ench is False and st.get("_bal_fixe_fini"):
            continue
        try:
            l = rechercher("", categorie="261328", limite=200, fond=True, encheres=ench, recentes=not ench, flux=True,
                           offset=200 * page, aspects=BALAYAGE_ASPECT)
        except (RuntimeError, OSError, TypeError):
            st["erreurs_ebay"] = st.get("erreurs_ebay", 0) + 1
            if ench:
                break
            st["_bal_fixe_fini"] = True
            continue
        st["requetes_flux"] = st.get("requetes_flux", 0) + 1
        st["balayage_" + ("encans" if ench else "fixe")] = st.get("balayage_" + ("encans" if ench else "fixe"), 0) + len(l)
        bons = [a for a in l if cartes_match.est_carte(a.get("titre") or "") and petit_ou_moyen(a)]
        _vitrine([a for a in l if cartes_match.est_carte(a.get("titre") or "")])
        st["balayage_petits"] = st.get("balayage_petits", 0) + len(bons)
        for a in bons:
            _juger(a, r, [], [] if ench else bons, maint, deals, st, bassin=bassin, verif=verif)
            juges.add(a.get("item_id"))
            n += 1
        _publier(d, deals, maint, st)
        if not ench:
            plus_vieille = min((str(a.get("cree") or "") for a in l if a.get("cree")), default="")
            if len(l) < 150 or (dernier and plus_vieille and plus_vieille.replace("Z", "+00:00") < dernier):
                st["_bal_fixe_fini"] = True          # on a rejoint le dernier balayage (ou plus d'annonces)
        elif len(l) < 150 or not l or str(l[-1].get("fin") or "9") > limite_fin:
            break                                    # au-dela de 24 h
    st.pop("_bal_fixe_fini", None)
    pm, pg = _env_int("LR_BALAYAGE_PRIX_MIN", BALAYAGE_PRIX_MIN), _env_int("LR_BALAYAGE_GROS", BALAYAGE_PAGES_GROS)
    vus = set(st.get("_vus") or ()) | juges
    for page in range(pg if pm else 0):
        try:
            l = rechercher("", categorie="261328", limite=200, fond=True, encheres=True, flux=True, offset=200 * page,
                           aspects=BALAYAGE_ASPECT, prix_min=pm)
        except (RuntimeError, OSError, TypeError):
            st["erreurs_ebay"] = st.get("erreurs_ebay", 0) + 1
            break
        st["requetes_flux"] = st.get("requetes_flux", 0) + 1
        st["balayage_gros"] = st.get("balayage_gros", 0) + len(l)
        _vitrine([a for a in l if cartes_match.est_carte(a.get("titre") or "")])
        bons = [a for a in l if a.get("item_id") not in vus and cartes_match.est_carte(a.get("titre") or "") and petit_ou_moyen(a)]
        st["balayage_petits"] = st.get("balayage_petits", 0) + len(bons)
        for a in bons:
            _juger(a, r, [], [], maint, deals, st, bassin=bassin, verif=verif)
            n += 1
        _publier(d, deals, maint, st)
        if len(l) < 150 or not l or str(l[-1].get("fin") or "9") > limite_fin:
            break                                    # au-dela de 24 h
    # 13 nov 2026 (la Caufield Emerald Surge 1/10 PSA 8 a 115 $, fin dans moins de 48 h, ventes autour de 1 000 $) : les
    # encans RARES (auto / patch /25 et moins, 1/1) de tous les vendeurs, jusqu'a 72 h de la fin : quelques recherches ciblees
    lim_rare = (maint + timedelta(hours=ENCAN_RARE_H)).isoformat().replace("+00:00", "Z")
    for q in rares_requetes():
        try:
            l = rechercher(q, categorie="261328", limite=200, fond=True, encheres=True, flux=True, aspects=BALAYAGE_ASPECT)
        except (RuntimeError, OSError, TypeError):
            st["erreurs_ebay"] = st.get("erreurs_ebay", 0) + 1
            break
        st["requetes_flux"] = st.get("requetes_flux", 0) + 1
        bons = [a for a in l if a.get("item_id") not in vus and str(a.get("fin") or "9") <= lim_rare
                and cartes_match.est_carte(a.get("titre") or "") and rare_titre(a.get("titre"))]
        st["rares_vus"] = st.get("rares_vus", 0) + len(bons)
        for a in bons:
            vus.add(a.get("item_id"))
            _juger(a, dict(r, flux="rares"), [], [], maint, deals, st, bassin=bassin, verif=verif)
            n += 1
        _publier(d, deals, maint, st)
    return n


RARES_Q = ("auto /10", "auto /5", "auto /15", "auto /25", "patch /10", "patch /25", "1/1", "emerald auto", "superfractor",
           "gold auto /10", "rpa /25")


def rares_requetes():
    e = os.environ.get("LR_RARES_Q")                    # « auto /10;1/1 » pour remplacer la liste
    return [x.strip() for x in e.split(";") if x.strip()] if e else list(RARES_Q)


_VITRINE_JOURNAL = [0.0]


def _vitrine(l):
    """19 nov 2026 : ce que le chasseur balaie nourrit aussi la vitrine du Radar Pro (vitrine.py : la note de la carte, jamais
    une valeur ni un comparable)."""
    try:
        import vitrine
        vitrine.ajouter(l)
        # 24 nov 2026 (Mathieu : « il nous faut beaucoup de cartes a proposer ») : combien d'annonces « A la une » peut montrer,
        # au journal, une fois aux 30 minutes : pour juger avec un vrai chiffre si la regle « pas une carte neuve » en laisse assez
        if time.time() - _VITRINE_JOURNAL[0] > 1800:
            _VITRINE_JOURNAL[0] = time.time()
            e = vitrine.etat()
            print(f"Vitrine : {len(vitrine.liste(4000))} a la une · {len(vitrine.recherchees(4000))} tres recherchees · {e.get('jugees')} jugees", flush=True)
    except Exception as e:
        print("Vitrine : " + repr(e)[:160], flush=True)


def flux_liste():
    e = os.environ.get("LR_DEALS_FLUX")                 # « young guns;canvas » pour remplacer la liste
    return [(x.strip(), None) for x in e.split(";") if x.strip()] if e else FLUX


def flux(rechercher=None, bassin=None):
    """Chaque flux : les 200 annonces prix fixe les plus recentes + les 200 encans qui finissent le plus tot."""
    import cartes_match
    import ebay_compte
    rechercher = rechercher or ebay_compte.rechercher
    bassin = bassin if bassin is not None else bassin_partage()
    d = lire()
    maint = datetime.now(timezone.utc)
    deals = {x["item_id"]: x for x in d.get("deals") or []}
    st = {}
    verif = _verificateur(d, st, bassin)
    _VERIF_FORCE["f"] = verif                      # 18 nov 2026 : pour rafraichir une valeur perimee (JOURS_FRAIS)
    try:
        pages = max(1, int(os.environ.get("LR_DEALS_PAGES_ENCANS") or PAGES_ENCANS))
    except ValueError:
        pages = PAGES_ENCANS
    limite_fin = (maint + timedelta(hours=ENCAN_H)).isoformat().replace("+00:00", "Z")
    hits, curseur_h = flux_hits(d.get("curseur_h"))
    # 29 oct : les vendeurs suivis d'abord (leurs encans et leurs nouvelles annonces), par groupes de 10 vendeurs par appel
    vs = vendeurs_suivis()
    limite_suivi = (maint + timedelta(hours=ENCAN_SUIVI_H)).isoformat().replace("+00:00", "Z")
    g_debut, g_milieu, g_fin = phases_chasse()
    grps = g_debut + g_milieu + g_fin
    fin_noms = {g[0].lower() for g in g_fin}
    titres_vus = []                                   # 31 oct 2026 : pour apprendre les produits et inserts (produits_appris)

    def scanner(groupes, i0):
      for i_g, grp in enumerate(groupes, start=i0):
          _progres(detail=f"vendeurs:{i_g + 1}/{len(grps)}")
          rv = {"q": None, "flux": "vendeurs", "sport": None, "joueur": None, "suivi": True}
          # 30 oct 2026 : prix fixe : les 600 plus recentes (3 pages) ; un gros vendeur en met des centaines par jour
          # 31 oct 2026 : le groupe des gros vendeurs : leurs encans seulement (leurs prix fixes passent par les recherches normales)
          # 11 nov 2026 (« TOUTES les annonces de Savage, Remi et CF31 ») : leurs prix fixes aussi ; seuls les gros de la
          # fin (Slab Sharks, Probstein, DC Sports) : leurs encans seulement
          fixe_fini = all(v.lower() in fin_noms for v in grp)
          for ench, page in [(False, k) for k in range(PAGES_FIXE_SUIVIS)] + [(True, j) for j in range(max(pages, PAGES_SUIVIS))]:
              if not ench and fixe_fini:
                  continue
              try:
                  l = rechercher("", categorie="261328", limite=200, fond=True, encheres=ench, recentes=not ench, flux=True, offset=200 * page, vendeurs=grp)
              except (RuntimeError, OSError, TypeError):
                  st["erreurs_ebay"] = st.get("erreurs_ebay", 0) + 1
                  st["vendeurs_erreurs"] = st.get("vendeurs_erreurs", 0) + 1
                  break
              st["requetes_flux"] = st.get("requetes_flux", 0) + 1
              st["vendeurs_annonces"] = st.get("vendeurs_annonces", 0) + len(l)
              l = [a for a in l if cartes_match.est_carte(a.get("titre") or "")]
              _vitrine(l)                                 # 19 nov 2026 : la vitrine du Radar Pro (A et A+, aucune valeur)
              titres_vus.extend(a.get("titre") or "" for a in l)
              for a in l:
                  st.pop("_res", None)
                  _juger(a, rv, [], [] if ench else l, maint, deals, st, bassin=bassin, verif=verif)
                  if _prio(a) and a.get("encan") and st.get("_res"):
                      cov = st.setdefault("_prio_cov", {})
                      cov[str(a.get("item_id"))] = cov.get(str(a.get("item_id"))) or st["_res"][0] != "sans_ventes"
                      st.setdefault("_prio_v", {})[str(a.get("item_id"))] = a.get("vendeur")
                  k_s = "suivi_" + (_noter_suivi(st, a, bassin, maint) or "ok")
                  st[k_s] = st.get(k_s, 0) + 1
              _publier(d, deals, maint, st)
              if not ench and len(l) < 150:
                  fixe_fini = True                       # plus d'autres annonces a prix fixe : on passe aux encans
              if ench and (len(l) < 150 or not l or str(l[-1].get("fin") or "9") > limite_suivi):
                  break
    scanner(g_debut, 0)                                 # 1. Savage, Remi, CF31 : TOUTES leurs annonces
    # 31 oct 2026 (Mathieu : « toutes les cartes des gros vendeurs favoris TOUTES analysees avant de passer au reste ») :
    # les cartes de Savage, Remi, CF31 et Slab Sharks sans valeur sont verifiees ICI, avant les flux de hits et de recrues
    # (qui depensent le budget du chasseur) ; la reserve d'abord, puis le budget du chasseur
    tard = st.pop("_tard", [])
    st["_tard"] = [x for x in tard if x[1].get("prio")]
    _progres(detail="gros vendeurs : analyse")
    _verifier_tard(st, deals, maint, bassin, verif, d)
    st["_tard"] = [x for x in tard if not x[1].get("prio")] + st.get("_tard", [])
    _noter_couverture(st, maint)
    # 7 nov 2026 (« les deals sont surtout chez les petits vendeurs ») : le balayage de toute la categorie hockey
    _progres(detail="petits vendeurs")
    try:
        st["balayage_juges"] = balayer(rechercher, bassin, d, deals, st, maint, verif)
        st["_balayage_le"] = maint.isoformat(timespec="seconds")
    except Exception as e:
        print("Balayage des petits vendeurs : " + repr(e), flush=True)
    scanner(g_milieu, len(g_debut))                     # 2. le reste : les autres vendeurs suivis (puis les flux)
    # 28 oct 2026 (Mathieu : « les maudits deals sont encore juste des Young Guns ») : les flux larges de recrues (Young
    # Guns, rookies) un tour sur deux seulement ; les appels eBay economises vont aux hits (2 fois plus de flux de hits)
    tour_n = int(d.get("tour_n") or 0)
    recrues = flux_liste() if tour_n % 2 == 0 or os.environ.get("LR_DEALS_FLUX") else []
    tous_f = hits + recrues
    for i_f, (q, sport) in enumerate(tous_f):            # 28 oct : les hits d'abord (le budget de verification va aux hits)
        _progres(detail=f"flux:{i_f + 1}/{len(tous_f)}")
        r = {"q": None, "flux": q, "sport": sport, "joueur": None}
        # prix fixe : les 200 plus recentes ; encans : page apres page (200) tant qu'ils finissent dans 48 h
        for ench, page in [(False, 0)] + [(True, k) for k in range(pages)]:
            try:
                l = rechercher(q, categorie="261328", limite=200, fond=True, encheres=ench, recentes=not ench, flux=True, offset=200 * page)
            except (RuntimeError, OSError):
                st["erreurs_ebay"] = st.get("erreurs_ebay", 0) + 1
                break
            st["requetes_flux"] = st.get("requetes_flux", 0) + 1
            l = [a for a in l if cartes_match.est_carte(a.get("titre") or "")]
            _vitrine(l)                                 # 19 nov 2026 : la vitrine du Radar Pro (A et A+, aucune valeur)
            titres_vus.extend(a.get("titre") or "" for a in l)
            for a in l:
                _juger(a, r, [], [] if ench else l, maint, deals, st, bassin=bassin, verif=verif)
            _publier(d, deals, maint, st)
            if ench and (len(l) < 150 or not l or str(l[-1].get("fin") or "9") > limite_fin):
                break                                   # derniere page, ou on depasse 48 h
    scanner(g_fin, len(g_debut) + len(g_milieu))        # 3. a la fin : Slab Sharks, Probstein, DC Sports
    try:
        _juger_candidats(st, deals, maint, bassin, verif, d)  # 13 nov 2026 : ce que les Radars Pro ont vu
    except Exception as e:
        print("Deals (candidats du Radar) : " + repr(e)[:200], flush=True)
    _verifier_tard(st, deals, maint, bassin, verif, d)
    try:
        import produits_appris
        st["produits_appris"] = produits_appris.apprendre(titres_vus)
    except Exception as e:
        print("Produits appris : " + repr(e), flush=True)
    bal = {"balayage_le": st.pop("_balayage_le")} if st.get("_balayage_le") else {}
    garde_ = _sauver(d, deals, maint, st, curseur_h=curseur_h, tour_n=tour_n + 1, **bal)
    return {"ok": True, "deals": len(garde_), "stats": st}


# 13 nov 2026 (Mathieu : « juste etre sur qu'on ne les manquera pas », les Lundell et la Dach vues dans le Radar Pro, pas dans
# admin) : les encans trouves par les Radars Pro (toutes les recherches des abonnes) sont gardes ici ; a chaque tour, le
# chasseur les juge comme les siens (memes regles, memes credits, une seule verification par annonce)
CANDIDATS_MAX = 3000
_CAND_VERROU = threading.Lock()
CHAMPS_CAND = ("item_id", "titre", "prix_cad", "port_cad", "encan", "fin", "mises", "vendeur", "vendeur_pct", "vendeur_score",
               "url", "photo", "lieu", "cree")


def _cand_chemin():
    import comptes
    return os.path.join(comptes.DONNEES, "candidats_radar.json")


def candidats():
    try:
        with open(_cand_chemin(), encoding="utf-8") as f:
            return json.load(f) or {}
    except (OSError, ValueError):
        return {}


def proposer(annonces):
    """Des annonces vues ailleurs (Radar Pro) -> la file du chasseur. Les encans seulement (les prix fixes : deja cherches)."""
    maint = datetime.now(timezone.utc).isoformat()
    neuves = {}
    for a in annonces or []:
        if not isinstance(a, dict) or not a.get("encan") or not a.get("item_id") or not a.get("fin"):
            continue
        if str(a.get("fin")).replace("Z", "+00:00") < maint:
            continue
        x = {k: a.get(k) for k in CHAMPS_CAND if a.get(k) is not None}
        if x.get("prix_cad") is None:
            if a.get("prix") is not None:
                x["prix_cad"] = a.get("prix")
            elif a.get("total") is not None:
                x["prix_cad"], x["port_cad"] = a.get("total"), 0.0
        if x.get("prix_cad") is None:
            continue
        neuves[str(a["item_id"])] = x
    if not neuves:
        return 0
    with _CAND_VERROU:
        d = {k: v for k, v in candidats().items() if str(v.get("fin") or "").replace("Z", "+00:00") >= maint}
        d.update(neuves)
        if len(d) > CANDIDATS_MAX:
            d = dict(sorted(d.items(), key=lambda kv: str(kv[1].get("fin") or ""))[:CANDIDATS_MAX])
        try:
            with open(_cand_chemin() + ".tmp", "w", encoding="utf-8") as f:
                json.dump(d, f, separators=(",", ":"))
            os.replace(_cand_chemin() + ".tmp", _cand_chemin())
        except OSError:
            pass
    return len(neuves)


def _juger_candidats(st, deals, maint, bassin, verif, d=None):
    """Les encans proposes par les Radars Pro, juges comme ceux du chasseur (encan_admis, credits, deja jugees)."""
    import cartes_match
    r = {"q": None, "flux": "radar_pro", "sport": None, "joueur": None}
    n = 0
    for a in sorted(candidats().values(), key=lambda x: str(x.get("fin") or "")):
        if a.get("item_id") in st.get("_vus", set()) or not encan_admis(a, maint):
            continue
        if not cartes_match.est_carte(a.get("titre") or ""):
            continue
        _juger(dict(a), r, [], [], maint, deals, st, bassin=bassin, verif=verif)
        n += 1
    st["candidats_radar"] = n
    if d is not None and n:
        _publier(d, deals, maint, st)
    return n


FAUTES_PAR_TOUR = 4             # 5 nov 2026 : recherches de noms mal ecrits par tour (2 appels eBay chacune)


def pepites(rechercher=None, bassin=None, n=None):
    """5 nov 2026 (Mathieu : « trouver les encheres avec de grosses cartes sans visibilite (erreur de titre) ») : les
    annonces des vedettes dont le nom est mal ecrit (fautes.py) ne sortent pas quand les acheteurs cherchent le joueur.
    On les cherche (encans qui finissent bientot + nouvelles annonces a prix fixe), puis on les juge avec le nom CORRIGE.
    Une annonce bien ecrite que la recherche renvoie quand meme est ignoree (elle, tout le monde la voit)."""
    import cartes_match
    import ebay_compte
    import fautes
    rechercher = rechercher or ebay_compte.rechercher
    bassin = bassin if bassin is not None else bassin_partage()
    qs = fautes.requetes(VEDETTES)
    if not qs or os.environ.get("LR_DEALS_FLUX"):
        return {"ok": True}
    d = lire()
    i0 = int(d.get("curseur_f") or 0) % len(qs)
    lot = (qs[i0:] + qs[:i0])[:_env_int("LR_FAUTES_PAR_TOUR", n or FAUTES_PAR_TOUR)]
    maint = datetime.now(timezone.utc)
    deals = {x["item_id"]: x for x in d.get("deals") or []}
    st = {}
    verif = _verificateur(d, st, bassin)
    _VERIF_FORCE["f"] = verif                      # 18 nov 2026 : pour rafraichir une valeur perimee (JOURS_FRAIS)
    for i_q, (faute, nom) in enumerate(lot):
        _progres(detail=f"fautes:{i_q + 1}/{len(lot)}")
        r = {"q": None, "flux": "fautes", "sport": None, "joueur": nom, "faute": faute}
        for ench in (True, False):
            try:
                l = rechercher(faute, categorie="261328", limite=100, fond=True, encheres=ench, recentes=not ench, flux=True)
            except (RuntimeError, OSError):
                st["erreurs_ebay"] = st.get("erreurs_ebay", 0) + 1
                break
            st["requetes_fautes"] = st.get("requetes_fautes", 0) + 1
            for a in l:
                t2 = fautes.corriger(a.get("titre"), faute, nom)
                if not t2 or not cartes_match.est_carte(t2):
                    continue
                st["fautes_vues"] = st.get("fautes_vues", 0) + 1
                a2 = dict(a, titre=t2, titre_ebay=a.get("titre"))
                _juger(a2, r, [], [], maint, deals, st, bassin=bassin, verif=verif)
            _publier(d, deals, maint, st)
    _verifier_tard(st, deals, maint, bassin, verif, d)
    garde_ = _sauver(d, deals, maint, st, curseur_f=(i0 + len(lot)) % len(qs))
    return {"ok": True, "deals": len(garde_), "stats": st}


REVERIF_PAR_TOUR = 40           # 27 oct 2026 : deals revus directement sur eBay chaque tour (prix, fin, encore en vente)
REVERIF_APRES_H = 1.5


def reverifier(lire_article=None, max_=None):
    """Chaque deal garde, revu sur eBay (Browse getItem) s'il n'a pas ete vu depuis 1 h 30 : prix et port du moment,
    encore en vente, toujours 70 % de sa valeur ou moins. Sinon il sort. Les plus vieux d'abord."""
    import cartes_match
    import ebay_compte
    lire_article = lire_article or (lambda i: ebay_compte.article(i, fond=True))
    try:
        max_ = int(max_ or os.environ.get("LR_DEALS_REVERIF") or REVERIF_PAR_TOUR)
    except ValueError:
        max_ = REVERIF_PAR_TOUR
    d = lire()
    maint = datetime.now(timezone.utc)
    limite = (maint - timedelta(hours=REVERIF_APRES_H)).isoformat(timespec="seconds")
    deals = {x["item_id"]: x for x in d.get("deals") or []}
    st = {}
    for x in sorted(deals.values(), key=lambda x: str(x.get("vu_le") or "")):
        if st.get("reverifies", 0) >= max_:
            break
        if str(x.get("vu_le") or "") >= limite:
            continue
        st["reverifies"] = st.get("reverifies", 0) + 1
        try:
            a = lire_article(x["item_id"])
        except RuntimeError as e:
            if "404" in str(e) or "11001" in str(e):
                deals.pop(x["item_id"], None)          # annonce finie ou retiree
                st.setdefault("_retires", []).append(x["item_id"])
                st["reverif_finies"] = st.get("reverif_finies", 0) + 1
            continue
        except OSError:
            continue
        t = _total(a)
        fini = False
        try:
            fini = bool(a.get("fin")) and datetime.fromisoformat(str(a["fin"]).replace("Z", "+00:00")) < maint
        except ValueError:
            pass
        if not fini and t and t <= (x.get("valeur") or 0) * PHOTO_RATIO and photo_refusee(x["item_id"], x.get("photo") or a.get("photo"), x.get("titre"), x.get("q")):
            fini = True                                  # 2 nov 2026 : la photo montre une autre carte
        if fini or not t or cartes_match.abimee(a.get("titre") or "") or t > prix_max((x.get("valeur") or 0), taxe=taxe_de(dict(x, **achat(a)), valeur=(x.get("valeur") or 0))):
            deals.pop(x["item_id"], None)
            st.setdefault("_retires", []).append(x["item_id"])
            st["reverif_retires"] = st.get("reverif_retires", 0) + 1
            continue
        x.update(total=t, ratio=round(t / x["valeur"], 3), mises=a.get("mises", x.get("mises")), fin=a.get("fin") or x.get("fin"),
                 port=a.get("port_cad"), vu_le=maint.isoformat(timespec="seconds"), **achat(a))
        if x.get("encan"):
            x["mise_max"] = round(prix_max(x["valeur"], taxe=taxe_de(x, valeur=x["valeur"])) - port_eff(a.get("port_cad")), 2)
    garde_ = _sauver(d, deals, maint, st)
    return {"ok": True, "deals": len(garde_), "stats": st}


# 31 oct 2026 (Mathieu : « les cartes qui arrivent a la fin, les 2 dernieres heures : rafraichir le prix eBay assez souvent,
# le deal change et peut rapidement devenir un faux deal » ; « se faire retirer du dashboard si ce n'est plus un deal ») :
# aux 5 min, les encans (deals et encans des gros vendeurs) qui finissent dans 2 h sont relus sur eBay, 20 par appel
# (getItems, jamais le cache). Mise du moment au-dessus de 70 % de la valeur -> il sort des deals ; fini -> il sort.
FIN_PROCHE_H = 2
FIN_PROCHE_PAS_S = 300
FIN_PROCHE_APPELS = 8                      # au plus 160 annonces par passe
FIN_PROCHE_UN_PAR_UN = 5                   # 20 nov 2026 : sans getItems (refuse par eBay), 5 annonces par passe, les plus proches de la fin


def fin_proche_si_besoin():
    if _ETAT.get("fin_proche") or time.time() - _ETAT.get("fin_proche_le", 0) < FIN_PROCHE_PAS_S:
        return None
    _ETAT["fin_proche"], _ETAT["fin_proche_le"] = True, time.time()
    try:
        return fin_proche()
    except Exception as e:
        print("Deals (fin proche) : " + repr(e), flush=True)
        return None
    finally:
        _ETAT["fin_proche"] = False


def fin_proche(lire_lot=None, maint=None):
    import ebay_compte
    maint = maint or datetime.now(timezone.utc)
    lim = (maint + timedelta(hours=FIN_PROCHE_H)).isoformat().replace("+00:00", "Z")
    d = lire_vite()
    a_lire = {}
    for x in (d.get("deals") or []) + (d.get("suivis") or []):
        if x.get("encan") and encore_ouvert(x, maint) and str(x.get("fin") or "9") <= lim:
            a_lire.setdefault(str(x["item_id"]), str(x.get("fin")))
    ids = sorted(a_lire, key=lambda i: a_lire[i])[:20 * FIN_PROCHE_APPELS]          # ceux qui finissent le plus tot d'abord
    lus, demandes = {}, set()
    if lire_lot is None:                       # 20 nov 2026 : getItems d'abord ; refuse (403) -> une par une, les plus proches
        try:
            lus, demandes = ebay_compte.articles_relire(ids, fond=True, maxi=FIN_PROCHE_UN_PAR_UN)
        except (RuntimeError, OSError) as e:
            print("Deals (fin proche) : " + repr(e), flush=True)
    else:
        for k in range(0, len(ids), 20):
            lot = ids[k:k + 20]
            try:
                lus.update(lire_lot(lot))
                demandes.update(lot)
            except (RuntimeError, OSError) as e:
                print("Deals (fin proche) : " + repr(e), flush=True)
                break
    if not demandes:
        return {"ok": True, "lus": 0, "sortis": 0}
    vu = maint.isoformat(timespec="seconds")
    sortis = []

    def maj(x):
        """True = garder ; False = sortir (fini, ou plus un deal)."""
        iid = str(x.get("item_id"))
        if iid not in demandes:
            return True
        a = lus.get(iid)
        if a is None:                                  # absent de la reponse : fini ou retire... si la fin est passee
            return encore_ouvert(x, maint)
        t = _total(a)
        if a.get("fin"):
            x["fin"] = a["fin"]
        if not t or not encore_ouvert(x, maint):
            return False
        x.update(total=t, mises=a.get("mises", x.get("mises")), port=a.get("port_cad", x.get("port")), vu_le=vu)
        if x.get("valeur"):
            x["ratio"] = round(t / x["valeur"], 3)
        return True

    with _verrou:
        d2 = lire()
        garde = []
        for x in d2.get("deals") or []:
            ok = maj(x)
            if ok and x.get("valeur") and str(x.get("item_id")) in demandes and (x.get("total") or 0) > prix_max(x["valeur"], taxe=taxe_de(x, valeur=x["valeur"])):
                ok = False                                 # la mise a monte : plus un deal
            (garde if ok else sortis).append(x)
        d2["deals"] = garde
        d2["suivis"] = [x for x in d2.get("suivis") or [] if maj(x)]
        d2["fin_proche"] = {"le": vu, "lus": len(demandes), "sortis": len(sortis)}
        _ecrire(d2)
    _LU["cle"] = None
    return {"ok": True, "lus": len(demandes), "sortis": len(sortis)}


# 3 nov 2026 (Mathieu, une Young Guns Bedard montree comme deal, vendue 620 $ sur eBay : « pas un deal ca ») : les prix fixes
# aussi sont relus sur eBay, 20 par appel (getItems, jamais le cache) : un vendeur qui monte son prix, une annonce vendue ou
# retiree sort des deals en moins de 30 min, avant qu'on la montre. Au plus PRIX_FIXE_APPELS appels par passe, aux 20 min.
PRIX_FIXE_PAS_S = 1200
PRIX_FIXE_AGE_S = 1800                     # une annonce relue il y a moins de 30 min n'est pas relue
PRIX_FIXE_APPELS = 6                       # au plus 120 annonces par passe (72 passes x 6 = 432 appels / jour au maximum)
PRIX_FIXE_UN_PAR_UN = 6                    # 20 nov 2026 : sans getItems, 6 annonces par passe (432 appels / jour au maximum, comme prevu)


def prix_fixes_si_besoin():
    if _ETAT.get("prix_fixes") or time.time() - _ETAT.get("prix_fixes_le", 0) < PRIX_FIXE_PAS_S:
        return None
    _ETAT["prix_fixes"], _ETAT["prix_fixes_le"] = True, time.time()
    try:
        return prix_fixes()
    except Exception as e:
        print("Deals (prix fixes) : " + repr(e), flush=True)
        return None
    finally:
        _ETAT["prix_fixes"] = False


def prix_fixes(lire_lot=None, maint=None):
    import ebay_compte
    maint = maint or datetime.now(timezone.utc)
    lim = (maint - timedelta(seconds=PRIX_FIXE_AGE_S)).isoformat(timespec="seconds")
    d = lire_vite()
    vus = {}
    for x in (d.get("deals") or []) + ((d.get("secours") or {}).get("deals") or []):
        if not x.get("encan") and str(x.get("prix_lu_le") or "") < lim:
            vus.setdefault(str(x["item_id"]), x)
    # les plus profitables d'abord (ceux qu'on montre en haut), puis les plus vieilles lectures
    ids = sorted(vus, key=lambda i: (str(vus[i].get("prix_lu_le") or ""), -((vus[i].get("valeur") or 0) - (vus[i].get("total") or 0))))
    ids = ids[:20 * PRIX_FIXE_APPELS]
    lus, demandes = {}, set()
    if lire_lot is None:                       # 20 nov 2026 : getItems d'abord ; refuse (403) -> une par une
        try:
            lus, demandes = ebay_compte.articles_relire(ids, fond=True, maxi=PRIX_FIXE_UN_PAR_UN)
        except (RuntimeError, OSError) as e:
            print("Deals (prix fixes) : " + repr(e), flush=True)
        if demandes and not lus and len(demandes) > 1:
            demandes = set()                       # toutes « absentes » d'un coup : on ne conclut rien (comme une reponse vide)
    else:
        for k in range(0, len(ids), 20):
            lot = ids[k:k + 20]
            try:
                r = lire_lot(lot)
            except (RuntimeError, OSError) as e:
                print("Deals (prix fixes) : " + repr(e), flush=True)
                break
            if not r:                              # reponse vide : on ne conclut rien (panne, limite) ; on ne sort personne
                continue
            lus.update(r)
            demandes.update(lot)
    if not demandes:
        return {"ok": True, "lus": 0, "sortis": 0}
    vu = maint.isoformat(timespec="seconds")
    sortis = []

    def maj(x):
        """True = garder ; False = sortir (vendue / retiree, ou plus un deal)."""
        iid = str(x.get("item_id"))
        if x.get("encan") or iid not in demandes:
            return True
        a = lus.get(iid)
        if a is None or a.get("encan"):            # absente : vendue ou retiree ; devenue un encan : plus le meme deal
            return False
        t = _total(a)
        if not t:
            return False
        x.update(total=t, port=a.get("port_cad", x.get("port")), vu_le=vu, prix_lu_le=vu, **achat(a))
        if x.get("valeur"):
            x["ratio"] = round(t / x["valeur"], 3)
            if t > prix_max(x["valeur"], taxe=taxe_de(x, valeur=x["valeur"])):       # le prix a monte : plus un deal
                return False
        return True

    with _verrou:
        d2 = lire()
        garde = []
        for x in d2.get("deals") or []:
            (garde if maj(x) else sortis).append(x)
        d2["deals"] = garde
        if d2.get("secours"):
            d2["secours"]["deals"] = [x for x in d2["secours"].get("deals") or [] if maj(x)]
        if sortis:
            _noter_retires(d2, [x["item_id"] for x in sortis])
        d2["prix_fixes"] = {"le": vu, "lus": len(demandes), "sortis": len(sortis)}
        _ecrire(d2)
    _LU["cle"] = None
    return {"ok": True, "lus": len(demandes), "sortis": len(sortis), "ids_sortis": [str(x["item_id"]) for x in sortis][:20]}


def recharger():
    """28 oct 2026 (Mathieu : « on doit recharger les deals ») : un tour complet tout de suite (admin), sans attendre
    l'heure et sans le rythme du budget eBay (le plafond du jour, lui, tient toujours)."""
    import appels_ebay
    if _ETAT["en_cours"]:
        return {"ok": True, "deja": True}
    if _ETAT.get("tour_demande"):
        return {"ok": True, "deja": True, "attente": True}          # 31 oct 2026 : un seul tour demande a la fois
    appels_ebay.liberer(900)
    if chasser_si_besoin(force=True):
        return {"ok": True, "lance": True}
    _ETAT["tour_demande"] = True                     # 31 oct 2026 : la passe des encans finit, puis le tour part
    if not _ETAT.get("proches"):
        def attendre():
            for _ in range(60):                      # au plus 5 min : un autre processus tient peut-etre le verrou
                time.sleep(5)
                if not _ETAT.get("tour_demande"):
                    return
                if chasser_si_besoin(force=True):
                    _ETAT.pop("tour_demande", None)
                    return
            _ETAT.pop("tour_demande", None)
        threading.Thread(target=attendre, daemon=True, name="deals-attente").start()
    return {"ok": True, "lance": False, "attente": True}


VEDETTES_PAR_CHASSE = 40         # 29 oct 2026 : admin « Chasser veterans maintenant » : 40 recherches prix fixe + 40 encans


def tour(d=None):
    """Ou en est le chasseur : en cours (etape i/4, progression, depuis, fin estimee) ou le prochain tour."""
    d = d or lire_vite()
    der = d.get("dernier_tour") or {}
    duree = der.get("duree_s") or 1800
    if _ETAT.get("en_cours"):
        deb = _ETAT.get("debut") or _ETAT.get("essai_le") or time.time()
        n, lib = ETAPES.get(_ETAT.get("etape") or "", (1, "Vétérans et légendes"))
        if _ETAT.get("etape") == "vedettes":
            duree = 600
        return {"en_cours": True, "debut": datetime.fromtimestamp(deb, timezone.utc).isoformat(timespec="seconds"),
                "etape": _ETAT.get("etape"), "etape_n": n, "etapes": 1 if _ETAT.get("etape") == "vedettes" else len(ETAPES), "etape_lib": lib, "detail": _ETAT.get("detail"),
                "fin_estimee": datetime.fromtimestamp(max(deb + duree, time.time() + 60), timezone.utc).isoformat(timespec="seconds"),
                "dernier": der or None}
    try:
        m = datetime.fromisoformat(str(d.get("maj"))).timestamp()
    except ValueError:
        m = 0
    base = max(m, _ETAT.get("essai_le", 0))
    prochain = max(base + FRAICHEUR_S, time.time())
    return {"en_cours": False, "prochain": datetime.fromtimestamp(prochain, timezone.utc).isoformat(timespec="seconds"),
            "dernier": der or None, "demande": bool(_ETAT.get("tour_demande")),
            "passe": "proches" if _ETAT.get("proches") else "valo" if _ETAT.get("valo") else None}


def journal(n=80):
    """Les dernieres verifications SoldComps (la plus recente d'abord) et le bilan des 24 dernieres heures."""
    l = list(lire_vite().get("journal") or [])
    lim = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    b = {}
    for x in l:
        if str(x.get("le") or "") < lim:
            continue
        g = b.setdefault(x.get("genre") or "autre", {"verifiees": 0, "deals": 0, "pres": 0, "trop_cher": 0, "sans_ventes": 0})
        g["verifiees"] += 1
        g[x.get("res") if x.get("res") in g else "sans_ventes"] += 1
    return {"lignes": l[::-1][:n], "bilan": b}


def etat():
    """Pour l'admin : ou en est le chasseur (deals affiches, budget eBay et budget de verification du jour)."""
    import appels_ebay
    import vendues
    d = lire_vite()
    try:
        vmax = int(os.environ.get("LR_DEALS_VERIF_JOUR") or VERIF_JOUR)
    except ValueError:
        vmax = VERIF_JOUR
    vmax = vendues.budget_du_jour(vmax)
    v = d.get("verif") or {}
    jour = _jour_mtl()[0]
    g = diagnostic(d)
    rep = {"young_guns": 0, "recrues": 0, "hits": 0, "veterans": 0}
    for x in d.get("deals") or []:
        if not (valide(x) and encore_ouvert(x)):
            continue
        rep[sorte(x.get("titre"))] += 1
    return {"ok": True, "en_cours": _ETAT["en_cours"], "maj": d.get("maj"), "repartition": rep,
            "hits_24h": {"vus": g.get("hits_vus", 0), "verifies": g.get("hits_verifies", 0), "deals": g.get("hits_deals", 0),
                         "refus_budget": g.get("verif_budget", 0), "erreurs_ventes": g.get("erreurs_ventes", 0), "sans_ventes": g.get("sans_ventes", 0),
                         "plafond": g.get("verif_plafond", 0)},
            "soldcomps": _etat_soldcomps(), "credits": _credits_rapport(), "journal": journal(), "tour": tour(d), "historique": _etat_historique(),
            "vendeurs_24h": {"annonces": g.get("vendeurs_annonces", 0), "gardes": g.get("suivi_ok", 0) + g.get("suivi_ok_recrue", 0), "erreurs": g.get("vendeurs_erreurs", 0),
                             "suivis": len(d.get("suivis") or []), "deals": sum(1 for x in d.get("deals") or [] if x.get("flux") == "vendeurs")},
            # 7 nov 2026 : le balayage des petits vendeurs (toute la categorie hockey)
            "petits_24h": {"annonces": g.get("balayage_fixe", 0) + g.get("balayage_encans", 0), "petits": g.get("balayage_petits", 0),
                           "deals": sum(1 for x in d.get("deals") or [] if x.get("flux") == "petits vendeurs" and valide(x) and encore_ouvert(x))},
            "vedettes_24h": {"verifiees": g.get("vedettes_verifiees", 0), "deals": g.get("vedettes_deals", 0),
                             "refus_recrues": g.get("verif_budget_recrues", 0)},
            "deals": sum(1 for x in d.get("deals") or [] if valide(x) and encore_ouvert(x)),
            "ebay": utilises_ebay(), "ebay_rythme": round(appels_ebay.rythme("browse")),
            "ebay_plafond": round(appels_ebay.limite("browse") * (1 - appels_ebay.RESERVE_GESTES)),
            "verif": vendues.utilises_aujourdhui("verif"), "verif_max": vmax,
            "prio": vendues.utilises_aujourdhui("prio"), "prio_max": prio_max(), "prio_24h": {"verifs": g.get("prio_verifs", 0), "refus": g.get("prio_budget", 0),
                                                                                         "debord": g.get("prio_debord", 0)},
            "prio_couverture": {k: v for k, v in (d.get("prio_couverture") or {}).items() if k not in ("ids", "ids_valo")} or None}


_SORTES = {}


def sorte(titre):
    """young_guns | recrues | hits | veterans : pour la repartition (admin) et le melange de l'ecran Deals."""
    r = _SORTES.get(titre)           # 28 oct 2026 (vitesse) : 800 deals a chaque ecran
    if r is None:
        if len(_SORTES) > 20000:
            _SORTES.clear()
        r = _SORTES[titre] = _sorte(titre)
    return r


def _sorte(titre):
    import cartes_match
    t = cartes_match.norm(titre or "")
    c = cartes_match._decoder_memo(titre or "")
    s = c.get("serie")
    if c.get("auto") or c.get("patch") or (s is not None and int(s) <= 99):
        return "hits"
    if not recrue_recente(t, c.get("rc"), c.get("annee")):
        return "veterans"                # 29 oct : legendes (RC vintage) et joueurs de 2e a 4e annee
    if "young guns" in t:
        return "young_guns"
    return "recrues"


_RECRUES = {}


def est_recrue(titre):
    """29 oct 2026 (Mathieu : « encore que des rookies dans tes deals ») : une carte de recrue de l'annee (Young Guns,
    Future Watch, RC, rookie patch...), hit ou pas. Le reste (veterans, legendes, jeunes de 2e a 4e annee) passe devant."""
    r = _RECRUES.get(titre)
    if r is None:
        import cartes_match
        if len(_RECRUES) > 20000:
            _RECRUES.clear()
        c = cartes_match._decoder_memo(titre or "")
        r = _RECRUES[titre] = bool(recrue_recente(cartes_match.norm(titre or ""), c.get("rc"), c.get("annee")))
    return r


def melanger(lst, ratio=2):
    """28 oct 2026 (« encore juste des Young Guns ») : l'ecran Deals par defaut alterne : 2 deals d'autres cartes (hits,
    veterans, legendes, autres recrues) pour 1 Young Guns, dans leur ordre ; les Young Guns restants a la fin."""
    yg, autres = [], []
    for x in lst:
        (yg if sorte(x.get("titre")) == "young_guns" else autres).append(x)
    out, i, j = [], 0, 0
    while i < len(autres) or j < len(yg):
        for _ in range(ratio):
            if i < len(autres):
                out.append(autres[i]); i += 1
        if j < len(yg):
            out.append(yg[j]); j += 1
    return out


def _etat_historique():
    try:
        import historique
        return historique.etat()
    except Exception as e:
        return {"actif": False, "erreur": repr(e)[:120]}


def _credits_rapport():
    try:
        import credits
        import vendues
        return dict(credits.rapport(), comparaison=vendues.comparaison_resume())
    except Exception as x:
        return {"erreur": repr(x)}


def _etat_soldcomps():
    import vendues
    try:
        e = vendues.derniere_erreur()
        return {"source": vendues.source(), "jour": vendues.utilises_total(), "plafond": vendues.plafond_jour(), "fond": int(vendues.plafond_jour() * 0.7),
                "verif": vendues.utilises_aujourdhui("verif"), "prio": vendues.utilises_aujourdhui("prio"), "prio_max": prio_max(),
                "autres_max": int(vendues.plafond_jour() * vendues.PART_AUTRES_FOND),
                "erreur": e.get("erreur") if e and time.time() - e.get("le", 0) < 6 * 3600 else None, "sites": vendues.sites(),
                # 29 oct 2026 : budget du jour atteint -> quand ca repart (le compteur suit le jour du serveur, UTC)
                "epuise": vendues.utilises_total() >= int(vendues.plafond_jour() * 0.7),
                "reprise": _minuit_mtl()}
    except Exception as x:
        return {"erreur": repr(x)}


def utilises_ebay():
    import appels_ebay
    return appels_ebay.utilises("browse")


# 30 oct 2026 (Mathieu : « encore » des encans « Auction » chez Savage) : entre deux tours (aux 10 min), les encans des
# 4 vendeurs prioritaires encore sans valeur, ceux qui finissent le plus tot d'abord, sont verifies sur leurs vraies
# ventes avec la reserve (usage « prio », meme plafond et meme rythme que dans le tour) ; jamais pendant un tour.
VALO_PAS_S = 600
VALO_PAR_PASSE = 40


def _env_int(k, d):
    """31 oct 2026 (Mathieu : « on fait une exception aujourd'hui et on roule le maximum ») : reglable dans Render."""
    try:
        return max(1, int(os.environ.get(k) or d))
    except ValueError:
        return d


def valoriser_suivis_si_besoin(attendre=False):
    if _ETAT.get("en_cours") or _ETAT.get("valo") or time.time() - _ETAT.get("valo_le", 0) < _env_int("LR_VALO_PAS_S", VALO_PAS_S):
        return False
    _ETAT["valo"], _ETAT["valo_le"] = True, time.time()

    def tache():
        try:
            valoriser_suivis()
        except Exception as e:
            print("Deals (valeurs des encans suivis) : " + repr(e), flush=True)
        finally:
            _ETAT["valo"] = False
    if attendre:
        tache()
    else:
        threading.Thread(target=tache, daemon=True).start()
    return True


def valoriser_suivis(rechercher=None, n_max=None):
    import cartes_match
    import vendues
    rechercher = rechercher or vendues.rechercher
    d = lire()
    maint = datetime.now(timezone.utc)
    n_max = n_max or _env_int("LR_VALO_PAR_PASSE", VALO_PAR_PASSE)
    a_faire = [x for x in d.get("suivis") or [] if not x.get("valeur") and _prio(x) and encore_ouvert(x)]
    # 12 nov 2026 : par vendeur (le meilleur d'abord), puis la carte qui rapporte le plus par credit ; une carte sous 30 $
    # attendus : jamais (credits.note)
    try:
        import credits
        notes = {str(x.get("item_id")): credits.note(cartes_match.cible_titre(x.get("titre") or ""), _total(x) or x.get("total"), x.get("vendeur"), annonce=x)[0]
                 for x in a_faire}
    except Exception:
        notes = {}
    a_faire = [x for x in a_faire if notes.get(str(x.get("item_id")), 1) > 0 and not deja_jugee(x)]
    a_faire.sort(key=lambda x: (rang_ordre(x.get("vendeur")), -notes.get(str(x.get("item_id")), 0), str(x.get("fin") or "")))
    jour, heure = _jour_mtl()
    trouves, faites, n, hist_c = {}, set(), 0, []
    for x in a_faire:
        if n >= n_max:
            break
        cib = cartes_match.cible_titre(x.get("titre") or "")
        q = (cartes_match.requete_ebay(cib) or "").strip()
        if not q or q in faites:
            continue
        faites.add(q)
        v = vendues.en_cache(q)
        if v is None:
            if not prio_ok(heure):
                break                                        # la reserve du jour est atteinte (ou ses 20 % du soir)
            r = rechercher(q, fond=True, usage="prio")
            n += 1
            if r.get("erreur"):
                continue
            v = r.get("ventes") or []
            try:
                import credits
                va_ = valeur_ou_saison(x, v, [], cib=cib)
                t_ = _total(x) or x.get("total")
                res_ = "sans_ventes" if not va_ else ("deal" if t_ and t_ <= prix_max(va_[0], taxe=taxe_de(x, valeur=va_[0])) else "trop_cher")
                ratio_ = round(t_ / va_[0], 3) if va_ and t_ and va_[0] else None
                credits.noter(cib, x.get("vendeur"), t_, res_, ratio_, cache=bool(r.get("cache")), n_ventes=len(v), encan=True)
                noter_jugee(x, res_, ratio_)
            except Exception as e:
                print("Credits (suivis) : " + repr(e)[:200], flush=True)
        for y in a_faire:                                    # une recherche sert a toutes les annonces de la meme carte
            if str(y.get("item_id")) in trouves:
                continue
            c2 = cartes_match.cible_titre(y.get("titre") or "")
            if (cartes_match.requete_ebay(c2) or "").strip() != q:
                continue
            va = valeur_ou_saison(y, v, [], cib=c2)
            if va:
                trouves[str(y.get("item_id"))] = va
        # 7 nov 2026 (Mathieu : « enclenche le tout rapidement, plusieurs encheres finissent bientot ») : un hit qui finit
        # dans 12 h, toujours sans valeur avec les 90 jours d'eBay -> l'historique d'un an.
        # 12 nov 2026 (Mathieu : la Hasek Premier Focus Auto Gold /15 de Savage, 92 $, ses 2 ventes a 328 $ et 427 $ datent de
        # fevrier : « garanti qu'on devrait la pogner ») : d'abord NOS archives d'un an (gratuites), puis CompSniper ; et le peu
        # de recherches CompSniper du jour va aux hits les plus prometteurs (les plus rares, les autos, les meilleurs joueurs),
        # plus aux premiers venus
        if str(x.get("item_id")) not in trouves and _hit(cib):
            try:
                f_ = datetime.fromisoformat(str(x.get("fin")).replace("Z", "+00:00"))
                if f_ - maint <= timedelta(hours=12):
                    av = vendues.archives(cib, jours=JOURS_MAX_HITS)
                    va = valeur_ou_saison(x, list(v) + av, [], cib=cib) if av else None
                    if va:
                        trouves[str(x.get("item_id"))] = va
                    else:
                        hist_c.append((x, cib, list(v) + list(av or [])))
            except Exception as e:
                print("Archives (encans proches) : " + repr(e), flush=True)
    # 12 nov 2026 (Mathieu : une Caufield Emerald Surge Auto 1/10 PSA 8 « estimee » 388 $ d'apres des Pink : ses vraies ventes,
    # 1 100 a 1 334 $, datent d'avril a juillet, hors des 90 jours d'eBay) : une carte RARE (/25 et moins) qui n'a qu'une valeur
    # estimee (autres cartes, autre saison) passe aussi par l'historique d'un an, pour trouver ses vraies ventes
    for g in d.get("suivis") or []:
        if not (g.get("valeur") and g.get("valeur_source") in ("approx", "autre_saison", "autre_note") and _prio(g) and encore_ouvert(g)):
            continue
        c_ = cartes_match.cible_titre(g.get("titre") or "")
        try:
            f_ = datetime.fromisoformat(str(g.get("fin")).replace("Z", "+00:00"))
        except ValueError:
            continue
        if c_.get("serie") and c_["serie"] <= UNIQUE_SERIE_MAX and f_ - maint <= timedelta(hours=12):
            q_ = (cartes_match.requete_ebay(c_) or "").strip()
            av = vendues.archives(c_, jours=JOURS_MAX_HITS)
            base_ = list(vendues.en_cache(q_) or []) + list(av or [])
            va = valeur_annonce(g, base_, [], cib=c_) or plafonner_meme_titre(g, valeur_unique(g, base_, cib=c_), cib=c_)
            if va:
                trouves[str(g.get("item_id"))] = va
            else:
                hist_c.append((g, c_, base_))
    try:
        import historique
        if hist_c and historique.actif():
            hist_c.sort(key=_cle_historique)
            for x, cib, deja in hist_c:
                if str(x.get("item_id")) in trouves:
                    continue
                hv = historique.carte(cib, chasseur=True)        # s'arrete tout seul au budget du jour (liste vide)
                if hv:
                    va = valeur_ou_saison(x, deja + hv, [], cib=cib)
                    if va and not (x.get("valeur") and va[1] not in ("vendues", "echange", "unique")):
                        trouves[str(x.get("item_id"))] = va
    except Exception as e:
        print("Historique (encans proches) : " + repr(e), flush=True)
    # 31 oct 2026 (Mathieu : « la barre ne bouge pas ») : les encans dont les ventes ont ete cherchees comptent comme analyses
    analyses = [str(y.get("item_id")) for y in a_faire
                if (cartes_match.requete_ebay(cartes_match.cible_titre(y.get("titre") or "")) or "").strip() in faites]
    if trouves or analyses:
        with _verrou:
            d = lire()
            for g in d.get("suivis") or []:
                va = trouves.get(str(g.get("item_id")))
                if va and (not g.get("valeur") or (g.get("valeur_source") in ("approx", "autre_saison", "autre_note") and va[1] in ("vendues", "echange", "unique"))
                           or (g.get("valeur_source") == "approx" and va[1] == "autre_note")):
                    g.update(valeur=va[0], n=va[2], vendues=va[3], valeur_source=va[1],
                             mise_max=round(prix_max(va[0], taxe=taxe_de(g, valeur=va[0])) - port_eff(g.get("port")), 2))
            cov = d.get("prio_couverture")
            if cov and analyses:
                if cov.get("ids"):                  # 7 nov : chaque carte comptee une fois, le detail par vendeur suit
                    for i in analyses:
                        if i in cov["ids"]:
                            cov["ids"][i][1] = True
                    _recompter_couverture(cov)
                else:
                    deja = set(cov.get("ids_valo") or [])
                    nv = [i for i in analyses if i not in deja]
                    cov["faites"] = min(cov.get("total") or 0, (cov.get("faites") or 0) + len(nv))
                    cov["ids_valo"] = list(deja | set(nv))[-5000:]
                cov["le"] = datetime.now(timezone.utc).isoformat(timespec="minutes")
            _ecrire(d)
    return {"verifies": n, "valeurs": len(trouves), "a_faire": len(a_faire)}


# 31 oct 2026 (Mathieu : « les encheres finissent ce soir ») : entre deux tours, aux 15 min, les encans de Savage, Remi,
# CF31 et Slab Sharks qui finissent dans 6 h sont relus sur eBay (mise du moment, nouveaux encans), juges et publies tout
# de suite ; les nouveaux sans valeur passent ensuite par la reserve « prio ». 1 a 3 recherches eBay par passe (sans cache).
PROCHES_PAS_S = 900
PROCHES_H = 6
PROCHES_PAGES = 3


def proches_si_besoin(attendre=False):
    if _ETAT.get("en_cours") or _ETAT.get("proches") or time.time() - _ETAT.get("proches_le", 0) < PROCHES_PAS_S:
        return False
    _ETAT["proches"], _ETAT["proches_le"] = True, time.time()

    def tache():
        try:
            if _prendre_tour():                      # jamais pendant un tour (meme dans un autre processus)
                try:
                    proches_prio(valoriser=False)
                finally:
                    _rendre_tour()
        except Exception as e:
            print("Deals (encans proches) : " + repr(e), flush=True)
        finally:
            _ETAT["proches"] = False
        # 31 oct 2026 (Mathieu : « le bouton redevient bleu avant que ca finisse ») : la valorisation (longue avec un gros
        # budget) se fait HORS du verrou du tour : « Relancer le chasseur » n'est plus refuse en silence pendant ce temps
        if _ETAT.pop("tour_demande", False):
            chasser_si_besoin(force=True)
        elif not _ETAT.get("en_cours") and not _ETAT.get("valo"):
            _ETAT["valo"], _ETAT["valo_le"] = True, time.time()
            try:
                valoriser_suivis()
            except Exception as e:
                print("Deals (valeurs des encans proches) : " + repr(e), flush=True)
            finally:
                _ETAT["valo"] = False
    if attendre:
        tache()
    else:
        threading.Thread(target=tache, daemon=True, name="deals-proches").start()
    return True


def proches_prio(rechercher=None, bassin=None, maint=None, valoriser=True):
    import cartes_match
    import ebay_compte
    rechercher = rechercher or ebay_compte.rechercher
    d = lire()
    maint = maint or datetime.now(timezone.utc)
    limite = (maint + timedelta(hours=PROCHES_H)).isoformat().replace("+00:00", "Z")
    bassin = bassin if bassin is not None else bassin_partage()
    deals = {x["item_id"]: x for x in d.get("deals") or []}
    st = {}
    verif = _verificateur(d, st, bassin)
    _VERIF_FORCE["f"] = verif                      # 18 nov 2026 : pour rafraichir une valeur perimee (JOURS_FRAIS)
    rv = {"q": None, "flux": "vendeurs", "sport": None, "joueur": None, "suivi": True}
    vus = 0
    for page in range(PROCHES_PAGES):
        try:
            l = rechercher("", categorie="261328", limite=200, fond=True, encheres=True, flux=True, offset=200 * page,
                           vendeurs=VENDEURS_PRIORITE, frais=True)
        except (RuntimeError, OSError, TypeError) as e:
            st["erreurs_ebay"] = st.get("erreurs_ebay", 0) + 1
            print("Deals (encans proches) : " + repr(e), flush=True)
            break
        st["requetes_proches"] = st.get("requetes_proches", 0) + 1
        dans = [a for a in l if str(a.get("fin") or "9") <= limite]
        for a in dans:
            if not cartes_match.est_carte(a.get("titre") or ""):
                continue
            vus += 1
            _juger(a, rv, [], [], maint, deals, st, bassin=bassin, verif=verif)
            k_s = "suivi_" + (_noter_suivi(st, a, bassin, maint) or "ok")
            st[k_s] = st.get(k_s, 0) + 1
        if len(l) < 150 or len(dans) < len(l):
            break                                    # plus d'encans, ou on depasse 6 h
    st["proches_vus"] = vus
    if not st.get("requetes_proches"):
        return {"ok": False, "vus": 0, "erreur": "eBay injoignable"}        # rien lu : on n'ecrit rien (pas d'ecrasement)
    _publier(d, deals, maint, st, force=True)
    with _verrou:                                    # le budget de verification utilise (comme a la fin d'un tour)
        d2 = lire()
        if "verif" in d:
            d2["verif"] = d["verif"]
        d2["proches"] = {"le": maint.isoformat(timespec="seconds"), "vus": vus, "requetes": st.get("requetes_proches", 0)}
        if st.get("_journal"):
            d2["journal"] = ((d2.get("journal") or []) + st["_journal"])[-JOURNAL_MAX:]
        _diag(d2, **{k: v for k, v in st.items() if not k.startswith("_") and isinstance(v, (int, float))})
        _ecrire(d2)
    try:
        if valoriser:
            valoriser_suivis()                       # les nouveaux encans sans valeur : la reserve « prio »
    except Exception as e:
        print("Deals (valeurs des encans proches) : " + repr(e), flush=True)
    return {"ok": True, "vus": vus, "stats": {k: v for k, v in st.items() if not k.startswith("_")}}


_DEMARRE = time.time()
CALME_S = int(os.environ.get("LR_CALME_DEMARRAGE_S") or 180)


def chasser_si_besoin(force=False):
    """En arriere-plan, au plus une fois par heure, jamais deux a la fois."""
    # 3 nov 2026 : les 3 premieres minutes apres un deploiement, l'ecran Deals lit ce qu'on a deja, sans lancer de tour
    if not force and time.time() - _DEMARRE < CALME_S:
        return False
    d = lire_vite()                  # 28 oct 2026 (vitesse) : appele a chaque ecran Deals / Accueil : lecture en cache
    try:
        age = time.time() - datetime.fromisoformat(str(d.get("maj"))).timestamp()
    except ValueError:
        age = 1e9
    age = min(age, time.time() - _ETAT.get("essai_le", 0))      # 27 oct 2026 (revue) : un tour rate compte aussi
    # une seule fois par demarrage (mise a jour, redemarrage) : peu de deals -> un tour apres 10 min, pas apres 1 h
    # (jamais plus : le quota d'appels eBay du jour)
    peu = not _ETAT.get("rapide") and sum(1 for x in d.get("deals") or [] if valide(x)) < 10
    if age < (600 if peu else FRAICHEUR_S) and not force:
        if not proches_si_besoin():               # 31 oct 2026 : aux 15 min, les encans qui finissent dans 6 h
            valoriser_suivis_si_besoin()         # 30 oct 2026 : entre deux tours, les encans des gros vendeurs sans valeur
        return False
    if _ETAT.get("proches") and not force:
        return False                             # la passe des encans proches finit d'abord (quelques secondes)
    if peu:
        _ETAT["rapide"] = True
    with _verrou:
        if _ETAT["en_cours"]:
            return False
        if not _prendre_tour():
            return False                             # un autre processus chasse deja
        _ETAT["en_cours"] = True
        _ETAT["essai_le"] = time.time()

    def tache():
        debut = time.time()
        _ETAT.update(debut=debut, etape="revue", detail=None)
        try:
            b = bassin_partage(neuf=True)                # une fois par tour : toutes les ventes connues (partage ensuite)
            try:
                reverifier()                             # d'abord : les deals deja affiches, revus sur eBay
            except Exception as e:
                print("Deals (revue) : " + repr(e), flush=True)
            # 28 oct 2026 : les flux d'abord (hits, vendeurs suivis, encans larges) : ce sont eux qui trouvent le plus ;
            # si le rythme du budget eBay coupe le tour, il coupe les recherches par joueur
            for f in (flux, pepites, encans, chasser):
                _progres(f.__name__)
                try:
                    f(bassin=b)
                except Exception as e:
                    print("Deals : " + repr(e), flush=True)
            try:                                         # 5 nov 2026 : le prix final des encans finis (chances.py)
                import chances
                chances.resoudre()
            except Exception as e:
                print("Chances : " + repr(e), flush=True)
            try:                                         # 25 nov 2026 : les aubaines manquees (aux 12 h, sans credit)
                import manquees
                rm = manquees.calculer_si_besoin(b)
                if rm:
                    rs = manquees.resume(rm)["periode"]
                    print(f"Manquees : {rs['aubaines']} aubaines en {rs['jours']} jours, {rs['montrees']} montrees avant la fin", flush=True)
            except Exception as e:
                print("Manquees : " + repr(e), flush=True)
            try:                                         # 25 nov 2026 : la tendance par sorte de carte (aux 3 jours, sans credit)
                import tendance_sortes
                tendance_sortes.calculer_si_besoin()
            except Exception as e:
                print("Tendance des sortes : " + repr(e), flush=True)
            with _verrou:
                d = lire()
                d["bassin"] = b.n
                d["dernier_tour"] = {"debut": datetime.fromtimestamp(debut, timezone.utc).isoformat(timespec="seconds"),
                                     "fin": datetime.now(timezone.utc).isoformat(timespec="seconds"), "duree_s": round(time.time() - debut)}
                _ecrire(d)
        finally:
            _ETAT.update(en_cours=False, etape=None, detail=None)
            _rendre_tour()
    threading.Thread(target=tache, daemon=True, name="deals").start()
    return True
