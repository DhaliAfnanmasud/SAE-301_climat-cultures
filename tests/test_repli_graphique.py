"""Texte et robustesse de la page résultat : repli du graphique, nuance valable pour toutes les cultures."""
import shutil
import subprocess
from pathlib import Path

import pytest
from flask import render_template

from app import create_app

RACINE = Path(__file__).resolve().parent.parent
INDICATEURS = {
    "id_commune": 13, "id_culture": 1, "id_temps": 2, "id_modele": 1,
    "jours_gel": 2.5, "gdd": 3300.0, "jours_stress_thermique": 10.0, "bilan_hydrique_mm": -150.3,
    "id_verdict": 1, "verdict": "viable", "nb_annees": 11, "nb_annees_incompletes": 0,
    "serie_incomplete": False, "nb_jours_ignores": 0, "mois_debut": 4, "mois_fin": 10,
}
DONNEES = {"labels": ["2040-01", "2040-02"], "t_min": [1.0, 2.0], "t_max": [9.0, 10.0],
           "t_moy": [5.0, 6.0], "precip": [20.0, 30.0]}


def _page():
    app = create_app()
    with app.test_request_context("/analyse/resultat?commune=13&culture=1&horizon=2"):
        return render_template(
            "analyse/resultat.html", erreur=None, indicateurs=INDICATEURS, classe_verdict="success",
            libelle_verdict="Viable", nom_commune="Toulouse", nom_culture="Maïs grain",
            libelle_horizon="2050 (2040–2050)", resultat_reutilise=False, nb_jours=4018, donnees=DONNEES,
            fourchette=None, par_modele=[], par_horizon=[], modeles_en_echec=[],
        )


def test_le_graphique_climatique_a_un_message_de_repli():
    page = _page()

    assert 'id="repli-climat"' in page
    balise = page[page.index('id="repli-climat"') - 40: page.index('id="repli-climat"') + 120]
    assert "hidden" in balise, "le message ne doit apparaître qu'en cas d'échec de Chart.js"
    assert 'typeof Chart === "undefined"' in page, "le script doit tester la présence de Chart.js"
    assert "})();" in page, "le script est isolé : pas de variable globale"


def test_la_nuance_ne_cite_pas_une_seule_culture():
    page = _page()

    assert "Calcul des indicateurs sur la saison de culture" in page
    assert "pour le colza" not in page, "la page ne doit pas citer le colza quand on regarde le maïs"
    assert "Période de calcul" in page


def test_l_accueil_utilise_un_gris_de_texte_assez_contraste():
    # Le gris par défaut des petits textes (#6c757d) n'atteint que 4,69:1 sur blanc et échoue sur un fond teinté.
    texte = (RACINE / "app" / "templates" / "main" / "index.html").read_text(encoding="utf-8")

    assert "text-secondary" not in texte
    assert "text-body-secondary" in texte


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js n'est pas installé")
def test_les_graphiques_respectent_le_mouvement_reduit():
    resultat = subprocess.run(
        ["node", str(RACINE / "tests" / "js" / "chart-defaults.test.js")], capture_output=True, text=True,
    )

    assert resultat.returncode == 0, resultat.stderr