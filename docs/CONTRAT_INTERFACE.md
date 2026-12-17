# Contrat d'interface DEV ⇄ DATA : SAÉ 3.01 (Climat & Cultures)

**Version :** 2.0
**Date :** 17/12/2026
**Jalon :** Jalon 2 (Semaine 41, mis à jour en S45), complété en Jalon 3 (S47) pour l'intégration, puis en Jalon 4.1 (S49) et 4.2 (S50), puis 4.3 (S51)
**Format retenu :** JSON ➔ JSON
**Statut :** règle de verdict finale (`j4.5-seuils-calibres`) validée par DATA et intégrée par DEV ; export J4.3 réel intégré (64 couples commune/culture).

### Historique des versions

| Version | Date | Changements |
|---|---|---|
| 1.0 | 25/09/2026 | Flux entrant DEV ➔ DATA (séries météo et identifiants). |
| 1.1 | 06/11/2026 | Ajout du champ d'entrée optionnel `latitude` (bilan hydrique). Ajout du flux sortant DATA ➔ DEV (section 3), des règles de calcul partagées (section 4) et des erreurs (section 5). Précision : `id_utilisateur` est un entier. |
| 1.2 | 20/11/2026 | Préparation de l'intégration (J3). `id_session` toujours transmis par DEV, même pour un utilisateur connecté (2.3). Période d'un horizon lue dans `Dim_Temps` et `latitude` lue dans `Dim_Commune` (2.4). Correspondance des variables Open-Meteo → contrat (2.5). Ordre d'appel du module et écriture en base côté DEV (3.4). |
| 1.3 | 20/11/2026 | Décision d'équipe sur la fenêtre de calcul (4.1) : année entière en J3, puis saison de chaque culture à partir de J4 (une période semis → récolte par culture, colonnes `mois_debut` / `mois_fin` dans `Dim_Culture`). Mois à sourcer par DATA. |
| 1.4 | 24/11/2026 | Mise en œuvre de la saison de culture (4.1) : mois sourcés pour chaque culture, colonnes `mois_debut`, `mois_fin` et `source_saison` dans `Dim_Culture`. Les valeurs de référence changent (voir 4.1). |
| 1.5 | 29/11/2026 | Sortie DATA : ajout de `version_calcul` (3.1). Les champs `version_calcul`, `serie_incomplete`, `nb_annees`, `nb_annees_incompletes` et `nb_jours_ignores` sont aussi écrits dans `Fact_Indicateur` (3.3). Règle de réutilisation d'un résultat déjà enregistré (3.5). |
| 1.6 | 30/11/2026 | Sortie DATA : ajout de `mois_debut` et `mois_fin` (saison utilisée pour le calcul, `null` si année entière), pour afficher la période sur la page résultat (3.1). `creation_bdd.sql` aligné sur la base : colonne `temperature_plafond` de `Dim_Culture` (4.1). |
| 1.7 | 30/11/2026 | La session sort du grain de `Fact_Indicateur` (retour du prof, jalon 2) : la contrainte devient `uq_fait_grain` sur (commune, culture, horizon, modèle). Une ligne est partagée entre tous les visiteurs. Règle 2.3 et écriture en base (3.3) mises à jour. Anciens doublons de test supprimés en base. |
| 1.8 | 01/12/2026 | Décision RGPD sur la ligne partagée (2.3, 3.3) : DEV n'écrit plus aucune identité dans `Fact_Indicateur`. `id_session` et `id_utilisateur` sont neutralisés (`''` et `NULL`) avant `ecrire_fact` ; la table ne contient plus aucune donnée personnelle. Les deux champs restent dans le payload d'entrée (inchangé). À faire côté DATA : clé étrangère, nettoyage des anciennes lignes, requêtes RGPD (2.3). |
| 1.9 | 03/12/2026 | Comparaison de plusieurs modèles climatiques (J4.2). DEV appelle le module une fois par modèle de `MODELES_COMPARES` (MRI repère, CMCC) et pour chaque horizon de `Dim_Temps` ; un modèle en échec n'empêche pas les autres (3.4). Les nombres relus dans `Fact_Indicateur` sont convertis en `float` (3.5). Une seule version du calcul doit écrire dans la base partagée (3.5). Nouvelle fonction DATA `calculer_fourchette` : min, max et repère par indicateur (3.6). Variables envoyées à la page résultat : annexe A (DEV uniquement). |
| 1.10 | 10/12/2026 | Ajout du flux DATA ➔ DEV pour le décalage des zones de culture à l’horizon 2050 (section 3.7) : export JSON, verdicts par modèle, évolution globale, fourchettes et qualité des données. |
| 2.0 | 17/12/2026 | Règle de verdict finale de DATA (`version_calcul` = `j4.5-seuils-calibres`, section 4.2) : seuils de stress et de gel propres à chaque culture, calibrés sur les zones de production ; seul le manque de chaleur (GDD) peut rendre une culture non viable. Nouveau champ de sortie `gdd_ecart_type` (3.1). Base recalculée (256 lignes) et export J4.3 régénéré avec `verdict_provisoire` à `false` (3.7). Annexe A : ajout de `seuils`, retrait de `resultat_reutilise`. |

---

## 1. Objet du document

Ce contrat d'interface fixe le format standard des échanges de données structurées en **JSON** entre le pôle **DEV** (client API Open-Meteo & back-end Flask) et le pôle **DATA** (module de calcul d'indicateurs & alimentation de la base de données).

Le module de calcul est la fonction `calculer_indicateurs(payload)` du fichier `calcul_indicateurs.py` : elle reçoit le JSON de la section 2 sous forme de dictionnaire Python et renvoie le dictionnaire de la section 3. Depuis la v1.9, le même fichier fournit `calculer_fourchette(resultats)`, qui compare les résultats de plusieurs modèles climatiques (section 3.6).

---

## 2. Flux entrant : séries météo et paramètres (DEV ➔ DATA)

Le pôle DEV transmet au pôle DATA un objet JSON unique contenant le contexte d'analyse ainsi que la série météo journalière.

### 2.1 Spécification de la structure d'entrée

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| `id_commune` | `int` | oui | Identifiant interne de la commune, clé étrangère vers `Dim_Commune`. |
| `code_insee` | `string` | non | Code INSEE officiel de la commune (information, non utilisé par le calcul). |
| `id_culture` | `int` | oui | Identifiant de la culture, clé étrangère vers `Dim_Culture`. |
| `id_temps` | `int` | oui | Identifiant de l'horizon temporel, clé étrangère vers `Dim_Temps`. |
| `id_modele` | `int` | oui | Identifiant du modèle climatique, clé étrangère vers `Dim_Modele`. |
| `id_session` | `string` | oui (côté DEV) | Identifiant de session (`sess_` + uuid), créé à la première visite et rangé dans la session Flask. **Toujours transmis par DEV, y compris pour un utilisateur connecté** (voir 2.3). Le module l'accepte absent, mais DEV ne doit jamais l'omettre. |
| `id_utilisateur` | `int` ou `null` | non | Identifiant du compte connecté, clé étrangère vers `Utilisateur`. `null` pour une session anonyme. **Entier, jamais une chaîne.** |
| `latitude` | `float` ou `null` | oui (côté DEV) | Latitude de la commune en degrés (entre −90 et 90). **Toujours remplie par DEV à partir de `Dim_Commune`** (voir 2.4). **Nécessaire au bilan hydrique** : sans elle, `bilan_hydrique_mm` vaut `null`, sans erreur. |
| `series` | `array` | oui | Liste non vide des mesures météo quotidiennes (ci-dessous). |

Chaque élément de `series` :

| Champ | Type | Description |
|---|---|---|
| `date` | `string` | Date au format `YYYY-MM-DD`. Unique dans la série. |
| `t_min` | `float` ou `null` | Température minimale du jour, en °C. |
| `t_max` | `float` ou `null` | Température maximale du jour, en °C. |
| `t_moy` | `float` ou `null` | Température moyenne du jour, en °C (transmise par l'API, **non utilisée** par le calcul). |
| `precip` | `float` ou `null` | Cumul quotidien des précipitations, en mm. |

Règles :
- Les températures sont en **°C** et les précipitations en **mm**.
- Une valeur absente de l'API est transmise à `null` : DEV n'invente jamais de valeur.
- La série couvre **toutes les années de l'horizon choisi**, en années civiles complètes (un horizon fait environ 10 ans, bornes incluses, soit 11 années civiles). La période exacte est fixée par `Dim_Temps` (voir 2.4).

### 2.2 Exemple de payload entrant

```json
{
  "id_commune": 13,
  "code_insee": "31555",
  "id_culture": 1,
  "id_temps": 2,
  "id_modele": 1,
  "id_session": "sess_8f92a",
  "id_utilisateur": null,
  "latitude": 43.60,
  "series": [
    {
      "date": "2049-05-15",
      "t_min": 8.5,
      "t_max": 22.1,
      "t_moy": 15.3,
      "precip": 4.2
    }
  ]
}
```

### 2.3 Règle d'identité : `id_session` toujours transmis

DEV envoie toujours un `id_session`, que le visiteur soit anonyme ou connecté. `id_utilisateur` s'y ajoute quand un compte est connecté.

| Visiteur | `id_session` | `id_utilisateur` |
|---|---|---|
| Anonyme | `"sess_…"` | `null` |
| Connecté | `"sess_…"` | id du compte (`int`) |

**Depuis la v1.7, la session ne fait plus partie de la clé.** La contrainte `uq_fait_grain` de `Fact_Indicateur` porte sur commune, culture, horizon et modèle. Le résultat d'un calcul est le même pour tous les visiteurs : une ligne par combinaison, recalculée sur place (`ON DUPLICATE KEY UPDATE`). La base ne grossit donc plus à chaque visite. DEV ne doit **pas** s'en servir pour retrouver une ligne.

**Aucune identité dans la table partagée (v1.8).** Depuis la v1.8, DEV n'écrit plus ni `id_session` ni `id_utilisateur` dans `Fact_Indicateur` : il les remplace par `''` et `NULL` juste avant d'appeler `ecrire_fact`. Les deux champs restent dans le payload d'entrée (le contrat entrant ne change pas) ; DEV continue de renouveler `id_session` à la connexion et à la déconnexion, uniquement pour protéger la session (fixation de session). Le résultat étant le même pour tous les visiteurs, conserver l'identité du demandeur n'avait aucune finalité.

**Décision RGPD (v1.8).** `id_utilisateur` avait un `ON DELETE CASCADE` : comme la ligne est partagée, supprimer un compte aurait effacé une ligne utilisée par d'autres. Décision : ne plus écrire l'identité (ci-dessus). `Fact_Indicateur` ne contient donc plus aucune donnée personnelle ; la seule table qui en contient est `Utilisateur`.

**Côté DATA (v1.8) :**

1. **Fait le 01/12/2026.** Clé étrangère `id_utilisateur` remplacée par `ON DELETE SET NULL` (choix retenu plutôt que de retirer la colonne), dans la base (vérifié en ligne) et dans `creation_bdd.sql`.
2. **Fait le 01/12/2026.** Lignes existantes nettoyées : `id_utilisateur` à `NULL` et `id_session` à `''`, **sauf** la ligne de référence `sample_export_s42` (marqueur des tests et de la purge). Vérifié : 0 ligne avec une donnée personnelle.
3. **(S51)** Revoir les requêtes RGPD : l'accès, l'effacement et l'anonymisation par `id_utilisateur` (R1 à R3) ne concernent plus `Fact_Indicateur` ; la purge des sessions anonymes (R4, §5.4 de la conception RGPD) n'a plus d'objet pour des données personnelles.
4. **(S51)** Mettre à jour le document de conception RGPD (inventaire des données, principes, mesures, droits des personnes). Il mentionne encore bcrypt : le code utilise le hachage de `werkzeug`.
5. Un historique « Mes recherches » par utilisateur, si l'équipe le garde, passera par une table séparée (compte, résultat, date) avec suppression en cascade sur cette table uniquement.

L'identifiant est créé à la première visite (`"sess_" + uuid4().hex`), rangé dans la session Flask (cookie signé avec `SECRET_KEY`) et réutilisé ensuite. En production, `SECRET_KEY` doit être définie dans les variables d'environnement : avec la valeur par défaut, un cookie de session pourrait être falsifié.

### 2.4 Données lues en base par DEV avant l'appel à l'API

Rien n'est écrit en dur dans le code : DEV lit les dimensions à partir des identifiants choisis par l'utilisateur.

| Donnée | Lue dans | Utilisation |
|---|---|---|
| Période de l'horizon | `Dim_Temps.annee_debut` et `Dim_Temps.annee_fin` | `start_date` = 1er janvier de `annee_debut`, `end_date` = 31 décembre de `annee_fin`. Exemple : horizon 2050 (2040-2050) → `2040-01-01` à `2050-12-31`. |
| Coordonnées | `Dim_Commune.latitude` et `Dim_Commune.longitude` | Paramètres de l'appel Open-Meteo ; la `latitude` est aussi recopiée dans le payload. |
| Modèle climatique | `Dim_Modele.code_api` | Paramètre `models` de l'appel Open-Meteo (un modèle par appel). |

Si DATA modifie les années d'un horizon dans `Dim_Temps`, l'application suit sans changer de code.

### 2.5 Correspondance des variables Open-Meteo → contrat

DEV demande les 4 variables en un seul appel (paramètre `daily`) et renomme les tableaux de la réponse selon cette table. Elle correspond à `CHAMPS_CONTRAT` dans `app/services/openmeteo_client.py`.

| Variable Open-Meteo (`daily`) | Champ du contrat | Unité |
|---|---|---|
| `time` | `date` | `YYYY-MM-DD` |
| `temperature_2m_min` | `t_min` | °C |
| `temperature_2m_max` | `t_max` | °C |
| `temperature_2m_mean` | `t_moy` | °C |
| `precipitation_sum` | `precip` | mm |

Les tableaux de `daily` sont parallèles : l'élément `i` de chaque variable correspond à la date `time[i]`. Une valeur absente ou un tableau trop court donne `null`, jamais `0`.

---

## 3. Flux sortant : indicateurs calculés (DATA ➔ DEV)

Le module de calcul renvoie un objet JSON unique. Les valeurs de gel, de stress thermique et de GDD sont des **moyennes par an** sur la série reçue (arrondies à 0,1).

### 3.1 Spécification de la structure de sortie

| Champ | Type | Description |
|---|---|---|
| `id_commune`, `id_culture`, `id_temps`, `id_modele` | `int` | Repris à l'identique de l'entrée. |
| `id_session` | `string` ou `null` | Repris de l'entrée. Toujours renseigné en pratique, mais toujours `''` en base (voir 2.3). |
| `id_utilisateur` | `int` ou `null` | Repris de l'entrée. |
| `jours_gel` | `float` | Nombre moyen de jours par an où `t_min` est strictement inférieure au `seuil_gel` de la culture. |
| `gdd` | `float` | Cumul moyen annuel de degrés-jours de croissance (méthode plafonnée, base et plafond de la culture). |
| `jours_stress_thermique` | `float` | Nombre moyen de jours par an où `t_max` est supérieure ou égale au `seuil_stress_thermique` de la culture. |
| `bilan_hydrique_mm` | `float` ou `null` | Précipitations moins ET0 (Hargreaves), en mm par an. `null` si `latitude` est absente. |
| `id_verdict` | `int` | Clé vers `Dim_Verdict` : 1 = viable, 2 = menacee, 3 = non_viable. |
| `verdict` | `string` | Libellé : `viable`, `menacee` ou `non_viable`. |
| `nb_annees` | `int` | Nombre d'années retenues dans la moyenne. |
| `nb_annees_incompletes` | `int` | Nombre d'années exclues car trop incomplètes (moins de 90 % des jours attendus). |
| `serie_incomplete` | `bool` | `true` si aucune année n'est complète : le calcul porte alors sur les données disponibles. |
| `nb_jours_ignores` | `int` | Nombre de jours écartés (valeur manquante ou incohérente). |
| `version_calcul` | `string` | Version de la méthode de calcul, définie par la constante `VERSION_CALCUL` du module (valeur actuelle : `"j4.5-seuils-calibres"`). Versions précédentes : `"j3-annee"` (année entière), `"j4.1-saison"` (saison de culture), `"j4.3-verdict-gel"` et `"j4.4-marge-sigma"` (règles de verdict intermédiaires). |
| `gdd_ecart_type` | `float` ou `null` | Écart-type du GDD annuel entre les années retenues (v2.0), utilisé par le verdict (4.2). `null` s'il n'y a qu'une année. Pas écrit dans `Fact_Indicateur`. |
| `mois_debut`, `mois_fin` | `int` ou `null` | Saison utilisée pour le calcul (mois de 1 à 12, inclus), reprise de `Dim_Culture`. `null` et `null` si le calcul porte sur l'année entière (colza). Pas écrits dans `Fact_Indicateur` : la saison dépend de la culture. |

### 3.2 Exemple de payload sortant

Résultat obtenu sur `sample_data_13.json` (Toulouse, maïs, année 2010, sans latitude), avec la saison du maïs (avril à octobre) :

```json
{
  "id_commune": 13,
  "id_culture": 1,
  "id_temps": 1,
  "id_modele": 1,
  "id_session": "sample_export_s42",
  "id_utilisateur": null,
  "jours_gel": 0.0,
  "gdd": 2661.9,
  "jours_stress_thermique": 11.0,
  "bilan_hydrique_mm": null,
  "id_verdict": 1,
  "verdict": "viable",
  "nb_annees": 1,
  "nb_annees_incompletes": 0,
  "serie_incomplete": false,
  "nb_jours_ignores": 0,
  "version_calcul": "j4.5-seuils-calibres",
  "gdd_ecart_type": null,
  "mois_debut": 4,
  "mois_fin": 10
}
```

(Les indicateurs sont les mêmes depuis la version `j4.1-saison` : seule la règle de verdict a changé. Avec l'année entière, version `j3-annee`, le même échantillon donnait 20 jours de gel et un GDD de 3136,9.)

### 3.3 Écriture en base

Le résultat est écrit dans `Fact_Indicateur` par la fonction `ecrire_fact(conn, resultat)` (requête préparée, `INSERT … ON DUPLICATE KEY UPDATE` sur la contrainte `uq_fait_grain` : commune, culture, horizon, modèle). Elle écrit aussi `version_calcul`, `serie_incomplete`, `nb_annees`, `nb_annees_incompletes` et `nb_jours_ignores` (colonnes ajoutées à `Fact_Indicateur` par `ALTER TABLE`, jamais en relançant `creation_bdd.sql`). Les séries météo brutes ne sont **jamais** stockées dans le datamart. Depuis la v1.8, DEV neutralise `id_session` (`''`) et `id_utilisateur` (`NULL`) avant l'appel (2.3) : la ligne ne contient aucune donnée personnelle.

### 3.4 Ordre d'appel côté DEV (route `/analyse/resultat`)

Depuis la v1.9, la page compare plusieurs modèles climatiques sur **tous les horizons** de `Dim_Temps` (les courbes d'évolution en ont besoin), puis détaille l'horizon choisi par l'utilisateur.

**Modèles comparés :** la constante `MODELES_COMPARES` de `app/blueprints/analyse/routes.py` contient les `id_modele` à comparer : `[1, 2]`, soit MRI_AGCM3_2_S puis CMCC_CM2_VHR4. **Le premier de la liste est le modèle repère.** Pour ajouter un modèle, DATA l'insère dans `Dim_Modele`, puis DEV ajoute son `id_modele` à la liste.

La route enchaîne toujours les étapes dans cet ordre :

1. **Vérifier les choix** de l'utilisateur (commune, culture, horizon) en base, avant tout appel à Open-Meteo.
2. **Pour chaque horizon** de `Dim_Temps` (du plus ancien au plus récent), et **pour chaque modèle** de `MODELES_COMPARES` :
   1. relire le résultat dans `Fact_Indicateur` s'il existe (règle 3.5) ;
   2. sinon, **construire le payload** de la section 2 (`construire_payload`, avec le cache Open-Meteo), **calculer** (`calculer_indicateurs`), puis **écrire en base** (`ecrire_fact`, seulement si le calcul a réussi).
3. **Comparer les modèles** de chaque horizon : `calculer_fourchette(resultats, id_modele_repere=MODELES_COMPARES[0])` sur les modèles qui ont répondu (section 3.6).
4. **Afficher** l'horizon choisi : indicateurs et verdict du modèle principal, fourchette, valeurs de chaque modèle, et courbes de tous les horizons (variables de l'annexe A), avec la source Open-Meteo et l'avertissement sur les projections.

**Modèle principal :** le repère s'il a répondu, sinon le premier modèle disponible dans l'ordre de `MODELES_COMPARES`. Il fournit les indicateurs détaillés, le verdict principal et le graphique des séries.

En cas d'erreur :

| Étape | Situation | Réaction de DEV |
|---|---|---|
| 1 | `ValueError` (commune, culture ou horizon inconnu) | Message clair et retour au formulaire. Aucun appel à Open-Meteo, rien n'est écrit en base. |
| 2 | Un modèle absent de `Dim_Modele` | Le modèle est compté comme en échec (« Modèle n° X »). Les autres continuent. |
| 2 | Un modèle en échec : `RuntimeError` (Open-Meteo indisponible, lent ou quota dépassé), `ValueError` du module (données insuffisantes) ou erreur inattendue | Erreur enregistrée dans les logs. Le modèle est noté dans `modeles_en_echec` ; les autres modèles continuent. Rien n'est écrit pour ce modèle. |
| 2 | Aucun modèle n'a répondu pour l'horizon **choisi** | Page de résultat avec un message d'erreur (HTTP 503) : le message du client Open-Meteo pour une `RuntimeError`, « données climatiques insuffisantes » pour une `ValueError`, sinon un message générique. |
| 2 | Aucun modèle n'a répondu pour un **autre** horizon | La page s'affiche ; cet horizon reste dans `par_horizon` avec `fourchette` à `null` (annexe A). |
| 2 | Erreur de base de données à l'écriture | Erreur enregistrée dans les logs, le résultat est quand même affiché. |
| 1 ou 2 | Erreur inattendue hors d'un modèle (base injoignable…) | Message générique (HTTP 503), jamais de page 500. |

**Connexion à passer à `ecrire_fact` :** l'application utilise Flask-SQLAlchemy, alors que `ecrire_fact` attend une connexion DB-API (requête avec `%s`, `conn.cursor()` et `conn.commit()`). DEV lui passe donc la connexion PyMySQL sous-jacente, et la referme toujours après usage :

```python
conn = db.engine.raw_connection()
try:
    ecrire_fact(conn, resultat)   # fait lui-même le commit
finally:
    conn.close()                  # rend la connexion au pool
```

### 3.5 Réutilisation d'un résultat déjà enregistré

DEV peut réutiliser une ligne de `Fact_Indicateur` au lieu de recalculer, **seulement si** `version_calcul` est égale à la constante `VERSION_CALCUL` du module. Sinon il recalcule. DEV importe la constante (`from calcul_indicateurs import VERSION_CALCUL`) et ne la recopie pas à la main. Les colonnes `serie_incomplete`, `nb_annees`, `nb_annees_incompletes` et `nb_jours_ignores` permettent de garder les avertissements sur la page résultat. Les anciennes lignes (`j3-annee`) ont ces colonnes vides et ne sont pas réutilisées.

Depuis la v1.9 :

- **Identifiants :** la ligne relue ne contient pas `id_commune`, `id_culture`, `id_temps` et `id_modele`. DEV les ajoute avant d'appeler `calculer_fourchette`, qui en a besoin (3.6).
- **Nombres :** les colonnes d'indicateurs sont en `DECIMAL`, relues en Python comme des `Decimal`. DEV les convertit en `float` dès la lecture, comme un résultat calculé (sinon ils deviennent du texte dans le JSON des graphiques).
- **Une seule version du calcul doit écrire dans la base partagée.** La contrainte `uq_fait_grain` ne contient pas `version_calcul` : si deux versions de l'application (par exemple `j4.1-saison` en ligne et une nouvelle version testée en local) écrivent dans la même base, chacune ignore les lignes de l'autre, les recalcule et les écrase. En local, garder `ENREGISTRER_FACT=0` ; déployer rapidement une nouvelle `VERSION_CALCUL` une fois fusionnée.

### 3.6 Comparaison des modèles : `calculer_fourchette` (DATA ➔ DEV)

> **Validé par DATA le 07/12/2026.** Rédigé par DEV à partir du code et des tests de DATA (`calcul_indicateurs.py`, `tests/test_calculer_fourchette.py`).

```python
calculer_fourchette(resultats, id_modele_repere=1)
```

**Entrée :** `resultats` est une liste de dictionnaires au format de la section 3.1 (résultats de `calculer_indicateurs`, ou lignes relues dans `Fact_Indicateur` complétées par DEV, voir 3.5), **un par modèle**, pour la **même** commune, la **même** culture et le **même** horizon. `id_modele_repere` est l'`id_modele` du modèle repère ; DEV passe `MODELES_COMPARES[0]`.

**Sortie :**

| Champ | Type | Description |
|---|---|---|
| `id_commune`, `id_culture`, `id_temps` | `int` | Repris des résultats. |
| `id_modele_repere` | `int` | Le modèle repère demandé. |
| `modeles_utilises` | liste d'`int` | Les `id_modele` reçus, triés. |
| `nb_modeles` | `int` | Nombre de résultats reçus. |
| `repere_present` | `bool` | `true` si le repère fait partie des résultats. |
| `fourchette_valide` | `bool` | `true` à partir de 2 modèles. Avec un seul modèle, l'interface affiche un chiffre seul, pas une fourchette. |
| `serie_incomplete` | `bool` | `true` si au moins un modèle a une série incomplète. |
| `indicateurs` | objet | Pour `jours_gel`, `gdd`, `jours_stress_thermique` et `bilan_hydrique_mm` : `{min, max, repere, nb_modeles}`. |
| `verdict` | objet | `id_verdict_repere`, `id_verdict_meilleur`, `id_verdict_pire`, `verdict_meilleur`, `verdict_pire`, `modeles_concordants` (`true` si tous les modèles donnent le même verdict) et `par_modele` (`{id_modele: id_verdict}`). |

**Cas particuliers :**

| Cas | Comportement |
|---|---|
| Un seul résultat | `min` = `max` = la valeur du modèle ; `fourchette_valide` à `false`. |
| Repère absent | Min et max calculés sur les modèles présents ; `repere` à `null` et `repere_present` à `false`. Le repère n'est **jamais** remplacé par un autre modèle. |
| Indicateur `null` chez un modèle (ex. bilan hydrique sans latitude) | Ce modèle est ignoré **pour cet indicateur seulement** ; son `nb_modeles` diminue. Si aucun modèle n'a de valeur : `min`, `max` et `repere` à `null`, `nb_modeles` à 0. |
| Liste vide, commune / culture / horizon différents, ou même `id_modele` en double | `ValueError` : c'est une erreur de l'appelant. DEV n'appelle jamais la fonction avec une liste vide. |

**Exemple** (Toulouse, maïs, horizon 2050, valeurs de la section 4.1) : stress thermique MRI 14,7 et CMCC 20,7 jours par an donnent `{"min": 14.7, "max": 20.7, "repere": 14.7, "nb_modeles": 2}` ; verdicts viable (MRI) et menacée (CMCC) donnent `modeles_concordants` à `false`.

**Ce que la fonction ne fait pas :** elle n'appelle ni l'API ni la base. Elle travaille sur des résultats déjà calculés.

### 3.7 Décalage des zones de culture en 2050 (J4.3)

DATA compare les verdicts de la période de référence (2015-2025) et de l’horizon 2050 (2040-2050), pour chaque couple commune/culture et chaque modèle. Le script `export_decalage.py` produit `donnees_decalage_2050.json` à partir de `Fact_Indicateur`. DEV B restitue les résultats sans recalculer les verdicts ni interroger Open-Meteo. Le fichier réel est placé dans `app/static/img/data/`. L’exemple fictif, réservé aux tests, est conservé dans `tests/fixtures/exemple_decalage_2050.json`.

Les exports J4.2 et J4.3 utilisent les mêmes données et la même version du calcul (`j4.5-seuils-calibres` depuis la v2.0). Après un recalcul de la base, DATA régénère les deux exports. La version du contrat (2.0) est distincte de `version_calcul`.

**Structure racine :**

| Champ | Type | Description |
|---|---|---|
| `meta` | objet | Métadonnées de l’export (voir ci-dessous). |
| `decalages` | liste | Une entrée par couple commune/culture, sans doublon. Le fichier réel attendu couvre 16 communes × 4 cultures = 64 entrées. |

**Métadonnées :**

| Champ | Type | Description |
|---|---|---|
| `exemple_fictif` | bool | `true` pour les tests, `false` pour les résultats réels. Ne jamais présenter l’exemple comme des résultats réels. |
| `genere_le` | string | Date de génération (`YYYY-MM-DD HH:MM` pour l’export réel). |
| `version_calcul` | string | Version des résultats exportés. |
| `verdict_provisoire` | bool | Indique si la règle de verdict reste provisoire. `false` depuis la règle finale (v2.0). |
| `modele_repere` | string | `MRI_AGCM3_2_S`. |
| `valeurs_verdict` | liste de strings | `viable`, `menacee`, `non_viable`. |
| `valeurs_evolution_modele` | liste de strings | `se_degrade`, `stable`, `s_ameliore`. |
| `valeurs_evolution_globale` | liste de strings | `amelioration`, `degradation`, `stable`, `divergence`, `donnees_insuffisantes`. |
| `regle_evolution_globale`, `note` | strings | Explications de DATA. |
| `nb_decalages` | int | Nombre d’entrées dans `decalages`. |

**Une entrée de `decalages` :**

| Champ | Type | Description |
|---|---|---|
| `commune`, `culture` | strings | Noms de la commune et de la culture. |
| `lat`, `lon` | nombres | Coordonnées de la commune en degrés. |
| `modeles` | liste | Comparaisons des modèles disposant de deux verdicts valides (MRI puis CMCC si présents). Peut être vide. |
| `indicateurs` | objet | Deux objets `reference` et `2050`, contenant les quatre indicateurs décrits ci-dessous. |
| `accord_modeles` | bool ou null | `true` si les deux modèles ont le même sens d’évolution ; `false` si divergence ; `null` si données insuffisantes. |
| `evolution_globale` | string | Une des cinq catégories globales définies dans `meta`. |
| `qualite` | objet optionnel | Présent si données insuffisantes ; `raison` (string) indique le ou les motifs. |

Chaque élément de `modeles` contient `modele` (code API), `verdict_reference`, `verdict_2050` et `evolution` (valeurs de `meta`). Le rang de gravité des verdicts est `viable`, puis `menacee`, puis `non_viable`. DATA compare ces rangs pour déterminer le sens d’évolution. L’accord porte sur ce sens et non sur l’égalité des verdicts : deux modèles peuvent s’améliorer tout en donnant des verdicts finaux différents.

Pour chaque horizon, les clés de `indicateurs` sont `jours_gel`, `gdd`, `jours_stress_thermique` et `bilan_hydrique_mm`. Chaque indicateur contient `min`, `max`, `repere` (nombres ou `null`) et `nb_modeles` (int). Les valeurs sont des moyennes annuelles sur la saison de culture, selon les règles de calcul DATA. Les fourchettes sont calculées indépendamment pour chaque horizon, à partir de toutes les valeurs disponibles, même si un modèle ne peut pas être comparé entre les deux horizons. `nb_modeles` peut donc être différent de la taille de `modeles`.

**Cas particuliers et règles d’affichage :**

| Cas | Comportement |
|---|---|
| Deux modèles, même sens d’évolution, séries complètes | Catégorie `amelioration`, `stable` ou `degradation` ; `accord_modeles: true`. |
| Deux modèles, sens différents, séries complètes | `divergence` ; `accord_modeles: false`. |
| Modèle absent, horizon manquant ou verdict invalide | Le modèle non comparable est absent de `modeles` ; `donnees_insuffisantes`, `accord_modeles: null`, motif dans `qualite.raison`. Les indicateurs disponibles restent utilisés dans leurs horizons respectifs. |
| Série incomplète | `donnees_insuffisantes`, même si les deux modèles restent comparables ; `accord_modeles: null`. |
| Couple commune/culture sans ligne | Entrée conservée, `modeles: []`, quatre indicateurs à `null` pour min/max/repère et `nb_modeles: 0` à chaque horizon ; `donnees_insuffisantes`. |
| Indicateur sans valeur | `min`, `max`, `repere` à `null`, `nb_modeles: 0` ; afficher « Non disponible », jamais zéro par défaut. |
| Indicateur avec un modèle | `min = max`, `nb_modeles: 1` ; afficher une valeur seule et indiquer le nombre de modèles. |
| Indicateur avec deux modèles | Afficher min/max et le repère MRI s’il est disponible ; ne jamais remplacer un repère absent par CMCC. |

DEV B affiche la période de référence, l’horizon 2050, les verdicts par modèle, le sens de l’évolution et les fourchettes disponibles. La restitution rappelle qu’il s’agit de projections, non de prédictions, et n'indique le caractère provisoire du verdict que si `meta.verdict_provisoire` vaut `true` (ce n'est plus le cas depuis la v2.0). Les catégories sont distinguées par un libellé et un symbole, pas uniquement par la couleur. Un tableau accessible accompagne toute représentation graphique. Les communes étudiées sont des points d’observation : aucune interpolation territoriale ni généralisation à toute la France n’est effectuée.

L’export réel doit être contrôlé avant intégration : 64 couples uniques, quatre cultures et seize communes, `meta.nb_decalages` cohérent, `exemple_fictif: false` et version de calcul cohérente avec l’export J4.2. Le script complète les couples à partir des communes et cultures présentes dans les lignes lues ; si une dimension est entièrement absente, le contrôle de couverture doit détecter cette anomalie.

---

## 4. Règles de calcul partagées

- **Valeurs manquantes :** un jour dont `t_min` ou `t_max` est `null` (ou `NaN`), ou dont `t_min` est supérieure à `t_max`, est ignoré pour tous les indicateurs. Pour le bilan hydrique, un jour sans `precip` est aussi écarté.
- **Plusieurs années :** chaque année est calculée séparément, puis on fait la moyenne par an. Une année est « complète » à partir de 90 % des jours attendus.
- **Fenêtre de calcul :** voir 4.1.
- **Seuils :** les paramètres des cultures (base, plafond, seuil de gel, seuil de stress, GDD de maturité) viennent de `Dim_Culture` et doivent rester identiques à `CULTURES` dans `calcul_indicateurs.py` (vérifié par `test_coherence_dim_culture_sql`).
- **Verdict :** voir 4.2 (règle finale depuis la v2.0).

### 4.1 Fenêtre de calcul : saison de la culture (décision d'équipe)

Un indicateur n'a de sens agronomique que pendant la période où la culture est en place : le gel de janvier ne menace pas un maïs semé en avril, et la chaleur d'automne n'aide pas une culture déjà récoltée. Les documents du projet le recommandent (note « Logique des indicateurs », §6 : « la fenêtre temporelle compte »).

| Jalon | Règle appliquée |
|---|---|
| **J3 (MVP)** | **Année entière** : `"saison": None` dans `CULTURES`. Limite connue : sur l'échantillon de Toulouse, les 20 jours de gel du maïs tombent entre décembre et mars, donc hors saison ; le GDD est surestimé. |
| **J4.1 (en place depuis le 24/11/2026)** | **Saison de la culture** : une seule période, du semis à la récolte, appliquée à tous les indicateurs de la culture (gel, GDD, stress thermique, bilan hydrique). |

**Mise en œuvre :**

- **Module (DATA) :** le paramètre `saison` de chaque culture dans `CULTURES` prend la valeur `(mois_debut, mois_fin)`, mois inclus, ou `None` pour l'année entière.
- **Base (DATA) :** trois colonnes ajoutées à `Dim_Culture` : `mois_debut`, `mois_fin` (`TINYINT`, 1 à 12, `NULL` = année entière) et `source_saison` (texte). Ce sont les noms de colonnes définitifs (pas `saison_debut` / `saison_fin`). `Dim_Culture` contient aussi `temperature_plafond` (plafond du GDD : 30 pour le maïs, `NULL` sinon). Ajout par `ALTER TABLE` sur la base partagée, **jamais en relançant `creation_bdd.sql`** (il supprime toutes les tables). Le script `creation_bdd.sql` est mis à jour en parallèle.
- **Cohérence :** les mois de `Dim_Culture` doivent rester identiques à ceux de `CULTURES`.
- **Application (DEV) :** le payload ne change pas, DEV envoie toujours les années complètes de l'horizon et le module ne garde que les mois de la saison. DEV peut lire `mois_debut` / `mois_fin` dans `Dim_Culture` pour afficher la période sur la page de résultat (par exemple « calculé d'avril à octobre »).
- **Nom des colonnes :** la colonne `saison` de `Dim_Temps` (valeur `'annuel'`) désigne l'horizon, pas la saison de culture ; elle n'est pas utilisée pour ce calcul.

**Mois par culture :**

| `id_culture` | Culture | `mois_debut` | `mois_fin` | Source |
|---|---|---|---|---|
| 1 | Maïs grain | 4 | 10 | Terre-net : semis mi-avril à mi-mai, récolte « généralement fin septembre » pour les semis précoces. Le mois de fin (octobre) est une marge, **non sourcé précisément**. |
| 2 | Tournesol | 3 | 10 | Terres Inovia, guide tournesol 2026 (semis dès fin mars) ; Réussir (récolte fin août à mi-octobre). |
| 3 | Colza | `NULL` | `NULL` | Semis en août (Terres Inovia, guide colza 2025), récolte non sourcée. Le cycle dure presque 12 mois : année entière. |
| 4 | Pomme de terre | 3 | 9 | La CAB, fiche technique pomme de terre (de saison) : plantation mi-mars, récolte mi-juillet à fin septembre. |

Les sources sont aussi écrites dans `Dim_Culture.source_saison`. Les mois viennent de sources web, pas de la fiche de seuils agronomiques (qui ne donne pas de dates).

**Cultures dont la saison passe le 31 décembre :** le module accepte `mois_debut` > `mois_fin`, mais il regroupe les jours par année civile : chaque année mélange la fin d'une campagne et le début de la suivante. Aucune culture actuelle n'en a besoin (le colza garde l'année entière) ; c'est une limite à connaître si on en ajoute.

**Conséquence sur les valeurs de référence :** pour le `payload.json` de Toulouse (maïs, horizon 2050, modèle MRI, 11 années), les résultats passent de gel 6,7 / GDD 3514,6 / stress 14,7 / bilan −241,4 mm (année entière) à gel 0,0 / GDD 2854,7 / stress 14,7 / bilan −351,0 mm (avril à octobre), toujours viable. Les tests de DATA (`test_j41.py`) utilisent ces nouvelles valeurs.

### 4.2 Règle de verdict finale (v2.0)

Le verdict est le **pire de trois critères**, calculés sur les moyennes annuelles de la saison de culture :

| Critère | Viable | Menacée | Non viable |
|---|---|---|---|
| Chaleur (GDD) | GDD ≥ GDD de maturité + 0,84 × `gdd_ecart_type` (au plus 1 année sur 5 sous la maturité) ; sans écart-type, + 10 % | Entre le GDD de maturité et cette limite | GDD < GDD de maturité |
| Stress thermique | Jours de stress ≤ jours tolérés | Au-delà | Jamais |
| Gel | Jours de gel ≤ jours tolérés | Au-delà | Jamais |

**Seuils par culture** (`REGLES_VERDICT` dans `calcul_indicateurs.py`) :

| `id_culture` | Culture | Stress toléré (jours/an) | Gel toléré (jours/an) |
|---|---|---|---|
| 1 | Maïs grain | 18 | 3 |
| 2 | Tournesol | 22 | 0 |
| 3 | Colza | 20 | 0 |
| 4 | Pomme de terre | 30 | 5 |

Les jours tolérés sont **calibrés** par DATA (`calibrer_seuils.py`) : pour chaque culture, on prend les communes de référence situées en zone de production, et le seuil est le quantile 90 % des jours de stress (ou de gel) de leurs années « passé », dans la saison de la culture. Une commune est donc « menacée » si elle subit plus de jours difficiles que 9 commune-années sur 10 des zones de production actuelles. Les températures de gel et de stress et le GDD de maturité restent ceux de `Dim_Culture`.

**Côté DEV :** les seuils affichés sous chaque indicateur sont lus dans `CULTURES` et `REGLES_VERDICT` du module (`app/services/seuils.py`), jamais recopiés à la main : l'affichage suit automatiquement une modification de DATA.

---

## 5. Erreurs

Le module lève une `ValueError` avec un message explicite dans les cas suivants. DEV doit les attraper et afficher une erreur claire sans écrire en base : retour au formulaire avec un message dans l'interface, ou HTTP 400 pour une route d'API (voir 3.4).

| Cas | Message |
|---|---|
| Champ obligatoire absent ou `null` | `champ obligatoire manquant : <champ>` |
| Culture inconnue | `id_culture inconnu : <valeur>` |
| `id_utilisateur` non entier | `id_utilisateur doit être un entier ou null, reçu : …` |
| `latitude` hors de [−90, 90] | `latitude hors de [-90, 90] : <valeur>` |
| Série vide | `series vide : impossible de calculer les indicateurs` |
| Date absente, invalide ou en double | `series[i] : date absente ou invalide …` / `date en double …` |
| Température ou précipitation non numérique | `<champ> doit être un nombre ou null, reçu : …` |
| Aucune journée exploitable | `aucun jour exploitable (t_min / t_max absents ou incohérents)` |

---

## Annexe A. Variables envoyées à la page résultat (DEV uniquement)

Cette annexe ne concerne pas DATA : elle fixe ce que la route `/analyse/resultat` envoie au template `analyse/resultat.html` (DEV A ➔ DEV B). Elle est ici pour que toute l'équipe trouve les formats d'échange au même endroit.

**Variables existantes (inchangées) :** `erreur`, `indicateurs` et `libelle_verdict` / `classe_verdict` (du modèle principal, voir 3.4), `nom_commune`, `nom_culture`, `libelle_horizon`, `nb_jours` et `donnees` (graphique des séries du modèle principal). `resultat_reutilise` a été retiré en v2.0 : la page n'affiche plus de message quand le résultat vient de `Fact_Indicateur`.

**Variable ajoutée en v2.0 :** `seuils`, les seuils de la culture choisie (`gdd_maturite`, `seuil_gel`, `gel_tolere`, `seuil_stress`, `stress_tolere`), renvoyés par `seuils_culture(id_culture)` et affichés sous chaque indicateur (4.2).

**Variables ajoutées en v1.9 :**

| Variable | Contenu |
|---|---|
| `fourchette` | Résultat de `calculer_fourchette` (3.6) pour l'horizon choisi. |
| `par_modele` | Une entrée par modèle **qui a répondu** pour l'horizon choisi, dans l'ordre de `MODELES_COMPARES` (format ci-dessous). |
| `modeles_en_echec` | Noms des modèles qui n'ont pas répondu (`[]` si tout va bien). |
| `modele_graphique` | Nom du modèle principal, dont viennent les séries du graphique. |
| `par_horizon` | Une entrée par horizon de `Dim_Temps`, du plus ancien au plus récent (format ci-dessous). |

**Format d'un élément de `par_modele` :**

| Champ | Type | Description |
|---|---|---|
| `id_modele`, `code_api`, `nom` | `int`, `string`, `string` | Identité du modèle (`nom` : `nom_complet` de `Dim_Modele`, ou `code_api` s'il est vide). |
| `est_repere` | `bool` | `true` pour le premier modèle de `MODELES_COMPARES`. |
| `jours_gel`, `gdd`, `jours_stress_thermique` | `float` | Valeurs du modèle. |
| `bilan_hydrique_mm` | `float` ou `null` | Valeur du modèle. |
| `id_verdict`, `libelle_verdict`, `classe_verdict` | `int`, `string`, `string` | Verdict du modèle, son libellé (« Viable », « Menacée », « Non viable ») et sa classe Bootstrap (`success`, `warning`, `danger`). |

**Format d'un élément de `par_horizon` :**

| Champ | Type | Description |
|---|---|---|
| `id_temps`, `libelle` | `int`, `string` | Horizon, par exemple `2` et « 2050 (2040-2050) ». |
| `est_selectionne` | `bool` | `true` pour l'horizon choisi par l'utilisateur. |
| `fourchette` | objet ou `null` | Résultat de `calculer_fourchette` pour cet horizon ; `null` si aucun modèle n'a répondu. |
| `par_modele`, `modeles_en_echec` | listes | Même format que ci-dessus, pour cet horizon. |

**Règles d'affichage :**

- Chaque horizon est traité séparément : un modèle peut répondre pour un horizon et échouer pour un autre.
- Fourchette ou chiffre seul : regarder le `nb_modeles` **de chaque indicateur**, pas seulement `fourchette_valide` (un modèle peut ne pas avoir de bilan hydrique).
- Le nombre de modèles et d'horizons n'est jamais écrit en dur dans le template : il suit `MODELES_COMPARES` et `Dim_Temps`.
- Pour tester les cas d'échec en local, mettre temporairement `MODELES_COMPARES = [1, 2, 99]` (le 99 apparaît en échec) ou `[2]` (sans repère), sans commiter ce changement. Les cas sont aussi couverts par `tests/test_comparaison_modeles.py`.
