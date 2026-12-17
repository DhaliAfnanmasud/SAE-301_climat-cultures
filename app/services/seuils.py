"""Seuils de la règle de verdict, lus dans le module de calcul de DATA pour afficher les mêmes valeurs que le calcul."""

from app.services.calcul_indicateurs import CULTURES, REGLE_VERDICT_DEFAUT, REGLES_VERDICT


def seuils_culture(id_culture):
    culture = CULTURES.get(id_culture)
    if culture is None:
        return None
    regle = {**REGLE_VERDICT_DEFAUT, **REGLES_VERDICT.get(id_culture, {})}
    return {
        "gdd_maturite": culture["gdd_maturite"],
        "seuil_gel": culture["seuil_gel"],
        "gel_tolere": regle["gel_menacee"],
        "seuil_stress": culture["seuil_stress"],
        "stress_tolere": regle["stress_viable"],
    }