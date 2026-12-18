# 🔁 Revue de sprint : Équipe 1, sprint n° 2

- **Période :** du 30/11/2026 au 20/12/2026 (S49 à S51, jalons 4.1 à 4.3)
- **Présents :** BOUSSAIDI Malik, DHALI Afnanmasud, EL AIDOUS Amine, ELGHOMARI--JABEUR Alaeddine, LIN Romaric
- **Version déployée :** https://sae301climat.alwaysdata.net/ (branche `dev`)
- **Contrat d'interface DEV ↔ DATA :** v2.0, daté du 17/12/2026

## 1. Objectifs prévus pour ce sprint

- J4.1 (S49) : enrichir et fiabiliser, avec plusieurs indicateurs (GDD, stress thermique, bilan hydrique P − ET0) et une appli qui ne plante pas quand l'API répond mal.
- J4.2 (S50) : restituer, avec des graphiques (courbes, cartes) qui se comprennent sans explication orale, un contrôle qualité des données et l'incertitude (comparer 2 modèles).
- J4.3 (S51) : effet « waouh » avec le décalage des zones de culture d'ici 2050 et les mesures RGPD (anonymisation, consentement, effacement) ; côté DEV, des finitions fonctionnelles et une appli qui encaisse une démo sans filet.

## 2. Réalisé

### 💻 Pôle DEV

- Fait :
  - J4.1 :
    - Affichage de la période de calcul selon la saison de culture (`mois_debut`, `mois_fin`) sur la page résultat ;
    - Sécurité de base : cookies de session `HttpOnly` et `SameSite=Lax` (`Secure` en production), serveur de développement limité à 127.0.0.1, `SECRET_KEY` lue dans l'environnement, tests de configuration (`test_securite.py`) ;
    - Comptes utilisateurs : modèle `Utilisateur` relié à la table de DATA (mot de passe haché, e-mail normalisé, consentement RGPD), Flask-Login, inscription, connexion et déconnexion (en POST), page « Mon compte » protégée, protection CSRF, même message d'erreur pour un e-mail inconnu et un mauvais mot de passe ;
    - Audit des secrets : script `scripts/audit_secrets.py` qui parcourt l'historique Git sans afficher aucune valeur, et ses tests.
  - J4.2 :
    - Comparaison des 2 modèles climatiques (MRI et CMCC) : fourchette (minimum, maximum, repère MRI) par indicateur et par horizon, avec la fonction `calculer_fourchette` de DATA, verdict multi-modèles et mention « 2 modèles sur 3 » ou « repère indisponible » quand un modèle manque ;
    - Courbe de l'incertitude selon l'horizon (zone colorée du minimum au maximum, repère MRI, valeur unique), sélecteur d'indicateur (jours de gel, GDD, jours de stress thermique, bilan hydrique) et comparaison des fourchettes par horizon ;
    - Phrases d'explication des indicateurs et du verdict (`explications.html`, fournies par DATA) intégrées à la page résultat ;
    - Ergonomie et accessibilité : titres, unités, légendes, phrase de lecture de la fourchette, `aria-label` sur chaque graphique, tableaux « Voir les données » équivalents aux graphiques, palette où la couleur n'est jamais seule (formes ◆ ○ ▲, traits pleins, tirets, pointillés), contrastes AA, contours des champs de formulaire, navigation au clavier, police Inter hébergée sur notre serveur ;
    - Résultat : score Lighthouse Accessibilité de **100 en desktop et 100 en mobile** sur la page résultat, parcours clavier et affichage à 375 px vérifiés ;
    - Test « sans explication orale » réalisé le 08/12 avec deux étudiants de 3e année de BUT Informatique, extérieurs à l'équipe (une grille commune, rapport dans `SAE301_equipe1_rapport_test_application.pdf`) : 3 tâches sur 5 réussies sans aide (lancer l'analyse, lire la fourchette, ouvrir les tableaux de données), note de facilité 2,5 / 5. Les deux échecs viennent du verdict qui ne ressort pas assez sur la page résultat et du sélecteur d'indicateur peu visible et loin des graphiques. Les testeurs ont bien compris que les chiffres sont des projections et non des prévisions, mais ont hésité sur le sens de la zone colorée du graphique. Le critère de réussite (4 tâches sur 5 et les 2 questions comprises) n'est donc pas atteint.
  - J4.3 :
    - RGPD côté application : page « Politique de confidentialité » complète (données conservées, finalités, durées, cookies, services tiers, droits), validée avec DATA ; consentement obligatoire à l'inscription (case non précochée, contrôlée côté serveur, date enregistrée) ; information sur les cookies dans le pied de page de chaque page (cookies strictement nécessaires, donc sans bandeau) ; bouton « Effacer mes données » pour un visiteur (route en POST avec jeton CSRF) ; suppression de compte depuis « Mon compte » (mot de passe et case de confirmation obligatoires, déconnexion, cookie « se souvenir de moi » effacé) ; téléchargement de ses données au format JSON depuis « Mon compte » (droit d'accès) ;
    - Textes corrigés sur les pages d'inscription et de connexion : elles ne promettent plus de « retrouver vos analyses » ni de « conditions d'utilisation » inexistantes ;
    - Tests automatisés RGPD : consentement, information cookies, effacement du visiteur, suppression de compte, export des données, parcours complet de bout en bout, politique de confidentialité couvrant chaque donnée de la table `Utilisateur`, aucun lien mort, jeton CSRF sur chaque formulaire ;
    - Vérification en SQL sur AlwaysData après déploiement : compte supprimé, aucune ligne de `Fact_Indicateur` liée à un utilisateur, clé étrangère en `ON DELETE SET NULL` (vérifié le 17/12/2026 dans phpMyAdmin : 0 compte restant après suppression du compte de test, 0 ligne de `Fact_Indicateur` liée à un utilisateur, clé `fk_fact_utilisateur` vers `Utilisateur` en `SET NULL`, les 5 clés vers les dimensions restant en `RESTRICT`) ;
    - Changement du mot de passe de la base et de la `SECRET_KEY` après la remise d'une archive contenant le fichier `.env` ;
    - Page « Zones 2050 » (décalage des zones de culture) : carte interactive des 16 communes, à partir du JSON exporté par DATA, avec une forme et une couleur par évolution (amélioration, dégradation, divergence entre modèles, stable), le nom de chaque commune à côté de son point, le détail des fourchettes par commune et un tableau équivalent ; sur téléphone, la carte garde sa taille et défile pour que les points ne se chevauchent pas ;
    - Intégration de la règle de verdict finale de DATA (`calcul_indicateurs.py`, version `j4.5-seuils-calibres`), avec 4 tests adaptés puis validés par DATA ; mention « provisoire » retirée de la page résultat, de la carte et de la page Zones 2050 ;
    - Seuils de la culture affichés sous chaque indicateur (par exemple « stress à partir de 35 °C, jusqu'à 18 jours par an » pour le maïs), lus directement dans le module de calcul de DATA (`app/services/seuils.py`), et explication du verdict réécrite pour la règle finale ;
    - Finitions de la page résultat : explication du repère MRI et légende remontée avant les graphiques, espace des milliers sur tous les nombres (filtre `nombre_fr`), libellé « Référence (2015-2025) » au lieu de la clé technique « reference », titres des tableaux lisibles en entier sur téléphone, bouton « Nouvelle analyse », retrait du message technique du cache ;
    - Pages d'information : FAQ remplie (données, résultats et données personnelles, 11 questions), page Contact avec l'adresse de l'équipe (contact.climatcultures@gmail.com), page Assistance retirée car elle faisait doublon ; nouveau slogan du pied de page ;
    - README complet (présentation, installation, lancement, tests, organisation du code et procédure de déploiement) et suppression des fichiers `.patch` commités par erreur ;
    - Préparation de la démo : 4 couples testés en local puis sur la version en ligne avec la règle finale, verdicts conformes à DATA (voir la partie 3) ;
    - Déploiement de la version finale du J4.3 sur AlwaysData le 17/12/2026 : toutes les pages répondent, /assistance renvoie une 404, la police `.woff2` et les 8 images de DATA sont bien servies ;
    - Cache vérifié pour les 4 couples de démo sur les 2 horizons : résultats relus depuis `Fact_Indicateur` en moins d'une seconde, sans rappeler Open-Meteo ;
    - Test sur un vrai téléphone en 4G et depuis une autre machine le 17/12/2026 : pages, analyse, graphique, tableaux et carte Zones 2050 fonctionnent.

### 📊 Pôle DATA

- Fait :
  - J4.1 : Calcul de plusieurs indicateurs par commune (GDD, jours de gel, stress thermique, bilan hydrique), saison de culture ajoutée pour chaque culture, gestion des années et jours incomplets (version de calcul `j4.1-saison`).
  - J4.2 : Calcul des 256 combinaisons (16 communes × 4 cultures × 2 horizons × 2 modèles) écrites dans `Fact_Indicateur`, contrôle qualité (`controle_qualite.sql`, 5 requêtes), 8 graphiques (une courbe et une carte par culture) avec `donnees_j42.json` pour les DEV, RGPD de la table de faits (clé en `SET NULL`, plus aucune donnée personnelle dedans), relecture du contrat d'interface.
  - J4.3 :
    - Règle de verdict finale (`j4.5-seuils-calibres`) : le pire de 3 critères (chaleur, stress thermique, gel), avec des seuils propres à chaque culture. Les jours tolérés de stress et de gel sont calibrés sur le climat actuel des communes situées en zone de production de chaque culture (quantile 90 %, script `calibrer_seuils.py`), avec une analyse de sensibilité. Seul le manque de chaleur (GDD) peut rendre une culture « non viable » ; pour être « viable », la chaleur doit suffire au moins 4 années sur 5 (marge de 0,84 écart-type) ;
    - 256 lignes recalculées dans `Fact_Indicateur` avec la règle finale ;
    - Fonction `calculer_fourchette` pour comparer les 2 modèles ;
    - Décalage des zones de culture en 2050 : vue `Vue_Decalage_2050` (synthèse par culture et détail des communes qui changent), export `donnees_decalage_2050.json` pour la page DEV et 8 images régénérées avec la règle finale ;
    - Tests RGPD (0 donnée personnelle, consentement, effacement et anonymisation d'un compte), fichiers SQL et documentation de conception RGPD mis à jour.
- En cours / non fait :
  - Rien : tout ce qui était prévu côté DATA est terminé.

### 👥 Intégration commune

- Les DEV lisent les résultats dans `Fact_Indicateur` (256 lignes en `j4.5-seuils-calibres`) ; l'application ne réutilise que les lignes de la même version de calcul et recalcule les autres.
- La page Zones 2050 lit l'export JSON de DATA (section 3.7 du contrat, ajoutée en v1.10).
- Le contrat d'interface passe en v2.0 avec la règle de verdict finale.
- Le parcours de bout en bout est disponible sur la version en ligne :
  1. L'utilisateur choisit une commune, une culture et un horizon sur le tableau de bord ;
  2. Si le résultat est déjà en base, il est relu ; sinon, l'application interroge Open-Meteo pour les 2 modèles climatiques (MRI et CMCC) et l'horizon choisi, ainsi que pour l'horizon de référence ;
  3. Les séries sont mises au format du contrat d'interface et envoyées au module de calcul de DATA, qui renvoie les indicateurs et le verdict pour chaque modèle ;
  4. `calculer_fourchette` compare les modèles et donne, par indicateur, le minimum, le maximum et le repère MRI ;
  5. Les résultats sont écrits dans `Fact_Indicateur` quand `ENREGISTRER_FACT=1`, sans aucune donnée personnelle ;
  6. La page résultat affiche les indicateurs avec les seuils de la culture, le verdict, la fourchette entre modèles, la courbe de l'incertitude selon l'horizon, la comparaison par horizon, les tableaux de données équivalents aux graphiques et le graphique climatique mensuel ;
  7. La page Zones 2050 montre comment la viabilité de chaque culture évolue dans les 16 communes ;
  8. Le visiteur peut effacer les données de son navigateur, et l'utilisateur connecté peut télécharger ses données ou supprimer son compte depuis « Mon compte ».

## 3. Démonstration

### Démonstration préparée

La démonstration ci-dessous est prête et vérifiée sur la version en ligne (17/12/2026), et peut être rejouée à tout moment.

- Accès au site déployé sur AlwaysData (https://sae301climat.alwaysdata.net/) ;
- 4 couples choisis avec DATA, qui montrent chacun un cas différent (verdicts vérifiés avec la règle finale, en local et sur la version en ligne) :

| Couple | Référence (2015-2025) | 2050 (2040-2050) | Ce que ça montre |
|---|---|---|---|
| Orléans, colza | Viable | Menacée (2 modèles d'accord) | Dégradation |
| Paris, tournesol | Menacée | Viable (2 modèles d'accord) | Le tournesol remonte vers le nord |
| Briançon, maïs grain | Non viable | Menacée (2 modèles d'accord) | En montagne, la culture devient possible |
| Toulouse, maïs grain | Viable | Viable avec MRI, menacée avec CMCC | Les modèles divergent : l'incertitude |

- Pour chaque couple : indicateurs et seuils de la culture, verdict, fourchette entre les 2 modèles, courbe de l'incertitude selon l'horizon et changement d'indicateur avec le clavier, tableaux « Voir les données » ;
- Page Zones 2050 : carte des 16 communes et détail d'une commune ;
- Parcours RGPD : politique de confidentialité, information cookies, effacement des données du navigateur, export des données et suppression de compte.

## 4. Obstacles & décisions

### Obstacles rencontrés

- Une ancienne version de l'appli a réécrit 1 ligne (255 au lieu de 256), réparé en relançant le calcul ;
- Les images avaient encore d'anciens textes (ancien `graphiques.py`), refaites ;
- Le verdict ne regardait pas le gel (Briançon, pomme de terre « viable » avec environ 27 jours de gel par an) ;
- Quelques jours sans valeur dans l'API (surtout Montpellier et Brest) ;
- Côté DATA : la règle de verdict a été réécrite trois fois (`j4.3-verdict-gel`, `j4.4-marge-sigma`, puis `j4.5-seuils-calibres`) avant d'avoir des seuils justifiés pour chaque culture ;
- Côté DEV :
  - Le script des courbes était chargé deux fois dans la page résultat, ce qui provoquait l'erreur « Canvas is already in use » à chaque clic, corrigé en le chargeant une seule fois ;
  - L'enveloppe du graphique était appelée deux fois dans `resultat.html` après la fusion de deux versions (identifiants en double, courbe vide, 6 tests en échec), corrigé en gardant un seul appel ;
  - L'archive remise pour l'évaluation contenait le fichier `.env` (mot de passe de la base et `SECRET_KEY`), alors que notre journal décrit un audit des secrets ; le fichier était bien exclu de Git, mais il partait avec le zip du dossier de travail ;
  - Les pages d'inscription et de connexion promettaient de « retrouver vos analyses » et citaient des « conditions d'utilisation » qui n'existent pas ;
  - Trois fichiers `.patch` avaient été commités par erreur ; ils ont été vérifiés un par un avant d'être supprimés ;
  - Avec la règle finale, 4 tests qui vérifiaient l'ancienne règle échouaient : ils ont été adaptés par DEV puis validés par DATA ;
  - Le test utilisateur du 08/12 n'a pas atteint son critère de réussite (3 tâches sur 5) : verdict et sélecteur d'indicateur pas assez visibles ;
  - Le nouveau filtre d'affichage des nombres n'était pas connu des tests qui affichent un template sans l'application Flask (35 tests en échec) : il a été placé dans un fichier à part (`app/filtres.py`) pour être importé par l'application et par les tests.

### Décisions prises

- Le verdict est le pire de 3 critères, avec des seuils propres à chaque culture ; seul le manque de chaleur peut rendre une culture « non viable », le stress thermique et le gel la rendent au plus « menacée » ;
- Les seuils affichés à l'utilisateur sont lus dans le module de calcul de DATA, pour qu'ils soient toujours ceux qui ont servi au verdict ;
- Une seule version de calcul écrit dans la base partagée à la fois ;
- La table de faits ne contient aucune donnée personnelle (`id_utilisateur` NULL, session vide), seule `Utilisateur` en a ;
- On parle de fourchette (2 modèles) et de projection, pas de prévision ;
- Côté DEV :
  - La couleur n'est jamais le seul moyen de comprendre un graphique (formes, traits et pointillés différents), et chaque graphique a un équivalent en tableau ;
  - Une seule enveloppe de graphique dans `resultat.html`, qui fournit tous les identifiants lus par le JavaScript ; personne n'ajoute de second bloc de graphique sans prévenir ;
  - La police Inter est hébergée sur notre serveur (pas de Google Fonts) pour ne pas transmettre l'adresse IP des visiteurs ;
  - Pas de bandeau accepter/refuser pour les cookies, car seuls des cookies strictement nécessaires sont utilisés (session, et « se souvenir de moi » si la case est cochée) ; une information visible dans le pied de page suffit ;
  - « Effacer mes données » vide la session du navigateur, car il n'y a rien d'autre à effacer côté base ; supprimer un compte supprime la ligne de `Utilisateur` (e-mail, mot de passe haché, consentement), avec confirmation par mot de passe ;
  - L'archive de rendu se crée avec `git archive`, qui n'emporte ni le fichier `.env` ni le dossier `.git` ;
  - Le message technique « Résultats récupérés depuis la base de données » est retiré : il n'apportait rien à l'utilisateur ; le cache reste vérifié par les tests ;
  - La page Assistance est retirée (doublon avec la FAQ et la page Contact) ; une adresse e-mail propre au projet est utilisée pour le contact, plutôt qu'une adresse personnelle.

## 5. Indicateurs

- **Avancement par rapport aux objectifs du sprint :** DATA : tout ce qui était prévu est fait, y compris la règle de verdict finale et le décalage des zones 2050. DEV : J4.1, J4.2 et J4.3 réalisés (comptes, sécurité, comparaison des modèles, graphiques accessibles avec Lighthouse Accessibilité à 100, RGPD, page Zones 2050, intégration de la règle finale, finitions et pages d'information) ; version finale déployée et vérifiée en ligne le 17/12/2026 ; démonstration prête sur la version en ligne.
- **Tests :** suite `pytest` dans `tests/` : 489 tests, tous passent (exécution du 17/12/2026).
- **Accessibilité :** Lighthouse, catégorie Accessibilité, page résultat : 100 en desktop et 100 en mobile (pas de score « avant » mesuré en accessibilité ; SEO à 91 avant le J4.2).
- **🌱 Usage IA sur le sprint : ≈ 268 000 tokens côté DATA, dont ≈ 238 000 estimés pour Alaeddine (journal IA, mots × 1,3, Claude uniquement) et 29 786 mesurés pour Romaric (Claude Haiku 4.5 via Chatbox, relevés de l'interface, pouvant inclure du « cached » et des appels save_memory). L'usage de Romaric sur claude.ai (tests, procédure Git, documentation DATA) n'est pas mesurable et n'est pas compté. Ce sont des ordres de grandeur, pas un relevé de l'outil. Côté DEV : voir les journaux IA individuels (non mesurable).

## 6. Plan du prochain sprint (J5)

### Priorités

- J5.1 (S01) : mise en production finale sur AlwaysData, testée depuis une machine qui n'est pas la nôtre ; code documenté et jeux d'essais ;
- J5.2 (S02) : rapport final, guide d'utilisation, journal IA finalisé avec la synthèse d'empreinte CO2e, démo répétée au moins une fois en entier ;
- J5.3 (S03) : soutenance (présentation, démo en direct, questions individuelles) et tag `jalon-5`.

### Répartition DEV / DATA

**DEV :**

- Mise en production finale et procédure de déploiement écrite dans le rapport (base : le README) ;
- Guide d'utilisation ;
- Documentation du code et jeux d'essais applicatifs ;
- Corrections issues du test utilisateur du 08/12 : verdict mis en évidence en haut de la page résultat (titre, mot et icône), sélecteur d'indicateur en onglets juste au-dessus du graphique, phrase « Lecture » qui dit clairement que la zone colorée est l'écart entre les modèles, page « Mentions légales » (obligation légale).

**DATA :**

- Documentation du modèle de données, des requêtes et des indicateurs ;
- Jeux d'essais des données ;
- Synthèse RGPD et visualisations finalisées.

## 7. Point d'équipe

### Ce qui a bien marché

- Contrat d'interface commun et identifiants du DOM convenus à l'avance entre DEV (la page, le JavaScript des courbes et l'accessibilité) ;
- Tests qui détectent vite les régressions, y compris lors du changement de règle de verdict ;
- Confirmation par DATA de l'absence de donnée personnelle dans `Fact_Indicateur` avant d'écrire la politique de confidentialité ;
- Validation par DATA des tests adaptés à la règle finale, et 4 couples de démo choisis ensemble ;
- Côté DATA : les contrôles en base ont permis de repérer vite l'ancienne ligne et les images périmées.

### À améliorer

- Désigner un seul responsable de `resultat.html` pour éviter les fusions qui dupliquent un bloc ;
- Ne jamais zipper le dossier de travail pour un rendu, mais créer l'archive depuis Git ;
- Ne jamais commiter de fichier de travail (patch, export) : vérifier `git status` avant chaque commit ;
- Côté DATA : prévenir avant d'écrire dans la base partagée, pour avoir une seule version de calcul à la fois.
