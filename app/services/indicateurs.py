from sqlalchemy import text

from app.extensions import db
from app.services.calcul_indicateurs import VERSION_CALCUL


def lire_indicateurs(id_commune, id_culture, id_temps, id_modele):
    """Recherche un résultat compatible déjà calculé en base.

    Le résultat est commun à tous les visiteurs.
    La session et le compte utilisateur ne font plus partie du grain.

    Seuls les résultats correspondant à la version actuelle du calcul
    et disposant des informations de complétude sont réutilisés.

    Une série sans année complète est exclue de la réutilisation.
    Renvoie un dictionnaire contenant les indicateurs ou None.
    """

    requete = text("""
        SELECT id_verdict, jours_gel, gdd,
               jours_stress_thermique, bilan_hydrique_mm,
               version_calcul, serie_incomplete,
               nb_annees, nb_annees_incompletes,
               nb_jours_ignores, date_calcul
        FROM Fact_Indicateur
        WHERE id_commune = :id_commune
          AND id_culture = :id_culture
          AND id_temps = :id_temps
          AND id_modele = :id_modele
          AND version_calcul = :version_calcul
          AND jours_gel IS NOT NULL
          AND gdd IS NOT NULL
          AND jours_stress_thermique IS NOT NULL
          AND id_verdict IS NOT NULL
          AND serie_incomplete = 0
          AND nb_annees > 0
          AND nb_annees_incompletes IS NOT NULL
          AND nb_jours_ignores IS NOT NULL
        LIMIT 1
    """)

    parametres = {
        "id_commune": id_commune,
        "id_culture": id_culture,
        "id_temps": id_temps,
        "id_modele": id_modele,
        "version_calcul": VERSION_CALCUL,
    }

    resultat = db.session.execute(
        requete, parametres
    ).mappings().first()

    if resultat is None:
        return None

    return dict(resultat)