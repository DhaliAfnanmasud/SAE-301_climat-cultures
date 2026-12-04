"""Accessibilité de la page résultat, indépendante des textes d'explication.

Ces vérifications ne dépendent pas des phrases rédigées avec DATA : elles
restent valables même si DATA remplace partials/explications.html ou
resultat.html. Si l'un de ces tests échoue après une mise à jour de ces
fichiers, une fonction d'accessibilité a été perdue en route.
"""
import re

import pytest
from flask import render_template

from app import create_app

INDICATEURS = {
    "id_commune": 13, "id_culture": 1, "id_temps": 2, "id_modele": 1,
    "jours_gel": 2.5, "gdd": 3300.0, "jours_stress_thermique": 10.0,
    "bilan_hydrique_mm": -150.3, "id_verdict": 1, "verdict": "viable",
    "nb_annees": 11, "nb_annees_incompletes": 0, "serie_incomplete": False,
    "nb_jours_ignores": 0, "mois_debut": 4, "mois_fin": 10,
}
DONNEES = {"labels": ["2040-01", "2040-02"], "t_min": [1.0, 2.0], "t_max": [9.0, 10.0],
           "t_moy": [5.0, 6.0], "precip": [20.0, 30.0]}


def _page(classe="success", libelle="Viable", **extra):
    contexte = dict(
        erreur=None, indicateurs=INDICATEURS, classe_verdict=classe, libelle_verdict=libelle,
        nom_commune="Toulouse", nom_culture="Maïs grain", libelle_horizon="2050 (2040–2050)",
        nb_jours=4018, donnees=DONNEES, resultat_reutilise=False,
    )
    contexte.update(extra)
    app = create_app()
    with app.test_request_context("/analyse/resultat?commune=13&culture=1&horizon=2"):
        return render_template("analyse/resultat.html", **contexte)


@pytest.mark.parametrize("court", ["gel", "gdd", "stress", "bilan"])
def test_chaque_carte_est_un_groupe_nomme_et_decrit(court):
    page = _page()

    assert 'role="group"' in page
    # Les identifiants référencés par aria-labelledby / aria-describedby doivent exister
    assert f'aria-labelledby="titre-{court}"' in page and f'id="titre-{court}"' in page
    assert f'aria-describedby="aide-{court}"' in page and f'id="aide-{court}"' in page


@pytest.mark.parametrize(
    "classe, libelle, icone",
    [("success", "Viable", "bi-check-circle-fill"), ("warning", "Menacée", "bi-exclamation-triangle-fill"),
     ("danger", "Non viable", "bi-x-octagon-fill")],
)
def test_le_verdict_n_est_pas_porte_par_la_couleur_seule(classe, libelle, icone):
    page = _page(classe, libelle)

    assert f"Verdict : {libelle}" in page
    assert re.search(rf'<i class="bi {icone}"[^>]*aria-hidden="true"', page), "icône décorative attendue"


def test_le_graphique_a_un_equivalent_textuel():
    page = _page()

    assert re.search(r'<canvas[^>]*role="img"[^>]*aria-label="[^"]{20,}"', page), \
        "le canvas doit avoir role=img et un aria-label qui résume le graphique"


def test_les_icones_decoratives_sont_cachees_aux_lecteurs_d_ecran():
    page = _page()

    for icone in re.findall(r'<i class="bi [^"]*"[^>]*>', page):
        assert 'aria-hidden="true"' in icone, f"icône non masquée : {icone}"


def test_la_page_d_erreur_est_annoncee_et_propose_une_issue():
    page = _page(erreur="Le service est indisponible.", indicateurs=None)

    assert 'role="alert"' in page and "Le service est indisponible." in page
    assert "Réessayer" in page and "Modifier ma sélection" in page