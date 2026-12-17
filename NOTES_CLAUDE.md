# Notes de passation pour Claude (SlabCoach)

À lire au début d'une nouvelle conversation avec Claude (nouveau compte, nouvelle session).
Aucun secret ici : les clés restent dans Render (Environment), jamais dans ce fichier ni dans le chat.
Mis à jour le 20 nov 2026 (transfert vers un nouveau compte Claude).

## Démarrage d'une nouvelle session (pour Claude)
1. Mathieu a relié son ordinateur et connecté le dossier `LockerRoom-` (GitHub Desktop).
2. Copier le dépôt dans l'espace de travail cloud pour bâtir et tester (ex. `/home/claude/lrtest`).
   Le dépôt est autonome : tout ce qu'il faut est ici (source de l'écran, outils de construction, données de test).
3. Installer : `pip install -r requirements.txt --break-system-packages` et `npm install terser` (dans `outils/` ou global).
4. Lire ce fichier en entier, puis demander à Mathieu ce qu'il veut faire.

## Le projet
- **SlabCoach** : app de cartes (hockey, et bientôt baseball). Flask sur Render (www.slabcoach.com, gunicorn
  `-w 1 --threads 32`, disque /data 10 Go) + app iOS Capacitor (dossier `mobile/`, build Codemagic).
- DNS sur Cloudflare. Pousser = GitHub Desktop (Commit puis Push origin) ; Render déploie seul.
- Lancement public : **1er décembre 2026**. Soumission Apple : samedi 22 nov au plus tard.

## L'écran (ui/app.html)
- Source : `source/src_app.html` (gros fichier, ~2,5 Mo). Ne JAMAIS éditer `ui/app.html` à la main.
- Construire : `python3 outils/construire_cloud.py lr --ecrire` (depuis la racine du dépôt) → écrit `ui/app.html`
  (traduction EN via `i18n/*.json`, puis minifié par `outils/minifier.js` avec terser).
  Vérifié : depuis le dépôt, le résultat est identique octet par octet à la version en ligne.
- CSS ajouté à la main : avant le repère `/* 20 nov 2026 : le prix final d'un encan fini de la watchlist */`,
  avec préfixe `html body` pour gagner la priorité.
- Vérifier : aucune erreur JS dans la console (lancer le serveur local et ouvrir la page avec Playwright).

## Serveur local et tests
- Serveur : `LOCKERROOM_DONNEES=/tmp/srv_m LOCKERROOM_PORT=8431 LR_CALME_DEMARRAGE_S=99999 LR_RECHAUFFER_S=99999 python3 server.py`
  (en arrière-plan avec setsid nohup ; il faut ~18 s pour démarrer).
- Tests : `bash outils/lancer_tests.sh` (écrit `ECHEC ...` puis `FINI` dans /tmp/tests_resume.log). Tous doivent passer.
  `test_entrainement` échoue si le disque a moins de ~800 Mo libres (environnement seulement).
- Test du site SlabIQ (chiffres publiés) : `python3 outils/tests_site.py <ventes_hockey.tsv.gz>` (~11 min) ;
  données de base dans `outils/donnees_tests_site/` ; résultats dans `$LR_TESTS_TRAV` (défaut /tmp/claude-0/ts).
  L'empreinte du site est vérifiée par `tests/test_site_a_jour.py`.

## Livrer à Mathieu
- Écrire les fichiers changés directement dans le dossier `LockerRoom-` de son PC, vérifier le md5 (la copie arrive parfois
  périmée : revérifier après 25 s et recopier). Claude pousse lui-même avec GitHub Desktop (voir « Pousser » plus bas). Jamais de git (commit/push) depuis la VM.
- Avant d'écraser un fichier du PC : comparer pour être sûr que seuls nos changements diffèrent.

## Façon de travailler (Mathieu, CEO)
- Réponses en français, concises, sections avec ▓. Ultra simple : pas d'écriture en pattes de mouche, maximiser
  l'espace, visuel compris en 1 à 3 secondes.
- **Pas de barre de défilement sur ordinateur** (son navigateur est à 125 % : fenêtre ~1465×694). Tester à cette taille.
- Slab : 8×13,5 cm vertical ; même standard de slab dans Radar et Inventaire.
- Design : pastilles rondes, icônes en traits, pas d'emoji, de vraies données ; fenêtres au centre, fond flou, un X.
- Accroche, texte et rétention : lire docs/GUIDE_ACCROCHE.md avant tout écran, page, notification ou texte (recherche sur le comportement humain, nos règles, liste de vérification). Slogan : « Collectionne plus. Cherche moins. » Ton hobby, pas finance.
- La mission : aider monsieur, madame tout le monde à suivre sa collection, savoir quand acheter et vendre, sans le
  bruit des influenceurs. Un enfant de 12 ans doit s'en sortir.
- **SlabIQ** : tout changement de décision est testé avant/après sur des données jamais vues ; on garde seulement si ce
  n'est pas pire. Le site ne doit jamais annoncer plus que ce qui est mesuré.

## Règles permanentes
- Jamais de mot de passe, de NIP ni de clé dans le chat ; ne jamais demander de clé. Mathieu met les clés dans Render.
- Ne jamais toucher LOCKERROOM_CLE ; ne pas régler PSA_LICENCE ni LOCKERROOM_MISES_APPROUVEES ; ne pas toucher le
  disque ni les variables de Render ; ne pas monter les plafonds LR_* sans son accord.
- SlabCoach ne mise jamais tout seul.
- Licence eBay : comps, médianes, deals, prix suggérés, valeurs dérivées d'eBay = admin et Platine seulement
  (`comps_permis` / `ebay_prix_actif`). Le public ne voit jamais un prix dérivé d'eBay.
- Signaux de marché (22 nov 2026, « safe le plus possible ») : jamais tirés de l'API eBay (licence §9.5, §8.1.3) ; seulement
  des ventes passées obtenues d'un tiers, montrées en écarts % et courbes relatives, jamais un prix ni une annonce. Un seul
  interrupteur les coupe tous : `LR_SIGNAUX_MARCHE=0` (`signaux_marche_actifs`). L'« offre du jour » (API Browse) de la
  banque YG est coupée et hors de l'export (`LR_OFFRE_EBAY=1` seulement avec l'accord écrit d'eBay). Rien de nouveau ne
  garde du contenu de l'API eBay plus de 24 h. Démarches de Mathieu : to-do « legal_22nov » (eBay Growth Check, avocat).
- Goldin et Fanatics Collect (22 nov 2026, Mathieu : « go ») : PAS de scraping (Fanatics l'interdit ; Goldin appartient à eBay
  depuis 2024). Demandes de licence envoyées par Mathieu (courriels rédigés par Claude) ; on ne branche rien avant un accord
  écrit. Card Ladder = l'option d'une seule licence pour eBay, Goldin et Fanatics.
- Pas de population ni d'images PSA ; pas de logos LNH, d'équipes ou de fabricants ; pas d'étiquettes PSA/TAG.
- Nouvelles : titre + lien seulement ; pas Google News, ESPN, Yahoo ; pas de scraping de Google Trends ni de Fanatics.
- Pas de dépendance à 130point. Pas de faux témoignages.
- Courriels et formulaires : brouillon d'abord, envoi seulement après « envoie » de Mathieu pour chacun.
- Pas de suppression de fichiers sans permission. Le courriel de Mathieu ne sort jamais dans une requête externe.
- SlabCoach reste séparé de Hall of Cardz / Onetwelve (Shopify, Klaviyo, OpenArt = Onetwelve).

## Ce qui a été fait récemment (nov 2026)
- Plafond par compagnie de gradation (`score_slab.py` : PSA sans plafond, autres plafonnées à 91 ; TAG/BGS A, SGC/CGC B+).
- Valeur « autre note » (`deals.py` : prix d'une autre compagnie converti par PART_CIE).
- Cartes manquées corrigées : SSP ignoré dans la recherche, « Signature Handles » n'est pas une inscription,
  patch 1 couleur vs 3 couleurs (`patchs.py`).
- Market Low (`marche_cles.py` v2) : par sorte de carte et année, plus seulement des vétérans.
- Watchlist : prix final des encans terminés (`watchlist.finales`, chaque heure).
- Collection : signal « Garde-la » quand le joueur est au plus bas du marché.
- Inventaire Platine : comparaison avec les comps (`comps_inventaire`, 12 cartes/heure) ; repère si mal pricé.
- Entraîner SlabIQ : nouveau design sans défilement. PSA : envoi simplifié (`envoyerPSA`). security.txt en ligne.

- **Tendances « À acheter / À vendre »** (21 nov, `marche_joueurs.py`) : le marché de chaque joueur vs sa normale de 12 mois ;
  à acheter = joueur établi (120 matchs LNH), coté A ou B, pas en creux sur la glace (filtre dans `lockerroom.tendances_iq`) ;
  à vendre = au-dessus de sa normale ET à son plus haut. Chaque barème est rejoué sur le passé à chaque passe (1 fois/jour, dans
  la boucle de `server.py`) ; un barème qui ne bat pas le hasard n'est jamais utilisé ; l'écran n'affiche que le taux mesuré
  (« La preuve »). Depuis le 21 nov au soir, l'ACHAT est jugé comme un vrai pari : un par joueur et par creux,
  gagnant = revendu plus cher après 15 % de frais, à 2-3-4 mois ; gardé seulement si 55 % et + de gagnants et gain net médian
  de 5 % et + (en pratique : creux de −25 % et plus sous sa normale). Écran style Bourse d'Apple : nom, une ligne, un chiffre,
  1 à 3 barres (Mathieu : « tirer ma conclusion en quelques secondes »). « À vendre » : ses joueurs d'abord (« Tu en as N »). Recrues en creux : jamais à acheter (mesuré). Banque de raisons : `marche_signaux.json`. Mathieu veut 90 % et + :
  mesuré seulement pour les gros sommets (vente) ; ne jamais afficher plus que le mesuré. Dans le Radar, les cartes de ces joueurs montent
  (`lockerroom.a_acheter_noms`, même filtre). Tests : `test_marche_joueurs.py`, `test_tendances_marche.py`.
- **Render précharge l'app** (gunicorn `--preload`) : `server.py` est importé dans le processus maître ; le worker est une copie
  SANS les fils de fond. Les tâches de fond tournent dans le maître (le disque est partagé, pas la mémoire) ; le worker se
  réchauffe lui-même (`_rechauffer_worker`) ; le gardien des piles démarre dans le worker (`_gardien_assurer`).
- Scores SlabIQ de l'inventaire gardés sur le disque du compte (`<db>_scores_iq.json`) ; Gratuit : 15 cartes Radar,
  20 recherches/semaine, 10 annonces/mois (`forfaits.py`) ; Breaks : prix plancher et export Excel des prix.

- **Preuve « mesurable et répétable »** (nuit du 21-22 nov, exigence de Mathieu avant le lancement) : `outils/bulletin_iq.py` rejoue
  le test du site à 5 dates (ventes connues ce jour-là seulement) → `ui/slabiq_bulletin.json` + bloc `<!--bulletin-->` de
  `ui/site_slabiq.html`. Radar Pro : 60-71 % gardent leur valeur à chaque date (hasard 6-12 %). `profit_apres_frais` du test est
  une PART d'achats rentables (10-20 %), pas un rendement : ne jamais écrire « +20 % de profit ».
- **« À acheter » n'est pas prouvé** (testé sur la même carte exacte : gain net médian ~0 % après 15 % de frais) : caché du public
  (`lockerroom.ACHAT_PROUVE = False`), l'admin le voit « à l'essai ». Public : « Au plus bas » (un fait, `marche_joueurs.liste_bas`)
  et « À vendre » (58-62 % rebaissent sur la carte exacte, hasard 42 %). Ne pas fouiller d'autres barèmes sans plus d'historique.

- **Couleurs des tuiles** (22 nov) : `--t1..--t4` = la couleur choisie et ses voisines sur le cercle (oklch, ±50°, +160° adoucie),
  plus de contraste ; points des titres de section = anneau net (plus de halo rogné). Revenus et coûts : 3 cartes à gros chiffre
  (Revenus, Coûts, Résultat + abonnés Pro pour couvrir). Test SlabIQ : 2 colonnes à l'ordi, sans défilement.

- **Gradée sous 9 = brute** (22 nov, Mathieu) : `cartes_match.grade_bas` ; la cible d'une carte notée sous 9 (toute compagnie,
  ACA ajoutée) se cherche et se compare comme une brute (comps de brutes et de notes sous 9) ; jamais un 9 ou un 10, ni ramené
  (`deals._facteur_note`). `credits` garde sa catégorie « gradee <9 ». Grader ? : une ligne (« PSA 10 X au lieu de Y · 1 chance sur N »).

- **Chiffres publiés toujours à jour** (22 nov, Mathieu : « à chaque fois qu'on met le test à jour, update partout ») : à chaque
  nouvel export de ventes, refaire `python3 outils/tests_site.py <export> --ecrire` (site SlabIQ + ui/slabiq_tests.json, que l'app
  lit via iq_publie) puis `python3 outils/bulletin_iq.py <export> --ecrire`, et pousser. Plus de « (avant : X %) » sur l'accord.

- **Radar au cell, entête dégagée** (23 nov, `vueDeals` / `vueMesDeals`, `tests/test_radar_entete.py`) : la grosse bande SlabIQ
  est partie ; SlabIQ = petite pastille `#d-iqp` à côté de Mes cibles et Watchlist. La barre = `Mon radar` + 2 ronds : loupe
  `#md-loupe` (ouvre le champ `.md-rech` À LA PLACE de la barre, classe `rech` sur `.md` ; le × `#md-q-x` vide et referme) et
  tri `#md-t2`. « Voir » est la 1re rangée de la fenêtre Mon radar (`configurerRadar({voir})` → `ouvrirVoir`). La nouvelle WOW
  reste sous la barre ; « Voir ses cartes » ouvre le champ (`md._rech`). À l'ordi (1100×640 et plus, pas `tel-large`) : rien
  ne change (les 3 menus, la recherche dans l'entête fixe). Le focus du champ se fait DANS le toucher (iOS).
  Au cell : le titre « Mon radar » est centré dans son bouton (`.md-g-t` : marge de gauche = l'engrenage + l'espace) et la
  nouvelle WOW a 14 px dessus ET dessous (`html body .md-wow{margin:0 0 14px}` ; avant : collée aux tuiles).
  Radar ADMIN au cell (`.d-ligne:has(#d-tour)`, 699 px et moins) : 2 rangées en flex (une coupure `::after` pleine largeur) :
  [Deals | Watchlist] [SlabIQ] … (roue admin) ; puis prochain tour, ↻ encans, annonces vérifiées ; 16 px entre le titre, les
  rangées et la recherche. Sous 410 px la pastille SlabIQ se cache en admin. À l'ordi en vue admin, sous 1800 px : pastilles
  en version courte (`.d-pc`) et onglets à leur largeur : tout tient sur UNE rangée, la recherche fait ~400 px à 1465 px
  (avant : roue dessous, recherche de 30 px). Reste serré entre 1100 et 1250 px. Pour mesurer en local, retirer la carte
  « Tune your Radar » de `.tete-fixe` (elle élargit la colonne du titre ; Mathieu ne l'a pas).
- **Tendances top 25** (23 nov, `lockerroom.tendances_iq`, `TEND_TOP/TEND_GRATUIT/TEND_PCT_MIN`) : Plus bas et Plus haut =
  les 25 plus gros écarts (seuil 1 %, plus 10 %), triés du plus gros au plus petit, avec un rang. Gratuit (ni Pro ni admin) :
  `_tendances_gratuit` vide les 20 premiers (le serveur n'envoie que le % et la courbe : `verrou`), les 5 derniers lisibles ;
  l'écran : `ligneV`, `data-pro-lock="tendances"`. Le local est admin : simuler avec une réponse interceptée (`/home/claude/vue/tend2.py`).
- **Barre du haut au cell** (23 nov) : le « ? » du guide n'a PAS la classe `rond` (36 px dans `.barre-mode`) : `.haut-aide` fait
  44×44, sinon toute la page remonte de 8 px (Mathieu : « tout semble décalé vers le haut »). `tests/test_guide_app.py` le garde.

- **Simulation d'un an du site, revérifiée** (23 nov, `outils/recherche/avenues/sim.py`, `sim2.py`, LISEZMOI) : toujours vraie
  (−4,7 % / +6,6 % / ≈ 600 $) ; elle suit la LETTRE seule, pas le Radar Pro. La règle du Radar Pro y donne +8,1 % mais moins de
  cartes (même gain en dollars) : on ne change pas la page. « A et plus + ≤ médiane » affiche +23 % : un mirage (rabais
  profonds sur cartes brutes ; rien sur les gradées) : NE PAS publier. Le 77 % du Radar Pro tient (76 % à rabais léger, 73 % gradées).

- **Breaks : « Vaut plus scellée »** (23 nov, `marche.verdict_ouvrir(ev, boite, part_mesuree)`, `OUVRIR_PART_MIN = 50`,
  `tests/test_ouvrir_mesure.py`) : Mathieu devant « Keep sealed −93 % » sur Ice : « tu veux dire quoi ? ». Le verdict comparait
  la valeur des cartes d'une boîte à son prix scellée, mais pour Ice et Artifacts cette valeur venait à 0 % de vraies ventes
  (valeurs par défaut : 15 $ par boîte d'Ice). Maintenant : aucun verdict si moins de 50 % de la valeur vient de vraies ventes
  (`calcul.prix_catalogue` → `part_mesuree` ; `catalogue_liste` rend `ev_mesuree_pct`) ; le badge dit « Vaut plus scellée »
  sans chiffre ; l'astuce de l'accueil (`astuces.ouvrir`) dit la part de vraies ventes. Sur les valeurs locales du 22 oct :
  6 produits sur 26 gardent un verdict. À regarder en ligne : combien en gardent un avec les valeurs du jour.

- **Site : la simulation d'un an est RETIRÉE** (23 nov, Mathieu : « oui » ; `ui/site_slabiq.html`, `outils/site_iq.py`,
  `tests/test_site_sans_simulation.py`). Le graphique « un budget de cartes par mois pendant 1 an, avec ou sans SlabIQ » affichait
  un profit AVANT frais eBay (+350 $ / −277 $ ; après frais 13,25 % + 0,40 $ : −412 $ / −1 048 $, écart ≈ 640 $, 96 % des cas)
  avec des lettres fixées après coup (apprises jusqu'à la mi-octobre 2026, achats dès nov. 2025). Le méga test du 22 nov
  (`outils/mega_test_resultats.json` : lettres connues à l'époque, frais compris) ne prouve aucun profit de revente (raté à
  6 dates sur 6 ; le Radar Pro a 2 à 3 fois plus de gagnants que le hasard). À sa place, en haut de la page SlabIQ : le
  comparatif mesuré (`<!--vs-->`, remonté de « Nos tests ») sous « Tes chances, seul ou avec SlabIQ. ». La mesure `sim` reste
  dans `ui/slabiq_tests.json` pour la recherche. NE JAMAIS remettre un profit de revente sur le site.
  Même jour : dans le comparatif (`site_iq.bloc_vs`, les deux pages), chaque chiffre des « faits » est écrit dans les deux langues
  (« 180 519 » / « 180,519 », « 76 % » / « 76% ») ; `tests/test_chiffres_partout.py` refuse un nombre à la française en anglais.
- **Ce qui s'améliore tout seul (vérifié dans les journaux Render le 23 nov, question de Mathieu)** : aucune tâche programmée côté
  Claude ; tout est sur le serveur. Score SlabCoach : réappris aux 3 jours, la nuit (`score_appris`, journal « Score SlabCoach :
  … reapprendre lance » : 18 et 21 nov), gardé seulement s'il tient le garde-fou (précision ≥ 0,90 sur 10 jours jamais vus, pas
  plus de 0,01 sous la dernière mesure). Validation SlabIQ : 1 fois/semaine (`validation_iq`, dernière passe le 18 nov au soir :
  accord 0,639 sur 128 114 ventes ; corrections automatiques + questions à l'expert). Chaque heure : la demande des joueurs.
  PAS automatique : les tests publiés sur le site (export des ventes par Mathieu → `outils/tests_site.py --ecrire` → push) et
  les réponses de Mathieu aux questions de SlabIQ (Admin → Entraîner SlabIQ).
- **Plan des 6 premiers mois et envoi à Apple (23 nov au soir ; Mathieu : « planifier mes premiers 5-6 mois », puis « j'ai rien
  demandé à Apple encore »)** : le plan est sur le Whiteboard « SlabCoach : les 6 premiers mois »
  (https://claude.ai/artifact/4QXyEyEFH3pq9g8Pe4YYGW) : déc. tenir debout, janv. lire les chiffres des premiers essais, avant le
  15 fév. être prêt (Series 2 prévue le 24 fév., date limite des échanges le 1er mars 2027), mars acquisition, avril rétention,
  mai décider (baseball, licences, Platine). Zones : Apple, données, serveur (un seul processus), argent, légal, lui seul, se faire
  connaître, dispersion. Dans la liste admin (`ceo.py`) : `SEMIS["apple_23nov"]` (ap_accord et ap_build le 24, ap_soumettre le 25,
  ap_planb le 29) et `SEMIS["plan_6mois_23nov"]` (projet « Les 6 premiers mois » : p6_charge, p6_support, p6_budget, p6_pc,
  p6_createurs, p6_janvier, p6_fevrier, p6_mai) ; `CLOS["clos_23nov_soir"]` ferme `t_sim` et `l1_apple` (remplacée).
  **Fiche App Store refaite** (`mobile/APP_STORE.md`) : l'ancienne (27 oct) promettait « le vrai prix… tiré des ventes réelles »
  et des « ventes comparables » que le public ne voit plus ; la nouvelle suit le site (« Collectionne plus. Cherche moins. », la
  lettre, le Radar, la collection). Sous-titre « Cartes de hockey notées A+ à E ». Captures : à refaire par Mathieu sur son iPhone
  en vue Pro (celles de `mobile/captures_v2/` datent du 27 oct). **Note au réviseur vérifiée pas à pas** sur un iPhone simulé
  (serveur local `LOCKERROOM_MULTI=1` + `LOCKERROOM_DEMO_CODE`, agent « LockerRoomiOS », faux plugin `NativePurchases`) : le lien
  de l'écran de connexion s'appelle « Démo / Demo » (la note disait « Code de démonstration ») ; l'achat intégré : Profil › pastille
  « GO PRO » › « See Pro » (la feuille montre nom, durée, prix, renouvellement, Conditions, Confidentialité, Restaurer) ; la
  suppression du compte : Profil › My account › « Help, sign out, delete account ». Deux corrections dans l'app : le compte démo ne
  voit plus la fenêtre « Tu utilises déjà SlabCoach ailleurs ? » (`lockerroom.py`, `compte_neuf`) et la ligne du Profil
  « Soutien, conditions, déconnexion » devient « Aide, déconnexion, suppression » (règle 5.1.1(v)). Tests : `tests/test_demo_apple.py`,
  `tests/test_ceo_apple.py`. PAS vérifié : l'état réel chez Apple (accord « Applications payantes », abonnement créé, clés APNs
  dans Render) ni un build Codemagic récent : seul Mathieu peut le voir. Dans l'app iPhone, le Pro est mensuel seulement.
- **Lot de cartes : vitesse, titre, retirer (23 nov au soir ; Mathieu en direct sur son iPhone)**. Mesuré dans le journal Render
  (son lot de 19 h 28, heure de Toronto) : 4 cartes en 1 min 50 s (la 1re en 20 s, les autres 35 à 60 s, l'étape « titre et prix »
  domine), puis `serie_candidates` 10,0 s et `paires_verifier` 6,6 s à l'ouverture de « Programmer ». Fait : (1) `LOT_PARALLELE`
  3 (2 avant) ; (2) chaque carte écrit « Lot : carte lue en X s (lecture · titre et prix · garde) » et `annonce_preparer` écrit
  « Preparer lent : … (ventes · cartes proches · annonces eBay) » au-delà de 8 s : ON NE SAIT PAS ENCORE quelle partie du prix
  est lente (SoldComps/CompSniper 15 s max par appel, TheCardAPI 12 s, eBay) : lire ces lignes après son prochain lot avant de
  toucher au reste ; (3) `serie_candidates` ne lit que les cartes à programmer (`inventaire_liste({"a_programmer": True})`) :
  sur un inventaire simulé de 2 000 cartes (504 Mo), disque froid : 0,92 s → 0,23 s ; le gain réel dépend de son inventaire, à
  relire dans le journal (« Lent : POST /api/serie_candidates ») ; (4) ESSAYÉ PUIS RETIRÉ : noter la paire devant/dos
  confirmée par la lecture du lot dans le cache de `paires_verifier` (gagnait 6,6 s) : c'est la 2e vérification demandée par
  Mathieu le 11 nov après 3 annonces au mauvais dos ; `tests/test_lot_serveur.py` la garde. Ne pas l'enlever sans son accord. Piste non faite : `inventaire_liste`
  lit encore `json_extract(etat_json…)` pour tout l'inventaire (page Inventaire) : mettre note_min/note_max en colonnes.
  **Titre** (« 2x opc et c'est une blue rainbow. Sert-toi du code BA ») : `annonces.titre_optimise` et `ebay_csv.titre_annonce`
  n'écrivent plus la marque quand le set la contient ; `cartes_match.completer_par_code` (appelé aux 2 lectures) donne le
  parallèle d'après le code, table `codes_variantes.json` apprise des ventes par `outils/apprendre_codes_variantes.py <export>
  --ecrire` (20 ventes par saison, 85 % des titres, noms faits de couleurs et de finis seulement) : BA = Blue Rainbow
  (O-Pee-Chee Platinum 2022-23 à 2024-25, 96 % de 395 ventes), RA = Red Rainbow (2025-26 seulement ; avant, RA = Rookie
  Autographs). Une autre couleur lue sur la carte n'est jamais écrasée (le champ passe « à vérifier »). À relancer avec chaque
  nouvel export. **Programmer, étape 2** : bouton « Retirer » par carte (sort du lot, reste dans l'inventaire ; la dernière
  retirée ramène à l'étape 1). Nouveautés n: 244. Tests : `test_codes_variantes.py`, `test_lot_vitesse.py`. Tâche admin `lv_temps`.
  Vu sans y toucher : Kaplan Future Watch Auto /999 à 5 $ et Wood Inscribed à 250 $ dans la même capture (prix à regarder).
- **Soirée du 23 nov, suite (Mathieu en direct, à l'ordi)**. (1) **Nouvelles de l'accueil à l'ordi** (« c'est tout pogné ») :
  7 rangées de hauteur égale dans une hauteur fixe ; la nouvelle WOW (3 lignes) débordait (mesuré à 1456×690 : rangée 75 px,
  texte 79 px). Rangées `flex:1 0 auto` + `nlAjuster()` (cache les dernières rangées tant que la liste déborde, 3 au moins ;
  refait au changement de taille). Test : `test_nouvelles_rangees.py`. (2) **Admin « Sorties à venir »** (« Loading… 94 % ») :
  le serveur répondait en < 1 s par un refus (réponse de 101 octets = « HTTP Error 403: Forbidden » ; la page de Checklist
  Insider se lit d'ailleurs, donc c'est notre serveur qui est refusé) et `blocSorties` sortait sans rien afficher. Maintenant :
  la raison + « Réessayer », ou « rien à venir » ; `sorties.lister` écrit « Sorties : … » au journal et ne redemande pas avant
  15 min. NE JAMAIS contourner ce refus (autre agent, autre adresse) : demander la permission ou entrer les dates à la main ;
  à faire décider par Mathieu. Test : `test_sorties_refus.py`. (3) **Ménage de la liste admin** (« 86 tâches c'est bcp trop ») :
  `SEMIS["menage_23nov"]` + `CLOS["clos_menage_23nov"]` : 87 ouvertes → 25 (18 à lui, 7 à Claude) ; les petites tâches d'un sujet
  = une tâche avec sa liste dans la note. RÈGLE : une nouvelle tâche seulement si elle ne tient dans aucune existante ; jamais
  plus d'une vingtaine à lui. Test : `test_ceo_menage.py`. (4) **Page SlabIQ, « Nos tests »** (« on dirait qu'on s'empire…
  remplacer par autre chose de plus convaincant ») : plus de tableau par date ; `bulletin_iq.rendre` montre les mêmes 5
  résultats, un point par test sur une échelle (Radar Pro 77 à 92 %, seul 7 à 11 %), titre « Refait 5 fois. Le Radar Pro
  l'emporte 5 fois sur 5. » (compté seulement si le bas de l'intervalle bat « seul »), le plus récent écrit en toutes lettres.
  « SlabIQ s'améliore chaque semaine » N'EST PAS écrit : le chiffre du Radar Pro baisse de test en test (92 → 77 %) ; ce qui
  monte dans les mêmes tests : accord 0,65 → 0,77, « A se revend X fois plus que E » 3,8 → 7,8, achats 187 → 475. Cause de la
  baisse PAS vérifiée (hypothèse : plus de cartes couvertes) : tâche `g_c_jeudi`. Règle de livraison rappelée (ex-tâche `v_push`) :
  à partir du 1er décembre, pousser tôt le matin ou tard le soir (chaque push = 3 à 5 minutes lentes : le 23 nov à 20 h 01,
  `achetees_tableau` 10,8 s et `accueil` 5,5 s dans la minute suivante).
- **Admin « Activité » refaite (23 nov, « bcp trop long à scroller pour rien »)** : `adminActivite` : période + 3 chiffres sur une
  ligne, graphique de 54 px (svg `preserveAspectRatio="none"` : il grandissait avec la fenêtre, ≈ 290 px), les 3 classements côte
  à côte (6 lignes, 4 au cell, « Tout voir · N »), « jamais utilisées » dans un `<details>`, commentaires en pastilles par
  catégorie (un toucher montre la liste). Mesuré à 1456×760 : 656 px, aucun défilement. Test : `test_activite_compacte.py`.
  LEÇON pour les autres fenêtres admin : à l'ordi, une fenêtre tient sur un écran ; les listes en colonnes, le détail au toucher.
- **Repère de prix d'une annonce (23 nov au soir ; Mathieu : « va falloir que tu fasses attention », 3e fois sur ce sujet après
  les 8 et 21 nov)**. Sa Michael Misa 2025-26 SP Rookie Authentics OR (jersey) à 55 $ : « Too high +424 % · market $10 · 3 sales »
  avec le bouton « Match the market · $10 », alors que la même carte s'est vendue 61 $ (3 oct.). Dans nos ventes, le #122 existe en
  4 versions : base /1749 et Blue (2 à 6 $), Jersey (10 à 14 $), Jersey Patch (42 à 83 $), Gold « Game Used Patch » (≈ 60 $).
  Le repère de l'annonce (`sante`, passe `_sante` → `c.marche`) a très probablement pris les ventes « Jersey » : PAS vérifié (je
  n'ai ni le titre de sa fiche ni les 3 ventes ; lui demander). Sa règle, redite : « le prix est toujours plus cher que la last
  sold des 3 derniers mois / moyenne pondérée, la plus chère, d'environ 15 % ». Fait : `sante.evaluer_vendues(…, derniere,
  ponderee)` : repère = max(dernière vente 90 j, médiane pondérée `deals.mediane_recente`) ; bon prix = repère + 15 %
  (`MARGE_NEGO`) ; « baisser » seulement au-delà de + 25 % (`HAUT_VENDUES`, avant + 15 %) et la suggestion = repère + 15 % ;
  plus du DOUBLE du repère avec moins de 8 ventes → verdict « verifier », aucune suggestion (donc jamais de baisse automatique
  ni de rabais conseillé) ; `sante_liste("baisser")` écarte aussi les vieux repères douteux ; à l'écran `repere(c)` dit
  « À vérifier · même version ? » sans bouton, et « Mettre au marché » = repère + marge de négo (15 %). Le chemin des comps
  (`comps_valeur`) a la même garde. Test : `test_prix_repere.py`. RESTE (important, pas fait) : `cartes_match` traite « Jersey »
  comme « Patch » (`patch: True` pour les deux) et la couleur OR de cette carte n'est lisible que par le lettrage doré : revoir
  la séparation Jersey / Patch / Or au banc (`outils/banc_valeur.py`) avant d'y toucher, jamais à l'aveugle.
- **« À liquider » (23 nov, tuile à 80 : « 30 jours c'est peu ; si pas de watchers, peu ou pas de views, ou 90 jours affiché »)** :
  `lockerroom.popularite` : 90 jours en ligne et plus, OU 60 jours et plus avec 0 suivi et peu de vues (ou vues inconnues) ;
  avant : 30 jours. Le 60 est MON choix (le même que « traîne ») : il n'a pas donné de chiffre, lui faire confirmer.
  Test : `test_popularite.py`.
- **Consignation, « rien se passe quand je clique » (23 nov, 59 cartes)** : aucun appel `consig_*` au journal Render entre
  20 h 54 et 21 h 07 : rien ne partait du navigateur. Reproduit : Exporter, Exporter (ou Imprimer), puis Annuler → la question
  « Retirer N annonces d'eBay ? » restait affichée avec des boutons morts. `feuilleConsigner` : une seule question à la fois
  (`question`), bandeau d'origine gardé une fois (`bandeau0`). Test : `test_consig_question.py`. PAS confirmé que c'était SA
  suite de gestes : lui faire réessayer après le push. Rappel : « Retirer et continuer » termine vraiment les annonces sur eBay.
- **Misa, la cause trouvée (23 nov, 21 h 30 ; son titre : « 2025-26 SP Hockey Rookie Authentics Patch RC - Michael Misa #122 »)**.
  Rejoué sur l'export : 6 ventes retenues dans les 90 jours, valeur sûre 10,49 $. 5 des 6 étaient des « SP Game Used - Authentic
  Rookies #AR-MM » (autre produit, autre carte ; de 1,43 à 143 $) ; la 6e est « SP ROOKIE AUTHENTICS JERSEY #122 » vendue 10,49 $
  le 20 nov. La vente Gold à 61 $ est refusée parce que son titre ne dit pas « Gold » ; les « Jersey Patch » à 43 $ datent de
  plus de 90 jours. Corrigé dans `cartes_match.raisons_refus` : (1) une vente qui porte un code de carte avec dièse (`_code_diese`,
  #AR-MM) n'est pas la carte #122, ni celle d'un autre code ; (2) « SP Game Used » en toutes lettres d'un seul côté = autre
  produit, sauf si l'autre titre dit aussi « game used ». « SP » seul ne tranche rien (short print). Mesuré sur 19 562 paires
  de vraies ventes : 25 comparaisons retirées sur 1 435 gardées (1,7 %), toutes de vraies erreurs à la lecture. Test :
  `test_misa_comps.py`. PAS RÉGLÉ et à lui de trancher : sa carte (dos « JERSEY », lettrage doré) est-elle la version Gold
  (≈ 61 $) ou la Jersey (10,49 $ le 20 nov) ? Avec son titre actuel il reste UNE vente en 90 jours : plus de verdict.
  Mathieu, 21 h 44 : morceau « uni » = c'est une JERSEY. Le « marché 10 $ » était donc le bon ordre de grandeur (10,49 $ le
  20 nov ; 13 et 14 $ en mars), obtenu avec 5 mauvaises ventes sur 6 ; c'est le mot « Patch » de son titre qui est faux.
  Mathieu, 21 h 41 : « pas gold ». Sur Misa #122 seulement, trois niveaux de prix : Rookie Authentics sans morceau 1 à 6 $
  (15 ventes), « Jersey » 10 à 14 $ (3), « Patch » pas Gold médiane 43 $ (5), Gold 60 $ (1). Une seule carte : trop mince pour
  changer la règle pour toutes ; mesurer Jersey seul contre Patch sur tous les jeux avant d'y toucher.
  Jersey et Patch restent confondus par `_RE_PATCH` (les vendeurs mélangent les deux mots : ne pas séparer à l'aveugle).
- **« Je veux pas cliquer, tout doit se faire auto » (Mathieu, 23 nov, 21 h 55)**. État vérifié : le serveur refait seul le
  test de prédiction chaque semaine (`slabiq_test`, fichier `slabiq_test_donnees.json.gz`) et le signal par joueur se note seul
  chaque jour (`signal_joueurs.noter`). Encore manuel : (1) le test PUBLIÉ sur le site (export des ventes par Mathieu →
  `outils/tests_site.py --ecrire` → push) ; (2) le push par GitHub Desktop (sa règle : jamais de git depuis la VM). Fait :
  sa tâche `r_donnees` fermée, tâche Claude `g_c_auto` (26 nov) : faire tourner le test du site SUR le serveur, la nuit, le site
  lit le résultat ; garde-fou obligatoire (échec ou chiffre qui bouge trop = on garde les anciens chiffres + alerte admin), car
  « le site ne doit jamais annoncer plus que ce qui est mesuré ». À vérifier avant : mémoire et durée sur Render (le test prend
  ~11 min ici, 1,15 M de ventes ; un seul processus). Essayé : le navigateur de l'app Claude sur son PC n'est PAS connecté à
  l'admin (renvoi à /connexion) ; ne pas lui redemander de s'y connecter, il ne veut aucun clic.
- **Nouvel export du 23 nov, 22 h 10 (hockey 1 772 256 lignes, 1 456 171 uniques ; baseball 138 510)** : copies dans
  `/home/claude/export_2311/` (la VM ne les garde pas : les redemander). 444 000 ventes de plus que le matin, surtout 2023-2025.
  Test du site refait SANS écrire (`LR_TESTS_TRAV=/tmp/claude-0/ts2311soir`, 12 min) : 768 209 ventes, coupe 27 sept (avant :
  15 oct), reventes dès le 22 oct. Radar Pro 74,0 % (674 achats, IC 70,9-77,2 ; publié : 77,7 % sur 475) : revendue 92,9 %
  (90,1), garde sa valeur 79,7 % (86,2) = c'est « garde » qui baisse. Seul 9,6 % (11,1). Accord 0,743 (0,765), rho 0,976
  (0,952), UNE inversion B (7,9 %) sous C (9,7 %). A / E : 7,0 fois (7,8). Simulation : +9,4 % contre -1,8 %, bat 94 % (96).
  RIEN PUBLIÉ : demandé à Mathieu s'il publie 74 % (il trouve que la baisse « paraît mal » ; la règle dit que le site ne dit
  jamais plus que la mesure). Les deux tests ne couvrent pas la même période : ne pas dire « baisse » sans le préciser. Cause
  non vérifiée (hypothèse : achats de fin septembre, au sommet du début de saison).
- **Radar Pro : « pas une carte neuve » (nuit du 23 au 24 nov ; Mathieu : « continue à travailler pour rendre SlabIQ
  infaillible et modifie au besoin, tu as mon accord si c'est pour s'améliorer »)**. Recherche : `outils/recherche/garde/`
  (LISEZMOI.txt). Trouvé : (1) avec la MÊME règle, le chiffre du Radar Pro va de 43 à 90 % selon la fenêtre sur un an : la
  « baisse » 92 → 74 % n'était pas SlabIQ qui s'empire ; (2) la cause des mauvaises fenêtres = les cartes NEUVES (moins de 45
  jours depuis leur 1re vente : 27-35 % réussis ; 60 jours et plus : 74-86 %) : les sorties (Series 2 en mars, Extended en
  juin, Series 1 en novembre). Règle ajoutée, sans nouveau réglage : `liquidite.VIEUX_MIN = 1` = au moins une vente entre 60
  et 90 jours avant (`liquidite.signaux` rend maintenant (liq, med, vieux) ; `passe(liq, med, total, vieux)` ; vieux inconnu =
  refusée). Choisie sur oct. 2025 à mars 2026 (70,0 → 85,6 %), jugée sur avril à oct. 2026 (72,2 → 84,8 %). `vitrine.py` :
  `_vieux` gardé avec l'annonce, `_completer()` remplit les annonces déjà en vitrine au balayage suivant (sinon elles
  resteraient cachées). `outils/tests_site.py` mesure la même règle. Interrupteur : `LR_RADAR_ANCIENNETE=0` dans Render.
  Test officiel refait et ÉCRIT sur le site (export du 23 nov au soir) : Radar Pro 84,6 % (454 achats, IC 81,1-87,7 ; avant
  la règle : 74,0 % sur 674), se revend 96,7 %, seul 9,6 %. Bulletin refait aux 5 dates (29 sept, 13 oct, 27 oct, 10 nov,
  24 nov) : 86, 92, 86, 88, 85 % ; seul 11, 10, 9, 10, 10 %. Le site dit : 84 % contre 10 %, 96 % contre 19 %, 6 fois (A et
  A+ contre E : 6,8), ≈ 75 % d'accord (0,743), 765 k+ ventes, 990 joueurs. `iq_publie.pro` : « seul » au plus proche (9,6 →
  10, comme le bulletin ; avant : 9 d'un côté, 10 de l'autre). Nouveautés : un point ajouté à l'entrée 244.
  REJETÉ (sur-apprentissage : bon sur la période de choix, rien sur l'autre) : A et plus seulement, 50 $ et plus. À OFFRIR à
  Mathieu, pas appliqué (tient sur les deux périodes, mais moitié moins de cartes) : + 12 ventes et prix à 7 % sous la médiane
  = 91 % (44 cartes différentes à la dernière fenêtre contre 83). PAS RÉGLÉ : la pire fenêtre de l'année reste à 67 % (mai
  2026 : Demidov 63 %, Bedard 58 %) ; environ une annonce sur trois ne passe plus (vérifier que le Radar Pro a assez de
  cartes après le push : Admin, tâche `g_cell` point 3) ; B se revend moins que C (7,9 contre 9,7 %) = la MESURE (reventes de
  la même carte : B = autos, numérotées, patchs, peu de copies ; C = cartes de base), rien changé, à reprendre jeudi.
  Page SlabIQ, liste « Amélioré cette semaine » (écrite à la main dans `ui/site_slabiq.html`) : ligne ajoutée « Radar Pro : plus
  de cartes tout juste sorties ». La 1re ligne de cette liste, « 214 joueurs ajustés par le marché », n'est PAS tirée du test
  (le test du soir compte 124 corrections) : à vérifier ou à retirer jeudi.
  Vu en passant, pas corrigé : `tests/test_vitrine.py` a échoué une fois sur « database is locked » (PRAGMA journal_mode=WAL
  de `liquidite._cx` pendant que le fil de fond écrit) ; pas reproduit en 8 passes.
- **État du push (24 nov, 0 h 15)** : Mathieu a poussé lui-même à 22 h 05 (commits 49786a7 et 102be57 « oudh », en ligne à
  22 h 06, aucun Traceback au journal ; la minute lente d'après push est toujours là : `achetees_tableau` 24,6 s,
  `admin_resume` 19,4 s). Ce push contient : règle de prix et « À vérifier », Activité, « À liquider », consignation, Misa
  (code de carte, SP Game Used), ménage et tâche `g_c_auto`. PAS POUSSÉ (sur son PC, md5 vérifiés, 18 fichiers) : le Radar Pro
  « pas une carte neuve », le test du site et le bulletin refaits, `iq_publie.pro`, Nouveautés, `outils/recherche/garde/`.
  Le PC affichait « Enter your PIN » : ne jamais le taper. Vu au journal : eBay répond 429 (« Too many requests ») à la
  synchro des vues des annonces (22 h 07 et 23 h 09) : pas regardé.
- **Radar : « beaucoup de cartes », pour chacun (24 nov, 7 h 51 ; Mathieu : « il nous faut beaucoup de cartes à proposer. Chaque
  personne collectionne des équipes et joueurs différents, donc notre radar doit s'adapter aux demandes de chacun et leur
  offrir le meilleur »)**. Sa réponse à l'offre « 91 % avec moitié moins de cartes » : NON, on garde plus de cartes. Mesuré
  (`outils/recherche/garde/couverture.py`, ventes de 30 $ et plus des 90 derniers jours, 522 joueurs qui se vendent) : 427
  joueurs n'ont AUCUNE carte à 82 et plus (règle par défaut), 343 aucune à 76 et plus (règle d'un joueur SUIVI) : celui qui
  suit Evangelista, Dorofeyev ou Doan ne voyait rien de lui, sans le savoir. Fait :
  (1) `lockerroom.Api._radar_rangee_suivie` : la rangée d'un joueur ou d'une équipe SUIVI n'est plus jamais vide ; sous
  `RADAR_RANGEE_MIN` = 24 tuiles, on complète avec les meilleures de ce joueur (note la plus haute d'abord, « elargi »),
  jamais une base ni un lot, jamais sous C (`RADAR_RANGEE_PLANCHER` = 50), jamais sous son prix minimum. Si l'utilisateur a
  choisi lui-même sa note minimum dans les Filtres, son choix tient (rien d'ajouté). Avec le plancher C, il reste 11
  joueurs sur 522 sans aucune carte. « À la une » (la règle prouvée) ne change pas ; l'empreinte du test non plus.
  (2) Filtres du Radar : le choix par défaut s'appelait « B et + », mais le serveur appliquait la règle du 19 nov (A- et
  plus ; B+ pour ses joueurs), et choisir « B et + » renvoyait cette même règle (impossible d'avoir les B). Maintenant :
  « Recommandé » (défaut, `iq_min` nul) et « B et + » envoie 65 pour vrai.
  (3) Journal : « Vitrine : N annonces montrables · … », une fois aux 30 min (`deals._vitrine`) : après le push, lire ce
  chiffre pour juger si « À la une » a assez de cartes avec la règle « pas une carte neuve » (elle en enlève une sur trois
  au banc ; « À la une » montre 60 tuiles au plus).
  Tests : `test_radar_digne.py` (complété), `test_radar_suivi_plein.py` (le Radar complet, de la recherche à la réponse).
  Nouveautés : « Tes joueurs, toujours là » (entrée 244). TROUVÉ, PAS CHANGÉ, à lui de décider : les barres du Radar ne
  suivent pas les lettres (la lettre A- commence à 80, la barre « A- et plus » est à 82 ; B+ : 73 contre 76 ; A : 85 contre
  86) : une carte notée A- à 81 ne passe pas « A- et plus ». Les aligner donnerait plus de cartes, mais `liquidite.NOTE_MIN`
  fait partie de la règle testée (refaire le test du site et le bulletin, environ 1 h 15 de calcul).
- **État du push (24 nov, 8 h 15)** : Mathieu a poussé à 8 h 00 (commit d8bf62f « push », en ligne à 8 h 02) : le Radar Pro
  « pas une carte neuve » et le site refait sont EN LIGNE (vérifié : la page SlabIQ dit 84 % contre 10 %, 5 fois sur 5,
  84 à 92 % ; aucun Traceback au journal). PAS POUSSÉ (sur son PC, md5 vérifiés, 8 fichiers) : la rangée suivie jamais vide,
  les Filtres (« Recommandé », « B et + » pour vrai), le journal « Vitrine : N annonces montrables », `couverture.py`.
  GitHub Desktop affichait encore « 0 changed files » et ne réagissait pas aux clics (3e fois : 23 nov 20 h 54, 21 h 11,
  24 nov 8 h 12) : lui demander de le redémarrer, puis Commit + Push.
- **« Presque pas de cartes dans le Radar Pro, ça fait pas de sens » (Mathieu, 24 nov, 8 h 29, 25 min après le push de la
  règle « pas une carte neuve »)**. MA FAUTE : les annonces déjà en vitrine n'avaient pas leur signal `_vieux` ; `passe()`
  les refuse tant qu'il manque, et `_completer` ne passait qu'au balayage suivant du chasseur, 400 à la fois : « À la une »
  VIDE après la mise en ligne. Corrigé dans `lockerroom.py` (pas dans `vitrine.py`, qui fait partie de l'empreinte du test) :
  `vitrine._completer(vitrine.MAX)` juste avant `vitrine.liste(90, …)`. Test : fin de `test_radar_suivi_plein.py`. Leçon :
  une règle qui a besoin d'une donnée neuve doit remplir cette donnée AVANT d'être appliquée, pas « au prochain passage ».
  Reste vrai après la correction : la règle enlève environ une annonce sur trois de « À la une » ; lire au journal
  « Vitrine : N annonces montrables » après le push et le lui dire ; s'il n'y en a pas assez, c'est à lui de choisir entre
  84,6 % (règle en place) et 74 % avec toutes les cartes (`LR_RADAR_ANCIENNETE=0` dans Render, puis refaire le test du site).
- **« Le 505 est coupé » (24 nov, 8 h 18, fiche d'une annonce du Radar, vue Pro)** : la tuile « Mise actuelle » a 3 lignes
  (titre, chiffre, « 7 mises · + 13 $ port ») dans un tiers de la hauteur de la photo ; le chiffre (`overflow:hidden` dans une
  colonne flex) était le seul à pouvoir rétrécir et se faisait couper le bas. Corrigé pour les DEUX fiches : publique
  (`.fen.fa.fa-pub.fb .fb-t` : rien ne rétrécit, tuile plus serrée, petite ligne 11,5 à 14 px) et admin / Platine au téléphone
  (même défaut, pas signalé : 4 à 15 px coupés ; les 3 chiffres prennent `calc(19.9vw - 51px)` quand une tuile a sa 3e ligne).
  Mesuré avec `/home/claude/vue/fiche505.py` sur 11 tailles (320 à 1440 px) : tout tient, 2 px de marge au moins.
- **État du push (24 nov, 9 h 01)** : Mathieu a poussé à 8 h 55 (commit c4b3b3f, en ligne à 8 h 56, aucun Traceback) : la
  vitrine complétée par le Radar, le « 505 », la rangée suivie jamais vide, les Filtres, le journal « Vitrine : N annonces
  montrables ». Rien n'attend sur son PC. Pas encore de balayage ni de Radar ouvert 4 minutes après : le compte de « À la
  une » n'est pas encore au journal (un rappel est programmé dans cette conversation pour le lire et le lui dire).
- **Radar Pro : deux rangées (24 nov, 9 h 02 ; Mathieu, en vue Pro après la correction : « Only 34 are showing in pro's
  view… » ; à la question posée, il choisit « Deux rangées »)**. « À la une » = la règle prouvée, INCHANGÉE (84,6 %).
  Nouveau, juste dessous : « Très recherchées » = toutes les autres annonces dont la carte est A- ou mieux que le chasseur
  voit (jamais une base, 30 $ et plus), la meilleure note d'abord, sans la preuve de revente (au test, A et A+ sans la
  règle : 24 % gardent leur valeur). `vitrine.py` : la vitrine GARDE maintenant ces annonces avec leurs signaux (avant :
  `None`, oubliées pour de bon) ; `liste()` = prouvées, `recherchees()` = les autres ; nouveau fichier `vitrine2.json` qui
  reprend les annonces de `vitrine_liq.json` (« À la une » ne se vide pas à la mise en ligne) ; les anciens refus sont rejugés
  au balayage suivant (la rangée se remplit en une heure environ) ; quand la vitrine est pleine (4 000), les « Très
  recherchées » partent avant les « À la une ». `lockerroom.py` : clé `recherchees` dans la réponse du Radar (200 tuiles au
  plus ; une carte déjà « À la une » n'y revient pas : ses autres annonces se rangent sous sa tuile), ajoutée aux aides
  (pastilles, forfait gratuit, provenance). App : rangée « Très recherchées » ; dans une même lettre, les « À la une »
  passent avant. Site et app : la preuve dit maintenant « À la une » en toutes lettres (`outils/site_iq.py`, fenêtre SlabIQ).
  Empreinte changée (vitrine.py) : test du site refait et écrit (mêmes chiffres). Tests : `test_vitrine.py`,
  `test_radar_suivi_plein.py`. À VÉRIFIER après le push : le compte au journal (« Vitrine : N annonces montrables · … ») et,
  avec lui, ce qu'il voit en vue Pro ; si la rangée est trop mêlée ou trop longue, `RADAR_RECHERCHEES_MAX` (200).
- **La liquidité compte mal les ventes (24 nov, 10 h 17 ; Mathieu, devant une Rantanen UD Canvas Young Guns PSA 10 de
  slabsharksinc partie à 63 $ C en encan : « j'espère qu'on l'avait captée »)**. Impossible de vérifier d'ici ce que son Radar
  montrait à ce moment-là. Ce que la règle aurait fait : PAS « À la une » : sous son titre exact la carte avait 2 ventes en 60
  jours chez nous (il en faut 8), et ces 2 lignes sont la MÊME vente (92,97 et 92,99 $ le 22 oct). Deux défauts trouvés
  (`outils/recherche/garde/cle_carte.py`) : (1) LA MÊME VENTE EST GARDÉE PLUSIEURS FOIS : la clé de `base_ventes.ventes` est
  (q, url) : une vente trouvée par 3 recherches = 3 lignes, au prix converti à quelques cents près ; l'index
  (`liquidite`, clé (cle, le, prix, h)) ne les confond pas. Estimé sur les ventes de 30 $ et plus des 90 derniers jours (même
  titre, à 1 jour près, prix à 1 % près) : 53 272 lignes sur 149 257 (36 %). L'export (titre, prix, le, q) n'a pas l'URL : pas
  de dédoublonnage exact possible dans le test. (2) LA MÊME CARTE A PLUSIEURS CLÉS : `liquidite.cle` = tous les mots du titre
  (« 2015 » et « 2015-16 », « Series 1 », l'ordre des mots) : la Rantanen = 59 lignes sous 21 clés. Effet sur les cartes
  « liquides » (8 ventes en 60 jours ET vendue il y a 2 mois) : en place 386 ; sans doublons 165 ; clé canonique (le décodeur,
  comme `outils/recherche/modele/cle2.py`) sans doublons 489. Donc aujourd'hui « 8 ventes » veut souvent dire 3 ou 4 vraies
  ventes, et de vraies cartes liquides sont refusées. À FAIRE (pas commencé, un vrai chantier : il touche la règle testée) :
  ajouter un identifiant de vente à l'export (`/admin/ventes_export.tsv.gz` : l'URL hachée), dédoublonner par cet identifiant
  dans l'index et dans le test, passer `liquidite.cle` à la clé canonique (nouvel index, relecture des archives), puis banc
  CHOIX / JUGE, test du site et bulletin. Les chiffres publiés (84,6 %) sont mesurés AVEC ces doublons : à refaire ensuite.
  Vraies ventes récentes de la Rantanen (PSA 10) : 80 $ (9 oct), 93 $ (22 oct), 70 $ (30 oct), 114 $ (16 nov).
- **Les vraies ventes : le chantier (24 nov, 10 h 23 ; Mathieu : « Oui on doit être parfait avant Apple »)**. FAIT dans le bac
  à sable (PAS livré tant que le test du site n'est pas refait avec des doublons exacts) :
  `liquidite.py` : `VERSION = 2`, nouvel index `liquidite2.sqlite` (clé (cle, idv) : une vente = le numéro de l'annonce
  vendue, `id_vente`), `cle_base` (la clé stricte sans le bruit d'écriture : saison, dièse, « Series 1 », « Upper Deck » /
  « UD », ponctuation), `LIQ_MIN = 5` (5 VRAIES ventes ; choisi au banc : 85,3 % / 89,7 %, 131 cartes différentes à la
  dernière fenêtre, contre 85,6 / 84,8 % et 83 cartes avant). La clé du décodeur (cle2) est REJETÉE (confond des cartes).
  `vitrine.py` : `_sv` (version des signaux) : les annonces en vitrine sont relues dans le nouvel index dès qu'il est prêt.
  `outils/tests_site.py` : une vente = une ligne (colonne « id » de l'export ; sans elle : doublons estimés et REFUS
  d'écrire le site), clé de carte = `liquidite.cle_base` (toutes les mesures : « la même carte » veut dire la même chose
  partout), `doublons` dans les résultats. Tests : `test_ventes_une_fois.py`, `test_vitrine.py`, `test_export_id.py`.
  LIVRÉ sur son PC et à pousser par lui : `server.py` (l'export a la 5e colonne « id », jamais le lien). ENSUITE : il
  télécharge « Toutes les ventes · Hockey » et le joint ; alors : `banc2.py <A> <trav> <export>` + `regles2.py` (revalider
  5 ventes avec les doublons exacts), `tests_site.py <export> --ecrire`, `bulletin_iq.py <export> --ecrire` (4 dates, 50
  min), suite de tests, livraison de TOUT (liquidite, vitrine, tests_site, site, tests, recherche). Après la mise en ligne :
  l'index se rebâtit seul en fond (quelques minutes) ; lire « Vitrine : N annonces montrables » au journal.
- **Les vraies ventes : RÉSULTATS (24 nov, midi ; export de 10 h 52 avec la colonne « id » : 1 778 722 lignes pour 1 264 949
  annonces vendues, soit 29 % de lignes en double)**. « La même vente » = la même annonce, à un jour et 5 % près
  (`liquidite.meme_vente`, la même fonction dans l'index du serveur et dans `tests_site.charger`). Banc (doublons exacts) :
  5 ventes = 87,5 % (choix) / 90,3 % (jugé), 116 cartes différentes à la dernière fenêtre (avant : 85,6 / 84,8 %, 83).
  Test officiel ÉCRIT sur le site (achats du 9 sept au 15 oct 2026, 620 380 ventes) : « À la une » 87,1 % (638 achats, IC
  84,6-89,7), se revend 98,7 %, seul 12,7 %. DEUX CHIFFRES BAISSENT (les doublons les gonflaient) : A et A+ contre E 4,3 fois
  (le site dit 4× ; avant 6×) et l'accord avec le marché 0,685 (68 % ; avant ≈ 75 %). B reste sous C. Le site dit : 87 %
  contre 13 %, 98 % contre 25 %, 4×, 68 %, 620 k+ ventes. `deals._vitrine` : le journal dit maintenant « Vitrine : N a la
  une · M tres recherchees · J jugees ». Vu au journal avant ce chantier (10 h 53) : 14 à la une, 231 annonces jugées depuis
  la remise à zéro de la vitrine : la rangée « Très recherchées » se remplit au rythme du chasseur, pas en une heure.
- **Les vraies ventes : LIVRÉ (24 nov, 13 h)**. Bulletin refait aux 5 dates sur les vraies ventes (29 sept, 13 oct, 27 oct,
  10 nov, 24 nov) : 88, 91, 92, 90, 87 % ; seul 15, 16, 13, 12, 13 % ; le site dit « 87 à 91 % », « 12 à 16 % », « 5 fois sur
  5 ». Suite de tests complète : passe. 17 fichiers sur son PC (md5 vérifiés) : `liquidite.py`, `vitrine.py`, `deals.py`,
  `outils/tests_site.py`, le site (`ui/site_slabiq.html`, `ui/site_accueil.html`, `ui/slabiq_tests.json`,
  `ui/slabiq_bulletin.json`), l'app, les tests, la recherche. APRÈS SON PUSH : (1) l'index `liquidite2.sqlite` se rebâtit
  seul en fond dès la 1re ouverture du Radar (une à trois minutes ; d'ici là les annonces en vitrine gardent leurs anciens
  signaux) ; (2) lire au journal « Vitrine : N a la une · M tres recherchees · J jugees » et le lui dire ; (3) vérifier
  qu'il n'y a pas de « Liquidite (index) : … » ni de Traceback. Liste « Amélioré cette semaine » du site : ligne ajoutée
  « Chaque vente comptée une seule fois » ; la ligne « 214 joueurs ajustés par le marché » n'est toujours pas vérifiée.
  PAS FAIT : la même carte écrite SANS son numéro (« C98 » sans dièse, ou pas de numéro du tout) garde une autre clé ; les
  annonces à plusieurs exemplaires vendus le même jour au même prix comptent pour une vente.
- **État (24 nov, 12 h 25)** : Mathieu a poussé à 12 h 16 (commit dbdd62b, en ligne à 12 h 18, aucun Traceback ni
  « Liquidite (index) » au journal). Le site en ligne dit : 87 % contre 13 %, 98 % contre 25 %, 4×, 68 %, « 87 à 91 % »,
  « 5 fois sur 5 » (vérifié). Journal à 12 h 23 : « Vitrine : 16 a la une · 1211 tres recherchees · 6606 jugees » (peut-être
  avant la fin de la reconstruction de `liquidite2.sqlite` : un rappel est programmé pour relire le compte). Rien n'attend
  sur son PC sauf ces notes. À PENSER (pas un défaut nouveau, mais à dire clairement un jour) : « À la une » montre un encan
  tant que sa mise COURANTE est sous la médiane ; le test, lui, juge les achats au prix FINAL sous la médiane. Un encan qui
  finit au-dessus sort de la rangée avant la fin, mais l'utilisateur Pro ne voit pas jusqu'où il peut miser (la licence
  interdit de montrer un prix tiré d'eBay) : le 87 % vaut pour celui qui achète pendant que la carte est encore affichée.
- **« 214 joueurs ajustés par le marché » RETIRÉE du site (24 nov, 12 h 27 ; Mathieu : « non je ne sais pas, donc si tu sais pas
  aussi, retire »)** : la ligne de la liste « Amélioré cette semaine » (`ui/site_slabiq.html`, écrite à la main) n'avait aucune
  source (ni test, ni notes). Règle rappelée : une ligne du site sans mesure derrière se retire.
- **Le nombre du Radar : UN seul partout (24 nov, 12 h 50 ; Mathieu : « pourquoi 99+ dans la page Radar et 11 dans la page
  d'accueil ? »)**. Deux causes dans `lockerroom.py` : (1) le compte de l'accueil (`_mes_deals_garde`) oubliait les deux rangées
  du haut (`a_la_une` depuis le 19 nov, `recherchees` depuis ce matin : MON oubli) ; (2) il était rangé sous une clé (compte +
  provenance + forfait) et relu par `acheteur_accueil` sous une autre (sans le forfait) : l'accueil retombait toujours sur la
  longueur de son carrousel (24 au plus). Corrigé : `Api._radar_tout(r)` (chaque annonce de chaque rangée une fois, les mêmes
  rangées que l'app : `_TOUT_PLATES`, `_TOUT_GROUPES`), compté dans `mes_deals` à CHAQUE Radar envoyé (`_radar_compter` :
  `tout_n`, `tout_le` = heure du serveur), relu par l'accueil sous la même clé (`_cle_tout`) : `nb_deals`, `nb_deals_le`.
  Dans l'app : `radarNb(n, le)` garde le plus récent des deux et écrit l'onglet du bas ; `nbRadarAccueil(a)` pour les tuiles ;
  le nombre s'écrit en entier (`nbTxt` : 214, plus « 99+ » ; « 999+ » au-delà). Étiquette de la tuile : toujours « N pour toi »
  (« à ton prix » aurait été faux pour tout le Radar). `changerVue` remet `S.nbRadar` à zéro. Test `tests/test_radar_meme_nombre.py`
  (dont : les rangées lues par l'app = celles comptées par le serveur). **Le « 35 » de 12 h 30** n'était pas un bogue de compte :
  c'était le DERNIER Radar gardé (serveur : 6 h ; téléphone : 36 h), montré pendant que le neuf se calculait (journal : « Pile
  lente : /api/mes_deals 8 s » à 12 h 30 min 59 s) ; il se remplace seul 20 s plus tard si on est en haut de la page.
- **Tri « Meilleur deal » avec « Encans » (24 nov ; Mathieu : « quand je clique sur Best deal, ça revient à Ending soon »)** :
  `appliquer` de `feuilleFiltresDeals` remplaçait EN SILENCE `rabais` par `fin` quand le type était `encan`. Maintenant : choisir
  « Encans » propose « Finit bientôt » sous ses yeux (la mise d'un encan monte) ; « Meilleur deal » rechoisi RESTE.
- **Feuille Filtres façon Réglages d'iOS (24 nov ; Mathieu : « que ça fitte sur une page ; fie-toi tout le temps à la méthode
  Apple ; la personne se retrouve sans s'en rendre compte »)**. Règle de design à garder pour TOUTES les feuilles de réglages :
  groupes arrondis (`.io-g`), une rangée de 44 px par choix (`.io-r`) : le nom à gauche, le choix en gris à droite + double
  chevron, et le menu NATIF du téléphone (un `<select>` invisible couvre la rangée : `.io-m`, aide `menu(id, nom, L, v)` +
  `lier`/`poser`) ; interrupteur 51 × 31 (`.io-sw`) ; « Réinitialiser » en haut à gauche, titre centré, le X ; « Appliquer »
  apparaît en bas au premier changement. « Expédiées de » : un menu à 3 choix ; « Cartes » : 3 pastilles sur la rangée (choix
  multiple) ; mes joueurs : une rangée qui défile de côté. Mesuré : 997 px → 591 px (665 avec « Appliquer ») pour une feuille de
  767 px (iPhone de 852 px) ; iPhone SE (667 px) : rangées de 40 px, 619 px, sans défiler. Scripts `vue/filtres.py`,
  `vue/filtres2.py`. Test `tests/test_filtres_ios.py`. Les règles `.fx-*` (pastilles) sont retirées. À FAIRE dans le même
  style : la feuille « Ton radar » de la vue Pro et les autres feuilles de réglages (pas encore converties).
- **Revue avant l'envoi à Apple (24 nov, 13 h 05 ; Mathieu : « qu'est-ce qui vaudrait la peine d'être repassé avant l'envoi à
  Apple ? je te laisse me dire où aller et on le fait »)**. Constat de départ (vérifié : `mobile/capacitor.config.json`,
  `server.url` = le site) : l'app iPhone est une coquille qui charge le site. Donc : ce qui compte AVANT de soumettre, c'est
  (1) ce qui est dans la coquille (textes des permissions, écran hors ligne, icône : déjà passés le 27-28 oct, relus, corrects)
  et (2) le chemin de la personne d'Apple pendant ses 10 minutes (connexion → Démo → accueil → Radar → fiche → Profil → GO PRO →
  supprimer le compte). Tout le reste (mise à jour automatique des données, nouvelles, SlabIQ, standardiser TOUTES les pages)
  est du côté du serveur : ça se livre n'importe quel jour APRÈS, sans nouvel examen. Ordre retenu : 1. l'écran de connexion
  (FAIT, ci-dessous) ; 2. les feuilles du chemin d'Apple au style iOS des Filtres (Profil, Pro, Mon compte, « Ton radar ») :
  À FAIRE ; 3. pendant l'examen, un seul push par jour, tard le soir (ajouté au calendrier de `mobile/APP_STORE.md`) ;
  4. après l'envoi : `g_c_auto` (26 nov), puis le reste des pages. Sécurité : le scan Aikido est corrigé (20 nov) ; il reste SES
  réglages Cloudflare et la 2FA (`g_cloudflare`, `g_comptes`). Aucune tâche ajoutée à la liste (elle est à sa limite : 25).
  **Écran de connexion** (`ui/connexion.html`, `server.py`) : lu les règles en vigueur le 24 nov (developer.apple.com :
  App Review Guidelines 3.1.1(a), 4.8 ; guide « Sign in with Apple »). Trois corrections : (a) DANS l'app iPhone, la ligne
  « Paiement par Stripe ou Apple » nommait Stripe : remplacée par « Aucun mot de passe gardé · données jamais vendues » (3.1.1(a) :
  hors des États-Unis, aucun bouton, lien ni appel à l'action vers un autre moyen de paiement ; une simple mention n'est pas
  traitée par la règle, mais elle n'apportait rien dans l'app) ; le site garde sa ligne ; (b) le bouton Apple suit le guide
  d'Apple pour un bouton sur mesure : pas plus petit que les autres, visible sans défiler (iPhone SE compris : tout tient en
  667 px), blanc sur fond sombre, logo et titre noirs, titre à 43 % de la hauteur (50 px → 21,5 px), police du système d'abord ;
  sur un appareil Apple, le logo est le glyphe du système (U+F8FF), vérifié par un dessin d'essai, sinon le tracé reste ;
  (c) la note « Sur l'iPhone, chez eBay… » restait en français dans la page anglaise (vieilles versions de l'app seulement) :
  traduite. Les trois boutons sont dans UNE pile (`.conn`), même hauteur, même police ; le « ou » est retiré. NON vérifié sur un
  vrai iPhone : le glyphe du logo Apple (mon navigateur d'essai n'a pas la police d'Apple) : Mathieu doit le regarder une fois
  (Safari → slabcoach.com/connexion). Le guide d'Apple dit de n'utiliser que le logo téléchargé d'Apple Design Resources : si
  Apple accroche là-dessus, y prendre le fichier SVG officiel. Test `tests/test_connexion_apple.py`. Script `vue/connexion.py`
  (aperçu local : `LOCKERROOM_MULTI=1` + des valeurs bidon pour GOOGLE_* et APPLE_* afin d'afficher les trois boutons).
- **La vérification par photo du chasseur ne tournait plus depuis le 20 nov au soir (trouvé le 24 nov, 13 h 30, en lisant le
  journal pour le suivi des rangées du Radar)**. Journal Render : « Compte manquant (dossier, fil deals) : refuse » puis
  « Deals (photo) : SansCompte('Aucun compte pour dossier') », 100 fois en 8 minutes (12 h 25 à 12 h 33), la première le
  21 nov à 00:06:57Z, soit la mise en ligne du garde-fou du 20 nov (`comptes.garde` : en ligne, sans compte = refusé). Cause :
  `vision.verifier_deal` lisait le compteur du SERVEUR par `_chemins()`, qui demande d'abord le dossier d'un COMPTE ; le
  chasseur tourne sans compte. `deals.photo_refusee` attrapait l'erreur et gardait le deal : depuis 4 jours, aucun deal très
  sous la médiane (`PHOTO_RATIO` 0,50) n'était vérifié par photo, et l'onglet Erreurs de l'admin se remplissait.
  Corrigé : `vision._chemin_serveur()` (le fichier du serveur ne passe plus par le dossier d'un compte ; les 5 lectures du
  compteur du serveur l'utilisent). Le garde-fou du 20 nov reste entier (`_chemins()` sans compte est toujours refusé).
  Dépense : inchangée dans ses plafonds existants (40 photos par jour `DEALS_PHOTO_JOUR`, 50 $ par mois
  `LR_VISION_PLAFOND_USD`) ; aucun plafond touché. Aucun autre « Compte manquant » dans le journal depuis le 21 nov.
  Test `tests/test_photo_chasseur.py`. LEÇON : chercher « Traceback » ne suffit pas pour lire le journal : `comptes.garde`
  écrit une pile SANS ce mot. Chercher aussi « Compte manquant » et les lignes « X : Erreur(...) ».
  **Suivi des deux rangées** (tâche planifiée de 13 h 05) : aucune nouvelle ligne « Vitrine : … » depuis 12 h 23
  (16 à la une · 1 211 très recherchées · 6 606 jugées) ; le serveur a redémarré à 13 h 04 (push).
- **Le chemin de la personne d'Apple, passé écran par écran (24 nov, 13 h 50 ; point 2 de la revue avant l'envoi)**. Script
  `vue/chemin.py` (iPhone simulé 393 × 852, agent de l'app, faux plugin d'achat ; serveur local `LOCKERROOM_MULTI=1` +
  `LOCKERROOM_DEMO_CODE`) : Démo → questions d'accueil (« Passer ») → accueil → Profil (`#reglages`) → Mon compte → Aide,
  déconnexion, suppression → Supprimer → GO PRO → Radar. Constat : ces écrans étaient déjà en listes ; pas de refonte.
  Quatre corrections : (1) **« Noter SlabCoach sur l'App Store » menait à une page qui n'existe pas** (l'app n'est pas publiée :
  `apps.apple.com/ca/app/id6827726629` répond par une erreur) : un lien mort pendant l'examen. La rangée ne s'affiche que si
  Apple renvoie la fiche de l'app : `avis_app.en_ligne()` (le lookup iTunes, relu aux 6 h ; `lire_lookup` rend aussi `existe`),
  passé à l'app par `forfait().app_store`. Elle apparaîtra seule après la publication. (2) **La feuille d'achat de l'iPhone
  tient sur un écran** (832 px → 710 px pour 767) : nom, durée, prix, « S'abonner », « Restaurer », renouvellement, Conditions et
  Confidentialité sans défiler (styles `#feuille:has(#fp-apple) …`). (3) **« Aide, déconnexion, suppression »** en liste groupée
  d'iOS : trois groupes (l'aide ; se déconnecter ; supprimer en rouge), bloc marqué `.r-aide`, séparateurs `.r-sep` (invisibles
  hors de la feuille). (4) « Supprimer mon compte » : le lien des abonnements Apple en couleur d'accent, le champ respire.
  Vu et laissé tel quel : le Profil (déjà des rangées avec chevrons), la fenêtre « Ton radar » (rangées, deux boutons), les
  questions d'accueil. Test : `tests/test_avis_app.py` (publiée ou non, Apple muet). Les captures : `vue/chemin_apres_*.png`.
- **Vitesse du Radar : mesuré dans le journal, trois correctifs, des temps par étape (24 nov, 15 h ; tâche `g_c_vitesse`
  devancée parce que la personne d'Apple ouvrira le Radar)**. Faits (journal Render, « Lent : POST /api/mes_deals ») : 20,4 s,
  21,2 s, 30,4 s, 29,0 s (juste après le push de 14 h 48), 12,5 s, 8 à 9 s ; ce n'est PAS seulement après un redémarrage. Dix
  piles de Radars lents (« Pile lente : /api/mes_deals ») : 3 dans `_radar_admin_vendu → vendues.memes_cache →
  vendues.archives` (ADMIN seulement, plafonné à 6 s ; la requête `titre LIKE '%nom%'` balaie 1,78 million de ventes : à
  refaire avec un index, pas fait) ; 3 dans `reglages_lire` ; 2 dans le score (`indice_joueurs.lire → getmtime`,
  `demande_legale.lire → exists` : un appel au disque PAR CARTE) ; 2 en attente des recherches eBay (limite 15 s,
  `LR_RADAR_DELAI_S`) ; 1 dans `_radar_garder`. Mesuré dans le bac : le score lui-même est rapide (0,5 à 0,9 ms par annonce).
  Corrigé : (1) `reglages_lire` gardé 2 s par base (`Api._REGL`, `REGL_S`), vidé par `reglages_sauver` et `logo_sauver`
  (`_reglages_oublier`) ; rend une copie ; (2) `indice_joueurs.lire` : la date du fichier au plus aux 2 s (`_ecrire` se voit
  tout de suite) ; (3) `demande_legale.lire` : la vérification d'existence passe APRÈS le raccourci de 2 s. Ajouté : la ligne
  « Radar (temps) : 19.3 s = préparation 0.4 · recherches 9.1 · scores 2.3 · … | 12 recherches, 0 trop longues ; les plus
  lentes : … | N annonces gardées » écrite quand un Radar prend 4 s et plus (`LR_RADAR_TEMPS_S`). Test
  `tests/test_vitesse_radar.py`. À FAIRE après le push : lire ces lignes, puis décider avec des chiffres : (a) un premier Radar
  « rapide » pour un compte sans Radar gardé (les deux rangées de la vitrine tout de suite, le reste 20 s après : le compte
  démo d'Apple est dans ce cas, et un Radar gardé de plus de 6 h aussi) ; (b) l'index pour `vendues.archives`.
  À savoir : Mathieu en vue Pro simulée n'a JAMAIS le Radar gardé (calcul complet à chaque ouverture) : ses temps sont le pire cas.
- **AUDIT AVANT LE LANCEMENT (24 nov, 15 h ; Mathieu : « repasse chaque fonction et calcul ; un audit intense de l'app et du site
  avant le release officiel »)**. Le rapport vivant : `docs/AUDIT_LANCEMENT.md` (chaque trouvaille : corrigé / à décider /
  sans risque). Cinq passes : 1 calculs d'argent (EN COURS), 2 SlabIQ-Radar-chiffres, 3 chaque fonction du serveur (FAIT),
  4 l'app écran par écran, 5 le site. Fait ce jour : `outils/audit_api.py` (321 fonctions, 4 083 appels, compte gratuit et
  sans session, arguments tordus ; `--test` = les règles qui ne doivent jamais casser ; `tests/test_audit_api.py` le lance à
  chaque suite) : 0 fonction d'admin ouverte, 0 sans session, 0 champ réservé. Corrigé : mauvais nombre d'arguments → 400 et
  plus rien dans Admin › Erreurs (`server.dispatcher`, `inspect.signature(m).bind`) ; `lockerroom.MessageClient` (les
  messages faits pour l'utilisateur arrivent tels quels) ; `couts_depuis_achats` sans eBay. Calculs : la taxe d'achat suit la
  PROVINCE (`deals.TAXES_PROVINCE`, `taxe_province`, `_prov` dans `taxe_de` ; réglage `province` ; menu dans « J'achète
  depuis » avec `ioMenu`/`ioLier`, les aides de menu iOS maintenant partagées) ; 0,30 $ par commande de 10 $ et moins
  (`calcul.profit_vente`). Tests `tests/test_taxe_province.py`. RESTE À FAIRE : passe 1 (bilan, breaks, gradation, taux de
  change, valeur d'inventaire : recalcul indépendant sur un compte semé), passes 2, 4 et 5.

## En attente
- **Méga test 3 ans (bâti le 22 nov, priorité 1)** : `mega_test.py` (serveur) part seul après le push (boucle de l'heure + reprise
  au démarrage ; `LR_MEGA_AUTO=0` pour l'empêcher). 1) Sonde : 5 crédits, les 5 cartes les plus vendues, fenêtre −1 095 à −730 jours ;
  rien de plus vieux que 2 ans → statut `essai_rate`, on s'arrête. 2) Collecte : le plan = les recherches `q` de base_ventes (carte
  exacte, `cartes_match.requete_ebay`), 30 $+, 3 ventes+ en un an, sans les recherches larges ; pages de 50, jusqu'à 1 095 jours,
  fenêtre qui s'arrête à la plus vieille vente connue (+2 j) si 10 ventes connues ; 30 pages max/carte ; arrêt si page répétée.
  Crédits : plafond 8 000 (admin), jamais plus que `LR_HISTORIQUE_MOIS` − `LR_MEGA_RESERVE` (1 500) ; à sec → `attente_mois`,
  reprend seul. Les ventes vont dans base_ventes (donc dans l'export). Admin → SlabIQ et données → « Méga test 3 ans ».
  3) La mesure : télécharger « Toutes les ventes (hockey) », puis `python3 outils/mega_test.py ventes_hockey.tsv.gz` (le test du site
  rejoué tous les 91 jours, coupes en jours : lettres avant fin−455 j, achats jusqu'à fin−90 j ; `tests_site.mesures` → `gains` :
  Radar Pro vs hasard, revente de la même carte à 90/180/365 j, frais 13,25 % + 0,40 $). Verdict « prouvé » à un horizon : à chaque
  date (3 au moins, 30 achats+), gain net médian > 0 ET rendement du panier > 0 ET plus de gagnants que le hasard. Résultat dans
  `outils/mega_test_resultats.json`, jamais sur le site sans l'accord de Mathieu. Tests : `tests/test_mega_test.py`.
  À vérifier par Mathieu : `LR_HISTORIQUE_MOIS` (95 par défaut = rien ne bouge). Leçon du 21 nov : toujours la même carte exacte,
  un pari par creux, frais compris.
- **Apple (URGENCE no 1 depuis le 23 nov au soir : rien n'est soumis, lancement le 1er décembre)** : calendrier en tête de
  `mobile/APP_STORE.md` (mardi 24 : accord « Applications payantes », abonnement, build Codemagic ; mercredi 25 : TestFlight,
  6 captures, fiche, soumettre en publication manuelle ; Action de grâce américaine le jeudi 26). Plan B à faire décider : lancer
  sur le web le 1er décembre si Apple n'a pas approuvé. Il met lui-même le code démo dans la note. Pas de « Bêta » visible.
  Après l'approbation : retirer le code démo (conseil dans `ceo.py`).
- **Deux réponses attendues de Mathieu (plan des 6 mois)** : son budget de données par mois et son temps par semaine (questions
  ouvertes sur le Whiteboard ; tâche `p6_budget`).
- **Baseball** : test SlabIQ à refaire dès que Mathieu exporte des ventes fraîches (Entraîner SlabIQ → ↓ Ventes Baseball).
- **Courriels de licence (7, dont Fanatics)** : attendent le connecteur Gmail et le choix de l'adresse d'envoi.
- **Cloudflare** : activer la 2FA (créer un mot de passe via « mot de passe oublié » car il se connecte avec Google),
  activer HSTS (Edge Certificates), ajouter DMARC p=none. Ne PAS activer Bot Fight Mode (bloque Stripe, Apple, eBay).
- **Aikido** (23 nov, capture de Mathieu : 1 critique, 2 hauts, 4 moyens, 3 bas) : le tableau datait d'avant le 20 nov au soir.
  DÉJÀ corrigés et en ligne : pickle dans `outils/banc_valeur.py` et `outils/radar_iq.py` ; « document write » de
  `site_slabiq.html` (DOMParser) ; HSTS (vérifié en ligne le 23 nov : `max-age=63072000; includeSubDomains` sur www.slabcoach.com).
  → Mathieu : RELANCER LE SCAN. À ignorer avec raison : liste IP GitHub (réservé à GitHub Enterprise), CSP (scripts par
  empreintes, object-src none, form-action self ; restent style-src unsafe-inline et img-src https:, nécessaires), SSRF (faux
  positif : `reseau_sur`, `tests/test_aikido_ssrf.py`), lightgbm.
  Les 22-23 nov, 34 scripts de `outils/recherche/` avaient RAMENÉ pickle : retiré le 23 nov (`cache_recherche.py` : .json.gz et
  .csv.gz, relus identiques). Le DERNIER pickle (`demande_legale.py`, le modèle sklearn de la demande des joueurs sans ventes) est
  parti le 23 nov en deux temps, pour ne jamais laisser ces joueurs sans modèle : (1) 15 h 13 : chaque passe horaire écrit aussi
  `demande_legale_arbres.json` et compare notre prédicteur (`ArbresJson`) à sklearn ; vu dans les journaux Render à 15 h 19 :
  « arbres JSON {'ok': True, 'type': 'GradientBoostingRegressor', 'arbres': 300, 'ko': 253, 'n': 920, 'ecart': 2.44e-15} » ;
  (2) `_arbres()` lit le JSON ; `labo()` ne garde le modèle d'arbres que si son JSON est écrit et vérifié (sinon la meilleure
  droite). PLUS AUCUN pickle dans le dépôt : `tests/test_sans_pickle.py` (aucune exception) et `tests/test_arbres_json.py`.
  L'ancien `/data/demande_legale_arbres.pkl` reste sur le disque, ignoré (pas de suppression sans permission).
  Render : Mathieu a confirmé l'espace « LockerRoom » pour LIRE les journaux (service `lockerroom`, srv-dbeacqfb9u1s73912rag) ;
  la ligne à chercher : « Demande legale : … ; arbres JSON … » (une passe peu après chaque démarrage, puis chaque heure).
- Prix annuel Stripe à confirmer. Réponse d'eBay (prix vendus montrés au public) toujours attendue.

- Inventaire = des CARTES seulement (20 nov 2026, Mathieu : « un cadre signe, c'est pas une carte ; pas de tables de cuisine ni de chaudrons ») : rien n'entre tout seul s'il n'est pas une carte a l'unite (cartes_match.est_carte_seule). Objets signes, cadres, photos, chandails, rondelles, fournitures, boites scellees, places de break : jamais importes automatiquement.

- Nouveautés (MAJ_APP dans source/src_app.html) : a chaque grosse mise a jour, ajouter une entree (n plus haut, date, 3-4 points en mots simples, ce qui change pour la personne). Demande de Mathieu, 20 nov 2026.

- Ergonomie (Mathieu, 20 nov 2026) : l humain est paresseux ; s il ne trouve pas l info en quelques secondes, il part. Chaque page, fenetre et option : l essentiel visible tout de suite, pas de grosses tuiles vides, pas de barre de defilement, entete compacte (une ligne a l ordi). Modele : Apple.

- To-do (Mathieu, 21 nov 2026 : « les priorites et choses a faire devraient toujours etre dans la to-do de la page admin ») : toute nouvelle priorite, decision a prendre ou chose a faire (pour Mathieu OU pour Claude, prefixe « Claude : ») va dans la to-do de l admin : un nouveau semis dans ceo.py (SEMIS["<nom>"], projet « lancement » ou autre, 7e element = echeance). Un document (docs/...) peut la resumer, jamais la remplacer.

- Pousser (Mathieu, 21 nov 2026 : « pousse toujours ») : apres chaque livraison (tests passes, md5 verifies sur le PC), Claude fait lui-meme Commit + Push dans GitHub Desktop sur le PC de Mathieu (commande de l ordinateur, acces a GitHub Desktop), sans redemander. Toujours par GitHub Desktop : jamais de git depuis la VM. Si GitHub Desktop n est pas joignable : le dire et laisser Mathieu pousser.

- Analyse d'etat (22 nov 2026, tests a l'aveugle Demidov, Hughes, Michkov) : `mesures.eclats` (points blancs sur une arete
  foncee, carton arrache a un coin, arete recalee, filtres holo et motif imprime), `mesures.trouver_carte_serree` (carte qui
  remplit la photo), `examen.clarifier` (FSRCNN x4, `modeles/`, OpenCV 4.10). Les eclats ne sont jamais montres tels quels :
  ce sont des candidats revus par le modele sur leur gros plan (`vision._candidats_verif`). Le compteur est trop sensible sur
  une texture fine : ne jamais afficher son nombre brut.

- **Recherche du 22 nov (soir)** : `docs/RECHERCHE_MODELE_22NOV.md`, scripts dans `outils/recherche/`. Méga test sur 1,15 M
  de ventes : toujours PAS PROUVÉ (perte nette médiane 11 à 28 %). Constats : les frais (13 %) mangent tout ; acheter le
  creux va dans le mauvais sens (dérive après performance, p 0,001 à 0,012) ; un pic de nouvelle tient (+8 %) ; « À vendre »
  tient sur la carte exacte (59-73 % vs 40-45 %) ; recrue de l'année : −37 % en 6 mois (une saison). Biais de survie dans
  l'historique du méga test. Proposition : « SlabIQ Timing » (attends / achète maintenant / vends), à tester avant d'en
  parler. Rien de ça n'est dans l'app ni sur le site.
- **Modele Timing (22 nov, soir)** : `outils/recherche/modele/` + fin de `docs/RECHERCHE_MODELE_22NOV.md`. Regle de mesure : le prix d'entree = mediane des 14 j APRES le signal (jamais le prix du signal, bruite). Avec ca le signal « vends a +20 % » tombe a 52 % (illusion) : a re-tester sur la liste A vendre avant le lancement. Ce qui tient : ATTENDS (carte jeune + cartes du joueur en baisse : -9 % a 60 j). Aucun achat ne bat les frais. Rien dans l'app. Grande recherche (`cherche.py`, 726 k regles, choisies sur le passe, jugees une fois apres) : aucun achat ne survit ; ATTENDS/VENDS TOT qui tient aux 3 horizons = carte de moins de 10 mois + ventes qui explosent (-11 a -17 %). Toujours juger hors echantillon.
- **« Que veux-tu faire ? » : le guide d'une page (23 nov, Mathieu : « le plus simple et efficace pour aider les nouveaux utilisateurs a comprendre tout ce que l'app fait » ; pas de chat IA)** : `guideApp(auto)` / `GUIDE_APP()` dans src_app.html : une fenetre (popOuvrir), 7 lignes = un besoin + le nom de la page (Radar, SlabIQ, Inventaire, Vendre, Tendances, Breaks, Alertes), un toucher y mene ; la 1re ligne suit son but (`reglages.objectif`). Montree UNE fois au nouveau compte, apres ses 3 questions (`guideAppAuto`, reglage `guide_app` + localStorage `sc_guide_app`, jamais par-dessus une autre fenetre). Toujours a un toucher : `[data-guide]` = le « ? » en haut a gauche au cell (`.haut-aide`, l'ancienne case vide) et dans la barre de cote a l'ordi (`.nav-aide`), plus Profil › Le tour de l'app. L'ancien tour en 8 ecrans (`TUTO`, `tutoriel`) est retire. 35 mots (regle : 40 au plus). « Mise a jour » : `MAJ_APP` n 242. Test : tests/test_guide_app.py. Idee gardee pour apres le lancement : un champ « ecris ce que tu veux » (mots-cles, puis IA qui choisit seulement parmi ces 7 pages).
- **« Au plus haut » revient, comme un fait (23 nov, Mathieu : « on a enleve "at their highest" ?! »)** : `marche_joueurs.liste_haut` (le pendant de `liste_bas` : au plus haut depuis 30 jours et plus, +10 % et plus vs sa normale) -> `cats["haut"]` dans `tendances_iq` quand `VENTE_PROUVEE` est False (bon joueur actif, A ou B). A l'ecran : il prend la case de « A vendre » (`pan('haut', ..., 'vendre haut')`), phrase « Un fait, pas une promesse », pastille verte, « Tu en as N » ; aucune barre, aucune preuve, aucune notification, aucune pastille « Vends ». Au cell, 4 choix sur une rangee : « Plus bas | Plus haut | Joueurs | Cartes ». Tests : test_marche_joueurs.py, test_tendances_marche.py.
- **Nouvelle WOW : contour egal (23 nov, Mathieu : « normal, le mauve plus epais a gauche ? »)** : la barre d'accent a gauche (`inset 3px`) suivait les coins ronds ; `.nl-wow` a maintenant un contour fin partout.
- **Voir l'app pour vrai (a faire avant de livrer un ecran)** : serveur local (commande ci-dessus ; il s'arrete seul des qu'un fichier .py change : le relancer), puis Playwright avec `executable_path="/usr/bin/google-chrome"` (cell 390×844, ordi 1465×694). En local on est admin ; `changerVue('gratuit')` montre l'app d'un nouveau. `API` est un Proxy : pour de fausses donnees, intercepter la reponse (`page.route("**/api/tendances_iq", ...)`), pas remplacer la methode.
- **Radar Pro plus strict + comparatif « seul ou avec SlabCoach » sur le site (23 nov, Mathieu : « analyser toutes les avenues », puis « B : 78 % »)** : `liquidite.py` : `LIQ_MIN = 8` (avant 5) et `RABAIS_MAX = 0.0` (avant +10 %) : 8 ventes de la meme carte en 60 jours, jamais au-dessus de sa mediane recente. Test officiel refait : 77,7 % gardent leur valeur (avant 63,0 %), 90,1 % se revendent (avant 81,4 %), 24,8 % rentables apres frais (avant 20,2 %), 475 achats (avant 1 046) ; mieux aux 5 dates du bulletin. Le gain de « 8 ventes » vient de la liquidite ; celui de « <= mediane » du prix paye (le marche de la carte ne tient pas mieux). Moins d'annonces passent : si le Radar Pro est trop vide, `RABAIS_MAX = 0.10` puis refaire tests_site + bulletin. Recherche : `outils/recherche/avenues/` (LISEZMOI.txt). A+ sous A dans les reventes par lettre = la mesure (A+ : 1 130 $ en mediane, peu de copies), pas la lettre ; le graphique des reventes par lettre est retire de la page SlabIQ (Mathieu : « enleve, ca va porter a confusion » ; la mesure reste dans slabiq_tests.json). **Site** : `outils/site_iq.bloc_vs(R, page)` ecrit le comparatif entre `<!--vs-->` et `<!--/vs-->` (accueil : section #slabiq ; page SlabIQ : #tests, a la place des 3 tuiles) : 3 gros chiffres (garde sa valeur, se revend, A contre E), 2 barres chacun (Radar Pro / seul). « Seul » = tous les achats de 30 $ et plus de la meme periode (le « hasard » du test). Styles `.cmp*` dans `ui/site_base.html` (les `.vs*` de la page SlabIQ sont un autre bloc) ; les barres grandissent une fois (script de la base). Arrondis : `iq_publie.pro` et `iq_publie.revendue` (Radar Pro vers le bas, seul au plus proche). `tests/test_site_a_jour.py` exige que le bloc du site soit exactement celui du test. Voir une page sans serveur : rendre `server._page_vitrine` en fichier puis `google-chrome --headless=new --screenshot` (Chrome est dans le bac a sable).
- **Signal v1.2, la boucle complete (23 nov)** : `outils/recherche/modele/boucle.py` et `profil.py`. Gros match + deja chaud (5 pts+ aux 5 matchs d'avant) ou chapeau = ACHETE fort : +13 a +17 % a 30 j, tient 4 mois ; jeune joueur deja chaud : +28 % a 30 j, +36 % a 60 j, 8 sur 10 (12-14 joueurs, une saison : a confirmer ; ★★ dans l'admin). Gros match ISOLE = `FENETRE` (monte 2 semaines, retombe a zero en 30-60 j : fenetre de vente, pas un achat ; note sur `y14`, jours 2 a 14). Sortir quand le joueur refroidit ne sert a rien (14 regles testees) : garder 60-90 j. Depuis aout 2026 le marche reagit en un jour : tout le gain est dans le prix d'avant. En recherche, la saison recrue = la plus vieille annee des cartes recrues (pas le mode).
- **Tendances a l'ordi + WOW (23 nov)** : sans « A vendre », le tiers droit restait vide -> `.tiq-av.tiq-c3` (une liste : 3 colonnes egales Au plus bas | Joueurs | Cartes, `.tiq-col{display:contents}`) ou `.tiq-c2` (aucune liste) ; 10 rangees rendues par bloc, 5 visibles par defaut (cell, 2 listes), 8 a 700 px de haut, 10 a 840 px. **Nouvelles WOW** : `nouvelles.wow_de / marquer_wow` (gros joueur = joueur cle, vedette, Indice 60+/70+ ou 400+/600+ points en carriere ; echange FERME, Temple, honneur, trophee, exploit ; une seule par joueur et type ; epinglee 48 h en tete du fil) ; a l'ecran `nlSur`, `nlWow`, classe `.nl-wow` (or). **Bandeau du Radar** : `Api.wow_actuel()` (echange d'un gros joueur vers/depuis TOR/MTL, 4 jours ; puis autres WOW) -> `wowRadar(z)` insere UN bandeau sous `.md-barre` ; un toucher lance la recherche du Radar sur le joueur ; ✕ = ne revient pas (localStorage sc_wow_vus). Rien n'est reclasse. Test : tests/test_wow.py.
- **« A vendre » retire (23 nov, Mathieu : « oui, enleve si ce n'est plus bon »)** : `lockerroom.VENTE_PROUVEE = False` (comme ACHAT_PROUVE) : plus de pastille « Vends » dans l'inventaire, plus de notification « Temps de vendre » (l'interrupteur des reglages est cache : `alarmes_lire().vente_prouvee`), plus de liste « A vendre » dans Tendances ni de signal « vendre » dans la fiche du joueur. Raison : 59-73 % contre le prix du signal, 51-52 % contre le prix reel des 14 jours suivants. Le mecanisme et ses tests restent (VENTE_PROUVEE = True le rallume). « Garde-la » / « Marche bas » (marche_cles) avait le meme defaut : `verifier` jugeait « remonte » contre l'indice du jour du signal (choisi parce qu'il etait bas : retour a la moyenne garanti). Corrige le 23 nov : choisi sur l'indice du jour, JUGE contre l'indice des 14 jours qui suivent (`points_passes` renvoie aussi `ex`) ; VERSION 3 force le recalcul ; si aucun seuil ne bat le hasard au prix reel, la pastille s'eteint seule (actif = False). Replique sur les donnees de recherche : 35-37 % de remontees contre 37 % pour le hasard. REGLE GENERALE : ne jamais juger un signal contre le prix qui l'a declenche.
- **Signal par joueur EN DIRECT, admin seulement (23 nov, Mathieu : « go »)** : `signal_joueurs.py` + Admin → Mesures → « Signal par joueur » (`feuilleSignalJoueurs`, API `signal_joueurs_admin`). Passe de l'heure dans server.py : lit les soirs manquants (1 appel `/v1/score/JOUR` + 1 `/v1/gamecenter/ID/boxscore` par match termine ; 40 appels au plus par passe ; 45 jours de rattrapage ; historique amorce par le cache du test SlabIQ, sinon `game-log` de 5 joueurs par passe). Cas = `annee_recrue` (Calder) -> recrue / jeune / veteran. Regles v1.1 : gros match, tour du chapeau, jeune en feu = ACHETE (fort si deja chaud : 5 pts+ aux 5 matchs d'avant, ou chapeau) ; jeune en panne = ATTENDS ; recrue en panne = VENDS ; echange vers TOR/MTL = ACHETE fort, en partir = VENDS ; les regles retirees par la recherche restent OBSERVE (notees, jamais conseillees). Journal `signal_journal.json` : une ligne par signal, jamais retouchee ; « direct » = ecrite dans les 36 h du match, sinon « rattrapage ». Note une fois par jour (`noter`) : meme carte (cle canonique du decodeur), 7 j avant contre jours 8 a 60 ; finale au jour 61. Aucun prix dans le declencheur. `LR_SIGNAL_JOUEURS=0` coupe tout. Rien n'est montre aux clients. Test : tests/test_signal_joueurs.py.
- **Echange capte vite (23 nov)** : Larkin echange a Montreal un dimanche soir ; les alignements n'etaient relus qu'aux 20 h. `indice_joueurs.rosters_vite` : une nouvelle d'echange FERME (ECHANGE_FERME sans ECHANGE_RUMEUR) qui nomme un de nos joueurs (nom de famille seul accepte, 6 lettres+) force la relecture des alignements de la saison (32 appels ; au plus aux 75 min et 10 par jour). La saison d'avant se relit aux 7 jours. Le matin du 23, Larkin n'etait sur AUCUN alignement (retire de DET, pas encore a MTL) : `echange_par_nouvelles` note donc l'echange depuis les manchettes (source « nouvelles ») si : mots fermes, UNE seule equipe d'arrivee dans le titre (`equipes_du_titre`), et deux sources d'accord OU une source + joueur absent de l'alignement de son club. L'alignement confirme ensuite (« nouvelles+vu », la date de la manchette reste) ou efface (encore dans son club 3 j apres ; nulle part apres 10 j). Test : tests/test_echange_vite.py.
- **Signal par joueur v1 (22 nov, fin de soiree)** : decide avec Mathieu : la promesse = « acheter et vendre au bon moment », pas le profit de revente. `outils/recherche/modele/` (LISEZMOI.txt dedans). Cle canonique `cle2.py` (decodeur de l'app) = 2 fois plus de cas. Les techniques de bourse (EMA, SMA, RSI, croisements) ne donnent rien a l'achat. Ce qui bouge un joueur = ses matchs, au jour pres (meme carte avant/apres) : gros match +4,5 % le lendemain et +5,9 % a 2 mois, tour du chapeau +20 %, jeune en panne -7 %, recrue en panne -21 %. Signal rejoue : ACHETE +6,2 % et 6,1 sur 10 (cartes fortes SlabIQ +8,4 %) ; signal fort appris hors echantillon : +15,8 % et 7,6 sur 10 (72 cas). Declencheur = donnees publiques LNH + Wikipedia, aucun prix eBay. Pas dans l'app : prochaine etape = suivi en direct en admin.
- **Surtaxe du Canada sur les cartes des Etats-Unis (24 nov, Mathieu : « ce sont les tarifs, on doit en tenir compte. Renseigne-toi »)** : verifie aux sources (Tarif des douanes 2026 ch. 49 : 4911.91.00.30 = cartes a collectionner ; Finances Canada, liste du 8 sept. 2026 : 4911.91.00 = 50 % ; ASFC Avis des douanes 26-23 : achats personnels, sans minimum, sur le PRIX pas le port, TPS sur prix + port + surtaxe). Sa commande du 8 nov colle au cent (53,09 = 50 % de 106,17 ; 8,89 = 5 % du tout). C'est une surtaxe CANADIENNE (reponse aux tarifs americains). `deals.taxe_de(x, pays, total, valeur)` : la fraction depend du prix -> calculee pour `total` s'il est donne (le « Total », `_paye`), sinon au plus haut prix payable de `valeur` (mise max d'un encan : `_total_max`), sinon au total de l'annonce. `SURTAXE_US` (LR_SURTAXE_US, 50), `TPS_IMPORT` (5), `taxe_import(prov)` (TVH en ON/NS/NB/NL/PE), `_taux_import(x)` (taux lu d'une annonce relue, garde dans `import_taux` par `achat()`), `_budget()`. Tous les `prix_max(V, taxe=taxe_de(X))` passent `valeur=V`. `veille_ebay.calibrer_surtaxe` : la mediane de (frais d'importation / prix) sur 15 annonces americaines relues en 14 jours remplace le 50 % (si Ottawa change le taux). `IMPORT_DEFAUT` (49,7 %) ne sert plus que sans prix ni valeur, ou hors Etats-Unis pas relue. Non mesure : TVQ non percue par eBay (une commande) ; seuil de 40 $ ; vendeur qui expedie lui-meme. Appel au TCCE AP-2025-018 (cartes a echanger hors surtaxe ?) : pas de decision le 24 nov. Test : `tests/test_surtaxe_us.py`.
- **Watchlist : « Miser » et « Miser en lot » pour tous (24 nov, capture de Mathieu en vue Pro : « No auction to bid on right now »)** : depuis le 16 nov un compte sans l'outil de prix n'a plus de mise max, et `watchlist.preparer` sautait tout encan sans mise max : les deux boutons etaient morts pour Gratuit et Pro (chemin d'Apple). Maintenant `preparer` garde l'encan (`mise_max` None, `trop_bas` False), `watchlist.liste` garde la mise ECRITE par l'utilisateur (`mise_perso`) meme sans l'outil de prix (jamais la valeur ni la mise conseillee), l'ecran propose le minimum d'eBay, la case en lot attend le montant, Gixen ignore les encans sans mise. `argentDev` : « $28 » / « US $62 » en anglais. Test : `tests/test_miser_sans_prix.py` ; apercu : `vue/miser.py` (routes `watch_liste` / `watch_preparer` simulees). Lecon : quand un champ devient reserve (16 nov), chercher tout ce qui en DEPEND (ici un `continue` sur `mise_max is None`).
- **Vitesse du Radar, premieres lignes « Radar (temps) » en production (24 nov, 16 h 13, 2 min apres un push)** : admin 20,1 s = recherches 7,5 · ventes (admin) 7,0 · pour moi et verification 3,5 · scores 1,5 ; Pro 6,8 s. DEUX calculs identiques en meme temps (accueil + Radar). A faire : (1) un seul calcul a la fois par cle (le 2e attend), (2) « ventes (admin) » hors du calcul (en fond, garde), (3) voir pourquoi « petits tous » prend 5 a 6 s. Relire des lignes prises loin d'un push avant de trancher.
- **Le Profil tient dans l'ecran (24 nov, Mathieu : « je ne devrais pas pouvoir bouger l'ecran »)** : `tenirProfil()` (appele par `pastillerReglages`, a 0, 700 et 2500 ms, et au `resize`) pose `--pk` (0 a 1) sur `<html>` : le plus petit serrage qui fait tenir la page (recherche par moities sur `scrollHeight - innerHeight`) ; rien si tout tient, rien si ca ne tient pas meme serre (iPhone SE). Les regles CSS `calc(... * var(--pk, 0))` ne visent que `.ecran.reglages`. **L'iPhone de Mathieu fait 430 x 932 points** (captures de 1188 px de large pour 66 points par rangee), pas 393 x 852. Pour mesurer comme sur l'iPhone : Playwright + CDP `Emulation.setSafeAreaInsetsOverride` (haut 59, bas 34) : `vue/profil.py plus,i16,i14,mini,se pro en apres`. Sans ces marges, une page qui deborde sur le telephone semble tenir.
- **Breaks : cotes deduites des tirages (24 nov, Splendor : crochet vert puis « chances pas encore connues »)** : `catalogue._estimer_boite_numerotee` (fin de `taux_par_boite`) : si AUCUNE cote n'est publiee, que le format de boite est connu et que 90 % des sous-ensembles ont un tirage, cote = cartes de la boite x exemplaires du sous-ensemble / tous les exemplaires (`_exemplaires`). Sans tirage : aucune cote, mais compte dans le total au tirage median. Ne touche que Splendor sur 26 produits. `catalogue.liste()` renvoie `sans_cotes` : la tuile montre « Cotes a venir » au lieu du crochet. Test : `tests/test_boite_numerotee.py`.
- **« Ton radar » comme Reglages d'iOS + bouton SlabIQ (24 nov, Mathieu : « c'est laid, ca brise l'experience Apple » ; « le bouton SlabIQ ne fonctionne pas »)** : `configurerRadar` garde son fond (`.tuto-fond`) mais la liste (RECAP) et chaque sous-fenetre portent `rq-ios` et les pieces du kit iOS (`.io-tete`, `.io-g`, `.io-r`, `IO_FL` chevron simple, `IO_OK` crochet, `.io-x`, `.io-t` titre de groupe, `.io-fin` bouton de droite). Liste : Afficher | Joueurs et equipes, Cartes, Budget (menu natif `ioMenu('rq-bud')`, garde par `sauverProfil`) | Alertes : Prix cibles, 2 interrupteurs (`rq-a1`, `rq-a2`) | Mes vendeurs eBay. « OK » en haut a droite (`#rq-ok`) ; toucher le fond ferme ; on va au Radar seulement si un reglage a change ailleurs. Sous-fenetres : `T_[i]` donne le titre court, l'ancien `<h3>` question est retire, « Annuler » = `#rq-ann`. Plus de `tuto-bas`, plus de crochets verts (16 nov) : le choix ecrit a droite dit l'etat. Les boutons de l'en-tete du Radar (`#d-iqp`, `#d-x-iq`, `#d-aide`) sont branches juste avant `await chargerDeals()` : avant, seulement a la fin de `chargerDeals`, apres le `return` du Radar public. Lecon : un `return` anticipe pour les comptes sans comps saute tout ce qui est branche plus bas ; chercher les autres. Tests : `tests/test_radar_ios.py` ; apercus : `vue/monradar.py`, `vue/monradar2.py`.
- **Inventaire : « A liquider » sous 20 $, « A ajuster » a 20 $ et plus (24 nov, Mathieu)** : `lockerroom.popularite` rend `liquider` / `liquider_ids` (froides de moins de `LIQUIDER_PRIX` = 20 $) et `ajuster` / `ajuster_ids` (froides de 20 $ et plus) ; une populaire n'est jamais froide. « Froide » = sa regle du 23 nov (60 j+ sans suivi et peu vue, ou 90 j+). Ecran : `S.invAjuster` + `majTuileAjuster` (union avec les cartes au-dessus du marche SEULEMENT si `prixOutil()`). **`prixOutil()` = comps() et (admin ou forfait.comps)** : garde-fou dans `repere()` et `estimerManquantes()` ; un compte Pro ne voit plus aucun jugement de prix tire des ventes (avant : par `c.valeur`).
- **Balayage automatique des ecrans (24 nov)** : `outils/audit_ecrans.py <vue> <langue> [largeur hauteur] [routes]` (Playwright + Chrome + serveur local 8431). La vue (pro, gratuit) est celle du SERVEUR (`API.admin_vue`, comme Mathieu) : attendre que `S.forfait.vue` soit arrivee avant de mesurer (sinon tout tourne en Admin sans le dire) ; ne jamais lancer deux scripts qui changent la vue en meme temps (une seule cle « local »). Il mesure : erreurs JS, appels refuses, page qui glisse (marges iPhone par CDP), largeur, francais reste en anglais, et les boutons MORTS (un bouton sans `onclick`, sans `href`, hors formulaire, est touche ; aucune mutation, navigation ni appel = mort). Limite : serveur local presque vide (pas d'eBay) ; les bogues du 24 nov venaient d'ecrans pleins. A faire : un compte de test rempli.
- **Breaks : la carte d'equipe nationale suit le joueur (24 nov, Mathieu : « "other division" lol ? »)** : `calcul.equipes_ligue(cartes, sport)` ({joueur: code de la ligue}, d'apres ses cartes a un joueur et une equipe), `equipes_carte` (remplace « Team X » / « All Star » par l'equipe du joueur ; les anciennes equipes restent), `divisions_carte`. Utilises par `prix_places` et `prix_catalogue` (modes divisions ET equipes) et par `Api.frappe_ajouter` (`_place_de_equipe(..., ligue)`). `_RE_NATIONALE` couvre aussi « All Star ». Noms de divisions en anglais : `i18n/en_09.json` (toujours inclus dans le dictionnaire).
- **Fiche d'une annonce sans l'outil de prix : « Vendues sur eBay » (24 nov, idee de Mathieu)** : `#fe-vendus` dans `feuilleEbay` (a la place de la tuile « Ton prix ») ouvre `feuilleVendusEbay(titre, mettre)` : eBay montre ses vendues, la personne tape le dernier vendu, +15 % (NEGO), un toucher met le prix. Rien n'est recopie d'eBay.
- **Idee de slogan refusee telle quelle (24 nov)** : Mathieu propose « NHL most advanced cards system analyser » pour le site. Reponse : pas de superlatif impossible a mesurer (sa regle : le site n'annonce jamais plus que ce qui est mesure), et « hockey » plutot que « NHL » (marque de la ligue). Propose : une phrase appuyee sur les 213 174 ventes testees (deja sur la page SlabIQ). En attente de son choix.
- **Radar : un seul calcul a la fois par compte (24 nov)** : l'accueil et le Radar demandaient chacun `mes_deals` a la meme seconde (20 s deux fois). `Api.mes_deals` = verrou par (base, cle du Radar) dans `_RADAR_UN` : le 2e appel attend le 1er (`RADAR_ATTENTE_S` = 45 s) et recoit une copie ; si le 1er echoue ou traine, il calcule lui-meme (`_mes_deals1` = l'ancien corps). `tests/test_radar_un_calcul.py`. Reste a faire pour la vitesse : sortir « ventes (admin) » du calcul (7 s sur 20, admin seulement) et regarder la recherche « petits tous » (5 a 6 s).
- **Menu de gauche a l'ordi plus aere (24 nov, Mathieu : « ca fait trop colle »)** : `body .onglets{gap:12px}` (6 avant) a 900 px et plus ; 8 px (2 avant) sur un ecran de moins de 780 px de haut.
- **Audit avant le lancement : les cinq passes sont faites (24 nov)** : rapport et decisions en attente dans `docs/AUDIT_LANCEMENT.md` (« Bilan de l'audit »). Outils qui restent : `outils/audit_api.py`, `outils/audit_calculs.py` (139 verifications refaites a la main : ventes, bilan, deals, taxes, breaks, comptoir, gradation), `outils/audit_site.py` (994 verifications sur 10 pages), `outils/audit_ecrans.py` (Chrome + serveur local, pas dans la suite). Tests : `test_audit_api`, `test_audit_calculs`, `test_audit_coherence` (lettres SlabIQ, constantes des deals, limites du gratuit, prix, chiffres du site = tests consignes), `test_fiche_ferme_au_retour`.
- **La fiche d'une annonce se ferme au changement d'ecran (24 nov)** : `hashchange` → `fermerAnnonce()` (a cote de la touche Echap). Avant, « Retour » du navigateur changeait l'ecran derriere la fiche. Rien n'ouvre la fiche en changeant le hash du meme geste (le toucher fait `preventDefault`) : a garder ainsi, sinon elle se refermerait aussitot.
- **Compte de test local rempli pour voir des ecrans PLEINS** : `/tmp/srv_m/lockerroom.db` (8 annonces, 5 en stock, 4 vendues, 4 encans dans `watchlist`). A refaire si `/tmp` est vide : inserer dans `cartes` (statut « Listée », « En stock », « Vendue ») et `watchlist` (encan = 1, `fin` en ISO UTC).
- **Prix : 8,99 $ / mois, annuel −20 % = 7,19 $ / mois (24 nov au soir, Mathieu)** : UNE source pour ce qui est ANNONCE : `forfaits.PRIX_PRO`, `RABAIS_ANNUEL`, `PRIX_PRO_ANNUEL`, `ECONOMIE_ANNUEL` ; le site, `ui/conditions.html`, la description dans `server.py` et `ceo.py` suivent (texte en dur, verrouille par `tests/test_audit_coherence.py`). Le prix FACTURE vit dans Stripe (`STRIPE_PRIX_PRO`, `STRIPE_PRIX_PRO_ANNUEL` dans Render : je n'y touche pas) et chez Apple (App Store Connect). Au 24 nov, Stripe (vrai mode) n'a qu'un prix : price_1UUwYW… = 7,99 $ CA / mois, produit prod_VVyVMUZHtt83lA, aucun abonne. L'annuel se montre (site `.si-annuel`, app `f.prix_annuel`) des que `STRIPE_PRIX_PRO_ANNUEL` existe. iPhone : un seul produit Apple (mensuel) ; l'annuel Apple reste a decider. Connecteur Stripe : lecture OK ; ecrire seulement avec son accord explicite.
- **Petits iPhone (375 x 667) : tout tient (24 nov)** : `tenirProfil` plie `PLIER_PROFIL` (Nouveautes, Donnees, Aide, Boutique, dans cet ordre) derriere `#gg-plus` (« Plus », icone `trois`) seulement si, serre au maximum (`--pk` = 1), le Profil depasse encore et que l'ecran fait moins de 900 px de large ; la feuille « Plus » clone les lignes et un toucher clique la vraie. CSS `@media (max-width:699px) and (max-height:700px)` pour le dessin de Vendre et l'etat vide des Notifications. Mesure : `/home/claude/vue/tailles.py`.
- **Fiche d'une carte au telephone (24 nov)** : `#feuille` est une colonne flexible a hauteur limitee et `.fcx` est en `display:contents` : tout enfant a hauteur fixe sans `min-height` peut s'ECRASER quand le contenu depasse (« mini barre Save » du 19 nov, « List on eBay » du 24 nov). Tout nouveau bouton pose la : `flex:none; min-height`.
- **Cartes couchees debout dans les slabs (24 nov)** : `photoCadree(..., {debout:true})` tourne l'image entiere (`toutTourner`) quand la photo est deja cadree serre sur un contour couche, ou sans contour si W/H est entre 1,36 et 1,46. Essais : `/home/claude/vue/tourner.py`.
- **Stripe, vrai mode : deux prix crees le 24 nov a 19 h 27, avec le « oui » de Mathieu** (connecteur Stripe, sur le produit prod_VVyVMUZHtt83lA) : mensuel 8,99 $ CA = `price_1UfU3mCHwdi9E0tAtmQKpaJ5` ; annuel 7,19 $ CA par mois (engagement 12 mois) = `price_1UfU3qCHwdi9E0tAOhybz3uD`. L'ancien 7,99 $ (price_1UUwYW…) reste actif tant que Render pointe dessus. A Mathieu : coller ces deux identifiants dans Render (`STRIPE_PRIX_PRO`, `STRIPE_PRIX_PRO_ANNUEL`), mettre 8,99 $ dans App Store Connect, et faire la photo en direct de sa piece d'identite dans Stripe (exigence en retard). `tax_behavior` laisse « unspecified », comme l'ancien prix (le paiement n'utilise pas les taxes automatiques).
- **Phrase du site, choisie par Mathieu le 24 nov (« OUI GO »)** : sous le titre de l'accueil, `<p class="punch">` = « Ne mise plus à l'aveugle. » / "Never bid blind again." puis « SlabIQ a testé 213 174 ventes de hockey pour noter chaque carte de A+ à E. » avec le lien `/slabiq#tests`. Leviers retenus : la peur de perdre, puis le chiffre exact. Il avait refuse trois phrases descriptives (« ca manque de punch ») et son idee de depart (« NHL most advanced… ») : pas de superlatif sans mesure, « hockey » plutot que « NHL ». Style `.punch` dans `ui/site_base.html`. Le nombre suit le test : `outils/site_iq.py` le reecrit, `tests/test_audit_coherence.py` (4 d) le verifie. Voir le site en local : `LOCKERROOM_MULTI=1 LOCKERROOM_DONNEES=/tmp/srv_multi LOCKERROOM_PORT=8432 python3 server.py`, puis `/` (script `/home/claude/vue/heros.py`).
- **Stripe : `STRIPE_WEBHOOK_SECRET` de Render etait (tres probablement) celui du mode TEST (trouve le 24 nov au soir)** : capture de Mathieu (Stripe › erreurs : « No such subscription sub_1UU5qB… a similar object exists in test mode, but a live mode key was used », 9 h 22). Le seul appel `GET subscriptions/…` est dans `paiements.traiter`, APRES la verification de la signature ; le journal de Render montre `POST /stripe/webhook 200` (14 octets = « compte inconnu ») a 14:22:43 UTC : un avis du mode test (son abonnement d'essai a 1 $ qui se renouvelle) a donc passe la signature. Consequence : les avis du VRAI mode (endpoint we_1UUwqW…, actif, bons evenements) seraient refuses (400) : un client paierait sans devenir Pro. A Mathieu : Stripe vrai mode › Developers › Webhooks › Signing secret → Render. Jamais dans le chat. Preuve attendue : son vrai paiement de bout en bout. Garde ajoutee : `paiements.recevoir` ignore un avis dont `livemode` n'est pas le mode de la cle (« autre mode : ignoré », et une ligne au journal) ; `tests/test_paiements.py`. Stripe lui a aussi montre l'assistant « How do you want to accept subscriptions? » : reponse = Prebuilt checkout (notre code cree des sessions Checkout hebergees).
- **Vrai paiement de Mathieu, 24 nov 20 h 30 : il marche (8,99 $, compte passe Pro, deux avis `{"recu": "ok"}`), mais le retour de Stripe allait sur lockerroom-6efg.onrender.com** (ou le client n'est pas connecte : il voyait le site). Cause : `paiements.adresse_publique` prenait `RENDER_EXTERNAL_URL` (pas de `LOCKERROOM_URL` dans Render). Corrige : l'adresse ou le client EST (`(www.)?slabcoach.com`, comme `server._base_publique`), Render en dernier recours ; `tests/test_paiements.py`. Stripe, fait par Claude a sa demande (« prends le controle et gere Stripe ») : prix par defaut 8,99 $, image du produit = `https://www.slabcoach.com/icone-512.png`, description sans « real sold comps » ; essai du webhook par un abonnement d'essai sans carte, annule aussitot (client « Essai du webhook (Claude) - a supprimer », cus_VgsRO43P7LyjPi, a effacer par lui : le connecteur n'a pas d'operation de suppression). Piece d'identite : verifiee. Reste : archiver price_1UUwYW… (7,99 $) quand il le dit ; rembourser et annuler son abonnement d'essai (sub_1UfV2A…) seulement s'il le demande avec le montant ; numero d'entreprise (samedi) ; virements en mode manuel ; nom sur le releve « : SLABCOACH.COM ». Lecon : `{"recu": "ok"}` = 14 octets, « compte inconnu » = 26 : l'avis du mode test du matin avait donc ete APPLIQUE a un compte (un compte d'essai garde peut-etre un Pro venu du mode test).
- **Notifications iPhone jamais recues (24 nov au soir, Mathieu)** : en production son iPhone s'enregistre bien (`POST /api/push_enregistrer` 200, app LockerRoomiOS/1.1, 4 fois le 24 nov) et le journal n'a AUCUNE ligne « APNs » en 3 jours (un refus d'Apple en ecrirait une ; un succes non) : soit `APNS_KEY_ID` / `APNS_TEAM_ID` / `APNS_KEY` manquent dans Render (`apns.actif()` faux : `_push` rend 0 sans rien dire), soit aucune alerte ne s'est declenchee (3 par jour au plus, rien de 22 h a 8 h). Ajoute : `Api.push_essai()` + lien « Envoyer une notification d'essai » (Notifications › Reglages, app iPhone seulement) qui dit la cause (serveur / appareil / Apple ; le detail pour le vrai admin) ; `apns.DERNIER` garde la derniere reponse d'Apple ; `tests/test_push_essai.py`. `APNS_SANDBOX` doit rester vide pour TestFlight et l'App Store. Gixen = un fichier CSV partage depuis la Watchlist (pas une API).
- **Soiree du 24 nov, trois ecrans refaits sur ses captures (292 tests)** : (1) **Accueil** : `remplirAccTel` calcule la place de la barre du bas d'apres sa mise en page (`innerHeight - bottom - offsetHeight`), plus d'apres sa position lue a l'ecran + le defilement (trou en bas pendant le rebond d'iOS ou une animation) ; remesure a 400, 1200 et 2600 ms ; `tests/test_accueil_sans_trou.py`. (2) **Bilan refait** (« elle semble vieille ; elle doit tenir sur une page ») : classe `bil2`, titre et mois sur une rangee (mois court au telephone), `.b2-heros` = le profit net en grand + tendance + 3 reperes (`.b2-3` : ventes, cartes, marge), « ou va ton argent » en lignes serrees (libelles courts « Frais eBay », « Autres »), UNE action pleine (`.b2-go`) et deux liens (`.b2-liens` : depense, CSV) ; paliers de hauteur 880 et 700 px ; 0 depassement a 430 x 932, 393 x 852, 375 x 667. (3) **Grille de centrage** (`.vd.cg`) : la grille prend la hauteur qui reste (`--cgh` = 100dvh - marges - 352 px), plus de defilement ni de glissement de cote, « Enregistrer » en bas, les explications (`.cg-expl`) seulement avec « Comment ? » (`cg-aide-on`) ; `tests/test_bilan_grille_un_ecran.py`. Apercus : `/home/claude/vue/bilan.py`, `grille.py`, `acc_trou.py`. Le « Server error » de sa capture de 20 h 57 = le redemarrage du deploiement (aucune erreur au journal).
- **Envoi automatique des petites ventes eBay (nuit du 24 au 25 nov, pendant que Mathieu dort ; il avait dit : « sous 30 $ c'est toujours 3 $ de ship ; ca devrait etre automatique »)** : eBay ne donne jamais ce que l'envoi a coute au vendeur ; la synchro laisse `port_paye` a NULL et le port paye par l'acheteur comptait comme du profit (son Bilan de novembre : 245 $ de port percus dans les 609 $ de profit). Reglage PAR COMPTE, ETEINT PAR DEFAUT : `reglages.port_auto` = {"seuil", "montant"} ; `Api.port_auto_regler(seuil, montant)` l'enregistre et remplit les ventes passees ; `_port_auto_appliquer` (appele aussi a la fin de la synchro des ventes) ne touche que `statut='Vendue' AND canal='eBay' AND port_paye IS NULL AND prix_vendu < seuil AND consignataire_id IS NULL` et baisse le profit du meme montant. Un montant entre a la main, meme 0, n'est jamais ecrase. Ecran : dans la fiche d'une vente, sous l'avis « ce montant compte comme du profit », le lien « Toujours le meme envoi ? » ouvre `feuillePortAuto` (30 $ et 3 $ proposes). `tests/test_port_auto.py`. RIEN ne change pour lui tant qu'il n'a pas touche « Appliquer ». A decider par lui : les ventes de 30 $ et plus (compter le port de l'acheteur comme cout, ou lire le cout de l'etiquette dans eBay : a verifier, demande une permission eBay de plus).
- **Balayage apres la soiree (25 nov, 22 h)** : Pro en anglais a 430 x 932 et Gratuit en francais a 375 x 667 : 0 erreur JavaScript, 0 appel refuse, 0 bouton mort, aucune fenetre restee ouverte. Restent a defiler : les listes (Watchlist, Inventaire, Breaks, Ventes, Calendrier, Guide) et, sur le petit iPhone seulement, Idees (184) et le Comptoir (255).
- **PAS ENCORE POUSSE au 24 nov 22 h 30 (son PC etait verrouille)** : le Bilan refait, la grille de centrage sur un ecran, l'envoi automatique. Tout est dans son dossier GitHub ; 293 tests passent.

- **Baseball, test du 25 nov (export du 23 nov, rien d'écrit sur le site ; `outils/tests_site_bb.py`, 34 s)** : 138 510 lignes,
  68 916 ventes utiles (43 318 doublons, 21 268 sous 3 $), 168 joueurs (hockey : 990). 93 % des ventes datent d'oct.-nov. 2026
  (nov. seul : 78 %) : pas de profondeur. rho 0,20 (hockey 0,929), accord 0,752, inversions A+/A, B+/B, B-/C+ ; Radar Pro 21 achats
  seulement (90,5 %) ; fenêtre de revente de 6 jours (reventes 1 à 3 % par lettre = non mesurable) ; simulation 12 semaines
  négative avec et sans (-3,5 % contre -6,3 %). 16 corrections, toutes des espoirs montés à A+ (effet de mode sur 6 semaines).
  Verdict dit à Mathieu : PAS publiable ; il manque de l'historique (2023-2026) et des joueurs (~500 + vintage), pas du volume
  récent. Parts de marché : aucune donnée trouvée pour le Canada (son 50 % hockey / 25 % baseball n'est pas vérifié) ; aux É.-U.
  le baseball est 1er en cartes gradées 2025 (3,6 M sur 10,0 M), le basketball pèse plus en dollars sur eBay.
- **Baseball, décision du 25 nov (Mathieu)** : le hockey d'abord (lancement lundi 30 nov), le baseball en « release officiel » à
  l'ouverture de la saison MLB 2027 (calendrier : 24-25 mars 2027 ; lock-out attendu le 1er déc., en 2022 l'ouverture avait
  glissé au 7 avril). Il veut payer 3 ans d'historique, « féroce », viser le marché américain, des heures d'itération comme au
  hockey ; tout ce que le hockey offre (sortes de cartes par décennie, parallèles, gros joueurs par décennie, junk wax, gradable).
  Demandé à Mathieu : (1) son budget de données par mois, (2) le « go » pour bâtir la moisson d'historique baseball (comme le
  méga test 3 ans) APRÈS le lancement, (3) un export Ventes Baseball par semaine, (4) 5 à 10 testeurs américains en février.
  Dit franchement : source = eBay via SoldComps seulement (pas Goldin / Fanatics / PSA sans accord écrit) donc pas « les mêmes
  données que Card Ladder » ; le vintage haut de gamme se vend surtout en maisons d'encan. Rien de baseball dans l'app avant lundi.
- **Sources de checklists baseball, tour du 25 nov (Mathieu : « regarde partout, la base va être énorme »)** :
  - **TheCardAPI Catalog** (notre 2e source de ventes) : 16,7 M cartes, 346 000 ensembles, 16 sports ; checklists, drapeaux
    recrue/auto/relique, tirages, parallèles liés au produit parent (`/api/v1/catalog`, `/catalog/sets`, `/catalog/releases/{id}/checklists`).
    Forfaits : Free 0 $ (5 000 ventes/j, 30 j), Starter 9 $, Builder 49 $ (+29 $ catalogue, 500 fiches/j, plafond 250 000),
    Pro 199 $ (catalogue inclus, 2 000 fiches/j, plafond 1 M ; ventes 200 000/j, 180 j d'historique). Pas d'export en bloc.
  - **ALERTE conditions TheCardAPI (mises à jour le 15 nov 2026)** : forfait GRATUIT = « No persistent local storage », « Non-commercial
    use only ». Or `thecardapi.py` archive la moisson dans base_ventes sur le forfait gratuit. Payant : stockage permis
    (Starter 500 000 ventes, Builder 5 M, Pro 25 M), effacement sous 30 j si l'abonnement s'arrête ; entraîner un modèle avec
    leurs données = entente écrite à part ; œuvres dérivées (analyses, indices) à nous. Dit à Mathieu ; il décide (forfait payant
    ou arrêt de la moisson). Ne pas toucher Render.
  - **CardSight AI** : identification par photo (joueur, produit, numéro, confiance) + parallèles candidats classés (17 000 motifs),
    baseball depuis 1933, catalogue 17 M ; gratuit 750 appels/mois, 14,95 $ pour 5 000, 199,95 $ pour 100 000. Conditions non lues.
    Candidat pour le « dernier recours visuel » à la place de l'API eBay. À tester contre notre vision.py sur de vraies photos.
  - **Fichiers par produit** : Beckett (tableur par page, import existant), Topps (topps.com/pages/checklists, « Download checklist » ;
    conditions réputées interdire la collecte automatique : téléchargement à la main seulement), GTS (gts.py lit déjà le hockey ;
    catégorie baseball à ajouter, page non ouverte d'ici). **Écartés** : TCDB (pas d'API officielle, seulement des aspirateurs tiers),
    Checklist Insider (refuse notre serveur), Baseballcardpedia (licence inconnue), SportsCardsPro (CSV payant, à effacer à la fin).
  - Les 3 ans de ventes ne viendront PAS de TheCardAPI (180 j max) : SoldComps, comme le méga test hockey.
- **25 nov, matin (captures de Mathieu sur iPhone) : quatre changements, livrés ensemble (p86)** :
  - **SlabIQ, Renewed numérotée** (« Renewed Exclusives est une carte B » ; Makar Renewed Exclusives /100 notée C) : `bareme_iq.renewed()` :
    une YG Renewed NUMÉROTÉE suit la règle des numérotées (/100 → B, High Gloss /10 → A-), raison `yg_renewed_num` ; la Renewed de base
    reste D. Nos ventes (sans les gradées) : base 2,86 $ en médiane (6 820), Exclusives /100 51,57 $ (299), High Gloss /10 212 $ (52).
    `score_slab` (YG 2024-25 d'un vétéran sans le mot « Renewed ») passe par la même fonction (base : E, inchangé). L'empreinte a
    changé → `tests_site.py export_2411 --ecrire` + `bulletin_iq.py --ecrire` refaits (chaine4.sh) : accord 0,685 → 0,684, Radar Pro
    inchangé (87 %, 638 achats), le site dit « 25 nov. ». Décision « YG Renewed à D ou à B ? » (ceo `d_ygr`) : toujours ouverte pour la BASE.
  - **Joueur blessé / absent** (« Bedard est blessé, il devrait avoir le badge » puis « pourquoi on l'a pas capté ? On doit TOUS les
    capter ») : `indice_joueurs.suivre_blessures` (état `d["blessures"]`, durée lue dans la manchette, retour, nom de famille seul +
    équipe) et `absents()` (les sommaires de matchs de `signal_joueurs`, 45 jours : un patineur régulier encore dans l'alignement qui
    rate ses 2 derniers matchs). Pastilles `blesse` / `absent`, en PREMIER dans la liste ; `mauvaise` ne s'ajoute plus par-dessus.
    Gardiens : manchettes seulement. `pourquoi()` renvoie `blessure` et `absent`. Test : `tests/test_blessures.py`.
    Dit à Mathieu : sans manchette on ne distingue pas blessure / suspension / laissé de côté ; 2 à 4 jours de délai ; un flux officiel
    payant (Sportradar, SportsDataIO) donnerait tout le jour même (prix non vérifié) ; ESPN exclu par sa règle.
  - **Pastilles = « Bad news » + notification à la iOS** (09 h 49 : « Bad news c'est mieux, et quand tu cliques sur la pastille t'as
    l'explication ; inspire-toi d'Apple iOS pour le pop-up de la notif ») : sur la tuile, `blesse` et `absent` s'affichent « Mauvaise
    nouvelle / Bad news ». TOUTES les pastilles d'une annonce se touchent (`data-np`, plus `data-cu` / `data-se` déjà là) →
    `notifPastille()` : verre dépoli, icône à gauche, titre gras, joueur en gris à droite, texte, lien « Lire la nouvelle » ; descend du
    haut, ne bloque rien (toucher ailleurs, glisser vers le haut, 8 s). Textes : `NP_TXT()` ; faits du joueur : `npDetail()` via
    `API.tendance_joueur` (gardé 10 min). L'ancienne feuille `.cs-f` (Clé, Culte, chance de séries) est remplacée. Aperçu : `vue/badge.py`.
  - **Photos du Radar** (« les photos loadent pas assez vite », tuiles McDavid et Frondell vides en 5G faible) : `photosVite()` (les photos
    de l'écran en `eager` + priorité haute, les autres ~1600 px avant d'arriver, par IntersectionObserver ; un MutationObserver les
    trouve), une photo en échec est redemandée UNE fois (`?r=1`, cachée pendant l'attente) avant d'être enlevée, `preconnect` vers
    i.ebayimg.com. Mêmes adresses et tailles. Non mesuré sur son réseau.
  - Leçon : dans cette VM, un travail lancé en fond et les serveurs locaux tombent entre deux tours ; ne pas dormir en avant-plan
    (Mathieu interrompt) : travailler, puis relire `/tmp/chaine4_etat.log`.
- **Miser en lot : essai du lien avec le montant (25 nov, 16 h ; Mathieu : « si tu ouvres le lien, le prix est déjà rentré, tu as
  juste à faire bid »)** : état avant = 4 gestes par encan (ouvrir, Enchérir, coller, confirmer). Trois voies dites à Mathieu : l'API
  Offer d'eBay (`ebay_ecriture.miser`, diffusion limitée, demande par l'eBay Partner Network : pas déposée), le lien pré-rempli,
  Gixen pour tous (non recommandé : mot de passe d'un tiers). Vérifié dans le navigateur de son PC, NON connecté à eBay :
  `/itm/ID?bolp=1&maxbid=N` renvoie à la connexion avec `ru=…/itm/ID?cta=placebid` (+ `maxbid=N`) ; `/bfl/placebid/ID?maxbid=N&currencyId=CAD`
  renvoie à la connexion en gardant `maxbid` dans l'adresse de retour ; l'ancien `offer.ebay.com … MakeBid` est mort depuis 2021.
  PAS vérifié : que le montant arrive inscrit une fois connecté (il faut son compte ; jamais de mot de passe). Rappel du 31 oct :
  `/bfl/placebid` dans le navigateur de l'app avait planté après la connexion. LIVRÉ (p87) : pour l'ADMIN seulement, sous le bouton
  de mise, trois essais (A app eBay, B annonce dans le navigateur de l'app, C page de mise) : `lienMisePre`, `ouvrirMisePre`,
  `.mi-essai` ; le montant reste copié ; rien ne change pour les clients. Test : `tests/test_mise_preremplie.py`.
  À faire après sa réponse (A, B, C ou aucun) : brancher le gagnant pour tous, ou retirer l'essai.
- **Vendeurs : les aubaines (25 nov, 16 h 46 ; Mathieu, Sergachev SP Authentic Limited Auto Material /100 vendue 32 $ + 12,75 $ le
  24 oct : « on aurait dû la capter » ; « les vendeurs pour lesquels les ventes bien en dessous des last sold sortent le plus
  souvent » ; « Minting, est-ce qu'on les regarde ? »)** : dit à Mathieu : (1) notre fichier de ventes (SoldComps / TheCardAPI) n'a PAS
  le vendeur ; seuls les encans finis suivis par le chasseur l'ont (`encans_archive.json`, 45 jours, sur le serveur : pas lisible
  d'ici) ; (2) le rapport existe depuis le 12 nov : Admin → Outils du Radar → « Vendeurs : les aubaines » (`feuilleVendeursPerf`,
  `Api.vendeurs_rapport`, `chances.perf_vendeurs`) ; AJOUTÉ : par vendeur, le nombre et la part d'encans finis à 70 % ou moins de la
  valeur, port compris (`aubaines`, `sous_70`) et à moitié prix (`moitie`, `sous_50`) ; le rapport est maintenant CLASSÉ par cette
  part (l'ordre du chasseur ne change pas). Test : `tests/test_vendeurs_perf.py`. (3) La Sergachev : dans nos ventes (item
  198720521671), 6 ventes de la même carte : 127, 53, 86, 30,51, 32, 107 $ → médiane 69,45 $ ; `deals.prix_max` = 35,11 $ port
  compris : 32 + 12,75 = 44,75 $ n'était PAS un deal selon sa règle des 30 % ; à 32 $ sans port (ramassage) oui, de justesse. Et le
  24 oct le chasseur ne cherchait que les recrues des joueurs les plus demandés (vendeurs suivis : 29 oct). (4) « Minting » : aucun
  vendeur de ce nom dans `VENDEURS_DEFAUT` ; demandé son pseudo eBay exact. À FAIRE après le push : lire le rapport avec lui.
- **Mintink suivi + le rapport des vendeurs dit vrai (25 nov, 16 h 54 ; Mathieu, photo « Mintink Trading Cards (13997) » ; « les plus
  gros vendeurs au Canada par volume ? » ; « être sûr de scanner tout eBay » ; « propose-moi une manière d'améliorer la méthode avec
  les crédits qu'on a »)** : (1) `mintink` (pseudo lu sur ebay.ca/str/mintink : lien `_ssn=mintink` ; 58 000 ventes, encans) ajouté à
  `deals.VENDEURS_DEFAUT` (groupe hockey, pas prioritaire), `VENDEURS_V = 4` (ajouté aux listes déjà réglées). (2) ERREUR DE MA PART
  corrigée : j'avais écrit que le rapport « Vendeurs : les aubaines » couvre « tous les vendeurs vus, suivis ou non ». FAUX :
  `chances.archiver` ne garde que les encans des vendeurs SUIVIS (`_noter_suivi`) et, pour les autres vendeurs, seulement leurs encans
  retenus comme DEALS : leur part d'aubaines est gonflée. Le rapport les montre maintenant à part (« Pas suivis : … Part gonflée, pas
  comparable »). Le balayage de la catégorie (`balayer`) n'archive rien. (3) Dit à Mathieu, franchement : on ne scanne PAS tout eBay.
  Couvert : les vendeurs suivis (tous leurs encans) ; la catégorie hockey : encans de 15 $ et plus des 24 prochaines heures (2 000),
  les 1 000 qui finissent le plus tôt à tout prix, les raretés jusqu'à 72 h, les nouvelles annonces à prix fixe. Trous : fiche sans
  « Ice Hockey », carte sous 15 $ loin de la fin, carte sans ventes de la même carte (pas de valeur = pas de deal), plafonds (eBay
  5 000 appels / jour pour toute l'app ; ventes ciblées : 40 / jour + 250 pour les prioritaires). Aucun classement public des vendeurs
  eBay par volume. (4) PROPOSÉ (rien de bâti, attend son choix) : A. chaque nuit, « aubaines manquées » : depuis nos ventes du jour,
  chaque encan fini à 70 % ou moins de la médiane de la même carte : montré avant la fin ou non, et pourquoi (jamais vu / vu sans
  valeur / vu trop tard / trop cher avec le port) : 0 crédit ; B. UNE seule file de crédits, classée par dollars attendus par crédit
  (écart valeur approx. − prix, taux d'aubaines mesuré du vendeur, heures restantes) : plus de crédits = plus bas dans la même file ;
  C. archiver chaque encan du balayage qui a une valeur (tous les vendeurs) → vrai taux par vendeur et volume par vendeur → les N
  meilleurs suivis automatiquement (N suit les crédits) ; à valider avec la règle « contenu eBay 24 h » ; D. balayage aux heures où
  les encans finissent (soir, dimanche). Recommandé : A d'abord (admin seulement, sans risque pour le lancement), le reste après lundi.
- **Les aubaines manquées : bâti (25 nov, 17 h 02 ; Mathieu : « la meilleure chose pour capter le plus de cartes possible à l'avenir,
  et que ça aide SlabIQ à améliorer son modèle ; si c'est A, on fait A »)** : nouveau module `manquees.py`. (1) LE REGISTRE
  (`chasse_vus.sqlite`, 21 jours) : `deals._juger` y note chaque annonce jugée : heure de la 1re vue, heures avant la fin, verdict le
  plus fort (deal > photo > trop_cher > sans_ventes / comps_vieilles > ecartee / joueur / sport > fenetre), 1er moment « deal », notre
  valeur. AUCUN contenu d'eBay gardé : la clé est une empreinte SHA-256 du numéro d'annonce (règle « rien d'eBay plus de 24 h »
  respectée). `_juger0` dit pourquoi il sort tôt (`st["_sortie"]`). Écrit par paquets (`manquees.vider()` dans `_sauver`). (2) LE
  RAPPORT (`aubaines_manquees.json`, aux 12 h, à la fin d'un tour, 7 minutes au plus, 0 crédit, 0 appel) : dans `base_ventes`, les
  ventes des 10 derniers jours ; une AUBAINE = carte de 30 $ et plus vendue à `deals.prix_max(valeur)` ou moins (≈ 51 % de la valeur :
  SA règle des 30 % ; port de la vente inconnu), valeur = `valeur_sure` des ventes de la même carte des jours d'AVANT ; le registre
  dit : montrée (dont « à moins d'une heure de la fin »), jamais vue, vue sans valeur, trop chère sur le coup, vue trop tôt, écartée.
  Rien avant le 1er jour entier du registre. (3) ÉCRAN : Admin → Outils du Radar → « Aubaines manquées » (`feuilleManquees`,
  `Api.aubaines_manquees`, admin seulement) : le % montrées, les raisons, les plus grosses. Test : `tests/test_aubaines_manquees.py`.
  (4) MESURÉ sur l'export du 24 nov (pas de registre : seulement « combien d'aubaines ») : 15 nov : 14 sur 6 172 ventes ; 16 nov : 8
  sur 4 361 ; 17 nov : 2 sur 4 311 (les ventes arrivent avec des jours de retard). Peu d'aubaines par jour, et plusieurs sont des
  ERREURS DE VALEUR : c'est là que la mesure aide le modèle. Deux corrigées tout de suite dans `cartes_match.py` : « Oversized » (le
  grand format de boîte passait pour la Young Guns : Schaefer 47 $ contre 210 $) = variante exigée dans les deux sens (+ synonyme
  « oversize ») ; « READ / SEE DESCRIPTION », « flaw » = carte abîmée. Vues, PAS corrigées : « Rookie Redemptions RED-207 » (carte
  d'équipe prise pour un joueur « redemptions »), une PSA 10 à 28 $ contre 86 $ (Byram YG), « Draft SP-1 » McKenna, les lots à emoji
  (Sennecke Stature /999 à 8 $ contre 43 $). Suite complète : 296 fichiers, 0 échec. À FAIRE : lire le rapport avec lui 2 jours après
  le push ; puis B (une file de crédits), C (vendeurs par la mesure), D (heures du balayage) selon ce que les raisons montrent.
- **Soirée Apple (25 nov, 17 h 52 à 20 h ; Mathieu a poussé à 17 h 48, en ligne 17 h 49)** : la liste est un doc (« Apple : la liste
  de ce soir », 8 étapes + fiche + note). FAIT par lui dans App Store Connect : accord « Applications payantes » accepté, banque
  envoyée (traitement 24 h), formulaires de taxes Canada (TPS / TVQ) et États-Unis, entente de développeur mise à jour acceptée,
  DSA Europe = « pas commerçant / pas de distribution en UE » (À FAIRE à l'étape 8 : décocher les pays de l'UE dans Pricing and
  Availability), abonnement `com.slabcoach.app.pro.mensuel` créé (8,99 $ CA, FR + EN, achats groupés « multiseat » refusés, image
  1024 et capture d'examen fournies : `Téléchargements\SlabCoach-Pro-1024.png`, `SlabCoach-Passe-au-Pro-en.png`), App Information
  (nom SlabCoach, sous-titre, Sports / Lifestyle, droits de contenu, cote 4+, avis du serveur v2 sur les deux adresses). Codemagic
  ne bâtit JAMAIS seul (pas de `triggering` dans `codemagic.yaml`) : « Start new build » › ios-app-store. RESTE : build, TestFlight
  (achat, restaurer), 6 captures FR + EN en vue Pro, fiche, note, soumettre.
- **Clé APNs : panne et correctif (25 nov, 20 h 05)** : il n'existait AUCUNE clé de notifications (la seule clé Apple était celle de
  « Sign in with Apple », variables `APPLE_*` : ne pas y toucher). Il en a créé une (« SlabCoach APNs », Key ID V839W78U58, fichier
  dans Téléchargements) et a mis `APNS_KEY_ID`, `APNS_TEAM_ID`, `APNS_KEY` dans Render (redémarrage 19 h 48). Deux pannes : (1) la
  clé collée SANS ses lignes BEGIN / END : `apns.jeton_auth` la décodait en base64 puis `.decode()` plantait (« Server error » à la
  notification d'essai) et `print("Push : " + repr(e))` (alarmes.py, marche.py) a écrit les OCTETS DE LA CLÉ au journal Render,
  deux fois. Dit à Mathieu : révoquer cette clé, en créer une autre, coller le fichier au complet. (2) dès que les 3 variables
  existent, `_admin_verif_possible()` devenait vrai : sa session n'était plus admin tant que le code (envoyé par notification…
  qui ne pouvait pas partir) n'était pas confirmé : plus de pastille de vue sur son iPhone. CORRIGÉ dans le bac (à pousser) :
  `apns.cle_pem` lit la clé sous 8 formes (fichier, une ligne, « \n » écrits, corps seul, base64, guillemets, CRLF) ;
  `apns.CleIllisible` (message fixe, jamais la clé, `from None`) ; `apns.envoyer` ne plante plus et n'écrit jamais `repr(e)` ;
  `apns.pret()` (les variables sont là ET la clé se lit) remplace `actif()` dans `_admin_verif_possible` : une clé illisible ne
  bloque plus l'admin ; `push_essai` dit « Render : APNS_KEY illisible… » au compte admin. Tests : `tests/test_apns_cle.py`,
  `tests/test_admin_verif.py` ; 40 fichiers de tests liés passent (pas la suite complète). Idée à lui proposer :
  `LOCKERROOM_ADMIN_CODE` (code de secours, 8 caractères et plus) dans Render, pour ne jamais dépendre d'une notification.
- **Admin introuvable au cell, flèche de retour plantée, accueil trop haut (25 nov, 20 h 25 ; Mathieu, captures)** : (1) LA VRAIE
  CAUSE de « je ne peux plus naviguer au travers des versions en format cell » : depuis le 20 nov l'accueil n'a plus de pastilles,
  et la tuile Admin du Profil ne s'affichait que pour un admin CONFIRMÉ : une session en attente de son code (dès que les
  notifications marchent) n'avait AUCUN endroit où le demander sur l'iPhone. Maintenant : la tuile Admin reste au Profil, avec un
  cadenas (`data-admin2`) : elle ouvre `feuilleVerifAdmin`, puis recharge l'app. (2) La flèche du geste « retour » restait
  affichée quand iOS annule le toucher (`touchcancel`, jamais de `touchend`) : elle s'efface à l'annulation, à chaque nouveau
  toucher et quand l'app passe en arrière-plan ; sur l'accueil sans fenêtre ouverte il n'y a nulle part où revenir : pas de geste.
  Vérifié par un script (`vue/geste.py`). (3) Accueil au cell (mesuré sur 430 × 932 et 375 × 667, `vue/accueil.py`) : les
  ampoules descendent à 133, le « Bonsoir » commençait à 130 (sa marge des fêtes était écrasée par `margin:0 2px !important`) :
  +12 sous les lumières ; en bas, 42 de vide entre les nouvelles et la barre (24 de marge interne + 18 de réserve) : la marge
  interne s'en va en mode `acc-plein`, il reste 18. 16 fichiers de tests liés passent (pas la suite complète).
- **Deux retouches de 20 h 33 (Mathieu à l'ordi)** : (1) « pourquoi un par-dessus l'autre ? » (le sapin et le cadeau du pied du
  menu, empilés dans un carré gris) : MA faute du matin : les règles de la notification des pastilles s'appelaient `.np-ic` et
  `.np-t` tout court, comme celles du pied du menu (`.np-fete .np-ic`, `.np-t`). Elles sont maintenant sous `.np > …`. LEÇON :
  chercher un nom de classe dans tout le fichier avant de le créer. Vérifié (`vue/pied.py`) : côte à côte, et la notification
  garde son allure. (2) « personne sauf moi doit voir la tuile admin » : la tuile au cadenas ne s'affiche que si
  `admin_a_verifier && !admin_reel` : un compte de `LOCKERROOM_ADMINS` dont la session n'est pas confirmée ; jamais un compte
  ordinaire (test), ni l'admin confirmé qui regarde en vue Pro (ses captures pour l'App Store).
- **État à 20 h 45 (25 nov)** : poussé à 20 h 38 (commit 9578fb4, en ligne 20 h 39) : tuile Admin au cadenas, flèche de retour,
  accueil, sapin et cadeau, clé APNs tolérante. Mathieu a confirmé son code admin (« ça marche ») et la notification d'essai est
  arrivée sur son iPhone (nouvelle clé APNs, l'ancienne révoquée). Dans le bac, PAS poussé : le champ du code admin
  (`.av-z`) était écrasé à 30 px par le bouton Confirmer : corrigé (champ 211 à 476 px selon l'écran, bouton 120 px), mesuré sur
  ordi, 430 et 375 (`vue/code.py`). PSA : il a collé le contrat de l'API de Collectors : usage limité à ses propres ventes, « a
  software subscription product or service offering » exclu : rien de PSA dans SlabCoach sans entente commerciale écrite
  (possible pour Hall of Cardz, ses propres annonces). APPLE, RESTE : étape 5 (build Codemagic : lui demander s'il est lancé),
  6 (TestFlight : S'abonner, Restaurer), 7 (6 captures FR + EN en vue Pro), 8 (fiche, note, décocher l'UE, publication
  manuelle, soumettre). Après l'envoi : un push par jour, tard le soir.
- **Méga test bloqué, en-tête du Radar à l'ordi (25 nov, 21 h)** : (1) Mathieu relance le méga test (écran : 1 860 / 3 000 cartes,
  932 972 ventes ajoutées, plafond 20 000 atteint depuis 3 jours ; CompSniper 28 320 / 50 000 selon NOTRE compteur, 33 000 restants
  selon le sien) avec un plafond de 30 000 : « Stopped (error) · chris chelios rookie auto · page 2 · CompSniper HTTP 400 ». Un 400
  arrêtait TOUTE la collecte, qui reprenait sur la même page une heure plus tard : bloquée pour toujours. Corrigé (`mega_test.py`) :
  400 / 404 / 422 ferme CETTE carte (`raison = refusee (HTTP 400)`), aucun crédit compté, on passe à la suivante ; 8 refus de suite
  (`REFUS_SUITE_MAX`) arrêtent la collecte ; 401 / 403 arrêtent toujours. Test ajouté dans `tests/test_mega_test.py`. Ventes uniques
  de l'export du 24 nov par année : 2023 : 15 796 ; 2024 : 157 846 ; 2025 : 271 305 ; 2026 : 820 388. (2) En-tête du Radar à l'ordi
  sans fond « en sortant d'une tuile » : mesuré : `body.fen-ouverte{overflow:hidden}` faisait du body une zone de défilement,
  l'en-tête collant perdait son appui (−1 500 px) puis le reprenait à la fermeture, redessiné sans fond dans son Chrome. Deux
  corrections : `overflow:clip` (l'en-tête ne bouge plus : vérifié, `vue/entete2.py`) et un fond PLEIN (`.tete-fixe` + `::before`
  jusqu'en haut + ombres pleines à gauche et à droite), sans flou d'arrière-plan ni clip-path ni ombre de 100vmax. PAS reproduit
  dans mon navigateur d'essai (le fond restait là) : à confirmer par lui après le push.
- **p95 poussé par Mathieu vers 21 h 10 (25 nov)** : le méga test est reparti (« shane wright psa 10 · page 1 », 1 861 / 3 000,
  plafond 30 000) ; il tourne seul la nuit. L'en-tête du Radar à l'ordi (fond plein + `overflow:clip`) est dans ce push : PAS
  encore confirmé par lui.
- **TENDANCE DES CARTES (25 nov, 20 h 46 → 22 h 40) : état FINAL, après la triple vérification demandée par Mathieu** (« double et
  triple vérifie tous les graphiques et infos ; on doit être parfait, on n'a pas le droit à l'erreur »). Demandes, dans l'ordre :
  « idem au trend des joueurs mais pour les cartes, biggest risers et losers » ; « petit et clean sur la tuile du Radar, plus visible
  quand on clique » ; « dans SlabIQ » ; « aux 3 jours » ; « j'espère que le trend est associé aux joueurs ? » ; « une OPC Platinum
  Emerald Surge Auto ne doit pas être compilée avec une Violet Pixel Auto, ni avec une Emerald Surge pas auto » ; « type en hausse +
  joueur en hausse = méga valeur » ; « on se fout des parallèles à 20 $ et moins, à part les Young Guns ».
  * LA MESURE (`tendance_sortes.py`) = LA CARTE D'UN JOUEUR : un joueur + une sorte + UNE saison, comparée à elle-même, 30 derniers
    jours contre les 60 d'avant (médianes, borné ×4, rétréci N / (N + 8) : le chiffre affiché est PRUDENT ; `brut` = l'écart des
    médianes tel quel). Annoncée seulement si : 12 ventes et 4 par période ; test de Mann-Whitney p < 0,01 (`P_CARTE` : sur 200
    cartes testées, 2 fausses alertes au plus) ; la courbe des 30 derniers jours va dans le même sens (`coherent`) ; |%| ≥ 5.
    Listes En hausse / En baisse : 20 ventes et plus, 25 par liste. La sorte « tous joueurs » (5 cartes, 40 ventes, p < 0,10) reste
    à côté, étiquetée ; elle ne va JAMAIS sur une tuile (dans les Young Guns, autant de joueurs montent que baissent).
  * MON ERREUR DE LA SOIRÉE : mon échantillon hors ligne (`/tmp/cartes_130.pkl`) ne triait PAS les ventes par cartes_match comme le
    serveur. Tous les chiffres donnés à Mathieu avant 22 h 10 (34 sortes, « O-Pee-Chee Platinum +39 % », 497 cartes) étaient faux
    ou gonflés. Refait par le VRAI chemin : une vraie base sqlite montée avec son export du 24 nov (862 000 ventes depuis le
    10 juillet), le vrai `base_ventes.cartes_toutes` (126 s, 420 Mo), puis `listes`. Scripts gardés dans `/tmp/verif/` (la VM ne
    les garde pas) : `pipeline.py`, `mesure.py`, `entonnoir.py`, `audit_titres.py`.
  * CE QUE LA VÉRIFICATION A TROUVÉ, et corrigé :
    1. la même vente est rangée sous plusieurs recherches (152 000 ventes sur 582 000 ; « jacob fowler young guns », « jacob fowler
       hockey ») : les recherches d'une même carte sont FONDUES et chaque vente (son numéro eBay, `_RE_NUMERO`) compte UNE fois
       (141 000 → 61 000 ventes) ;
    2. une recherche sans année ramène plusieurs saisons : la saison se lit dans le titre de CHAQUE vente (`saison_du_titre`, qui lit
       aussi « 25/26 », ce que `cartes_match._annee` ne fait pas : l'Elias Pettersson défenseur de 2025-26 passait pour celui de
       2018-19). Une saison à 90 % : une carte ; sinon une carte PAR saison ; aucune tolérance « 2026 pour 2025-26 » ;
    3. des paniers ne sont pas UNE carte : « rookie auto », « auto », « psa 10 », un nom de SET seul (« o-pee-chee », « sp authentic
       auto », « portfolio », « clear cut auto », « the cup rookie auto patch ») : écartés (`_precise`, `SETS`, `ATTRIBUTS`) ;
    4. « case hit serie select », « metal universe hobby box » donnaient un « joueur » Case Hit : il faut un joueur CONNU
       (`cartes_match._joueurs_connus`, 1 464 noms ; « Alexander Ovechkin » = « alex ovechkin ») ;
    5. des ventes trop vieilles : la dernière LECTURE (`lu_le` = MAX(vu_le) de la recherche) ou la dernière vente doit avoir 10 jours
       ou moins (`FRAIS_J`), sinon « 30 derniers jours » serait faux. C'EST LE PLUS GROS FILTRE : 1 363 cartes sur 1 935 ;
    6. des prix très étalés DANS UNE MÊME SEMAINE (`_etalement`, q75 / q25 > 2,5) : la recherche mélange des cartes ; une carte qui
       monte vite garde des prix serrés chaque semaine et reste (la 1re version, sur les 60 jours, punissait les cartes qui bougent) ;
    7. hors Young Guns, sous 20 $ de médiane : écartée (`PRIX_MIN_HORS_YG`) ;
    8. le graphique : 100 = le niveau des 60 jours d'avant, axe du temps VRAI (`jours`), bande « 30 derniers jours » (`j_rec`) ;
    9. rien n'est publié tant que plus de 2 % des ventes de la fenêtre ne sont pas triées (`base_ventes.A_TRIER`, `PARTIEL_MAX`) :
       un essai aux 10 minutes, journal « N ventes encore à trier ».
  * `base_ventes.cartes_toutes(detail=True)` : ajoute `q`, `lu_le` et `ventes` = [date, prix, numéro, saison] ; sans `detail`, rien
    ne change pour les autres appelants (vérifié par le test).
  * RÉSULTAT VÉRIFIÉ sur l'export du 24 nov : 169 cartes mesurées (161 Young Guns et variantes, 8 inserts nommés), 145 joueurs,
    17 818 ventes ; 16 hausses et 39 baisses confirmées ; 2 sortes (Young Guns −9 % sur 152 cartes ; Young Guns PSA 10 −1 %).
    Vérifié À LA MAIN sur 12 cartes, directement dans les titres vendus : même sens partout ; les grosses cartes à 1 à 5 points
    (Fowler +81 / +86, Martone −44 / −44, Hutson −28 / −26, Gauthier +56 / +57, Frondell −43 / −41, Protas −38 / −37). Le seul
    gros écart (Misa −2 à la main, −19 au module) venait de MA vérification : elle comptait la carte double Schaefer / Misa #500
    à 5 $, que cartes_match refuse à raison ; sur les ventes communes : −17 %. Audit de `de_titre` sur 7 381 vrais titres :
    1 024 reçoivent la tendance d'une carte, 0 erreur (autre saison, variante, gradée 9+, lot).
  * DEUX DÉFAUTS de `cartes_match` trouvés, PAS corrigés (ils touchent les valeurs : sa règle, pas à la sauvette) : sans année dans
    la recherche, la « Young Guns Renewed » 2024-25 (3 $) passe pour la Young Guns d'origine (58 des 200 ventes de « kirill kaprizov
    young guns ») ; un lot « Young Guns + Dazzlers » passe pour la carte. `tendance_sortes.autre_carte` les écarte ICI seulement.
    À LUI DIRE et à corriger avec un test sur les comps. (Les gradées 8 et moins comptent comme des brutes : voulu, 22 nov.)
  * Écrans : Tendances → « Joueurs | Cartes » ; Cartes en hausse / en baisse (le joueur en gros, « Young Guns 2025-26 · 634 ventes »),
    « Par sorte, tous joueurs » ; Gratuit : les premières verrouillées. Radar : un badge de plus sur la photo, seulement LA carte
    du joueur, confirmée (son icône est la courbe). Fiche et fenêtre SlabIQ : la bande « Tendance de cette carte » (ou « Sa sorte,
    tous joueurs »). Un toucher : `feuilleSorte` (graphique, 3 chiffres, « s'est vendue ENVIRON X % plus cher »). « Double hausse /
    baisse » : la carte bouge ET le joueur est dans « Au plus haut / bas » : deux faits côte à côte, PAS prouvé pour la suite.
  * LIMITES à lui dire : presque tout est Young Guns (les recherches d'autos sont des paniers : « x rookie auto ») ; les cartes dont
    la recherche n'a pas été relue depuis 10 jours ne sont pas mesurées (1 363) : pour en couvrir plus, il faut relire les cartes
    exactes plus souvent (des crédits : SA décision) ; les recherches larges « upper deck kaboom hockey » (sans joueur) ne servent
    pas encore. La LETTRE SlabIQ n'a pas changé.
- **Fenêtre SlabIQ refaite (25 nov, 21 h 05, capture à l'ordi : « devrait tout fitter sur une page sans scroll ; couleur fade,
  manque de vie »)** : la couleur dit la note (A vert, B lilas, C or, D orange, E rouge, « — » gris), la lettre dans une pastille
  pleine, une barre de niveau au bas de chaque tuile, libellés en minuscules ; à l'ordi (900 px+) la fenêtre fait 880 px en DEUX
  colonnes (les 8 notes | la tendance, les faits, l'histoire) ; `ajusterPS()` resserre tant que la fenêtre déborde (s1 : 2 faits,
  histoire sur 3 lignes ; s2 : 1 fait, 2 lignes ; s3 : sans le mot sous le libellé) ; un toucher sur l'histoire la déplie.
  Mesuré : tient à 1830 × 883, 1280 × 680, 390 × 844 et 375 × 667. Classes `ps2`, `psg`, `pst` (les anciennes `psb-g` / `psb`
  ne servent plus à cette fenêtre). Tendances au petit iPhone : `tiq-serre` (sans la phrase) puis `tiq-court` (sans le
  sous-titre) pour tenir avec le nouveau choix du haut.
- **Leçons du soir** : `tendDe` et `.tiq-lt` existaient déjà (collision : erreur JS, puis style) : TOUJOURS chercher un nom dans
  tout le fichier avant de le créer. `tests/test_blessures.py` exige le texte exact « [data-np], .w-go ».
- **Suite complète le 25 nov, 22 h 40 : 298 fichiers, 0 échec** (168 s et 285 s), après la triple vérification.
- **26 nov, 7 h 30 – 8 h 30 : push de p98, export du 26, et le TEST SUR L'HISTORIQUE (demande de Mathieu : « je m'attends à la perfection ;
  qu'après ton analyse il nous soit impossible d'améliorer davantage notre modèle »)**.
  * Push de Mathieu à 7 h 29 (commit 63ed9a5, en ligne 7 h 30). À 8 h 18, le serveur n'avait PAS encore écrit sa ligne « Tendance
    des sortes : … » (le calcul se fait à la FIN d'un tour du chasseur, au plus un tour par heure, et rien n'est publié tant que
    les ventes ne sont pas triées) : à relire dans le journal Render.
  * Export du 26 nov (`ventes_hockey (6).tsv.gz`, pris dans ses Téléchargements, copie dans `/home/claude/export_2611/`) :
    1 993 717 lignes, 1 392 350 ventes uniques (+127 000 depuis le 24 : 2023 : 18 520 ; 2024 : 187 824 ; 2025 : 310 588 ;
    2026 : 875 381). Travail dans `/tmp/v26/` (base sqlite complète, `pipeline.py`, `mesure.py`, `histo.py`, `analyse*.py`,
    `double*.py`, `radar_joueur.py` ; la VM ne les garde pas).
  * Tendances sur l'export du 26 (vrai chemin) : 148 cartes mesurées (143 Young Guns et variantes), 127 joueurs, 14 hausses et
    37 baisses confirmées ; 2 sortes (Young Guns −9 % sur 129 cartes ; Young Guns PSA 10 −1 %).
  * TEST SUR L'HISTORIQUE (`histo.py`) : à chaque quinzaine depuis janvier 2024, chaque carte exacte mesurée COMME le module (avec
    les seules ventes d'avant), puis les 30 et 60 jours suivants : 4 918 mesures, 387 cartes, 205 joueurs. Résultats (médiane du
    mois suivant, intervalle à 90 % ré-échantillonné par carte ou par joueur) :
    - une HAUSSE confirmée : +1,0 % [0,0 ; +2,0] le mois suivant, 0,0 % de 30 à 60 jours : elle ne continue pas ;
    - une BAISSE confirmée : −2,5 % puis −5,0 %, mais c'est l'effet « nouveau produit » : carte de la saison en cours −7,2 %,
      carte d'une saison passée −0,1 % ;
    - carte de la saison en cours, peu importe le signal : −3 à −7 % par mois (déjà dans le modèle : la vague) ;
    - « DOUBLE HAUSSE » (son idée : la carte monte ET les autres cartes du joueur montent) : +5,8 % le mois suivant, 84 % se
      revendent à 90 % du prix et plus… mais 85 des 225 cas sont Macklin Celebrini (+10,3 %) ; sans lui +2,2 % [0,0 ; +7,3] ;
      sans les 5 joueurs les plus présents 0,0 % [−3,3 ; +2,4] ; un joueur = une voix (23 joueurs) : +1,9 %, 10 montent, 8
      baissent. PAS un signal. L'étiquette verte « Double hausse / Double baisse » est RETIRÉE des listes ; il reste une note
      neutre dans la fenêtre (« À noter : le marché de ce joueur… est aussi à son plus haut »).
    - le marché du joueur EN BAISSE (ses autres cartes) : ses cartes perdent encore 3,6 % [−5,9 ; −1,7] le mois suivant (29
      joueurs ; tient en 2024 et 2026, sans les 5 plus présents). MAIS testé dans le VRAI test du Radar Pro (`radar_joueur.py`,
      les 735 achats publiés, même définition du succès) : joueur en baisse 87,6 %, stable 88,5 %, en hausse 87,7 % ; « sauter les
      joueurs en baisse » : 87,8 % (rien de gagné) et 250 achats de moins. Les règles du Radar (liquidité, pas plus de 10 %
      au-dessus de ce qu'elle se vend) couvrent déjà ça. AUCUNE règle ajoutée, la lettre SlabIQ ne change pas.
  * TESTS DU SITE refaits sur l'export du 26, SANS écrire (`LR_TESTS_TRAV=/tmp/v26/ts`, 11 min) ; publié (24 nov) → refait :
    Radar Pro 638 achats, 87,1 % [84,6 ; 89,7] → 735 achats, 87,8 % [85,3 ; 90,2] ; accord 0,684 → 0,692 ; rho 0,929 → 0,952 ;
    corrections 112 → 118 ; hasard 12,7 % → 12,5 % ; profit après frais 28,5 % → 28,2 % ; SIMULATION d'un an : rendement
    +10,5 % → +7,9 %, bat le hasard 92 % → 87 %, écart 635 $ → 497 $, p10 +97 $ → −94 $, p90 1 268 $ → 1 081 $ ; inversions
    [B, C] → [A-, B+] et [B, C]. PAS publié : il doit dire « publie » (la simulation baisse).
  * Trois constats sur la MESURE elle-même (à lui dire, rien changé) : (1) les 735 achats du Radar Pro viennent de 33 joueurs,
    62 % de 5 joueurs (Schaefer 135, Fowler 93, Sennecke 89, Celebrini 71, Demidov 70) : l'intervalle publié [85,3 ; 90,2] traite
    chaque achat comme indépendant ; ré-échantillonné par joueur : [81 ; 94]. Sans ces 5 joueurs : 88,1 % (277 achats, 28 joueurs).
    (2) par sorte : Young Guns 91 % (524), YG PSA 10 85 % (111), variantes 81 % (54), Future Watch Auto 61 % (41 achats, 8
    joueurs : trop peu pour une règle ; Misa 1 réussi sur 14). (3) les « inversions » A- / B+ et B / C viennent de la mesure
    « combien de fois la carte est revendue » : une numérotée ou une auto (rare) revient 0,4 à 1,5 % du temps, une Young Guns
    7 à 17 %, quelle que soit la lettre : c'est la rareté, pas une erreur de lettre.
  * Suite complète le 26 nov, 8 h 30 : 298 fichiers, 0 échec. Livré (p99) : `source/src_app.html`, `ui/app.html`,
    `tests/test_tendance_sortes.py`, `NOTES_CLAUDE.md`. PAS poussé.
  * (Répondu à 8 h 52 : « Oui à tout » : voir plus bas. Restent : le NOMBRE de crédits et l'état du méga test.)
- **26 nov, 8 h 30 – 8 h 45 : le calcul des tendances ne partait pas sur le serveur**. Push de p99 par Mathieu à 8 h 29 (commit
  c4f3fef). Constat dans le journal Render : entre le déploiement de 7 h 30 et celui de 8 h 30, AUCUNE ligne « Tendance des
  sortes » : le calcul était accroché seulement à la FIN d'un tour du chasseur (un tour par heure au plus, long, et chaque
  déploiement le coupe). Corrigé : `tendance_sortes.passe_si_besoin()` dans la boucle horaire de `server.py` (après le test
  SlabIQ), dans son propre fil, quelques minutes après chaque déploiement ; `_ETAT` : jamais deux calculs à la fois ; le chasseur
  l'appelle encore à la fin de son tour (sans effet si c'est frais ou en cours). Journal attendu : « Tendance des cartes : calcul
  lance » puis « Tendance des sortes : N cartes mesurees… » (ou « N ventes encore a trier »). Suite complète : 298 fichiers,
  0 échec. Livré (p100) : `tendance_sortes.py`, `server.py`, `tests/test_tendance_sortes.py`, `NOTES_CLAUDE.md`. À POUSSER, puis
  lire le journal et comparer aux 148 cartes de mon calcul sur l'export du 26.
- **26 nov, 8 h 52 – 10 h 30 : « Oui à tout » (publie, corrige, intervalle par joueur) et « pourquoi la simulation baisse ? »**
  * POURQUOI LA SIMULATION BAISSE (+10,5 % → +7,9 %) : le code n'a pas changé (même empreinte `2fdb41790cb59bca`). Simulation
    rejouée hors serveur en changeant UNE chose à la fois (`/tmp/sim/decomp.py`, `cf.py`, `cf2.py` ; moyenne de 4 tirages) :
    publié 10,5 % → prix de revente mis à jour (2 jours de plus, ventes arrivées en retard ; Jagr 1990 Score Canadian PSA 10 :
    médiane 164 → 144 $) 10,0 % → 7 cartes de plus qui ont maintenant une revente, presque toutes perdantes (Bedard YG
    Achievement payée 81 $, revendue 37 $) 9,1 % → coupe au 14 oct 8,7-9,0 % → 4 joueurs que l'apprentissage monte à la note A
    avec plus de ventes (Yzerman 76 → 86, Richter 66 → 88, Binnington, Kucherov ; Yzerman : −18 %) 8,2 % → les 11 241 ventes
    ajoutées dans l'année simulée : +0,0. Bruit d'un tirage à l'autre : ±0,3 point (publié 10,1 à 10,6 ; refait 7,9 à 8,6 sur 8
    graines : le tirage publié, 7,9, est le plus bas). Le panier « avec SlabIQ » = environ 3 400 achats possibles de ~290 cartes,
    20 joueurs par mois (Hutson, Demidov, Caufield, Sennecke, Kaprizov en tête) : une dizaine de cartes déplacent le résultat de
    2 points. RAPPEL : la simulation n'est PLUS sur le site depuis le 23 nov (gardée dans `ui/slabiq_tests.json`, recherche).
  * « CORRIGE » : `cartes_match.py`, deux règles dans `raisons_refus` (elles n'ajoutent que des refus) :
    (1) LOT ÉCRIT AVEC « + » : `_plus_lot(titre)` (champ `plus` de `decoder`, le champ `exclu` ne change PAS : le Radar, la lettre
    SlabIQ et le test du site s'en servent) : « Young Guns + Dazzlers », « + Base YG », « + 3 Rookie Cards », « +more », « + Bonus ».
    Pas un lot : le « + » après un mot d'état (« NM-MINT + Oilers », « EX+ »), envoi / étui / certificat / compliment, les deux
    morceaux d'une même carte (« Jersey + Stick »), une ligue (« Murakami + MLB »), le mot suivant est dans la recherche ou un
    joueur connu (« Celebrini + Will Smith »). Vaut pour les recherches ET les comparables d'une annonce.
    (2) SUITE D'UN SET : « Renewed » (aussi « renewd », le code #YGR-nn) et « Achievement » (aussi #YGA-nn) absents de la
    recherche = une autre carte, SEULEMENT quand la recherche nomme un set ou une variante (`cible()["carte_nommee"]` : un
    `SETS_CLES` hors marques / séries, ou une parallèle). « anze kopitar », « mcdavid upper deck », « mcdavid edmonton oilers
    psa 9 » gardent tout, comme avant. Les comparables d'une annonce (`ident`) avaient déjà leur règle : inchangés.
    PAS dans la règle : « Flashback », « Throwback », « Rewind » (les légendes n'ont de « Young Guns » que la Flashback 2001-02 :
    « jaromir jagr young guns » = 100 % de Flashback ; les refuser viderait la recherche).
    AVANT / APRÈS sur les 1,97 M de ventes (`/tmp/tri/avant_apres.py`) : 6 628 ventes écartées (6 086 Renewed, 277 Achievement,
    265 lots), 371 recherches touchées ; médiane des 90 jours : bouge de plus de 5 % pour 113 recherches, plus de 25 % pour 60,
    plus que doublée pour 34 (toutes en hausse). « sidney crosby young guns » 78 → 20 ventes, 20 $ → 1 831 $ ; « connor mcdavid
    young guns » 97 → 42, 20 $ → 1 312 $ ; Ovechkin 15 $ → 1 568 $ ; Kucherov 2,79 $ → 311 $ ; MacKinnon 7 $ → 370 $ ; Makar 9 $ →
    324 $. Lots : 194 recherches, 9 dont la médiane bouge de plus de 5 %. 2 recherches sans vente en 90 jours après (« nick suzuki
    young guns psa 10 » : ses 2 ventes étaient des Renewed). Les cartes du PLAN (cible avec l'année) étaient déjà protégées par
    l'année : la faille touchait les recherches sans année (chasseur, fiches, recherche d'un utilisateur).
    `base_ventes.retrier_si_regle_change()` (appelée au début de `cartes_toutes`) : efface UNE fois par base (`PRAGMA
    user_version`, `TRI_VERSION = 1`) le verdict gardé (table `accepte`, ok = 1) des ventes dont le titre porte renew /
    achievement / YGR / YGA / « + » : 8 306 verdicts sur 463 964 dans la base du 26 ; la passe suivante les refait. À CHAQUE
    changement de règle du tri : monter `TRI_VERSION` et ajuster le motif.
    RESTE (pas fait, à lui dire) : (a) une Renewed dont le titre ne dit ni « Renewed » ni #YGR (« Upper Deck 2024-25 Series 2
    Young Guns Connor McDavid #201 ») passe encore dans une recherche sans année : 2 des 20 ventes de Crosby en 90 jours, 4-5
    des 42 de McDavid ; la médiane tient, mais il faudrait une règle « saison dominante » au niveau de la liste (l'année des
    titres est bruitée : pas « la plus ancienne ») ; (b) « Mint + SP Rookie » passe (le « + » après un mot d'état) ; (c)
    `liquidite.cle_base` lit « 2025/26 » comme une numérotation « /26 » (clé « /26 205 demidov guns ivan young » vue dans le test).
  * INTERVALLE PAR JOUEUR : `outils/tests_site.pro_reel` : `joueurs` et `reussi_ic95_joueurs` (on retire des JOUEURS avec tous
    leurs achats, 1 000 tirages, son propre tirage : `reussi_ic95` ne change pas). Radar Pro : 33 joueurs, [0,798 ; 0,954]
    (stable : [0,795 ; 0,951] à 10 000 et 50 000 tirages). J'avais dit « 81 à 94 » à Mathieu (calcul à la main du matin) : le
    calcul officiel donne 79 à 95, corrigé dans mon message. `outils/site_iq.bloc_vs` : une phrase de plus dans la note de la
    page SlabIQ seulement (« Ces 735 achats viennent de 33 joueurs : avec d'autres joueurs, le résultat du Radar Pro irait de
    79 % à 95 % »), bornes vers le bas ; `tests/test_site_a_jour.py` la vérifie (FR et EN, absente de l'accueil).
  * « PUBLIE » : `tests_site.py export_2611 --ecrire` (`LR_TESTS_TRAV=/tmp/v26/ts`) : publié 25 nov → 26 nov : ventes testées
    213 174 → 236 349 ; joueurs 990 → 1 001 ; accord 0,684 → 0,692 (« ≈ 70 % ») ; rho 0,929 → 0,952 ; Radar Pro 638 achats
    87,1 % → 735 achats 87,8 % [85,3 ; 90,2] ; seul 12,7 % → 12,5 % ; A et A+ contre E 4,3× → 4,9× (le site écrit 4×) ; défi :
    100 %. Fichiers : `ui/slabiq_tests.json`, `ui/site_slabiq.html`, `ui/site_accueil.html`.
    BULLETIN refait aux 4 dates d'avant (`/tmp/v26/bul/lancer.py` = `bulletin_iq.calculer`, deux dates à la fois sur 2 cœurs,
    ~15 min par paire) : 1er oct 86,2 % (1 466 achats), 15 oct 89,4 % (1 193), 29 oct 90,3 % (853), 12 nov 89,5 % (704), 26 nov
    87,8 % (735) ; seul 14,0 / 14,7 / 14,1 / 12,2 / 12,5 % ; la page : « Refait 5 fois. Le Radar Pro l'emporte 5 fois sur 5 »,
    « 86 à 90 % » contre « 12 à 15 % » (avant : 87 à 91 %). `bulletin_iq.pc` : la moitié vers le haut, comme `iq_publie.pro`
    (12,5 % seul s'écrivait « 12 % » au bulletin et « 13 % » au comparatif de la même page : round() de Python). À noter : avec les vieilles ventes du méga test,
    les coupes (65 % et 80 % des ventes par date) reculent : le test du 1er oct fixe ses lettres avant le 3 avril et mesure les
    reventes après le 7 août (avant le méga test : coupes bien plus tardives).
  * CRÉDITS pour relire les cartes exactes (pas fait, il doit donner un chiffre) : avec la fraîcheur de 10 jours, 173 cartes
    passent tous les garde-fous (148 publiées) ; sans la fraîcheur : 401 (249 publiables) : 228 cartes perdues faute de relecture,
    dont 101 publiables tout de suite. Une lecture = 1 page = 1 crédit ; aux 10 jours = 3 lectures par mois : environ 700
    crédits par mois pour ces 228 cartes. Mon « 1 360 cartes » du matin comptait AVANT le plancher de 20 $ et le minimum de
    ventes : corrigé dans mon message. Proposé : plafond de 1 000 crédits par mois. Les autos / numérotées par recherches de
    carte exacte : un autre budget, pas chiffré.
  * Push de p100 par Mathieu à 9 h 53 (commit 83796c9) : le calcul des tendances a maintenant sa place dans la boucle du serveur.
  * Suite complète le 26 nov, vers 10 h 15 : 299 fichiers, 0 échec (153 + 146 ; `test_tendance_sortes.py` attendait encore que
    cartes_match laisse passer la Renewed et le lot : mis à jour). Livré (p101) : `cartes_match.py`, `base_ventes.py`,
    `outils/tests_site.py`, `outils/site_iq.py`, `outils/bulletin_iq.py`, `ui/slabiq_tests.json`, `ui/slabiq_bulletin.json`,
    `ui/site_slabiq.html`, `ui/site_accueil.html`, `tests/test_tri_lots_suites.py` (nouveau), `tests/test_site_a_jour.py`,
    `tests/test_bulletin_iq.py`, `tests/test_tendance_sortes.py`, `NOTES_CLAUDE.md`. À POUSSER.
    APRÈS LE PUSH : au premier `cartes_toutes`, 8 000 verdicts environ sont refaits (une passe) ; tant qu'il en reste à trier, le
    calcul des tendances attend (« N ventes encore a trier ») et réessaie aux 10 minutes.
  * JOURNAL DU SERVEUR après son push (déploiement en ligne à 9 h 55) : « Tendance des cartes : calcul lance » à 9 h 57, puis
    « Tendance des sortes : 54554 ventes encore a trier (184498 lues) » à 10 h 00 : le méga test a ajouté des dizaines de milliers
    de ventes, une passe en trie 15 000 et la boucle ne repasse qu'aux heures (4 heures d'attente). Corrigé :
    `tendance_sortes.passe_si_besoin` enchaîne les passes dans son fil (`PASSES_MAX = 12`, `PAUSE_PASSE_S = 45`, `_PARTIEL`),
    s'arrête si une passe n'avance pas ; une passe = 2 min 20 s sur le serveur. Tant que rien n'est publié, la page Trending ne
    montre PAS le choix « Joueurs | Cartes » (il n'apparaît qu'avec des données) : d'où sa capture de 10 h 05 avec la vieille
    puce « CARDS » (« The most sought-after cards »). Ajouté au paquet p101 : `tendance_sortes.py`, `tests/test_tendance_sortes.py`
    (54 fichiers de tests qui touchent au tri, à la base des ventes et aux tendances relancés : 0 échec).
  * DEMANDE DE 10 h 06 (Mathieu, capture de Trending) : remplacer l'onglet « Cards » actuel par les tendances des cartes ; trois
    vues : les joueurs seuls, les cartes seules, et un mélange joueur + carte (« si un joueur est en baisse mais qu'une carte monte,
    c'est peut-être le temps de vendre la carte, et vice-versa ») ; « aucune erreur, sinon on perd toute notre crédibilité » ;
    « si tu as des questions, je vais valider ». PAS ENCORE BÂTI : je lui ai d'abord donné ce que disent les 3 ans de ventes
    (`/tmp/v26/croise.py` sur `histo_14_double.json`, 2 981 mesures, 98 joueurs ; « joueur » = ses AUTRES cartes, par les ventes) :
    - les deux cas qu'il décrit n'arrivent presque jamais : carte en hausse / joueur en baisse : 10 mesures (5 joueurs) ; carte en
      baisse / joueur en hausse : 7 mesures (5 joueurs). Une carte et le reste du joueur bougent ensemble : rien à conseiller là ;
    - une carte qui monte SEULE (joueur neutre) redescend : −0,9 % à 30 jours, −5,3 % à 60 jours [−9,3 ; −3,0] (111 mesures, 32
      joueurs ; sans les 5 plus gros −4,6 ; un joueur = une voix : 25 en baisse, 7 en hausse) ; le témoin (carte stable, joueur
      neutre) : 0,0 % ;
    - le joueur baisse (carte stable) : −2,9 % à 30 jours [−5,1 ; −1,5], −5,0 % à 60 jours (30 joueurs, 24 en baisse) ; carte et
      joueur en baisse : −4,2 % puis −5,5 % ;
    - carte et joueur en hausse : +3,4 % [−0,1 ; +9,5], sans les 5 plus gros 0,0 (Celebrini = 85 des 234 cas) : pas un signal.
    PLAN PROPOSÉ (à valider par lui) : trois onglets en haut de Trending : « Joueurs », « Cartes », « Joueur + carte » ; la puce
    « Cards » actuelle disparaît dès que les tendances des cartes sont là (sa liste des sortes recherchées : un lien dans
    « Cartes ») ; « Joueur + carte » montre les deux tendances côte à côte (la carte, et le reste des cartes du joueur) et ne
    dit en mots que ce qui est mesuré (« monte seule : en moyenne, redescend dans les 2 mois » ; « le reste du joueur baisse »),
    jamais « vends » ni un profit. À TESTER AVANT : la même croix avec l'indice public du joueur (celui de l'onglet Joueurs).
  * MÉGA TEST : je ne peux pas voir son état : le journal Render n'a qu'une ligne (« Mega test : tour (en_cours) », 25 nov
    21 h 12) et rien après les déploiements de 7 h 30 et 8 h 30 ; le navigateur intégré de son PC n'est pas connecté à SlabCoach
    (je ne me connecte jamais pour lui). À lui de le dire (écran admin).
- **26 nov, 10 h 17 – 11 h 30 : « Oui go pour 1 et 2 et voici mega test »** (Trending en trois vues ; 1 000 crédits par mois pour
  relire les cartes ; capture du méga test : TERMINÉ, 2 999 / 3 000 cartes, 1 209 131 ventes ajoutées, 23 533 pages, 26 967 crédits ;
  CompSniper : 35 931 utilisés ce mois-ci sur 50 000). Et à 10 h 10 : « pour Sold et Profit on devrait pouvoir ajuster le time
  frame jusqu'à 1 an ».
  * ERREUR DE MA PART, CORRIGÉE AVANT DE BÂTIR : je lui avais écrit à 10 h 15 « une carte qui monte seule redescend : −5 % dans
    les 2 mois (32 joueurs) ». FAUX SIGNAL : dans ce 1er test, « le reste du joueur » comptait la MÊME carte dans une autre note
    (Young Guns PSA 10 contre Young Guns). En version stricte (une autre base de carte, `tendance_sortes.base_carte`, 20 ventes au
    moins) : −0,3 % [−6,3 ; +11,1], 13 joueurs : rien. Le seul fait qui tient : le reste du joueur baisse et la carte ne monte
    pas → le mois suivant −5,0 % [−6,7 ; −2,1], 348 mesures, 19 joueurs : 14 en baisse, 4 en hausse (sans les 5 plus gros : −2,2 % ;
    Bedard = 104 des 348). L'app l'écrit EN JOUEURS (« chez 14 joueurs sur 19 »), sans grandeur. Détail et scripts :
    `outils/recherche/tendances_croisees/LISEZMOI.txt` ; constantes : `tendance_sortes.CROISE_MESURE` (à refaire à chaque gros export).
  * `tendance_sortes.py` : `croiser()` (chaque carte publiée reçoit `reste` = ses autres cartes, et `croix = "joueur_baisse"` quand
    le fait s'applique) ; `public()` envoie `reste` (un % seulement s'il est net), `croix`, `fait` {baissent, joueurs, depuis} ;
    `page()` : `par_joueur` (les joueurs avec 2 cartes mesurées ou plus, notes comprises, 40 au plus) et `croise_mesure`.
    Le 26 nov : 15 joueurs, 36 cartes (Martone, Schaefer, C. Hutson, Sennecke, Celebrini, Demidov, Bedard…). `lockerroom.
    _tendances_gratuit` : `par_joueur` vidé (Pro).
  * ÉCRAN (`source/src_app.html`, `ui/app.html`) : Trending = trois vues en haut, « Joueurs | Cartes | Joueur + cartes » (la 3e
    seulement s'il y a des joueurs à 2 cartes). « Joueur + cartes » : une ligne par joueur (▲ n · ▼ n · ● n), un toucher ouvre ses
    cartes (courbe + %), chacune ouvre sa fenêtre ; 3 colonnes à l'ordi. La puce « Cartes » de la vue Joueurs (« les cartes les
    plus recherchées ») s'efface au cell dès que les sortes « toutes » sont là (Pro) ; sa liste s'ouvre de Cartes → Par sorte →
    « Les sortes les plus recherchées › » ; à l'ordi, la colonne reste (rien ne bouge). Fenêtre d'une carte : une ligne « Les
    autres cartes du joueur baissent (−18 %) : 5 cartes, 148 ventes. Depuis 2024, dans ce cas… » (`resteTD`, chiffres du
    serveur). Aperçus (`/home/claude/vue/tend4.py`, `vend.py`) : cell 390 et 375, ordi 1830 et 1280 : tout tient, aucune erreur JS.
  * VENTES : le choix de période existait (menu sous les tuiles : ce mois-ci, 90 jours, 12 mois, depuis le début) mais au cell
    les tuiles ne disaient pas leur période (`.s` caché) : « VENDU · NOV », « PROFIT · 12 MO » dans le titre de la tuile, et
    toucher Vendu ou Profit ouvre une feuille « Période » (les 4 choix).
  * RELIRE LES CARTES EXACTES (son « oui » à 1 000 crédits par mois) : `tendance_sortes.a_relire()` (calculé avec les tendances,
    gardé dans `tendance_sortes.json`, jamais envoyé à l'écran) : les cartes qui passent les garde-fous et dont la dernière vente
    ou lecture a plus de 6 jours (`RELIRE_AGE_J` = 10 − 3 − 1 : avant que la fraîcheur tombe au calcul suivant) : 319 le 26 nov.
    `relire_si_besoin()` dans la boucle horaire de `server.py` (son fil) → `relire()` : `historique.rechercher(q, chasseur=True,
    principal=True, cache_s=6 jours)` (1 page = 1 crédit, compté dans le budget du mois de CompSniper), 60 par heure au plus,
    `LR_RELIRE_MOIS` (1 000 par défaut, RIEN à régler dans Render) ; état dans `tendance_relire.json` ; quand tout est relu (10
    lectures ou plus), le fichier des tendances est vieilli pour que le calcul reparte à l'heure suivante. Journal : « Tendance
    des cartes : N cartes relues (n / 1000 credits ce mois-ci, r a venir) ». Attendu : ~320 crédits au premier passage (5 à 6
    heures), puis ~1 000 par mois ; les listes devraient passer de ~148 à ~250 cartes.
  * MESURE DU MÉGA TEST (son « refais nos tests avec les nouvelles data ») sur l'export du 26 : `LR_MEGA_TRAV=/tmp/v26/mega
    python3 outils/mega_test.py export_2611 --dates 8` (une date aux 91 jours du 27 févr. 2025 au 26 nov. 2026 ; ~55 min sur un
    cœur). VERDICT : PAS PROUVÉ à 3, 6 et 12 mois (comme le 22 nov). Radar Pro, frais eBay compris (13,25 % + 0,40 $) :
    à 3 mois, gain net médian −12, −12, −10, −11, −9, −6, −9, −9 % (8 dates) ; gagnants 20 à 38 % contre 5 à 7 % au hasard ;
    jamais revendus : 0 à 1 % ; à 6 mois : −5 à −14 %, gagnants 18 à 41 % contre 6 à 10 % ; à 12 mois : −28 à +10 % (la dernière
    date seulement est positive : +10 %, panier +40 %, 580 achats). Ce que ça dit : les cartes du Radar Pro se revendent (99 %+)
    et gagnent 4 à 6 fois plus souvent que des achats au hasard, mais après les frais l'acheteur médian perd encore ~9 % à 3
    mois. Le site n'annonce toujours AUCUN profit de revente (règle permanente). `outils/mega_test_resultats.json` mis à jour
    (jamais sur le site). `tests/test_mega_test.py` : OK.
  * Suite complète le 26 nov vers 11 h : 299 fichiers ; 3 échecs pendant que la machine calculait le méga test, tous réglés :
    `test_sans_pickle` (mes scripts de recherche utilisaient pickle : passés à `cache_recherche`), `test_score_appris` et
    `test_slabiq_test` (délai de 600 s dépassé sous la charge : OK relancés seuls). Livré (p102) : `tendance_sortes.py`,
    `server.py`, `lockerroom.py`, `source/src_app.html`, `ui/app.html`, `tests/test_tendance_sortes.py`,
    `outils/mega_test_resultats.json`, `outils/recherche/tendances_croisees/` (7 fichiers), `NOTES_CLAUDE.md`. Avec p101 (pas
    encore poussé) : 30 fichiers à pousser en une fois.
- **26 nov, 11 h 20 – 12 h : « On est combien de fois meilleur avec SlabCoach ? On doit être vraiment simple »** puis « Oui » à
  ma proposition : UN chiffre, une phrase, deux barres, à la place du comparatif à trois colonnes (garde sa valeur, se revend,
  A contre E).
  * `iq_publie.fois_seul(R, bulletin=None)` → (N, bas, haut, nombre de tests) : N = le PIRE rapport « Radar Pro garde sa valeur /
    seul » parmi le test du site et chaque date du bulletin (`ui/slabiq_bulletin.json`), vers le bas : « N fois » est vrai à
    CHAQUE test, jamais écrit à la main. Le 26 nov : 6,16 / 6,08 / 6,40 / 7,34 / 7,02 → « 6× » (le test du jour seul dirait 7).
    `publics()["fois_seul"]` pour l'app.
  * Ce qu'il y a DANS le 6× (dit à Mathieu) : surtout la revente (99 % des cartes du Radar Pro se revendent contre 25 % seul :
    4 fois), un peu la valeur (parmi les revendues, 89 % gardent leur valeur contre 51 % : 1,8 fois) ; « seul » = tous les achats
    de 30 $ et plus de la même période (acheter sans trier). JAMAIS « 6 fois plus de profit » (méga test : pas prouvé).
  * `outils/site_iq.bloc_vs` : `<div class="cmp cmp-un">` : « 6× » en gros, « plus de chances que ta carte garde sa valeur. »,
    « Avec le Radar Pro 87 % » et « Seul 13 % » (deux barres) ; la note de la page SlabIQ perd la définition de « Se revend » et
    gagne « « 6× » : à chacun de nos 5 tests, le Radar Pro a fait au moins 6 fois mieux que seul (de 6,0 à 7,3 fois) ».
    Styles : `ui/site_base.html` (`.cmp-un`). Pages réécrites avec `site_iq.ecrire(R, defi)` depuis `/tmp/v26/ts/resultats.json`
    et `defi_pool.json` (le test n'a pas été refait : mêmes chiffres).
  * App, fenêtre SlabIQ (`expliquerSlabIQ`) : le gros chiffre devient « 6× » avec la même phrase que le site (« … Avec le Radar
    Pro : 87 %. Seul : 13 %. ») ; « 4× : une carte A ou A+ se revend plus souvent qu'une E » passe dans la rangée du dessous ;
    « au hasard » → « seul ». La fenêtre défilait déjà au cell avant (950 px pour 707) ; à l'ordi elle tient.
  * `tests/test_site_a_jour.py` (le N× = le pire des tests, un seul gros chiffre, même phrase dans l'app) et
    `tests/test_chiffres_partout.py` mis à jour ; aperçus : `/home/claude/vue/site6.py` (page SlabIQ et accueil, cell et ordi),
    `iqx.py`. Suite complète vers midi : 299 fichiers, 0 échec. Livré (p103) : `iq_publie.py`, `outils/site_iq.py`,
    `ui/site_base.html`, `ui/site_slabiq.html`, `ui/site_accueil.html`, `source/src_app.html`, `ui/app.html`,
    `tests/test_site_a_jour.py`, `tests/test_chiffres_partout.py`, `NOTES_CLAUDE.md`.
- **26 nov, 12 h – 13 h 30 : après son push (94f6c8d = p101 + p102 + p103), 4 demandes d'affilée** :
  * Vérifié en direct : le site dit « 6× », 87 % / 13 %, « Refait 5 fois » ; le serveur a calculé les tendances (225 cartes
    mesurées, 3 sortes, 20 346 ventes). « Pourquoi juste des Young Guns / 3 parallèles ? » : nos archives viennent des
    recherches de l'app (1 947 cartes exactes, 982 Young Guns ; les 1 131 autres sont éparpillées sur 370 sortes ; une ligne
    « Par sorte » veut 5 cartes mesurées). À faire : fusionner les doublons de sortes (« Dazzlers Blue » / « Blue Dazzlers »,
    « Upper Deck Young Guns Canvas » / « Young Guns Canvas ») et le libellé tronqué.
  * « Bug après avoir refresh » (Trending, l'en-tête par-dessus les onglets) : l'en-tête collant mesurait sa place pendant que
    `#vue` était encore décalé par le tirer-pour-rafraîchir. `ptrY()` (le décalage en cours), soustrait dans l'en-tête de
    Trending et la bande des Breaks ; `APRES_PTR.f` : la mesure est refaite à la fin du geste. Aperçu : `/home/claude/vue/ptr.py`.
  * « Le X en haut à droite est caché » (fiche d'une annonce, cell) : la fiche défile quand elle dépasse (dans l'app, sur un
    iPhone de 393 x 852, il reste 739 px : la fiche admin avec la bande de tendance et une alerte en fait 766) et le X, posé en
    absolu en haut du CONTENU, partait avec. Au cell (≤ 999 px) le X est maintenant `position:sticky` dans les deux fiches
    (`.fa-pub` : top 10 ; `.fb-adm` : top 18, sur le coin de la photo, marge du bas négative). IMPORTANT : la marge du haut de
    la fenêtre passe à 0 et c'est le X qui porte l'espace, parce qu'avec une marge interne Chrome et Safari comptent « top » à
    partir du contenu (un `top:10px` donnait 62 px). À l'ordi (X en absolu) un écouteur `scroll` le fait suivre
    (`fen-x-suit`). La bande de tendance de la fiche admin perd sa marge du haut au cell (16 px dessus, 8 dessous → 8 partout).
    Aperçus : `/home/claude/vue/fen.py` (fiche Pro) et `fen_adm.py` (fiche admin : il faut `S.forfait.comps = true` et simuler
    `/api/annonce_detail`), tailles 393x852, 393x759 (= iPhone dans l'app), 375x667, 440x863, ordi 1280x560.
    Test : `tests/test_fen_x_colle.py`.
  * **Les données PSA (« quelles cartes valent la peine d'être gradées »)**. Sa méthode (12 h 31) : toutes les parallèles
    vendues en PSA 10 sur ~3 mois, la moyenne raw contre la moyenne PSA 10 sur la même période, classées par rapport ; le Radar
    les détecte ; Admin d'abord, Pro ensuite. 12 h 46 : « on y va pour le mega test pour données PSA, juste me dire quand le
    partir ». Constats : (1) nos archives ont déjà ~46 600 lignes « PSA 10 » et ~31 100 « PSA 9 » sur 120 jours, mais rangées
    sous la recherche qui les a trouvées : une PSA 9 trouvée par une recherche raw est refusée (« gradée ») au lieu d'être
    comptée comme PSA 9 ; il faut ranger PAR TITRE. (2) `grader.py` (17 nov) est trop optimiste (PSA 9 = 45 % de la PSA 10 :
    le vrai est ~25 % ; 62 « oui » sur 93). (3) Sans population PSA (interdit), on ne peut PAS écrire une chance de 10 : on
    montre « si 10 », « si 9 » et le seuil de rentabilité, jamais un profit espéré.
    Construit : `banque_psa.py` (base À PART `banque_psa.sqlite` : JAMAIS dans `base_ventes`, une recherche « joueur + note »
    mélangerait des cartes dans les tendances et les tests publiés). Phase 1 : « <joueur> psa 10 » et « <joueur> psa 9 » pour
    les 200 premiers joueurs de l'indice (actifs d'abord), 120 jours, 30 pages au plus. Phase 2 : chaque carte exacte vue 4 fois
    ou plus en PSA 10 (`carte_du_titre` : `cible_titre` + `raisons_refus` + `tendance_sortes.autre_carte`, donc les règles des
    comps ET des tendances) : sa recherche raw (`requete_ebay` sans la note), 8 pages au plus, sautée si elle est déjà dans nos
    archives et fraîche (20 ventes, la dernière de 10 jours ou moins). Plafond 8 000 crédits par défaut (choisi dans la
    fenêtre), budget du mois moins `LR_MEGA_RESERVE`. NE PART JAMAIS SEULE (`continuer_si_besoin` ne reprend qu'une collecte
    déjà lancée). Admin > Mesures > « Données PSA » (`feuilleBanquePSA`, routes `admin_banque_psa`, `admin_banque_psa_lancer`).
    Essai du rangement par titre sur nos archives (`/tmp/v26/proto_psa.py`) : Bedard 363 ventes PSA 10 dans 85 cartes (Young
    Guns 128, O-Pee-Chee Glossy 22, Glossy Gold 11…). Test : `tests/test_banque_psa.py`.
    SUITE (paquet suivant) : la liste « À grader » dans Admin (raw / PSA 10 / PSA 9 par carte exacte ET par saison : la
    recherche raw n'a pas l'année ; même période pour les trois ; ce qui reste après frais PSA et eBay), puis le badge du Radar.
  * **Onglet « Player + cards » : « c'est juste plus compliqué pour rien »** (12 h 50, capture « ▼1 ●2 »). Proposé A (un seul
    chiffre par joueur : toutes ses cartes ensemble sur 30 jours, En hausse / En baisse, même look que Cards ; on touche = ses
    cartes une par une) ou B (deux signaux côte à côte) → « Oui A, ça doit être compréhensible en 1 sec ».
    FAIT (p105) : `tendance_sortes.joueurs_ensemble(pc, mes, auj)` : `_agreger` sur les cartes PUBLIÉES du joueur (exactement
    celles qu'on voit en le touchant ; les notes d'une même carte comptent), 2 cartes et 40 ventes au moins, le même test que
    LA carte d'un joueur (p < 0,01 et la courbe dans le même sens) ; sans mouvement net, le joueur n'est dans aucune liste.
    Gardé dans le fichier (`joueurs`, `joueurs_hausses`, `joueurs_baisses`, `format: 2`) ; `calculer_si_besoin` refait un fichier
    d'avant (sans `format`) sans attendre 3 jours : après un déploiement, l'onglet revient au premier calcul (~10 min) ;
    d'ici là `page()["joueurs"]` vaut None et l'onglet est caché. `page()["joueurs"] = {hausses, baisses, n}` (chaque joueur :
    pct, serie, n, n_cartes, `cartes` = ses cartes pour la fenêtre) ; `par_joueur` (l'ancienne forme) est encore envoyé pour une
    app pas rechargée. Gratuit : `so["joueurs"] = None`. Écran : puces En hausse / En baisse, rangées « rang, nom, N cartes ·
    N ventes, courbe, % », « Voir les N » ; la fenêtre du joueur : « Ses N cartes ensemble », puis chaque carte. Plus de ▲▼●.
    Sur ma copie des ventes (148 cartes publiées) : 15 joueurs, 3 en hausse (Levi +60, Cooley +31, Kaprizov +13), 7 en baisse
    (Martone −42, C. Hutson −25, Celebrini −16, Demidov −12, Schaefer −9, Bedard −9, Sennecke −7), 5 sans mouvement net.
    Aperçu : `/home/claude/vue/tend5.py` (données : `/tmp/v26/joueurs_auj.py` → `page_sortes2.json`).
    À polir : la carte « Smith Young Guns » de Celebrini est la vraie #499 « Young Guns Teammates Celebrini/Smith » (libellé
    à clarifier) ; au cell `ajusterTiq` ne montre que 3 rangées alors qu'une 4e tiendrait.
  * **13 h 31 – 13 h 32, AVANT que p105 soit poussé : il change d'idée, Trending passe à DEUX onglets.** « On pourrait mettre la
    note du joueur à côté du trend ? Comme ça on aurait seulement 2 onglets ? Pour carte c'est rising et falling et joueur c'est
    highest et lowest : garder rising et falling pour les 2 » puis, devant « See all 16 » : « Juste 16 risers ? On devrait en
    avoir le top 100 pour les 2 ». Demandé et répondu (deux questions à choix) : 2 onglets EN HAUT (Players | Cards), la note
    du joueur seulement sur les lignes des joueurs (sur une carte, un « A+ » se lirait comme la note de la carte).
    FAIT (dans p105, qui remplace la vue A à l'écran) : l'onglet « Joueur + cartes » et tout son code d'écran sont enlevés
    (`joueurs_ensemble` reste calculé et envoyé par le serveur, sans écran : à réutiliser dans la fiche du joueur au besoin) ;
    joueurs : puces « En hausse » (`haut`) puis « En baisse » (`bas`), comme les cartes ; titres « Joueurs en hausse / en
    baisse » (`CATS_IQ`, panneaux) ; la ligne garde son fait (« Au plus bas en 12 mois ») ; `noteM(x)` : la lettre SlabIQ du
    joueur à droite du %, classe `.tiq-nj` (ATTENTION : `.tiq-lt` existait déjà, c'est le titre d'une liste en `display:flex`) ;
    au cell les colonnes sont resserrées (`:has(.tiq-nj)` : rang 18, courbe 50, pastille 64, espace 8) pour garder 137 px au
    nom. La puce « Joueurs » (les plus recherchés) n'existe plus quand les tendances des cartes sont là : la liste est dans
    « Plus de listes » (`top` n'est plus exclu de `autres`) et dans la 3e colonne à l'ordi. Aperçu : `/home/claude/vue/tend6.py`.
    TOP 100 : `Api.TEND_TOP` 25 → 100 (et `cats[bas|haut]` n'est plus coupé à 40), `N_LISTE_CARTES` 25 → 100. Le plafond
    monte, PAS les règles : « 16 » n'était pas un plafond, c'est le nombre de cartes dont la hausse est confirmée (p < 0,01,
    20 ventes, courbe dans le même sens) sur 225 cartes mesurées ; sur ma copie : 14 hausses et 36 baisses confirmées sur 148
    (25 baisses seulement étaient montrées). Pour avoir vraiment 100 hausses il faut mesurer ~6 fois plus de cartes : (1) la
    relecture finit de rafraîchir les ~400 cartes qui passent les autres garde-fous ; (2) importer dans les archives les
    recherches raw de la phase 2 de la collecte PSA (des cartes exactes, 120 jours, toutes notes) APRÈS avoir vérifié leurs
    libellés sur un export, puis monter `LR_RELIRE_MOIS` (1 000 → ~5 000 par mois pour ~1 500 cartes) : son accord d'abord.
  * 13 h 27 : il lance la collecte PSA (plafond 10 000, 36 080 crédits utilisés ce mois, dispo 12 420 avant la réserve).
    `banque_psa.py` (p105) : l'étape 2 saute les titres sans « psa » ni « 10 » et respire tous les 500 titres ; une ligne de
    journal aux 100 crédits (« Donnees PSA : N credits (phase P : recherche, page X) ») et à la fin de chaque tour.
    À FAIRE pour la liste « À grader » : une route d'export admin de `banque_psa.sqlite` (pour valider l'analyse sur ma copie).
  * **ANOMALIE NON EXPLIQUÉE, 13 h 28** : journal « Donnees PSA : reprise (en_cours) » 45 s après son lancement (13 h 27 min 46).
    La boucle de l'heure (première passe, 180 s après le démarrage) a donc vu `ETAT["en_cours"]` à faux ET le statut
    « en_cours » dans la base. Un seul worker gunicorn (vérifié : `-w 1`, un seul « Booting worker »), aucune trace d'erreur
    dans le journal, impossible à reproduire en local (`/tmp/simu_psa.py` : `continuer_si_besoin` rend bien None pendant
    qu'elle tourne). Soit le premier fil est mort sans trace, soit deux collectes ont tourné en même temps (chaque page payée
    deux fois) jusqu'au redémarrage suivant. Demandé à Mathieu : une capture de la fenêtre (crédits ≈ pages : une seule ;
    crédits ≈ 2 x pages : deux). CORRIGÉ dans p105, dans la BASE (vrai même entre deux processus) : (1) `vivante()` : statut
    « en_cours » et battement de moins de 180 s = elle tourne : ni la boucle, ni le bouton, ni `collecter` ne la doublent ;
    (2) le JETON : chaque collecte écrit le sien en partant et le relit avant chaque page ; s'il a changé, elle s'arrête sans
    toucher au statut (« une autre collecte a pris le relais »). `cartes_psa10(battre=…)` bat pendant le décodage de l'étape 2.
    La fin de chaque tour est écrite dans le journal (statut, crédits, erreur). Test : « JAMAIS DEUX OK ».
  * 13 h 24 : « c'est poussé » (commit 0e7c136 = p104, en ligne à 13 h 25, aucune erreur au démarrage). Journal 13 h 09 :
    « Tendance des cartes : 54 cartes relues (54 / 1000 credits ce mois-ci, 1 a venir) » : la relecture des cartes exactes tourne.
- **26 nov, 14 h – 14 h 45 : la liste « À grader » (Admin), paquet p106.** `a_grader.py` + `tests/test_a_grader.py`.
  * `classer(titre, joueur)` → ((joueur, recherche raw, année, /N, numéro de carte), « raw » | « 10 » | « 9 ») ou None. Le décodeur
    de `cartes_match` a des pièges, tous couverts par le test : (1) « PSA 10 ? », « Possible PSA 10 », « PSA 10 ready »,
    « contender » sont lus comme une PSA 10 → écartés (`_RE_ESPOIR`) [ce piège existe AUSSI dans les comps de l'app : une raw
    « PSA 10 ? » est acceptée comme comparable d'une PSA 10 : À CORRIGER dans `cartes_match`] ; (2) une PSA 8 et moins a
    `grade = None` et `grade_bas` rempli, « graded 9 » / « slab » n'ont aucune note → jamais comptées comme raw
    (`_RE_GRADEE`) ; (3) une numérotée /100 est refusée par `raisons_refus(cible(q))` si la recherche ne dit pas « /100 » → on
    teste avec `q + " /N"` ; (4) une couleur seule (« Gold ») a `carte_nommee` vrai mais `ident` vide → il faut un SET ;
    (5) abîmée (`_RE_ABIMEE`) : pas une raw à grader.
  * `analyser(ventes)` : dédoublonne par numéro d'annonce, range par titre, rattache une vente sans année / sans numéro à la
    carte seulement s'il n'y en a qu'une (90 %), LA MÊME PÉRIODE pour raw et PSA 10 (depuis le jour où les deux sont
    couvertes), médianes, 5 raw et 5 PSA 10 au moins (4 → 5 dès l'essai), PSA 9 dès 3 ventes sinon vide, prix trop étalés
    (q75 / q25 > 3) → pas listée. Par carte : `reste10`, `reste9` (frais eBay 13,25 % + 0,40 $, PSA + envoi 41 $), `seuil`
    (part de 10 pour ne pas perdre ; 0 = rentable même en 9 ; None = PSA 9 inconnue ou perd même en 10), `rendement` (net de
    la PSA 10 / (raw + 41 $)) : la liste est classée par rendement (classer par PSA 10 / raw mettait en tête des cartes à
    2 $). JAMAIS de chance de 10 ni de profit espéré.
  * Essai sur ma copie des archives, 60 joueurs (`/tmp/v26/proto_grader.py`, 181 013 ventes, 116 s) : 103 cartes. Tête de
    liste : Sennecke YG 2025-26 (raw 78 $, PSA 10 675 $, PSA 9 213 $ : +466 / +65), Slafkovsky YG, Boldy YG (31 → 377),
    Celebrini YG (542 → 3 030), Gauthier YG (38 → 406 : +273 / −1), Misa YG (41 → 417), Hutson YG (112 → 748), Demidov YG.
    La PSA 9 vaut en général 20 à 30 % de la PSA 10.
  * Serveur : `_ventes_serveur()` = toute la collecte PSA (`banque_psa.sqlite`) + nos archives pour les mêmes joueurs
    (`q >= "<joueur> " AND q < "<joueur>!"`) ; `calculer()` en fond (`lancer`, `refaire_si_besoin` dans la boucle de l'heure :
    une fois par 20 h, seulement si la collecte a des ventes), gardé dans `a_grader.json`. Routes `admin_a_grader`,
    `admin_a_grader_calculer` ; export `/admin/psa_export.tsv.gz` (titre, prix, date, recherche, joueur, id).
    Écran : Admin > Mesures > Données PSA > « La liste À grader » (`feuilleAGrader`), prix = ADMIN seulement.
  * À FAIRE : le badge « À grader » du Radar (Admin d'abord), le test sur l'historique avant Pro, les libellés (« Skates
    Silver » = Silver Skates), les Renewed numérotées de deux façons (#201 et #YGR-10 font deux cartes).
- **26 nov, 14 h 26 : « Si ce sont de fausses valeurs, oui, il faut les enlever »** (une raw « PSA 10 ? » comptée comme PSA 10
  dans les comps). Paquet p107. `cartes_match.espere_note(titre)` (`_RE_ESPERE`) ; `raisons_refus` : quand la carte cherchée est
  gradée (ou « graded »), une vente qui espère sa note est refusée (« pas gradée (espère la note) ») ; cherchée raw : inchangé
  (elle reste refusée « gradée ») ; la règle n'ajoute que des refus. `a_grader` utilise la même fonction.
  LA RÈGLE EST ÉTROITE EXPRÈS, mesurée sur 52 544 ventes « PSA 10 / PSA 9 » de 120 jours (`/tmp/v26/espoir.py`) : la note
  suivie de « ? », « contender », « candidate », « worthy », « ready » (pas « ready to ship »), « potential / possible » (pas
  « possible black label ») ; « possible / potential PSA|gem » ; « ungraded », « not graded ». PAS : un « ? » ailleurs dans
  le titre (40 titres : « HOF? », « next MLB? » : de vraies PSA 10), « should be a 10 » (de vraies PSA 9), « raw »,
  « future » (« Team of the Future »). Effet réel (`espoir_effet.py`) : 3 ventes acceptées deviennent refusées ; une valeur
  change vraiment : « beckett sennecke young guns psa 10 » 606 $ → 667 $ (la « PSA 10 Contender » à 100 $ sur 7 ventes).
  `base_ventes.TRI_VERSION` 1 → 2 : les verdicts gardés des ventes qui portent ces mots sont refaits une fois (une base déjà
  en version 1 ne refait que ceux-là). Tests : `tests/test_espere_note.py`. Suite complète : 303 fichiers, 0 échec.
  Vu en passant, NON corrigé : « PSA 10 possible black label » est refusée comme « variante black » (une vraie PSA 10 perdue).
- **26 nov, 14 h 55 : « Pushed » (commit e34dd4f = p105 + p106 + p107, en ligne à 14 h 55). L'ANOMALIE DE 13 h 28 EST EXPLIQUÉE.**
  Journal : 14 h 57 min 59 « Donnees PSA : reprise (en_cours) » puis, 22 s plus tard, « Donnees PSA (fin) : OperationalError
  ('database is locked') » et « Exception in thread donnees-psa … sqlite3.OperationalError: database is locked ». La collecte
  MEURT quand une base est occupée : (1) cette fois, `a_grader._ventes_serveur` tenait un curseur ouvert sur
  `banque_psa.sqlite` pendant tout son calcul (`fetchmany` dans un générateur : un verrou de lecture pendant des minutes, les
  écritures de la collecte expirent après 10 s) ; (2) `historique._cx()` n'attend que 5 s et `historique._compter` n'était pas
  protégé (le même défaut existe dans `mega_test.py`). Le `_run_maj` du `finally` échouait aussi → statut resté « en_cours » :
  d'où la « reprise » de 13 h 28. Donc PAS deux collectes en même temps : une collecte morte puis relancée. Rien payé deux fois.
  CORRIGÉ (p108) : `banque_psa._tenace` (chaque lecture / écriture de la collecte réessaie 2 minutes : 1, 2, 4, 8, 15, 30, 30,
  30 s), `_cx` attend 30 s, une erreur imprévue donne le statut « erreur » (plus jamais « en_cours » pour toujours) ;
  `a_grader._ventes_serveur` lit par blocs de 5 000 avec une connexion courte par bloc (test : une écriture passe pendant le
  calcul). `tendance_sortes.passe_si_besoin` : la condition « format » manquait (elle n'était que dans `calculer_si_besoin`) :
  après le push de 14 h 55 le fichier n'a PAS été refait (journal : aucun « calcul lance ») ; corrigé et testé.
  À FAIRE : la même ténacité dans `mega_test.py` (`historique._compter` nu).
- **26 nov, 15 h 06 : « Dans trend on devrait voir la liste du top 100 à grader qui se refresh chaque semaine »** → demandé qui le
  voit : « Admin seulement » pour commencer (le Pro après le test sur le passé ; en Pro, jamais un prix : rendement et seuil
  seulement). FAIT (p108) : `a_grader.top_tendances()` (100 premières), `REFAIRE_J = 7` (refaite chaque semaine, une fois de
  plus quand la collecte PSA finit, et à la demande) ; `tendances_iq` ajoute `a_grader` SEULEMENT si `_est_admin()` (ni Pro,
  ni Gratuit, ni l'admin en vue client : testé) ; écran : 3e onglet « À grader » (`modeT === 'grader'`, classe `tiq-mixv`
  réutilisée), une ligne = rang, joueur, carte, « Rentable même en 9 » / « Il faut N % de 10 », ×rendement, AUCUN prix ; un
  toucher : `agCarte(x)` (raw, PSA 10, PSA 9, si 10, si 9), partagé avec la fenêtre admin. Aperçu : `/home/claude/vue/tend7.py`.
  Sur le serveur à 15 h 02 : « A grader : 156 cartes (179 825 ventes lues, 101 060 rangées, 262 s) ».
  15 h 18 : il a relancé la collecte PSA lui-même (le serveur avait encore la version sans ténacité).
  À DÉCIDER avec lui quand la collecte aura fini (on connaîtra son vrai coût) : rafraîchir les DONNÉES chaque semaine coûte
  des crédits (une semaine de ventes par recherche : de l'ordre de 2 000 à 2 500 crédits par semaine) ; sans ça, la liste
  refaite chaque semaine vieillit avec ses données.
- **26 nov, 15 h 26 : courriel de Render « HTTP health check failed (timed out after 5 seconds) » juste après le push de p108**
  CAUSE TROUVÉE ET REJOUÉE : sur Render gunicorn précharge l'app dans le MAÎTRE (où roulent les fils de fond) ; le worker est une
  copie (fork). Si un fil du maître est DANS un `print(..., flush=True)` à l'instant du fork (le gardien des piles s'annonce
  justement là), le worker hérite du verrou interne de `sys.stdout` à l'état « pris » pour toujours : chaque fil du worker reste
  bloqué sur sa ligne d'accès après UNE requête (vérification de santé comprise) ; les 32 fils tombent en ~2 minutes, Render
  redémarre. Signature dans le journal : « RuntimeError: reentrant call inside <_io.BufferedWriter name='<stdout>'> » dans les
  premières secondes, puis AUCUNE ligne d'accès (« ... "GET /sante HTTP/1.1" 200 ») de tout le démarrage. Vu 1 fois sur les 13
  derniers démarrages (15 h 23 → redémarré à 15 h 26:01, sain depuis 15 h 26:13). Ce n'est PAS le code de p108.
  CORRIGÉ (p109) : `sorties_fork.py` (`os.register_at_fork(after_in_child=refaire)`, installé tout en haut de `server.py`) : dans
  la copie, des sorties NEUVES sur les descripteurs 1 et 2 (verrous neufs) et les handlers de logging (gunicorn) pointés dessus ;
  les anciennes ne sont ni vidées ni libérées. `tests/test_sorties_fork.py` rejoue l'accident (sans le remède : l'enfant ne peut
  plus écrire, même signature ; avec : il écrit). Rejoué aussi avec gunicorn 27.0.1 `--preload` : sans le remède 4 réponses puis
  plus rien, 0 ligne d'accès ; avec : 24 / 24. NE PAS enlever ce module tant que Render précharge l'app.
  Reste le même risque, plus rare, pour un verrou de NOTRE code tenu par un fil du maître à l'instant d'un fork (seulement si
  gunicorn recrée un worker en pleine journée) : pas traité.
  Aussi (p109) : `demande_legale._noms_marche` : sur une base occupée (« database is locked », 15 h 29) la liste des joueurs du
  marché restait VIDE 24 h ; maintenant nouvel essai 2 minutes plus tard, la liste d'avant en attendant
  (`tests/test_noms_marche_retente.py`). Qui tient `base_ventes` plus de 5 s au départ de la boucle : pas encore trouvé.
- **26 nov, 15 h 29 : « je vois beaucoup de Young Guns… être sûr qu'on capte tous les parallèles les plus vendus de PSA 10 puis
  PSA 9 » ; « le temps est important »** → sa lecture de la méthode est la bonne (200 joueurs × « psa 10 » et « psa 9 », 30 pages,
  120 jours ; cartes exactes ; puis la raw de chaque carte vue 4 fois en PSA 10 ; médianes sur la MÊME période :
  `d0 = max(1re raw, 1re PSA 10)`). Pourquoi presque seulement des Young Guns : la liste de 15 h 02 datait d'AVANT la phase raw
  (1 500 crédits ; les raw des autres sortes arrivaient à peine) et ne se refaisait qu'à la fin de la collecte.
  FAIT (p109) : pendant une collecte (`statut == en_cours`) la liste est refaite à chaque tour de la boucle
  (`REFAIRE_COLLECTE_MIN = 50`) ; la COUVERTURE est mesurée à chaque calcul (`analyser()["couverture"]` : pour les titres qui
  disent PSA 10 / PSA 9, combien sont rangés, pourquoi pas — `classer(titre, joueur, pourquoi)` —, et les paires de mots les
  plus vues dans les PSA 10 « sorte pas reconnue ») et écrite dans le journal (« A grader : PSA 10 : N ventes rangees sur M
  (X %) ; le reste : … », « A grader : mots des PSA 10 sans sorte reconnue : … », « A grader : cartes vues en PSA 10 hors de la
  liste : … ») : c'est par le journal de Render que je la lis (je ne suis pas connecté en admin). Sur la copie locale de nos
  archives (60 joueurs) : PSA 10 59 % rangées (36 % sans sorte reconnue, souvent d'autres sports ou un titre sans set), liste
  101 cartes dont 71 Young Guns et 30 autres (Allure, Dazzlers, O-Pee-Chee Platinum, SPx, Skates Silver, Future Watch…).
  MESURÉ (copie locale, 60 joueurs) : passer de 120 à 60 jours change le rendement de 2 % en médiane, mais de plus de 10 % pour
  15 cartes sur 70 (Misa YG ×4,39 → ×3,26 : sa PSA 10 est passée de 417 $ à 309 $ ; Gauthier YG ×4,47 → ×5,30) ; à 60 jours il
  reste 71 cartes sur 101, à 45 jours 53. PROPOSÉ À MATHIEU, PAS FAIT (règle de calcul : son OK d'abord) : les 60 derniers
  jours quand la carte a assez de ventes des deux côtés dans ces 60 jours, sinon 120 jours.
- **26 nov, 16 h 09 : p109 poussé par lui (commit baa4427)** ; démarrage 16 h 11 propre (aucun « reentrant call », lignes d'accès
  normales). Collecte PSA TERMINÉE à 15 h 41 : **1 901 crédits** au total (phase 1 ≈ 1 500, phase 2 ≈ 400).
  PREMIÈRE MESURE DE COUVERTURE SUR LE SERVEUR (16 h 18, journal) : « A grader : 173 cartes (184 019 ventes lues, 103 915
  rangées, 284 s) » ; PSA 10 : 6 920 rangées sur 15 243 (45 %) ; le reste : sorte pas reconnue 4 219, lot ou autre carte 3 826,
  plusieurs joueurs 262 ; PSA 9 : 5 346 sur 10 402 (51 %) ; hors liste : peu de PSA 10 2 616, peu de raw 20, période trop courte
  16, prix trop étalés 4. Mots des PSA 10 sans sorte : topps now 315, ozzie cardinals 205, now stickers 156, emmitt cowboys 94,
  fleer ultra 76, extended series 67, metal universe 67, heroes prospects 62, game heroes 54, series canvas 50, now olympics 49,
  dated moments 46, skybox metal 45, golden goal 43… LECTURE : ce 45 % est TROP BAS : la recherche « will smith psa 10 » ramène
  aussi Ozzie Smith, Emmitt Smith, Jaxon Smith-Njigba (d'autres sports), comptés à tort comme des ventes ratées. Vrais sets de
  hockey que le décodeur ne nomme pas encore : Topps Now (et ses Stickers, Olympics), Metal Universe (Skybox), Heroes &
  Prospects, Game Dated Moments, Extended Series, Fleer Ultra, Canvas de série, Golden Goal. À FAIRE : les ajouter au décodeur
  (`cartes_match`), avec de vrais titres (l'export admin `/admin/psa_export.tsv.gz` : je ne suis pas connecté en admin, le
  navigateur intégré de son PC non plus) ; le décodeur sert aussi aux comps et aux tendances : tests avant / après obligatoires.
- **26 nov, 16 h 36 : « Oui » à la règle des 60 jours ; « Pousse-le si pas poussé » (p109 l'était déjà)** → FAIT (p110) :
  `a_grader.JOURS_RECENT = 60`, `_meme_periode(g, depuis)` ; dans `analyser` : la mesure des 120 jours d'abord (les MÊMES cartes
  qu'avant dans la liste), puis celle des 60 derniers jours si elle est « ok » ET qu'elle ne fait pas perdre le prix PSA 9
  (moins de `P9_MIN` ventes dans 60 jours alors que 120 jours le donnent → on reste à 120 : le seuil en dépend) ; des prix trop
  étalés dans 60 jours → 120. Chaque carte porte `fenetre` (60 ou 120) ; le résultat `jours_recent`, `n_recent`, `version`.
  `VERSION = 2` : une liste d'une autre version est refaite au premier tour de la boucle (sinon l'ancienne mesure restait une
  semaine). Journal : « A grader : N cartes mesurees sur les 60 derniers jours, M sur 120 ». Écran (admin) : chaque fiche dit sa
  vraie période (« Ventes des N derniers jours », classe `ag-j`), le haut de la fenêtre dit la règle.
  MESURÉ (copie locale, 60 joueurs) : les mêmes 101 cartes ; 61 mesurées sur 60 jours, 40 sur 120 ; le rendement bouge de plus
  de 10 % pour 12 cartes, de plus de 20 % pour 1 ; Misa YG ×4,39 → ×3,26 (rang 8 → 26), Gauthier YG ×4,47 → ×5,30 (rang 7 → 1).
  La mesure de couverture met maintenant À PART les ventes d'un AUTRE joueur (`_nomme(titre, joueur)` : le nom de famille et
  un mot qui commence comme le prénom) : `couverture[note]["autre_joueur"]`, hors du pourcentage ; journal : « ; hors mesure,
  K ventes d'un autre joueur ». Le prochain calcul donnera le vrai pourcentage et une liste propre des sets à ajouter.
  Aussi (p110) : le journal garde 2 vrais titres par paire de mots sans sorte (« A grader : ex. « metal universe » : … ») et
  8 titres « lot ou autre carte » : c'est avec eux que j'écrirai les règles du décodeur, sans export à la main.
  Batterie complète avant p110 : 157 + 147 OK ; `test_radar_suivi_plein` a échoué UNE fois sous charge (« database is locked »
  sur `PRAGMA journal_mode=WAL` dans `liquidite._cx`, base neuve ouverte par deux fils en même temps), repassé seul 4 fois sur 4 ;
  sans lien avec p110 ; en production la base est déjà en WAL (le PRAGMA ne demande alors aucun verrou).
  IL N'A PAS DIT « pousse » pour p110 ni p111 (17 h 21 : « Continue ») : lui demander (un push = un mot de lui à chaque fois).
- **26 nov, 17 h 02 : il a envoyé le fichier de la collecte PSA (`psa_ventes.tsv.gz`, 31 485 ventes, 462 recherches, 181 joueurs)**
  (copie de travail sur la VM : `/tmp/psa_fichier/`, scripts `/tmp/psa_scripts/` — `liste.py` refait la liste du serveur avec
  ce fichier + la copie de nos archives : 171 cartes contre 173 sur le serveur ; rien de tout ça n'est gardé d'une session à
  l'autre). CE QUE LE FICHIER DIT :
  - phase 1 : 336 recherches, 20 795 ventes ; phase 2 : 126 recherches raw, 10 690 ventes.
  - DEUX recherches ramènent surtout d'AUTRES sports : « cam york psa 10 / 9 » (Cam Schlittler, Yankees de New York ; Cam
    Skattebo, Giants de New York) et « will smith psa 10 / 9 » (Ozzie Smith, Emmitt Smith…) : 4 581 ventes sur 20 795,
    environ 115 crédits perdus. À FAIRE avant la prochaine collecte : ces noms-là cherchés avec « hockey » ou « upper deck ».
  - parmi les PSA 10 qui nomment bien le joueur (7 206) : 66 % rangées dans une carte exacte ; 29 % « sorte pas reconnue ».
  - LE PLUS GROS TROU n'était pas une parallèle manquante : 877 ventes PSA 10 écrites comme l'ÉTIQUETTE PSA, sans le nom de la
    sorte (« 2024 UD #451 MACKLIN CELEBRINI PSA 10 », « 2025 UD #451 MATTHEW SCHAEFER ROOKIE RC PSA 10 », « 2025 UD UD CANVAS
    #C-231 IVAN DEMIDOV ROOKIE RC PSA 10 ») : surtout des Young Guns (Schaefer #451 : 36 ventes à 1 130 $).
  - les vraies sortes de hockey pas encore nommées par le décodeur, par ventes PSA 10 (et cartes exactes de 5 ventes ou plus) :
    Topps Now NHL Stickers 228 (13), Canvas hors Young Guns 198 (4), ITG Heroes & Prospects / CHL 105 (6), UD Portraits 89 (6),
    Metal Universe 69 (0), McDavid Collection 67 (2), Extended « 1st Round » 63 (3), Fleer Ultra 62 (2), Parkhurst 46 (2),
    Population Count 32 (2), Game Dated Moments 26 (1), Rookie Class 17 (2). En tout 74 cartes exactes de 5 ventes PSA 10 ou
    plus qu'on ne range pas, dont 59 à 60 $ et plus. PAS FAIT : c'est le décodeur (`cartes_match`), partagé avec les comps et
    les tendances → à faire avec des tests avant / après sur nos archives, et il faudra leurs recherches raw (crédits).
  FAIT (p111) : `a_grader._etiquette(titre, joueur)` + dans `analyser` : un titre PSA 10 / 9 avec une année, un numéro, un seul
  joueur, pas de /N et AUCUN mot distinctif est rangé dans la Young Guns (ou sa parallèle nommée : Canvas, Outburst) du même
  joueur, de la même saison et du même numéro — seulement si cette carte a déjà `NUM_MIN` (5) ventes qui disent ce numéro,
  `NUM_NOTE_MIN` (3) ventes normales de la même note, et si le prix est de 0,4 à 2,5 fois leur médiane. Jamais pour une raw.
  `VERSION = 3`. CONTRÔLÉ sur le fichier : 1 055 titres « étiquette » vus, 434 rangés (232 PSA 10, 202 PSA 9), 512 sans Young
  Guns à ce numéro (cartes de base, #743, Star Rookies : laissées dehors), 104 « carte trop peu vendue », 5 « prix trop
  différent » ; prix / médiane de la carte visée : médiane 1,00, de 0,82 à 1,29 pour 80 % d'entre eux. Couverture PSA 10
  (avec nos archives) : 70 % → 72 % ; liste : 171 → 173 cartes (87 Young Guns, 43 variantes de Young Guns, 43 autres sortes).
  Journal : « A grader : titres « etiquette PSA » (sans le nom de la sorte) : vues N, rangees M, … ».
- **26 nov, 17 h 12 (capture du Radar, après « Save » dans les Filtres) : « ça enlève la première slab pour mettre la loading bar,
  c'est pas très beau ; aucune slab, avec un petit SlabCoach qui load ; quand il a fini de loader, tout apparaît »** → CAUSE : la
  grille était vidée pour la barre, mais `suiteDeals` (les 30 cartes suivantes de l'ANCIENNE liste, quand on approche du bas)
  les reposait aussitôt à côté. FAIT (p111) : `S.dealsReste = []` + `S.obsDeals.disconnect()` avant de vider ; `attenteSC(texte)`
  (classe `sc-att`, `grid-column:1 / -1`) : le logo SlabCoach animé au centre, la barre mince et son pourcentage dessous, aucune
  carte. Aperçu : `/home/claude/vue/attente.py`. Test : `tests/test_attente_radar.py`.
- **26 nov, 17 h 26 (McDavid « Electric Soul » #ES-8 notée C) : « c'est une SSP, c'est écrit dans les comps mais on devrait le
  savoir, c'est pas une note de C »** → la note vient du barème (`bareme_iq.sorte`) ; sa liste `SSP` (inserts MESURÉS le 18 nov)
  ne connaissait pas l'insert de la Série 1 2026-27. MESURÉ sur la copie de nos archives : 14 ventes, ×6,4 le prix médian du même
  joueur (McDavid 349 à 448 $), 9 titres sur 14 disent SSP / case hit / 1:2 880. FAIT (p111) : `|\belectric soul\b` dans `SSP` →
  A- brute (85 pour McDavid), A+ en PSA 10 ; test dans `tests/test_bareme_iq.py`. PAS FAIT (proposé) : le savoir TOUT SEUL pour le
  prochain insert — quand la plupart des comps d'une annonce disent SSP, la traiter en SSP (il faut passer les titres des comps
  jusqu'à la note : `deals` → `score_slab`). Le Radar « Mes cibles » garde ses notes jusqu'à 6 h (clé « score-v9 » pas changée).
- **26 nov, 17 h 28 (Filtres) : « incapable de réduire ou augmenter le petit point à 20 $ […] il est comme jammé là »** → CAUSE
  REJOUÉE (`/home/claude/vue/curseur.py`, vrais gestes tactiles) : le verrou de défilement des feuilles (`touchmove` +
  `preventDefault` quand rien ne défile sous le doigt) ; depuis que la feuille des Filtres tient dans l'écran, plus rien n'y
  défile, donc le geste du curseur était annulé aussi. FAIT (p111) : `if (t.closest('input[type=range]')) return;` avant
  l'annulation. Avant : 20 → 20 ; après : 20 → 250 en glissant au milieu.
- **26 nov, 17 h 31 (capture : « Deals 80 », « 80 » rouge sur l'onglet, une quarantaine de cartes) : « ça dit 80 deals […] la
  pastille disparaît quand on clique sur l'onglet, c'est supposé être une notification […] que ce soit cohérent »** → CAUSE : le
  nombre était le compte du SERVEUR (`d.n`), pris AVANT la note SlabIQ minimum des Filtres (les cartes sans note ou sous la note
  sont cachées par l'app). FAIT (p111), `source/src_app.html` :
  - `dealsMontres(d, F, pf)` (la grille), `nAff` = deals + encans suivis montrés → l'onglet « Deals N », `d.n = nAff`
    (« N cachées » = total − montrées), `nbDealsGarde(n)` (`lr_radar_n` : le dernier nombre VU, pour l'accueil) ;
  - `RADAR_VUS` (`lr_radar_vus`, 2 000 à 3 000 numéros d'annonce), `radarListe(ids[, accueil])`, `pastilleRadar()` : la pastille
    rouge = les cartes du Radar de la personne PAS encore vues ; sur le Radar (Watchlist comprise) elle est cachée et tout ce
    qu'on connaît est marqué vu ; `route()` l'appelle : elle part au toucher de l'onglet ;
  - `verifierRadar()` (admin / Platine seulement, à l'accueil, au plus aux 10 minutes) relit `deals_liste(F)` en fond avec les
    MÊMES filtres : la pastille et la tuile de l'accueil disent le nombre que le Radar montrera. JAMAIS pour le Radar « Mes
    cibles » (`mes_deals` refait des dizaines de recherches eBay) : pour Pro / Gratuit la pastille compte les cartes pas encore
    vues parmi celles que l'accueil montre déjà (`a.deals`, 24 au plus) et celles du dernier Radar chargé.
  LIMITE DITE À MATHIEU : en Pro / Gratuit la pastille ne peut pas annoncer plus que les 24 cartes de l'accueil sans relancer
  le Radar en fond (coût eBay) ; à décider après avoir mesuré ce coût.
  Aperçus : `/home/claude/vue/pastille.py` (deals : accueil 6 → Radar « 6 », 6 cartes, pastille partie → 2 nouvelles : « 2 » →
  un toucher : partie) et `pastille_pub.py` (Mes cibles). Test : `tests/test_pastille_radar.py` (la logique exécutée par node).
  ELECTRIC SOUL ET LE GARDE-FOU DU SITE : changer `bareme_iq` change l'empreinte de SlabIQ → `tests/test_site_a_jour.py` échoue
  tant que les tests publiés ne sont pas refaits. REFAITS (18 h 05, `outils/tests_site.py /mnt/user-data/uploads/
  ventes_hockey__6__tsv.gz --ecrire`, 9 min, 691 901 ventes) : SEULE l'empreinte change (2fdb41790cb59bca → a7da798a8f682c3c) ;
  aucun chiffre publié ne bouge, `site_slabiq.html` et `site_accueil.html` identiques octet pour octet.
- **26 nov, 17 h 48 (Watchlist, « Ma mise max ») : « on voit plus la zone de texte quand on clique pour changer le prix »** → le
  clavier de l'iPhone se pose par-dessus le bas de l'écran, où la fenêtre est collée ; l'app ne lisait jamais la hauteur du
  clavier. FAIT (p111) : `hautClavier(hEcran, hVisible, haut)` + `visualViewport` (`resize`, `scroll`) → `--clavier` et la classe
  `clavier` sur `<html>` ; `.fond-feuille{padding-bottom:var(--clavier)}`, la feuille tient dans ce qui reste. SIMULÉ seulement
  (clavier de 336 px : champ et bouton au-dessus, `/home/claude/vue/clavier.py`) : À CONFIRMER SUR SON iPHONE.
  Test : `tests/test_clavier_feuille.py`.
- **26 nov, 17 h 54 : « pour le Radar, ajoute une section pour sélectionner les vendeurs avec lesquels l'utilisateur peut aller en
  cueillette […] notre app doit absolument lui proposer le vendeur (il commence à taper, la proposition sort en dessous) »** →
  PAS COMMENCÉ. Question posée (18 h 06) parce que ça touche le calcul : A) l'envoi sort du calcul (mise max et profit),
  B) une pastille « Cueillette » seulement, C) les deux. Déjà là : la liste des vendeurs suivis (`deals.vendeurs_suivis()`,
  `Api.deals_vendeurs_liste`), le champ `vendeur` de chaque annonce. Attendre sa réponse.
- **26 nov, 18 h 42 : « ton test, pour voir si ça fait du sens […] est-ce que ça passe bien ? »** → PREMIER TEST SUR LE PASSÉ de
  « À grader » (`/tmp/psa_scripts/passe.py`, fichier PSA + copie des archives, pas gardé) : la liste faite le 27 septembre avec
  les ventes du 29 juillet au 27 septembre (60 jours), comparée aux ventes des 60 jours SUIVANTS (carte achetée raw au prix
  d'avant, revendue PSA 10 au prix d'après). 66 cartes dans la liste, 59 retrouvées avec assez de ventes. Rendement annoncé
  ×2,30 (médiane), obtenu ×2,40 ; écart médian −2 % ; 43 sur 59 à moins de 20 % (8 plus bas, 8 plus haut) ; 55 des 57 annoncées
  rentables le sont encore ; les 20 premières : ×3,94 annoncé, ×3,45 obtenu, 20 sur 20 encore à ×2 et plus ; corrélation des
  rangs 0,83 ; prix d'après / d'avant : PSA 10 0,98, PSA 9 0,97, raw 0,98. LIMITES : une seule période (automne 2026), 59
  cartes, et toujours « SI elle revient 10 » : la part de 10 n'est pas connue (pas de population PSA). À refaire sur le serveur,
  automatiquement, avant d'ouvrir la liste au Pro.
- **Demandé pour demain (21 h 02)** : « améliore SlabIQ et refais nos tests avec les nouvelles data une fois obtenues ; tu devrais
  aller chercher tout automatiquement » → refaire les tests sur les ventes de la collecte de 3 ans ; SlabIQ ne change que si le test
  le prouve ; le test publié sur le site doit tourner seul sur le serveur (tâche `g_c_auto`), sans export à la main.

## 26 nov 2026, soir (p112) : collecte PSA 12 mois + 500 joueurs, fausses raw, menus, banc des comps

- **Collecte PSA étendue (18 h 50, « besoin de plus de data […] au moins entre 500 et 1 000 » ; son choix : « 12 mois + 500
  joueurs »)** : `banque_psa.JOURS` 120 → 365, `JOUEURS_N` 200 → 500, `VERSION_PLAN = 2` (colonne `version` de `collecte`).
  Relancer une collecte finie avec l'ancien plan l'ÉTEND (`etendre_plan`) : chaque recherche finie reçoit seulement la tranche
  d'avant (de 12 mois à la plus vieille vente reçue, `recu_min`, sinon à son ancien début) ; pas celles qui ramènent d'autres
  joueurs (« cam york » : 1 480 ventes de baseball) ni une raw arrêtée par ses pages ; les joueurs 201-500 entrent sur 12 mois ;
  la phase 2 est replanifiée. Une recherche s'arrête après 2 pages de suite où moins de 15 % des ventes nomment le joueur
  (« autres joueurs »). Elle ne part jamais seule : la fiche Admin › Données PSA montre un bandeau « À étendre ».
  Estimation sur le fichier : 4 500 à 6 000 crédits de plus. `tests/test_banque_psa_etendre.py`.
- **`a_grader` VERSION 4** : `JOURS = 365`, `FENETRES = (60, 120)` : la période la plus récente où la carte se mesure (60 jours,
  sinon 120, sinon 12 mois) ; la fiche dit sa vraie période. `_nomme` : le prénom puis le nom côte à côte (« Cam Schlittler New
  York Yankees » n'est plus Cam York). Mesuré ici avec le fichier + 12 mois de nos archives : 176 → 288 cartes (133 sur 12 mois).
- **Fausses raw (19 h 13, la fiche Dylan Larkin Canvas, raw 152 $ / PSA 10 131 $ : « impossible, une raw ne se vend jamais plus
  chère qu'une PSA 10 »)** : 3 « raw » sur 5 portaient le titre automatique d'eBay sans note (des gradées). `_meme_periode` jette
  toute « raw » au prix médian de la PSA 10 ou plus ; s'il reste moins de 5 vraies raw, la carte sort (« raw melangee a des
  gradees »). Journal : « A grader : N ventes « raw » au prix de la PSA 10 jetees ».
- **Menus déroulants (19 h 22, texte blanc sur fond blanc à l'ordi)** : règle globale `select{color-scheme:dark}` + options
  sombres. `tests/test_menus_lisibles.py`.
- **Comps (19 h 16 – 19 h 20, Josh Doan Violet Pixels /65 annoncée 128 $ alors que 25-26 $ en novembre ; Porter Martone Auto
  Patch /175 annoncée 356 $ alors que 83-87 $ : « c'est inacceptable »)**. Reproduit sur la copie des archives : (1) les ventes
  récentes sont dans nos archives mais sous d'autres recherches (« josh doan rookie auto », « porter martone ») ; la fiche ne lit
  que la recherche de la carte ; (2) le tri rejette « autre année » (2024 / 2024-25 / 2025 / 2025-26 pour la même carte Update)
  et « autre numéro » (#20 vs #59) ; (3) `mediane_robuste` jette une vente sous le tiers de la médiane.
  **Banc (1 500 ventes récentes cachées, `/tmp/banc2`)** : règle en place : 25 % de couverture, 54 % à ± 25 %, trop haut ×1,5 :
  9,7 %, ×2 : 3 %. Les trois corrections proposées NE passent PAS le banc : « la dernière vente basse fixe la valeur » : 50 % à
  ± 25 %, et quand la vente d'avant était sous la moitié, la suivante REMONTE (trop bas 92 % des fois) ; « toutes les ventes du
  joueur » : 49 % à ± 25 %, trop haut 11,3 % ; tri assoupli : n'ajoute des ventes qu'à 19 cartes sur 1 500, pas plus juste.
  Rien de cela n'est livré. À l'essai : plafonner à la dernière vente du MÊME titre exact (le même vendeur qui remet la carte).
- **À faire, demandé ce soir** : section admin simplifiée, style iOS, couleurs de l'accueil, données rafraîchies (19 h 10 – 19 h 11) ;
  layout « Worth grading » (19 h 25) ; vendeurs en cueillette dans les filtres du Radar, port à 0 $ pour eux (17 h 54, confirmé
  19 h 24) ; Small Business Program d'Apple pas encore fait (19 h 08) ; APNs dans Render : fait.
- **Cueillette locale dans les filtres du Radar (p113 ; demandé 17 h 54, confirmé 19 h 24 : « aucun port pour les vendeurs que
  l'utilisateur va sélectionner […] donc meilleure marge de profit »)** : le calcul existait depuis le 30 oct (`Api._ramasser` :
  port à 0 $, total et mise max sans livraison ; Réglages › Mes deals › « Je ramasse sur place »). Il se choisit maintenant dans
  la feuille Filtres : un groupe `#rv-g` (pastilles `#rv-l`, champ `#rv-in`, propositions `#rv-s` SOUS le champ). On ne peut pas
  écrire un nom libre : seul un vendeur proposé s'ajoute (`vendeursProposes` : vendeurs suivis + vendeurs des annonces du Radar ;
  début du nom d'abord, 4 au plus ; Entrée prend la 1re proposition). « Appliquer » appelle `deals_ramassage` seulement si la liste
  change ; « Réinitialiser » n'y touche pas. Mesuré : la feuille tient sans défiler à 393 × 852 (649 px, 738 px avec 2
  propositions) et à l'ordi. `tests/test_cueillette_filtres.py`. Suite complète : 311 fichiers, 0 échec.
- **Règle D des comps (proposée, PAS livrée, attend son oui)** : quand le même titre exact s'est déjà vendu dans les 60 jours, la
  valeur ne dépasse pas cette vente. Banc (2 500 ventes cachées, 323 cas) : trop haut ×1,5 : 6,2 % → 3,8 % ; à ± 25 % : 57 % → 53 %.
- **Règle « même titre » des comps, LIVRÉE (p114 ; son oui à 20 h 03 : « mets une règle pour ne plus que ça arrive »)** :
  `deals.plafonner_meme_titre` : quand le même titre exact que l'annonce s'est déjà vendu dans les 60 jours (nos archives du
  joueur, toutes recherches : `q` commence par le nom du joueur ; mémoire 30 min par joueur, `_MEME`), la valeur ne dépasse pas
  cette vente, qui passe en tête des ventes montrées (`meme: True`). Branchée dans `valeur_annonce`, `valeur_ou_saison`, les deux
  chaînes de secours du chasseur et la fiche d'annonce (`lockerroom.py`, après `vm`). La fiche écrit « le même titre s'est vendu
  83 $ le 19 nov ». Un plafond, jamais un plancher ; base occupée : la règle se tait. Vérifié sur la copie des archives : Martone
  373 $ → 82,88 $ ; Doan 127,97 $ → 25,99 $. `tests/test_meme_titre.py`.
- **Bouton des filtres mort à l'ordi après « Appliquer » (20 h 12)** : au 2e dessin du Radar, `brancherRondsDeals` posait le clic
  sur l'ANCIEN `#dr-fil` (encore dans l'en-tête), puis `rangerRecherche` retirait l'ancienne barre. Maintenant `rangerRecherche()`
  AVANT `brancherRondsDeals()`. Leçon : rejouer avec de VRAIS clics (`pg.click`), pas en appelant la fonction.
- **Cueillette, suite (20 h 11 – 20 h 12)** : les propositions ne passent plus sous « Appliquer » (`scrollIntoView` +
  `scroll-margin-bottom`) ; pastilles pleines lilas ; `deals_vendeurs_liste` renvoie `proposes` (suivis + `VENDEURS_DEFAUT` +
  `RAMASSAGE_DEFAUT` + vendeurs des annonces du Radar) : CF31 n'était pas dans la liste réglée en ligne.
- **Palette de l'accueil (relevée dans le navigateur)** : les couleurs système d'iOS : bleu #0A84FF (Radar), vert #30D158
  (Profit), orange #FF9F0A (Inventaire), rose #FF375F (Tendances), mauve #BF5AF2 (Breaks), cyan #64D2FF (À faire) ; recette : halo
  radial 34 % dans le coin + dégradé 24 % → 10 % + contour 48 %.
- **Admin aux couleurs de l'accueil, simplifié (p115 ; 19 h 10 – 19 h 11, « go pour admin aussi » à 20 h 03)** : un seul bloc CSS, le
  DERNIER du style (« L'admin prend la PALETTE DE L'ACCUEIL ») : `.ceo{--i-vert … --i-cyan}` ; les tuiles de chiffres
  (`.ceo-kpis`, `.adm-kpi2`) et les tuiles « Outils admin » (`.adm-grille2 > .adm-tu`) prennent la recette de l'accueil, une
  couleur par tuile ; libellés en minuscules ; en-têtes de carte sans rayures, avec un point de couleur ; la liste « À faire »
  sans l'étiquette répétée (la pastille du numéro porte l'urgence). `tests/test_admin_couleurs.py`.
- **« Worth grading » en tuiles (19 h 25)** : `ligneG` + `etatG` : `ag-ok` vert (rentable même en 9), `ag-seu` orange (il faut une
  part de 10), `ag-per` rose (perd même en 10), `ag-inc` bleu (PSA 9 pas mesurée). Vu en feuille (ordi et 393 × 852) ; PAS vu dans
  le panneau Tendances lui-même (pas de données locales pour cet onglet) : à regarder en ligne.
- **Tâches du tableau à jour (19 h 11 : « refresh les données »)** : `SEMIS["apple_26nov"]` (TestFlight ; captures + fiche +
  envoi ; Small Business Program) et `CLOS["clos_apple_26nov"]` (`ap_build` fait, `ap_soumettre` remplacée). 26 tâches ouvertes
  (18 à lui, 8 à Claude), comme après le ménage du 23 nov.
- **Suite complète, 20 h 50 : 313 fichiers, 0 échec.**
- **À faire (20 h 46, capture de la fiche d'annonce à l'ordi, 1377 × 841)** : « devrait pas avoir de scroll bar » : la fiche doit
  tenir sans défiler (les tuiles Joueur / Vendeur étaient coupées).

## 26 nov 2026, 21 h 18 – 22 h (p116) : les 3 règles des comps (son « oui » à 21 h 21)

- **Ce qu'il a montré (21 h 18)** : la Matvei Michkov Credentials Debut Ticket Access Auto /99 (encan SUIVI chez Savage) : « Sells for
  $127 », mise max 70 $, profit +24 $, sur 8 ventes de février à août (la plus récente : 24 août) ; eBay montrait 94 $ (21 oct) et
  71 $ + 22 $ de port (9 nov) : « explique-moi où est le profit ». La Gabe Perreault Ice Premieres Patch /25 : mise max 31 $ quand
  nous n'avions qu'UNE vraie vente (64 $, 24 sept), montrée deux fois.
- **Pourquoi** : la règle de fraîcheur du 18 nov (`JOURS_FRAIS = 45`) ne vivait que dans le chasseur (`_juger0`) ; ni les encans
  suivis (`_noter_suivi`), ni la fiche, ni la watchlist ne l'appliquaient. Et la fiche ne lit que la recherche de la carte.
- **Règle 1, fraîcheur** (`deals.fraiche`, dans `valeur_ou_saison` et à la fin de la fiche) : une valeur dite SÛRE (source
  `vendues` / `echange`) sans vente de 45 jours ou moins n'est plus une valeur : ni mise max ni profit ; la fiche écrit « Prix à
  vérifier · dernière vente il y a N jours : pas de mise max » (`ventes_perimees`). GARDENT leurs règles (ses décisions, avec
  leur rabais de prudence) : les valeurs « Estimé » (autre saison 7 nov, vente unique d'une carte rare 14 nov, Luke Hughes 16 nov,
  autre note, similaire) et les 2 ventes d'un an d'une carte rare à la plus basse −10 % (Nazar, 7 nov). À lui dire.
- **Règle 2, recherche vieille** (`deals.avec_ventes_du_joueur`, dans `_valeur_annonce0` et la fiche) : quand la recherche de la
  carte n'a aucune vente depuis 30 jours (`RECHERCHE_VIEILLE_J`), nos autres ventes de la même carte (archives du joueur, 90 jours,
  même tri `cartes_match`), plus récentes que sa dernière, s'y ajoutent. `_archives_joueur` : mémoire 30 min, 250 joueurs au plus.
- **Règle 3, une vente une fois** (`deals.sans_doublons`, `cle_vente`) : le même numero d'item eBay (dans le lien), ou le même
  titre vendu le même jour à 3 % près. Dans `memes_ventes`, `_revalider_un`, `_rejuger` et la fiche.
- **Vérifié sur la copie des archives, la recherche de la carte en entrée** : Michkov 127,23 $ → 82,69 $ (mise max sans port
  69,94 $ → 44,58 $) ; Martone 373 $ → 82,88 $ ; Doan 127,97 $ → 25,99 $ (source « approx », plafonnée par le même titre) ;
  Perreault : plus de « 2 ventes » (valeur_annonce None), estimation 22 $.
- **Banc, la limite avouée** : le banc du soir tirait des cartes dont la recherche venait d'être relue. Refait en séparant :
  dernière vente ≤ 30 jours : 9 % de valeurs 1,5× trop hautes ; > 30 jours : 21 % (24 cas seulement) ; avec les ventes du joueur
  ajoutées : 19 % : c'est la fraîcheur (règle 1) qui protège.
- **Bouton des filtres « encore mort » (21 h 24)** : son onglet datait de 20 h 38, le correctif est arrivé à 20 h 52 (journal
  Render : aucun « GET / » de son Chrome après le déploiement). L'app ne se met pas à jour seule dans un onglet ouvert : Ctrl+F5.
  À FAIRE : prévenir l'utilisateur quand une nouvelle version est en ligne (ou recharger au retour sur l'onglet).
- **À faire, demandé à 21 h 26** : l'onglet Tendances › Cards ne montre que des Young Guns (6 sortes) : « ça fait boboche, on dirait
  qu'on bug ou on est incomplet » : mesurer d'autres sortes (O-Pee-Chee Platinum, SPx, Credentials, Allure…) depuis nos archives.
- **Collecte PSA relancée par lui à 21 h 40** (501 joueurs, 365 jours, 1 221 recherches, plafond laissé à 10 000).
- `tests/test_comps_fraiches.py`. Suite complète, 22 h : 314 fichiers, 0 échec.
- **p116 poussé par Claude à 21 h 54 (commit 76bfb47 ; son mot à 21 h 50 : « push quand t'es prêt »)**, par GitHub Desktop (PC
  déverrouillé). En ligne à 21 h 56. Journal au démarrage : « Limite quotidienne d'appels eBay presque atteinte : reprise
  automatique demain » (Deals fin proche et prix fixes en pause) : le chasseur ne relit plus eBay ce soir.
- **Watchlist : les encans gagnés sont marqués (p117 ; 21 h 50 : « devrait être marqué celle qu'on gagne »)** :
  `Api._achats_par_item()` (table `achats_ebay`) ; `watchlist.liste` pose `gagne` et `paye` (seulement si l'achat est en $ CA) sur
  un encan TERMINÉ dont le numéro d'annonce est dans les achats du compte ; les gagnés d'abord dans « Ended ». Écran : pastille
  verte « Gagnée », « Gagnée · payé 25 $ » à la place de « on le cherche… ». L'achat arrive avec la synchro eBay : une carte gagnée
  à l'instant peut rester « Terminé » jusque-là. `tests/test_watchlist_gagnee.py`. Suite : 315 fichiers, 0 échec.

## 27 nov 2026, matin (p118) : l'onglet Cartes des Tendances ne montre plus seulement des Young Guns

- **Demande (26 nov, 21 h 26, capture ; « oui go » le 27 à 7 h 48)** : « juste des Young Guns, ça fait boboche, on dirait qu'on bug
  ou on est incomplet ».
- **Mesure (copie des archives du 26, 130 jours)** : la mesure suivait la RECHERCHE de chaque vente : 172 cartes mesurées, 154
  Young Guns ; hors Young Guns, 65 cartes mesurables, éparpillées. Rangées par leur TITRE (`a_grader.classer`) : bien plus.
- **Fait** : `tendance_sortes.cartes_des_titres` (un joueur connu à la fois : ses recherches, `q` commence par son nom ; chaque
  vente une fois ; prix ≥ 12 $ sauf Young Guns ; la numérotation reste dans le nom : « future watch auto /999 » ; raw, PSA 10 et
  PSA 9 à part) et `ajouter_titres` (seulement les cartes que les recherches n'ont PAS déjà ; « upper deck young guns canvas » =
  « young guns canvas »). Branché dans `calculer` ; si la lecture des titres plante, les recherches seules restent. `a_relire`
  ne reçoit que les vraies recherches (jamais de crédits pour un nom de carte lu dans un titre). `CARTES_MIN` 5 → 3.
- **Résultat ici** : 172 → 563 cartes mesurées ; sortes annoncées 2 → 17 (Future Watch SP Authentic Auto /999 : 61 cartes, /599 :
  16 ; Credentials Debut Ticket Auto /199, Clear Cut Dazzlers Auto, Clear Cut Canvas, Artifacts Ruby /499, O-Pee-Chee Platinum
  Rainbow Retro ; Young Guns Canvas 66, Outburst 32, Renewed…) ; cartes en hausse / baisse 50 → 87, dont 17 hors Young Guns. Les
  cartes déjà mesurées par leur recherche gardent le même pourcentage. Coût : 128 à 140 s, ~170 Mo au plus haut ici (aux 3 jours).
  La réalité reste : le hockey se vend surtout en Young Guns ; O-Pee-Chee Platinum, SPx, Allure n'ont pas assez de cartes à 20 $
  et plus vendues 4 fois dans chaque période.
- **À vérifier en ligne** : la ligne « Tendance des sortes : N cartes lues dans les titres, en plus des M recherches (T s) » au
  prochain calcul (aux 3 jours ; `calculer_si_besoin`) et la mémoire du serveur à ce moment-là.
- `tests/test_tendance_titres.py`, `tests/test_tendance_sortes.py` (seuil de 3). Suite : 316 fichiers, 0 échec.
- `tendance_sortes.FORMAT` 2 → 3 : le fichier d'avant est refait au premier tour après le déploiement (pas dans 3 jours).
- **p118 poussé par lui le 27 nov à 9 h 55 (commit 662846c), en ligne à 9 h 57.** Premier calcul en ligne (journal, 10 h 07) :
  « 987 cartes lues dans les titres, en plus des 5880 recherches (278 s) » ; « 490 cartes mesurees (21 en hausse, 70 en baisse
  dans les listes), 24 sortes mesurees » (avant : 262 cartes, 6 sortes). Aucune alerte de mémoire dans le journal.
- **Nouveau fichier de la collecte PSA (27 nov, 9 h 56, `psa_ventes_1.tsv.gz`)** : 125 230 ventes (avant : 31 485), 1 388
  recherches, 461 joueurs, du 27 nov 2025 au 27 nov 2026 ; phase 1 : 862 recherches / 59 363 ventes ; raw : 526 / 65 867.
  Liste « À grader » refaite ici (fichier + 12 mois de la copie des archives du 26) : **495 cartes** (avant 176) : 119 sur 60
  jours, 91 sur 120, 285 sur 12 mois ; 119 fausses « raw » jetées ; PSA 10 rangées : 75 % (6 567 ventes d'une sorte pas reconnue) ;
  dans les 200 premières : 91 Young Guns, 34 variantes, 75 autres sortes, 97 joueurs.
- **Test sur l'historique, 3 dates (27 mars, 27 juin, 27 sept ; la liste faite avec les ventes d'avant, vérifiée sur les 60 jours
  d'après)** : 188 cartes suivies ; écart médian obtenu / annoncé : 0 % ; à 20 % près : 131 (69 %) ; annoncées rentables encore
  rentables : 180 / 182 ; les 20 premières : encore ×2 et plus 60 fois sur 60 ; corrélation des rangs 0,90 / 0,95 / 0,77.
  Limite : seules les cartes assez vendues dans les 60 jours suivants sont suivies ; des cartes mesurées sur 12 mois, 23 seulement.

## p119 — 27 nov 2026, matin : fiche d'annonce à l'ordi sans défiler, nouvelle version qui se recharge seule, barre des Tendances fixe
- **Fiche d'une annonce à l'ordi (sa capture de Yurov, 1377 × 841 : « devrait pas avoir de scroll bar »)**. Avant : photo de 600 px
  avec du vide dessous et tout le reste empilé à droite (306 px de trop dans le cas plein). Maintenant (≥ 1000 px de large) :
  à gauche la photo, [autres annonces], le bouton eBay, Joueur / Vendeur, les liens ; à droite l'info. Gabarit : `.fb-dr` (info)
  + nouveau `.fb-ac` (actions) ; au téléphone les deux sont `display:contents` (même ordre, mêmes espaces : mesuré). Les photos
  des ventes sont le seul bloc qui cède (118 → 44 px) ; « Pourquoi SlabIQ dit ça » enlevé comme au téléphone ; « Grader ? » et
  « Tu l'as achetée » sur une rangée ; les autres annonces s'ouvrent par-dessus la photo ; plus aucune barre (dernier recours :
  la colonne de droite défile à la roulette). **Fiche Pro (publique)** : gardait sa forme de téléphone (560 px) et défilait de
  81 à 176 px : deux colonnes aussi, mêmes blocs, aucun prix de plus. Mesuré (vrai navigateur, vrais clics) : 8 tailles de
  1024 × 640 à 1920 × 1080, FR et EN, cas plein et simple : 0 px de trop (scripts `/home/claude/vue/fiche_ordi.py`,
  `fiche_pro_ordi.py`, `fiche_tel.py`). Test : `tests/test_fiche_ordi.py`.
- **Nouvelle version en ligne : la page ouverte se recharge SEULE** (son « il bug encore » du 26 : onglet ouvert avant la mise en
  ligne). Serveur (`server.py`) : `_charger_app` écrit l'empreinte de la page (celle de l'ETag) dans `<meta name="sc-v">` et
  `_version_app` la renvoie dans l'en-tête `X-App-V` de chaque réponse (fichier regardé une fois aux 5 s). App : `VER`, `verVue`
  (chaque réponse de l'API), `verConfirmer` (15 s plus tard, sur `/sante`), `verMaj` (relit `/sante` juste avant, puis
  `location.reload()`). Moments sûrs : changement d'écran, retour sur l'onglet, 30 s sans toucher. Jamais pendant : saisie, champ
  rempli, fiche / feuille / fenêtre ouverte, #vendre, photo, vidéo, envoi en cours. Jamais en boucle : 1 fois aux 10 min, 2 fois
  au plus par version, rien si sessionStorage est refusé. Après : toast « Nouvelle version installée », même écran, même hauteur.
  Testé dans un vrai navigateur (`/home/claude/vue/version.py`) : saisie 45 s → rien ; repos → rechargée en 33 s ; 2e version tout
  de suite → rien ; 10 min plus tard au changement d'écran → rechargée. Test : `tests/test_nouvelle_version.py`
  (`test_revue_12nov.py` ajusté : la page servie = le fichier + la balise remplie). **Limite : les onglets ouverts AVANT p119
  n'ont pas ce code : un dernier Ctrl+F5 (ou fermer / rouvrir l'app), puis plus jamais.**
- **Tendances : la barre Players | Cards | To grade changeait de taille (ses 2 captures de 10 h 40)**. Cause : `ajusterTiq`
  posait `tiq-serre` / `tiq-court` quand la page Joueurs débordait, et ces classes serraient aussi la barre (6 px), les pastilles
  et le titre, dans cet onglet-là seulement. Règle : l'en-tête est identique dans les 3 onglets ; seules les listes cèdent.
  `tiq-serre` ne touche plus que les rangées ; `tiq-court` n'existe plus ; l'en-tête serré des petits écrans (≤ 700 px de haut) est
  une règle CSS, donc pareil dans les 3 onglets ; à ces tailles les pastilles « en feu… » sont sur une rangée qui glisse.
  Mesuré (vrais clics, 6 écrans, FR / EN, `/home/claude/vue/barre.py`) : la barre ne bouge plus d'un pixel ; 375 × 667 tient dans
  les 3 onglets (avant : 31 px de trop dans Joueurs). 320 × 568 déborde encore (déjà le cas). Test : `tests/test_tendances_barre.py`.
- À savoir : sur son iPhone la page Joueurs se croit trop haute de ~21 px à cause de la réserve du bas (24 + 96 px pour une
  barre de 78) : c'est ce qui cache la note et serre les rangées alors qu'il reste de la place. Pas touché (à voir avec lui).

## p120 — 27 nov 2026, 11 h 40 : la pastille « À grader » (Radar, inventaire, Tendances, fiche)
- Sa demande (11 h 24) : « il faut vraiment, mais vraiment que ce soit très, très simple pour le end user de comprendre rapidement
  qu'est-ce qui est à grader ou non » ; « on peut même mettre cette pastille-là dans les cartes en inventaire, pas encore sur eBay,
  pour que la personne décide si elle l'affiche non gradée ou l'envoie grader si elle est assez belle ». Son « Go » à 11 h 36.
- **UNE pastille verte pleine « À grader » / « Grade it »** : elle y est ou elle n'y est pas. Un toucher = la notification iOS
  avec une phrase (`agTexte`) : « Si elle revient PSA 10 : +X $ de profit. Même un 9 ne te fait pas perdre / Il suffit de 1 dix
  sur N pour ne pas perdre. Seulement si elle est belle. » Le toucher n'ouvre pas la fiche.
- **La règle (une seule, `a_grader.vaut_grader`)** : profit si 10 (`reste10`) ≥ `PASTILLE_PROFIT` 40 $ ET seuil ≤ `PASTILLE_SEUIL`
  0,25 (au plus 1 dix sur 4 pour ne pas perdre, calculé avec la vraie PSA 9) ; PSA 9 pas mesurée : rendement ≥ 3. Liste du 27 nov :
  207 cartes sur 495 (dans les 200 premières : 166). Aucune chance de 10 supposée.
- `a_grader.py` VERSION 5 : chaque carte a `grader` ; `index` (toutes les cartes mesurées, compactes, `ok` = pastille) ; `n_grader`.
  `mesure(titre, joueur)` / `pastille(titre, joueur)` : `classer` (raw seulement), même joueur + sorte + tirage, la saison et le
  numéro doivent concorder ; sans saison : seulement si une seule carte ; cache des titres ; 0,5 ms par titre (6 µs ensuite).
  Sur 6 000 vrais titres du fichier PSA : 582 pastilles, 0 sur un titre gradé. `pour_client(e, prix)`.
- **Où** (ADMIN seulement pour l'instant : la phrase a un montant) : Radar = `deals_liste` renvoie `a_grader` {item_id: pastille} À CÔTÉ
  des annonces (`_a_grader_de` ; jamais écrit dans les annonces partagées) → `S.agParId` → `pastillesCS` (en haut à gauche de la
  photo) ; inventaire = `inventaire_liste` met `ag` sur les cartes non gradées, pas vendues, pas sur eBay, pas en envoi ni en
  soumission → tuile slab (`isl-ag`, bas gauche de la photo) et vue slab (`sl-ag`) ; Tendances › To grade = seulement les cartes à
  pastille (`top_tendances`), la note dit « N cartes à grader sur M mesurées ».
- **La fiche « Grader ? » dit la même chose** : `carte_grader` consulte d'abord `a_grader.mesure` ; une carte mesurée → verdict
  « oui » (pastille) ou « non » avec la raison (moins de 40 $, trop risqué, PSA 9 pas mesurée). Les cartes PAS mesurées gardent
  l'ancien calcul (`grader.py`, chance de 10 estimée) : elles n'ont jamais de pastille ; leur « Oui » éventuel reste (à voir avec lui).
- Captures (390 × 844 FR / EN, 1377 × 841) : `/home/claude/vue/pastille_ag.py` ; fiche : `fiche_grd.py`. Test :
  `tests/test_pastille_grader.py` ; `test_a_grader.py` ajusté (version 5).
- Prochaine étape demandée (« Go ») : le modèle de prédiction (prix d'une carte dans 30 / 60 jours), avec champion et aspirant
  (l'aspirant roule en arrière, fige ses prédictions chaque jour, ne remplace le champion que s'il gagne sur les mêmes cartes ;
  piège : une mauvaise version doit être refusée ; l'ancien champion reprend si le nouveau faiblit).

## p121 — 27 nov 2026, midi : « Pas sûr » dans la fiche, les raw en vente sous une carte à grader, le modèle de prix (banc)
- **Fiche « Grader ? » (son « Oui go » de 12 h 06)** : une carte PAS mesurée par la liste ne dit plus « Oui » / « Peut-être » : verdict
  `incertain` → « Pas sûr · Pas assez de ventes PSA de cette carte pour être sûr. » (`carte_grader`, sauf avec un pré-grade photo de
  l'utilisateur, qui garde l'ancien calcul). Le « Non » quand même un 10 ne paie pas reste.
- **Admin seulement jusqu'à preuve** (son mot) : la pastille, la liste, les raw en vente et le modèle de prix.
- **Les raw en vente (12 h 23 : « des cartes à scroller de gauche à droite, comme les stories ; toutes les raw les moins chères à vendre en
  ce moment, en encan ou en vente directe »)** : dans la fenêtre d'une carte de Tendances › To grade, la rangée « En vente maintenant ·
  raw · la moins chère d'abord » (`agVente`, même rangée `fv-car` que les ventes de la fiche ; classe `agv`, PAS `ag-v` qui existe
  déjà pour « Grader ? » de l'inventaire). Serveur : `Api.a_grader_annonces(q, annee, num, serie)` : deux recherches eBay (prix fixe
  récents 200, encans qui finissent 100), `a_grader.classer` : MÊME carte et raw seulement ; encans finis, doublons dehors ; prix +
  port croissant ; 24 au plus ; cache 30 min (`_AG_ANN`). Un toucher ouvre l'annonce sur eBay. Prix en vert : sous la médiane raw.
- **Le modèle de prix (`modele_prix.py`, banc dans /tmp/modele/)** : 2 097 080 ventes lues (archives du 26 nov + fichier PSA), 789 073
  rangées par carte exacte et note (327 672 cartes-notes) ; table : 168 935 lignes (carte × note × lundi, mars 2024 → oct. 2026) ;
  cible à 30 j : 62 200 lignes, à 60 j : 48 854. Appris mois par mois sans jamais voir la suite (janv. 2025 → sept. 2026) :
  30 j : +2,3 % contre « ne bouge pas » (raw +3,4 % ; PSA 9 −2,5 % ; PSA 10 −2,2 %) ; 60 j : −2,1 %. Quand il annonce ≥ 10 % : le bon
  sens 65 % (30 j). Champion figé de janv. 2025 : −4,5 % (le marché change : il faut réapprendre).
  Champion / aspirant PAR SEGMENT (30/60 × raw/gradée), départ « ne bouge pas » partout, réserve qui reprend. Rejoué : avec
  300 prédictions / 1 % : le système faisait PIRE sur les gradées (−3 % et −7 %) ; avec **1 000 / 3 % (adopté)** : jamais pire nulle part,
  seul 30-raw pris (avril 2026) : +1,2 % sur toute la période, prouvé ; 67 % de bon sens sur 5 708 annonces ≥ 10 %. Piège (bruit) :
  refusé. Test : `tests/test_modele_prix.py`.
- **Pas encore sur le serveur** (prochaine étape) : le rangement des ventes par carte au fil de l'eau, la table du lundi, figer les
  prédictions de chaque version chaque semaine, la maturation, le tour, et une carte « Modèle de prix » dans l'admin.

## p122 — 27 nov 2026, 12 h 45 : « SlabIQ asks » ne clignote plus, « En feu » en vert ; VÉRIFICATION du marché des joueurs
- Accueil (sa capture de 12 h 40) : la tuile « SlabIQ asks » n'est dessinée que si le DERNIER compte connu (`iqqN`, localStorage
  `lr_iqq_n`) a des questions ; la réponse met le compte à jour (enlève la tuile si 0, la redessine si une question arrive).
  Mesuré : sans question, jamais visible (1re visite et retour) ; avec 3, présente dès le retour. Test : `tests/test_accueil_iqq.py`.
- « En feu » (12 h 42 : « nouvelle positive, on peut la confondre avec une négative à cause du rouge ») : vert partout (8 tables de
  pastilles, le compteur « 36 on fire » des Tendances, les « N pts » de la liste).
- **Vérification demandée (12 h 38 : « double puis triple vérifier les graphiques de prise de valeur ; des pommes avec des pommes »)**,
  sur les archives du 26 nov (1 555 245 ventes), même code (`marche_joueurs.point`, `_depuis`), deux façons de grouper les ventes :
  en ligne = `marche_cles.series` (la « sorte » : famille + note + tranche de tirage + saison) ; pommes avec pommes = la CARTE EXACTE et
  sa note (`a_grader.classer`). 271 joueurs comparables : corrélation des rangs 0,56 ; écart médian 9 points ; 54 joueurs à plus de
  20 points ; 9 en sens contraire. Le bruit d'un point à l'autre est le même (10,9 % contre 10,8 %).
  Pourquoi (détail de Bobrovsky, −59 % en ligne, −28 % carte par carte) : la sorte « young_guns|10|2010 » contenait ce mois-ci une
  « 2024 UD Young Guns Renewed YGR-37 PSA Auto 10 » à 62 $ (une autre carte) contre une année de vraies YG 2010 PSA 10 à 431 $ ;
  « young_guns|g|2010 » mélange une PSA 7 (33 $) et des PSA 9 ; « cup|r|2025 » prend un insert « Day with the Cup » pour The Cup.
  Evangelista (−34 % / −10 %) : « black_diamond|r|99|2023 » mélange des cartes différentes (7,75 $ contre 34 $). Fowler, Celebrini,
  Caufield, Knies, Chernyshov : les deux méthodes concordent. Le seuil actuel est aussi mince : 2 sortes et 6 ventes suffisent.
  Script : /tmp/verif/verif.py, detail.py. **Correctif proposé, pas fait (attend son mot)** : grouper par carte exacte (cache de
  classement des titres sur disque pour ne pas recalculer 1,5 M titres chaque jour), au moins 3 cartes et 8 ventes dans le mois.

## p123 — 27 nov 2026, 13 h 40 : la watchlist suit le ramassage et la fiche (la Heiskanen Shutter Speed /99)
- Ses captures (13 h 33) : fiche admin « mise max — / profit — » (une seule vente, 43 $ le 18 nov) ; watchlist « ta mise max 7 $,
  profit +14 $, au-dessus de ta mise max » ; « ça fait pas de sens sachant que j'ai coché le vendeur comme pick up local ».
  Les chiffres de la watchlist collent à une valeur de ~50 $ (gardée à l'ajout) avec 13 $ de port. La lecture refait déjà la mise
  max avec le ramassage (`_mises_a_jour`, depuis le 6 nov) : le port comptait donc parce que la ligne de la watchlist n'avait PAS le
  vendeur (l'ajout ne le reçoit pas toujours ; `_du_chasseur` ne le remplit que si le chasseur voit l'annonce), et la watchlist
  gardait une valeur que la fiche n'accepte plus (une seule vente).
- `deals_ramassage` appelle `watchlist._refaire_mises` (les mises gardées et leurs alertes suivent tout de suite).
- `annonce_detail` = `_annonce_detail0` + `_sync_watch` : la fiche COMPLÈTE (pas la rapide, ventes lues, pas en panne) est la référence :
  sans valeur sûre → `watchlist.sync_fiche` enlève la valeur et la mise max par défaut (une mise écrite à la main reste) ; le vendeur
  manquant est gardé (le ramassage en dépend).
- La fiche dit pourquoi : « une seule vente : pas assez pour une mise max » / « pas assez de ventes sûres pour une mise max ».
- Test : `tests/test_watchlist_ramassage.py`. Pas vu ses vraies données (le vendeur exact de l'annonce) : à confirmer sur son cell.

## p124 — 27 nov 2026, 14 h 10 : le marché des joueurs, carte exacte contre elle-même (son « Go » de 13 h 50)
- `ventes_cartes.py` (nouveau) : chaque titre (+ joueur) rangé UNE fois par `a_grader.classer` (carte exacte + note : raw, PSA 9,
  PSA 10 ; le reste : rien), gardé dans `DONNEES/ventes_cartes.sqlite` (clé : md5 du titre et du joueur ; `REGLE` qui change =
  tout relu). Mesuré à froid sur les archives du 26 nov : 698 joueurs en 284 s (avec les pauses), +156 Mo ; ensuite 8 s par jour
  (l'ancienne méthode : 143 s chaque jour).
- `marche_joueurs.series_cartes` remplace `marche_cles.series` dans `calculer` (un joueur à la fois ; la carte doit être celle du
  joueur ; même vente vue deux fois = une). VERSION 8. Seuils gardés à 2 cartes / 6 ventes : banc 3 / 8 → 148 joueurs et plus
  aucune règle d'achat prouvée ; 2 / 6 → 187 joueurs (l'ancienne méthode : 311), achat 49,5 % contre 20,3 % au hasard (23 paris),
  vente 66,7 % contre 44,7 % (54). L'ancien état reste affiché pendant que le nouveau se calcule (`lire` ne jette plus une
  version d'avant).
- Ce qui change à l'écran : Bobrovsky (−59 %) et Cam Ward (−64 %) sortent (pas assez de ventes de la même carte) ; Evangelista
  −34 % → −4 % ; Nemec −35 % → −50 % (vérifié carte par carte : sa Future Watch Auto 28 $ contre 56 $ sur l'année, sa Retro Auto
  11 $ contre 21 $, sa Young Guns stable) ; Bouchard +81 % (sa Young Guns 2018 : raw 64 $ contre 28 $, PSA 10 429 $ contre 275 $,
  PSA 9 102 $ contre 70 $ : les trois notes montent ensemble). Celebrini −13 → −10, Bedard −18 → −13, Fowler +51 → +53.
- Limite : la preuve reste mince pour certains joueurs (2 cartes de 2 ventes suffisent) ; la couverture baisse (187 joueurs contre
  311) parce que le décodeur ne reconnaît pas toutes les cartes. Tests : `tests/test_ventes_cartes.py` ; `test_marche_joueurs.py`
  ajusté (3 cartes, `series_cartes`). Scripts : /tmp/vj/run.py, run2.py, det.py, mem.py.
- La fiche de la Heiskanen (14 h 01, « pas réglé même après le push ? ») : c'est voulu (une seule vente → pas de mise max), la fiche
  le dit maintenant ; à lui de dire s'il veut une règle pour une seule vente.

## p125 — 27 nov 2026, 16 h 15 : premier calcul en ligne, pourquoi plus d'« À acheter », signaux de vente plus stricts
- En ligne (commit 0d0d5d8, poussé par moi à 15 h 18 sur son « Pousse ») : 1er calcul carte exacte à 15 h 22 → fini à 15 h 53
  (1 825 s, rangement de tous les titres une fois) : « 213 joueurs · acheter 0 (actif False) · vendre 10 ». Mémoire stable 2,7 Go.
- Pourquoi plus d'« À acheter » (banc local) : l'ancienne réussite (61 %, gain +19 %) venait en bonne partie du mélange (un « creux » =
  une carte moins chère tombée dans la sorte ; la « remontée » = le retour du mélange). Carte par carte, la meilleure règle passait de
  justesse (médiane −20 %, 3 mois : 49,5 % contre 20,3 %, gain net +6,0 % pour un minimum de 5 %, 23 paris) et passe sous la barre
  avec un jour de plus. Aucune règle d'achat = la réponse honnête ; la vérification quotidienne la remettra si les ventes la prouvent.
- Signaux de vente (son « oui » de 16 h 12) : `ECART_MIN = 0.15` : une règle ne compte (active et « Vends ») que si elle bat le hasard
  d'au moins 15 points (avant : la borne prudente au-dessus du hasard suffisait : 53 % contre 45 % donnait un « Vends »). Banc du 26 nov :
  8 « Vends » (Bouchard 83 % contre 40 %, Levi 67 % contre 45 %, Fowler et Brunet 63 %…), les règles à +10 % au-dessus de la normale
  sont parties. Test : `tests/test_ventes_cartes.py` (section 4).
- Sa question (16 h 12) « c'est pour notre algo de prédiction ? » : non, c'est le marché des joueurs (Tendances, À acheter / À vendre).
  Le modèle de prix (`modele_prix.py`) est à part, admin, pas encore sur le serveur ; même idée (une règle doit se prouver avant
  d'être montrée), et il utilisera la même base carte par carte (`ventes_cartes`).

## p126 — 27 nov 2026, 17 h : le modèle de prix, la série d'essais (son « fais le meilleur possible »)
- Nouvelles variables tirées des ventes seules (`VARIABLES2`) : `flambee` (14 j contre 90), `age_produit` (jours depuis la 1re vente
  de la sorte, même saison), `prime` (PSA 10 contre raw de la même carte), `rel_joueur` (la carte contre les autres du joueur),
  `j_pente2`, `s_pente2`. Pas de matchs : l'API de la LNH n'est pas joignable d'ici (à ajouter sur le serveur plus tard).
- Protocole : 96 versions (30 et 60 j) sur la période de DÉVELOPPEMENT (janv. 2025 → mars 2026), chaque mois appris sans la suite ;
  la meilleure jugée UNE fois sur les mois GARDÉS DE CÔTÉ (avril → sept. 2026). Scripts : /tmp/modele/iter/ (cherche.py, garde.py).
- Retenue (`PARAMS`, `ARBRES`, `CIBLE_BORNE`, `RETRECIR`) : erreur au carré, 15 feuilles, 500 ventes par feuille, 100 arbres, λ2 10,
  cible bornée à ±0,7, prédictions × 0,75. Mois gardés de côté, contre « ne bouge pas », prouvé à 95 % :
  30 j : +5,6 % (raw +5,9 %, gradées +3,5 %, liquides +5,4 %) ; annonces ≥ 10 % : bon sens 72 %, hausse annoncée → +15 % obtenu
  (médiane), baisse annoncée → −25 %. 60 j : +3,6 % (raw +4,2 % ; gradées +0,1 %, pas prouvé) ; bon sens 68 %.
  Première version (mêmes mois) : 30 j +3,7 %, 60 j −0,2 %. Poids des variables (30 j) : ancienneté 13 %, pente 12 %, prix 11 %,
  dernière vente 10 %, pente du joueur 9 %.
- Toujours admin seulement ; pas encore sur le serveur (figer chaque semaine, maturation, tour champion / aspirant, carte admin).

## p127 — 27 nov 2026, 17 h 30 : modèle de prix mis de côté ; la pastille « À grader » rejouée dans le passé
- Mathieu (17 h 11) : « on fait juste gaspiller du temps à essayer de prédire l'avenir [...] on va se concentrer sur notre modèle
  pour l'analyse des cartes bonnes à grader ». `modele_prix.py` reste dans le code, branché nulle part (rien à défaire).
- Test d'historique (/tmp/ag_passe/rejouer.py, lire.py) : au 1er de chaque mois, mars 2025 → juillet 2026, la règle d'aujourd'hui
  (a_grader._meme_periode, vaut_grader) avec SEULEMENT les ventes d'avant ; la vérité : les ventes PSA 10 / PSA 9 de la même carte
  entre t+60 et t+120 j ; le prix payé : la médiane raw vue à t. 1 195 pastilles, 575 jugeables (130 cartes ; les autres : moins de
  3 ventes PSA 10 au retour).
  - Si elle sort 10 : encore ≥ 40 $ 98 % du temps, jamais de perte ; prévu +191 $ (médiane), obtenu +220 $.
  - Sans pastille : 21 % perdent même avec un 10 ; « 1 dix sur 4 suffit » encore vrai : pastille 88 %, sans pastille 32 %.
  - Le point faible : cartes de moins de 6 mois (54 cas, 26 cartes) : PSA 10 au retour à 0,76 de son prix (médiane), 56 % plus bas
    de 20 % et + ; « 1 sur 4 suffit » encore vrai 70 % (91 % pour les cartes plus vieilles).
  - Pas mesurable avec les ventes : la vraie chance d'un 10, et les cartes qui reviennent 8 ou moins (le décodeur ne lit pas PSA 8).

## p128 — 27 nov 2026, 18 h 30 : « À grader » v6 (vrais frais, PSA 8, cartes neuves, confiance par carte) — son « on doit être parfait »
- Rapport de confiance (doc) : https://claude.ai/artifact/J6EfZ3uHd8TXDgaPSYLShM . Recherche : /tmp/ag_passe/ (rejouer2.py, banc.py,
  conf.py, entrainer.py, filtre.py, auj.py, psa8.py).
- Frais réels : PSA Value Canada 56,99 $ CA (rouvert 29 oct 2026, 90-100 jours ouvrables, max 500 $ US) ; Standard/Priority/Express en
  $ US × 1,425 ; taxe 14,975 % sur PSA ; 8 $ d'envoi ; raw achetée + 6 $ de port + TPS/TVQ ; revente deals.net_revente.
- PSA 8 et 7 lues dans les titres (titre lu comme une PSA 9 pour trouver la carte) ; PSA 8 ≈ raw (médiane 0,98). Pas 10 = 9 ou 8 selon
  la proportion vendue (≥ 5 ventes, sinon moitié-moitié). Carte de moins de 180 jours : PSA 10 et 9 × 0,80.
- Pastille = +40 $ si 10 ET confiance ≥ 85 % ET part de 10 qu'il faut ≤ 0,7 × part des 10 parmi les gradées vendues. La confiance =
  P(au retour 150-240 j : le 10 rapporte ET il faut au plus 1 dix sur 2), logistique + 3 LightGBM (modeles/a_grader_confiance.json,
  texte), versions « achat » et « proprio » (inventaire : coût = vendre la raw). Variables : a_grader.variables (identiques à la recherche).
- Mesuré (modèle appris juin 2024 → sept 2025, jugé oct 2025 → avr 2026) : achat 97 % tenue (borne basse 89 %, 14 cartes), proprio 99 %
  (98 %, 41 cartes) ; modèle final jugé sur mai-juin 2026 : 96 % (86 %, 17 cartes) et 99 % (96 %, 51 cartes). Ancienne règle avec les vrais
  frais : « 1 dix sur 4 » tenue 28-42 %. Aujourd'hui (données de recherche) : 619 mesurées, ancienne 256 pastilles, v6 achat 84, proprio 158.
- Toujours ADMIN. Pro : attend son go. À faire : contrôle mensuel automatique, réapprentissage trimestriel (champion/aspirant), notes réelles.

## p129 — 27 nov 2026, 18 h 15 : « À grader » ouvert à Pro, Platine et admin ; le gratuit limité (son « go pousse tout »)
- Son choix (question) : « Pastille visible, détail Pro ». `Api._niveau_ag()` : « comps » (comps_permis : admin, Platine) = tout avec
  montants ; « pro » = pastille, confiance, 1 dix sur N, rendement (×), annonces raw en vente, onglet Trends SANS AUCUN PRIX
  (a_grader.pour_niveau retire PRIX_LISTE) ; « gratuit » = pastille seule (pour_client verrou) : la toucher ouvre feuillePro('a_grader') ;
  onglet Trends : le nombre de cartes + « Passer à Pro » ; a_grader_annonces refusé (« pro »).
- Fiche « Grader ? » : le Pro reçoit la réponse de la liste sans prix ; un « non » dit pourquoi (a_grader.pourquoi_non : gain,
  confiance, chance). Inventaire : la version « déjà à soi » (cp, sp, rp ; g10p pour comps seulement).
- Journal de surveillance : a_grader.journal() écrit chaque pastille calculée dans DONNEES/a_grader_journal.jsonl (date, carte, prix,
  seuil, confiance) : à juger 6-8 mois plus tard (règle : sous 85 % pendant 3 mois -> retour en admin). Le juge reste à écrire (~juin 2027).

## p131 — 27 nov 2026, 19 h : fluidité + PDF « todo_slab » (points 1, 2, 4, 5, 6, 7, 8, 9)
- Fluidité (mesure : /home/claude/vue/fluide/mesure.py, faux iPhone, processeur ×4 ; gels totaux 1 580 → 885 ms) : fermerFeuille
  fait glisser la VRAIE feuille (plus de copie ; une feuille neuve et vide prend sa place) ; glisser vers le bas : le fond suit, la
  vitesse ferme, retour avec la courbe iOS (.32,.72,0,1) ; versionOrdi lit une media query (innerWidth forçait la mise en page) ;
  tenirProfil : 3 mesures au lieu de 8 ; --tf-h/--tf-top réécrites seulement si elles changent.
- Standard des entêtes (bloc « LE STANDARD DES EN-TETES » à la fin de la 2e feuille de style) : un titre 32 px partout ; à l'ordi,
  la bande collante est translucide (verre dépoli, pleine largeur) ; les choix du Radar serrés à gauche.
- « Wrong grade? » : dans la fenêtre de la note SlabIQ (pourquoiScore, sig) ; plus dans la fiche.
- Inventaire : onglets Inventaire (= achetées), Collection, Sur eBay, Vendues ; « Tout » seulement dans le menu ; défaut 'achetees'.
- Breaks « Je fais un break » : la tuile de la vue acheteur (score-bloc simple), le prix de la place à droite ; texte gris réduit.
- Petits graphes : sans changement (tdSens 'n') = ligne plate pointillée presque effacée, pastille « — » sans fond.
- Point 3 (19 h 10) : tuiles d'annonce (.w-ligne : Watchlist, Mes cibles) au contour prisme, fond plus vivant, prix 20 px, ta mise en lavande,
  ligne d'infos (pastille À grader, encan/achat immédiat, port, vendeur). Vu sur la Watchlist locale ; à revoir sur de vraies annonces.

## p135 — 27 nov 2026, 21 h 30 : retours en direct
- Onglet Inventory : « Prête » et « Pas encore sur eBay » retirés des tuiles (seulement ce qui demande une action) ; les pastilles
  = celles du Radar (badgeSlab, ICB_ACH). Breaks : le choix sur la ligne du titre. Notification des pastilles : largeur du texte.
- Fiche d'annonce : la pastille « À grader » en premier. Menu de gauche : la flèche hors des icônes (right:3px).
- Nouvelles : d'un flux général (Radio-Canada Sports), seulement les titres de hockey (nouvelles.parle_hockey).
- « Il manque un produit ? » : un produit envoyé par un client attend TOUJOURS l'admin (catalogue_importer) ; tuile centrée.
- « Le bon prix en 10 secondes » : la case « Last sold » retirée. Fiche d'une carte en ligne : « En ligne depuis N jours » (orange à 30+).
- Sélection de l'inventaire : bouton « −% » (5/10/15/20 %) pour les cartes sur eBay : exemple, confirmation, ebay_changer_prix par carte.

## p137 — 27 nov 2026, 22 h : le fait du type ; l'écran photo en deux
- a_grader.motifs (types 2005+, ≥ 5 cartes : multiple PSA 10/raw médian, part des 10) dans la liste (« types ») ; type_de(titre) pour une
  raw PAS mesurée (sinon le type parent : Clear Cut -> Young Guns) ; top_types pour Trends. Testé : deviner LA carte par son type se trompe
  de ×1,5 (pastille estimée juste 5-7 fois sur 10) : donc un FAIT affiché, jamais une pastille. Radar : « a_grader_type » (Pro/Platine/admin).
- Écran photo : choixCamera (Comp rapide / Inventaire · Collection) ; Comp rapide = photo du devant seulement, lecture, vitrineComp : la
  carte, le fait À grader (carte_grader), et les VENDUES eBay de la carte ouvertes dans l'app (ouvrirDansApp) — la page d'eBay, pas nos prix.
- 22 h 13 : « Comp rapide » ouvre le scanner en direct (ouvrirScanner : devant + dos, puis #valeur/…). Médiane 3 mois : Api.mediane_3mois(q)
  (vendues.par_gradation, la série de la note, ventes des 90 derniers jours, ≥ 2) -> UN chiffre + le nombre de ventes, en haut de #valeur/…
  (medTroisMois). Décision de Mathieu : ouvert à Pro (« jouer sur la limite le temps de l'obtention de l'accord ») ; gratuit : non.

## p140 — 27 nov 2026, 22 h 45 : l'inventaire réparé ; Comp rapide en UNE fenêtre, plus rapide
- 22 h 44 (« l'inventaire est tout fucké ») : badgeSlab rendait un <button> quand la pastille est touchable ; dans une tuile qui est elle-même
  un <button> (tuileAchetee, slabUni balise 'button'), le navigateur ferme la tuile avant la pastille : « Buzz » sortait de sa carte et la
  grille se cassait. badgeSlab = toujours un <span role="button" tabindex="0"> (les touchers passent par data-np/data-cu/data-se sur le
  document, en capture). Règle : JAMAIS un <button> dans une tuile-bouton (tests/test_comp_rapide.py le vérifie pour badgeSlab).
- 22 h 37 : le compte Anthropic de SlabCoach à court de crédit (« credit balance is too low ») : toute lecture de carte échoue tant que
  Mathieu n'a pas rechargé (console.anthropic.com, Plans & Billing). Lui seul touche la facturation.
- Mesuré sur son scan de 22 h 35 (journaux Render) : photo_identifier 15,0 s (Opus qui ÉCRIT la fiche complète) ; puis valeur_carte 16,0 s
  ET mediane_3mois 15,9 s EN MÊME TEMPS sur la même recherche CompSniper (2 crédits), les deux bloquées 10 s et plus dans
  base_ventes.noter (le verrou des archives, pris par les tâches de fond).
- Corrigé : (1) vendues.rechercher : un geste qui cherche ce qu'un autre geste cherche déjà attend sa réponse (_EN_VOL, 20 s max) ;
  (2) base_ventes.noter_plus_tard : un geste dépose ses ventes dans les archives en arrière-plan (1 fil, l'ordre gardé ; le chasseur
  reste synchrone) — dans vendues (SoldComps) et historique (CompSniper) ; (3) vision.identifier(rapide=True) : la fiche courte
  (OUTIL_RAPIDE : les champs de la recherche, photos = le côté seulement ; 450 jetons max ; même modèle, mêmes règles), cache « r:… »
  séparé (la complète sert aussi au comp, jamais l'inverse), sans CardSight ; (4) photo_identifier(photos, rapide) renvoie q_comp
  (lockerroom.requete_comp) et LANCE la recherche des ventes sur le serveur (comptes.fil) pendant que la réponse revient.
- Mathieu, 22 h 38 (l'écran après le scan) : « trop d'info, doit fitter dans une fenêtre ; on doit voir le prix des last comps de manière
  zone grise avec eBay ; on skip l'étape de cliquer sur le lien vers eBay, on leur montre direct une fenêtre ; si rien vendu dans les 3
  derniers mois on fonce CompSniper ; encore plus rapide ». -> Api.comp_rapide(q) / vendues.comp_rapide : UNE recherche (sans attendre
  TheCardAPI), les ventes de la MÊME carte à la MÊME note (brute = ventes brutes), la médiane des 90 jours (≥ 2 ventes ; 1 vente : la
  vente seule) ; rien en 90 jours -> CompSniper (un an) + nos archives, médiane « 12 mois » (jamais présentée comme 3 mois) ; rien du
  tout : aucune médiane. 8 ventes max (prix, date, titre, lien, photo, offre). Écran : feuilleComp (scan en mode 'comp' depuis la tuile
  Comp rapide) : la carte (✎ Préciser = refaire la recherche), la médiane, 5 dernières ventes (toucher = la vente sur eBay dans l'app),
  « + Ma collection » et « Autre carte ». Tient dans un iPhone 390×844 (560 px). Gratuit : un bloc « Pro » (feuillePro('comps')).
- DÉCISION DE MATHIEU (22 h 38), qui élargit l'exception de 22 h 13 : Pro voit maintenant les DERNIÈRES VENTES (prix, date, titre, lien)
  de la carte scannée, en plus de la médiane — « zone grise avec eBay » en attendant l'accord. Admin et Platine : comme avant. Gratuit : rien.
- BOGUE TROUVÉ : la médiane 3 mois livrée à 22 h 29 ne sortait RIEN pour un compte Pro (vendues._coupe -> comps_permis = admin/Platine).
  lockerroom._comp_pro_ouvert() (fil local) ouvre le verrou pour CE geste seulement (mediane_3mois, comp_rapide, la recherche d'avance) ;
  tout le reste des comps reste admin/Platine. comp_rapide et mediane_3mois ajoutés aux gestes lourds (_LOURDS : plafond par minute).
- 23 h 12 (l'écran « Ta carte ») : au téléphone, les deux tuiles descendent jusqu'à la barre du bas (camRemplir : hauteur mesurée,
  refaite au redimensionnement ; l'ordi ne change pas). Comp rapide : « Scanne la carte : ses ventes et sa médiane ». L'appareil
  photo du menu touché DEPUIS la page photo (#vendre…) repart des deux tuiles (V2 vidé, comme un refresh) ; venu d'une autre page,
  il reprend où on était. 28 nov, 9 h 49 : à l'ordi, les deux tuiles prennent 80 % de la largeur et ~92 % de la hauteur (camRemplir).
- 23 h 21 (onglet Inventaire au téléphone : « List now first et le ? créent une rangée de plus pour rien ; flèche ? menu iOS ? ») : le tri =
  un bouton rond (deux flèches) dans la rangée des onglets, à gauche du bouton des filtres ; un <select> invisible par-dessus ouvre le menu
  natif de l'iPhone (triAchHtml / brancherTriAch ; TRIS_ACH() global, S.achPropose pour « Profit estimé »). Un point lavande quand le tri
  n'est pas celui de base. Le « ? » : toucher les 4 tuiles du haut (.ach-k2 role=button). La rangée ach-bar ne reste que pour
  « + Ajouter N achats ». La rangée des onglets tient sans glisser de 360 à 430 px, en français et en anglais.
- 23 h 28 : la tuile « Profit estimé » s'écrit « Profit est. » en français (« esti », coupé, c'est un sacre : jamais ça).

## p145 — nuit du 27 au 28 nov 2026 : la vitesse (« la lenteur = notre mort »), le code mort, la fluidité, le grading
- Mesuré dans les journaux de Render (« Lent : » et « Pile : ») : deals_liste 5 à 20 s, achetees_tableau 4 à 12 s, accueil jusqu'à
  17 s quand l'app ouvre ~13 appels d'un coup, annonce_detail 2 à 7 s. Les piles disaient où : (1) vendues.archives (une lecture de
  toute la table des ventes « titre LIKE '%nom%' » par deal, puis le tri titre par titre), (2) catalogue (un realpath par fichier et
  par produit cherché : charger parcourait tous les fichiers pour chaque produit), (3) le calcul en direct de la valeur des encans
  suivis, (4) la photo des achats cherchée dans 2 M de ventes à chaque ouverture après une mise à jour, (5) reglages_lire sous le verrou.
- Fait : vendues.archives garde 10 min les lignes lues par nom et le résultat par carte (repart à neuf après une recherche d'un
  utilisateur : base_ventes.GEN) ; memes_cache gardé 3 min ; _deals_qualite garde son verdict 15 min (Api._DQ) ; catalogue : la liste
  des fichiers 3 s, chaque chemin vérifié une fois (_REEL), charger(pid) va droit à son fichier (_PID ; catalogue.oublier() après un
  ajout/retrait) ; reseau.chemin_sur garde les chemins acceptés ; chances._lire relit la date du fichier au plus 1 fois/s ;
  REGL_S 2 -> 30 s (un seul processus, toute écriture vide la garde) ; VAL_BUDGET_S 0 (rien dans la requête) ; server._radar_chaud :
  toutes les 5 min, quand aucun client n'attend, juge les deals et valorise les encans suivis d'avance ; _photos_achats_locales :
  les archives lues EN FOND (comptes.fil), la photo gardée avec l'achat (attendre=True pour les tests).
  Banc sur la copie des ventes (1,97 M) : une carte rare = 1,1 s de lecture ; ensuite 0,01 s.
- Interface : les reflets décoratifs (bande Pro, badge PRO, logo, nom, titre, Radar) s'arrêtent pendant un défilement ou un changement
  de page (html.defile, 0,22 s) ; l'ampoule de la guirlande n'anime plus son ombre (opacité seulement). Mesure (mesure.py, iPhone x4
  plus lent) : gels 987 -> 582 ms, images perdues 49 -> 34 sur 22 gestes.
- Code mort retiré : planEtale, AVANTAGES_PRO, coucherPastilles, banniereAchats, prefSauver, vitrineComp (+ V2.comp et le CSS .vitrine),
  PG_MAX_J, IC_TROPH, CATS_PRINC. Les fonctions Python « jamais appelées » de server.py sont des routes (décorateurs) : gardées.
- À grader (« personne ne doit être meilleur que nous ») : la correspondance titre -> carte mesurée tient (98,5 % de 6 074 titres raw ;
  les ratés sont d'autres numéros = d'autres cartes). Ce qui retient la pastille : le garde-fou de la chance (CHANCE_REALISTE 0,7).
  Banc (mois gardés oct 2025 -> avr 2026, puis mai-juin 2026), acheteur, confiance >= 0,85 :
    k=0,7 (en service) : 32 pastilles, tenue 96,9 % (>= 89,5) | mai-juin 23, 95,7 % (>= 86,4)
    k=1,0             : 54, 94,4 % (>= 88,0)                  | 37, 97,3 % (>= 92,3)
    k=1,2             : 58, 94,8 % (>= 88,7)                  | 42, 97,6 % (>= 92,7)
  Gauthier Young Guns 2024-25 (raw 43 $, PSA 10 498 $) : seuil 29 % de 10 nécessaires, 0,7 x part des 10 vendus ≈ 20 % -> pas de pastille.
  DÉCISION À PRENDRE PAR MATHIEU (règle d'argent : pas changée la nuit) : passer CHANCE_REALISTE à 1,2 (environ 1,8 fois plus de
  pastilles, la tenue récente meilleure). Fichiers : /tmp/ag_passe/garde_k.py et garde_k.json (pas dans le dépôt).
- 28 nov, 8 h 45 (Mathieu : « Go ») : CHANCE_REALISTE 0,7 -> 1,2, a_grader.VERSION 7. Une liste de la version 6 (mêmes mesures) n'est pas
  cachée : lire() la convertit en mémoire (_de_v6 : grader/grader_p rejugés, index ok/okp par _ok_court, n_grader) ; la liste de la
  semaine suivante s'écrit en v7. Rapport Docs mis à jour (section « 28 novembre : le garde-fou passe de 0,7 à 1,2 »).

## p148 — 28 nov 2026, 10 h : les pastilles en ronds d'icône ; la légende dans le « ? » ; l'en-tête Tendances à l'ordi
- Mathieu (capture du Radar, 9 h 53 puis 10 h 00) : sur la photo d'une tuile (pastillesCS : Radar et tuile-deal), chaque pastille
  = un rond de 22 px, l'icône seule, en colonne À GAUCHE (« à droite, c'est trop chargé »). « À grader » aussi (rond vert plein, en
  premier). Le texte reste dans aria-label (VoiceOver) ; un toucher ouvre la même fenêtre qu'avant (notifPastille). Au-delà de 4
  ronds, la colonne passe sur une 2e colonne (flex-wrap) plutôt que de couvrir l'heure. L'étoile Watchlist : 40 -> 28 px (zone de
  toucher gardée par ::after). « +6 listings » -> une pile de cartes et « +6 », en bas à droite.
- La légende : guideApp (« ? » en haut) a une dernière ligne « Les pastilles des cartes » -> feuilleLegende().
- 10 h 03 (« l'entête de Trending, à mettre comme les autres ») : ≥ 1100 px, comme le Radar : titre clamp(30–40 px), recherche de
  50 px sans fond, le « ? » gris au bout de la rangée. Au cell, rien ne change.
- Horaire des matchs (question de Mathieu) : pas bâti. L'API publique de NHL.com = usage personnel non commercial ; une source sous
  licence (Sportradar, ou un forfait commercial) est la voie propre. Pas de logos d'équipes (marques). Attend sa décision.
- 10 h 08 (Mathieu, capture des Notifications à l'ordi : « archaïque et difficile à comprendre ; trop de notifs c'est comme pas
  assez ; juste ce qui est réellement utile ») :
  * Serveur (marche.utiles, appelé par alertes_liste sur les 250 dernières) : un encan = sa notification la plus récente
    (« dernière chance » remplace « place ta mise »), et plus rien une fois l'encan fini (minutes du titre + 20 min ; sans minutes :
    24 h) ; un joueur = une nouvelle par semaine (la plus récente) ; « fait jaser » jamais montré ET plus envoyé (alarmes.verifier) ;
    deals 48 h ; acheteurs 1 seule, 7 jours ; prix cibles 7 jours ; ventes et valeurs 30 jours. non_lues compté après le tri.
  * decrire : watch-der, iqh et mb avaient la sorte « Info » ; maintenant encan, SlabIQ, occasion. fav : « −34 % sous sa valeur ».
  * Écran (classe .nx) : le titre, les onglets Notifications / Réglages et le X sur une rangée (au cell, les onglets dessous) ;
    plus de filtres ; des groupes à la iOS : « À faire maintenant » (encans, trop cher, deals, prix cibles), puis Aujourd'hui /
    Hier / Plus tôt ; une carte par groupe, des rangées avec un rond teinté, le titre sur 2 lignes, le pourquoi, la photo, ›.
    À l'ordi : 2 colonnes (CSS columns). Les Réglages ne changent pas. Test : tests/test_notifs_utiles.py.
- 10 h 27 (« pourquoi les extrémités de l'entête sont pas terminées ? », Tendances à l'ordi) : .ecran.tiq.tiq-s avait overflow:hidden,
  qui coupait le ::before pleine largeur de l'en-tête ; l'écran est maintenant overflow:visible et c'est #tiq-z qui coupe.
- 10 h 32 (Inventaire à l'ordi : « la barre de recherche est drôlement positionnée ; mieux utiliser l'espace, peut-être moins en
  prendre ») : ≥ 1100 px, UNE rangée : titre, filtres (jamais rétrécis), un espace, la recherche à droite (180 à 520 px), ⋯ et + ;
  les tuiles dessous. Avant, la recherche commençait à la largeur des filtres de la 2e rangée.
- 11 h 06 (Mathieu, la fenêtre SlabIQ au cell : « j'adore ; mais sur une page, pas de scroll ») : au cell (< 900 px), la même
  fenêtre en plus serré : cadran 78 px, « 6× » 50–64 px, les 3 preuves sur UNE rangée, « Comment il pense » en rangées basses.
  Écran de 760 px de haut et moins : les titres seulement ; 700 px et moins (SE) : sans la légende sous les lettres. Vérifié
  sans défilement : iPhone 15, 15 Pro Max, SE, en français et en anglais. L'ordi ne change pas.
- 11 h 38 (« c'est quoi le 92 % ? on était supposés tout avoir switché pour des lettres ») : le cadran de la fenêtre SlabIQ montre
  la LETTRE du joueur no 1 (A+, #1), plus 92 ; la tuile « Le joueur » de la fiche d'une carte (sp.indice) et la liste admin de
  l'indice des joueurs montrent aussi la lettre. Aucun autre chiffre d'indice joueur affiché trouvé dans l'app.
- 11 h 40 (« l'encadré coloré de la page active n'est pas centré ») : rail de l'ordi, liens de 51 px, icône de 26 px avec 15 px à
  gauche = 2,5 px à droite du centre ; padding-left 12,5 px (sauf le logo et la pastille du sport, déjà centrés).
- 11 h 41 (« pourquoi y'a deux entêtes ? », Breaks, les deux modes) : à l'ordi, --bk-t1 avait 140 px par défaut, plus bas que la vraie
  place de la barre ; il se relisait sur la barre déjà collée (140 recopié) : un trou de 27 px, deux bandes. Défaut 0 : la barre se lit
  à sa vraie place. Le bloc du produit (#an-z > .an-fixe) porte maintenant la bande translucide (::before) et celle de .bk-fixe se cache
  quand il est là : UNE bande, la ligne sous la recherche. pose() : à l'ordi, la vraie place du bloc (il remontait de 16 px au premier
  défilement) ; au cell, comme avant.
- 11 h 56 (Mathieu, 7 palettes Coolors : « utilise Coolors pour les couleurs de l'app, pour la cohérence ; quand l'utilisateur prend
  orange, les tuiles de l'accueil switchent toutes à orange, chacune un ton différent, aléatoire ; Prisme = l'arc-en-ciel, la base ») :
  * Les palettes (--h1..--h4, l'accent vendeur et acheteur, les pastilles du choix) viennent des palettes Coolors : violet Vivid
    Nightfall, orange Fiery Orange Gradient, vert Bright Green, rose Cherry Blossom Bloom, bleu Ocean Blue Serenity, rouge
    Firecracker Red. Prisme garde son reflet pastel (la marque) ; Argent ne change pas.
  * Les tuiles de l'accueil : TONS_PALETTE (Prisme = Vibrant Tones, l'arc-en-ciel), sans les tons trop pâles ; ORDRE_TONS mélangé
    une fois par ouverture de l'app (rien ne saute en naviguant), jamais deux tuiles pareilles ; teintesAccueil() au rendu de
    l'accueil et à chaque changement de palette. Argent : les couleurs iOS d'avant (règle #acc-ft > #ft-*).
- 12 h 13 (« les couleurs manquent un peu de punch ; le Radar pourrait être bleu, rose, violet, pas gros noir ») : Prisme perd ses tons
  gris-bleu (#577590, #4D908E, #F8961E, #F9844A) et prend #0096C7, #7B2CBF, #C77DFF, #FF4D6D ; les tuiles teintées par une palette
  (#acc-ft.tons) ont un halo 58 %, un fond 40→18 %, un contour 70 % (avant 34 / 24→10 / 48), et une ombre douce sous le texte.
- 12 h 16 (Mathieu, le Bilan à l'ordi : « revoir la page complètement, beaucoup trop petit, n'optimise pas l'espace ; ça doit toujours
  fitter cell et ordi ») : bil3. À l'ordi (≥ 1100) : deux colonnes qui remplissent l'écran (100dvh − 170 px) : à gauche le profit
  (72–118 px), 3 tuiles de couleur (--t1..--t3 de la palette) et « Ton profit, mois par mois » (API.ventes_analyse('365') en même temps
  que le bilan : 12 barres, vert/rouge, le mois ouvert plein, un toucher ouvre ce mois) ; à droite « Où va ton argent » en grand, puis
  le bouton et les liens. Au cell : même ordre ; le graphique seulement si l'écran a 800 px de haut et plus. Mesuré sans débordement :
  1870 x 860, 1366 x 768, 393 x 852, 375 x 667. Test mis à jour : test_bilan_grille_un_ecran.

## p158 — 28 nov 2026 · Comp rapide : bonnes ventes + valeur pondérée
- Bug : une carte en vente apparaissait dans « Latest sales ». En fait c'était une vraie vente du 27 fév ; le vendeur a remis la même copie en vente avec les mêmes photos, donc le lien eBay ouvre la nouvelle annonce.
- Vrai bug : `_archives0` lisait seulement les 1000 ventes les plus récentes du joueur, donc pour une vedette (Bedard) les ventes plus vieilles de la bonne carte manquaient. Le SQL filtre maintenant d'abord par joueur ET le mot le plus distinctif du set (≥5 lettres, pas générique ni marque), avec un repli sur le joueur seul.
- Note sous 9 : quand aucune vente au même grade, on garde les brutes et on l'écrit (« brute · comme ta PSA 8 ») au lieu d'afficher PSA 8 en silence.
- Nouveau : `valeur_ponderee()` (vendues.py), avec une demi-vie de 60 jours, 3 ventes au moins sur 12 mois, et les prix hors 0,5–2× la médiane écartés. Une pastille « ≈ $X valeur pondérée » s'affiche à côté de la vente ; un tap explique le calcul. Elle est dans Comp rapide, donc réservée au Pro, comme le reste.
- Tests : test_comp_rapide.py étendu ; la suite complète passe (327 OK).

## p159 — 28 nov 2026 (soir) · Audit complet de l'app (« comme un user bidon »)
Banc d'essai : serveur local en mode MULTI (comme Render), compte /demo (Gratuit, puis Pro offert), rempli comme un vrai vendeur
(44 cartes : stock, eBay, collection, 14 ventes sur 12 mois, dépenses), copie des ventes de prod. Robot Playwright : 21 écrans ×
iPhone 393 / iPhone SE 375 / ordi 1440 × FR / EN ; il note les erreurs JS, les requêtes en échec, le texte qui sort de sa boîte,
le texte coupé, le scroll de côté, les NaN/undefined et le français oublié en anglais. Puis un explorateur qui touche chaque bouton
et chaque bouton des fenêtres qu'il ouvre (2-3 niveaux), sans rien de destructeur. Tests de panne (serveur en erreur, hors ligne).
Corrigé :
- Bilan, Mes ventes, envois d'un break : une erreur réseau laissait la roue tourner sans fin → « Pas chargé… Réessayer » (rateIci).
  Fiche joueur en erreur : le nom + Réessayer (avant : un message seul, sans titre ni retour).
- Ouverture de l'app : 5 lectures fraîches redessinaient CHACUNE l'accueil (6 dessins en 0,4 s, 39 appels) → un seul redessin
  groupé (redessinerDoux) : 30 appels, plus de clignotement.
- Le forfait gardé sur le téléphone (36 h) restait dans S.forfait : un compte devenu Pro voyait « 5/5 recherches · Passer à Pro ».
  La lecture fraîche du forfait le remplace (chargerForfait).
- Mon forfait (web) : un Pro offert était traité comme Gratuit (« Annule en tout temps », « Passer à Pro »).
- Mois sous les graphiques : « Jui » = juin ET juillet ; en anglais « fév », « aoû » et « Tue » (le dico traduisait « mar » en mardi).
  moisLettres() : Jan … Juin, Juil … ; Jan … Dec en anglais. nomMois() suit la langue.
- Bilan : le graphique s'appelle « Profit des ventes, mois par mois · avant dépenses » (il montrait −10 $ pour un mois à −187 $ net).
  Un canal sans vente ni montant n'est plus listé.
- Tendances : « 36 en feu cette semaine » mais la section « En feu » en montrait 30 → la liste les prend tous (jusqu'à 60).
- Fiche Radar : « Connor Mcdavid » → « Connor McDavid » (le nom de l'Indice ; Mc + majuscule). Aussi tendance_sortes et
  demande_legale. score_slab.py n'est PAS touché (empreinte des tests du site inchangée).
- Ordi : « Mes breaks » touchait la pastille Bronze/Pro du haut → collé au choix J'achète / Je fais un break.
  Notifications vides à l'ordi : « Tout est calme » coupé en 2 colonnes → une seule.
- Vendre (cell) : la page glissait de 18-24 px → les 2 tuiles raccourcissent d'autant, l'écran tient.
- Inventaire : la ligne sous le nom répétait le nom (« … Young Guns Macklin Celebrini ») et cachait l'important → sans le nom.
  Les noms longs (Lafrenière, Kotkaniemi, Celebrini sur iPhone SE) étaient coupés → ajusterNomsSlab() rapetisse juste ce qu'il
  faut (jusqu'à 11 px). Onglet « À finir » : un rond vide au lieu du chiffre.
- « Cartes scannéesNumériseur… » collé (Ajouter › Mes photos) → titre et ligne du dessous séparés.
- Fiche joueur au cell : Fanatics « Enchères de la semaine · Con… » → sans le nom (déjà en titre).
- Compte eBay : un client (MULTI, non admin) ne voit jamais le formulaire des clés de l'app (App ID, Cert ID, RuName).
- Site (accueil public) : les prix d'exemple en français s'écrivent « 41 $ » (avant « $41 » dans les deux langues).
Vu et correct : traductions EN (le dico couvre Réglages), USD partout, palettes et motifs, pages publiques, limites Gratuit
du site = celles de l'app (5 recherches/jour, Radar 15 cartes + 20 recherches/sem, 10 annonces/mois, 1 produit de break).
À décider (Mathieu) : le Pro a un plafond de 800 lectures de photos par mois (vision.QUOTA_PRO) mais le site et la fenêtre Pro
disent « illimitées ». Le compte /demo (pour Apple) a 6 cartes sans photo.
Test : tests/test_audit_28nov.py.

## p160 — 29 nov 2026 · Pro : 300 photos lues par mois (décision de Mathieu)
- Le Pro avait un plafond caché de 800 lectures de photos par mois, et le site disait « illimitées ». Coût estimé (prix codés dans
  vision.py) : ~0,03 $ US par lecture ; 800 = ~24 $ US pour 8,99 $ CA d'abonnement. Mathieu : « 300 ».
- vision.QUOTA_PRO = 300 (LR_VISION_PRO le change sans code). Le forfait envoie photos_pro. Site (accueil, vitrine, tarifs) :
  « Annonces illimitées, 300 photos lues par mois » + une rangée « Photos lues par l'IA : 25 / 300 par mois » dans le tableau
  des tarifs. App : rangée « Photos lues / mois 25 | 300 » dans la feuille Pro (compacte sous 700 px de haut : tient sur un SE),
  « Pro : 300 photos par mois » dans Mon forfait.
- Ce qui compte : identifier() (scan Comp rapide, ajout d'une carte, annonce à partir d'une photo) ; une photo déjà lue (cache)
  ne compte pas. L'analyse d'état IA a son propre quota (3 gratuit / 30 Pro).
- Le plafond du SERVEUR (LR_VISION_PLAFOND_USD, 50 $ US par mois par défaut, ~1 600 lectures pour tous) est mensuel : les
  messages disaient « en pause pour quelques heures » → « jusqu'au début du mois prochain ». À monter dans Render par Mathieu.
- Tests : test_paiements (300), test_audit_28nov (section 8).

## p161 — 29 nov 2026 · Haut de l'accueil du site : moins de petit texte, un gros bouton
- Mathieu (capture) : « trop de petit texte et CTA pas assez évident ». Avant : surtitre long, phrase « Fait par des
  collectionneurs… », « Ne mise plus à l'aveugle. » + ligne de preuve, 2 boutons de même poids, 3 coches.
- Maintenant : surtitre court (« Hockey · les autres sports bientôt »), le titre, UNE phrase en gros (« Ne mise plus à l'aveugle :
  SlabIQ note chaque carte de A+ à E. »), UN gros bouton « Essayer Pro gratuitement » (62 px, pleine largeur au cell) avec
  « 14 jours offerts · sans carte de crédit » à côté, et la preuve en une ligne dessous (« SlabIQ a testé [236 349 ventes de
  hockey] · la preuve est publique. »), le nombre toujours remis à jour par outils/site_iq.py. CSS : .hero-sous, .hero-cta,
  .hero-rass, .hero-preuve dans site_base.html. Test : test_audit_coherence (4 d. mis à jour).

## p162 — 29 nov 2026 · Compte démo (Apple) : 6 vraies cartes de Mathieu, avec photos
- Avant : 6 cartes d'exemple sans photo (icône grise) dans l'Inventaire de l'examinateur d'Apple. Mathieu a envoyé 6 photos de
  SES cartes : Martin St. Louis (2021-22 Stature Autographs Red #82 /25), Luke Hughes (2023-24 Premier Rookie Auto Gold /15), Danila Yurov
  (2024-25 Series 2 Young Guns Outburst Silver #452), Anze Kopitar (2023-24 O-Pee-Chee Platinum Autographs #BA-AK), Matthew Wood (2024-25 SP
  Authentic Future Watch Auto #138 /999), Chris Osgood (2023-24 Clear Cut 1999 UD Ice Gallery Auto #IGA-CO).
  Dos envoyés par Mathieu : St. Louis = 2021-22 Stature #82 ; Kopitar = 2023-24 O-Pee-Chee Platinum #BA-AK.
- ui/demo_cartes/1-6.jpg (900 px, sans EXIF : la position GPS de l'iPhone n'est pas publiée). server._remplir_demo : retire les
  anciennes cartes d'exemple (sans photo) et les cartes source='demo', ajoute les 6 (source='demo'). _DEMO_V = 2 : un compte
  démo déjà créé les reçoit à sa prochaine entrée (comptes.maj demo_v). Coûts et prix demandés = des exemples (pas d'eBay).
- Test : test_audit_28nov (section 9) ; test_demo_apple passe.

## p163 — 29 nov 2026 · Retouches vues sur les captures App Store de Mathieu (iPhone 14 Pro Max)
- Comp rapide : la tuile « ≈ valeur pondérée » est TOUJOURS à côté de la vente (Mathieu : « je pensais que tu avais ajouté une
  tuile à côté »). 2 ventes suffisent (avant 3) et la tuile dit « pondérée · N ventes » ; avec 1 seule vente, une tuile grise
  « — · 1 seule vente ». Ex. Dustin Wolf (81, 123, 427 $ : 427 écarté, > 2× la médiane) → ≈ 95 $ · 2 ventes.
- Bilan : « Coût des car… » coupé (colonne 92 → 116 px) ; une livraison facturée plus que payée (+187 $) s'affichait sans signe,
  comme un coût → « +187 $ » en vert.
- Tendances : « Tu en as 2   Au plus haut en 7 m » coupé net → la suite passe à la ligne.

## p164 — 29 nov 2026 · Comp rapide : toutes les ventes des 3 derniers mois · Tendances : un menu au lieu des pastilles
- Comp rapide (Mathieu : « s'assurer qu'on a toutes les ventes comp des 3 derniers mois », Dustin Wolf SP Authentic Limited
  Auto Material /100 : eBay en montre 5). Trois trous : (1) un titre « Patch » était refusé faute du mot « Material » →
  cartes_match.MATIERE (patch, jersey, relic, swatch, memorabilia, rpa, fabric, material) : l'un vaut l'autre, et la requête
  eBay n'exige plus « material » quand la carte est un patch ; (2) les archives (base de ventes) n'étaient jamais jointes
  (joueur None) → joueur tiré du titre, archives TOUJOURS ajoutées ; (3) une vente vue deux fois (même titre, même jour, prix
  à 3 %) comptait double → dédoublée. Dustin Wolf : 4 ventes en 3 mois + 30 août (médiane 119 $, pondérée ≈ 125 $). Ses ventes
  du 19 nov (la sienne, 67 $) et du 12 sept (offre acceptée) ne sont pas dans la copie de la base du 27 nov.
- Tendances › Joueurs au cell (Mathieu : « les pastilles en feu en bas coupent le tableau ; un tri style iOS à côté de Rising /
  Falling ; l'espace libre pour plus de joueurs ») : UN menu natif (En hausse, En baisse | Listes : En feu, Sortent du creux,
  Recrues, Buzz, En creux, Plus recherchés, Légendes, chacune avec son nombre) ; la liste choisie remplit le même tableau
  (« Voir les N › » ouvre tout). Plus de pastilles dessous ; rangées 8 px au lieu de 11 ; la note du bas part avant un joueur ;
  ajusterTiq remesure une fois les polices chargées (il cachait une rangée de trop). 14 Pro Max : 6 joueurs (avant 5 + pastilles),
  390×844 : 4 (avant 3), SE : 3 (avant 2). L'ordi ne change pas. Test : tests/test_tendances_barre.py (section 5).

## p165 — 29 nov 2026 · « Continuer avec Apple » refusée dans TestFlight
- Mathieu (TestFlight, achat Pro à tester) : « Connexion interrompue : réessaie (le service n'a pas confirmé ton identité) », et la
  page de connexion du SITE restait ouverte dans le navigateur d'iOS (« Paiement par Stripe ou Apple » : contre 3.1.1).
- Cause (journal Render) : « Unable to load PEM file ... MalformedFraming » : APPLE_PRIVATE_KEY (le .p8) a perdu ses retours
  de ligne en étant collée. auth_tiers.cfg la lit maintenant avec apns.cle_pem (fichier complet, une ligne, « \n » écrits,
  corps seul, base64, guillemets) ; illisible → « APPLE_PRIVATE_KEY illisible : colle tout le fichier .p8 dans Render »,
  jamais la clé au journal. La variable Render n'a pas été touchée.
- Une connexion refusée qui vient de l'app revient à l'app (server._erreur_auth → slabcoachauth://retour?erreur=…) : le
  navigateur se ferme, la page de connexion de l'app montre l'erreur (ui/connexion.html ; « Ajouter Apple » du Profil : un toast).
- Tests : tests/test_apple_cle.py, tests/test_apple_retour.py (section 6).

## p166 — 29 nov 2026 · Achat Pro impossible dans TestFlight (build 15) : le module d'achat manquait
- Mathieu (TestFlight, compte neuf « Continuer avec Apple », essai 14 j) : la pastille PRO ne fait rien ; « Essai Pro · 14 j »
  montre seulement « Essai Pro : encore 14 jours », aucun bouton S'abonner.
- Cause : @capgo/native-purchases n'était PAS dans mobile/package.json ni package-lock.json. Codemagic fait « npm ci » puis
  « npx cap sync ios », qui réécrit Package.swift et packageClassList sans lui : l'app n'avait pas NativePurchases (NP() vide),
  donc aucun achat intégré possible. Ajouté (^8.11.0 : getProducts, purchaseProduct avec appAccountToken UUID, restorePurchases,
  manageSubscriptions, transactionUpdated, jwsRepresentation, iOS 15) ; vérifié : npm ci + cap sync → NativePurchasesPlugin
  dans packageClassList. IL FAUT UN NOUVEAU BUILD CODEMAGIC.
- La pastille PRO de l'entête (un décor, pointer-events:none) ouvre la fiche Pro.
- « Déjà SlabCoach sur un autre appareil ? » refait comme une feuille d'iOS (image, titre centré, liste groupée, bouton plein +
  bouton texte, sans majuscules) ; le message « On importe tout ton eBay » seulement quand eBay est relié (un compte Apple
  ou Google n'a pas d'eBay : il s'affichait par-dessus la question).

## p167 — 29 nov 2026 · Fiche Pro (iPhone) : le titre coupé sous le X · vérification des limites Gratuit
- Capture TestFlight (build 16 : le bouton S'abonner est là) : « Ton essai Pro : encore 14 jours » coupé sous le X → le titre
  passe à la ligne, 46 px réservés au X (mesuré 430 et 375 px : rien ne déborde).
- Mathieu : « s'assurer qu'en se déconnectant / reconnectant ou en rafraîchissant, un Gratuit ne retrouve pas ses limites ».
  Vérifié : toutes les limites sont comptées SUR LE SERVEUR, dans le dossier du compte (forfaits.usage_forfait.json :
  annonces/mois, recherches Radar/semaine, offres/jour, valeur/jour, préparées/jour, produit de breaks du mois) ; les cartes
  verrouillées du Radar arrivent sans titre, prix ni lien ; un compte supprimé puis recréé garde sa date de création (pas de
  2e essai). Un seul processus gunicorn (-w 1) : le verrou suffit. Reste ouvert : une AUTRE identité (autre Google, Apple
  au lieu d'eBay) = un nouveau compte, un nouvel essai et de nouvelles limites. Décision de Mathieu à prendre.

## p168 — 30 nov 2026 · « eBay connecté » : un écran plein, puis l'accueil
- Mathieu (TestFlight, compte Apple test, Profil › Mon compte › Compte eBay) : « après la connexion réussie sur eBay, ça
  devrait marquer connexion réussie, ensuite un peu de loading, après rediriger vers la page d'accueil ». Journal Render
  (18 h 42 UTC) : ebay-lier → ebay_retour → /auth/terminer 302 vers /#reglages/ebay-ok : la connexion avait RÉUSSI, mais l'app
  revenait au Profil avec un toast de 4,5 s ; la feuille « Compte eBay » semblait rester sur « Pas encore connecté ».
- Maintenant (vueReglages('ebay-ok') → ecranEbayOk) : écran plein « ✓ eBay connecté · Compte <pseudo> relié · On prépare ton
  accueil… », la synchro part en arrière-plan, et l'accueil s'ouvre après 2,6 s. Mouvement réduit respecté.
- ATTENTION (même journal) : ce compte Apple test a relié le MÊME eBay que le compte principal de Mathieu → _unifier_ebay a
  fusionné le compte principal (1027 cartes, 31 suivies) DANS le compte Apple test, et l'ancien compte renvoie maintenant
  vers lui (rien d'effacé). Vérifier avec Mathieu que tout y est (cartes, admin, Pro offert).

## p169 — 30 nov 2026 · la saison LNH bouge la cote du joueur ; la Collection après une fusion ; l'app eBay
- Mathieu : « Evan Bouchard, top 3 défenseur, comment ça se fait que c'est un B ? » ; « un excellent joueur qui a une moins
  bonne saison, sa cote va baisser d'une demi-cote certainement ». Avant : la forme ne comptait que dans l'Indice et le
  demi-cran « en feu » ; et ce demi-cran était +4 points : un B (68) restait B (72 < 73). Corrigé : `bareme_iq.cran()` =
  la lettre suivante de l'échelle (E D C C+ B- B B+ A- A A+), utilisé pour « en feu » au niveau joueur (Tendances, fiche,
  liste des A/B). Le +4 des CARTES (score_slab) est inchangé.
- `indice_joueurs.saisons()` (stats LNH publiques, patineurs, ≥ 15 matchs, ≥ 40 joueurs à la position) : +1 « élite »
  (top 10 D / top 20 attaquants aux points par match) ; +1 « au-dessus » (≥ 130 % de ses 2 dernières saisons et top 30 D /
  60 A) ; −1 « sous ses standards » (réf ≥ 0,55 D / 0,80 A et ≤ 75 %). Une légende ne baisse pas. Rangé dans l'indice
  (`saison`), appliqué dans `note_joueur` (donc aux cartes aussi), plafond A (jamais un A+ par la saison), plancher C ;
  jamais sur une cote donnée par Mathieu dans « SlabIQ demande ». cote_marche classe ses lettres sans la saison
  (`saison=False`, pas de boucle). Fiche joueur : case « Saison ▲ 1er D » / « ▼ −32 % ». Tests du site refaits
  (empreinte a155a68a…) : mêmes chiffres publiés. Actif au prochain calcul de l'indice (chaque heure).
- Carte Austin Wolf « disparue » de la Collection : pas effacée. Journal : 18 h 42 59 UTC fusion (même eBay, 1027 cartes)
  dans le compte Apple, puis 18 h 43 11 « 1 copie(s) automatique(s) remise(s) dans Achetees » : la correction unique du
  20 nov (auto_coll_corrige) a été REFAITE dans le compte neuf sur la carte fusionnée. Corrigé : la fusion marque les
  corrections uniques comme faites ; la correction ne touche que les copies d'avant le 21 nov ; `_reparer_collection_fusion`
  (une fois par compte) remet dans la Collection une carte « achat eBay » en Réserve qui était dans la Collection d'un compte
  fusionné ici (même titre et photo).
- Mini-courbes des Tendances : RÉELLES (marche_joueurs._depuis : un point aux 4 semaines sur 12 mois, puis aujourd'hui ; des
  niveaux relatifs des ventes, jamais un prix), mais l'échelle de chaque courbe est étirée du min au max.
- « Pourquoi ça ouvre pas direct dans l'app eBay ? » : le code (ouvrirEbayApp, 31 oct) attend le module AppLauncher, qui
  n'était PAS dans mobile/package.json (même cause que l'achat, p166) : repli sur la fenêtre Safari. Ajouté
  @capacitor/app-launcher ^8.0.1 (npm ci + cap sync ios : 9 modules). Ne compte qu'au PROCHAIN build, après la revue d'Apple.
- « Je pouvais switch d'account et là je peux pu » : session neuve apres la deconnexion -> l'admin doit etre reconfirme (code
  sur l'iPhone) ; la pastille de vue (ADMIN/PRO ▾) disparaissait sans rien dire. Elle reste maintenant, « ADMIN » + cadenas
  (data-admin2 -> feuilleVerifAdmin), seulement si admin_a_verifier (le compte admin). Mathieu a confirme avec le code.
- « Pourquoi y'a des fractions et des % ? » (Breaks, détail d'une place) : sous 5 % c'était « 1 sur N », au-dessus des % :
  les deux côte à côte. chanceTxt : des % partout (12 %, 1,5 %, 0,74 %, « < 0,01 % »), jamais « < 1 % » ; le détail de
  la place (big) utilise la même fonction.
- Barre de sélection de l'Inventaire : au cell, le ✕ sortait du cadre (Toutes, Retirer, −%, Consigner, ✕ sur une rangée).
  Deux rangées au cell (compte + Toutes + ✕ ; puis les actions à largeur égale), une seule à l'ordi avec le ✕ au bout.
  Vérifié en 390 px et 1280 px (le ✕ à 13 px du bord).

## p170 — 30 nov 2026 (soir) · le sport en petit cercle, Ovechkin evergreen, la mise ouvre l'annonce dans l'app eBay
- Accueil admin au cell (capture : « pourquoi t'as mis les sports en haut ? ça a tout shrinké les cases ») : la rangée NHL/MLB
  (htmlSports, admin seulement) poussait les tuiles. Au cell (< 700 px), la rangée est cachée ; un petit bouton « NHL » au bout
  de la ligne « Bonsoir » (htmlSportMini, data-spm) ouvre le choix des sports (ouvrirChoixSport, le même pop que la colonne de
  gauche). Le salut s'écrit dans #acc-salut2 .acc-salut-t. Vérifié au cell (393 px) : tuiles entières, pop OK.
- Evergreen : la YG PSA 10 d'« Alexander » Ovechkin n'était pas evergreen (liste : « Alex Ovechkin »). evergreen.meme_joueur :
  même nom de famille et prénom qui commence pareil (3 lettres et +). L'empreinte SlabIQ ne bouge pas (evergreen.py hors
  FICHIERS). Et la fiche « pourquoi » sans raison disait « une carte courante d'un joueur peu suivi » même pour un A+ : la
  phrase suit la note maintenant.
- « M'amène pas à la bonne place » (Miser → l'app eBay s'ouvrait sur Mon eBay) : sans AppLauncher (build actuel), repli
  ebay://launch?itm= qui ouvre l'app sans l'annonce → ebay://link/?nav=item.view&id=. À confirmer sur le cell.
- Radar Admin / Platine (« juste le Pro qui est à la bonne entête ») : rondsDeals rend maintenant la rangée du Pro (.d-barre.dm :
  « Mon radar » = feuilleFiltresDeals, loupe = le champ dq-bar prend la place, × le referme, tri = #dr-tri). Au cell, les
  pastilles admin de la rangée des onglets (prochain tour, Enchères, vérifiées, outils) sont cachées ; outilsDansMonRadar les met
  en boutons en haut de la feuille « Mon radar » (elles cliquent les boutons d'origine). À l'ordi : la rangée + le champ
  toujours visible. Vérifié en 393 px et 1440 px avec deals_liste simulé.
- Site : effets 3D au défilement (Mathieu, vidéo d'une pub « websites with Claude » : « j'aime les effets 3D quand tu scrolles ;
  à quelques places, sans alourdir, avec nos stats, nos tests, des slabs »). ui/site-3d.js (canvas 2D, sans librairie, ~8 Ko,
  chargé en defer par site_base, public dans _PUBLIQUES) : (1) les 3 cartes de l'accueil s'inclinent en 3D (souris, défilement) ;
  (2) sous le comparatif SlabIQ, 100 cartes arrivent en 3D et s'allument selon le test (lu dans --w des barres, donc à jour à
  chaque test) ; (3) « En résumé » : un slab de points holo éclaté qui se forme quand on arrive ; (4) les blocs des sections se
  redressent en 3D une fois vus. Rien avec « moins d'animations » ; chaque animation tourne seulement à l'écran.
  (5) page SlabIQ : un « A+ » de points holo dans l'en-tête (à droite), qui se forme à l'arrivée et se défait en descendant.

## p171 — 1er déc 2026 · le slab et le A+ « complets », le tableau des tarifs plus compact
- Mathieu (captures du site en ligne) : « quand on est rendu sur la ligne, ça doit être complet, là c'est encore un tas de pixels »
  (le slab d'« En résumé », puis « là aussi » pour le A+ de la page SlabIQ). Les points se forment, puis l'objet devient PLEIN et se
  tient droit : le slab (boîtier, étiquette holo, carte, « A+ ») dès que le haut de la section passe 60 % de l'écran ; le A+ en
  dégradé holo 2 s après l'arrivée. Ils redeviennent des points en descendant. Le A+ est plus petit (il était coupé en haut).
  À l'ordi, « En résumé » laisse une colonne de 32 % à droite pour le slab (avant, les tuiles le cachaient).
- Tableau « Gratuit ou Pro : tout est là » : rangées serrées (8 px), la précision sur la même ligne à l'ordi, 900 px de large au
  plus, les valeurs sur une ligne.

## p172 — 1er déc 2026 · « Doublon ? » au lieu de « Dans l'inventaire ? » sur une carte déjà dans l'inventaire
- Mathieu (capture, onglet Inventory, Luca Cagnoni) : « pourquoi elle me demande si la carte est dans l'inventaire quand je suis
  dans l'onglet inventaire ? ». C'était la copie ajoutée toute seule depuis l'achat eBay, qui ressemble à une AUTRE carte de son
  inventaire (même joueur, titre proche). La pastille dit maintenant « Doublon ? · touche pour vérifier » ; la fenêtre montre
  l'autre carte, « C'est la même : garder une seule » (la copie s'efface, l'achat est relié à l'autre) ou « Non, ce sont 2 cartes ».
  Une carte achetée PAS encore dans l'inventaire garde « Dans l'inventaire ? ».

## p172 (suite) — 1er déc 2026 · Radar : « SlabCoach | Mon radar » dans la même pilule
- Mathieu : « il choisit ses joueurs dans My Radar, mais My Radar lui montre un paquet d'autres affaires : il va se dire que son
  filtre ne marche pas ». La grosse pilule « Mon radar » devient deux onglets, même hauteur, même place (Pro, Platine, Admin,
  Gratuit) : « SlabCoach » (le radar d'avant, les meilleures cartes pour tous) et « Mon radar » (SEULEMENT ses joueurs et ses
  équipes, B+ et mieux, la meilleure note d'abord). La roue à droite : ses réglages (comme avant). Choix gardé sur l'appareil
  (`lr_rv`) ; 1re fois : « Mon radar » s'il a déjà des choix.
- Une équipe choisie (« Oilers ») : les cartes de ses joueurs actuels (series.equipe_de : les alignements de la LNH, posés sur
  chaque annonce comme `eq` dans _pastilles_radar) ou le nom du club dans le titre (sauf Stars, Wild, Kings, Jets, Blues,
  Lightning, Devils : trop de faux, « Rising Stars »…).
- Vide : « Aucune carte B+… » + « Changer mes choix » / « Voir le radar SlabCoach ». Le nombre de l'accueil reste celui du radar SlabCoach.

## p173 (suite) — 1er déc 2026 · site : effets au cell, « La preuve », Google en anglais
- « Je remonte, toutes les petites cartes ont disparu, écran noir » : sur l'iPhone, la barre de Safari qui revient envoie un
  « resize » ; redimensionner une toile l'efface. toile() ne touche plus la toile si sa taille ne change pas, et les 100 cartes
  se redessinent (finies) si elle change, et chaque fois que la grille revient à l'écran (Safari peut vider une toile
  sortie de l'écran ; 2e capture de Mathieu, 10 h 34).
- Accueil au cell : 26 px (au lieu de 72) entre l'en-tête et « Hockey · … » (« pourquoi un si gros espace ? »).
- « La carte derrière, c'est bizarre » / « le A+ en arrière » : au cell, le slab d'« En résumé » a sa place entre le titre et
  les chiffres (300 px), le A+ de la page SlabIQ au-dessus du titre (170 px) ; pleins, plus pâles derrière le texte. L'ordi inchangé.
- Menu « La preuve » → /slabiq (en haut) au lieu de /slabiq#tests (presque en bas au cell).
- Google : _langue() sert l'ANGLAIS sans langue demandée (Googlebot n'en envoie pas : il lisait le français) ; hreflang en
  (adresse simple) / fr (?lang=fr) / x-default ; chaque version a sa canonical ; JSON-LD SoftwareApplication sur l'accueil.
- « Mon radar » avec les Rangers : aucune carte. Une équipe = UNE recherche des annonces les plus récentes de 5 joueurs (cartes
  de base, C ou D) et sans le filtre hockey (les Rangers du Texas). _radar_annonces_equipe : hockey seulement, 8 joueurs, et une
  2e recherche (Young Guns, auto, patch, /99, PSA 10) de ces joueurs, mise en premier (tests/test_radar_equipe_bons.py).
  Au cell, « Mon radar » lit d'abord le profil frais du serveur.

## p175 — 1er déc 2026 · la page Hockey et les comparaisons Card Ladder / Market Movers
- Mathieu : « on est très, très NHL : le sport le plus avancé de l'app ; aucune app n'est avancée côté hockey » ; « une lettre pour
  savoir vite si une carte vaut la peine, même si on n'est pas tout le temps dans le hobby » ; « quand le monde tape Card Ladder ou
  Market Movers, on doit sortir aussi » ; « oui pour la page hockey aussi ».
- /hockey (ui/site_hockey.html) : la saison LNH dans la lettre, les échanges, les chances de séries, les Young Guns, les sets
  cultes, Mon radar par équipe ; la lettre pour celui qui revient dans le hobby. Aucun prix, aucun chiffre nouveau.
- /vs/card-ladder, /vs/market-movers (server.COMPARAISONS, page_vs) : un tableau SlabCoach / eux. Ce qu'on dit d'eux vient de leur
  fiche App Store US lue le 1er déc 2026 (lien sur la page) : Card Ladder Pro 19,99 $ US/mois, Market Movers 9,99 à 49,99 $ US/mois,
  anglais seulement, aucune lettre ni le hockey sur leur fiche. Leurs forces sont dites (historique des ventes, indices ; prix,
  ratios, Deals « Great Deal »). « Marque de son propriétaire ; SlabCoach n'y est pas affilié. » À RELIRE quand leurs prix changent.
- « Hockey » dans le menu (ordi et cell), le pied de page (qui passe à la ligne au cell : les liens étaient coupés) et le plan du
  site ; « Hockey · les autres sports bientôt » de l'accueil mène à /hockey. Au cell, le tableau de comparaison en cartes.
- Mathieu, 11 h 02 : « pas mettre directement [ce concurrent] : on ne doit pas nommer direct le compétiteur ». La page de comparaison
  du concurrent hockey canadien est retirée avant d'être publiée ; son nom n'apparaît nulle part sur le site (tests/test_site_hockey_vs.py).
- Titre de /hockey : « Les cartes de hockey, en une lettre. » (Mathieu : « L'app des cartes de hockey. Pour vrai. », c'est bizarre).
  Chaque page vs lie les autres ; /hockey lie les deux.

## p176 — 1er déc 2026 · le comparateur de prix des boîtes (Pro)
- Mathieu : « démolir [le concurrent hockey], c'est offrir tout ce qu'il offre, en beaucoup mieux, et plus encore » ; leur cœur =
  le prix des boîtes scellées dans des dizaines de magasins. Choix : « Comparateur de boîtes », puis « Pro ».
- boites_prix.py : 8 magasins canadiens sur Shopify (MAGASINS : Gamebreakers, HPW, Cardboard Memories, Rémi Card Trader,
  La Pioche, Shopville, AC Games, Wizard's Tower ; à compléter). Leur recherche publique (/search/suggest.json), une par produit
  du catalogue et par magasin, une seconde entre deux appels, aux 12 h (boucle de server.py). Le bon produit : saison + mots du
  set (le plus précis gagne), une BOÎTE HOBBY (pas case, pack, blaster, tin, holiday, place de break). Une fiche à plusieurs
  formats : la variante « Box » lue dans la fiche. Prix aberrants (hors ½ à 2× la médiane) écartés avant de choisir l'offre
  de chaque magasin ; un lien qui sort du site du magasin est écarté. Fichier : DONNEES/boites_prix.json.
- Api.boites_prix(produit_id) : Pro (essai compris) et admin ; en Gratuit, seulement le nombre de magasins (verrou → feuillePro('boites')).
  Prix des magasins (pas d'eBay) : la licence eBay ne s'applique pas. + le verdict de la boîte (ouvrir / garder scellée) du catalogue.
- Breaks : une ligne « Meilleur prix 150 $ · Gamebreakers · 4 magasins › » sous le produit ; la feuille : meilleur prix, écart
  avec le prix habituel des magasins, verdict, chaque magasin (stock, lien), « avant taxes et livraison ; SlabCoach ne touche rien ».
- À venir : alertes de baisse sous un prix, une page publique des prix des boîtes (Google), plus de magasins.
- Baisse de prix eBay (sélection, « % ») : « une loading bar un peu plus sexy » (11 h 29). progEbayHtml / progEbayCarte /
  progEbayAvance : le gros compte holo « 19 / 43 », le %, une barre holo qui avance d'un cran par annonce (reflet qui passe),
  la carte en cours (photo, nom, ancien → nouveau prix), « ✓ 18 mises à jour · ✕ 1 refusée », puis « C'est fait » et la barre
  pleine 0,65 s avant de fermer. Mouvement réduit respecté.
- « Le loading arrête quand je sors de l'application » (11 h 32) : la baisse en lot tournait dans l'app (iOS la met en pause).
  Api.ebay_prix_lancer(items) lance un fil sur le SERVEUR (contexte du compte copié), Api.ebay_prix_suivi(id) dit où il en est ;
  l'app lit aux 700 ms (au retour, la barre saute à la vraie place) ; un lot par compte ; gardé 1 h après la fin ; écriture
  eBay + geste lourd dans server.py (tests/test_prix_lot_serveur.py).
- « 4 refusés : le prix est plus bas que la limite d'acceptation des offres ; il faut changer cette limite automatiquement et
  l'enlever, c'est plus simple » (11 h 33) : quand un seuil d'offres bloque un prix, les seuils (acceptation ET refus
  automatiques) sont RETIRÉS (Trading : DeletedField ; Inventory API : bestOfferTerms sans les seuils) ; les offres restent
  permises. Avant (21 nov) : ils baissaient dans la même proportion. L'erreur d'eBay en français est reconnue aussi
  (« refus automatique », « acceptation automatique », « meilleure offre ») : c'est sans doute pourquoi les 4 passaient à côté.
  Les refus restants s'affichent à la fin, carte par carte, avec la raison d'eBay.

## p178 — 1er déc 2026, midi · Breaks : moins de bruit ; prix des boîtes : 12 magasins, bonne recherche, tendance
- Mathieu (capture Tableau : « 2 magasins ? il y en a probablement 20 ») : la recherche des boutiques Shopify classe par
  pertinence et rend 10 produits ; « 2025-26 tableau hobby » ramenait Series 2, Extended… pas Tableau (vérifié chez Cardboard
  Memories). Maintenant 2 recherches par produit et magasin : les mots du set + « hockey », puis saison + mots du set, limitées
  au titre (fields=title). + 4 magasins vérifiés : Miraj Trading, 401 Games, Eastridge (Tableau en tête), West's (à confirmer).
  Les boutiques WooCommerce (CloutsnChara, Breakaway) ne répondent pas à une lecture : pas encore.
- « Le trending des prix des boîtes » : boites_prix garde chaque jour le meilleur prix en stock et la médiane des magasins
  (400 jours) ; tendance(pid, 30) ; la feuille dit « Prix des magasins −6,2 % depuis le 31 oct. » + petite courbe (après
  quelques jours de suivi). Aucun prix d'eBay (le prix vendu des boîtes sur eBay = admin / Platine seulement, licence).
- « Un gros trou sous J'achète / Je fais un break » ; « 56 pitons, lourd à l'œil » ; « l'espace entre les cases » : la bande fixe
  vide ne prend plus de place (−16 px sur l'écart du flex) ; le produit devient un titre (plus de boîte ni de vignette), le
  meilleur prix une ligne de texte dessous ; un seul espacement de 10 px.
- « La tuile devrait s'appeler Breaks & Sealed : le monde ne sait pas qu'il peut voir le prix des boîtes » : tuile et titre
  « Breaks & scellés » / « Breaks & sealed », sous-titre « Prix des boîtes et juste prix d'une place ».
- 12 h 48 (Mathieu : « encore juste 2 magasins ? ») : la passe de 12 h 12 avait l'ancienne recherche et 8 magasins, et la suivante
  n'arrivait qu'aux 12 h. boites_prix.VERSION (2) : une nouvelle version de la recherche ou une autre liste de magasins relance une
  passe tout de suite (la boucle du serveur, ~3 min après le démarrage puis chaque heure). À monter à chaque changement de recherche.

## p180 — 1er déc 2026, 13 h · la page Hockey « vendeuse »
- Mathieu : « augmenter la qualité de l'information ; il faut être vraiment vendeur ; que la personne soit ultra convaincue en
  lisant cette page, qu'on est la solution pour elle ». /hockey en recette : l'accroche (une lettre avant d'acheter, la LNH dans la
  note, 14 jours, « testé sur 236 349 ventes »), la douleur (versions, payer trop cher, soirées à chercher), la réponse (la lettre),
  la preuve (le comparatif de l'accueil « seul ou avec SlabCoach » + « 4× plus de reventes »), le hockey (6 tuiles), l'usage
  (magasin, eBay, boîtes, breaks, collection, vendre), les objections (pas expert, mon équipe, si ça ne me plaît pas, autres
  sports), l'appel final. Chiffres : iq_publie (ui/slabiq_tests.json) et le bloc <!--vs--> de site_accueil.html, injectés par
  _page_vitrine (balises HK_) : toujours les derniers tests, jamais un chiffre écrit à la main. Aucune affirmation « les seuls ».

## p181 (1er dec 2026) — le film de l'accueil
- Mathieu : « une banniere video hero… cinematographique, qui accroche, vend, montre l'app ». 20 s en boucle, sans son, 4:5,
  a la place des 3 tuiles du hero (elles montraient des prix d'exemple « En vente sur eBay »).
- Fichiers : ui/film/hero_fr.mp4 / hero_en.mp4 (~1,7 Mo, H.264 faststart) + affiches .jpg. Source : /home/claude/pubs/reels/hero.html
  (rendre(t), ?lang=&w=&h= ; 16:9 aussi : 1600x900). Rendu : hero_film.py (une video par scene, concat -c copy).
- Langue = html lang ; « reduire les animations » = l'affiche seule ; hors ecran = pause. /film/ est public (_PUBLIQUES), mp4 cache 1 jour.
- Textes : rien de plus que mesure (690 k+ = iq_publie ; prix de boite = magasins, pas eBay ; magasins anonymes « Magasin 1 »).
- Test : tests/test_site_film.py.

## p182 (1er dec 2026) — films IA SlabCoach + Clear Cut de base = D
- **Films** (Mathieu : « c'est pas epic… », puis « 15 s ou moins, pas gaspiller de credits », puis « le branding doit etre DANS
  la video, pas un ajout »). Faits dans Canva (create-video), ranges dans le dossier Canva « SlabCoach » (FAHcgkGYKN4), jamais
  avec Onetwelve. La limite IA du 1er modele est epuisee (2 films de 20 s : VAHcgr-Rj8k, VAHcgwXnXOg, avec etiquette collee =
  REFUSE par Mathieu) ; les 3 films retenus sont faits avec l'autre modele (15 s, 768p) en donnant NOTRE slab comme reference
  (asset Canva MAHcg7Y4vr0 : photo du slab avec l'etiquette SlabCoach, filet holo, A+ SLABIQ) : la carte (VAHcgzeKlzM),
  le Radar (VAHcg1uDe90), Grader ou pas (VAHcg6Lvko0).
- Telechargement : le bac a sable ne joint pas media.canva.com ; Claude in Chrome ouvre l'URL de telechargement -> fichier dans
  les Telechargements du PC -> device_stage_files. Envoi a Canva (upload) : idem bloque ; on cree un <input type=file> dans une
  page canva.com dans Chrome, file_upload depuis /home/claude, puis fetch POST vers l'upload_url.
- Montage : /home/claude/pubs/reels/montage.html (?src=images&fps=24&n=&plan=&coupe=&haut=&bas=&basp=) + montage_film.py
  (NSRC = nb d'images source). Mots qui claquent, vrais ecrans de l'app floutes (prix eBay, photos de vendeurs, nom, montants),
  fin logo + slogan + bouton ; version site (4:5, sans son, « mini » : logo seul, le H1 et le bouton sont deja sur la page) ;
  version reel (9:16, avec la musique du film). Pas plus de 2 rendus a la fois (Chrome plante).
- ATTENTION transfert de binaires vers le PC : device_commit_files REENCODE les images et videos (md5 different). Passer par
  base64 (.b64.txt dans Telechargements\slabcoach_tmp, puis base64 -d dans device_bash).
- Accueil : ui/film/hero_fr|en.mp4 (+ .jpg) = le film « la carte » (slab natif).
- **SlabIQ** (Mathieu : « 2024-25 UD Extended Series All-Star McDavid #667 Clear Cut » notee A : « type D, base Clear Cut de
  Series 1-2-Extended, ca vaut pas grand-chose ») : bareme_iq.py `FLAGSHIP` + raison `clear_cut_base` (D) : Clear Cut + Series 1 /
  Series 2 / Extended, sans YG, sans auto ni patch. Inchanges : YG Clear Cut (A+), le produit UD Clear Cut (A), Manga et Color Blast
  (A). Libelle app « Clear Cut de base ». Tests du site refaits et PUBLIES (« Publie ») : accord 0,692 -> 0,689, corrections 118 ->
  117, Radar Pro identique (735 achats, 87,8 %). Test : tests/test_clear_cut_base.py.

## p183 (1er dec 2026) — verifier le prix a partir d'un texte
- Mathieu : une carte vue sur Facebook Marketplace (pas eBay) : « il rentre le nom du joueur, la carte, fait Enter, voit les
  annonces de la meme carte, dit c'est celle-la, clique et voit ». Le serveur le savait deja (`Api.verifier_prix(item_id=None,
  titre=texte)`) ; ajoute dans l'app :
  * Radar : sous la recherche, une ligne « Verifier le prix de « … » sur eBay » (des 3 lettres) ; Entree fait pareil.
  * Scanner (choixCamera) : « Pas la carte devant toi ? Ecris-la… » -> `feuilleTexteVerifier()` (un champ, un bouton).
  * La feuille (`feuilleVerifier('', texte)`) : achats immediats (le moins cher d'abord) et encans, chacun avec « C'est celle-la »
    (data-verif = l'annonce : re-verifie cette carte precise), « Voir les ventes sur eBay », « Changer la recherche ».
  * Licence eBay : annonces telles quelles + lien vers les ventes terminees, jamais de mediane ni de prix suggere.
  * `verifier_prix` est maintenant dans `_LOURDS` (plafond des gestes couteux). Test : tests/test_verifier_texte.py.
- p184 (1er dec, 15 h 59, Mathieu : « Jake Oettinger Artifacts /65 » tape a la main -> 0 et 0, « marche pas fort ») : un texte
  tape est rarement aussi precis qu'un titre. `verifier_prix` sans item_id rend aussi `proches` : les annonces de la meme
  recherche eBay (cache) qui contiennent le nom du joueur, hors la meme exacte (16 max, telles qu'eBay les rend, frais reels).
  La feuille montre « Pas la meme exacte. Annonces proches : touche la tienne » avec le titre sous chaque prix ; les cases
  0 / 0 sont cachees quand rien d'exact. Si eBay plante sur les deux recherches : « eBay ne repond pas ».
- p185 (1er dec, 16 h 35, Mathieu : « sur le slab c'est ecrit n'importe quoi, ca fait AI ; mettre un nom genre John Doe ») :
  l'IA deforme les petites lignes. Nouvelle reference (asset Canva MAHchc3Cy3U) : 4 mots gros seulement (SLABCOACH, JOHN DOE,
  A+, SLABIQ), etiquette2.html dans pubs/reels. Film de l'accueil refait (VAHchewMT2M) -> ui/film/hero_fr|en.mp4. Le Radar et
  le Grading gardent l'ancienne etiquette (a refaire de la meme facon s'il le veut).

## p186 (1er dec 2026) — build iPhone automatique a chaque push qui touche l'app
- Mathieu : « a chaque fois qu'on fait une mise a jour dans GitHub, ca update sur l'App Store ».
- Rappel : l'app iPhone est une coquille Capacitor qui charge www.slabcoach.com (server.url). Tout ce qui est site/serveur
  arrive dans l'app des que Render deploie, SANS build ni revue d'Apple.
- codemagic.yaml : `triggering` (push sur main, cancel_previous_builds) + `when.changeset` (mobile/** et codemagic.yaml,
  sauf *.md) : un push qui change la coquille lance le build tout seul. Publication : TestFlight + `submit_to_app_store: true`,
  `release_type: AFTER_APPROVAL` (publie des qu'Apple approuve).
- Ce push-ci change codemagic.yaml : il lance le 1er build auto, qui embarque aussi @capacitor/app-launcher (en attente).
- A verifier par Mathieu dans Codemagic : l'app est reliee au depot avec un webhook (App settings > Webhooks).

## p187 (1er dec 2026) — fichiers des 3 posts de lancement
- ui/film/lancement/ : carrousel_1..5.jpg (1080x1350, test SlabIQ du 1er dec : 236 349 ventes, 87 % vs 13 %, 6x, 4x),
  la_carte.mp4 (reel John Doe), radar.mp4 (film Radar h3max v2 : slabs tous differents avec des lettres differentes, la lumiere s arrete sur le A+ et la main le prend ; carton final).
- Servis en public sous /film/lancement/ (pour que Buffer les prenne). Mathieu a dit OK au carrousel et a demande l'etiquette refaite.
- 2 dec 2026 : la_carte2.mp4 = reel « La carte » corrige (le petit texte « 14 jours offerts » ne chevauche plus le bouton : f3 a U*13.5 sous le CTA dans pubs/reels/montage.html ; « Apprise sur pres de 700 000 ventes reelles » : ventes_total = 691 901 dans slabiq_tests.json du 1er dec). Les brouillons Buffer pointent vers la_carte2.mp4.

## p188 (2 dec 2026) — accueil : « pres de 237 000 ventes de hockey »
- Mathieu : « on va retester souvent, ce chiffre va grossir » : la phrase sous le gros bouton de l'accueil dit « pres de » + le
  millier SUPERIEUR du nombre teste (236 349 -> « pres de 237 000 », EN « nearly 237,000 »). outils/site_iq.py : arrondi_haut() ;
  la page /slabiq garde le nombre exact. tests/test_audit_coherence.py accepte ce millier seulement apres « pres de / nearly ».
- Verifie : test_audit_coherence (978 verifications, 0 ecart), test_site_a_jour OK.
- p188 aussi (2 dec 2026, Mathieu, sa propre carte Oettinger Artifacts Emerald /65 : « 45 $ + 8 $ de shipping, pas 53 + 8, c'est dedans 2x ») :
  dans la fenetre d'une annonce (Pro et publique, source/src_app.html x2), la tuile Prix montrait `total` (prix + port) puis « + port ».
  Maintenant : Math.max(0, total - port) pour les prix fixes aussi (avant : seulement les encans). « Tu paies » ne change pas
  (total x taxe). Construit (construire_cloud) = identique, node --check JSOK.
- p188 aussi : codemagic.yaml donne a chaque build auto la version 1.0.<build> (Apple refuse de resoumettre 1.0.0, approuvee le
  1er dec) ; release_notes.json a la racine = le texte « Quoi de neuf » exige par Apple pour une mise a jour (fr-CA, fr-FR, en-US, en-CA).

## p189 (2 dec 2026) — audit avant les posts de lancement
- Banc d'essai : /home/claude/audit_dec2 (= origin/main du 2 dec 08 h 23 + corrections), serveur MULTI local 8432, compte /demo.
  Robot 22 ecrans x iPhone / iPhone SE / ordi x FR / EN ; explorateur 2 niveaux (Accueil, Radar, Vendre, Inventaire, Breaks,
  Profil, SlabIQ, Tendances, Bilan) ; parcours d'un nouveau compte ; reseau lent (chaque /api/ retarde de 1,5 s).
- Corrige :
  - Reseau lent + changement d'ecran : « Cannot set properties of null (innerHTML) » dans le Comptoir (rendreVenteInterne) et
    les Breaks (rendreListeBreaks, rendreCalc) : on ne dessine plus si l'ecran n'est plus la.
  - Accueil : tuile « Breaks & scelles » coupee sur iPhone SE (« Breaks & … ») et sous-titre coupe sur iPhone -> « Breaks »,
    « Boites et places au bon prix » / « Box & spot prices ».
  - Anglais : tout le bloc « Mon forfait » du Profil (web) restait en francais (« 0 photo sur 25 ce mois », Passer a Pro,
    Annule en tout temps, Gerer mon abonnement...) ; le message 429 du serveur (« Trop de demandes ») ; « Annonces actives » ;
    le nom par defaut d'un break aleatoire (FR : « Equipes au hasard ») ; les noms flous du Pro dans SlabIQ.
- Vu et correct : aucune erreur JS ni requete en echec sur les 22 ecrans (hors 429 voulus quand le robot va trop vite) ;
  les signalements « deborde » restants sont des textes coupes avec points de suspension ou caches (verifie sur captures).
- Suite complete sur audit_dec2 : 338 tests OK, 0 echec.

## p190 (2 dec 2026) — faire passer l'essai au Pro (« fait les tous go »)
- Source : doc « SlabCoach — Vendre comme les meilleurs » (analyse YouTube Supermetrics de Sabri Suby, Hormozi, Brunson + Adapty /
  RevenueCat 2026). L'essai est un « reverse trial » de 14 jours SANS carte (forfaits.py) : les idees sont adaptees a ca.
- Fenetre Pro (iPhone et web) : proAccroche() sous le titre, pas pour un abonne : « Une mauvaise carte peut couter une annee complete
  de Pro. » ; pendant l'essai : « Essai sans carte de credit : rien ne se facture a la fin. » ; iPhone : « · annule en tout temps »
  sur la ligne du prix Apple.
- Apres le 1er scan reussi (vers #valeur) : proApresScan() ouvre la fenetre Pro (motif scan1 : « Ce que tu viens de voir fait
  partie du Pro. ») UNE fois par appareil (lr_pro_scan1), 6 s apres, jamais par-dessus une autre fenetre ; pendant l'essai sur
  iPhone, demande aussi la permission des notifications (pour le rappel).
- Rappel la veille : Api.essai_rappel() appele chaque heure pour chaque compte (server._ebay_auto, MULTI) : une notification,
  une seule fois (comptes.essai_rappel_le), entre 30 h et 6 h avant la fin, de 10 h a 20 h (Toronto), lien #pro -> fenetre Pro.
- Bandeau de fin d'essai (3 derniers jours) : le bouton « Garder le Pro » aussi dans l'app iPhone quand l'achat integre est la.
- Prix inchange. tests/test_rappel_essai.py.
- p190 aussi (10 h) : la liste admin (ceo.py) : semis « lancement_2dec » (4 taches : Instagram posts de lancement + 15 min chaque
  matin, pousser la version du 2 dec ce soir, App Store achat Pro / sous-titre / nom du vendeur, 2 decisions marketing) et
  « clos_apple_2dec » (ap_accord, ap2_testflight, ap2_soumettre, g_stripe fermes avec leur raison). 26 ouvertes (18 a lui).
  tests test_ceo_apple / test_ceo_menage ajustes (Apple publiee). Tache planifiee « Liste Instagram du matin (SlabCoach) »
  (trig_01UBQ77ogDHJZ4ZKr8dhsCQT, 7 h 52 Toronto chaque jour) : 10 posts recents (IGPD2 HashtagSearchMedia recent_media ;
  top_media ramene de vieux posts ; pas de nom de compte ni d'abonnes dans cette source) + commentaire pret ; Mathieu clique
  lui-meme (Instagram interdit l'automatisation des likes, commentaires et abonnements : jamais).
- p191 (2 dec 2026, 13 h 40) : « Miser en lot » : une case sous le minimum d'eBay affiche « min N » en rouge sous la case, et le bouton dit « N mises sous le minimum d'eBay » au lieu de « Miser sur eBay (0) » (Mathieu : « pourquoi je peux pas miser ?! », 4 montants sous la mise actuelle). tests/test_mise_lot_min.py.
- p192 (2 dec 2026, 14 h 15 ; Mathieu : « pousse tout dans Apple ») : images App Store (7 FR, 7 EN, 1290 x 2796) dans mobile/appstore/fr|en, sous-titre « Ton coach de cartes de hockey » / « Your hockey card coach » (subtitle.txt) ; codemagic.yaml : etape « Fiche App Store » apres le numero de version : mobile/appstore/envoyer.sh 1.0.N (fastlane deliver, cle de l'integration Codemagic APP_STORE_CONNECT_*, seulement les langues deja chez Apple, overwrite_screenshots, jamais bloquant). Pas de nom de concurrent ni de prix tire d'eBay dans les images. NON verifie en vrai (1er build qui l'utilise) : lire le journal Codemagic « Fiche App Store ». tests/test_fiche_appstore.py.
- p193 (2 dec 2026, 14 h 45 ; Mathieu : « regarde toutes les cles API eBay » puis « oui go ») :
  1. API Finances (lecture) : scope sell.finances ajoute (ebay_compte.SCOPE_FINANCES, LR_SCOPE_FINANCES=0 le coupe, statut()["finances"]).
     etiquettes_envoi(jours) lit les transactions SHIPPING_LABEL (apiz, 90 jours, $ CA, remboursement = credit). Dans ebay_synchroniser,
     Api._maj_etiquettes : le cout de l'etiquette va dans port_paye des cartes de la commande (orderId via "api:ORDER:LIGNE", partage
     egal), seulement case VIDE ou le montant fixe de l'envoi auto (24 nov) ; un montant tape (meme 0) reste ; hors consignation ;
     profit refait (_profit_juste). Limites eBay : etiquettes achetees en lot (sans commande) et payees par PayPal : absentes.
     Il faut RECONNECTER eBay une fois (nouveau scope) ; avant, rien ne se passe (pas d'erreur).
  2. Alertes d'encans (Trading SetNotificationPreferences : OutBid, ItemWon) : abonnement chaque 30 jours par compte depuis la boucle
     horaire (server._ebay_auto, MULTI et heberge ; comptes.alertes_ebay_t ; refus -> reessai le lendemain). Adresse
     https://www.slabcoach.com/ebay/notifications/<cle> (cle = HMAC du Cert ID, 32 car. ; pas de Dev ID au serveur pour verifier la
     signature d'eBay). Route publique, POST exempte, 404 si mauvaise cle, toujours 200 sinon, doublons ignores (500 derniers).
     RecipientUserID -> compte par username (casse ignoree) -> Api.ebay_alerte_recue -> notification FR/EN (« Tu t'es fait depasser »
     / « Encan gagne »), lien #deals. tests/test_ebay_finances_alertes.py. Suite : 0 echec (test_radar_un_calcul : minutage sous
     charge, passe seul).
  3. Marketplace Insights + Buy Offer (miser en production) : diffusion limitee chez eBay ; brouillon de demande donne a Mathieu
     dans le chat, rien d'envoye.
- p194 (2 dec 2026, 19 h 30 ; Mathieu, vente Brodeur avec etiquette achetee : « aussitot que la connexion est faite, elle override
  ce que la personne ecrit ... ca devrait etre barre et gris ») : nouvelle colonne cartes.port_ebay. _maj_etiquettes REMPLACE
  maintenant tout envoi paye (tape a la main, 0, envoi auto) par le cout de l'etiquette eBay, le garde dans port_ebay et refait le
  profit ; etiquette remboursee en entier -> port_ebay NULL, port_paye 0 (case libre). carte_sauver ignore port_paye si port_ebay.
  App (feuilleVendue) : case grise et desactivee avec cadenas « Etiquette eBay » ; sans etiquette (timbre, vieille vente, PayPal) :
  case libre + phrase « une etiquette achetee sur eBay se remplit seule a la synchro ». Reglages eBay : alerte « Reconnecte eBay »
  tant que le scope sell.finances manque (statut().finances). Rien ne change sans reconnexion : a 19 h 10, Mathieu n'avait pas
  reconnecte (aucun /auth/ebay dans les journaux) ; la reconnexion lance tout de suite une synchro 90 jours, puis aux heures.
  Consignation : toujours exclue. tests/test_ebay_finances_alertes.py (mis a jour). Suite : 0 echec (radar_un_calcul : minutage).
- p195 (2 dec 2026, 20 h 30 ; alerte Aikido CVE-2026-137199, cross-spawn 7.0.6) : mobile/package-lock.json : cross-spawn 7.1.2
  (+ tar 7.5.24, correctif mineur). Outil de build seulement (CLI Capacitor sur le Mac de Codemagic), faille Windows seulement :
  aucun risque pour l'app ni le serveur (Python). Reste une alerte tar (corrigee seulement en tar 8, que @capacitor/cli ^7.5.3
  n'accepte pas) : ne pas forcer ; attendre une mise a jour de Capacitor. Pousser avec « [skip ci] » dans le message tant qu'une
  version est en revue chez Apple (un changement dans mobile/ relance Codemagic et une soumission).
- p196 (2 dec 2026, 20 h 35 ; Mathieu : « on doit poster en anglais ») : posts SlabCoach EN ANGLAIS SEULEMENT (legendes, visuels,
  textes alternatifs). Buffer : les 4 posts programmes (carrousel 3 dec 20 h, reel Radar 4 dec 20 h ; IG + FB) ont des legendes
  anglaises (5 mots-clics : #hockeycards #thehobby #youngguns #nhl #sportscards). Nouveaux fichiers ui/film/lancement/
  carousel_en_1..5.jpg (gabarit /tmp/lance/car_en.html, ecran = accueil anglais) et radar_en.mp4 (brut Canva « Radar John Doe v2 »
  recadre 1097x1920 -> 1080x1920, 30 i/s, carton final anglais fin_en.png en fondu 12,22 s / 0,54 s, son de radar.mp4). Apres le
  push : remplacer les assets des 4 posts Buffer (rappel programme le 3 dec a 12 h 07). Tache hebdo « Posts SlabCoach de la
  semaine (Buffer) » : prompt passe a l'anglais seulement.

## p199 — Voix des reels (3 déc.)
- Voix retenue : Kokoro (kokoro-onnx, Apache 2.0, aucun crédit requis), voix `am_puck` (« voix 3 »). Remplace Piper/LibriTTS.
- Modèle : github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/ (kokoro-v1.0.fp16.onnx + voices-v1.0.bin).
- Une humeur par phrase : vitesse, gain, ton (rubberband, formant préservé), pause. Grave pour la maladie, énergique pour les buts, triomphe pour le punch.
- Nombres écrits en lettres. Fond : la vraie carte de Mathieu (recto/verso) en mouvement, logo sans fond (logo_clair.png). Logo LNH au dos jamais cadré.
- Style narrateur (demandé par Mathieu) : script en morceaux courts avec pauses et révélations ; chaque morceau a sa vitesse, son volume et son ton. Musique générée en code sous la voix (bourdon + tic-tac au hook, accord mineur + battements de cœur pour la maladie, silence avant le retournement, pulsation majeure pour le match, montée de tension, accord triomphal), baissée automatiquement quand la voix parle. Scripts : /tmp/ep1/voix_k.py, son.py, rendu.py.
- 3 déc. midi : Mathieu choisit ElevenLabs (Eleven v4), voix « Alan Ace - Deep Cinematic Narrator », 3e génération, accélérée x1.25 en montage (atempo). Script avec balises [curious]/[whispers]/[serious]/[sad]/[excited]. Essai sur plan GRATUIT = pas publiable ; il faut le plan Starter puis regénérer avant de publier. Le texte est découpé en 9 phrases par détection des silences (timing.json).
- 1.0.24 soumise à Apple le 3 déc. 12 h 18 (Waiting for Review). La langue « French » (fr-FR) était vide : remplie avec les textes de French (Canada). envoyer.sh ignore désormais les langues absentes de la version en ligne (à pousser).
- 3 déc. 12 h 35 : description Google de /slabiq (balise description) disait « 415 000+ ventes » écrit à la main alors que la page affiche 690 k+. server.py : {VENTES_FR}/{VENTES_EN} remplacés par _desc_ventes() depuis ui/slabiq_tests.json (tranches de 5 000 vers le bas ; sans test : aucun chiffre). tests/test_desc_slabiq.py. À pousser.
- 3 déc. 13 h : les 7 reels montés (Reel_Ep1_Lemieux … Reel_Ep7_Hasek, 18-25 s), voix Alan Ace sur Starter (droits commerciaux), SANS [whispers] (Mathieu : « je déteste le whisper »), x1.25. Calage du texte : transcription ElevenLabs Speech to Text (temps de chaque mot) -> debuts.json. Outil : outils/reels/reel.py + eps.py (scènes, fonds carte, musique). Photos des cartes : inventaire SlabCoach (1238 Bourque, 78 Sakic, 1016 St. Louis, 217 McDavid ITG, 1233 Hasek), téléchargées une par onglet (Chrome bloque les téléchargements multiples). Ep 2 et 3 : pas de carte en main -> texte animé seulement.
- 3 déc. 14 h 30 : voix refaite (Mathieu : « on dirait qu'il jouit »). Choix « B » : Alan Ace, Stability 75 %, balises [curious]/[serious] seulement (jamais [excited], [whispers], [sad]), points au lieu de « ! », x1.2. Les 7 narrations générées en UNE fois (un seul téléchargement), découpées par la transcription ElevenLabs (temps de chaque mot).
- Arrière-plans : Mathieu veut aussi des images libres, « pas nécessairement eux, juste l'époque ou l'équipe, pour distraire ». Mixkit (licence libre, sans crédit) : 48384 patineur, 48383 silhouette, 9585 foule derrière le filet, 48510 foule. Wikimedia Commons (crédit en légende) : Mario_Lemieux_2001.jpg (Rick Dikeman), Defenseman_Ray_Bourque_1979.jpg (domaine public), Connor_McDavid_07042015.jpg (Connor Mah, CC BY-SA 3.0), Martin_St._Louis_2011-04-15.JPG et Marty_St_Louis_2007.jpg (Commons, licence à recopier de la page au moment de publier). Pexels et Pixabay restent bloqués.
- 3 déc. 14 h 40 : clip Mixkit 9585 retiré (filet de SOCCER, Mathieu : « c'est un net de soccer »). Remplacé par des photos Pexels d'une séance de hockey (images.pexels.com joignable ; ids 6468585-6468611 : gardien, célébration, banc, patins ; licence Pexels, sans crédit). Ep 5 : photos Wikimedia de St. Louis retirées (licence non vérifiée) -> Pexels. Vidéos finales dans ui/film/episodes/ep1_lemieux.mp4 … ep7_hasek.mp4 (à pousser) pour Buffer.
- Calendrier des reels (20 h Toronto, IG + FB) : lun 7 déc Ep1, mer 9 Ep2, sam 12 Ep3, lun 14 Ep4, mer 16 Ep5, sam 19 Ep6, lun 21 Ep7. Crédits en légende : Ep1 Rick Dikeman / Wikimedia Commons ; Ep4 Wikimedia Commons (domaine public) ; Ep6 Connor Mah / Wikimedia Commons, CC BY-SA 3.0.
- 3 déc. 17 h 15 : vidéos poussées (les 7 répondent 200). Buffer : forfait gratuit = 10 posts programmés au plus. Programmés : Ep1-Ep3 (IG reel + FB reel, 20 h). Ep4-Ep7 à ajouter quand des places se libèrent (après les posts du 4 et 5 déc). « #18 » remplacé par « No. 18 » (Instagram en faisait un mot-clic).
- 4 déc. 8 h : **note sur le SITE** (Mathieu : « 5 étoiles avec ou sans commentaire et cliquer envoyer », comme Apple). `avis_site.py` (une note par compte dans DONNEES/avis_site.json ; admin, démo et sandbox = « test », jamais comptés ni affichés). API : `avis_site_etat`, `avis_site_envoyer(note, texte, lang)`, `admin_avis_site`, `admin_avis_site_afficher(compte, visible)` ; `admin_resume.avis_site`. Écran : `momentPositif` → sur le web `noteSiteMoment` (3e réussite, 3 jours après la 1re visite, au plus aux 120 jours, jamais après une note ; clés lr_wnote_*) → `feuilleNoteSite` ; Profil (web) « Noter SlabCoach » ; l'app iPhone garde la fenêtre d'Apple (une fenêtre maison y serait refusée). Admin › « Avis du site » : un commentaire ne paraît sur la page d'accueil qu'après « Afficher » (4-5 étoiles, 25 caractères et plus, sans le nom, marqué « Collectionneur · slabcoach.com ») ; modifier son commentaire le remet « à approuver ». La moyenne du site s'affiche à part de celle d'Apple, à partir de 5 vrais comptes (`LR_AVIS_SITE_MIN_NOTES`). Test : `tests/test_avis_site.py`.
- 4 déc. 8 h : **Aikido** (capture de Mathieu). Corrigé dans le code : tar 7.5.24 → 8.1.2 (override dans mobile/package.json, CVE-2026-140235 ; @capacitor/cli fonctionne avec, essai fait ; Node 22 sur Codemagic) ; XML : `defusedxml` partout dans ebay_compte.py et nouvelles.py, sans repli sur xml.etree (l'avis SOAP d'eBay arrive sur une adresse publique ; `lire_notification` rend None si refusé) ; `assert` retirés (a_grader.py, outils/audit_api.py). Déjà corrigé, Aikido pas encore relancé : cross-spawn 7.1.2 (le scan date du 2 déc.) et l'écran masqué en arrière-plan (fait par SceneDelegate ; l'alerte vise AppDelegate). À Mathieu : HSTS (Cloudflare › SSL/TLS › Edge Certificates › HSTS ; le serveur l'envoie déjà), IP allow list GitHub (forfait Enterprise : à ignorer). Le changement dans mobile/ lance un build Codemagic (1.0.26) : rien à soumettre.
- 4 déc. 8 h 30 : **Admin › Abonnés refait** (Mathieu : « le nom, la date d'abonnement, s'il est encore abonné, son abonnement, les métriques les plus utilisées ; robuste, simple, efficace »). `admin.abonnes()` : par compte courriel, statut (pro, essai, offert, gratuit, **parti** = a déjà payé), source (Apple / Stripe), forfait (mensuel/annuel), `abonne_le` (forfait_debut de Stripe ou d'Apple ; sinon payant_premier_le), `forfait_fin` (renouvelle ou finit), annulation prévue, historique ; `stats` sur les VRAIS comptes (sans admin, démo, sandbox, relié) : payants (Apple/site), revenu/mois estimé, nouveaux payants 7/30 j, essais (finissent dans 3 j), conversion essai → payant, annulations prévues, partis 30 j, inscriptions 7/30 j, actifs 7/30 j. `comptes.maj` tient un journal `forfait_journal` (30 derniers changements de forfait + « annulation_prevue ») et `payant_premier_le` (seulement à partir d'aujourd'hui ; avant, la date vient de Stripe). Apple : `forfait_debut` = originalPurchaseDate (se remplit au prochain avis d'Apple). Écran : 8 chiffres, recherche nom/courriel, tri, filtres (Payants par défaut), export CSV, fiche détaillée. Corrigé au passage : une feuille ouverte depuis une fenêtre admin passait DERRIÈRE elle (la fiche d'un abonné ne se voyait pas) : `body.pop-ouverte .fond-feuille{z-index:10010}`. Test : tests/test_admin_abonnes.py.
- 4 déc. 8 h 25 : **heures du serveur** (capture de Mathieu « updated 13:22 ») : Render est en UTC et les dates sont gardées sans fuseau. `forfait().decalage_min` (0 sur Render) + `tServeur()` dans l'écran : `ilYa`, `heure`, `heureServeur`, l'en-tête du CEO convertissent à l'heure de l'appareil. Les données gardées ne changent pas (jamais changer TZ du serveur : les heures d'encans eBay comparent en UTC).
- 4 déc. 8 h 40 : **l'app iPhone sur le site** (Mathieu : « avons-nous une mention qu'on a une app et le lien ? » : non, aucune). `avis_app.injecter_app` (appelé par `_page_vitrine`) remplit, seulement si Apple renvoie la fiche (`en_ligne()`) : `{{APP_IOS_META}}` (balise apple-itunes-app : bannière de Safari sur iPhone), `{{APP_IOS_HERO}}` (accueil, sous « Essayer Pro »), `{{APP_IOS_BTN}}` (bas de chaque page), `{{APP_IOS_PIED}}` (pied de page). Le badge OFFICIEL d'Apple (accueil et bas de page) : ui/badge_app_store_fr.svg et _en.svg, tirés tels quels de toolbox.marketingtools.apple.com/fr-ca/app-store/ca/app/6827726629 (l'ancien tools.applemarketingtools.com ne répond plus) ; « /badge_app_store_ » ajouté à _PUBLIQUES ; 44-48 px de haut (Apple : 40 px minimum, jamais modifié). Le pied de page garde un lien texte. Test : fin de tests/test_avis_app.py.
- 4 déc. 9 h 10 : Abonnés (Mathieu : « je suis là 3 fois ») : ses comptes admin (mathieubourassa95/Apple, hallofcardz/Stripe, Mathieu Bourassa), la démo, le sandbox et les comptes reliés sont hors de tous les filtres et de leurs nombres ; filtre à part « Mes comptes et tests ». Seule vraie abonnée payante au 4 déc. : Dominique Fortier (Stripe, depuis le 24 nov.).
- 4 déc. 9 h 35 : (Mathieu : « tout voir dans ma page avec les tuiles colorées ; pas besoin de cliquer sur l'autre ») : la section Abonnés du CEO montre directement les 8 chiffres (tuiles colorées ceo-k) + recherche, filtres, liste et fiche (`adminAbonnes(relire, zone)` dans `#ceo-ab-z`, chargé à l'ouverture de la section) ; l'ancienne rangée de tuiles, le tableau « Derniers inscrits » et le bouton « Tous les abonnés » sont retirés. La tuile Admin › Abonnés ouvre toujours la même vue en fenêtre.
- 4 déc. 12 h 45 : **« Your bought cards » lent** (capture 94 %) : journal 11-22 s et 3-4 appels identiques simultanés. `achetees_tableau` = un seul calcul à la fois par compte (les autres attendent le même résultat), `_achetees_tableau0` = l'ancien corps ; prix proposé : cache `_ACH_PROP` 30 min, 3 s au plus dans la requête, le reste chauffé en fond (`_ach_prop_chauffer`, contextvars copié) ; photo semblable : budget 12 s → 4 s.
- 4 déc. 12 h 45 : **bande passante Render** (courriel : 70 % des 5 Go le 4 du mois) : la sauvegarde R2 envoyait le zip COMPLET (1,22 Go, 08:16 UTC) chaque nuit = 1,16 Go/nuit. `sauvegarde.envoyer` : complète le dimanche (ou sans base), sinon `slabcoach_AAAA-MM-JJ_diff.zip` (fichiers nouveaux ou changés depuis la complète, `BASE.txt`, `SUPPRIMES.txt`) ; base gardée dans DONNEES/sauvegarde_r2_base.json ; complète si le diff > 60 % ; `a_garder` garde toujours la dernière complète. Restaurer = la complète de BASE.txt puis le diff par-dessus. Test : tests/test_sauvegarde_diff.py (moto). Note : la sauvegarde R2 est donc ACTIVE (tâche « Sauvegarde de nuit : l'activer » à fermer quand Mathieu a testé UNE restauration).
- 4 déc. : publication automatique : la tâche du dimanche (trig_01NKVsuF14axcBDfW6qUNFQL) PROGRAMME directement (décision de Mathieu), Buffer gratuit (10 par canal), épisodes 4-7 dans son étape 0. Pub Meta 10 $/jour décidée : en attente que Mathieu connecte Facebook Ads dans Supermetrics (lien de connexion donné). Concours : carte d'environ 300 $ (il la choisit) ; participation = suivre + commenter en identifiant un ami ; tirage par un outil de commentaires ; photo du gagnant demandée sans obligation ; plus d'inscription à la Régie depuis le 23 oct. 2023.
- 4 déc. 12 h 55 : Achetées (Mathieu : Sergachev acheté le 29 juil., l'app disait « 14 days ago ») : eBay ne rend les achats que sur 90 jours ; sans achat relié, la date était l'ajout dans l'app. `date_ajout` dans `_achetees_tableau0` ; la tuile écrit « Ajoutée il y a » au lieu de « Achetée il y a ».
- 4 déc. 13 h 40 : **date d'achat à la main** (Mathieu : « y'a aucun moyen de voir passé 90 jours ? »). L'API d'eBay (GetOrders acheteur) s'arrête à 90 jours : rien à faire côté eBay. Colonne `cartes.date_achat` (TEXT, AAAA-MM-JJ, dans CHAMPS_CARTE ; `_date_achat` refuse le futur, avant 1980 et les formats inconnus ; vide = effacée). Priorité partout : achat eBay relié > `date_achat` > `cree_le` (inventaire : `achete_le`, `date_ajout`, « À mettre sur eBay » après 90 j ; Achetées ; analyse des ventes `jours` ; temps moyen pour vendre). Écran : `dateAchatLigne(z, c)` sous le bloc d'achat de la fiche (`#c-achat`), seulement si la carte n'est pas reliée à un achat ; enregistre au changement. Pour Mathieu : les dates de ses vieux achats viennent de ses courriels eBay « Order confirmed » (Gmail ; la date = l'heure du courriel, lue dans l'id Gmail). Test : tests/test_date_achat.py. (Note : tests/test_entrainement.py échoue dans la VM quand le disque a moins de 800 Mo libres ; passe avec LIBRE_MIN_MO baissé.)
- 4 déc. 14 h 10 : poussé (commit cd6c6f9, Render en ligne 14 h 07). 33 dates d'achat de Mathieu inscrites dans son compte (`carte_sauver` date_achat, titre vérifié avant chaque écriture), tirées de ses courriels eBay (commande, « your bid is winning », message du vendeur avec la fin de l'encan). Sans date : 946 (Black Diamond Team Logo Jumbos, rien de clair) et 1021-1026 (ajoutées 27-28 nov.). Clattenburg et Daniil But Extended achetées deux fois : date la plus récente. 35 cartes marquées « À mettre sur eBay ».

## p200 (5 déc. 2026) — « l'app est vivante » : données, réapprentissage, test du site qui se refait seul
Mathieu : « continuer à enregistrer des ventes pour nos statistiques ; l'app prend toutes les données qu'elle peut et devient meilleure en s'auto-ajustant ; quel indicateur me le montre dans l'admin ; est-ce que ça met l'app à jour seule ? » puis « fais les trois, on augmentera la mémoire si nécessaire, on doit être parfait, double check ».

**Constat (journaux et métriques Render du 5 déc.)**
- La collecte roule (510/1 419 recherches CompSniper, 999/4 950 TheCardAPI ce jour-là). Le Score SlabCoach n'avait PAS réappris depuis le 24 nov : refus « mémoire libre insuffisante » les 27 nov, 30 nov et 4 déc (il exigeait 2 000 Mo libres, il en reste ~1 300), et chaque refus coûtait 3 jours.
- **Le serveur a atteint sa limite de 4 Go le 5 déc. de 13 h 45 à 15 h 45 UTC et Render l'a redémarré à 15 h 52 UTC (10 h 52 à Montréal)** (« Instance restarted »). Deux processus : le maître de gunicorn (les tâches de fond y roulent) ≈ 1,5 Go 25 min après un démarrage, monté à 2,65 Go (2 056 → 2 650 Mo entre 13 h 10 et 13 h 35 UTC) ; le worker ≈ 1,1 Go. La soupape vidait les mémoires de confort sans rien rendre (« rendus 0 Mo »). Cause exacte de la montée : pas trouvée → le journal dira laquelle la prochaine fois (`server._gardien_memoire` : « Memoire : +N Mo d'un coup … » avec ce que fait chaque fil ; `LR_MEM_SAUT_MO`, 120 par défaut).
- Forfaits Render (render.com/pricing, 5 déc.) : 2 CPU/4 Go 85 $ (le nôtre), 2 CPU/8 Go 135 $, 4 CPU/8 Go 175 $. **Recommandé à Mathieu : 8 Go (+50 $/mois)** ; c'est lui qui change le forfait (Render → le service → Settings → Instance Type).

**1. Réapprentissage (`score_appris.py`)**
- `_ventes_base(…, max_n)` : ne lit que les ventes les plus RÉCENTES (2 × le nombre gardé) ; avant, les 365 jours étaient préparés en entier puis coupés (toute la mémoire y passait à mesure que la base grossissait).
- Mesure du 5 déc. (export du 26 nov, moteur léger, 300 arbres) : 60 000 ventes = pic 821 Mo ; 120 000 = 1 412 Mo, puis 1 324 Mo avec `_rendre()` (gc + malloc_trim entre les étapes). 90 000 ventes avec les 2 000 arbres du vrai apprentissage : ~1 150 Mo. Réglages : `MO_PAR_VENTE` 0,0105, `MO_MARGE` 600 (230 de base + 370 de réserve pour l'app), plancher `MO_LIBRES_MIN` 1 700 (avant 2 000 ; pas plus bas : plantages des 13-14 nov, et sous ~100 000 ventes le modèle ne bat pas celui en place). **Avec les ~1 300 Mo libres du forfait de 4 Go, le réapprentissage reste donc REFUSÉ (rouge dans « Données vivantes ») ; avec 8 Go : les 260 000 ventes prévues (`MAX_VENTES`), pic ~2,9 Go.**
- Un refus « mémoire » ne coûte plus 3 jours : réessai aux heures suivantes de la nuit (7, 8, 9 h UTC), au plus 3 par 20 h ; les 3 jours se comptent depuis le dernier essai qui a vraiment appris. `_gardien_memoire` : le processus de la nuit s'arrête seul si le libre du serveur passe sous `MO_ARRET` (200 Mo) et se désigne au système (oom_score_adj 1000) : l'app passe toujours avant. L'historique garde `libre_mo`, `ventes_max`, `pic_mo`. LE GARDE-FOU DE PRÉCISION N'A PAS CHANGÉ (≥ 0,85, pas plus de 0,01 sous la dernière mesure acceptée).
- Tests : `tests/test_score_reessai.py`.

**2. Section « Données vivantes » du CEO** (`donnees_vivantes.py`, `Api.admin_donnees`, `adminDonnees` dans l'écran ; menu Opérations)
- `base_ventes.instantane()` chaque heure (server.py) + à chaque ouverture : table `compteur_jour (jour, debut, total)` ; « ajoutées » = le total moins celui de la veille (vu_le ne peut pas servir : il change quand une vente est REVUE). Le compteur commence le jour de la mise en ligne ; la 2e courbe (ventes par date de vente, 30 jours) est complète tout de suite.
- 8 tuiles : ajoutées aujourd'hui / 7 j / 30 j, ventes en archive, recherches du jour, Score SlabCoach (précision, date), chiffres du site (date, d'où ils viennent), mémoire du serveur. Encadrés rouges = ce qui est bloqué, avec la raison du journal. « Ce qui s'ajuste tout seul » : collecte, score (6 derniers essais), test de prédiction de la semaine, chiffres du site.
- Les mêmes alertes montent dans « Aujourd'hui » du CEO (`ceo.py`, k « donnees », `resume(leger=True)`).
- Tests : `tests/test_donnees_vivantes.py`. Essayé à l'écran (ordi 1440 et téléphone 390).

**3. Le test publié du site se refait seul (`auto_iq.py`) — la tâche `g_c_auto`**
- Chaque heure `auto_iq.tick()` (server.py) : la nuit (10 h et 11 h UTC), si le dernier vrai test a 7 jours (`LR_SITE_TEST_J`) ou si l'empreinte des règles a changé, un processus à part : exporte les ventes (`exporter_ventes` : même format que l'export de l'admin, par tranches, aucun verrou tenu), lance `outils/tests_site.lancer` (le MÊME code que le test à la main), passe le garde-fou, publie dans `DONNEES/site_iq/publie` avec `outils/site_iq.ecrire` (le dépôt `ui/` n'est jamais touché).
- Le site lit par `auto_iq.fichier(nom)` (`server._fichier_site`, `iq_publie.chemin_publie`) : le résultat du serveur s'il est VALIDE (même empreinte des règles que le code en ligne, mêmes pages que le dépôt, pas plus vieux que le dépôt), sinon le dépôt. Une page retouchée par un déploiement est refaite avec le dernier résultat sans refaire le test (`republier_si_besoin`).
- Garde-fou (`garde_fou`) : mesure incomplète, doublons non exacts, Radar Pro pas meilleur que « seul », moins de ventes qu'avant (< 98 %) ou × 1,6 d'un coup, joueurs < 90 %, accord ± 0,03, Radar Pro / se revend ± 6 points, « A et A+ contre E » ± 2 : rien n'est publié, les anciens chiffres restent, alerte rouge dans « Données vivantes ».
- **Mémoire : allégé le 5 déc. au soir (voir p202) : 1 365 Mo au pic, 7 min 30. `LR_SITE_TEST_MO` = 1 900. Sous ce seuil : refus « mémoire » noté, orange, 2 par nuit, les chiffres du site restent.** Jamais en même temps que le réapprentissage (verrous croisés). `LR_SITE_TEST=0` coupe tout.
- Vérifié le 5 déc. : le test relancé sur l'export du 26 nov redonne EXACTEMENT les chiffres publiés le 1er déc (seule la date change) ; `auto_iq.publier` avec ce résultat écrit les deux pages identiques à celles du dépôt, à la date près.
- Le bulletin (`ui/slabiq_bulletin.json`, 4 dates, 50 min) reste fait à la main.
- Tests : `tests/test_auto_iq.py`, `tests/test_saut_memoire.py`.
- Vérifié le 5 déc. (banc complet, `reapprendre` de bout en bout sur l'export du 26 nov avec 1 300 Mo « libres » simulés) : 90 476 ventes, précision 0,9159 sur 27 755 ventes jamais vues, accepté, modèle exporté ; 24 minutes sur 2 cœurs.
- `tests/test_nouveautes.py` (test_chasse) échouait depuis le 5 déc. : ses ventes étaient datées du 20 oct en dur et sortaient de la fenêtre des ventes récentes. Date relative maintenant. D'autres tests ont des dates en dur (une quarantaine de lignes) : à surveiller. `tests/test_slabiq_test.py` passe seul (il dépasse son délai quand un gros calcul roule à côté dans la VM).
- Écran : une feuille « vide » globale existe (`.vide`) : ne pas réutiliser ce nom de classe (les barres vides du graphique s'appellent `dn-v`).

## p201 (5 déc. 2026, après-midi) — la mémoire du serveur : la cause trouvée, les gros calculs sortent du serveur
Mathieu : « 135 $ US par mois, ça commence à être très cher » → on reste à 4 Go (85 $) et on fait maigrir l'app.

**La cause (mesurée sur une copie des archives : 1,97 M de ventes, `/tmp/lean`, export du 26 nov)**
- Chaque « passe » lourde roulait dans un FIL du maître (la boucle `_valeurs_auto` de server.py, chaque heure). Pic de chacune, puis ce qui RESTE pris dans le processus après la fin (résultat effacé, gc, malloc_trim) : types de cartes 937 → 690 Mo ; sets cultes 664 → 642 ; joueurs clés 884 → 775 ; marché des joueurs 974 → 890 (230 s) ; valeurs des joueurs 872 → 236 ; cote marché 302 → 159 ; `base_ventes.ventes_titres(365)` seule : 650 → 627 (1,2 M de lignes en mémoire).
- Python ne rend presque rien au système : le maître garde pour toujours son plus gros calcul, et deux passes lancées dans la même heure (joueurs clés + marché des joueurs, une fois par jour chacune) S'ADDITIONNENT : c'est la montée de 2,0 à 2,65 Go du 5 déc. et le redémarrage par Render.

**Le remède (`enfant.py`)** : `enfant.fil(tache, nom, __name__, "passe_si_besoin", fin=…)` remplace `threading.Thread(target=tache)`. La décision « est-ce dû ? » reste dans le serveur (elle lit le disque) ; le calcul part dans `python enfant.py <module> <fonction>`, qui rappelle la même fonction et exécute `tache` sur place, puis meurt : toute la mémoire revient. Un seul enfant à la fois (verrou), seulement avec 1 100 Mo libres (`LR_ENFANT_MO` ; sinon il attend 30 min puis laisse la passe suivante réessayer), priorité basse, et c'est lui que le système arrête en premier (oom_score_adj 900). `LR_ENFANTS=0`, Windows ou lancement impossible : un fil, comme avant. Les résultats passaient déjà par le disque (`lire()` relit selon la date du fichier) : rien d'autre ne change.
- Converties : `types_cartes`, `marche_cles`, `marche_joueurs`, les sets cultes (par `enfant.sets_cultes_si_besoin`, appelée par server.py), `cote_marche` (passe de la semaine ; le balayage et le blitz, qui dépensent des crédits, restent dans le serveur : leurs compteurs sont en mémoire), et la valeur des joueurs du jour (`valeurs_maj.passe_enfant`, appelée par server.py).
- Preuve (même calcul, mêmes chiffres : 140 types, 1 002 638 ventes) : avec un fil, le processus passe de 15 à 942 Mo et reste à 766 ; avec l'enfant, il reste à 19 Mo.
- **`validation_iq.py` et `sets_cultes.py` NE SE TOUCHENT PAS pour ça** : ils font partie de l'empreinte des règles de SlabIQ (`empreinte_iq` : bareme_iq, score_slab, validation_iq, vitrine, sets_cultes, liquidite) ; une seule ligne changée périme les tests publiés du site (`tests/test_site_a_jour.py`). Les sets cultes passent donc par une fonction à part dans enfant.py (même règle, même calcul) ; la validation (pic 152 Mo) reste dans un fil.
- PAS converties (à décider avec le journal « Memoire : +N Mo d'un coup » une fois en ligne) : `tendance_sortes` (187 Mo, états en mémoire), `banc`, `simulation_iq`, `slabiq_expert`, `slabiq_test`, `a_grader`, `signal_joueurs`, `demande_legale`, `indice_joueurs`, la sauvegarde. Reste aussi à comprendre : les ~1,5 Go du maître 25 min après un démarrage et les ~1,1 Go du worker.
- Tests : `tests/test_enfant.py` (de vrais enfants). `outils/lancer_tests.sh` met `LR_ENFANTS=0` (un test remplace souvent une fonction du module : un enfant ne le verrait pas).
- Objectif : ~2 Go libres en régime normal → le réapprentissage du score (plancher 1 700 Mo) repart seul. Le test du site : allégé en p202 (seuil 1 900 Mo).

## p202 (5 déc. 2026, soir) — le test du site allégé ; le concours à 100 abonnés

**Le test publié du site prend 42 % de mémoire en moins (`outils/tests_site.py`)**
- Avant : le processus qui lance le test gardait les 691 901 ventes (824 Mo) pendant les deux passes de lettres, puis recevait le résultat complet de la passe « avant » alors qu'il n'en lit que le résumé. Pic total : 2 345 Mo, 653 s.
- Maintenant : les ventes sont écrites sur le disque (`rows_courant.json.gz`), effacées du processus, et la mémoire est RENDUE au système (`_rendre_memoire` : gc + malloc_trim ; le processus tombe à 25 Mo) ; la passe « avant » écrit son résumé à part (`sortie + ".info"`) et `_annoter_sous(…, seul_info=True)` ne lit que lui. Pic total : 1 365 Mo (à la toute fin, quand le résultat de la passe « maintenant » est chargé pour les mesures), 454 s.
- Vérifié deux fois sur l'export du 26 nov : `resultats.json` égal aux chiffres publiés le 1er déc à la date près, `defi_pool.json` identique d'un essai à l'autre. Aucun fichier de l'empreinte des règles n'est touché.
- `auto_iq.MO_LIBRES_MIN` : 2 800 → 1 900 (`LR_SITE_TEST_MO`). Avec les gros calculs sortis du serveur (p201, objectif ~2 Go libres la nuit), le test du site devrait enfin partir seul sur le forfait de 4 Go. À CONFIRMER dans « Données vivantes » après le déploiement.

**Concours Instagram à 100 abonnés (rien de publié : Mathieu doit dire oui)**
- Carrousel de 3 images (1080 × 1350) : `ui/film/concours/giveaway100_1.jpg` à `_3.jpg`, servies par `/film/…` une fois déployées (c'est l'adresse que Buffer lira). Gabarits : HTML + Chrome sans écran, polices Barlow de l'app ; la photo est celle de Mathieu (devant de la carte seulement).
- Prix : Zach Benson Young Guns, 2023-24 Upper Deck Series 2 #474, Outburst Silver (confirmé par Mathieu le 5 déc.). Tirage à 100 abonnés, prochaine carte à 500. Pour participer : suivre, aimer, identifier un ami (un ami = une chance).
- Règles sur la 3e image : Canada et États-Unis, 18 ans et plus, question d'habileté pour les Canadiens, aucune valeur annoncée, la mention exigée par Instagram (ni commandité ni administré par Instagram + décharge).
- Chiffres (Supermetrics, 30 jours) et textes (légende, message au gagnant, annonce) : dans le doc « SlabCoach — Faire connaître l'app », section « Concours à 100 abonnés ».
- Boost : Facebook Ads pas connecté dans Supermetrics ; 10 $ par jour décidé, campagne créée en pause, seulement après son « go » écrit.

## p203 (5 déc. 2026, fin d'après-midi) — avant le push unique : tout rejoué, les tests à retardement, le parcours d'un nouveau

**1. Tous les tests avec les fichiers du push ensemble** : 353 tests, 0 échec (`bash outils/lancer_tests.sh`, 12 minutes), rejoués une dernière fois après toutes les corrections de cette section.

**2. Les tests qui cassent tout seuls avec le temps (« bombes à retardement »)**
- Méthode (à refaire de temps en temps) : rejouer TOUS les tests avec l'horloge de Python avancée de 60, 200 et 400 jours. Un fichier `usercustomize.py` dans un dossier mis dans `PYTHONPATH` démarre `time_machine.travel(maintenant + N jours, tick=True)` (paquet `time-machine`) : chaque Python lancé, sous-processus compris, vit dans le futur.
- Deux faux positifs à connaître avant de conclure : (a) l'âge des FICHIERS reste vrai (un fichier écrit par le test a l'air vieux de N jours : « refait une fois par semaine », verrous périmés : `test_a_grader`, `test_aubaines_manquees`, `test_audit_pro`, `test_auto_iq`, `test_score_reessai`, `test_tendance_sortes`) ; (b) `date('now')` de SQLite reste vrai (`test_ventes_analyse`). Ce ne sont pas des bombes.
- SEPT vraies bombes, corrigées (aucune ligne de l'app touchée, seulement les tests) :
  - `tests/test_nouveautes.py` (`test_flux_bassin_verif`) : ventes datées en dur « 2026-10-2x », hors fenêtre dès janvier 2027 → dates relatives.
  - `tests/test_echange.py` (parties 4 et 5) : `indice_joueurs.calculer` lit la date du jour et un changement d'été est oublié après 150 jours → cassait de mars à septembre ; le test fixe le jour (`ij.date` remplacé le temps de ces parties).
  - `tests/test_filtres_deals.py`, `test_profil_deals.py`, `test_tri_profit.py`, `test_vedettes.py`, `test_vendeurs_suivis.py` : la saison des recrues « de l'année » écrite en dur (« 2025-26 ») alors que `deals.saison_recrues()` suit le calendrier → les cinq cassaient le 1er juillet 2027 ; la saison vient maintenant de `deals.saison_recrues()` (`SAISON`, `SUIVANTE`).
- Les autres lignes de tests avec une date en dur sont inoffensives jusqu'à 400 jours (dates passées à la fonction testée, ou comparées entre elles). Pas rejoué plus loin que 400 jours.

**3. Parcours d'un nouvel utilisateur (Chrome, téléphone 390 × 844, compte vide, français et anglais, les 12 écrans)**
- Aucune erreur JavaScript, aucune requête en échec, aucun débordement, aucun mot français dans l'app anglaise, aucun « undefined ».
- Corrigé : l'inventaire vide d'un compte sans eBay était un cul-de-sac (une phrase, aucun bouton) → deux boutons, « Ajouter une carte » (`feuilleAjout`) et « Relier mon eBay » (`#reglages`), classe `.vide-act`.
- Corrigé : le « retour » du navigateur ou du téléphone, « Ton radar » ou le questionnaire du début ouverts, changeait d'écran et laissait la fenêtre par-dessus → elles se ferment (`rqRetour`, `qRetour` sur `hashchange` ; jamais dans les 600 premières ms : l'app change parfois d'écran elle-même juste après les avoir ouvertes). La fenêtre « autre appareil » et le guide (`popOuvrir`) ont le même défaut : PAS touchés (un `pop` peut en ouvrir un autre en changeant d'écran ; à faire avec soin).
- À DÉCIDER par Mathieu (pas touché) : un nouveau voit QUATRE fenêtres avant de voir l'app : « Déjà SlabCoach sur un autre appareil ? », le questionnaire (3 questions), « Que veux-tu faire ? » (8 choix), puis « Ton radar » à sa 1re visite du Radar. Chacune a été demandée à part ; ensemble, c'est long.
- Vu aussi, pas touché : le Comptoir propose 14,975 % de taxes (Québec) à un compte en anglais et en dollars US.
- Test : `tests/test_parcours_nouveau.py`. Outil d'audit hors dépôt : un serveur local MULTI avec une route d'essai qui crée un compte vide (`/x/_nouveau`), et un script Playwright qui passe les écrans.

**4. Deuxième vague mémoire : mesurée, rien de changé** (copie des archives, pic → gardé après libération)
- `valeurs_maj._ventes` 873 → 242 Mo (déjà sortie du serveur en p201) ; `cote_marche.ventes` 307 → 159 (déjà sortie) ; `nouvelles_donnees._charger` 272 → 35 ; `base_ventes.cartes_toutes` 208 → 205 (appelée par `marche.py`, `tendance_sortes.py`, `slabiq_test.py`) ; `base_ventes.tendances` 206 → 31 ; `validation_iq.ventes` 152 → 126 ; `demande_legale._noms_marche` 96 → 91 ; `base_ventes.ventes_par_joueur` 71 → 69.
- Plus rien au-dessus de ~200 Mo ne reste dans le serveur parmi les passes mesurées. Les ~1,5 Go du maître restent à expliquer avec le journal « Memoire : +N Mo d'un coup » une fois le push déployé.

## p204 (5 déc. 2026, 16 h) — Mathieu : « oui », « fait tout » : l'accueil d'un nouveau, le Comptoir en dollars US, la suite du concours

**Un nouveau compte ne voit plus que DEUX fenêtres (avant : quatre)**. Gardées : le questionnaire (3 questions) et « Ton radar » à la 1re visite du Radar.
- « Déjà SlabCoach sur un autre appareil ? » ne s'ouvre plus toute seule (`chargerForfait` ne l'appelle plus). À la place, `ligneAutreAppareil()` pose une ligne discrète sous « Pour bien partir » tant que `forfait.compte_neuf` est vrai (30 min, règle du serveur inchangée) et que `lr_neuf_vu` n'est pas noté ; un toucher ouvre la même fenêtre (`questionCompteNeuf`), « Non, c'est mon premier appareil » note `lr_neuf_vu` et retire la ligne. À l'ordi la ligne se met à droite de la carte (`.acc-tete > .acc-autre`). La page de connexion garde son rappel « entre un code d'appareil ».
- Le guide « Que veux-tu faire ? » ne s'ouvre plus seul après le questionnaire : `guideAppAuto` allume le « ? » 7 secondes (`.aide-neuf`, rien si « mouvement réduit ») et montre une ligne (« Le « ? » : tout ce que SlabCoach fait, à un toucher »), une fois par compte (`guide_app`, `sc_guide_app`, comme avant). Le « ? » ouvre le guide comme avant.
- Essayé à l'écran (téléphone 390 en français et en anglais, ordi 1440) : aucune fenêtre à l'ouverture, questionnaire puis rien à fermer, rechargement : rien ne revient, aucune erreur.

**Comptoir** : un compte en dollars US dont le taux est encore celui de départ (14,975 %, Québec) part avec la case « Taxes » DÉCOCHÉE (`txDepart` dans `rendreVenteInterne`). En dollars canadiens, ou dès que le taux est réglé dans Profil › Ma boutique : rien ne change. Le serveur n'est pas touché.

**Concours, suite (rien de publié)** : `ui/film/concours/giveaway100_story.jpg` (story 1080 × 1920 du concours à 100 abonnés) et `ui/film/concours/pick_2026-12-08.jpg` (« Game day pick », Vegas à Montréal, mardi 8 déc. 19 h : score final + premier buteur en commentaire, prix 3 mois de Pro, aucun logo d'équipe). Gabarits HTML hors dépôt ; les textes sont dans le doc « SlabCoach — Faire connaître l'app ». Le Pro du gagnant se donne avec `pro_offert` (Admin).

Tests : `tests/test_parcours_nouveau.py` (parties 3 et 4), `tests/test_guide_app.py`.

## p205 (5 déc. 2026, 16 h 30) — Trending, « À grader » : les tuiles des types (Mathieu : « c'est quoi les tuiles ? ×45, c'est intense »)

- Ce que la tuile montrait : `m` = prix médian de la PSA 10 ÷ prix médian de la raw, médiane du type. « Young Guns Renewed ×45,6 » était arithmétiquement vrai (une raw à 2-4 $, sa PSA 10 à 90-250 $) mais trompeur : aucun frais de gradation dedans. Vérifié sur la copie des archives : même type ×35 en brut, **×1,57 frais compris**, gain médian de 47 $ si elle sort 10. Le classement s'inverse (Young Guns Outburst : ×3,5 en brut, ×1,87 frais compris ; Young Guns Canvas : ×4,1 en brut, ×0,77 : elle perd même en 10).
- Maintenant : `a_grader.motifs` garde aussi `r` (médiane du `rendement` des cartes du type : ce qui revient net pour 1 $ mis, carte + port + taxes + PSA, frais de vente enlevés ; le même chiffre que chaque carte de la liste). `top_types` classe par `r` et ne montre pas un type sans `r` ; pour une liste calculée avant ce changement, `r` est tiré de son index (`_rendements_types`) : rien à recalculer, le bon chiffre est là dès le déploiement. `m` reste (le fait du type sur une carte peu vendue, `type_de`).
- L'app : titre « Les types qui rapportent le plus gradés », `×r` à une décimale (orange sous 1), et une phrase dessous qui dit ce que le chiffre veut dire, avec le chiffre du premier type en exemple. Aucun prix (règle des comps : le Pro ne voit que des rapports).
- À savoir aussi (pas touché) : pour ces cartes à 3 $, les PSA 10 sont peu nombreuses et plusieurs sont au même prix fixe chez le même vendeur ; le garde-fou de confiance de la liste « À grader » s'en occupe carte par carte, pas la tuile du type.
- Tests : `tests/test_a_grader_confiance.py` (partie 5).

## p206 (7 déc. 2026) — le push du 5 déc. vérifié ; le concours programmé ; une patch pauvre ne descend plus sous la vente la moins chère

**Après le push (commit f81a8cb, en ligne le 5 déc. à 23 h 17)**
- Mémoire : le serveur tourne à ~1,65 Go (2,7 à 4 Go avant), ~2,4 Go libres, aucun redémarrage en 10 h, aucun « Enfant … » en échec dans le journal.
- Le test du site s'est lancé seul le 6 déc. à 10 h 21 UTC (1re fois), mais `slabiq_tests.json` montre encore les chiffres du 1er déc. : PAS publié (garde-fou, ou test pas fini : le journal ne le dit pas, la sortie de l'enfant n'est pas journalisée). Le réentraînement du score : mémoire à 3,5 Go vers 7 h 30 UTC, résultat inconnu. **À LIRE dans Admin › Données vivantes (capture demandée à Mathieu, pas encore reçue).**
- Concours (son « go ») : carrousel publié le 6 déc. à 18 h et story à 18 h 15 par Buffer (Instagram). Le « Game day pick » est en BROUILLON dans Buffer (Mathieu : « c'est pour le monde intéressé à SlabCoach », on le ressort avec plus d'abonnés). Boost : lui, dans Instagram (10 $/jour, 7 jours, visites du profil) ; Facebook Ads toujours pas connecté dans Supermetrics.

**Patchs : le plancher (`patchs.plancher`, `patchs.valeur_ajustee`)** — Mathieu, une Frank Nazar The Cup Rookie Patch Auto /249 une couleur à 54 $ : « 25 ?? »
- Ce qui se passait : neuf ventes, la patch lue sur UNE seule ; les huit autres comptées comme des 3 couleurs (règle du 19 nov) et coupées de 56 % → « se vend 62 $ », mise max 25 $, deal retiré. Deux de ces ventes (136 $ et 141 $) étaient pourtant des une couleur. En plus, la valeur de départ était déjà prise en bas des ventes (« −10 % sous la plus basse ») : double pénalité.
- La règle (son « oui ») : une patch pauvre (1 ou 2 couleurs) n'est pas estimée sous la vente la moins chère de la même carte, moins 10 %. Elle joue SEULEMENT quand les ventes le montrent : au moins 4 ventes, et une vente de patch inconnue à 70 % ou moins du prix médian. Ces ventes basses ne sont plus coupées (`patch_proche`). Deux ventes collées (la Perreault du 19 nov, 270 $ et 280 $) ne montrent rien : la règle des 3 couleurs reste entière. Jamais au-dessus de la valeur de départ. La Nazar : 122 $ au lieu de 62 $.
- Branché aux deux endroits : le chasseur (`deals.py`) et la fenêtre de l'annonce (`lockerroom.py`, `patch_info.plancher` et le `ratio` réellement appliqué).
- L'app : la ligne de la patch dit aussi « pas sous la vente la moins chère » et « patch lue sur X ventes sur Y ».
- POURQUOI huit photos sur neuf n'ont pas été lues : pas trouvé (aucune erreur au journal). Deux traces ajoutées dans `patchs.compter` : « Patchs (photos) : N photos -> x lues, y incertaines, z sans réponse » à chaque lecture, et « budget du jour atteint » une fois par jour (c'était silencieux). **À relire dans le journal de Render après le prochain push.** À savoir : le compteur du budget (400/jour) vit dans chaque processus (maître et travailleur), et une photo déclarée « incertaine » reste `None` dans le cache pour toujours.
- Tests : `tests/test_patchs.py`.

## p207 (8 déc. 2026) — Trending « À grader » : trois défauts vus par Mathieu sur son téléphone ; les vidéos et carrousels

**Trending, « À grader » (capture de Mathieu)**
- « Deux titres un par-dessus l'autre » : dans ce panneau (`.tiq-g`), tout `.am-t` devient un bandeau à marges négatives ; le titre des types en était un deuxième, collé sous « À grader ». Il a maintenant sa classe (`.ag-types-t`, petit titre simple).
- « Le 1 de Celebrini est sur son encadré » : quand l'écran déborde, `ajusterTiq` pose `tiq-serre`, et `.tiq-serre .tiq-lm .tiq-m{padding:8px 0}` (fait pour les rangées plates) gagnait sur les rangées ENCADRÉES (`.tiq-mg`) : pastille sur le bord gauche, « ×3,6 » sur le bord droit. Règle ajoutée pour `.tiq-mg`. C'est le bloc des types, devenu plus haut en p205 (la phrase d'explication), qui faisait déborder.
- « ×1, ça ne fait aucun sens » : ×1,0 veut dire « on récupère sa mise, sans gain, même en PSA 10 » ; vrai, mais absurde sous le titre « les types qui rapportent le plus ». Une tuile = un type qui rapporte (×1,15 et plus), quatre au plus sur téléphone (six à l'ordi) ; les types plats ou perdants sont dits en UNE ligne orange (« Ne rapportent pas, même en 10 : Young Guns ×1,0 · … »). La phrase d'explication tient en une ligne.
- Test : `tests/test_a_grader_confiance.py`.

**Contenu (rien de publié)** — Mathieu veut des publications drôles qui montrent le besoin sans vendre, et l'interface de l'app à l'écran.
- Carrousel pilote « 2026 Collecting Wrapped » (7 images, la dernière = vraie capture du Bilan d'un compte de démonstration) : remis à Mathieu, pas programmé.
- Vidéos « une par option du menu ? » (Find a good card, Check a card, Track my collection, Sell from one photo, See who's rising, Evaluate a break, Get timely alerts, The card icons) : scénario en texte au-dessus du téléphone, puis chaque geste et pourquoi. Pilote fait avec un compte de démonstration (capture automatique) : Mathieu le veut « vraiment plus fluide et avec photos » → il enregistre l'écran de SON iPhone (app en anglais), je monte le texte et je floute les valeurs tirées d'eBay. En attente de son premier enregistrement.
- Règle rappelée : aucune valeur tirée d'eBay dans une vidéo publique (Radar, valeur estimée) ; les prix payés et profits du compte, oui.

## p208 (10 déc. 2026) — 2025-26 Upper Deck The Cup au catalogue ; les cotes « par boîte » (Tins) enfin lues

Mathieu envoie l'Excel de Checklist Insider : « Ajouter le nouveau produit si pas déjà fait ». Il n'y était pas (ni dans `catalogue/`, ni trace d'un import dans les journaux de Render).

**Le produit** — `catalogue/2025-26-upper-deck-the-cup.json` : 4 463 cartes, 359 sous-ensembles, sortie 2026-12-09, tin de 1 paquet de 6 cartes, 6 par caisse (Checklist Insider, Checklist Center, Break Ninja). Fait avec le même chemin que l'import de l'app (`checklist_import.lire`, `cotes_modele`, `par_boite_depuis_cotes`), puis complété à la main :
- **Lignes de la boîte** (composition officielle 2025-26 : 1 Base Rookie Auto Patch ; 1 Auto Relic, Booklet ou Printing Plate numéroté ; 1 Auto, Auto Relic ou Auto Booklet additionnel ; 1 base /249 ; 2 cartes additionnelles). Les deux lignes signées sont RÉUNIES (2 par boîte : rien ne dit dans quelle ligne tombe une auto-relique) ; chaque sous-ensemble est rangé d'après les colonnes Auto / Mem du fichier ; sa part suit son tirage imprimé (règle des lignes combinées de `catalogue.taux_par_boite`). C'est une ESTIMATION, écrite dans les notes du produit.
- **Vérification** : les tirages imprimés (24 900 bases, 21 012 RPA, 45 561 signées numérotées, 36 264 non signées) donnent 6 cartes par boîte pour 21 000 à 25 000 boîtes. Le total calculé fait 6,0.
- Les groupes de 2024-25 recopiés tels quels donnaient 16,8 cartes par boîte (19 noms sur 67 existent encore) : ne JAMAIS garder les `groupes_boite` du modèle sans vérifier que les noms existent.
- Équipes disparues ramenées à la franchise actuelle (Whalers -> CAR, Nordiques -> COL, St. Patricks -> TOR) ; équipes nationales (4 Nations) et All-Star laissées comme dans le fichier.
- `catalogue/2024-25-the-cup.json` : la note « 2025-26 pas encore publié » est corrigée.

**Le défaut trouvé en chemin (`checklist_import.py`)**
- Le fichier écrit « 1:9 Tins », « 1:8 Tins »… `cote_hobby` ne lit que les cotes par paquet : rien n'était lu, et `cotes_modele` posait à la place les cotes de l'AN DERNIER (Signature Renditions 1:15 au lieu de 1:8, Retirement 1:60 au lieu de 1:160).
- `cote_boite(txt)` : « 1:9 Tins », « 1:12 Boxes » -> 9 (par boîte, indépendant du nombre de paquets) ; `lire` la garde (`cote_boite`), `par_boite_depuis_cotes` en fait 1 / cote, `fusionner` la conserve.
- `cotes_modele` : une cote écrite dans le fichier de cette année (`cote_hobby` ou `cote_boite`) passe AVANT celle du modèle ; le nom suit toujours le modèle. La note ne compte que les cotes vraiment reprises.
- Test : `tests/test_cup_2025_26.py`.

- `cotes_modele` ne reprend une ligne combinée du modèle (`groupes_boite`) que si 80 % de ses sous-ensembles existent dans le nouveau produit (`GROUPE_MODELE_PART`) ; les noms disparus sont retirés. Sinon les cartes restent « cote non publiée » plutôt que fausses.

**À savoir** : un import fait dans l'app (Admin) écrit dans `/data/catalogue_ajouts` et remplace le fichier livré du même nom. Réimporter cet Excel garde les lignes de boîte et les cotes (`fusionner`), mais remet les équipes telles qu'écrites dans le fichier (Hartford Whalers, etc.).

**Break : les joueurs sous les 400 premiers (même jour)** — 2025-26 The Cup donne 630 joueurs dans un break ; l'écran en garde 400 (60 affichés, les autres par la recherche). J'ai proposé 800 ; Mathieu : « pas une super idée d'aller jusqu'au 800e ; on a juste besoin de leur dire qu'ils sont en dessous : X % ou moins de chance de les avoir ».
- `analyse_break` renvoie `joueurs_autres` = `{n, p_max}` : le nombre de joueurs sous les 400 premiers et la PLUS HAUTE chance (`p_carte`) d'avoir une carte de l'un d'eux. Le classement suit le score, pas la chance : on prend donc le vrai maximum du reste, pas la chance du 401e, pour que « X % ou moins » soit toujours vrai. `None` quand tout le monde est à l'écran, et dans la vue du breaker.
- Écran : une ligne sous la liste (« 230 autres joueurs sont sous les 400 premiers : 8,7 % de chance ou moins, chacun… »), cachée pendant une recherche ; une recherche sans résultat dit « Pas dans les 400 premiers… » au lieu de « Aucun joueur de ce produit ne correspond » (qui serait faux).
- `tests/test_break_ordre.py` prenait le 1er produit du catalogue et comparait les 10 premiers : avec plus de 400 joueurs, ceux qui sont gardés changent avec le nombre de boîtes ; l'ordre se compare maintenant sur les joueurs présents à chaque fois. `tests/test_calcul.py` exige 32 places pour le produit le plus récent : une équipe hors LNH dans `cartes` (New York Americans) en faisait une 33e.

**Radar : « juste 6 deals ? » (même jour, 14 h 04)** — Capture de Mathieu (admin) : une poignée de deals, presque tous des Sennecke aux encans de ce soir. Dans les journaux : le serveur est sain (« Radar chaud : 344 deals jugés, 354 encans suivis valorisés », liste servie au téléphone en 80 Ko), mais RIEN ne dit à quelle étape de `deals_liste` les autres tombent (ouverts et vus depuis moins de 6 h, encans admis = 24 h et une mise sauf les vendeurs prioritaires, mise du moment sous la mise max, filtres de l'écran, profil, qualité = SlabIQ 35 et vraies ventes de la même carte).
- Ajout : l'ENTONNOIR. `deals_liste` compte ce qui reste après chaque étape (`ent_`) et l'écrit pour l'admin, une fois par 5 minutes : « Radar (entonnoir) : en stock 344 > ouverts, vus < 6 h … > qualite (SlabIQ, vraies ventes) 6 · presque N · filtres {…} ». Aucune règle changée. À lire dans Render après le push pour répondre à la question.
- Test : `tests/test_filtres_deals.py`.

## p209 (12 déc. 2026) — Serveur plein (4,0 Go sur 4,1) : le Radar mettait des minutes ; plus aucun processus ne garde sa mémoire pour toujours

**Le symptôme (Mathieu, 13 h 20)** : « Looking for deals on eBay… 94 % » pendant des minutes, l'inventaire et eBay aussi lents. « Ça fait aucun bon sens. »

**La mesure (Render)** : mémoire du service 2,6 Go le 11 déc. à 11 h (après le déploiement), 3,3 Go à 19 h, 3,8 Go à 21 h, 4,1 à 4,2 Go le 12 dès 5 h. Journal « Memoire : 3992 / 4096 Mo … cache 100 » : plus de place pour le cache de fichiers, donc chaque lecture du disque rame. `/api/deals_liste` restait 69 s et plus dans `vendues._archives0` (2 s d'habitude) ; « Radar chaud … en 596 s » (0 à 50 s d'habitude). Les enfants ne partent plus non plus (il leur faut 1 100 Mo libres).

**Qui garde la mémoire (lignes « +N Mo d'un coup »)**
- Le serveur (pid 77) : 611 Mo au départ, puis +193 (1 375), +233 (1 651), +140 (1 877), chaque fois dans `[tendances] base_ventes.cartes_toutes < marche.tendances < lockerroom refaire` : les tendances du marché, recalculées une fois l'heure dans un FIL du serveur.
- Les tâches de fond (pid 66) : 297 Mo au départ, 1 065 Mo une heure après, 1 808 Mo à 1 h 07 avec `[a-grader] a_grader.confiance` (+173 Mo) : la liste « À grader », dans un fil aussi, refaite une fois l'heure pendant une collecte PSA.

**Le correctif (même remède que p200 : un processus enfant qui meurt à la fin et rend tout)**
- `enfant.tendances_passe()` / `enfant.tendances_enfant()` : l'enfant calcule `marche.tendances()` et écrit `tendances_cache.json` ; `lockerroom.Api.tendances` lance l'enfant (`enfant.fil(..., mo_min=enfant.TENDANCES_MO)`, 500 Mo libres suffisent) et RELIT le fichier quand il a fini. Un essai raté n'est pas retenté avant 10 minutes ; la dernière version reste servie.
- `enfant.fil(..., mo_min=…)` : le seuil de mémoire libre propre à une passe.
- `a_grader.lancer()` : `enfant.fil(tache, "a-grader", "a_grader", "lancer", …)` ; dans l'enfant, le calcul se fait sur place et écrit son fichier, que `lire()` relit. Le texte d'avancement reste « Démarrage » pendant le calcul.
- Test : `tests/test_memoire_enfants.py`. Vérifié à la main avec un vrai processus enfant (tendances et « À grader »).

**Le filet, pour de bon (Mathieu : « Il ne faut absolument pas que ça arrive quand l'application est sortie. C'est capital. ») — `recyclage.py`, `taches_fond.py`**
Sortir un calcul dans un enfant règle CE calcul ; le prochain qu'on n'a pas vu remplirait la mémoire pareil. La cause de fond : deux processus vivaient aussi longtemps que le serveur (le maître de gunicorn, où roulaient les tâches de fond, et le worker) et Python ne rend presque rien au système. Maintenant, plus aucun processus qui grossit n'est éternel :
- **Les tâches de fond ont leur propre processus.** Le maître de gunicorn ne lance plus `demarrer_taches()` : `recyclage.superviser()` lance `python taches_fond.py` (mêmes boucles, même code ; les tâches et le worker se parlaient déjà seulement par le disque) et le relance dès qu'il sort. Le maître ne fait plus rien : ~50 Mo, constant. Priorité un peu plus basse (nice 5 : les clients passent avant) et `oom_score_adj` 500 (si la mémoire manquait malgré tout, le système arrête ce processus-là, relancé tout de suite, avant le worker).
- **Le processus des tâches se remplace lui-même** au-dessus de son plafond (`recyclage.boucle_taches`) : il sort, le maître en lance un neuf. Aucun client ne le voit.
- **Le worker se remplace** au-dessus du sien (`recyclage.surveiller_worker`, lancé par `server._worker_assurer`) : SIGTERM à lui-même, gunicorn lui laisse finir les requêtes en cours puis démarre un worker neuf (copie du maître, petit et sans fils). Les requêtes qui arrivent pendant ce temps attendent dans la file, aucune n'est refusée. Vérifié avec un vrai gunicorn 27 : une requête de 3 s en cours est servie au complet, le worker suivant répond 2,6 s après.
- **Les plafonds** (`recyclage.SEUILS`) : tâches : doux 1 300 Mo, dur 1 700 ; worker : doux 1 400, dur 1 750. Doux = on attend un moment calme, au plus un remplacement aux 2 h par processus ; dur = tout de suite (le worker laisse au plus 60 s aux requêtes en cours). Urgence : serveur à 92 % et plus sans enfant en cours → le processus de plus de 900 Mo se remplace. Jamais dans les 10 premières minutes de vie. Au pire : 50 + 1 700 + 1 750 = 3 500 Mo sur 4 096.
- « Moment calme » : tâches = aucun fil dans un module de l'app (les boucles dorment dans server.py) deux vérifications de suite et aucun enfant en cours ; worker = aucune requête de l'app depuis 3 minutes, et aucun fil de fond au travail (sinon on attend au plus 10 min).
- **Replis** : `LR_TACHES_SEPAREES=0` = tout comme avant. Si `taches_fond.py` s'arrête 3 fois de suite en moins de 2 minutes, le maître reprend les tâches lui-même (comme avant), le dit dans le journal, et le worker ne se remplace plus (on ne copie pas un maître qui travaille : voir sorties_fork.py).
- **Dans le journal Render** : « Taches de fond : processus a part (pid N) » au démarrage ; « Memoire : le processus des taches de fond / qui repond aux clients se remplace (1350 Mo, plafond doux 1300 ; moment calme) » à chaque remplacement ; le carnet est dans `/data/recyclages.json` (40 derniers).
- Effet de bord utile : le worker n'est plus jamais la copie d'un maître dont les fils travaillent (le risque de verrou hérité de p-26 nov disparaît au démarrage aussi).
- Tests : `tests/test_recyclage.py` (règles, superviseur, repli, et un vrai gunicorn). Essai à la main : server.py complet sous gunicorn `--preload`, plafonds abaissés : tâches et worker remplacés, le site répond, le processus des tâches sort quand le maître sort.

**À surveiller après le déploiement (ce qui n'est pas encore MESURÉ en production)**
- La courbe de mémoire sur 24-48 h : elle doit plafonner (≈ 2,3 Go au repos, pointes à ≈ 3,3 Go quand un enfant passe) au lieu de monter à 4 Go.
- Les lignes « se remplace » : si un processus se remplace toutes les 2 h pile, son plafond doux est sous son régime normal → monter `SEUILS` (dans le code, pas dans Render), pas l'inverse.
- Un worker neuf met ≈ 1 minute à se réchauffer (« Radar chaud : … en 64 s ») : c'est pour ça qu'il attend un moment où personne n'est dans l'app.
- `deals_liste` recharge les archives des ventes DANS la requête sur un worker froid : toujours vrai (première minute après un déploiement). À sortir de la requête si ça se voit.

## p210 (12 déc. 2026) — Membres fondateurs : les 100 premiers comptes ont un numéro et 6 mois de Pro

**La demande (Mathieu)** : « j'aime beaucoup les 100 premiers […] des bêta testeurs pour rendre l'application impeccable » ; puis « oui, on doit faire ça, puis on doit le publier ». But : que les gens se sentent attachés à l'app (appartenance), sans qu'il ait à écrire à 100 personnes.

**Ce qui est fait**
- `forfaits.accueillir_fondateur(cid)` : à la première activité d'un compte (`server.py`, juste après `comptes.vu(cid)`, donc pour Apple, Google et eBay), le compte reçoit un numéro de 1 à 100 (`fondateur`, `fondateur_le`) et son essai Pro passe de 14 à 180 jours par le champ qui existait déjà (`essai_bonus_jours` + 166). Jamais deux fois. Après le 100e : `fondateur = 0` (noté, on ne recompte pas) et l'essai normal de 14 jours.
- Pas membre fondateur : le compte démo (l'équipe d'Apple), le bac à sable, les comptes créés avant `FONDATEURS_DEPUIS` (30 nov. 2026 : Mathieu et ses essais). Un compte créé depuis la sortie, avant ce changement, le devient à sa prochaine visite ; ses 6 mois comptent depuis sa création.
- Un numéro n'est jamais redonné : le dernier numéro donné est aussi écrit dans `/data/fondateurs.json`.
- `forfaits.etat()` rend `fondateur` et `fondateurs_max` ; `forfaits.fondateurs_places()` = les places qui restent.
- L'écran (`texteEssai`) : insigne « Founder #17 » à la place du compte à rebours ; fenêtre Pro et Réglages « Founding member #17 of 100: Pro for 172 more days » ; un mot de bienvenue à la première arrivée ; l'admin voit « Membre fondateur n° 17 / 100 » dans la fiche du compte. Rien ne change pour les autres comptes.
- Journal Render : « Fondateur : le compte n° N sur 100 vient d'arriver ».
- Test : `tests/test_fondateurs.py`. Vérifié à l'écran sur un compte neuf (insigne et fenêtre Pro).

**À faire ensuite**
- L'annonce publique (carrousel « The first 100 », 4 images) : à publier seulement APRÈS le déploiement, sinon la promesse est fausse.
- Le site (slabcoach.com) dit encore « 14 jours de Pro offerts » : vrai pour le 101e compte, mais à compléter par une ligne « membres fondateurs : N places » tant qu'il en reste.

**p210b (13 déc. 2026) — « Mon admin est en bronze ?! »**
- Mathieu, sur son Profil : la pastille « Bronze · Go Pro ». Rien de cassé : son compte admin n'a ni abonnement ni Pro offert, donc `htmlBadge()` lui montrait le forfait gratuit (bronze = gratuit, or = Pro). L'en-tête, lui, montre déjà la pastille de vue « ADMIN ▾ » à la place.
- Corrigé : en vue admin (`f.admin && f.vue === 'admin'`), la pastille est « ✦ ADMIN » (non cliquable, pas d'offre) et le niveau du logo est or. En vue « comme un Pro / un Gratuit », l'admin voit toujours exactement ce que ses clients voient. Test : `tests/test_fondateurs.py` §8 (la fonction est exécutée avec node).

**Déploiement p209 + p210 (13 déc., 22:02 UTC, commit a2256a2)** : « Taches de fond : processus a part (pid 68, lance par 43) » ✓ ; mémoire 4,19 Go → 1,7-2,0 Go deux heures après (2,7 Go pendant le premier passage des enfants) ; aucun remplacement ni repli encore. À relire à 24 h.

## p211 (13 déc. 2026, le soir) — L'admin n'est jamais limité ; le tri d'un gros lot ; l'attente du lot

**Ce que Mathieu a vu** (un lot de 56 photos, 28 cartes) : « Mon admin est en bronze ?! », « ça dit 20 cartes mais j'avais 56 photos », l'écran « Your 20 prepared listings today are used: come back tomorrow », « quand tu cliques sur le crochet bleu, ça prend 5-6 secondes avant que ça ferme […] on ne sait pas si ça bug », « l'entête cache le loading bar », « c'est excessivement long ; il faut que la personne voie que ça avance ».

**1. La cause du bronze et des limites** : son compte admin n'a ni abonnement ni Pro offert ; son essai fini, `forfaits.etat()` le rendait « gratuit », avec TOUTES les limites du forfait gratuit (`LIMITES` : 20 annonces préparées par jour, et 25 lectures de photos par mois dans `vision._limite_compte`). Les droits d'admin (la console) et le forfait étaient deux choses séparées.
- Corrigé : `forfaits.compte_admin(cid)` (la règle de `Api._est_admin_compte` : une identité VÉRIFIÉE dans `LOCKERROOM_ADMINS`, sans la 2e vérification de session, qui protège la console et pas le forfait) → `etat()` rend `pro`, `offert`, `admin_compte` ; `vision._limite_compte()` rend None (aucun quota ; le plafond en $ du serveur reste). La vue « comme un Gratuit » de l'admin garde les limites : il voit ce que ses clients voient.
- La pastille : en vue admin, toujours « ✦ ADMIN » (p210b la montrait seulement sans Pro).
- ⚠ J'ai d'abord écrit à Mathieu que les 20 cartes venaient des 25 lectures par mois (« il t'en restait 20 ») : c'était une déduction, pas un fait. Son écran a montré l'autre limite (20 annonces préparées par jour). Même cause, mais je n'avais pas à donner un chiffre que je n'avais pas lu.

**2. Le tri du lot revenait vide** (journal Render : deux `POST /api/photos_trier` de 17,1 s, réponse de 24 octets = `{"ok":true,"photos":[]}`) :
- `vision.trier` donnait 40 jetons de réponse par photo ; une ligne `{"i","cote","carte","joueur"}` en prend plutôt 40 à 45 : la réponse d'un gros lot était coupée et perdue en entier. Maintenant 600 + 90 par photo, et le journal dit quand elle revient incomplète : « Tri du lot : N photos classees sur M (arret : …) ». **Hypothèse à confirmer au prochain gros lot** (pas de clé d'IA ici pour l'essayer).
- Le tri raté se refaisait une 2e fois (`compterCartes` puis `trierLot`) : 17 s et 56 photos réduites pour rien. `TRI_RATE` garde les petites photos du 1er essai ; `lancerLot` ne retrie pas et s'en sert pour les lignes (plus de cases « 1, 2, 3 »).

**3. L'écran d'attente**
- « SlabCoach regarde tes photos… » : la roue était posée sur un cadre vide, donc glissée sous l'en-tête. Remplacé par `ecranTri` : « Preparing · 12 / 56 » avec la barre qui se remplit, puis « AI is sorting your photos… » avec une barre qui bouge (`.barre.va`) et « compte 15 à 30 secondes ».
- Le lot : la barre du haut comptait les cartes FINIES, donc vide pendant tout l'envoi ; `lotPct` suit chaque étape de chaque carte. `lotReste` : « About 2 min left. » d'après le rythme de ce lot (rien avant 20 %, ni sur un lot repris).
- Le crochet bleu : les 5-6 secondes sont celles du téléphone, qui convertit les photos avant de les remettre à l'app ; l'app ne peut rien dessiner par-dessus le sélecteur de photos. Une ligne le dit avant (« After the blue check, your phone takes a few seconds… »).
- Tests : `tests/test_admin_jamais_limite.py` (les fonctions du lot sont exécutées avec node) ; vérifié à l'écran (430 × 932).

**Pas fait** : envoyer 2 cartes à la fois (l'envoi se fait une carte à la fois, ~2 s chacune, pour la mémoire du téléphone : 13 nov.) ; le fond « en damier » qu'on voit sur ses captures d'iPhone (ici le fond est normal).

## p212 (13 déc. 2026, le soir, suite) — Programmer sur eBay : la limite au début, l'envoi suivi carte par carte, le calendrier qui recommence

**Ce que Mathieu a vécu** (20 cartes à programmer) : « eBay allows scheduling 21 days ahead at most » (bloqué à 1 par jour), le bouton figé sur « Blurring photo backgrounds… 19/19 » pendant 5 minutes (« est-ce que ça a bugué ? est-ce que ça l'envoie sur eBay ? »), puis « Listings scheduled ✓ 12/12 » avec « 12 refused by eBay : Tes 10 annonces gratuites du mois sont utilisées ». Ses mots : « il faut qu'il sache au début ; faut pas qu'il fasse tout le processus, puis à la fin ça dit non. Le gars va péter une coche », « un tableau avec les petites cartes, un crochet vert à chaque carte », « quand tu arrives à la fin des 21 jours, tu recommences au début », « on devrait savoir combien on l'a payé quand on met le prix de vente ».

**Les faits (journal Render)** : `serie_programmer` a répondu 200 à 21:13:24 et la série est partie ; un seul `serie_etat` a suivi, puis plus rien : l'écran est resté sur le bouton. Je n'ai PAS trouvé pourquoi ce premier suivi ne s'est pas affiché (l'ancien `suivrePG` s'arrêtait en silence si la réponse manquait ou si l'adresse de la page avait changé). Les 12 refus venaient de NOTRE limite (10 annonces par mois du forfait gratuit, comptée dans le fil d'arrière-plan avec le vrai forfait : la vue « Platine » de l'admin n'y change rien), pas d'eBay. Cause réglée en p211 (admin jamais limité).

**Ce qui change**
- **La limite au début.** `quotaLot` / `limitesLot` : dès que les photos sont choisies (photothèque et « Choisir mes photos »), AVANT le tri et les lectures, on compare le nombre de cartes à ce que le forfait permet encore (lectures de photos du mois ; pour une vente : annonces du mois et annonces préparées du jour, `resume()["reste"]` donne maintenant `preparer_jour`). Pas assez → une fenêtre (plus un message de 5 secondes) : « Ton forfait permet encore 8 cartes… Faire les 8 premières » ou arrêter. Compte exact refait après le tri.
- **Avant d'envoyer à eBay** : `lancerPG` vérifie les annonces restantes avant le fond flou ; `serie_programmer` les revérifie pour TOUTE la série avant de lancer quoi que ce soit (`{ok: False, limite, reste}`), dans la requête (donc le bon message sur iPhone). Plus aucune carte refusée une par une à la fin.
- **L'écran d'envoi** (`rendreEnvoiPG`, `pgBilan`) : dès le toucher, l'écran change : « Photos · 12 / 19 » (le fond flou ; une carte gradée garde sa photo, d'où 19 sur 20), puis « Sending to eBay · 8 / 20 » avec une case numérotée par carte : crochet vert quand eBay a donné le numéro de l'annonce, « ! » si elle n'est pas partie. `suivrePG` réessaie une réponse qui ne vient pas (« le serveur ne répond pas : on réessaie ») au lieu de s'arrêter.
- **Le bilan honnête** : « 20 listings scheduled », « 8 scheduled · 12 not sent » ou « Nothing was sent » ; les raisons regroupées (« 12 cards : … », plus « refused by eBay » pour notre limite) ; « Try these 12 cards again ». Si la personne avait quitté l'écran, le bilan d'une série avec des cartes pas envoyées lui est montré une fois à son retour (`pgBilanAVoir`).
- **Le calendrier** (`pgDates`, `pgPlaces`) : au bout des 21 jours d'eBay (moins 2 h de marge), on repart de la première place, une heure plus tard : 2e tour, 3e tour. Plus de blocage ; une ligne le dit (« … we start again from the first slot, one hour later (2 rounds) »). (Cette idée existait le 5 nov., retirée le 16 nov. avec la refonte des rythmes.)
- **Le prix payé** (`pgPaye`) : sous la case du prix de vente, « Paid $40 » en gris, orange dès que le prix tapé est en dessous ; la case vide le montre entre parenthèses. `serie_candidates` rend `cout`.
- Tests : `tests/test_programmer_honnete.py` (serveur + fonctions de l'écran exécutées avec node) ; écrans vérifiés (430 × 932).

**La photo « tournée » (Kyrou)** : l'app ne tourne jamais une photo d'un quart de tour ; `photoStudio` met seulement le bord du bas à l'horizontale (quelques degrés). Les deux photos sont gardées comme le téléphone les donne ; sur cette carte le devant est imprimé en paysage et le dos en portrait, et les deux textes se lisent à l'endroit. Rien de changé. Idée si ça revient : un bouton « tourner » dans la fiche.

**Pas fait** : envoyer 2 cartes à la fois ; les messages d'erreur du serveur restent en français dans l'app en anglais ; le fond « en damier » des captures d'iPhone.

## p213 (14 déc. 2026) — Photo studio : 2 mm nets autour de la carte (au lieu de 4)

**Mathieu** (8 photos de ses cartes, tapis noir) : « c'est moi ou les photos ne semblent plus être corrigées ? Surtout les horizontales », puis : « le but est que la photo soit à niveau et bien centrée, avec 2 mm max de contour non flouté et le reste flou ».

**Vérifié avec ses 8 photos dans le code de l'app** : la correction tourne (carte trouvée sur 7 ; le slab PSA n'a pas de contour sûr et garde sa photo) ; le push p211/p212 n'y a pas touché. Mais elle ne se VOYAIT pas : ses photos sont déjà droites et centrées, le fond est noir, et la bande nette faisait 4 mm (18 nov, la Demidov holo). Sur une carte qui remplit la photo, 4 mm = presque tout le fond.

**Ce qui change** : `contourSur(G, coins)` regarde, juste dehors du contour (0,6 à 2,8 mm de chaque côté), si c'est du fond uni (écart-type ≤ 25). Oui → bande nette de **2 mm** ; non (fond à motif, contour lu DANS la carte) → les 4 mm restent, pour ne jamais flouter un bout de carte. Mesuré sur ses photos : vrai contour 0,5 à 22 ; contour déplacé de 1 à 3 mm dans la carte : 50 et plus sur au moins un côté. `STUDIO_V` 3 → 4 (app et `lockerroom.py`) : les cartes déjà en inventaire sont refaites à partir des originales quand on les programme sur eBay. Test : `tests/test_studio_2mm.py`.

**Pas changé** : le format de la photo. Une carte horizontale prise le téléphone debout reste une photo en hauteur (carte au centre, 2 mm nets, le reste flou). Proposé à Mathieu : la recadrer en largeur ; pas de réponse, donc pas fait. Le slab PSA : pas de correction (comme avant).

**p213b (14 déc., 8 h 11, sa capture « Photos · 3 / 7 » au-dessus de 18 cases : « /7 ??? »)** : le 7 comptait seulement les cartes qui n'avaient pas encore leur fond flou (11 l'avaient déjà) ; même confusion que « 19/19 » la veille. Le titre devient « Preparing photos… » et la phrase dit de quoi on compte : « 7 of your 18 cards still need their blurred background: 3 of 7 done. The others are ready. Stay in the app during this step ». « Reste dans l'app » : cette étape se fait dans le téléphone, iOS la met en pause si on change d'app (piste pour le bouton figé du 13 déc., pas prouvée).

## p214 (14 déc. 2026) — Admin › Abonnés : chaque tuile ouvre sa liste ; une annulation faite dans le portail Stripe est enfin vue

**Mathieu** (capture de la page Abonnés, filtre « Cancelling · 0 ») : « enlever la section en bas où tu sélectionnes cancelling, trial… ça sert à rien. Tu peux garder l'export CSV. On devrait juste avoir une fenêtre qui pop quand on clique sur une tuile : je vois Paying, je clique sur Paying, ça me sort une tuile que je peux scroller pour voir tous les noms. »

- **L'écran** (`adminAbonnes`, `listesAbonnes`, `feuilleListeAbonnes`, `rangeeAbonne`) : les 8 tuiles sont des boutons ; chacune ouvre une fenêtre avec SA liste (défilement, recherche seulement au-delà de 12 comptes) ; toucher un compte ouvre sa fiche, avec « ‹ retour à la liste ». La recherche, le tri et la rangée de filtres sous les tuiles sont partis. Restent, en petits liens : « Mes comptes et tests » (pour s'offrir le Pro, supprimer un compte test) et « Exporter (CSV) » (tous les comptes). Les listes suivent les mêmes règles que les chiffres de `admin.abonnes` (`essai_jours` voyage avec les données). Vaut aussi pour la vue du tableau de bord du CEO.
- **Trouvé en vérifiant sa capture avec Stripe** : la page disait « Paying 1 · Cancellations 0 », alors que le seul abonnement actif (8,99 $, créé le 24 nov., commentaire « testing ») est annulé et finit le 24 déc. Cause : annulé dans le portail, Stripe met une DATE (`cancel_at`) et laisse `cancel_at_period_end` à faux ; `paiements._depuis_abonnement` ne lisait que le second. Corrigé (`cancel_at_period_end or cancel_at`). **Ce compte-là ne se corrige pas tout seul** : l'app relit un abonnement seulement quand Stripe envoie un avis ; le prochain sera la fin, le 24 déc. (il passera « parti »). Pas de relecture forcée ajoutée.
- Tests : `tests/test_abonnes_tuiles.py`, `tests/test_paiements.py`. Écran vérifié (430 × 932, 15 comptes inventés).

## p215 (14 déc. 2026) — Inventaire : « Mes cartes » et « Vendues », une seule liste, un état par tuile ; une carte = une fiche

**Mathieu** : « pourquoi les cartes que j'ai mises en cédule sur eBay sont encore dans mon inventaire ? […] l'onglet On eBay fait juste doubler l'information : si elle est sur eBay, elle est dans ton inventaire. On garde Inventaire, et dans la tuile ça doit être clair qu'elle est sur eBay, programmée, pas sur eBay […] très, très, très simple (mêmes critères qu'iOS). »

- **2 onglets** : « Mes cartes » (tout ce qu'il possède, chaque carte une fois) et « Vendues » ; « À finir » seulement s'il y a quelque chose. Sous « Mes cartes », un contrôle segmenté filtre la MÊME liste : Tout · Pas sur eBay · Sur eBay · Collection, et un bouton rond trie (récentes, anciennes, joueur, prix payé, SlabIQ). Les clés d'avant restent (`tous`, `achetees` = pas sur eBay, `listee`, `collection`) : tous les raccourcis de l'app arrivent au bon filtre. Défaut : `tous`.
- **Une étiquette d'état par tuile** (`etatCarte`) : Pas sur eBay · Programmée · 18 déc. · Sur eBay · Collection · Prête à publier · Au gradage · Vendue. Toujours un ÉTAT ; le conseil (Vends, Vends tôt, Garde-la) est une 2e pastille en bas de la photo, seulement pour une carte pas sur eBay.
- **Les tuiles de chiffres** : aucune dans « Tout » et « Pas sur eBay » ; celles de la vente dans « Sur eBay », celles de la collection dans « Collection ».
- **RETIRÉ (dit à Mathieu)** : la vue « Achetées » bâtie sur les achats eBay (`vueAchetees`, plus appelée ; le code reste) : ses 4 tuiles (À mettre, Prêtes, Payé, Profit estimé), « ajoutée il y a X jours » sur la tuile, les tris « à mettre d'abord » et « profit estimé », la pastille « Sur eBay ? ».
- **Une carte = une fiche** (`achats_rapprocher`, `_doublons_a_voir`, `doublon_regler`) : au chargement de « Mes cartes » (une passe par minute et par compte), les achats eBay deviennent des cartes, ceux dont la carte existe déjà s'y relient seuls (règles prudentes d'avant, inchangées), et une paire pas assez sûre fait un bandeau « Une carte est peut-être ici en double » : les 2 photos, « Oui, la même carte » (l'achat passe à sa carte, qui prend le vrai prix payé ; la copie part) ou « Non » (plus jamais redemandé : réglage `doublons_non`). Jamais de fusion devinée.
- **La cause de « ça a cancellé l'envoi pour certaines » (13 déc.)** : les lectures restent 10 min en mémoire dans le téléphone ; pendant qu'une série partait au serveur, l'inventaire montrait encore « pas sur eBay » des cartes déjà programmées. `serieSuivreInv` : tant qu'une série est en route (`S.serieVive`), jamais la mémoire, et la liste se refait à chaque carte qui part.
- PAS TOUCHÉ : le contenu de la tuile (le slab standard du 19 nov), les 4 boutons ronds de l'en-tête.
- Tests : `tests/test_mes_cartes.py` (serveur + fonctions de l'écran avec node). Écrans vérifiés sur un compte d'essai (11 cartes dans tous les états, un doublon).

## p216 (14 déc. 2026) — Tableau de bord, « Aujourd'hui » sur un cell : 4 tâches, puis 4 lignes

**Mathieu** (enregistrement d'écran, 11 h 47) : « beaucoup trop lourd sur un cell, la section admin ». La page faisait 5 écrans : 21 tâches l'une sous l'autre (les pages ‹ 1/3 › du 20 nov ne jouaient que sur un écran large), puis 4 blocs. Sous 700 px : « À faire » montre 4 lignes et « Voir les 21 » ; Ce mois-ci, Prochaines échéances, Crédits et Demandes tiennent sur une ligne chacun (le chiffre qui compte à droite), le détail au toucher. Environ 1,3 écran. Rien ne change sur l'ordi. Test : `tests/test_admin_cell_leger.py`.

## p217 (14 déc. 2026) — CompSniper : notre budget suit SON cycle (du 22 au 22), plus le mois du calendrier

**Mathieu** (13 h 56, capture de compsniper.com : « Monthly plan 50,000 / 50,000 · Used up · resets Dec 22 · Credits 0 left », forfait Scale) : « combien de plus jusqu'au 22 ? ». Estimé (pas mesuré : notre compteur n'est pas lisible d'ici) : ~27 000 du cycle sont partis dans le méga test du 22 au 26 nov., le reste ≈ 1 000 à 1 300 par jour → 8 000 à 11 000 pour 8 jours ; crédits à 5 $ US par 1 000, sans expiration (compsniper.com/pricing, lu le 14 déc.). Il a acheté 10 000 crédits (14 h 02) : « il faut juste s'assurer qu'on ne bust pas après le 22 ».

**La cause** : `historique._periodes()` comptait par mois du calendrier (UTC). Le 1er décembre, notre compteur est reparti à zéro et l'app a cru avoir ses 50 000, alors que le cycle de CompSniper (22 nov. → 22 déc.) était déjà entamé de plus de la moitié par le méga test. Le rythme (`budget_jour`, `vendues._plafond_cs`) répartissait aussi « ce qui reste » sur les jours jusqu'à la fin du MOIS.

**Ce qui change (`historique.py`, `vendues.py`)**
- `cycle()` : dès le **22 déc. 2026** (`CYCLE_DEPUIS`), la période du budget est le cycle de CompSniper, du 22 au 22 (`LR_CS_JOUR_CYCLE`, 22 par défaut) ; la clé du compteur devient « c2026-12-22 ». Avant cette date : le calendrier, comme avant (ses crédits finissent le cycle en cours ; un compteur de cycle dirait « vide » tout de suite).
- `jours_restants()` : le rythme répartit ce qui reste sur les jours qui restent DU CYCLE.
- `reserve_gestes()` : une tâche de fond (`chasseur=True` : collecte, tendances) s'arrête à 3 % du bout (1 500 sur 50 000) ; un geste (fiche, annonce préparée) va jusqu'au plafond. Rien sur un forfait de moins de 1 000.
- `etat()` rend `renouvelle_le` et `jours_restants` (pas encore affichés).
- La banque YG, la banque PSA et le méga test lisent `utilises()["mois"]` : ils suivent le cycle sans autre changement.
- **À VÉRIFIER PAR MATHIEU** : `LR_HISTORIQUE_MOIS` dans Render doit valoir 50000 (le forfait Scale) ou moins. Je ne lis pas ses variables. Si elle vaut plus, le plafond ne protège rien.
- Limites dites à Mathieu : l'app ne connaît pas les crédits achetés ; d'ici le 22, rien ne l'empêche de les vider (au pire : refus 429, l'app retombe sur nos archives et réessaie aux 5 min). Le renouvellement de CompSniper peut tomber quelques heures après minuit UTC le 22.
- Test : `tests/test_cycle_compsniper.py`.

## p218 (14 déc. 2026, 14 h 19 – 14 h 45) — Inventaire : UNE rangée de 5 ; la question du doublon ne se pose plus pour deux cartes différentes

- **Mathieu, sa capture du nouvel inventaire (391 cartes)** : « il y a comme trop d'étages : Search, My cards / Sold, All / Not listed…, puis une espèce d'onglet en dessous. Pas besoin de My cards puis Sold : on met Sold dans la même rangée, il resterait juste les 5 options. C'est trop compliqué. » → `filtresBarreInv` : UNE rangée segmentée **Tout · Pas sur eBay · Sur eBay · Collection · Vendues** (`ONGLETS_INV`) et UN bouton rond (« Trier et filtrer » : le tri d'abord, puis les autres filtres et les sports ; il s'allume quand un tri ou un filtre est actif). Plus de 2e rangée (`sousBarreInv` rend vide, `#i-sous` reste caché), plus de bouton de tri à part. « À finir » n'est plus une pastille : une ligne verte en haut de la liste (« 3 cartes prêtes à publier · Finir › »), seulement s'il y en a. Le résumé (« 391 cartes · 13,4 k$ ») : une ligne de texte, plus une boîte. Vérifié à 430 px (anglais) et 375 px (français).
- **ERREUR DE MA PART (p215), corrigée** : « toutes les cartes que tu me demandes si elles sont identiques sont complètement différentes » (sa capture : une Clear Cut Canvas Signatures Red Ink /63 et une Metal Universe Gold Bullion de Brad Marchand). `_doublons_a_voir` proposait une paire dès que le joueur était le même et les titres un peu proches (0,42), même quand notre comparateur avait 6 raisons de refus. Maintenant : seulement une paire que `cartes_match.raisons_refus` tient pour LA MÊME carte, dans les deux sens, titres proches (0,45) ; il ne reste que les paires non reliées pour une raison douce (un coût tapé différent, plusieurs cartes possibles). Aucune fusion n'a été faite à tort : la fusion automatique suit les règles prudentes d'avant, inchangées ; ici ce n'était qu'une question. Leçon : je n'avais essayé la question que sur des paires qui étaient vraiment la même carte ; il fallait essayer deux cartes différentes du même joueur.
- **« Fix my prices » (14 h 25, ses captures)** : « pourquoi y'en a une qui descend dans le Too low, et y'en a qui restent au même montant ? ». Trois défauts d'AVANT aujourd'hui, dans `feuillePrixRapide` : (1) « À vérifier » (prix à plus du double du repère, moins de 8 ventes : sans doute une autre version) porte la même couleur que « sous le marché » → la carte arrivait dans « Too low » avec un prix à la BAISSE (sa SPx : 20 $ → 10 $) ; (2) « Trop bas » (rouge) arrivait dans « Too high » ; (3) un prix qui ne bouge pas une fois arrondi au multiple de 5 (5 $ → 5 $, le plancher) restait dans la liste à 0 %. → `prixACorriger(L, verdict)` (pur) : jamais une carte douteuse, « trop bas » va dans « à monter », « haut de la fourchette » n'est jamais « trop cher », et seulement un prix qui change dans le bon sens. Le compte « N too pricey » de la liste et celui des tuiles utilisent la même fonction (avant : 40 sur la liste, 24 dans la feuille). Test : `tests/test_prix_a_corriger.py`.
- **Règle de prix (14 h 37, Mathieu)** : « pour les prix, oublie pas qu'on doit être plus haut de 5-10 % de la last sold la plus élevée des 3 derniers mois ». → `hautVentes(c)` (= `comps_haut` : la plus haute vente retenue sur 90 jours, sans les prix aberrants, seulement si les comps sont sûrs ou 3 ventes et plus) et `prixVise(haut)` (le multiple de 5 le plus près de +7,5 %, jamais sous cette vente : 43 → 45, 100 → 110, 22 → 25, 20 → 20). Dans « Fix my prices », le prix proposé = `prixVise` quand la vente existe (la ligne dit « highest sale 100 $ »), sinon comme avant (repère + marge de négo). Dans `repere` : jusqu'à +10 % sur la plus haute vente (ou le prix visé arrondi), c'est « Bon prix », jamais « cher ». **15 h 56, sa réponse (« oui, sinon ça va créer des ambiguïtés »)** : UNE règle quand la plus haute vente est connue : sous cette vente = « Peut monter / Room to raise » (`sousHaut`, entre dans « à monter », même au-dessus de la médiane) ; de cette vente à +10 % (ou au prix visé arrondi) = « Bon prix » ; au-dessus = « Un peu cher » (% sur la plus haute vente) ou « Trop cher ». « Haut de la fourchette » (`hautOk`, 21 nov) n'existe plus. Sans plus haute vente connue : rien ne change (bandes du 15 nov). **15 h 57 : « est-ce qu'on peut mettre cette info dans Pro ? »** : PAS fait, décision à lui (licence eBay §9.5 : prix suggéré automatiquement = au-delà des deux gestes Pro du 27 nov ; et crédits CompSniper : rafraîchir chaque carte listée de chaque compte Pro chaque semaine). Question posée, en attente. Aussi vu, pas touché : une carte à 5 $ dont le marché est à 3 $ garde « Too high +67 % » sur sa tuile, sans correction possible (plancher 5 $).

### p219 — 16 déc 2026, 8 h 23 : une boîte de soccer donnée pour The Cup (prix des boîtes en magasin)
- **Mathieu (3 captures, « Correction très importante à faire !!! Pas du tout le bon produit. Assure-toi que tous les sets dans la section break sont les bons produits »)** : sous « 2025-26 Upper Deck The Cup », « Best price $500 · AC Games · 2 stores » ; les deux fiches : « 2025-26 Panini Select Road to FIFA World Cup Soccer International Hobby Box » (499,99 $, AC Games) et « …Road to the FIFA World Cup Hobby Box » (769 $, Eastridge).
- **Cause (mon code du 1er déc, `boites_prix.produit_de`)** : sans « Upper Deck » ni « The », The Cup se réduisait au mot « cup » ; il suffisait que les mots du set soient quelque part dans le titre, et la recherche envoyée au magasin était « 2025-26 cup ». 15 produits sur 27 tiennent en un mot (Premier, Ice, Allure, MVP, Artifacts, Stature…) : la même faiblesse partout (« Marvel Premier », « Premier League »…). Aussi : on cherchait « opeechee » au lieu de « O-Pee-Chee ».
- **Correction** (`VERSION = 3`) : `pourquoi_pas(titre, produit)` (pur) : un titre de magasin est notre produit seulement si (1) il porte la saison du produit (un titre sans saison n'est jamais accepté), (2) le nom du set y est écrit en entier et d'un seul tenant (`phrase_set` : « the cup », « series 1 », « opeechee platinum »), (3) il ne reste aucun autre mot que des mots de boutique (`_BOUTIQUE` : hobby, box, hockey, upper deck, pre-order, sealed, mois…). Un mot de plus = un autre produit. `requete_set` : la recherche porte le vrai nom (« the cup hockey », « 2025-26 the cup »). **Un prix absent vaut mieux qu'un prix faux** : cette règle peut écarter de vraies offres dont le titre porte un mot de boutique que je n'ai pas prévu → à lire dans le journal et à ajouter à `_BOUTIQUE`.
- **En ligne** : `lire()` ne montre plus les offres d'une ancienne version (rien jusqu'à la passe suivante, lancée tout de suite par `rafraichir_si_besoin`, ~5 min) ; à la passe, le suivi des prix (`historique`) d'un produit dont une ancienne offre n'était pas le bon produit repart de zéro, celui des autres est gardé.
- **Journal (pour vérifier à l'œil chaque produit)** : « Boites : <produit> : N offre(s) · magasin « titre » prix ; … », « Boites : N produits sur 27 ont un prix en magasin ; sans prix : … », « Boites (ecarte) : « titre » · magasin · prix · mots en trop : … » (au plus 40).
- **Écran** : dans « Where to buy the box », le nom du produit tel que le magasin l'écrit s'affiche sous chaque magasin (`.bx-t`).
- **Même classe, corrigée aussi** : le prix d'une boîte scellée tiré des VENTES (`valeur_produit.mesurer` → `prix_boite` → verdict « ouvrir / scellée ») ne demandait que le mot « box » et l'année. → `boites_prix.vente_de_la_boite` : nom du set en entier, bonne saison (une année seule reste acceptée), aucun mot d'un autre fabricant / sport (`_AUTRE_MONDE`), aucun produit plus précis du catalogue (O-Pee-Chee Platinum n'est pas O-Pee-Chee). Prend effet à la prochaine mesure de chaque produit (7 jours) : PAS de mesure forcée (crédits CompSniper). Je n'ai pas pu lire les valeurs en ligne : je ne sais pas si l'une d'elles était fausse.
- Tests : `tests/test_boites_bon_produit.py` (le vrai catalogue : chaque produit ne reconnaît que son propre titre ; ses deux fiches mot pour mot ; la migration), `tests/test_boites_prix.py` inchangé.

### p220 — 16 déc 2026, 9 h 11 : tour des bogues, to-do à jour, l'admin au cell repensé (phase 1)
- **Mathieu** : « Peux-tu faire un tour de l'app pour bug, mettre à jour ma to-do et aussi revoir le concept, lay-out, style de toute la section admin ? » puis (9 h 12, devant l'accueil admin) : « un menu déroulant en haut, des tuiles sur lesquelles je peux même pas cliquer pour aller vers la section, une to-do interminable, je scroll pendant des années, c'est infernal. Ça serait supposé être toutes des one-pagers, avec des KPI que je peux cliquer pour voir le data. Ça me prend 15 minutes d'aller chercher les nouveaux abonnés. Pense iOS, pense Apple : simple et efficace. On n'a pas besoin de tout montrer le data au complet. »
- **Admin au cell (< 700 px), phase 1** : l'accueil tient sur UN écran (`cmAccueil`, `.ceo-m`) : 6 chiffres qui sont des boutons (`cmK` : Revenu et Net → Revenus et coûts ; Abonnés Pro → Abonnés ; **Nouveaux comptes** et **Essai → Pro** ouvrent directement la liste des comptes, `data-cm-ab` → `feuilleListeAbonnes`) ; « À faire » sur UNE ligne (`.cm-todo` : combien d'urgents, la première tâche) ; 9 raccourcis (icône, nom, pastille de ce qui est à régler). Plus de menu déroulant au cell (`#ceo-nav-m` caché) : chaque section a « ‹ Admin » et son nom (`.ceo-ret`, dans `tete()`). « À faire » a sa page (`S.ceoTodoVue`, classe `cm-todo-on` sur la section apercu : on réutilise la carte `.ceo-todo` existante et tous ses gestes) : une liste comme Rappels d'iOS (rond à cocher à gauche, sa couleur = l'urgence, 2 lignes au plus), en 3 paquets (`cmListe`, `cmCat` : Urgent, Bientôt, « Plus tard » replié, `S.ceoTard`). À l'ordi (≥ 700 px) : rien ne change (les en-têtes de paquets ne sont PAS dans le DOM : le pagineur de « À faire » compte les enfants).
- **PAS fait (phase 2, à faire approuver page par page)** : chaque section en « une page » (2 à 4 chiffres en haut, une courte liste, le détail au toucher). Mesuré au cell, sur le compte de test : Mes tâches 3,5 écrans, Taxes et obligations 3,1, Outils admin 2,2, Données vivantes 1,9, Croissance 1,9, Abonnements 1,5, Sécurité 1,4. Les 6 chiffres de l'ordi ne sont pas encore des boutons.
- **To-do (`ceo.py`)** : tout était « Urgent » parce que chaque tâche portait une date de fin novembre, dépassée (`prioTache` : échéance passée = urgent). `AJUSTER["ajuster_16dec"]` (nouveau mécanisme, appliqué une fois, jamais sur une tâche faite) : dates retirées sauf les vraies échéances, importance remise à jour. `CLOS["clos_16dec"]` : c2_matin (posts de lancement, dépassée), c2_marketing (proposition du 2 déc, dépassée), l2_c_nouv (lancement passé). g_decisions reste ouverte (elle porte les petites décisions regroupées le 23 nov). `SEMIS["tour_16dec"]` : 3 tâches à lui (tirage aujourd'hui, LR_HISTORIQUE_MOIS avant le 22, calendrier des sorties refusé) et 1 à Claude (admin, phase 2). Pas ajoutées pour ne pas rallonger la liste, restent des questions posées dans la conversation : le prix visé pour Pro ; arrêter les 2 tâches planifiées inutiles. La liste ne grossit pas : 26 ouvertes sur un compte neuf (18 à lui, 8 à Claude ; « Claude : vitesse » reste ouverte : le Radar a mis 26,8 s au journal du 16 déc), dont 5 urgentes à lui ; mêmes plafonds que `test_ceo_menage` (26 / 18 / 8). **Je ne lis pas sa liste en ligne** : ce qu'il a ajouté ou coché lui-même n'est pas touché.
- **Tour des bogues** : (a) parcours automatique de 22 écrans (375×667 et 390×844, anglais et français, compte semé et compte neuf) : aucune erreur de page, aucun appel en échec, aucun débordement. (b) journal du serveur, 48 h : aucune réponse 5xx. Corrigés : **Radar « joueur Cale Makar : FileNotFoundError »** (`ebay_compte._ecrire` : deux fils écrivaient le même « .tmp » ; chaque écriture a son fichier temporaire) ; **« Comparaison des sources : 429 »** une quinzaine de fois par heure (l'autre source, forfait fini le 18 nov : un refus arrête la comparaison pour la journée) ; **« Sorties : 401 »** à chaque heure (un site qui nous refuse est redemandé une fois par jour, `ECHEC_REFUS_S` ; le calendrier des sorties n'est plus mis à jour → tâche à lui) ; **« 66,7% »** en anglais (`pcC`). Vus, pas corrigés : eBay répond 429 sur les vues des annonces (limite d'appels de l'app → Application Growth Check) ; CompSniper 429 sur la banque YG à 7 h 23 ; au cell de 390 px de large le logo touche la pastille ADMIN (admin seulement) ; `p + ".tmp"` partagé ailleurs (lockerroom 5502 et 8058, indice_joueurs 422, nhl 49 : même risque, moins de fils).
- **Revenu affiché** : « Monthly revenue $17.98 · Pro subscribers 2 ». Stripe (lu le 16 déc) n'a qu'UN abonnement actif : son test du 24 nov (« testing »), qui finit le 24 déc. Le 2e Pro n'est pas dans Stripe (Apple, ou un compte compté à tort) : pas vérifié. La tuile « Abonnés Pro » ouvre maintenant la page où le voir.
- Tests : `tests/test_admin_accueil_cell.py`.
- **Phase 2a (10 h 50, « Oui » à l'accueil et à « refaire les sections une par une sur le même modèle » ; il n'a pas choisi de section)** : au cell, dans une section, chaque carte qui a un titre (`.ceo-c > .ceo-c-t`) devient une ligne qui s'ouvre au toucher (`cm-pli`, `S.cmOuv` : ce qui est ouvert le reste quand la page se redessine ; pas la fenêtre « Ton entreprise » ; un bouton dans un titre garde son geste), avec son chiffre à droite quand il existe (`.cm-v` : Revenus, Coûts, Résultat ; « n à faire » par catégorie d'obligations). Sécurité : ce qui est à régler d'abord, « n vérifications en règle » sur une ligne (`.cm-verifs`, `.cm-ok`). Croissance : le titre de chaque piste, son texte au toucher. Abonnements : 3 tuiles par rangée. Mesuré au cell (390×844, compte de test) : 11 sections sur 14 tiennent maintenant sur UN écran (avant : Mes tâches 3,5 écrans, Taxes 3,1, Croissance 1,9, Abonnements 1,5, Sécurité 1,4). **Restent longues, pas touchées (ce sont d'autres fonctions de rendu)** : Outils admin 2,1 écrans, Données vivantes 1,8, Entraîner SlabIQ 1,3.

### p222 — 16 déc 2026, 11 h 25 : « Pas un joueur ça » (une équipe dans les questions SlabIQ)
- **Mathieu (capture : question SlabIQ « Montreal Canadiens · Well known, but his cards sell little · Fame A+ · What letter does this PLAYER deserve »)** : « Pas un joueur ça ».
- **Cause** : `demande_legale._tous_les_noms()` prend le champ « joueur » de chaque carte du catalogue, qui est le SUJET de la carte : les 32 équipes (cartes à échanger « Base Set - Rookie Redemptions » d'Artifacts 2026-27), 10 provinces, 10 oiseaux, 10 poissons (Parkhurst), 15 mascottes (MVP), « Checklist », « TBD », des cartes datées (« Alex Ovechkin - 1/12/24 »). Chacun recevait une fiche (visites Wikipedia : la page d'une équipe ou d'une province est très visitée → Notoriété A+), une cote, et une question quand ses signaux ne s'entendaient pas.
- **Correction** : `indice_joueurs.est_equipe(nom)` (les 32 équipes, d'anciennes équipes, les surnoms et villes de 2 mots), `non_joueurs_catalogue()` (les sujets des sous-ensembles oiseaux / poissons / provinces / mascottes), `est_joueur_possible(nom)` (ni équipe, ni date ou chiffre, ni sujet non-personne). Appliqué à : la liste des noms à lire (`_tous_les_noms`), les questions SlabIQ (`slabiq_questions`, les deux sources), et le RÉSULTAT de `calculer` (plus de cote pour ces noms).
- **Pas changé, décision SlabIQ à lui** : ces faux joueurs restent dans la POPULATION du calcul des rangs tant que leur fiche existe (`noms = set(base) | set(stats_j)` inchangé) : les lettres des vrais joueurs ne bougent pas d'un point (testé). Les en retirer serait plus juste (32 équipes et 10 provinces occupent le haut du rang « notoriété », donc chaque vrai joueur est un peu sous-classé en notoriété), mais déplacerait quelques lettres. Question posée.
- Test : `tests/test_pas_un_joueur.py` (sur tout le catalogue : 32 équipes, 45 sujets retirés, aucun « Prénom Nom » retiré à tort ; 1 331 noms à lire).
- **Boîtes, vérification en ligne (p219 poussé à 11 h 20, commit 5811d9b ; 1re passe finie à 11 h 35)** : j'ai lu le journal, produit par produit. 26 produits sur 27 ont un prix en magasin (sans prix : « Star Rookies Box Set », un coffret, jamais une boîte hobby). Chaque titre retenu est le bon produit, dans la bonne saison. **2025-26 The Cup : Miraj Trading 2 650 $ et 401 Games 2 700 $** (la vraie boîte), au lieu de la boîte de soccer à 500 $. Écartés avec raison : les « CHL Edition » de SP Game Used, « Parkhurst Champions », « Black Diamond (CDD Exclusive) », un paquet à 16 $, le soccer Panini / Topps « Premier League ». Écartés à tort, corrigés ici (`_BOUTIQUE` + « canada », « canadian » ; un mot du nom du set répété n'est plus « de trop ») : 5 boîtes d'AC Games marquées « (Canada Only) » et l'O-Pee-Chee de Cardboard Memories (« O-Pee-Chee - OPC - »). Prix à l'œil, pas des erreurs de produit : Cardboard Memories est souvent bien plus bas que les autres (The Cup 2024-25 à 1 800 $ contre 3 200 à 3 700 ; SP Game Used 210 $ contre 325 à 350 ; Ultimate 330 $ contre 475 à 500) : pas vérifié sur leur site.

## p223 (16 déc. 2026) — « The SlabCoach Score has not retrained in 3 days » : quand la place manque la nuit, le serveur la fait

**Le signalement (Mathieu, 14 h 44, capture de Admin › Live data, puis « ?? »)** : tuile rouge « The SlabCoach Score has not retrained in 3 days · mémoire libre insuffisante (1539 Mo, il en faut 1700) : l'ancien modèle reste ». Rien de cassé pour les usagers (le modèle du 13 déc. sert toujours), mais la cause est de fond.

**La mesure (Render, 14 au 16 déc.)** : depuis p209 (les processus se remplacent), le serveur au repos prend 2,4 à 2,65 Go entre 2 h et 4 h du matin (7 h à 9 h UTC) ; il reste 1 450 à 1 650 Mo, sous le plancher du Score (1 700) et du test du site (1 900). Le 16 déc. : « reapprendre : lance » à 8 h 43 et 9 h 43 UTC, refusés par l'enfant (1 539 Mo). Le plancher a ses raisons (plantages des 13 et 14 nov. ; sous ~100 000 ventes le modèle ne bat pas celui en place) : on ne le baisse pas. Un processus neuf, lui, prend 300 à 600 Mo (après un déploiement : 1,36 Go en tout).

**Le correctif : `recyclage.faire_place(pour, libre_mo)`**
- `score_appris.taches_si_besoin` regarde maintenant la mémoire AVANT de lancer l'enfant. Pas assez : `faire_place("score")` et on sort (« place demandee », rien de noté dans l'historique). `auto_iq.tick` : pareil (« site »).
- 1re demande : le **processus des tâches de fond** se remplace à son prochain moment calme (mêmes règles que le plafond doux : 10 min de vie au moins, aucun fil au travail deux vérifications de suite, aucun enfant ; il doit dépasser `PLACE_MO` = 700 Mo). Aucun client ne le voit. Il rend 700 à 1 000 Mo. Le processus neuf refait sa boucle 3 minutes après son départ, trouve la place et lance l'apprentissage.
- 2e demande (10 min à 3 h plus tard, ça n'a pas suffi) : le **worker** aussi, à son moment calme. En 2e seulement : un worker neuf est froid, le premier client du matin attend le Radar ~1 minute.
- 3e fois : `faire_place` rend False, le refus est noté comme avant (il compte dans les 3 essais de la nuit) et la tuile rouge le dit.
- Jamais en rond : un processus ne se remplace qu'une fois par 3 heures pour une demande (`PLACE_ENTRE_S`, lu dans le journal de `/data/recyclages.json`, genre « place ») ; une demande vaut 30 minutes. Repli (`LR_TACHES_SEPAREES=0` ou tâches dans le maître) : rien à remplacer, refus noté tout de suite, comme avant.
- Une demande faite à la dernière minute de la nuit reste valable : `recyclage.place_pour("score")` laisse partir l'apprentissage juste après 10 h UTC.
- **La taille de l'apprentissage** : après un remplacement il peut rester 2,5 Go et plus, mais les processus neufs regrossissent (+100 à +450 Mo dans l'heure). `score_appris.MO_COMPTE_PART` = 0,55 : on ne compte jamais plus que 55 % de la limite du serveur pour choisir le nombre de ventes (4 Go : 2 250 Mo → 157 000 ventes, pic prévu ~1,9 Go ; le plus gros pic MESURÉ reste 120 000 ventes = 1 324 Mo). Sur 8 Go : toutes les ventes prévues, comme avant. Le garde-fou de précision et le gardien de mémoire ne changent pas. Aucune règle de SlabIQ n'est touchée.
- **La tuile** : le refus « mémoire » se lit dans la langue de l'app (il sortait en français dans l'app en anglais) et dit la suite : « Not enough free memory last night (1,539 MB, needs 1,700): the current model stays. The server makes room and retries tonight. »
- Dans le journal Render : « Memoire : place demandee pour le Score SlabCoach (1539 Mo libres) : le processus des taches de fond se remplace a son prochain moment calme (s'il depasse 700 Mo) », puis « Memoire : le processus des taches de fond se remplace (1100 Mo, place demandee pour score ; moment calme) », puis « Score SlabCoach : {… "reapprendre": "lance"} ».
- Fichiers : `recyclage.py`, `score_appris.py`, `auto_iq.py`, `source/src_app.html` (+ `ui/app.html`), tests `test_recyclage.py`, `test_score_reessai.py`, `test_auto_iq.py`.
- **Pas encore MESURÉ en production** : la première nuit après le push (17 déc., 7 h à 9 h UTC) dira si le processus des tâches trouve son moment calme assez vite et si l'apprentissage passe. À lire le lendemain : les trois lignes ci-dessus, et « trained Dec 17 » sur la tuile.

**Tirage des 100 abonnés (16 déc.)** : fait par random.org, Third-Party Draw #308,331 (17:42:48 UTC, 210 participations, 94 comptes), fiche **privée** (pas « entrant-accessible » : seul le compte Slabcoach la voit, non modifiable). Gagnant : asher_hark123 (suit @slabcoach, a aimé le post, 1 participation valide). Message privé envoyé par Mathieu à 13 h 11 : il a 7 jours (jusqu'au 23 déc., 13 h 11). Programmé dans Buffer pour le 16 déc. 20 h : carrousel Instagram (4 slides dont la vidéo de la fiche, sans coupe), story Instagram, post Facebook (4 images : Facebook refuse images + vidéo). La légende dit l'écart avec le post du 14 déc. (liste promise avant le tirage et mélange à l'écran ; fait : liste remise à random.org, publiée avec le résultat). Prochain tirage annoncé à 500 abonnés : le faire en « entrant-accessible ».

## p224 (16 déc. 2026) — Fiche d'un deal : 30 secondes avant les ventes réelles (un index manquait dans la base des ventes)

**Le signalement (Mathieu, 18 h 32, capture de la fiche Shesterkin Premier Acetate Star Auto Patch /35, « Looking up real sales of this card… 89 % »)** : « ça prend 30 secondes avant que les comps apparaissent en bas, c'est inacceptable ».

**La mesure (journal Render, 23:31 UTC, la même fiche)** : `Lent : POST /api/annonce_detail 31,6 s`. Les « Pile » : 4 s dans `vendues._archives0` (la recherche dans nos archives par titre), puis **23 s dans `deals._archives_joueur`** (ligne de la requête SQL), appelé par `deals.avec_ventes_du_joueur` (règle du 26 nov. : quand la recherche de la carte n'a aucune vente depuis 30 jours, on ajoute nos autres ventes récentes de la même carte). Donc : les cartes rares, celles du Radar. Les 3 fiches suivantes : 9,2 s (dont `patchs.compter`, un appel de vision), 3,1 s, 6,4 s. En 3 jours, seulement 5 fiches de plus de 2 s au journal.

**La cause** : la requête « ventes de ce joueur depuis 90 jours » (`WHERE q >= ? AND q < ? AND le >= ?`). La clé primaire est (q, cle) : elle trouve les ventes du joueur, mais la date n'y est pas. SQLite allait donc lire sur le disque CHAQUE vente du joueur, de toute sa vie, éparpillée dans tout le fichier, pour jeter celles de plus de 90 jours. Avec 2,2 millions de ventes et presque pas de cache de fichiers sur le serveur, ça fait des dizaines de secondes pour une vedette.

**Le correctif**
- `base_ventes.INDEX_Q_LE` = index `ventes_q_le` sur (q, le) : la date se lit dans l'index, seules les ventes récentes vont au disque.
- `base_ventes.index_joueur_si_besoin()` : appelé chaque heure par `server._valeurs_auto` (processus des tâches). Construit l'index UNE fois, seulement à 5 h ou 6 h UTC (minuit, 1 h à Montréal : pendant la construction, les lectures attendent), avec au moins 1 Go libre sur le disque, jamais pendant que le Score réapprend. Journal : « Base des ventes : index (q, le) construit en N s (+N Mo) ».
- `base_ventes.index_joueur_present()` (regardé au plus aux 10 min tant qu'il manque). `deals._archives_joueur` : `INDEXED BY ventes_q_le` quand l'index est là ; sans lui, ou si la base est remplacée par une copie sans index, la requête d'avant. Les ventes rendues sont les mêmes : aucune valeur ne change.
- Une base neuve (tests, autre sport) a l'index dès sa création (`_cx`, table vide).
- Banc d'essai (`/tmp/banc`, 2,2 millions de ventes, un joueur de 77 000 ventes dont 17 600 récentes, cache du disque vidé) : `_archives_joueur` 4,6 s et 332 Mo lus → 0,5 s et 67 Mo ; index construit en 2 s, +104 Mo. Sur le disque de Render ce sera plus lent dans les deux cas : le rapport compte, pas les secondes.
- Test : `tests/test_index_joueur.py`.
- **Pas encore mesuré en production** : l'index se construit la nuit du 16 au 17 déc. À lire le 17 au matin : la ligne « index (q, le) construit », puis les « Lent : POST /api/annonce_detail ».

**Ce qui reste lent sur une fiche (pas corrigé ici)**
- `vendues._archives0` : `titre LIKE '%nom%' AND titre LIKE '%mot%' ORDER BY le DESC LIMIT` relit jusqu'à un an de ventes quand le mot est rare (≈ 4 s ici). Le changer touche à quelles ventes sont trouvées : à faire avec un banc d'essai.
- `patchs.compter` : le nombre de couleurs d'une patch se compte par un appel de vision PENDANT la fiche (≈ 5 à 9 s la première fois). À précalculer par le chasseur.
- L'ouverture de l'app : `/api/accueil` 5,0 s, `mes_deals` 3 s, `inventaire_liste` 3 s, `consignataires_liste` 2,5 s (23:31:06, « 8 en cours »).

**Contenu Instagram (16 déc., soir)** : rien n'est programmé après le post du gagnant (20 h). En brouillon dans Buffer : 4 reels montés (Ép. 4 Bourque, 5 St. Louis, 6 McDavid pré-LNH, 7 Hasek) ; proposés du jeu. 17 au lun. 21 avec « You pick the next card » le dimanche (`/mnt/user-data/outputs/semaine/nextcard500.jpg`) : **en attente de son oui**. Chiffres Buffer : concours 92 commentaires / 12 abonnés ; reel « Upber Deck » 728 vues, 5 partages ; Lemieux 141 vues ; carrousels de texte ≈ 0. Règles de Mathieu ce soir : chaque post s'ouvre sur une image ou une vidéo (jamais du texte seul) ; app promue « de manière légère » (la curiosité, le papa perdu au magasin qui achète pour lui et son gars) ; posts hebdo « top 5 » des tendances (montants jamais affichés ; top 5 de la semaine passée, l'app garde le direct et les 100 rangs) ; cartes A+ et pourquoi. Idées de fun facts vérifiées (sources : SCD « 10 hockey card blunders », The Hockey News, ESPN, Wikipedia) : Kevin Lowe OPC 1988-89 no 229 avec les stats de Gretzky (1 544 points) ; Lemaire en Sabres (Topps 1974-75 no 24) ; Larmer/Ludzik inversés (OPC 1983-84 nos 105-106) ; Young Guns Jared Aulin 2001-02 no 220 ; David Ayres (Young Guns d'un conducteur de Zamboni) ; la T206 Wagner de Gretzky (451 000 $ en 1991) ; Lindros en Blue Jays (Score 1990 no 100T) ; Pro Set 1990-91 no 705 « The Puck ». À monter d'abord : Lowe, Lemaire, Ayres (il faut ses photos des cartes). Pour les captures de l'app : le navigateur intégré de l'app Claude sur son PC, il doit s'y connecter lui-même à slabcoach.com et passer en vue Pro.


## p225 (17 déc. 2026) — Le top 5 de la semaine, lisible sans compte (pour le post Instagram hebdomadaire)

**La demande (Mathieu, 9 h 14)** : « essaye de voir si tu peux faire une vue custom exprès pour notre post qui va avoir lieu chaque semaine. Tu devrais être capable d'aller fetcher l'info par toi-même. » Avant : la page Tendances demande un compte, et le navigateur de Claude sur son PC n'est pas connecté ; il fallait ses captures d'écran chaque semaine.

**Ce qui est fait**
- `post_semaine.py` (nouveau) : `geler_si_besoin(tendances)` fige UNE fois par semaine (le vendredi UTC, `JOUR_GEL = 4` ; et au tout premier passage après le push) les 5 premiers de « Rising » et de « Falling » (joueurs : `cats.haut` / `cats.bas` de `_tendances_iq0`) et les 5 cartes (joueur + sorte) en hausse et en baisse (`tendance_sortes.page()`, seulement les mouvements « nets »). Fichier `/data/post_semaine.json`.
- Liste blanche : rang, nom, pct (écart vs la normale de 12 mois), mois (« highest in N months »), lettre, courbe ramenée de 0 à 100, et une somme de contrôle par rang (|pct| + points de la courbe, pour vérifier une recopie). **Jamais un prix**, aucun autre champ de la page. Une liste de moins de 3 noms reste vide.
- `server.py` : route publique `GET /semaine/top5.json` (« /semaine/ » ajouté à `_PUBLIQUES`) : elle ne fait que LIRE le fichier (aucun calcul), `X-Robots-Tag: noindex`, cache 10 min ; 404 `{"ok": false}` tant que rien n'est figé ou si `LR_SIGNAUX_MARCHE=0`. `_tendances_completes()` + l'appel dans `_valeurs_auto` (chaque heure, processus des tâches ; la page Tendances n'est recalculée que le jour du gel).
- Test : `tests/test_post_semaine.py`.

**Ce que ça change pour le public** : les 5 premiers noms de chaque liste, une fois par semaine, deviennent lisibles sans compte (dans l'app, un compte gratuit ne voit que les 5 DERNIERS du top 100). C'est voulu (Mathieu, 16 déc. : « le top 5 des ascendants puis le top 5 des descendants ; tout le reste, le monde va falloir qu'ils prennent notre application ») : c'est exactement ce que le post montre. Le direct et les 95 autres rangs restent dans l'app.

**Comment Claude le lit** : le poste de travail en ligne de Claude ne joint pas slabcoach.com par curl (liste de domaines permis du compte), mais WebFetch le lit (essayé sur `/preuve/chaine.json`). WebFetch passe par un petit modèle : demander un tableau (nom, pct, mois, courbe, controle) et vérifier la somme de contrôle de chaque rang. Gabarit du visuel : `/tmp/concours/stats/faire.py` (à refaire si l'environnement est neuf : 1080 × 1350, rang, nom, courbe, pastille du %).

**Pas encore vu en production** : après le push, le premier gel arrive au premier passage de la boucle de l'heure (3 min après le démarrage, puis chaque heure) ; ligne du journal « Post de la semaine : top 5 fige (N hausses, N baisses, semaine du …) ». Le gel suivant : vendredi 18 déc. après 00:00 UTC.

**Posts de la semaine (17 déc., approuvé par Mathieu à 8 h 27)** : jeu. 17 Bourque (fun fact), ven. 18 top 5 en hausse (stats SlabCoach), sam. 19 « Buying a card as a gift and you don't know cards? » (l'app règle un problème ; il doit filmer le scan : une bonne carte, une carte piège, la fiche d'un joueur ; pas le Radar ni les comps, qui montrent des prix tirés d'eBay), dim. 20 « You pick the next card », lun. 21 McDavid. Dans Buffer, les 5 reels + l'image sont encore programmés comme avant (Bourque 17, St. Louis 18, McDavid 19, image 20, Hasek 21) : le remplacement se fait seulement quand il a vu et approuvé les deux nouveaux posts. Sa règle : chaque semaine il faut des stats tirées de SlabCoach, des fun facts et un post où SlabCoach règle un problème de notre clientèle.

**Suivi p223 (nuit du 17 déc.)** : le Score a réappris du premier coup à 07:14 UTC (assez de mémoire libre, « faire de la place » n'a pas servi) ; pic ≈ 3,7 Go sur 10 min ; tuile « trained Dec 17, 93.3 % », « Everything is learning as planned » (sa capture, 9 h 12). Un autre pic à 3,5 Go vers 09:20 UTC (« Memoire : 3290 / 4096 Mo … memoires videes »), cause pas encore cherchée. p224 poussé le 17 déc. à 8 h 13 (commit 01dfb62) : l'index se construit la nuit du 17 au 18.
