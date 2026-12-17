"""
Module de calcul des indicateurs — SAÉ 3.01 « Climat & Cultures » (pôle DATA)

Entrée  : payload JSON du CONTRAT_INTERFACE.md (section 2), sous forme de dict.
Sortie  : dict prêt à être sérialisé en JSON / inséré dans Fact_Indicateur (section 3 du contrat).

Formules :
  - jours_gel              : nb de jours avec t_min  <  seuil_gel
  - jours_stress_thermique : nb de jours avec t_max  >= seuil_stress
  - gdd                    : somme de ((max(t_min, base) + min(t_max, plafond)) / 2) - base,
                             jour par jour, bornée à 0 (méthode des degrés-jours "plafonnés")
  - bilan_hydrique_mm      : somme(precip) - somme(ET0 Hargreaves), si la latitude est connue

Valeurs manquantes (règle unique, identique au document d'explication) :
  un jour dont t_min ou t_max est absent (null / NaN), ou incohérent (t_min > t_max),
  est IGNORÉ pour tous les indicateurs. Pour le bilan hydrique, un jour sans precip est
  aussi écarté (précipitations et ET0 sont toujours cumulées sur les mêmes jours).
  Le nombre de jours ignorés est renvoyé (nb_jours_ignores).

Séries pluriannuelles (horizon 2040-2050) : on calcule chaque année puis on fait la
MOYENNE PAR AN. Une année « incomplète » (< 90 % des jours attendus) est exclue de la
moyenne, sauf si aucune année n'est complète (série courte de test) : on calcule alors
sur ce qu'on a et on renvoie serie_incomplete = True.

SAISON DE CULTURE (J4.1) : chaque culture a une saison (mois_debut, mois_fin), sourcée dans
Dim_Culture.source_saison. Seuls les jours de la saison comptent pour les indicateurs (le gel d'hiver
et le GDD hors saison ne sont pas pertinents pour une culture de printemps). Le colza est
calculé de septembre à juillet (saison = (9, 7)), ce qui correspond à son cycle de 250 à 310 jours
(GDD de maturité 2330 : cumul de cycle). Si mois_debut > mois_fin, la saison passe sur le nouvel an ;
les jours sont regroupés par année civile (janvier-juillet et septembre-décembre d'une même année
sont additionnés : ordre de grandeur d'un cycle, pas un cycle exact). Les valeurs de référence J3 (année entière) ne sont plus valables.
"""
from __future__ import annotations

import math
import statistics
from collections import defaultdict
from datetime import date, timedelta

# Parametres des cultures : doivent rester identiques a Dim_Culture
# (verifie par test_coherence_dim_culture_sql). A terme : les lire en base.
# "saison" : (mois_debut, mois_fin) inclus, None = annee entiere.
# J4.1 : saisons de culture (memes valeurs que Dim_Culture.mois_debut / mois_fin).
#   mais 4-10, tournesol 3-10, pomme de terre 3-9, colza 9-7 (septembre a juillet, cycle sur deux annees civiles).
#   sources : voir Dim_Culture.source_saison et le fichier de decisions.

# Traçabilité des seuils : fiche J2 « fiche seuils agronomiques » (consolidation des 12-22/09/2026).
# Une somme de GDD n'est valable qu'avec SA base thermique.
#   Maïs        : base 6, Tx plafonnée à 30 (ARVALIS, Isagri, CA HdF : vérifiée) ; GDD 1600, fourchette 1340-1655 (ARVALIS : vérifiée) ;
#                 gel 0 °C avant 5-6 feuilles (ARVALIS, source unique ; après 6 feuilles : non chiffré) ;
#                 stress 35 (ARVALIS ; 36 = critique à la floraison, 37-38 = arrêt de la photosynthèse).
#   Tournesol   : base 6, plage 4,8-7 (Terres Inovia, CRA-W : vérifiée) ; GDD 1500, fourchette 1450-1500 (CRA-W/SPW, source unique, belge) ;
#                 gel -4 : sources divergentes (cotylédons -7/-2, 1re feuille -8/0 ; Agridea vs Terres Inovia) ;
#                 stress 34 (33-35 à la floraison ; Terres Inovia + RAGT : 2 sources).
#   Colza       : base 0 avec GDD 2330 (SEMAE, source unique ; Isagri donne base 6 : ne jamais mélanger) ;
#                 gel -15 (létal -18 ; Terres Inovia + DRAAF BFC : vérifiée ; fleurs sensibles dès 0 °C) ;
#                 stress 29 (critique 29-29,5 ; alerte précoce 25 ; Terres Inovia + Terre-net).
#   Pomme de t. : GDD 1000-1100 en base 5 (Heritage NL, source unique : fragile) -> base 5 gardée pour rester cohérente avec ce GDD
#                 (la fiche retient 6 °C, Isagri, pour la base seule) ; stress 28 (28-30, ARVALIS, source unique) ;
#                 gel -2 (-1 à -3, médiane de 2 sources grand public + 2 techniques).
# Le gel dépend du stade et de la durée, qu'une série journalière ne capte pas : voir la règle de verdict.
CULTURES = {
    1: {"nom": "Maïs grain",      "base": 6, "plafond": 30,   "seuil_gel": 0,   "seuil_stress": 35, "gdd_maturite": 1600, "saison": (4, 10)},
    2: {"nom": "Tournesol",       "base": 6, "plafond": None, "seuil_gel": -4,  "seuil_stress": 34, "gdd_maturite": 1500, "saison": (3, 10)},
    3: {"nom": "Colza",           "base": 0, "plafond": None, "seuil_gel": -15, "seuil_stress": 29, "gdd_maturite": 2330, "saison": (9, 7)},
    4: {"nom": "Pomme de terre",  "base": 5, "plafond": None, "seuil_gel": -2,  "seuil_stress": 28, "gdd_maturite": 1050, "saison": (3, 9)},
}

# Verdict — règle v3 (J4.5), propre à chaque culture, seuils calibrés. VALIDÉE par l'équipe : version finale
# (la mention « verdict provisoire » n'est plus à afficher).
# ids = ordre d'insertion de Dim_Verdict : 1 = viable, 2 = menacee, 3 = non_viable.
VERDICTS = {1: "viable", 2: "menacee", 3: "non_viable"}
SEUIL_STRESS_VIABLE = 15    # jours/an de stress thermique : <= 15 -> viable
SEUIL_STRESS_MENACEE = 30   # <= 30 -> menacée, au-delà -> non viable

# Trois critères évalués séparément ; le verdict est le PIRE des trois
# (1 viable < 2 menacée < 3 non viable).
#   - chaleur (GDD) : GDD < gdd_maturite -> non viable ; GDD < gdd_maturite + marge_gdd_sigma * écart-type -> menacée ; sinon viable.
#                     C'est la SEULE règle qui peut dire « non viable » : une culture qui ne mûrit pas en moyenne est impossible.
#                     L'écart-type est celui du GDD ANNUEL de la série (variabilité d'une année à l'autre). Avec marge_gdd_sigma = 0,84,
#                     « viable » veut dire : au plus une année sur cinq rate la maturité (loi normale : moyenne = besoin + 0,84 écart-type
#                     <=> 20 % des années sous le besoin). Une année sur cinq est la règle de la moyenne olympique de l'assurance récolte.
#                     Moyenne < besoin <=> une année sur deux rate la maturité.
#                     Série d'une seule année, ou incomplète : pas d'écart-type, on retombe sur la marge relative marge_gdd.
#   - stress        : jours de stress <= stress_viable -> viable ; au-delà -> menacée.
#                     Le stress ne rend JAMAIS non viable (stress_menacee = None) : sans le stade ni l'eau disponible, une série
#                     journalière ne prouve pas une perte totale. stress_menacee n'est gardé que pour d'anciens appels (règle par défaut).
#   - gel           : jours de gel <= gel_menacee -> viable ; au-delà -> menacée.
#                     (gel_menacee = 0 : tolérance nulle, car ce gel n'arrive jamais dans les zones de production actuelles.)
#                     Le gel ne rend JAMAIS non viable : une série journalière ne dit pas à quel stade tombe le gel
#                     (le seuil de la culture dépend du stade, et la saison compte aussi des jours avant la levée).
# Le bilan hydrique n'entre pas dans le verdict (l'irrigation reste possible).
#
# Chaque culture a SA règle dans REGLES_VERDICT (mêmes clés pour toutes). Les seuils de température et les GDD de
# maturité viennent de CULTURES (voir le fichier d'audit des sources). Les jours de stress et de gel tolérés par an
# n'ont pas de source agronomique directe : ils sont CALIBRÉS (calibrer_seuils.py) sur les zones de production actuelles
# de chaque culture (quantile 90 % des jours annuels de stress et de gel, 2015-2025, séries Open-Meteo archive).
# Lecture : une année moyenne en 2050 est « viable » si elle n'est pas pire que ce que les zones de production
# actuelles subissent 9 années sur 10. C'est une méthode d'analogue climatique, pas une perte de rendement mesurée.
# Zones de production (communes de référence en zone de production, INSEE Productions végétales 2024, ~1 % du total national) :
#   maïs grain : Strasbourg, Bordeaux, Toulouse ; tournesol : Toulouse, Orléans ; colza : Reims, Dijon, Nancy, Orléans ;
#   pomme de terre : Lille, Reims, Brest, Orléans.
REGLE_VERDICT_DEFAUT = {
    "marge_gdd_sigma": 0.84,  # viable si au plus 1 année sur 5 rate la maturité (moyenne >= besoin + 0,84 écart-type)
    "marge_gdd": 0.10,        # repli (série sans écart-type) : GDD dans les 10 % au-dessus du GDD de maturité -> menacée
    "stress_viable": SEUIL_STRESS_VIABLE,    # jours/an de stress thermique tolérés pour rester viable
    "stress_menacee": SEUIL_STRESS_MENACEE,  # jours/an au-delà desquels la culture est non viable
    "gel_menacee": 2,         # jours/an de gel tolérés avant de passer à menacée
}
REGLES_VERDICT = {
    # stress_viable, gel_menacee : quantile 90 % annuel sur les zones de production (calibrer_seuils.py, 15/12/2026) ;
    # stress_menacee = None : le stress ne rend jamais non viable.
    1: {"marge_gdd_sigma": 0.84, "marge_gdd": 0.10, "stress_viable": 18, "stress_menacee": None, "gel_menacee": 3},   # Maïs grain (33 commune-années)
    2: {"marge_gdd_sigma": 0.84, "marge_gdd": 0.10, "stress_viable": 22, "stress_menacee": None, "gel_menacee": 0},   # Tournesol (22 commune-années)
    3: {"marge_gdd_sigma": 0.84, "marge_gdd": 0.10, "stress_viable": 20, "stress_menacee": None, "gel_menacee": 0},   # Colza (44 commune-années)
    4: {"marge_gdd_sigma": 0.84, "marge_gdd": 0.10, "stress_viable": 30, "stress_menacee": None, "gel_menacee": 5},   # Pomme de terre (44 commune-années)
}

# Version du calcul : a changer a chaque fois que la methode change (saison, formule...).
# Elle est ecrite dans Fact_Indicateur.version_calcul pour ne reutiliser que les resultats compatibles.
#   j3-annee    : indicateurs sur l'annee entiere (J3)
#   j4.1-saison : indicateurs sur la saison de culture (J4.1), colza sur l'annee entiere
#   j4.2-colza-sept-juil : idem, colza calcule de septembre a juillet
#   j4.3-verdict-gel : idem + regle de verdict v2 (gel, marge GDD, regles par culture)
#   j4.4-marge-gdd-ecart-type : marge GDD = 1 ecart-type du GDD annuel (repli : 10 % si serie d'une annee)
#   j4.5-seuils-calibres : seuils de stress et de gel calibres par culture, stress plafonne a menacee, marge 0,84 ecart-type
#                          (regle validee par l'equipe : version finale du verdict)
VERSION_CALCUL = "j4.5-seuils-calibres"

AGREGATION = "moyenne"      # "moyenne" (par an) ou "somme" sur toute la série
COUVERTURE_MIN = 0.9        # part minimale des jours attendus pour qu'une année soit « complète »

CHAMPS_OBLIGATOIRES = ("id_commune", "id_culture", "id_temps", "id_modele", "series")


# Validation / lecture des entrées

def _nombre(valeur, champ):
    """Renvoie un float, ou None si la valeur est absente (None / NaN). ValueError si ce n'est pas un nombre."""
    if valeur is None:
        return None
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        raise ValueError(f"{champ} doit être un nombre ou null, reçu : {valeur!r}")
    if math.isnan(valeur):
        return None
    if math.isinf(valeur):
        raise ValueError(f"{champ} infini : {valeur!r}")
    return float(valeur)


def _lire_serie(series):
    """Transforme la série JSON en liste triée de (date, t_min, t_max, precip)."""
    jours, vues = [], set()
    for i, j in enumerate(series):
        try:
            d = date.fromisoformat(j["date"])
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"series[{i}] : date absente ou invalide (format YYYY-MM-DD attendu)")
        if d in vues:
            raise ValueError(f"series[{i}] : date en double ({d.isoformat()})")
        vues.add(d)
        jours.append((d,
                      _nombre(j.get("t_min"), f"series[{i}].t_min"),
                      _nombre(j.get("t_max"), f"series[{i}].t_max"),
                      _nombre(j.get("precip"), f"series[{i}].precip")))
    jours.sort(key=lambda x: x[0])
    return jours


def _dans_saison(d, saison):
    if saison is None:
        return True
    debut, fin = saison
    return debut <= d.month <= fin if debut <= fin else (d.month >= debut or d.month <= fin)


def _jours_attendus(annee, saison):
    """Nombre de jours que doit contenir une année complète (dans la saison si elle est définie)."""
    d, n = date(annee, 1, 1), 0
    while d.year == annee:
        n += _dans_saison(d, saison)
        d += timedelta(days=1)
    return n


# Indicateurs journaliers

def _gdd_jour(t_min, t_max, base, plafond):
    """Degrés-jours d'une journée (méthode plafonnée, validée sur l'exemple)."""
    tn = max(t_min, base)
    tx = t_max if plafond is None else min(t_max, plafond)
    tx = max(tx, base)
    return max((tn + tx) / 2 - base, 0.0)


def _rayonnement_extraterrestre_mm(lat_deg: float, jour_annee: int) -> float:
    """Ra en mm/jour équivalent évaporation (FAO-56, éq. 21)."""
    phi = math.radians(lat_deg)
    dr = 1 + 0.033 * math.cos(2 * math.pi * jour_annee / 365)
    delta = 0.409 * math.sin(2 * math.pi * jour_annee / 365 - 1.39)
    x = max(-1.0, min(1.0, -math.tan(phi) * math.tan(delta)))
    ws = math.acos(x)
    ra_mj = (24 * 60 / math.pi) * 0.0820 * dr * (
        ws * math.sin(phi) * math.sin(delta) + math.cos(phi) * math.cos(delta) * math.sin(ws)
    )
    return 0.408 * ra_mj


def _et0_hargreaves(t_min, t_max, jour_annee, lat_deg):
    """ET0 Hargreaves-Samani (mm/jour) : 0.0023 * Ra * (Tmoy + 17.8) * sqrt(Tmax - Tmin)."""
    ra = _rayonnement_extraterrestre_mm(lat_deg, jour_annee)
    t_moy = (t_min + t_max) / 2
    return max(0.0023 * ra * (t_moy + 17.8) * math.sqrt(max(t_max - t_min, 0.0)), 0.0)


# Calcul sur une année

def _indicateurs_annee(jours, culture, latitude):
    """jours : liste de (date, t_min, t_max, precip) d'une même année, déjà filtrée sur la saison."""
    gel = stress = ignores = 0
    gdd = precip = et0 = 0.0
    for d, t_min, t_max, p in jours:
        if t_min is None or t_max is None or t_min > t_max:
            ignores += 1
            continue
        if t_min < culture["seuil_gel"]:
            gel += 1
        if t_max >= culture["seuil_stress"]:
            stress += 1
        gdd += _gdd_jour(t_min, t_max, culture["base"], culture["plafond"])
        if latitude is not None and p is not None:
            precip += p
            et0 += _et0_hargreaves(t_min, t_max, d.timetuple().tm_yday, latitude)
    bilan = (precip - et0) if latitude is not None else None
    return {"jours_gel": gel, "gdd": gdd, "jours_stress_thermique": stress,
            "bilan_hydrique_mm": bilan, "ignores": ignores}


def _regle(id_culture):
    """Règle de verdict d'une culture : valeurs par défaut, surchargées par REGLES_VERDICT."""
    return {**REGLE_VERDICT_DEFAUT, **REGLES_VERDICT.get(id_culture, {})}


def _verdict(gdd, jours_stress, culture, jours_gel=None, regle=None, gdd_ecart_type=None):
    """Id du verdict (1 viable, 2 menacée, 3 non viable) = le pire des critères chaleur, stress et gel.

    jours_gel=None : le gel est ignoré (ancien appel à 3 arguments).
    gdd_ecart_type : écart-type du GDD annuel ; None -> marge relative de repli (marge_gdd).
    """
    regle = regle or REGLE_VERDICT_DEFAUT
    niveaux = [1]
    # chaleur
    if gdd < culture["gdd_maturite"]:
        niveaux.append(3)
    else:
        if gdd_ecart_type is not None and regle.get("marge_gdd_sigma") is not None:
            limite = culture["gdd_maturite"] + regle["marge_gdd_sigma"] * gdd_ecart_type
        else:
            limite = culture["gdd_maturite"] * (1 + regle["marge_gdd"])
        if gdd < round(limite, 6):   # round : évite le bruit flottant (1600*1.1)
            niveaux.append(2)
    # stress thermique
    if regle.get("stress_menacee") is not None and jours_stress > regle["stress_menacee"]:
        niveaux.append(3)      # ancienne règle (par défaut) : trop de jours de stress -> non viable
    elif jours_stress > regle["stress_viable"]:
        niveaux.append(2)      # règle par culture : le stress plafonne à « menacée »
    # gel : au plus « menacée »
    if jours_gel is not None and jours_gel > regle["gel_menacee"]:
        niveaux.append(2)
    return max(niveaux)


# Point d'entrée

def calculer_indicateurs(payload: dict, cultures: dict | None = None) -> dict:
    """Calcule les indicateurs à partir d'un payload du contrat d'interface.

    Lève ValueError (message explicite) si le payload ne respecte pas le contrat.
    `latitude` (°, optionnelle) est nécessaire au bilan hydrique.
    """
    cultures = cultures or CULTURES
    for champ in CHAMPS_OBLIGATOIRES:
        if champ not in payload or payload[champ] is None:
            raise ValueError(f"champ obligatoire manquant : {champ}")

    id_culture = payload["id_culture"]
    if id_culture not in cultures:
        raise ValueError(f"id_culture inconnu : {id_culture}")
    culture = {**{"saison": None}, **cultures[id_culture]}

    id_utilisateur = payload.get("id_utilisateur")
    if id_utilisateur is not None and (isinstance(id_utilisateur, bool) or not isinstance(id_utilisateur, int)):
        raise ValueError(f"id_utilisateur doit être un entier ou null, reçu : {id_utilisateur!r}")

    latitude = _nombre(payload.get("latitude"), "latitude")
    if latitude is not None and not -90 <= latitude <= 90:
        raise ValueError(f"latitude hors de [-90, 90] : {latitude}")

    series = payload["series"]
    if not series:
        raise ValueError("series vide : impossible de calculer les indicateurs")
    jours = [j for j in _lire_serie(series) if _dans_saison(j[0], culture["saison"])]
    if not any(t_min is not None and t_max is not None and t_min <= t_max for _, t_min, t_max, _ in jours):
        raise ValueError("aucun jour exploitable (t_min / t_max absents ou incohérents)")

    par_annee = defaultdict(list)
    for j in jours:
        par_annee[j[0].year].append(j)

    complete = {a: len(js) >= COUVERTURE_MIN * _jours_attendus(a, culture["saison"])
                for a, js in par_annee.items()}
    serie_incomplete = not any(complete.values())
    annees = [a for a in sorted(par_annee) if complete[a] or serie_incomplete]
    resultats = [_indicateurs_annee(par_annee[a], culture, latitude) for a in annees]
    n = len(resultats)
    diviseur = n if AGREGATION == "moyenne" else 1

    def agreger(cle):
        valeurs = [r[cle] for r in resultats]
        if any(v is None for v in valeurs):
            return None
        return sum(valeurs) / diviseur

    jours_gel = round(agreger("jours_gel"), 1)
    jours_stress = round(agreger("jours_stress_thermique"), 1)
    gdd = round(agreger("gdd"), 1)
    bilan = agreger("bilan_hydrique_mm")
    bilan = None if bilan is None else round(bilan, 1)

    # écart-type du GDD annuel (variabilité interannuelle) : sert à la marge du verdict ; None si < 2 années ou série incomplète
    gdd_ecart_type = None
    if n >= 2 and not serie_incomplete:
        gdd_ecart_type = round(statistics.stdev(r["gdd"] for r in resultats), 1)

    id_verdict = _verdict(gdd, jours_stress, culture, jours_gel, _regle(id_culture), gdd_ecart_type)
    return {
        "id_commune": payload["id_commune"],
        "id_culture": id_culture,
        "id_temps": payload["id_temps"],
        "id_modele": payload["id_modele"],
        "id_session": payload.get("id_session"),
        "id_utilisateur": id_utilisateur,
        "jours_gel": jours_gel,
        "gdd": gdd,
        "gdd_ecart_type": gdd_ecart_type,
        "jours_stress_thermique": jours_stress,
        "bilan_hydrique_mm": bilan,
        "id_verdict": id_verdict,
        "verdict": VERDICTS[id_verdict],
        "nb_annees": n,
        "nb_annees_incompletes": len(par_annee) - sum(complete.values()),
        "serie_incomplete": serie_incomplete,
        "nb_jours_ignores": sum(r["ignores"] for r in resultats),
        "version_calcul": VERSION_CALCUL,
        # saison utilisee pour le calcul (None, None = annee entiere) : sert a afficher "calcule d'avril a octobre"
        "mois_debut": culture["saison"][0] if culture["saison"] else None,
        "mois_fin": culture["saison"][1] if culture["saison"] else None,
    }




# Fourchette multi-modèles (J4.2)

ID_MODELE_REPERE = 1        # MRI_AGCM3_2_S : modèle repère (n° 1 dans Dim_Modele)
NB_MODELES_MIN_FOURCHETTE = 2   # en dessous, ce n'est plus une fourchette
INDICATEURS_FOURCHETTE = ("jours_gel", "gdd", "jours_stress_thermique", "bilan_hydrique_mm")


def calculer_fourchette(resultats: list[dict], id_modele_repere: int = ID_MODELE_REPERE) -> dict:
    """Résume plusieurs résultats de calculer_indicateurs (un par modèle) en une fourchette.

    Entrée : liste de dicts renvoyés par calculer_indicateurs, pour la MÊME commune,
             la MÊME culture et la MÊME période (id_temps), avec des id_modele différents.
    Sortie : pour chaque indicateur, {min, max, repere, nb_modeles}, plus des drapeaux
             pour que l'interface sache quoi afficher.

    Règles de décision (cas dégradés) :
      - liste vide, ou résultats incohérents (commune / culture / période différentes,
        id_modele en double) : ValueError (c'est un bug de l'appelant, pas un cas métier).
      - 1 seul résultat : on renvoie quand même une réponse, avec min = max = valeur
        et fourchette_valide = False (l'interface affiche un chiffre unique, pas une fourchette).
      - 2 résultats sur 3 : la fourchette est calculée sur les 2 (fourchette_valide = True),
        nb_modeles = 2 pour que l'interface puisse l'indiquer.
      - repère (MRI) absent : la fourchette est calculée sur les modèles disponibles,
        repere = None et repere_present = False. On ne remplace PAS le repère par un autre
        modèle (ce serait changer la signification de la valeur centrale).
      - un indicateur absent (None) chez certains modèles, ex. bilan hydrique sans latitude :
        ces modèles sont ignorés pour CET indicateur seulement ; si aucun n'a de valeur,
        min = max = repere = None et nb_modeles = 0.
    """
    if not resultats:
        raise ValueError("resultats vide : au moins un résultat de modèle est nécessaire")

    ref = resultats[0]
    for r in resultats:
        for cle in ("id_commune", "id_culture", "id_temps"):
            if r[cle] != ref[cle]:
                raise ValueError(f"résultats incohérents : {cle} diffère ({r[cle]!r} vs {ref[cle]!r})")
    ids = [r["id_modele"] for r in resultats]
    if len(set(ids)) != len(ids):
        raise ValueError(f"id_modele en double dans les résultats : {ids}")

    par_modele = {r["id_modele"]: r for r in resultats}
    repere_present = id_modele_repere in par_modele
    nb_modeles = len(resultats)

    indicateurs = {}
    for nom in INDICATEURS_FOURCHETTE:
        valeurs = [r[nom] for r in resultats if r.get(nom) is not None]
        valeur_repere = par_modele[id_modele_repere].get(nom) if repere_present else None
        indicateurs[nom] = {
            "min": min(valeurs) if valeurs else None,
            "max": max(valeurs) if valeurs else None,
            "repere": valeur_repere,
            "nb_modeles": len(valeurs),
        }

    # Verdicts : 1 = viable < 2 = menacée < 3 = non viable (ordre de Dim_Verdict).
    id_verdicts = {r["id_modele"]: r["id_verdict"] for r in resultats}
    pire, meilleur = max(id_verdicts.values()), min(id_verdicts.values())

    return {
        "id_commune": ref["id_commune"],
        "id_culture": ref["id_culture"],
        "id_temps": ref["id_temps"],
        "id_modele_repere": id_modele_repere,
        "modeles_utilises": sorted(ids),
        "nb_modeles": nb_modeles,
        "repere_present": repere_present,
        "fourchette_valide": nb_modeles >= NB_MODELES_MIN_FOURCHETTE,
        "serie_incomplete": any(r.get("serie_incomplete") for r in resultats),
        "indicateurs": indicateurs,
        "verdict": {
            "id_verdict_repere": id_verdicts.get(id_modele_repere),
            "id_verdict_meilleur": meilleur,
            "id_verdict_pire": pire,
            "verdict_meilleur": VERDICTS[meilleur],
            "verdict_pire": VERDICTS[pire],
            "modeles_concordants": meilleur == pire,
            "par_modele": id_verdicts,
        },
    }


# Écriture dans Fact_Indicateur (connexion DB-API fournie par l'appelant,
# ex. mysql.connector ou PyMySQL — aucun identifiant n'est écrit ici).

SQL_UPSERT = """
INSERT INTO Fact_Indicateur
  (id_commune, id_culture, id_temps, id_modele, id_verdict, id_session,
   id_utilisateur, jours_gel, gdd, jours_stress_thermique, bilan_hydrique_mm,
   version_calcul, serie_incomplete, nb_annees, nb_annees_incompletes, nb_jours_ignores, date_calcul)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
ON DUPLICATE KEY UPDATE
  id_verdict = VALUES(id_verdict), jours_gel = VALUES(jours_gel), gdd = VALUES(gdd),
  jours_stress_thermique = VALUES(jours_stress_thermique),
  bilan_hydrique_mm = VALUES(bilan_hydrique_mm),
  version_calcul = VALUES(version_calcul), serie_incomplete = VALUES(serie_incomplete),
  nb_annees = VALUES(nb_annees), nb_annees_incompletes = VALUES(nb_annees_incompletes),
  nb_jours_ignores = VALUES(nb_jours_ignores), date_calcul = NOW()
"""


def ecrire_fact(conn, resultat: dict) -> None:
    """Insère (ou met à jour) la ligne dans Fact_Indicateur (contrainte uq_fait).

    id_session est NOT NULL DEFAULT '' en base : une session absente (None) est écrite ''.
    """
    r = resultat
    with conn.cursor() as cur:
        cur.execute(SQL_UPSERT, (
            r["id_commune"], r["id_culture"], r["id_temps"], r["id_modele"], r["id_verdict"],
            r["id_session"] or "", r["id_utilisateur"], r["jours_gel"], r["gdd"],
            r["jours_stress_thermique"], r["bilan_hydrique_mm"],
            r["version_calcul"], int(r["serie_incomplete"]), r["nb_annees"],
            r["nb_annees_incompletes"], r["nb_jours_ignores"],
        ))
    conn.commit()
