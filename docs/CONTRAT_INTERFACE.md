# Contrat d'Interface DEV ⇄ DATA — SAÉ 3.01 (Climat & Cultures)

**Version :** 1.8
**Date :** 01/12/2026
**Jalon :** Jalon 2 (Semaine 41, mis à jour en S45), complété en Jalon 3 (S47) pour l'intégration et en Jalon 4.1 (S49)
**Format retenu :** JSON ➔ JSON
**Statut :** v1.8 validée par DATA le 01/12/2026 (conforme au schéma en étoile du datamart et au module `calcul_indicateurs.py`)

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


---

## 1. Objet du document

Ce contrat d'interface fixe le format standard des échanges de données structurées en **JSON** entre le pôle **DEV** (client API Open-Meteo & back-end Flask) et le pôle **DATA** (module de calcul d'indicateurs & alimentation de la base de données).

Le module de calcul est la fonction `calculer_indicateurs(payload)` du fichier `calcul_indicateurs.py` : elle reçoit le JSON de la section 2 sous forme de dictionnaire Python et renvoie le dictionnaire de la section 3.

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
| Période de l'horizon | `Dim_Temps.annee_debut` et `Dim_Temps.annee_fin` | `start_date` = 1er janvier de `annee_debut`, `end_date` = 31 décembre de `annee_fin`. Exemple : horizon 2050 (2040–2050) → `2040-01-01` à `2050-12-31`. |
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
| `version_calcul` | `string` | Version de la méthode de calcul, définie par la constante `VERSION_CALCUL` du module (valeur actuelle : `"j4.1-saison"`). `"j3-annee"` désigne les anciens calculs sur l'année entière. |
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
  "version_calcul": "j4.1-saison",
  "mois_debut": 4,
  "mois_fin": 10
}
```

(Avec l'année entière, version `j3-annee`, le même échantillon donnait 20 jours de gel et un GDD de 3136,9.)

### 3.3 Écriture en base

Le résultat est écrit dans `Fact_Indicateur` par la fonction `ecrire_fact(conn, resultat)` (requête préparée, `INSERT … ON DUPLICATE KEY UPDATE` sur la contrainte `uq_fait_grain` : commune, culture, horizon, modèle). Elle écrit aussi `version_calcul`, `serie_incomplete`, `nb_annees`, `nb_annees_incompletes` et `nb_jours_ignores` (colonnes ajoutées à `Fact_Indicateur` par `ALTER TABLE`, jamais en relançant `creation_bdd.sql`). Les séries météo brutes ne sont **jamais** stockées dans le datamart. Depuis la v1.8, DEV neutralise `id_session` (`''`) et `id_utilisateur` (`NULL`) avant l'appel (2.3) : la ligne ne contient aucune donnée personnelle.

### 3.4 Ordre d'appel côté DEV (route `/analyse/resultat`)

La route enchaîne toujours les étapes dans cet ordre :

1. **Vérifier les choix** de l'utilisateur (commune, culture, horizon, modèle) en base.
2. **Construire le payload** de la section 2 : `construire_payload(...)` (lecture des dimensions, appel Open-Meteo avec cache, correspondance des variables).
3. **Calculer** : `resultat = calculer_indicateurs(payload)`.
4. **Écrire en base** : `ecrire_fact(conn, resultat)`. Uniquement si l'étape 3 a réussi.
5. **Afficher** le résultat à l'utilisateur (indicateurs, verdict, source Open-Meteo et avertissement sur les projections).

En cas d'erreur :

| Étape | Exception | Réaction de DEV |
|---|---|---|
| 1, 2 ou 3 | `ValueError` (entrée invalide) | Message clair et retour au formulaire. Rien n'est écrit en base. |
| 2 | `RuntimeError` (Open-Meteo indisponible, lent ou quota dépassé) | Page de résultat avec un message d'erreur (HTTP 503). Rien n'est écrit. |
| 4 | Erreur de base de données | Erreur enregistrée dans les logs, message générique à l'utilisateur. |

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

---

## 4. Règles de calcul partagées

- **Valeurs manquantes :** un jour dont `t_min` ou `t_max` est `null` (ou `NaN`), ou dont `t_min` est supérieure à `t_max`, est ignoré pour tous les indicateurs. Pour le bilan hydrique, un jour sans `precip` est aussi écarté.
- **Plusieurs années :** chaque année est calculée séparément, puis on fait la moyenne par an. Une année est « complète » à partir de 90 % des jours attendus.
- **Fenêtre de calcul :** voir 4.1.
- **Seuils :** les paramètres des cultures (base, plafond, seuil de gel, seuil de stress, GDD de maturité) viennent de `Dim_Culture` et doivent rester identiques à `CULTURES` dans `calcul_indicateurs.py` (vérifié par `test_coherence_dim_culture_sql`).
- **Verdict (règle provisoire) :** non viable si le GDD est inférieur au GDD de maturité ; sinon viable jusqu'à 15 jours de stress par an, menacée jusqu'à 30, non viable au-delà.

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