# 🔁 Revue de sprint — Équipe 01 — Sprint n° 2

- **Période :** du 30/11/2026 au 20/12/2026 (S49 à S51, jalons 4.1 à 4.3)
- **Version déployée :** `[à compléter]`
- **Contrat d'interface DEV ↔ DATA :** v1.8, daté du `[date à compléter]`
- **Présents :** Boussaidi Malik, Dhali Afnanmasud, El Aidous Amine, Elghomari-Jabeur Alaeddine, Lin Romaric

## 1. Objectifs prévus pour ce sprint

- J4.1 (S49) : enrichir et fiabiliser, avec plusieurs indicateurs (GDD, stress thermique, bilan hydrique P − ET0) et une appli qui ne plante pas quand l'API répond mal.
- J4.2 (S50) : restituer, avec des graphiques (courbes, cartes) qui se comprennent sans explication orale, un contrôle qualité des données et l'incertitude (comparer 2 modèles).
- J4.3 (S51) : effet « waouh » avec le décalage des zones de culture d'ici 2050 (bonus) et les mesures RGPD (anonymisation, consentement, effacement).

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
    - Test « sans explication orale » réalisé avec des personnes extérieures à l'équipe le 08/12, avec fiche d'observation `[synthèse des résultats à compléter]`.
  - J4.3 :
    - RGPD côté application : page « Politique de confidentialité » complète (données conservées, finalités, durées, cookies, services tiers, droits), validée avec DATA ; consentement obligatoire à l'inscription (case non précochée, contrôlée côté serveur, date enregistrée) ; information sur les cookies dans le pied de page de chaque page (cookies strictement nécessaires, donc sans bandeau) ; bouton « Effacer mes données » pour un visiteur (route en POST avec jeton CSRF) ; suppression de compte depuis « Mon compte » (mot de passe et case de confirmation obligatoires, déconnexion, cookie « se souvenir de moi » effacé) ;
    - Textes corrigés sur les pages d'inscription et de connexion : elles ne promettent plus de « retrouver vos analyses » ni de « conditions d'utilisation » inexistantes ;
    - Tests automatisés RGPD : consentement, information cookies, effacement du visiteur, suppression de compte, parcours complet de bout en bout, politique de confidentialité couvrant chaque donnée de la table `Utilisateur`, aucun lien mort, jeton CSRF sur chaque formulaire ;
    - Vérification en SQL sur AlwaysData après déploiement : compte supprimé, aucune ligne de `Fact_Indicateur` liée à un utilisateur, clé étrangère en `ON DELETE SET NULL` `[à confirmer avec les résultats des requêtes]` ;
    - changement du mot de passe de la base et de la `SECRET_KEY` après la remise d'une archive contenant le fichier `.env`
    - `[à compléter : page des zones de culture en 2050, finitions, scénario de démo, cache prérempli, déploiement et tag jalon-4]`.
- En cours / non fait :
  - `[à compléter : ce qui n'est pas terminé côté DEV à la date de la revue, par exemple la page des zones 2050 et la carte du décalage]`,

### 📊 Pôle DATA

- Fait :
  - J4.1 : Calcul de plusieurs indicateurs par commune (GDD, jours de gel, stress thermique, bilan hydrique), saison de culture ajoutée pour chaque culture, gestion des années et jours incomplets (version de calcul `j4.1-saison`).
  - J4.2 : Calcul des 256 combinaisons (16 communes × 4 cultures × 2 horizons × 2 modèles) écrites dans `Fact_Indicateur`, contrôle qualité (`controle_qualite.sql`, 5 requêtes), 8 graphiques (une courbe et une carte par culture) avec `donnees_j42.json` pour les DEV, RGPD de la table de faits (clé en `SET NULL`, plus aucune donnée perso dedans), relecture du contrat d'interface.
  - J4.3 : Nouvelle règle de verdict (le pire de 3 critères : chaleur, stress thermique, gel), 256 lignes recalculées en `j4.3-verdict-gel`, fonction `calculer_fourchette` pour comparer les 2 modèles, vue `Vue_Decalage_2050` (bonus) avec synthèse par culture et détail des communes qui changent, tests RGPD (0 donnée perso, consentement, effacement et anonymisation d'un compte), graphiques refaits avec la nouvelle règle, fichiers SQL et doc de conception RGPD mis à jour.
- En cours / non fait :
  - La règle de verdict v2 est encore provisoire, elle doit être validée par l'équipe,
  - `ENREGISTRER_FACT` est à 0 en ligne, à remettre à 1 au déploiement collectif puis relancer le contrôle des versions,
  - Carte du décalage 2050 (bonus visuel) pas faite.

### 👥 Intégration commune

- Les DEV lisent les résultats dans `Fact_Indicateur` (256 lignes en `j4.3-verdict-gel`) et peuvent utiliser la vue `Vue_Decalage_2050`.

- Le parcours de bout en bout, est disponible sur la version en ligne :
1. L'utilisateur choisit une commune, une culture et un horizon sur le tableau de bord ;
2. L'application interroge Open-Meteo pour les 2 modèles climatiques (MRI et CMCC) et l'horizon choisi, ainsi que pour l'horizon de référence ;
3. Les séries sont mises au format du contrat d'interface et envoyées au module de calcul de DATA, qui renvoie les indicateurs et le verdict pour chaque modèle ;
4. `calculer_fourchette` compare les modèles et donne, par indicateur, le minimum, le maximum et le repère MRI ;
5. Les résultats sont écrits dans `Fact_Indicateur` quand `ENREGISTRER_FACT=1` (encore à 0 en ligne, voir plus haut), sans aucune donnée personnelle ;
6. La page résultat affiche les indicateurs, le verdict, la fourchette entre modèles, la courbe de l'incertitude selon l'horizon, la comparaison par horizon, les tableaux de données équivalents aux graphiques et le graphique climatique mensuel ;
7. Le visiteur peut effacer les données de son navigateur, et l'utilisateur connecté peut supprimer son compte depuis « Mon compte ».
- `[à compléter : ce qui marche de bout en bout pour les zones 2050 et pour la démo en ligne]`

## 3. Démonstration

### Ce qui a été montré `[à confirmer après la revue]`

- Accès au site déployé sur AlwaysData ;
- Choix d'une commune, d'une culture et d'un horizon, puis résultat avec indicateurs et verdict ;
- Fourchette entre les 2 modèles, courbe de l'incertitude selon l'horizon et changement d'indicateur avec le clavier ;
- Tableaux « Voir les données » équivalents aux graphiques ;
- Parcours RGPD : politique de confidentialité, information cookies, effacement des données du navigateur, suppression de compte ;
- `[à compléter : zones de culture en 2050 si elles sont prêtes]`.

### Retour / remarques : `[à compléter après la revue]`

## 4. Obstacles & décisions

### Obstacles rencontrés

- Une ancienne version de l'appli a réécrit 1 ligne (255 au lieu de 256), réparé en relançant le calcul,
- Les images avaient encore d'anciens textes (ancien `graphiques.py`), refaites,
- Le verdict ne regardait pas le gel (Briançon, pomme de terre « viable » avec environ 27 jours de gel par an),
- Quelques jours sans valeur dans l'API (surtout Montpellier et Brest),
- Côté DEV : 
  - Le script des courbes était chargé deux fois dans la page résultat, ce qui provoquait l'erreur « Canvas is already in use » à chaque clic, corrigé en le chargeant une seule fois,
  - L'enveloppe du graphique était appelée deux fois dans `resultat.html` après la fusion de deux versions (identifiants en double, courbe vide, 6 tests en échec), corrigé en gardant un seul appel,
  - L'archive remise pour l'évaluation contenait le fichier `.env` (mot de passe de la base et `SECRET_KEY`), alors que notre journal décrit un audit des secrets ; le fichier était bien exclu de Git, mais il partait avec le zip du dossier de travail,
  - Ces pages d'inscription et de connexion promettaient de « retrouver vos analyses » et citaient des « conditions d'utilisation » qui n'existent pas.

### Décisions prises

- Le verdict est le pire de 3 critères, et le gel rend une culture « menacée » au maximum (jamais « non viable »),
- Une seule version de calcul écrit dans la base partagée à la fois,
- La table de faits ne contient aucune donnée perso (`id_utilisateur` NULL, session vide), seule `Utilisateur` en a,
- On parle de fourchette (2 modèles) et pas de prévision,
- Côté DEV : 
  - La couleur n'est jamais le seul moyen de comprendre un graphique (formes, traits et pointillés différents), et chaque graphique a un équivalent en tableau,
  - Une seule enveloppe de graphique dans `resultat.html`, qui fournit tous les identifiants lus par le JavaScript ; personne n'ajoute de second bloc de graphique sans prévenir,
  - La police Inter est hébergée sur notre serveur (pas de Google Fonts) pour ne pas transmettre l'adresse IP des visiteurs,
  - Pas de bandeau accepter/refuser pour les cookies, car seuls des cookies strictement nécessaires sont utilisés (session, et « se souvenir de moi » si la case est cochée) ; une information visible dans le pied de page suffit,
  - « Effacer mes données » vide la session du navigateur, car il n'y a rien d'autre à effacer côté base ; supprimer un compte supprime la ligne de `Utilisateur` (e-mail, mot de passe haché, consentement), avec confirmation par mot de passe,
  - L'archive de rendu se crée avec `git archive`, qui n'emporte ni le fichier `.env` ni le dossier `.git`.

## 5. Indicateurs

- **Avancement par rapport aux objectifs du sprint :** DATA : tout ce qui était prévu est fait, il reste la validation de la règle par l'équipe. DEV : J4.1 et J4.2 réalisés (comptes, sécurité, comparaison des modèles, graphiques accessibles, Lighthouse Accessibilité à 100), J4.3 : RGPD applicatif réalisé, `[à compléter : zones 2050, finitions, démo et déploiement]`.
- **Tests :** suite `pytest` dans `tests/` : `[nombre]` tests, tous passent (exécution du `[date]`) `[à remplacer par le résultat de pytest -q le jour de la revue]`.
- **Accessibilité** : Lighthouse, catégorie Accessibilité, page résultat : 100 en desktop et 100 en mobile `[score « avant » à rappeler]`.
- **🌱Usage IA sur le sprint :** ≈ 96 000 tokens côté DATA (estimation d'après le journal IA) `[à remplacer par le vrai chiffre / budget restant]`. Côté DEV : voir les journaux IA individuels ; les tokens ne sont pas mesurables dans notre usage et sont indiqués comme `non mesurable`.

## 6. Plan du prochain sprint

### Priorités

- Valider la règle de verdict
- Remettre `ENREGISTRER_FACT` à 1 et relancer le contrôle des versions
- Changer le mot de passe de la base et la `SECRET_KEY` si ce n'est pas déjà fait
- Vérifier en ligne que le fichier de police `.woff2` est bien servi
- Finir la carte du décalage 2050 si le temps le permet, `[à compléter avec l'équipe]`

### Répartition DEV / DATA 

**DEV :**

- Déploiement collectif avec `ENREGISTRER_FACT=1`
- Finitions et tests de la démo en ligne depuis une autre machine
- Mise à jour du README
- Maintien et complément des tests
- Tenue du journal IA dans le dépôt `[à compléter avec l'équipe]`

**DATA :**

- Validation de la règle de verdict avec l'équipe
- Relance du contrôle des versions
- Fichiers SQL et documentation de conception RGPD à jour `[à compléter avec l'équipe]`.

## 7. Point d'équipe

### Ce qui a bien marché

- Contrat d'interface commun et identifiants du DOM convenus à l'avance entre DEV (la page, le JavaScript des courbes et l'accessibilité)
- Tests qui détectent vite les régressions 
- Confirmation par DATA de l'absence de donnée personnelle dans `Fact_Indicateur` avant d'écrire la politique de confidentialité, 
- `[à compléter avec l'équipe]` (côté DATA : les contrôles en base ont permis de repérer vite l'ancienne ligne et les images périmées)

### À améliorer

- Désigner un seul responsable de `resultat.html` pour éviter les fusions qui dupliquent un bloc 
- Ne jamais zipper le dossier de travail pour un rendu mais créer l'archive depuis Git
- Tenir le journal IA dans le dépôt au fil de l'eau
- `[à compléter avec l'équipe]` (côté DATA : prévenir avant d'écrire dans la base partagée, pour avoir une seule version de calcul à la fois)
