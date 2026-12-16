"""
SLABCOACH - le tableau de bord du CEO (16 nov 2026).

Mathieu : « pour le lancement officiel, comme admin et CEO, je dois avoir une page un peu a la Shopify ou je vois tous les
outils que mon app utilise, mes abonnes, les bugs, propositions, credits, tous mes abonnements, les couts associes, rappel
pour les taxes et autres responsabilites gouvernementales et financieres, securite du site ; ultra complete pour l'ordi,
le cell n'a pas besoin d'etre aussi puissant ; ajoute des choses que j'ai peut-etre manquees (pubs, affiliation, commandites) ».

Tout est calcule a la volee a partir de ce que le serveur sait deja (comptes, demandes, quotas, erreurs, sauvegarde). Ce que
seul Mathieu sait (le cout de chaque abonnement, ses dates de renouvellement, son statut d'entreprise, ce qui est fait dans
ses obligations) est garde dans admin_ceo.json, modifiable depuis la page. AUCUN secret n'est jamais renvoye : pour chaque
service, seulement « configure : oui / non ».

Les rappels fiscaux sont des reperes generaux pour un travailleur autonome au Quebec ; ils ne remplacent pas un comptable.
"""
import json
import os
import re
import threading
from datetime import date, datetime, timedelta

_verrou = threading.Lock()

# [cle, nom, role, categorie, variables d'environnement qui le configurent, lien du tableau de bord, cout connu par defaut]
SERVICES = [
    ("render", "Render", "Héberge le serveur et le site", "infra", ("RENDER_EXTERNAL_URL", "RENDER_GIT_COMMIT"), "https://dashboard.render.com", None),
    ("domaine", "Nom de domaine slabcoach.com", "L’adresse du site", "infra", (), None, None),
    ("github", "GitHub", "Le code et ses versions", "infra", (), "https://github.com", None),
    ("r2", "Cloudflare R2", "Sauvegarde de nuit des données", "infra", ("R2_BUCKET", "R2_ACCESS_KEY_ID"), "https://dash.cloudflare.com", None),
    ("codemagic", "Codemagic", "Compile l’app iPhone", "infra", (), "https://codemagic.io/apps", None),
    ("apple", "Apple Developer", "App Store, connexion Apple, notifications", "magasins", ("APPLE_BUNDLE_ID", "APNS_KEY_ID"), "https://developer.apple.com/account", {"montant": 99, "devise": "USD", "periode": "an"}),
    ("google", "Google (connexion)", "Se connecter avec Google", "magasins", ("GOOGLE_CLIENT_ID",), "https://console.cloud.google.com", None),
    ("stripe", "Stripe", "Paiements de l’abonnement sur le web", "paiements", ("STRIPE_CLE_SECRETE",), "https://dashboard.stripe.com", None),
    ("ebay", "eBay Developers", "Annonces, ventes, Radar (API)", "donnees", ("LOCKERROOM_EBAY_API",), "https://developer.ebay.com/my/keys", None),
    ("epn", "eBay Partner Network", "Commissions sur les achats faits par nos liens", "revenus", ("LOCKERROOM_EPN_CAMPID",), "https://partnernetwork.ebay.com", None),
    ("anthropic", "Anthropic (Claude)", "Lecture des photos, agent des demandes, conseils", "ia", ("ANTHROPIC_API_KEY",), "https://console.anthropic.com", None),
    ("soldcomps", "SoldComps", "Ventes comparables (comps)", "donnees", ("SOLDCOMPS_CLE",), None, None),
    ("compsniper", "CompSniper", "Ventes comparables (crédits)", "donnees", ("COMPSNIPER_CLE",), None, None),
    ("thecardapi", "TheCardAPI", "Moisson de ventes", "donnees", ("THECARDAPI_CLE",), None, None),
    ("highlightly", "Highlightly", "Faits des matchs (stats en direct)", "donnees", ("HIGHLIGHTLY_CLE",), None, None),
    ("cardsight", "CardSight", "Reconnaissance des cartes", "donnees", ("CARDSIGHT_CLE",), None, None),
    ("psa", "PSA", "Population et données de gradation", "donnees", ("PSA_JETON",), None, None),
]
CATEGORIES = {"infra": "Hébergement et code", "magasins": "Magasins d’apps et connexion", "paiements": "Paiements",
              "donnees": "Données et API", "ia": "Intelligence artificielle", "revenus": "Revenus"}

# Les obligations : [cle, titre, detail, categorie, frequence, quand (mois, jour) ou None]
OBLIGATIONS = [
    ("tps_tvq_seuil", "TPS/TVQ : surveiller le seuil de 30 000 $", "Au-delà de 30 000 $ de ventes taxables sur 4 trimestres de suite, l’inscription à la TPS et à la TVQ devient obligatoire. Les ventes via l’App Store : Apple perçoit les taxes. Les ventes web via Stripe : c’est à toi de les percevoir une fois inscrit.", "taxes", "continu", None),
    ("tps_tvq_declarations", "Déclarations TPS/TVQ (une fois inscrit)", "Selon la période choisie à l’inscription : annuelle, trimestrielle ou mensuelle.", "taxes", "selon inscription", None),
    ("impot_solde", "Payer le solde d’impôt de l’année", "Pour un travailleur autonome : le solde est dû le 30 avril, même si la déclaration peut être produite jusqu’au 15 juin.", "impots", "annuel", (4, 30)),
    ("impot_declaration", "Produire les déclarations de revenus (fédéral et Québec)", "Travailleur autonome : 15 juin. Revenus d’entreprise : T2125 (fédéral) et TP-80 (Québec).", "impots", "annuel", (6, 15)),
    ("acomptes", "Acomptes provisionnels", "Obligatoires si l’impôt à payer dépasse 1 800 $ (Québec) cette année et une des deux précédentes. Dates : 15 mars, 15 juin, 15 septembre, 15 décembre.", "impots", "trimestriel", "acomptes"),
    ("registres", "Garder les pièces et registres 6 ans", "Factures des abonnements (Render, Apple, Stripe…), relevés Stripe et Apple, dépenses. Exigé par l’ARC et Revenu Québec.", "comptabilite", "continu", None),
    ("tenue_livres", "Tenue de livres du mois", "Revenus Stripe et Apple, dépenses de chaque service, taux de change pour les dépenses en $ US.", "comptabilite", "mensuel", "mensuel"),
    ("req", "Registraire des entreprises (NEQ)", "Si l’entreprise est immatriculée : déclaration de mise à jour annuelle.", "gouvernement", "annuel", None),
    ("loi25", "Loi 25 : protection des renseignements personnels", "Responsable désigné (fait : dans la politique), registre des incidents de confidentialité, évaluation des facteurs relatifs à la vie privée avant un nouveau fournisseur hors Québec.", "gouvernement", "continu", None),
    ("marque", "Protéger la marque SlabCoach", "Une demande d’enregistrement à l’OPIC protège le nom au Canada (aujourd’hui : ™, non enregistrée).", "gouvernement", "une fois", None),
    ("assurance", "Assurance responsabilité professionnelle", "Couvre une réclamation d’un utilisateur (ex. une valeur estimée contestée).", "finances", "annuel", None),
    ("compte_affaires", "Compte bancaire séparé pour l’entreprise", "Stripe et Apple versent sur ce compte ; toutes les dépenses en sortent : la comptabilité devient simple.", "finances", "une fois", None),
    ("apple_renouv", "Renouveler Apple Developer", "99 $ US par an : si l’adhésion expire, l’app disparaît de l’App Store.", "renouvellements", "annuel", "apple"),
    ("domaine_renouv", "Renouveler le nom de domaine", "Activer le renouvellement automatique chez le registraire.", "renouvellements", "annuel", "domaine"),
    ("ebay_conformite", "eBay : conformité de l’API", "Avis de suppression de compte (actif), respect des limites d’appels, revue annuelle des conditions du programme développeur.", "gouvernement", "annuel", None),
]
OBL_CATEGORIES = {"taxes": "Taxes de vente", "impots": "Impôts", "comptabilite": "Comptabilité", "gouvernement": "Lois et gouvernement",
                  "finances": "Finances", "renouvellements": "Renouvellements"}

# Idees de revenus en plus (le front les affiche ; le serveur dit seulement ce qui est deja branche)
OPPORTUNITES = [
    ("platine", "Version Platine (comps)", "Ta vue admin devient un forfait payant plus cher : valeurs tirées des ventes, prix calculés, deals avec mise max. Déjà prête : il suffit d'une licence commerciale des ventes (ou de l'accord écrit d'eBay), puis LR_PLATINE=1 dans Render.", "revenus"),
    ("epn", "Affiliation eBay (eBay Partner Network)", "Chaque achat fait par un lien du Radar peut rapporter une commission à SlabCoach, sans rien coûter à l’acheteur. Déjà branché dans l’app : il faut seulement l’identifiant de campagne. À dire clairement aux utilisateurs (lien affilié).", "affiliation"),
    ("parrainage", "Parrainage", "Un mois de Pro offert à celui qui invite et à celui qui s’inscrit. Le coût est faible et chaque collectionneur connaît d’autres collectionneurs.", "croissance"),
    ("boutiques", "Forfait Boutique", "Les fonctions boutique (comptoir, rachats, consignation, rapport de taxes) valent plus que 8,99 $ pour un commerce : un forfait à part, plus cher.", "revenus"),
    ("commandites", "Commandites claires", "Une boutique locale, un breaker ou un salon de cartes mis en vedette, toujours identifié « commandité ». Attention : la politique et le site disent « aucune publicité » ; une commandite demanderait de mettre ces textes à jour.", "revenus"),
    ("createurs", "Créateurs de contenu", "YouTubeurs et streamers de breaks : un code promo à eux (ex. 1 mois offert) et une commission sur les abonnements qu’ils amènent.", "croissance"),
    ("salons", "Salons et boutiques du Québec", "Une affiche avec code QR au comptoir des boutiques partenaires et aux salons de cartes ; essai prolongé pour ceux qui scannent.", "croissance"),
    ("annuel", "Abonnement annuel", "Un prix à l’année (ex. 2 mois gratuits) garde les abonnés plus longtemps et donne de l’argent d’avance.", "revenus"),
    ("donnees", "Rapports de marché (sans données personnelles)", "Des tendances agrégées (joueurs en hausse, produits qui baissent) vendues aux boutiques ou publiées comme vitrine. Jamais de données d’utilisateurs.", "revenus"),
]


# 16 nov 2026 (Mathieu : « la liste des choses a faire dans mon tableau d'admin CEO ; ca doit devenir mon outil de travail ») :
# ses taches a lui (titre, note, echeance, priorite 1-4, projet, etat), melees aux alertes dans « Aujourd'hui ». Le projet
# « Licences de donnees » est seme une fois : chaque demande a son courriel pret a copier (modele) et son contact.
PRIOS = (1, 2, 3, 4)                       # 1 urgent, 2 bientot, 3 a faire, 4 quand tu peux
ETATS = ("a_faire", "en_cours", "attente", "fait")
SEMIS = {
    "licences": [
        ("lic_hci", "Demander la licence commerciale à Hobby Card Index", "Commercial Data License : ventes réelles (hockey), affichage public dans une app payante, entraînement de modèles, Canada. Plan Enterprise 49,99 $/mois + licence à négocier.", 2, "hci", "https://www.hobbycardindex.com/developers"),
        ("lic_tca", "Demander la licence commerciale à The Card API", "Déjà branchée chez nous : passer en Enterprise avec droits d'affichage public, d'entraînement et Canada.", 2, "tca", "https://www.thecardapi.com/trading-card-api"),
        ("lic_ch", "Demander la licence commerciale à Card Hedge", "40 M ventes/semaine, toutes gradations, hockey. support@cardhedger.com", 2, "ch", "https://ai.cardhedger.com/api-services"),
        ("lic_hl", "Confirmer l'usage commercial avec Highlightly (stats LNH)", "La licence commerciale n'est pas affichée sur leur site : la confirmer par écrit pour l'app payante.", 3, "hl", "https://highlightly.net"),
        ("lic_ebay", "eBay : accès Marketplace Insights + accord écrit pour l'outil de prix", "Licence API eBay : §8.5.3 (outil de prix sur accord écrit), §9.5 (modéliser des prix), §9.10 (entraînement interdit). Ticket au support développeur.", 3, "ebay", "https://developer.ebay.com/support"),
        ("lic_cl", "Collectors / Card Ladder : demande de partenariat de données", "La donnée qu'eBay utilise dans son propre guide de prix. Long, mais la source la plus solide.", 3, "cl", "https://www.cardladder.com/about"),
        ("lic_avocat", "Faire valider la licence choisie par un avocat avant de signer", "Points à vérifier : affichage public, entraînement de modèles, Canada, résiliation, données gardées après la fin.", 3, None, None),
        ("lic_platine", "Après la signature : brancher le fournisseur et ouvrir Platine", "Claude branche la nouvelle source (1-2 jours), puis : prix du forfait Platine, produit Stripe/Apple, LR_PLATINE=1 dans Render.", 4, None, None),
    ],
}
# 18 nov 2026 (Mathieu : « revoir la liste des choses a faire pour etre sur qu'on est a jour ») : ce qui reste a faire de son
# cote apres les travaux des 17-18 nov
SEMIS["suivi"] = [
    ("sv_pousser", "Pousser les dernières versions (v84 à v95), puis « Valider maintenant »", "GitHub Desktop → Push. Ensuite : Entraîner SlabIQ → Valider maintenant (lettres, audit Pro, questions).", 1, None, None),
    ("sv_stripe_annuel", "Stripe : créer le prix annuel (7,19 $/mois, 12 mois)", "Puis STRIPE_PRIX_PRO_ANNUEL dans Render et le lien des conditions (frais d'annulation).", 2, None, "https://dashboard.stripe.com/products"),
    ("sv_soldcomps", "SoldComps : renouveler ou changer de plan", "Les crédits du blitz finissaient le 18 nov. Sans crédits : moins de comps récentes (règle des 45 jours).", 2, None, None),
    ("sv_aikido", "Aikido : marquer lightgbm « Ignore »", "Aucune version corrigée n'existe ; le reste est réglé.", 3, None, None),
    ("sv_recadrage", "Vérifier le recadrage photo sur une vraie carte (ex. Demidov holo)", "4 mm nets sur chaque côté : la carte ne doit plus être coupée.", 3, None, None),
    ("sv_defi", "Jouer le défi SlabIQ 2-3 fois au cell", "Page /slabiq : fluidité, lisibilité, bouton « Rejouer ».", 3, None, None),
    ("sv_baseball", "Vérifier que le blitz baseball se remplit", "Entraîner SlabIQ → bandeau du blitz : des ventes de baseball doivent apparaître.", 3, None, None),
]
# 19 nov 2026 (Mathieu : « aller chercher les encheres de Fanatics Collect aussi ») : leurs conditions interdisent l'extraction
# de leurs donnees ; on leur demande une entente. Un 2e semis (le 1er des licences est deja fait) range dans « Licences ».
SEMIS["licences_fc"] = [
    ("lic_fc", "Demander à Fanatics Collect une entente pour montrer leurs enchères", "Leurs conditions interdisent d'extraire leurs données : il faut leur accord écrit (API ou flux des lots Weekly et Premier, affichage dans l'app, affiliation). En attendant : un bouton « Fanatics Collect » ouvre leurs enchères de la semaine.", 2, "fc", "https://help.fanaticscollect.com/hc/en-us/articles/18437607549853-Contact-Us"),
]
# 21 nov 2026 (Mathieu : « les priorites et choses a faire devraient toujours etre dans la to-do de la page admin ») : la liste
# du lancement du 1er decembre (docs/PRIORITES_LANCEMENT.md), une tache par point. 7e element (facultatif) : l'echeance.
# REGLE : toute nouvelle priorite ou chose a faire va ICI (un nouveau semis), pas seulement dans un document.
SEMIS["lancement_1dec"] = [
    ("l1_pousser", "Pousser la version du 21 nov et attendre « live » sur Render", "GitHub Desktop → Commit → Push. Inclut : notes App Store sur le site, autos B+ dans SlabIQ, Vendre sur un écran.", 1, None, None, "2026-11-21"),
    ("l1_apple", "Soumettre l'app à Apple", "Build Codemagic (vérifier qu'il passe : il contient la fenêtre de note d'Apple), captures, fiche App Store, note au réviseur avec le code démo. Pas de « Bêta » visible.", 1, None, "https://appstoreconnect.apple.com", "2026-11-22"),
    ("l1_parcours", "Tester le parcours d'un nouveau compte au cell", "Inscription → Pour bien partir → relier eBay → 1re carte → Radar → Breaks → essai Pro. Noter tout ce qui accroche ; Claude corrige en direct.", 1, None, None, "2026-11-22"),
    ("l1_stripe_id", "Stripe : finir la vérification d'identité", "Sans elle, pas de paiements le 1er décembre. Le prix annuel est dans la tâche « Stripe : créer le prix annuel ».", 1, None, "https://dashboard.stripe.com", "2026-11-25"),
    ("l1_paiement", "Faire un vrai paiement test de bout en bout", "Essai 14 jours → Pro → annulation → remboursement. Après la vérification Stripe.", 1, None, None, "2026-11-27"),
    ("l2_cloudflare", "Cloudflare : 2FA, HSTS et DMARC", "2FA sur le compte ; HSTS dans Edge Certificates ; DMARC p=none. Ne pas activer Bot Fight Mode (bloque Stripe, Apple, eBay).", 2, None, "https://dash.cloudflare.com", "2026-11-28"),
    ("l2_aikido_scan", "Aikido : relancer le scan après le push", "Ignorer avec la raison : lightgbm, liste IP GitHub, CSP. Envoyer à Claude ce qui reste.", 2, None, None, "2026-11-24"),
    ("l2_courriels", "Courriels de licence (7, dont Fanatics) : choisir l'adresse d'envoi", "Claude prépare les brouillons dans Gmail ; tu dis « envoie » pour chacun.", 2, None, None, "2026-11-26"),
    ("l2_demo", "Après l'approbation d'Apple : retirer le code démo", "Conseil dans la section Sécurité.", 2, None, None, None),
    ("l2_c_2comptes", "Claude : test 2 comptes sur tous les écrans", "Personne ne doit voir les données d'un autre compte.", 2, None, None, "2026-11-26"),
    ("l2_c_fenetres", "Claude : Bilan vide et page joueur sans données", "Les 2 dernières fenêtres à passer « Apple ».", 3, None, None, "2026-11-27"),
    ("l2_c_nouv", "Claude : Nouveautés à jour la veille du lancement", "Règle : après chaque grosse mise à jour.", 2, None, None, "2026-11-30"),
    ("d_vitrine", "Décider : supprimer ui/vitrine.html ?", "Pas servie, dit encore « 9/10 ».", 3, None, None, None),
    ("d_cadence", "Décider : « réentraîné plusieurs fois par semaine » ?", "Le site dit « chaque semaine » ; c'est aux 3 jours.", 3, None, None, None),
    ("d_noncartes", "Décider : refuser les non-cartes aussi à l'ajout manuel ?", "Aujourd'hui, seul l'import automatique les écarte.", 3, None, None, None),
    ("d_baseball", "Décider : baseball le 1er décembre ou après ?", "Budget SoldComps / TheCardAPI.", 3, None, None, None),
    ("d_ygr", "Décider : YG Renewed à D ou à B ?", "Le marché la place à B. B : accord 80,5 % au lieu de 80,3 %, le reste ne bouge pas.", 3, None, None, None),
    ("d_asc", "Décider : clé App Store Connect pour les téléchargements ?", "Apple ne publie pas ce chiffre. Clé API (rôle « Sales ») dans Render ; en attendant, le site montre « X+ collectionneurs ».", 4, None, None, None),
    ("ap_baseball", "Après le lancement : la version baseball", "La même app que le hockey, page par page, avec nos données de baseball.", 4, None, None, None),
]
# 21 nov 2026 (Mathieu : « un pare-feu pour empecher un hacker de ne pas payer ou d'aller chercher mon data ») : le pare-feu
# Cloudflare devant le site, et Render qui refuse tout ce qui ne passe pas par lui (server.py, LR_ORIGINE_*)
SEMIS["securite_21nov"] = [
    ("s_cf_proxy", "Cloudflare : www.slabcoach.com et slabcoach.com en orange (proxied)", "DNS → les 2 lignes doivent avoir le nuage orange. Gris = le pare-feu ne voit rien passer.", 1, None, "https://dash.cloudflare.com", "2026-11-24"),
    ("s_cf_waf", "Cloudflare : pare-feu (règles gérées) + limite de débit", "Security → WAF → Managed rules : activer le Free Managed Ruleset. Rate limiting rules (1 règle gratuite) : chemin commence par /auth/ ou /connexion, 20 requêtes / 10 s par IP → Block. Ne pas activer Bot Fight Mode (bloque Stripe, Apple, eBay).", 1, None, "https://dash.cloudflare.com", "2026-11-24"),
    ("s_origine", "Verrouiller Render derrière Cloudflare (3 étapes, dans l'ordre)", "1) Cloudflare → Rules → Transform Rules → Modify Request Header : ajouter X-SC-Origine = un long secret (gestionnaire de mots de passe, 32+ caractères), pour tout le trafic. 2) Render → LR_ORIGINE_JETON = le même secret ; ouvrir https://www.slabcoach.com/sante/cloudflare → doit dire « oui ». 3) Render → LR_ORIGINE_BLOQUER = 1. Si le site tombe : enlever LR_ORIGINE_BLOQUER. Ne jamais écrire le secret dans le chat.", 1, None, None, "2026-11-25"),
]
SEMIS["matin_21nov"] = [
    ("m_bfm", "Cloudflare : archiver l'alerte « Bot Fight Mode » (ne pas l'activer)", "Il peut bloquer les avis automatiques de Stripe, d'Apple et d'eBay. Bouton « Archive insight ».", 2, None, "https://dash.cloudflare.com", "2026-11-24"),
    ("m_mot", "Valider ton mot de fondateur sur l'accueil du site", "« Comme un conseiller financier. Mais pour tes cartes. » + la petite note « pas des conseils financiers ». Dis à Claude si tu veux changer un mot.", 3, None, "https://www.slabcoach.com/#mot", None),
    ("m_poe", "Vérifier une Program of Excellence dans le Radar après le push", "Ex. la Celebrini « Young Guns Canvas POE » : elle doit se comparer aux POE (60 à 100 $), plus aux Young Guns Canvas.", 2, None, None, "2026-11-22"),
]
# 21 nov 2026 (Mathieu : « il me reste quoi a faire pour rendre mon site, les donnees des utilisateurs et mes donnees
# inviolables ? ») : ce qui reste, par ordre de risque reel. Le plus grand risque n'est pas le code : c'est un de TES comptes vole.
SEMIS["securite_reste"] = [
    ("sr_2fa", "Activer la 2FA sur TOUS les comptes qui tiennent les clés", "Le risque no 1 : un compte volé donne tout. Avec une app d'authentification (pas le SMS) : GitHub, Render, Cloudflare, Stripe, Apple (développeur), eBay (développeur et vendeur), Google (ton Gmail), le registraire du domaine, Codemagic, Anthropic. Garde les codes de secours dans ton gestionnaire de mots de passe.", 1, None, None, "2026-11-23"),
    ("sr_github", "GitHub : dépôt privé, analyse des secrets, branche main protégée", "Settings → General : le dépôt LockerRoom- doit être Private. Settings → Code security : activer Secret scanning et Push protection. Vérifier qui a accès (Collaborators).", 1, None, "https://github.com/mathbou44/LockerRoom-/settings", "2026-11-23"),
    ("sr_restaure", "Sauvegarde : vérifier qu'elle part chaque nuit, et tester UNE restauration", "Admin → Sécurité : la sauvegarde R2 doit être « active » avec une date d'hier. Puis télécharger un .zip et vérifier qu'il s'ouvre (une sauvegarde jamais testée n'en est pas une).", 2, None, None, "2026-11-27"),
    ("sr_admin", "Admin : confirmer la 2e vérification (iPhone relié + code de secours)", "La console admin demande un code envoyé sur ton iPhone. Vérifie que ton iPhone est relié et que le code de secours (LOCKERROOM_ADMIN_CODE) est dans Render et dans ton gestionnaire de mots de passe.", 2, None, None, "2026-11-25"),
    ("sr_loi25", "Loi 25 : ouvrir un registre des incidents de confidentialité (même vide)", "Tu es déjà nommé responsable dans la Politique de confidentialité. Il reste le registre (un simple document daté). En cas d'incident sérieux : aviser la CAI et les personnes touchées. À valider avec un avocat.", 3, None, "https://www.cai.gouv.qc.ca", "2026-11-28"),
    ("sr_plan", "Plan d'incident d'une page : quoi faire si un compte ou une clé est volé", "Claude l'écrit : dans l'ordre, changer les clés dans Render, révoquer les sessions, vérifier Stripe, restaurer la sauvegarde, aviser. Tu le relis et tu le gardes hors de l'app.", 3, None, None, "2026-11-28"),
    ("sr_alertes", "Alertes : Render (déploiement raté, service tombé) et Stripe (Radar) vers ton courriel", "Render → Settings → Notifications. Stripe → Radar : règles par défaut activées. Un moniteur gratuit (ex. UptimeRobot) sur /sante.", 3, None, None, "2026-11-28"),
    ("sr_c_deps", "Claude : audit des dépendances et test 2 comptes avant le 1er décembre", "pip-audit sur requirements.txt + le test « personne ne voit les données d'un autre » sur tous les écrans, sur la version finale.", 2, None, None, "2026-11-28"),
]
# 21 nov 2026 (Mathieu : « repasse tous les codes pour maximiser la reponse et la rapidite du serveur ») : la suite de la revue
SEMIS["vitesse_21nov"] = [
    ("v_piles", "Après le push : demander à Claude « regarde les piles lentes »", "Le serveur note maintenant OÙ il perd son temps (lignes « Pile lente » du journal Render). 30 minutes après le push, Claude les lit et corrige les vrais points lents, avec tes vraies données.", 1, None, None, "2026-11-22"),
    ("v_push", "À partir du 1er décembre : pousser tôt le matin ou tard le soir", "Chaque mise à jour redémarre le serveur : 3 à 5 minutes plus lentes pour tout le monde. Jamais en pleine soirée.", 2, None, None, "2026-12-01"),
    ("v_c_radar", "Claude : accélérer l'ouverture du Radar (3,5 s à chaque fois)", "La seule lenteur en régime normal dans le journal : deals_liste 3,4 à 3,9 s, annonce_detail 2,3 à 3 s.", 2, None, None, "2026-11-25"),
]
SEMIS["consig_21nov"] = [
    ("cg_test", "Tester la consignation dans l'app iPhone : Excel, PDF et retrait d'eBay", "Inventaire → Consigner → choisir 1 ou 2 cartes en vente sur eBay. 1) La question « Retirer d'eBay ? » apparaît ; 2) Export (Excel) ouvre le fichier dans Safari (Partager pour l'enregistrer) ; 3) Imprimer / PDF ouvre la liste (Partager → Imprimer). Claude n'a pas pu l'essayer dans la vraie app : dis-lui ce qui accroche.", 1, None, None, "2026-11-22"),
]
SEMIS["soir_21nov"] = [
    ("d_series", "Décision : la chance de séries (trophée + %) est maintenant visible par tous dans le Radar", "Avant : admin et Platine seulement. Maintenant : tous les forfaits voient le % (il vient du classement public de la LNH). Le « +x % à la revente », tiré de nos ventes, reste admin et Platine (licence eBay). Si tu préfères garder le % pour le Pro seulement, dis-le à Claude.", 2, None, None, "2026-11-24"),
    ("d_forfaits", "Décision : valider le nouveau Gratuit (15 cartes Radar, 20 recherches/sem., 10 annonces/mois) et dire si la gradation passe Pro", "Appliqué le 21 nov, à ta demande : Gratuit = 15 cartes dans le Radar dont ses 3 meilleures (6 avant), 20 recherches par semaine dans le Radar (0 avant), 10 annonces par mois (5 avant). Inchangé : 5 valeurs/jour, 3 offres/jour, 1 produit de breaks, repère prix sur 3 cartes ; Pro = illimité à 7,99 $. Site, conditions et fenêtre « Passer Pro » mis à jour. À décider : la gradation (« est-ce rentable de grader ») en Pro seulement ? Elle dépend des ventes : aujourd'hui admin et Platine seulement (licence eBay). Et : 20 recherches/sem., c'était bien pour le Gratuit ?", 2, None, None, "2026-11-24"),
    ("c_piles", "Claude : relire les « Pile » du journal après ton prochain usage, puis corriger les vrais points lents", "Trouvé le 21 nov : sur Render, gunicorn précharge l'app dans le processus maître ; le worker qui répond aux clients repartait à froid après chaque mise à jour (inventaire 98 s) et le gardien des piles regardait le mauvais processus. Corrigé : le worker se réchauffe lui-même et le gardien y roule. Reste à lire où vont les 3,3 s de Deals (demandé aux 45 s), les 13 s de « Achetées » et les 12 s du statut baseball.", 2, None, None, "2026-11-23"),
    ("c_hagens", "Claude : comprendre pourquoi une seule note d'expert (Hagens B+) fait bouger tout le test SlabIQ", "Testé le 21 nov : Hagens en B+ dans la liste d'experts donnait Radar Pro 71 % → 67,6 % et A/E 10,4× → 9,3× : pas gardé (règle : jamais pire). En attendant, un joueur inconnu du modèle n'a plus de lettre dans Breaks (au lieu d'un « C » trompeur). À creuser avant de noter les espoirs à la main.", 3, None, None, None),
]
# 21 nov 2026 (soir) : Tendances « à acheter / à vendre » : ce qui est mesure, et ce qui reste a decider
SEMIS["tendances_21nov"] = [
    ("d_tendances", "Décision : Tendances « À acheter / À vendre » : regarder la page et « La preuve », dire si le ton te va", "Fait le 21 nov : deux listes en tête de Tendances. À acheter = joueur établi (120 matchs LNH et plus), coté A ou B, pas en creux sur la glace, marché sous sa normale de 12 mois. À vendre = marché au-dessus de sa normale ET à son plus haut. Chaque joueur montre l'écart, « au plus bas en X mois » et le taux mesuré de son signal. Mesuré sur le passé (signaux de mars à septembre 2026, résultat 2 mois plus tard) : à acheter 48 à 58 % ont remonté (hasard 35 %) ; à vendre 65 à 94 % ont rebaissé (hasard 46 %). Le 90 % et plus existe seulement pour les plus gros sommets des joueurs établis. Les recrues en creux ne remontent pas mieux que le hasard : jamais dans « À acheter ». Refait chaque jour avec les nouvelles ventes.", 2, None, None, None),
    ("d_hobby_public", "Décision : montrer la courbe du hobby (indice, sans prix) à tous dans Tendances ?", "Notre courbe existe déjà depuis le 5 nov : l'indice SlabCoach (ventes répétées, base 1 000, par semaine, variations 4 sem. / 3 mois / 1 an), pour le hobby, par sport et par joueur. Aujourd'hui seuls l'admin et Platine la voient (ancienne page Marché → « Indice du hobby »). C'est un indice en %, pas un prix : on pourrait l'ajouter à la page Tendances pour tous. Dis oui ou non à Claude. La courbe s'allonge chaque semaine avec les ventes qui s'accumulent.", 3, None, None, None),
    ("c_tendances_suivi", "Claude : suivre en vrai les signaux « à acheter / à vendre » (banque de raisons) et resserrer les barèmes", "Chaque signal est noté le jour même avec l'état du joueur sur la glace et ses nouvelles (fichier marche_signaux). Dans 2 mois on saura lesquels ont vraiment remonté ou rebaissé, et quelles raisons annoncent une baisse. Limite d'aujourd'hui : peu de ventes avant août 2026, donc certains joueurs ont un historique court (Caufield : 7 mois chez nous, −7 % seulement vs sa normale). À revoir quand l'historique dépasse un an.", 3, None, None, None),
]
SEMIS["historique_21nov"] = [
    ("d_historique", "Décision : acheter 2 à 3 ans d'historique de ventes pour les joueurs suivis (le vrai levier du signal d'achat)", "Recherche du 21 nov (surapprentissage des backtests, Bayes empirique, renversement à long terme, saisons du hobby) : ce qui limite le signal « À acheter », ce n'est pas le réglage, c'est le nombre de paris indépendants : 15 seulement, parce qu'on a très peu de ventes avant août 2026. J'ai testé le creux relatif au hobby, le niveau du hobby, le sommet, la vitesse de la chute : rien de stable avec si peu de cas (les résultats s'inversent d'un délai à l'autre). Avec 2-3 ans de ventes des ~300 joueurs suivis, on aurait des centaines de paris, les saisons (acheter l'été, vendre en saison) et les longs creux comme Caufield. TheCardAPI gratuit = 5 000 ventes par jour, déjà prises par la moisson du jour. Options : un forfait payant TheCardAPI ou SoldComps pour un rattrapage unique. Dis à Claude si tu veux qu'il chiffre le coût.", 2, None, None, None),
]
SEMIS["achat_21nov"] = [
    ("d_achat_preuve", "Décision : « À acheter » n'est pas prouvé : caché du public (toi seul le vois, « à l'essai »). Lancer sans, ou attendre ?", "Test du 21 nov au soir, sur la MÊME carte exacte (ce qu'on achète vraiment), joueurs établis, un pari par carte et par creux, revente 2 à 4 mois plus tard, 15 % de frais : un creux de −30 % et plus gagne 45 à 50 % du temps (n'importe quelle carte : 25 %), mais le gain net médian est d'environ 0 % : on rentre dans son argent, sans plus. Quand le creux est bien mesuré (5 ventes et plus), ce n'est pas mieux que le hasard. Les 65-80 % mesurés avant venaient du marché du JOUEUR, qui mélange des cartes différentes : ce n'était pas un vrai avantage. « À vendre », lui, tient sur la même carte exacte : à +30 % et plus au-dessus de sa normale, 58 à 62 % rebaissent en 3-4 mois (hasard 42 %), mouvement médian −9 à −12 %, sur 115 à 208 paris. Fait : « À acheter » retiré du public, du Radar et des fiches ; tu le vois encore, marqué « à l'essai ». Le reste de l'app (SlabIQ testé sur des ventes jamais vues, Radar, inventaire, breaks) ne dépend pas de ce signal. À toi de dire : lancer le 1er déc. sans « À acheter », ou attendre.", 1, None, None, None),
]
SEMIS["bulletin_22nov"] = [
    ("d_bulletin", "Décision : le bulletin SlabIQ (le même test refait à 5 dates) est sur la page SlabIQ : le garder, et le refaire aux 2 semaines ?", "Fait dans la nuit du 21 au 22 nov. Le test du site a été rejoué comme s'il avait été lancé le 24 sept., le 8 oct., le 22 oct. et le 5 nov., avec seulement les ventes connues chaque jour-là (même méthode, rien d'ajusté). Achats du Radar Pro qui se revendent sans perdre leur valeur : 70 %, 67 %, 60 %, 64 %, 71 % (210 à 855 achats par date) ; au hasard : 6 à 12 %. C'est la preuve mesurable et répétable : une carte du Radar Pro se revend, et près de son prix. Ce que ça ne dit PAS : que le collectionneur fait de l'argent. Seulement 10 à 20 % des achats du Radar Pro sont rentables une fois les frais eBay payés (au hasard : 2 à 3,5 %) ; la revente est mesurée sur 2 à 3 semaines. À dire tel quel dans le marketing : « tu achètes sans te faire avoir », pas « tu fais de l'argent ». Pour le refaire : python3 outils/bulletin_iq.py ventes_hockey.tsv.gz --ecrire (environ 40 minutes).", 2, None, None, None),
]
SEMIS["megatest_22nov"] = [
    ("c_megatest", "Claude : le méga test sur 3 ans avec CompSniper : prouver (ou non) que l'acheteur fait de l'argent", "Bâti le 22 nov (mega_test.py, sur le serveur). Il part seul après le push : 1) une sonde de 5 crédits (les 5 cartes les plus vendues, leurs ventes d'il y a 2 à 3 ans) : si CompSniper n'a rien de plus vieux que 2 ans, il s'arrête (« Essai raté ») sans dépenser le forfait ; 2) la collecte : chaque carte exacte de nos archives (30 $ et plus, 3 ventes et plus en un an, les plus vendues d'abord, jusqu'à 3 000 cartes), 50 ventes par page, jusqu'à 3 ans, sans repayer ce qu'on a déjà ; au plus 8 000 crédits ; jamais plus que LR_HISTORIQUE_MOIS moins 1 500 gardés pour l'app ; reprend seul après un redémarrage et au début du mois suivant. Suivi : Admin → SlabIQ et données → « Méga test 3 ans ». 3) Quand c'est fini : Claude télécharge « Toutes les ventes (hockey) » et lance outils/mega_test.py : le test du site rejoué tous les 3 mois sur 3 ans, Radar Pro contre hasard, revente de la même carte à 3, 6 et 12 mois, frais eBay compris. « Prouvé » seulement si, à chaque date, le gain net médian ET le rendement du panier sont positifs ET qu'il y a plus de gagnants qu'au hasard. Rien de public avant ton accord.", 1, None, None, None),
    ("m_megatest_budget", "Vérifier LR_HISTORIQUE_MOIS dans Render (budget CompSniper du mois) avant le push du méga test", "Par défaut 95 (le forfait gratuit) : avec 95, le méga test ne peut pas avancer (il garde 1 500 crédits pour l'app). Avec le forfait 10 000 : mets environ 9 500. Claude n'y touche pas. La fenêtre « Méga test 3 ans » affiche un avertissement si le budget est trop petit.", 1, None, "https://dashboard.render.com", "2026-11-23"),
]
# 22 nov 2026 (Mathieu : « un dernier tour complet avant le lancement ») : le rapport « Tour complet » (Claude Docs), une tache par point
SEMIS["tour_22nov"] = [
    ("t_r2", "Activer la sauvegarde de nuit (Cloudflare R2)", "La tuile Backup est à « off » : un disque Render perdu = tous les comptes perdus. Créer le bucket R2, puis ses 3 réglages R2 (identifiant, clé, nom du bucket) dans Render.", 1, None, "https://dash.cloudflare.com", "2026-11-24"),
    ("t_cadence", "Décider : « chaque semaine » ou « plusieurs fois par semaine » sur le site", "SlabIQ est réentraîné aux 3 jours ; le site dit « chaque semaine » (5 endroits). Claude aligne le site et l'app sur ta réponse.", 2, None, None, "2026-11-24"),
    ("t_sim", "Décider : la simulation d'un an (page SlabIQ) est avant frais", "Elle montre +9,7 % avec SlabIQ contre −4,5 % au hasard, avant frais de revente. Le méga test dit que l'acheteur perd après frais. Garder en le disant clairement, ou la retirer.", 2, None, None, "2026-11-25"),
    ("t_highlightly", "Highlightly : 94 % du quota", "Monter le forfait ou espacer les appels avant le lancement.", 2, None, "https://highlightly.net", "2026-11-26"),
    ("c_tour_mesure", "Claude : ce soir, méga test + « À vendre » sur la carte exacte + tests du site et bulletin refaits", "Avec l'export de 19 h 45. Chiffres publiés refaits partout (tests/test_chiffres_partout.py bloque toute discordance).", 1, None, None, "2026-11-22"),
    ("c_tour_baseball", "Claude : plan baseball (ventes par carte exacte, barème du baseball, test)", "Test du 22 nov : les lettres sont à l'envers au baseball (rho −0,44), le Radar Pro ne bat pas le hasard. Ouvrir au printemps 2027 si le test passe.", 3, None, None, None),
]
SEMIS["legal_22nov"] = [
    ("l_growth", "eBay : remplir l'Application Growth Check", "Demander par écrit le droit de montrer des signaux de marché (écarts en %, jamais un prix) tirés de ventes passées, et l'accès aux ventes (Marketplace Insights). Claude prépare le texte ; tu l'envoies.", 1, None, "https://developer.ebay.com/grow/application-growth-check", "2026-11-28"),
    ("l_avocat", "Une heure avec un avocat en technologie avant de vendre le Pro", "Questions : ventes eBay obtenues d'un tiers (CompSniper) dans un abonnement payant ; licence API eBay §9.5 ; les pastilles « Vends » et « Marché bas ».", 1, None, None, "2026-11-30"),
    ("l_offre", "Décider : effacer l'historique « offre du jour » de la banque YG", "Des chiffres de l'API eBay (annonces actives, prix médian demandé) gardés plus de 24 h, contre la licence §8.1.3. La collecte est coupée ; aucun modèle ne s'en sert. Claude efface sur ton « oui ».", 2, None, None, "2026-11-25"),
    ("l_fanatics", "Envoyer à Fanatics Collect la demande de licence des ventes", "Courriel prêt (Claude, 22 nov). Leurs conditions interdisent d'extraire leurs données : seulement avec leur accord écrit. Rien n'est branché avant.", 1, "fc", "https://help.fanaticscollect.com/hc/en-us/articles/18437607549853-Contact-Us", "2026-11-25"),
    ("l_goldin", "Envoyer à Goldin la demande de licence des ventes", "Courriel prêt (Claude, 22 nov). Goldin appartient à eBay depuis 2024 : une entente avec eux couvre aussi la question eBay. Aucun scraping avant l'accord.", 1, None, "https://goldin.co", "2026-11-25"),
    ("l_cardladder", "Option : Card Ladder (une licence pour eBay, Goldin et Fanatics)", "Card Ladder (Collectors, PSA) a déjà des ententes avec eBay et Fanatics : une seule licence pourrait tout couvrir. Courriel prêt.", 2, None, "https://www.cardladder.com", "2026-11-28"),
]
SEMIS["recherche_22nov"] = [
    ("r_verdict", "Méga test du 22 nov au soir : pas prouvé (à lire)", "1,15 M de ventes, 6 dates : le Radar Pro choisit 2 à 3 fois mieux que le hasard, mais l'acheteur perd 11 à 28 % après frais à 3, 6 et 12 mois. « À vendre » tient sur la carte exacte : 59 à 73 % contre 40 à 45 %. Détail : docs/RECHERCHE_MODELE_22NOV.md.", 1, None, None, "2026-11-23"),
    ("r_promesse", "Décider : la promesse devient « le bon moment » (SlabIQ Timing), pas « achète pour revendre »", "La recherche : acheter le creux va dans le mauvais sens ; un joueur en feu continue de monter ; une recrue de l'année perd beaucoup ses 12 premiers mois. Claude bâtit et teste le score Timing si tu dis oui.", 1, None, None, "2026-11-25"),
    ("r_donnees", "Télécharger les données du test SlabIQ (matchs et Wikipedia à jour)", "Admin → Mesures → Test SlabIQ → « Télécharger les données du test ». Celles du 12 nov ont servi à la recherche ; des fraîches doublent les cas.", 2, None, None, "2026-11-24"),
    ("r_escalier", "Vérifier : A+ se revend moins que A, et B+ plus que A-, sur le nouvel export", "Reventes du 29 oct au 22 nov : A+ 14 %, A 25 %, A- 14 %, B+ 21 %. Le site dit maintenant 7 fois (avant : 9). Claude regarde pourquoi avant le lancement.", 1, None, None, "2026-11-25"),
]
SEMIS["signal_22nov"] = [
    ("s_direct", "Décider : suivre le signal par joueur en direct, en admin seulement", "Le signal v1 (Achète / Vends / Attends) vient des matchs de la LNH, pas des prix. Rejoué : Achète +6,2 % et 6,1 sur 10 ; signal fort +15,8 % et 7,6 sur 10 (72 cas). Claude le branche en admin, il se note seul chaque semaine, et on le montre aux clients quand il tient en direct. Détail : docs/RECHERCHE_MODELE_22NOV.md.", 1, None, None, "2026-11-25"),
    ("s_vendre", "Décider : la pastille « Vends » et la liste « À vendre » avant le lancement", "Avec le prix réel des 14 jours suivants, « carte à +20 % de sa normale » retombe à 52 % (illusion : la hausse était une vente chanceuse). La preuve affichée (« N fois sur 10 ») est à refaire ou la pastille à retirer. Claude refait la mesure sur la liste de l'app.", 1, None, None, "2026-11-25"),
]
SEMIS["radar_23nov"] = [
    ("ra_volume", "Regarder : le Radar Pro a-t-il encore assez de cartes ?", "Depuis le 23 nov, le Radar Pro demande 8 ventes en 60 jours et jamais au-dessus du prix courant. Au test : 77 % des achats gardent leur valeur (avant 63 %) et 90 % se revendent (avant 81 %), mais 104 cartes différentes au lieu de 225. Ouvre le Radar Pro quelques fois cette semaine. S'il est trop vide, dis-le à Claude : on revient à « 8 ventes » seul (67 %).", 1, None, None, "2026-11-27"),
]
# 23 nov 2026 au soir (Mathieu : « j'ai rien demande a apple encore », a 8 jours du lancement) : l'envoi a Apple passe en
# premier, decoupe en gestes d'un jour ; l'ancienne tache « Soumettre l'app a Apple » (due le 22) est remplacee (CLOS).
SEMIS["apple_23nov"] = [
    ("ap_accord", "Apple, mardi : accord « Applications payantes », banque et taxes", "App Store Connect → Entreprise (Accords, taxes et transactions bancaires). Sans un accord « Actif », l'abonnement Pro ne peut ni se tester ni se vendre. C'est ce qu'Apple met le plus de temps à valider : en premier.", 1, None, "https://appstoreconnect.apple.com", "2026-11-24"),
    ("ap_build", "Apple, mardi : créer l'abonnement Pro mensuel, puis lancer le build", "Abonnement com.slabcoach.app.pro.mensuel (étapes dans mobile/APP_STORE.md). Puis Codemagic → Start new build → ios-app-store : la version arrive dans TestFlight en 30 minutes environ.", 1, None, "https://codemagic.io/apps", "2026-11-24"),
    ("ap_soumettre", "Apple, mercredi : tester dans TestFlight, 6 captures, coller la fiche, soumettre", "Sur ton iPhone : « S'abonner » puis « Restaurer mes achats ». Captures en vue Pro (jamais Admin). La fiche du 23 nov est dans mobile/APP_STORE.md (l'ancienne promettait de vrais prix : ne plus l'utiliser). Publication manuelle. Le long congé américain commence jeudi : chaque jour compte.", 1, None, "https://appstoreconnect.apple.com", "2026-11-25"),
    ("ap_planb", "Décider : si Apple n'a pas approuvé le 1er décembre, on lance quand même sur le web ?", "Claude recommande oui : slabcoach.com marche dans Safari sur iPhone, et l'app suit dès l'approbation. Un premier envoi avec abonnement est souvent refusé une fois.", 1, None, None, "2026-11-29"),
]
# 23 nov 2026 (Mathieu : « planifier a quoi peut ressembler mes premiers 5-6 mois et trouver des zones ou je dois me preparer ») :
# un preparatif par zone, avec une date ; le plan complet est sur le Whiteboard « SlabCoach : les 6 premiers mois »
SEMIS["plan_6mois_23nov"] = [
    ("p6_charge", "Claude : test de charge avant le 1er décembre", "Le serveur roule sur un seul processus. Simuler beaucoup de monde en même temps sur l'accueil, le Radar et les Tendances, et dire ce qu'il tient. À refaire début février, avant Series 2.", 1, None, None, "2026-11-28"),
    ("p6_support", "Claude : dix réponses types pour le support", "Annuler, rembourser, relier eBay, carte mal reconnue, lettre SlabIQ contestée, compte supprimé. Tu réponds en une minute au cell.", 2, None, None, "2026-11-30"),
    ("p6_budget", "Fixer ton budget de données par mois", "Dis un chiffre à Claude. Il ajoute une alerte à 70 % et le coût par utilisateur actif dans Mesures. Sans plafond, une grosse semaine peut vider les crédits et figer les cotes.", 2, None, None, "2026-12-04"),
    ("p6_pc", "Décider : comment livrer quand ton PC est fermé", "Le 23 nov, sept livraisons ont attendu ton PC. À regarder ensemble : garder GitHub Desktop, ou une autre façon que tu approuves du cell.", 2, None, None, "2026-12-11"),
    ("p6_createurs", "Approcher trois créateurs ou boutiques de cartes", "Un lancement sans relais reste silencieux. Claude prépare les messages ; tu envoies.", 3, None, None, "2026-12-18"),
    ("p6_janvier", "Lire les chiffres des premiers essais de 14 jours", "Combien passent au Pro, restent en Gratuit ou partent. On ajuste le prix et ce qui est verrouillé sur ces faits, pas avant.", 2, None, None, "2027-01-18"),
    ("p6_fevrier", "Être prêt pour la plus grosse semaine du hockey", "Series 2 est prévue le 24 février (peut changer) et la date limite des échanges est le 1er mars. Avant le 15 : checklist chargée, test de charge refait, budget de données monté pour deux semaines.", 2, None, None, "2027-02-15"),
    ("p6_mai", "Décider : baseball, licences de données, Platine", "Pas de deuxième sport avant d'avoir lu une saison complète de hockey.", 4, None, None, "2027-05-03"),
]
# 23 nov 2026 au soir (Mathieu, lot de 4 cartes : « c'est quand meme long ce processus ») : on corrige ce qui est mesure
SEMIS["lot_23nov"] = [
    ("lv_temps", "Faire un lot de 4 cartes après le push, puis le dire à Claude", "Depuis le 23 nov, chaque carte d'un lot écrit ses temps dans le journal (lecture, titre et prix, garde). Ton lot de 19 h 28 : 1 min 50 s pour 4 cartes, la 1re en 20 s, les autres en 35 à 60 s. Claude lit le journal et corrige l'étape lente.", 2, None, None, "2026-11-25"),
]
# 23 nov 2026 au soir (Mathieu : « 86 taches c'est bcp trop, fais-en toi-meme et regarde si toutes a jour ou importantes ») : le
# menage. Ce qui est fait, decide ou depasse se ferme avec sa raison (CLOS["clos_menage_23nov"]) ; les petites taches d'un meme
# sujet deviennent UNE tache avec sa liste dans la note. 87 ouvertes -> 25 (18 a lui, 7 a Claude). Regle pour la suite :
# une nouvelle tache seulement si elle ne tient dans aucune de celles-ci.
SEMIS["menage_23nov"] = [
    ("g_stripe", "Stripe : vérification d'identité, prix annuel, puis un vrai paiement test", "Dans l'ordre : 1) finir la vérification d'identité (sans elle, pas de paiements le 1er décembre) ; 2) le prix mensuel passe à 8,99 $ (STRIPE_PRIX_PRO) et le prix annuel à 7,19 $/mois, 12 mois (STRIPE_PRIX_PRO_ANNUEL), dans Stripe puis dans Render ; 3) un vrai paiement de bout en bout : essai 14 jours → Pro → annulation → remboursement.", 1, None, "https://dashboard.stripe.com", "2026-11-27"),
    ("g_cell", "Au cell, 20 minutes : 7 vérifications", "1) Parcours d'un nouveau compte : inscription → relier eBay → 1re carte → Radar → Breaks → essai Pro. 2) Un lot de 4 cartes, puis dis-le à Claude (il lit les temps au journal). 3) Le Radar Pro a-t-il assez de cartes ? 4) Consignation dans l'app iPhone : Excel, PDF, retrait d'eBay. 5) Le recadrage photo sur une vraie carte. 6) Le défi SlabIQ, 2 ou 3 fois. 7) Une Program of Excellence dans le Radar. Note ce qui accroche ; Claude corrige.", 1, None, None, "2026-11-26"),
    ("g_cloudflare", "Cloudflare et Render : 5 réglages de sécurité", "1) www.slabcoach.com et slabcoach.com en orange (proxied). 2) Pare-feu : règles gérées + limite de débit. 3) Verrouiller Render derrière Cloudflare (3 étapes, dans l'ordre : Admin → Sécurité). 4) 2FA sur le compte, HSTS (Edge Certificates), DMARC p=none. 5) Archiver l'alerte « Bot Fight Mode » sans l'activer (elle bloque Stripe, Apple, eBay). Coche ce qui est déjà fait.", 1, None, "https://dash.cloudflare.com", "2026-11-25"),
    ("g_comptes", "Sécurité des comptes : 2FA partout, GitHub privé, 2e vérification admin", "1) 2FA sur TOUS les comptes qui tiennent les clés (Render, GitHub, Apple, Stripe, eBay, Cloudflare, courriel). 2) GitHub : dépôt privé, analyse des secrets, branche main protégée. 3) Admin : confirmer la 2e vérification (iPhone relié + code de secours).", 1, None, None, "2026-11-25"),
    ("g_sauvegarde", "Sauvegarde de nuit (Cloudflare R2) : l'activer, puis tester UNE restauration", "Admin → Sécurité : la sauvegarde R2 doit être « active » avec une date d'hier. Puis télécharger un .zip et vérifier qu'il s'ouvre : une sauvegarde jamais testée n'en est pas une.", 1, None, None, "2026-11-26"),
    ("g_papiers", "Avant le 1er décembre : registre Loi 25, plan d'incident, alertes", "1) Loi 25 : un registre des incidents de confidentialité, même vide. 2) Un plan d'une page : quoi faire si un compte ou une clé est volé. 3) Alertes vers ton courriel : Render (déploiement raté, service tombé), Stripe (Radar), un moniteur gratuit sur /sante. Claude peut écrire le registre et le plan : dis-le.", 3, None, None, "2026-11-28"),
    ("g_decisions", "Répondre aux petites décisions (Claude te les pose 4 à la fois)", "En attente de ton oui ou non : la chance de séries visible par tous ; le nouveau Gratuit (15 cartes Radar, 20 recherches/sem., 10 annonces/mois) ; effacer l'historique « offre du jour » de la banque YG ; ton mot de fondateur sur le site ; le tableau des 5 dates de la page SlabIQ ; lancer sur le web le 1er décembre si Apple n'a pas approuvé ; comment livrer quand ton PC est fermé ; baseball : quand ; YG Renewed à D ou à B ; refuser les non-cartes à l'ajout manuel ; supprimer ui/vitrine.html ; la courbe du hobby pour tous ; la clé App Store Connect pour les téléchargements.", 2, None, None, "2026-11-28"),
    ("g_plan6", "Plan des 6 mois : prochain jalon, lire les chiffres des premiers essais", "Le plan est sur le Whiteboard « SlabCoach : les 6 premiers mois ». 18 janvier : combien passent au Pro, restent en Gratuit ou partent. Avant le 15 février : prêt pour Series 2 (prévue le 24, peut changer) et la date limite des échanges (1er mars). Mai : décider baseball, licences, Platine. D'ici Noël : approcher trois créateurs ou boutiques.", 3, None, None, "2027-01-18"),
    ("g_c_vitesse", "Claude : vitesse (lots, Radar, minutes lentes après un push) et test de charge", "Fait le 23 nov : la mise en vente ne lit plus tout l'inventaire, 3 cartes à la fois dans un lot, les temps de chaque carte au journal. Reste : lire les temps du prochain lot et corriger l'étape lente ; l'ouverture du Radar (3,5 s) ; les requêtes de 5 à 11 s dans la minute qui suit un push ; un test de charge avant le 1er décembre (un seul processus).", 1, None, None, "2026-11-28"),
    ("g_c_jeudi", "Claude : au test de jeudi, l'escalier des lettres et l'effet d'une seule note d'expert", "Sur le nouvel export : A+ se revend-il moins que A, et B+ plus que A- ? Pourquoi une seule note (Hagens B+) fait bouger tout le test ? Et la cause de la baisse 92 → 77 % du Radar Pro (mêmes cartes qu'en septembre, ou plus de cartes ?).", 2, None, None, "2026-11-26"),
]
# 23 nov 2026, 21 h 55 (Mathieu : « je veux pas cliquer, tout doit se faire auto ») : sa tache « Telecharger les donnees du test »
# se ferme (le signal par joueur se note deja seul sur le serveur) ; le test publie sur le site, encore manuel (export par
# Mathieu -> Claude -> push), devient une tache de Claude : le faire tourner sur le serveur.
SEMIS["auto_23nov"] = [
    ("g_c_auto", "Claude : le test du site tourne seul sur le serveur (plus d'export ni de push)", "Aujourd'hui : tu exportes les ventes, Claude refait le test, puis un push. À faire : le serveur le refait seul la nuit et le site se met à jour seul. Garde-fou : si le test échoue ou si un chiffre bouge trop d'un coup, le site garde les anciens chiffres et l'admin t'avertit.", 2, None, None, "2026-11-26"),
]
SEMIS_PROJET = {"auto_23nov": "lancement", "menage_23nov": "lancement", "lot_23nov": "lancement", "apple_23nov": "lancement", "plan_6mois_23nov": "six_mois", "radar_23nov": "lancement", "signal_22nov": "lancement", "recherche_22nov": "lancement", "legal_22nov": "licences", "tour_22nov": "lancement", "megatest_22nov": "lancement", "bulletin_22nov": "lancement", "achat_21nov": "lancement", "historique_21nov": "lancement", "tendances_21nov": "lancement", "licences_fc": "licences", "lancement_1dec": "lancement", "securite_21nov": "lancement", "matin_21nov": "lancement", "securite_reste": "lancement", "vitesse_21nov": "lancement", "consig_21nov": "lancement", "soir_21nov": "lancement"}
PROJETS = {"licences": "Licences de données", "lancement": "Lancement", "six_mois": "Les 6 premiers mois", "general": "Général", "suivi": "Suivi"}


CLOS = {"clos_auto_23nov": {"r_donnees": "Retirée le 23 nov (« je veux pas cliquer, tout doit se faire auto ») : le signal par joueur se note seul sur le serveur chaque jour ; rien à télécharger."},
        "clos_menage_23nov": {
    "r_verdict": "Lu : tes décisions des 22 et 23 nov en sortent (la promesse est « le bon moment », plus de profit de revente sur le site).",
    "d_tendances": "Décidé les 22 et 23 nov : « À vendre » est retiré, « À acheter » reste caché du public ; Tendances montre Plus bas et Plus haut.",
    "d_achat_preuve": "En place depuis le 21 nov : « À acheter » est caché du public tant que ce n'est pas prouvé.",
    "c_tendances_suivi": "Remplacée le 23 nov : le signal par joueur sort en admin (Mesures) et se note seul.",
    "m_megatest_budget": "Dépassée : le méga test est en ligne depuis le 22 nov et ne dépense rien de plus par défaut.",
    "d_historique": "Fait le 22 nov : le méga test va chercher jusqu'à 3 ans de ventes, dans ton budget du mois.",
    "d_cadence": "Décidé le 22 nov : on garde « chaque semaine ».",
    "sv_baseball": "Dépassée : le blitz baseball a fini le 18 nov.",
    "v_push": "C'est une règle, pas une tâche : Claude la suit (notée dans NOTES_CLAUDE).",
    "d_bulletin": "Regroupée le 23 nov dans « Répondre aux petites décisions ».",
    "d_series": "Regroupée le 23 nov dans « Répondre aux petites décisions ».",
    "d_forfaits": "Regroupée le 23 nov dans « Répondre aux petites décisions ».",
    "l_offre": "Regroupée le 23 nov dans « Répondre aux petites décisions ».",
    "m_mot": "Regroupée le 23 nov dans « Répondre aux petites décisions ».",
    "d_vitrine": "Regroupée le 23 nov dans « Répondre aux petites décisions ».",
    "d_noncartes": "Regroupée le 23 nov dans « Répondre aux petites décisions ».",
    "d_ygr": "Regroupée le 23 nov dans « Répondre aux petites décisions ».",
    "d_asc": "Regroupée le 23 nov dans « Répondre aux petites décisions ».",
    "d_hobby_public": "Regroupée le 23 nov dans « Répondre aux petites décisions ».",
    "ap_planb": "Regroupée le 23 nov dans « Répondre aux petites décisions ».",
    "p6_pc": "Regroupée le 23 nov dans « Répondre aux petites décisions ».",
    "d_baseball": "Regroupée le 23 nov dans « Répondre aux petites décisions ».",
    "ap_baseball": "Regroupée le 23 nov dans « Répondre aux petites décisions ».",
    "c_tour_baseball": "Regroupée le 23 nov dans « Répondre aux petites décisions ».",
    "l1_stripe_id": "Regroupée le 23 nov dans « Stripe : vérification d'identité, prix annuel, puis un vrai paiement test ».",
    "l1_paiement": "Regroupée le 23 nov dans « Stripe : vérification d'identité, prix annuel, puis un vrai paiement test ».",
    "sv_stripe_annuel": "Regroupée le 23 nov dans « Stripe : vérification d'identité, prix annuel, puis un vrai paiement test ».",
    "l1_parcours": "Regroupée le 23 nov dans « Au cell, 20 minutes : 7 vérifications ».",
    "cg_test": "Regroupée le 23 nov dans « Au cell, 20 minutes : 7 vérifications ».",
    "lv_temps": "Regroupée le 23 nov dans « Au cell, 20 minutes : 7 vérifications ».",
    "ra_volume": "Regroupée le 23 nov dans « Au cell, 20 minutes : 7 vérifications ».",
    "sv_recadrage": "Regroupée le 23 nov dans « Au cell, 20 minutes : 7 vérifications ».",
    "sv_defi": "Regroupée le 23 nov dans « Au cell, 20 minutes : 7 vérifications ».",
    "m_poe": "Regroupée le 23 nov dans « Au cell, 20 minutes : 7 vérifications ».",
    "s_cf_proxy": "Regroupée le 23 nov dans « Cloudflare et Render : 5 réglages de sécurité ».",
    "s_cf_waf": "Regroupée le 23 nov dans « Cloudflare et Render : 5 réglages de sécurité ».",
    "s_origine": "Regroupée le 23 nov dans « Cloudflare et Render : 5 réglages de sécurité ».",
    "m_bfm": "Regroupée le 23 nov dans « Cloudflare et Render : 5 réglages de sécurité ».",
    "l2_cloudflare": "Regroupée le 23 nov dans « Cloudflare et Render : 5 réglages de sécurité ».",
    "sr_2fa": "Regroupée le 23 nov dans « Sécurité des comptes ».",
    "sr_github": "Regroupée le 23 nov dans « Sécurité des comptes ».",
    "sr_admin": "Regroupée le 23 nov dans « Sécurité des comptes ».",
    "t_r2": "Regroupée le 23 nov dans « Sauvegarde de nuit (Cloudflare R2) ».",
    "sr_restaure": "Regroupée le 23 nov dans « Sauvegarde de nuit (Cloudflare R2) ».",
    "sr_loi25": "Regroupée le 23 nov dans « Avant le 1er décembre : registre Loi 25, plan d'incident, alertes ».",
    "sr_plan": "Regroupée le 23 nov dans « Avant le 1er décembre : registre Loi 25, plan d'incident, alertes ».",
    "sr_alertes": "Regroupée le 23 nov dans « Avant le 1er décembre : registre Loi 25, plan d'incident, alertes ».",
    "sv_aikido": "Regroupée le 23 nov dans « Aikido : relancer le scan ». lightgbm reste à marquer « Ignore ».",
    "lic_ebay": "Regroupée le 23 nov dans « eBay : remplir l'Application Growth Check ».",
    "lic_avocat": "Regroupée le 23 nov dans « Une heure avec un avocat en technologie ».",
    "lic_hci": "Regroupée le 23 nov dans « Courriels de licence ».",
    "lic_tca": "Regroupée le 23 nov dans « Courriels de licence ».",
    "lic_ch": "Regroupée le 23 nov dans « Courriels de licence ».",
    "lic_hl": "Regroupée le 23 nov dans « Courriels de licence ».",
    "lic_cl": "Regroupée le 23 nov dans « Courriels de licence ».",
    "lic_fc": "Regroupée le 23 nov dans « Courriels de licence ».",
    "l_fanatics": "Regroupée le 23 nov dans « Courriels de licence ».",
    "l_goldin": "Regroupée le 23 nov dans « Courriels de licence ».",
    "l_cardladder": "Regroupée le 23 nov dans « Courriels de licence ».",
    "lic_platine": "Reviendra quand une licence sera signée (décision de mai, plan des 6 mois).",
    "sv_soldcomps": "Regroupée le 23 nov dans « Fixer ton budget de données par mois ».",
    "t_highlightly": "L'alerte de quota s'affiche déjà seule en haut de cette page ; le choix du plan va dans « Fixer ton budget de données par mois ».",
    "p6_janvier": "Regroupée le 23 nov dans « Plan des 6 mois ».",
    "p6_fevrier": "Regroupée le 23 nov dans « Plan des 6 mois ».",
    "p6_mai": "Regroupée le 23 nov dans « Plan des 6 mois ».",
    "p6_createurs": "Regroupée le 23 nov dans « Plan des 6 mois ».",
    "c_piles": "Regroupée le 23 nov dans « Claude : vitesse ». Lues le 23 nov : la mise en vente (10 s) est corrigée.",
    "v_c_radar": "Regroupée le 23 nov dans « Claude : vitesse ».",
    "p6_charge": "Regroupée le 23 nov dans « Claude : vitesse ».",
    "l2_c_2comptes": "Regroupée le 23 nov dans « Claude : audit des dépendances et test 2 comptes ».",
    "r_escalier": "Regroupée le 23 nov dans « Claude : au test de jeudi ».",
    "c_hagens": "Regroupée le 23 nov dans « Claude : au test de jeudi »."},
        "clos_23nov_soir": {"t_sim": "Décidé par Mathieu le 23 nov : on l'enlève. Fait par Claude : la page SlabIQ ne montre plus de profit de revente.",
                            "l1_apple": "Remplacée le 23 nov par les trois étapes « Apple, mardi » et « Apple, mercredi » : rien n'était encore soumis."},
        "clos_23nov": {"s_vendre": "Décidé par Mathieu le 23 nov : on enlève. Fait par Claude : plus de pastille « Vends », de notification « Temps de vendre » ni de liste « À vendre » tant que ce n'est pas prouvé au prix réel.",
                       "s_direct": "Décidé par Mathieu le 23 nov : go. Fait par Claude : le signal sort en admin (Mesures → Signal par joueur) et se note seul."},
        "clos_22nov_soir": {"r_promesse": "Décidé par Mathieu le 22 nov au soir : oui, la promesse est « le bon moment » ; pas de profit de revente promis pour l'instant."},
        "clos_22nov": {"t_cadence": "Décidé par Mathieu le 22 nov : on garde « chaque semaine » (le site le dit déjà).",
                       "c_tour_mesure": "Fait par Claude le 22 nov au soir : méga test, « À vendre » sur la carte exacte, tests du site et bulletin refaits."},
        "clos_21nov": {"l1_pousser": "Fait par Claude le 21 nov : poussée et en ligne (dernier envoi à 16 h 32).",
                       "v_piles": "Fait par Claude le 21 nov : les piles sont lues ; la cause des minutes lentes après une mise à jour est corrigée."}}


# 26 nov 2026, 19 h 11 (Mathieu, le tableau de bord : « refresh les donnees, je ne crois pas que tout est up to date ») : la suite
# Apple disait encore « mardi » et « mercredi ». Ce qui est fait se ferme (19 h 07 : « j'en ai lance un hier sur Codemagic ») ;
# ce qui reste tient en deux gestes, plus la tache du Small Business Program (19 h 08 : « non, pas fait »). Pas plus de
# taches qu'avant le menage du 23 nov (« 86 taches c'est bcp trop ») : 3 de plus, 2 de moins.
SEMIS["apple_26nov"] = [
    ("ap2_testflight", "Apple : vérifier le build dans TestFlight, puis tester « S'abonner » et « Restaurer »", "Codemagic : le build du 25 nov doit être vert. App Store Connect → TestFlight : il y apparaît 10 à 30 minutes après. Sur ton iPhone : « S'abonner », puis « Restaurer mes achats ».", 1, None, "https://appstoreconnect.apple.com", "2026-11-26"),
    ("ap2_soumettre", "Apple : 6 captures en vue Pro, la fiche, la note de révision, puis soumettre", "Captures en français et en anglais, toujours en vue Pro (jamais Admin). La fiche est dans mobile/APP_STORE.md. Le code de démo, c'est toi qui le mets dans la note. Décoche les pays de l'Union européenne. Sortie manuelle. Après l'envoi : un seul push par jour, tard le soir, jusqu'à l'approbation.", 1, None, "https://appstoreconnect.apple.com", "2026-11-27"),
    ("ap2_small", "Apple : s'inscrire au Small Business Program (2 minutes)", "La commission d'Apple passe de 30 % à 15 %. Ça ne bloque pas le lancement, mais la réponse peut prendre des semaines : à faire tout de suite.", 1, None, "https://developer.apple.com/app-store/small-business-program/enroll/", "2026-11-26"),
]
SEMIS_PROJET["apple_26nov"] = "lancement"
CLOS["clos_apple_26nov"] = {
    "ap_build": "Fait le 25 nov : l'abonnement est créé et le build est lancé sur Codemagic (Mathieu, 26 nov).",
    "ap_soumettre": "Remplacée le 26 nov par deux tâches à jour : TestFlight, puis captures, fiche et envoi.",
}


# 2 dec 2026, 10 h (Mathieu : « met a jour la page admin dans l'app ») : l'app est approuvee (1er dec) et publiee (2 dec) ;
# Apple se ferme. Ce qui reste du lancement tient en 6 taches : la routine du matin sur Instagram (la liste est preparee par
# Claude, les clics sont a lui : Instagram interdit l'automatisation des likes, commentaires et abonnements), le push de la
# conversion de l'essai, l'achat Pro a tester dans l'app publiee, les posts de lancement, l'App Store, 2 decisions marketing.
SEMIS["lancement_2dec"] = [
    ("c2_matin", "Instagram : programmer les 3 posts de lancement, puis 15 minutes chaque matin", "Aujourd'hui : les 2 reels et le carrousel sont en brouillon dans Buffer ; programme-les, puis épingle-les sur le profil (si le triangle rouge reste sur la vidéo : enregistre le reel depuis slabcoach.com/film/lancement/ et rattache-le depuis tes photos). Ensuite, chaque matin vers 8 h, Claude prépare 10 posts et reels de hockey qui marchent ce jour-là, avec un commentaire utile prêt pour chacun : tu commentes, likes et suis toi-même depuis @slabcoach, et tu réponds à chaque commentaire reçu dans l'heure. Jamais d'application qui le fait à ta place : Instagram l'interdit et bloque les comptes (un compte neuf en premier).", 1, None, "https://publish.buffer.com", "2026-12-02"),
    ("c2_pousser", "Pousser la version du 2 déc (essai → Pro), ce soir", "GitHub Desktop → Commit → Push, tard le soir (un push redémarre le serveur). Contient : l'offre Pro après le 1er scan, la phrase « Une mauvaise carte peut coûter une année complète de Pro », le rappel la veille de la fin de l'essai, le bouton « Garder le Pro » dans l'app iPhone, cette liste à jour. Rien à refaire chez Apple.", 1, None, None, "2026-12-02"),
    ("c2_appstore", "App Store : tester l'achat Pro dans l'app publiée, puis sous-titre et nom", "1) Dans l'app publiée : Passer au Pro → S'abonner, puis Réglages de l'iPhone → ton nom → Abonnements → Annuler (jamais testé en vrai chez Apple). Vérifie aussi dans Codemagic que le build du 2 déc (9 h 25) est vert. 2) Sous-titre : Claude recommande « Ton coach de cartes de hockey » / « Your hockey card coach », à entrer dans App Store Connect → Informations sur l'app ; il part avec la prochaine version. 3) Ton nom reste affiché comme vendeur tant que le compte Apple est individuel : s'incorporer (SlabCoach inc.), obtenir un D-U-N-S au nom de la compagnie, puis demander à Apple de convertir le compte.", 1, None, "https://appstoreconnect.apple.com", "2026-12-03"),
    ("c2_marketing", "Marketing : 2 décisions en attente", "1) Ajouter « On a testé », « Ta question » et « J'ai payé X $ » aux posts de la semaine ? 2) Les 3 pubs de 15 s (doc « Vendre comme les meilleurs ») : en attente de ton go de dépense. Messages de collaboration à 3 boutiques ou breakers : Claude les rédige quand tu veux.", 3, None, None, None),
]
SEMIS_PROJET["lancement_2dec"] = "lancement"
CLOS["clos_apple_2dec"] = {
    "ap_accord": "Fait : l'app a été approuvée le 1er déc. avec l'achat intégré (accord « Applications payantes » actif).",
    "ap2_soumettre": "Fait : soumise le 30 nov, approuvée le 1er déc., publiée le 2 déc. (« Prête pour la distribution »).",
    "ap2_testflight": "Fait : l'app est approuvée (1er déc.) ; le vrai test d'achat est dans « App Store : tester l'achat Pro dans l'app publiée ».",
    "g_stripe": "Fait le 24 nov : identité vérifiée, vrai paiement, annulation et remboursement. Le forfait annuel s'affiche dans la fenêtre Pro (web) quand son prix est dans Render.",
    "c2_pousser": "Fait par Mathieu le 2 déc. vers 10 h (essai → Pro en ligne) ; cette liste a suivi dans un 2e push.",
}

# 16 dec 2026 (Mathieu : « mettre a jour ma to-do » ; « une to-do interminable, c'est infernal a regarder ») : tout etait rouge
# « Urgent » parce que chaque tache portait une date de fin novembre, depassee. Les dates qui n'etaient pas de vraies echeances
# sont retirees, l'importance est remise a jour (1 = cette semaine, 2 = ce mois-ci, 3 = quand tu peux), ce qui est fait ou
# depasse est coche, et ce qui est apparu depuis s'ajoute. Je ne lis pas sa liste en ligne : rien de ce qu'il a ajoute ou
# coche lui-meme n'est touche (on ne modifie que les taches qui portent ces identifiants, et jamais une tache deja faite).
SEMIS["tour_16dec"] = [
    ("d16_tirage", "Tirage : tirer le gagnant, puis l'annoncer en story et par message", "random.org, un nombre entre 1 et 210, écran enregistré d'une seule prise (le tableau à gauche, random.org à droite). Envoie le nombre à Claude : il vérifie que la personne suit le compte et a aimé le post. Le gagnant a 7 jours pour répondre ; question de maths s'il est au Canada.", 1, None, None, "2026-12-16"),
    ("d16_cs_budget", "Render : vérifier que LR_HISTORIQUE_MOIS est à 50000 ou moins", "Le forfait CompSniper se renouvelle le 22. Si cette variable est plus haute que le forfait (50 000), l'app peut encore vider les crédits avant la fin du cycle.", 1, None, None, "2026-12-21"),
    ("d16_sorties", "Calendrier des sorties : le site refuse notre serveur", "Le site du calendrier répond « 401 » à chaque heure : la liste des prochaines sorties n'est plus mise à jour. On ne contourne jamais un refus : demander la permission par courriel (Claude prépare le brouillon) ou entrer les dates à la main.", 2, None, None),
    ("d16_c_admin", "Claude : l'admin au cell, refaire chaque section en une page", "Fait le 16 déc : l'accueil (6 chiffres qui s'ouvrent, À faire sur une ligne, un raccourci par section) et le retour « ‹ Admin ». Reste : chaque section en une page (2 à 4 chiffres en haut, une courte liste, le détail au toucher), dans l'ordre où tu t'en sers.", 2, None, None),
]
SEMIS_PROJET["tour_16dec"] = "general"
CLOS["clos_16dec"] = {
    "c2_matin": "Retirée le 16 déc : les posts de lancement sont sortis début décembre. La suite (le tirage) a sa propre tâche.",
    "c2_marketing": "Retirée le 16 déc : proposition du 2 déc dépassée (le compte a passé 100 abonnés, le tirage a pris la suite). Aucune pub n'est lancée sans ton « go » écrit.",
    "l2_c_nouv": "Retirée le 16 déc : le lancement est passé (2 déc). La règle reste : Nouveautés à jour après chaque grosse mise à jour.",
}
# {lot: {id: {prio, echeance}}} : applique une seule fois, jamais sur une tache deja faite
AJUSTER = {"ajuster_16dec": {
    "g_sauvegarde": {"prio": 1, "echeance": None}, "l_growth": {"prio": 1, "echeance": None},
    "g_cloudflare": {"prio": 2, "echeance": None}, "g_comptes": {"prio": 2, "echeance": None}, "ap2_small": {"prio": 1, "echeance": None},
    "l_avocat": {"prio": 2, "echeance": None}, "c2_appstore": {"prio": 2, "echeance": None}, "p6_budget": {"prio": 2, "echeance": "2026-12-21"},
    "l2_demo": {"prio": 2, "echeance": None},
    "g_cell": {"prio": 3, "echeance": None}, "g_decisions": {"prio": 3, "echeance": None}, "l2_aikido_scan": {"prio": 3, "echeance": None}, "l2_courriels": {"prio": 3, "echeance": None},
    "g_papiers": {"prio": 3, "echeance": None},
    "c_megatest": {"prio": 2, "echeance": None}, "g_c_vitesse": {"prio": 2, "echeance": None}, "g_c_jeudi": {"prio": 3, "echeance": None}, "g_c_auto": {"prio": 3, "echeance": None},
    "sr_c_deps": {"prio": 2, "echeance": None}, "p6_support": {"prio": 3, "echeance": "2027-01-18"},
    "l2_c_fenetres": {"prio": 3, "echeance": None},
}}


def taches(cfg=None):
    """Les taches, la plus importante d'abord (priorite, puis echeance, puis la plus vieille)."""
    cfg = cfg if cfg is not None else lire()
    l = [t for t in (cfg.get("taches") or []) if isinstance(t, dict)]
    return sorted(l, key=lambda t: (t.get("etat") == "fait", int(t.get("prio") or 3), t.get("echeance") or "9999", t.get("cree_le") or ""))


def _semer(cur):
    """Une seule fois par projet : ses taches de depart."""
    vus = set(cur.get("semis") or [])
    l = cur.setdefault("taches", [])
    maint = datetime.now().isoformat(timespec="minutes")
    for projet, items in SEMIS.items():
        if projet in vus:
            continue
        for tid, titre, note, prio, modele, lien, *ech in items:
            if not any(t.get("id") == tid for t in l):
                l.append({"id": tid, "titre": titre, "note": note, "prio": prio, "projet": SEMIS_PROJET.get(projet, projet), "etat": "a_faire",
                          "modele": modele, "lien": lien, "cree_le": maint, "echeance": (ech or [None])[0], "fait_le": None})
        vus.add(projet)
        if projet == "lancement_1dec":     # 21 nov : « Pousser v84 a v95 » est remplacee par « Pousser la version du 21 nov »
            for t in l:
                if t.get("id") == "sv_pousser" and t.get("etat") != "fait":
                    t.update(etat="fait", fait_le=maint, note=(t.get("note") or "") + " (remplacée par « Pousser la version du 21 nov »)")
    # 21 nov 2026 (Mathieu : « ca fait beaucoup, c'est tout moi ?! ») : ce que Claude a deja fait se coche tout seul, une fois
    for lot, faits in CLOS.items():
        if lot in vus:
            continue
        for t in l:
            if t.get("id") in faits and t.get("etat") != "fait":
                t.update(etat="fait", fait_le=maint, note=((t.get("note") or "") + " — " + faits[t["id"]]).strip(" —"))
        vus.add(lot)
    for lot, reglages in AJUSTER.items():
        if lot in vus:
            continue
        for t in l:
            r_ = reglages.get(t.get("id"))
            if r_ and t.get("etat") != "fait":
                t.update(r_)
        vus.add(lot)
    cur["semis"] = sorted(vus)
    return cur


def _tache_propre(v, ancienne=None):
    t = dict(ancienne or {})
    if "titre" in v:
        t["titre"] = str(v.get("titre") or "").strip()[:160]
    if "note" in v:
        t["note"] = str(v.get("note") or "")[:2000]
    if "echeance" in v:
        t["echeance"] = _date_ok(v.get("echeance")) if v.get("echeance") else None
    if "prio" in v:
        try:
            t["prio"] = int(v["prio"]) if int(v["prio"]) in PRIOS else 3
        except (TypeError, ValueError):
            t["prio"] = 3
    if "projet" in v:
        p = str(v.get("projet") or "general").strip()[:40] or "general"
        t["projet"] = p
    if "etat" in v and v.get("etat") in ETATS:
        t["etat"] = v["etat"]
        t["fait_le"] = datetime.now().isoformat(timespec="minutes") if v["etat"] == "fait" else None
    return t


def _chemin():
    import comptes
    return os.path.join(comptes.DONNEES, "admin_ceo.json")


def lire():
    try:
        with open(_chemin(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _nombre(v):
    try:
        x = round(float(str(v).replace(",", ".").replace(" ", "")), 2)
        return x if 0 <= x < 1e7 else None
    except (TypeError, ValueError):
        return None


def _date_ok(v):
    try:
        return date.fromisoformat(str(v)[:10]).isoformat()
    except (TypeError, ValueError):
        return None


def sauver(d):
    """Ce que Mathieu remplit : {services: {cle: {montant, devise, periode, plan, renouvellement, note}}, obligations: {cle:
    {fait_le, prochaine, note}}, entreprise: {...}, notes}. Tout est verifie (liste blanche) ; rien d'autre n'est garde."""
    d = d if isinstance(d, dict) else {}
    with _verrou:
        cur = lire()
        cles_s = {s[0] for s in SERVICES}
        for k, v in ((d.get("services") or {}) if isinstance(d.get("services"), dict) else {}).items():
            if k not in cles_s or not isinstance(v, dict):
                continue
            e = cur.setdefault("services", {}).setdefault(k, {})
            if "montant" in v:
                e["montant"] = _nombre(v["montant"]) if v["montant"] not in (None, "") else None
            if v.get("devise") in ("CAD", "USD"):
                e["devise"] = v["devise"]
            if v.get("periode") in ("mois", "an", "usage"):
                e["periode"] = v["periode"]
            for t in ("plan", "note"):
                if t in v:
                    e[t] = str(v[t] or "")[:120]
            if "renouvellement" in v:
                e["renouvellement"] = _date_ok(v["renouvellement"])
        cles_o = {o[0] for o in OBLIGATIONS}
        for k, v in ((d.get("obligations") or {}) if isinstance(d.get("obligations"), dict) else {}).items():
            if k not in cles_o or not isinstance(v, dict):
                continue
            e = cur.setdefault("obligations", {}).setdefault(k, {})
            if "fait_le" in v:
                e["fait_le"] = _date_ok(v["fait_le"])
            if "prochaine" in v:
                e["prochaine"] = _date_ok(v["prochaine"])
            if "note" in v:
                e["note"] = str(v["note"] or "")[:200]
        # 18 nov 2026 (Mathieu : « rentrer toutes les places ou on a des mensualites, et les nouvelles, le plus simple
        # possible ») : ses abonnements a lui, en plus de la liste connue
        P = [x for x in (cur.get("services_perso") or []) if isinstance(x, dict)]
        def _perso(v, x=None):
            x = dict(x or {})
            if "nom" in v:
                x["nom"] = str(v.get("nom") or "").strip()[:60]
            if "montant" in v:
                x["montant"] = _nombre(v["montant"]) if v["montant"] not in (None, "") else None
            if v.get("devise") in ("CAD", "USD"):
                x["devise"] = v["devise"]
            if v.get("periode") in ("mois", "an", "usage"):
                x["periode"] = v["periode"]
            if "renouvellement" in v:
                x["renouvellement"] = _date_ok(v["renouvellement"]) if v.get("renouvellement") else None
            return x
        a_ = d.get("perso_ajout")
        if isinstance(a_, dict) and str(a_.get("nom") or "").strip() and len(P) < 60:
            # meme nom deja la (connu ou perso) : on met a jour au lieu de doubler
            n_ = re.sub(r"\W+", "", str(a_["nom"]).lower())
            connu = next((s[0] for s in SERVICES if re.sub(r"\W+", "", str(s[1]).lower()) == n_), None)
            deja = next((x for x in P if re.sub(r"\W+", "", str(x.get("nom") or "").lower()) == n_), None)
            if connu:
                e = cur.setdefault("services", {}).setdefault(connu, {})
                e.update({k: v for k, v in _perso(a_).items() if k != "nom"})
            elif deja:
                P = [_perso(a_, x) if x is deja else x for x in P]
            else:
                import secrets
                P.append({"id": "p" + secrets.token_hex(4), "devise": "CAD", "periode": "mois", **_perso(a_)})
        if isinstance(d.get("perso"), dict):
            for pid, v in d["perso"].items():
                if isinstance(v, dict):
                    P = [_perso(v, x) if x.get("id") == pid else x for x in P]
        if isinstance(d.get("perso_suppr"), list):
            ids = {str(x) for x in d["perso_suppr"]}
            P = [x for x in P if x.get("id") not in ids]
        cur["services_perso"] = P
        if isinstance(d.get("entreprise"), dict):
            e = cur.setdefault("entreprise", {})
            for t in ("statut", "neq", "comptable", "fin_exercice", "tps_tvq"):
                if t in d["entreprise"]:
                    e[t] = str(d["entreprise"][t] or "")[:120]
        if "notes" in d:
            cur["notes"] = str(d.get("notes") or "")[:4000]
        # les taches : ajout, modification, suppression (identifiant genere ici)
        l = [t for t in (cur.get("taches") or []) if isinstance(t, dict)]
        if isinstance(d.get("tache_ajout"), dict) and str(d["tache_ajout"].get("titre") or "").strip() and len(l) < 500:
            import secrets
            t = _tache_propre({"prio": 3, "projet": "general", "etat": "a_faire", **d["tache_ajout"]})
            t.update(id="t" + secrets.token_hex(5), cree_le=datetime.now().isoformat(timespec="minutes"))
            t.setdefault("fait_le", None)
            l.append(t)
        if isinstance(d.get("taches"), dict):
            for tid, v in d["taches"].items():
                if not isinstance(v, dict):
                    continue
                for i, t in enumerate(l):
                    if t.get("id") == tid:
                        l[i] = _tache_propre(v, t)
        if isinstance(d.get("taches_suppr"), list):
            ids = {str(x) for x in d["taches_suppr"]}
            l = [t for t in l if t.get("id") not in ids]
        cur["taches"] = l
        cur["maj"] = datetime.now().isoformat(timespec="minutes")
        ch = _chemin()
        tmp = ch + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cur, f, ensure_ascii=False, indent=1)
        os.replace(tmp, ch)
    return {"ok": True, "config": cur}


def _par_mois_cad(montant, devise, periode, usd_cad):
    if montant is None or periode == "usage":
        return None
    m = float(montant) * (usd_cad if devise == "USD" else 1.0)
    return round(m / 12 if periode == "an" else m, 2)


def _prochaine(quand, aujourd, cfg_o, cfg_s):
    """La prochaine echeance d'une obligation (date ISO) ou None."""
    if cfg_o.get("prochaine"):
        return cfg_o["prochaine"]
    if quand == "acomptes":
        for a in (aujourd.year, aujourd.year + 1):
            for m in (3, 6, 9, 12):
                d = date(a, m, 15)
                if d >= aujourd:
                    return d.isoformat()
    if quand == "mensuel":
        m = aujourd.replace(day=1) + timedelta(days=32)
        return m.replace(day=10).isoformat()
    if quand in ("apple", "domaine"):
        return (cfg_s.get(quand) or {}).get("renouvellement")
    if isinstance(quand, tuple):
        d = date(aujourd.year, *quand)
        return (d if d >= aujourd else date(aujourd.year + 1, *quand)).isoformat()
    return None


def tableau(api):
    import admin
    import comptes
    import demandes
    aujourd = date.today()
    cfg = lire()
    if set(SEMIS) - set(cfg.get("semis") or []):          # 16 nov 2026 : les taches de depart, une seule fois
        with _verrou:
            cfg = _semer(lire())
            ch = _chemin()
            with open(ch + ".tmp", "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=1)
            os.replace(ch + ".tmp", ch)
    a = admin.abonnes()
    cpts = a.get("comptes") or []
    # -- abonnes : la courbe des inscriptions (12 semaines) et les chiffres du lancement
    sem = []
    debut = aujourd - timedelta(days=aujourd.weekday())
    for k in range(11, -1, -1):
        d0 = debut - timedelta(weeks=k)
        d1 = d0 + timedelta(days=7)
        n = sum(1 for c in cpts if c.get("cree_le") and d0.isoformat() <= str(c["cree_le"])[:10] < d1.isoformat())
        sem.append({"semaine": d0.isoformat(), "n": n})
    essais_finis = sum(1 for c in cpts if c["statut"] in ("pro", "gratuit", "parti"))
    conv = round(100 * a["pro"] / essais_finis, 1) if essais_finis else None
    annules = sum(1 for c in cpts if c.get("annule"))
    apple = sum(1 for c in cpts if c["statut"] == "pro" and not c.get("stripe"))
    stripe_n = a["pro"] - apple
    # -- revenus et couts
    try:
        usd = (api.taux_change() or {}).get("usd") or 0.70
    except Exception:
        usd = 0.70
    usd_cad = round(1 / usd, 4) if usd else 1.4
    prix = a.get("prix") or {}
    prix_m = (prix.get("montant") or __import__("forfaits").PRIX_PRO) / (12 if prix.get("intervalle") == "year" else 1)
    mrr = round(a["pro"] * prix_m, 2)
    frais_stripe = round(stripe_n * (prix_m * (0.029 + 0.007) + 0.30), 2)          # 2,9 % + 0,30 $ + Billing 0,7 %
    frais_apple = round(apple * prix_m * 0.15, 2)                                 # programme petites entreprises : 15 %
    cs = cfg.get("services") or {}
    services, fixe = [], 0.0
    for cle, nom, role, cat, env, lien, defaut in SERVICES:
        c = {**(defaut or {}), **{k: v for k, v in (cs.get(cle) or {}).items() if v not in (None, "")}}
        configure = bool(env) and all(bool(os.environ.get(e)) for e in env[:1])
        pm = _par_mois_cad(c.get("montant"), c.get("devise") or "CAD", c.get("periode") or "mois", usd_cad)
        if pm:
            fixe += pm
        services.append({"cle": cle, "nom": nom, "categorie": cat, "lien": lien, "configure": configure if env else None,
                         "montant": c.get("montant"), "devise": c.get("devise") or "CAD", "periode": c.get("periode") or "mois",
                         "plan": c.get("plan") or "", "renouvellement": c.get("renouvellement"), "note": c.get("note") or "",
                         "par_mois_cad": pm, "a_remplir": c.get("montant") is None})
    for x in (cfg.get("services_perso") or []):
        if not isinstance(x, dict) or not x.get("id"):
            continue
        pm = _par_mois_cad(x.get("montant"), x.get("devise") or "CAD", x.get("periode") or "mois", usd_cad)
        if pm:
            fixe += pm
        services.append({"cle": x["id"], "nom": x.get("nom") or "?", "categorie": "perso", "lien": None, "configure": None, "perso": True,
                         "montant": x.get("montant"), "devise": x.get("devise") or "CAD", "periode": x.get("periode") or "mois",
                         "plan": "", "renouvellement": x.get("renouvellement"), "note": "", "par_mois_cad": pm, "a_remplir": x.get("montant") is None})
    s = admin.sante()
    ia_usd = ((s.get("photos") or {}).get("usd") or 0.0)
    ia_cad = round(ia_usd * usd_cad, 2)
    variable = round(frais_stripe + frais_apple + ia_cad, 2)
    couts = {"fixe_mois": round(fixe, 2), "variable_mois": variable, "frais_stripe": frais_stripe, "frais_apple": frais_apple,
             "ia_cad": ia_cad, "ia_usd": round(ia_usd, 2), "ia_plafond_usd": (s.get("photos") or {}).get("plafond_usd"),
             "total_mois": round(fixe + variable, 2), "usd_cad": usd_cad, "a_remplir": sum(1 for x in services if x["a_remplir"])}
    revenus = {"mrr": mrr, "arr": round(mrr * 12, 2), "net_mois": round(mrr - couts["total_mois"], 2), "prix_mois": round(prix_m, 2),
               "devise": a.get("devise") or "CAD", "stripe_mode": a.get("stripe_mode"), "apple": apple, "stripe": stripe_n,
               "seuil_tps": 30000, "annualise": round(mrr * 12, 2)}
    # -- quotas et credits
    quotas = []
    for k, v in ((s.get("ebay") or {}).get("appels") or {}).items():
        if v.get("limite"):
            quotas.append({"nom": "eBay · " + k, "utilises": v.get("utilises") or 0, "limite": v["limite"], "periode": "jour"})
    try:
        import vendues
        vs = vendues.statut()
        quotas.append({"nom": "SoldComps", "utilises": vs.get("aujourdhui") or 0, "limite": vs.get("plafond") or 0, "periode": "jour", "actif": vs.get("actif")})
        t = vs.get("thecardapi") or {}
        quotas.append({"nom": "TheCardAPI", "utilises": t.get("aujourdhui") or 0, "limite": t.get("plafond") or 0, "periode": "jour", "actif": t.get("actif")})
        c_ = vs.get("compsniper") or {}
        if c_.get("plafond"):
            quotas.append({"nom": "CompSniper", "utilises": c_.get("utilises") or 0, "limite": c_["plafond"], "periode": "mois", "actif": c_.get("actif")})
    except Exception:
        pass
    try:
        import highlightly
        h = highlightly.statut()
        quotas.append({"nom": "Highlightly", "utilises": h.get("aujourdhui") or 0, "limite": h.get("plafond") or 0, "periode": "jour", "actif": h.get("actif")})
    except Exception:
        pass
    if s.get("photos"):
        p = s["photos"]
        quotas.append({"nom": "ia_photos", "usd": True, "utilises": round(p.get("usd") or 0, 2), "limite": p.get("plafond_usd") or 0, "periode": "mois", "actif": p.get("disponible")})
    # -- bugs et propositions
    items = demandes.lire().get("items") or []
    ouv = [x for x in items if x.get("statut") in ("nouveau", "en_cours")]
    par_type = {}
    for x in ouv:
        c = ((x.get("ia") or {}).get("categorie")) or ("bug" if x.get("type") == "probleme" else x.get("type") or "autre")
        par_type[c] = par_type.get(c, 0) + 1
    recents = sorted(ouv, key=lambda x: str(x.get("le") or ""), reverse=True)[:12]
    dem = {"ouvertes": len(ouv), "nouvelles": sum(1 for x in ouv if x.get("statut") == "nouveau"), "par_categorie": par_type,
           "liste": [{"id": x.get("id"), "type": x.get("type"), "categorie": (x.get("ia") or {}).get("categorie"), "priorite": (x.get("ia") or {}).get("priorite"),
                      "resume": (x.get("ia") or {}).get("resume") or str(x.get("texte") or "")[:140], "le": x.get("le"), "statut": x.get("statut")} for x in recents],
           "fermees_30j": sum(1 for x in items if x.get("statut") not in ("nouveau", "en_cours") and str(x.get("le") or "") > (aujourd - timedelta(days=30)).isoformat())}
    errs = s.get("erreurs") or []
    erreurs = {"h24": sum(1 for e in errs if str(e.get("le")) > (datetime.now() - timedelta(days=1)).isoformat()),
               "j7": sum(1 for e in errs if str(e.get("le")) > (datetime.now() - timedelta(days=7)).isoformat()),
               "dernieres": [{"le": e.get("le"), "ou": e.get("ou"), "msg": str(e.get("msg") or e.get("erreur") or "")[:160]} for e in errs[:8]]}
    # -- securite : des verifications, jamais une valeur secrete
    sv = {}
    try:
        import sauvegarde
        sv = sauvegarde.statut()
    except Exception:
        pass
    age_sv = None
    if sv.get("dernier_ok"):
        try:
            age_sv = (datetime.now() - datetime.fromisoformat(str(sv["dernier_ok"])[:19])).total_seconds() / 3600
        except ValueError:
            pass
    heberge = os.environ.get("LOCKERROOM_HEBERGE") == "1"
    sec = [
        ("https", "HTTPS forcé (HSTS)", heberge, "Le site refuse les connexions non chiffrées.", "Actif seulement sur le serveur Render."),
        ("secret", "Clé de session forte", len(os.environ.get("LOCKERROOM_SECRET") or "") >= 32, "Les sessions ne peuvent pas être falsifiées.", "Mets LOCKERROOM_SECRET (32 caractères ou plus) dans Render."),
        ("admin2", "Admin protégé par un 2e facteur", bool(os.environ.get("APNS_KEY_ID") or os.environ.get("LOCKERROOM_ADMIN_CODE")), "Un code sur ton iPhone avant d’ouvrir l’admin.", "Configure les notifications Apple (APNs) ou un code admin de secours."),
        ("admins", "Liste des administrateurs", bool(os.environ.get("LOCKERROOM_ADMINS")), f"{len([c for c in cpts if c.get('admin')])} compte(s) admin.", "Garde cette liste la plus courte possible."),
        ("stripe_wh", "Webhook Stripe signé", bool(os.environ.get("STRIPE_WEBHOOK_SECRET")) or not os.environ.get("STRIPE_CLE_SECRETE"), "Seul Stripe peut confirmer un paiement.", "Ajoute STRIPE_WEBHOOK_SECRET dans Render."),
        ("ebay_avis", "Avis de suppression eBay", bool(os.environ.get("LOCKERROOM_EBAY_AVIS_JETON")), "Exigé par eBay pour garder l’accès à l’API.", "Configure le jeton dans Render et sur developer.ebay.com."),
        ("csp", "Politique de contenu (CSP)", os.environ.get("LR_CSP", "1") != "0", "Bloque les scripts injectés.", "Ne mets pas LR_CSP=0 en production."),
        ("sauvegarde", "Sauvegarde de nuit", bool(sv.get("actif")) and age_sv is not None and age_sv < 30, ("Dernière il y a " + str(int(age_sv)) + " h.") if age_sv is not None else "Aucune sauvegarde réussie.", "Configure Cloudflare R2 (R2_BUCKET et ses clés)."),
        ("erreurs", "Erreurs des dernières 24 h", erreurs["h24"] == 0, f"{erreurs['h24']} erreur(s).", "Regarde la liste des erreurs dans l’admin."),
        ("demo", "Pas de code démo ouvert", not os.environ.get("LOCKERROOM_DEMO_CODE"), "Aucun accès démo public.", "Garde-le pendant l’examen d’Apple, puis retire LOCKERROOM_DEMO_CODE de Render une fois l’app acceptée."),
    ]
    mem = s.get("memoire") or {}
    disque = s.get("disque") or {}
    vals = {"admins": len([c for c in cpts if c.get("admin")]), "sauvegarde": int(age_sv) if age_sv is not None else None, "erreurs": erreurs["h24"]}
    securite = {"verifs": [{"cle": k, "ok": bool(ok), "v": vals.get(k)} for k, t, ok, d, c in sec],
                "memoire": {"utilise_mo": mem.get("conteneur_mo") or mem.get("processus_mo"), "limite_mo": mem.get("limite_mo")},
                "disque": disque, "version": s.get("version"), "version_app": s.get("version_app"), "en_ligne_h": s.get("en_ligne_h")}
    securite["score"] = round(100 * sum(1 for v in securite["verifs"] if v["ok"]) / len(securite["verifs"]))
    # -- obligations
    co = cfg.get("obligations") or {}
    obl = []
    for cle, titre, detail, cat, freq, quand in OBLIGATIONS:
        c = co.get(cle) or {}
        pr = _prochaine(quand, aujourd, c, cs)
        jours = (date.fromisoformat(pr) - aujourd).days if pr else None
        obl.append({"cle": cle, "categorie": cat, "frequence": freq, "prochaine": pr, "jours": jours,
                    "fait_le": c.get("fait_le"), "note": c.get("note") or ""})
    obl.sort(key=lambda o: (o["jours"] is None, o["jours"] if o["jours"] is not None else 0))
    # -- opportunites
    opp = [{"cle": k, "type": ty, "branche": (k == "epn" and bool(os.environ.get("LOCKERROOM_EPN_CAMPID"))) or (k == "platine" and os.environ.get("LR_PLATINE") == "1")} for k, t, d, ty in OPPORTUNITES]
    # -- les alertes du jour (ce qui demande une action), en premier sur la page
    alertes = []
    for o in obl:
        if o["jours"] is not None and o["jours"] <= 30 and not (o["fait_le"] and o["prochaine"] and o["fait_le"] >= o["prochaine"]):
            alertes.append({"k": "obl", "cle": o["cle"], "jours": o["jours"], "ton": "rouge" if o["jours"] <= 7 else "or", "section": "obligations"})
    for v in securite["verifs"]:
        if not v["ok"] and v["cle"] != "https":
            alertes.append({"k": "sec", "cle": v["cle"], "ton": "or", "section": "securite"})
    for q in quotas:
        if q.get("limite") and q["utilises"] / q["limite"] > 0.8:
            alertes.append({"k": "quota", "nom": q["nom"], "pct": round(100 * q["utilises"] / q["limite"]), "ton": "rouge", "section": "quotas"})
    if dem["nouvelles"]:
        alertes.append({"k": "demandes", "n": dem["nouvelles"], "ton": "acc", "section": "demandes"})
    if couts["a_remplir"]:
        alertes.append({"k": "couts", "n": couts["a_remplir"], "ton": "acc", "section": "services"})
    if revenus["annualise"] >= 0.8 * revenus["seuil_tps"]:
        alertes.append({"k": "tps", "ton": "rouge", "section": "obligations"})
    # 5 dec 2026 (« l'app est vivante ») : ce qui bloque l'apprentissage (score pas reappris, test du site refuse, memoire du
    # serveur pres de sa limite) est une alerte du jour ; le detail est dans la section « Donnees »
    try:
        import donnees_vivantes
        for x in donnees_vivantes.resume(leger=True).get("alertes") or []:
            alertes.append({"k": "donnees", "quoi": x["k"], "jours": x.get("jours"), "ton": x["ton"], "section": "donnees"})
    except Exception:
        pass
    # -- la preuve en direct (preuve.py) : jours figes, horodatage, chaine intacte, premiers resultats
    try:
        import preuve
        pv = {**preuve.statut(), "verification": preuve.verifier(), "resultats": (preuve.resultats_garde() or {}).get("par_horizon")}
    except Exception as e:
        pv = {"erreur": repr(e)[:120]}
    if pv.get("verification") and not pv["verification"].get("ok"):
        alertes.insert(0, {"k": "preuve_brisee", "ton": "rouge", "section": "preuve"})
    elif pv.get("jours") is not None and (not pv.get("dernier") or pv["dernier"]["jour"] < (aujourd - timedelta(days=1)).isoformat()):
        alertes.append({"k": "preuve_retard", "ton": "or", "section": "preuve"})
    return {"ok": True, "le": datetime.now().isoformat(timespec="minutes"), "preuve": pv,
            "abonnes": {**{k: v for k, v in a.items() if k not in ("comptes", "prix")}, "semaines": sem, "conversion_pct": conv, "annules": annules,
                        "derniers": [{"username": c["username"], "statut": c["statut"], "cree_le": c.get("cree_le"), "vu_le": c.get("vu_le"), "connexion": c.get("connexion")}
                                     for c in sorted(cpts, key=lambda x: str(x.get("cree_le") or ""), reverse=True)[:10]]},
            "revenus": revenus, "couts": couts, "services": services, "categories": CATEGORIES, "quotas": quotas, "demandes": dem,
            "erreurs": erreurs, "securite": securite, "obligations": obl, "obl_categories": OBL_CATEGORIES, "opportunites": opp, "taches": taches(cfg), "projets": PROJETS,
            "entreprise": cfg.get("entreprise") or {}, "notes": cfg.get("notes") or "", "alertes": alertes, "multi": comptes.MULTI}
