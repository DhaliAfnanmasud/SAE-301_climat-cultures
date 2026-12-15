from pathlib import Path

import pytest

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from app.services.calcul_indicateurs import calculer_fourchette
from app.filtres import nombre_fr


# Valeurs de reference DATA : Toulouse, mais grain, 2050.
MRI = {
    "id_commune": 13,
    "id_culture": 1,
    "id_temps": 2,
    "id_modele": 1,
    "jours_gel": 0.0,
    "gdd": 2854.7,
    "jours_stress_thermique": 14.7,
    "bilan_hydrique_mm": -351.0,
    "id_verdict": 1,
    "serie_incomplete": False
}

CMCC = {
    "id_commune": 13,
    "id_culture": 1,
    "id_temps": 2,
    "id_modele": 2,
    "jours_gel": 0.2,
    "gdd": 2958.8,
    "jours_stress_thermique": 20.7,
    "bilan_hydrique_mm": -419.2,
    "id_verdict": 2,
    "serie_incomplete": False
}


def afficher_fourchettes(resultats, modeles_en_echec=None):
    """Genere le HTML sans appel API ni connexion a la BDD."""
    dossier = Path(__file__).resolve().parents[1] / "app" / "templates"

    environnement = Environment(
        loader=FileSystemLoader(dossier),
        undefined=StrictUndefined,
        autoescape=True
    )
    environnement.filters["nombre_fr"] = nombre_fr

    template = environnement.get_template(
        "analyse/_fourchettes.html"
    )

    return template.render(
        fourchette=calculer_fourchette(resultats),
        modeles_en_echec=modeles_en_echec or []
    )


def test_affichage_deux_modeles():
    html = afficher_fourchettes([MRI, CMCC])

    assert "Comparaison de 2" in html
    assert "2\u202f854,7" in html
    assert "2\u202f958,8" in html
    assert "14,7" in html
    assert "20,7" in html
    assert "-419,2" in html
    assert "-351,0" in html
    assert "104,1" in html
    assert "Repère MRI" in html
    assert "2 modèles utilisés" in html
    assert "MRI (Japon), modèle de référence, le plus complet" in html
    assert html.index("▲") < html.index('class="graphique-fourchette"')


def test_affichage_un_seul_modele():
    html = afficher_fourchettes([MRI], ["CMCC"])

    # Normalisation des espaces et des retours a la ligne du HTML.
    html = " ".join(html.split())

    assert "Un seul modèle disponible" in html
    assert "Fourchette non disponible" in html
    assert "CMCC" in html


def test_affichage_sans_repere():
    html = afficher_fourchettes([CMCC], ["MRI"])

    assert "Le modèle repère MRI est indisponible" in html


def test_affichage_indicateur_manquant():
    mri = dict(MRI, bilan_hydrique_mm=None)
    cmcc = dict(CMCC, bilan_hydrique_mm=None)

    html = afficher_fourchettes([mri, cmcc])

    assert "Aucun modèle ne fournit cette donnée" in html


def test_affichage_valeurs_identiques():
    cmcc = dict(CMCC, jours_gel=0.0)

    html = afficher_fourchettes([MRI, cmcc])

    assert "Les modèles concordent sur cette valeur" in html


def test_affichage_trois_modeles():
    # Troisieme modele fictif pour tester la compatibilite.
    troisieme = dict(
        CMCC,
        id_modele=3,
        jours_stress_thermique=25.0
    )

    html = afficher_fourchettes([MRI, CMCC, troisieme])

    assert "Comparaison de 3" in html
    assert "25,0" in html
    assert "3 modèles utilisés" in html


def afficher_verdict(resultats):
    """Genere le verdict HTML a partir des resultats DATA."""
    dossier = Path(__file__).resolve().parents[1] / "app" / "templates"

    environnement = Environment(
        loader=FileSystemLoader(dossier),
        undefined=StrictUndefined,
        autoescape=True
    )
    environnement.filters["nombre_fr"] = nombre_fr

    template = environnement.get_template(
        "analyse/_verdict_fourchette.html"
    )

    html = template.render(
        fourchette=calculer_fourchette(resultats)
    )

    return " ".join(html.split())


def test_verdicts_divergents():
    html = afficher_verdict([MRI, CMCC])

    assert "les modèles divergent" in html
    assert "Viable" in html
    assert "Menacée" in html
    assert "alert-warning" in html


def test_verdicts_concordants():
    cmcc = dict(CMCC, id_verdict=1)

    html = afficher_verdict([MRI, cmcc])

    assert "Verdict : Viable" in html
    assert "concordent sur ce verdict" in html
    assert "alert-success" in html
    assert '<i class="bi bi-check-circle-fill" aria-hidden="true"></i>' in html


def test_verdict_un_seul_modele():
    html = afficher_verdict([MRI])

    assert "Verdict : Viable" in html
    assert "un seul modèle climatique" in html
    assert "La comparaison entre modèles est impossible" in html
    assert '<i class="bi bi-check-circle-fill" aria-hidden="true"></i>' in html


def test_verdict_non_viable():
    mri = dict(MRI, id_verdict=3)
    cmcc = dict(CMCC, id_verdict=3)

    html = afficher_verdict([mri, cmcc])

    assert "Verdict : Non viable" in html
    assert "alert-danger" in html

@pytest.mark.parametrize("meilleur, pire, icone_meilleur, libelle_meilleur, icone_pire, libelle_pire", [
    (1, 2, "bi-check-circle-fill", "Viable", "bi-exclamation-triangle-fill", "Menacée"),
    (1, 3, "bi-check-circle-fill", "Viable", "bi-x-octagon-fill", "Non viable"),
    (2, 3, "bi-exclamation-triangle-fill", "Menacée", "bi-x-octagon-fill", "Non viable"),
])
def test_icones_des_verdicts_divergents(meilleur, pire, icone_meilleur, libelle_meilleur,
                                       icone_pire, libelle_pire):
    html = afficher_verdict([dict(MRI, id_verdict=pire), dict(CMCC, id_verdict=meilleur)])

    assert (f'Verdict le plus favorable : <i class="bi {icone_meilleur}" aria-hidden="true"></i> '
            f'<strong>{libelle_meilleur}</strong>') in html
    assert (f'Verdict le moins favorable : <i class="bi {icone_pire}" aria-hidden="true"></i> '
            f'<strong>{libelle_pire}</strong>') in html
