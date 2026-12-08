"""Formulaire d'analyse : indicateur de chargement et états d'erreur accessibles."""
import shutil
import subprocess
from pathlib import Path

import pytest
from flask import render_template

from app import create_app

RACINE = Path(__file__).resolve().parent.parent


def _formulaire():
    app = create_app()
    with app.test_request_context("/analyse/"):
        return render_template("analyse/tableau_de_bord.html", communes=[], cultures=[], horizons=[])


def test_le_formulaire_prevoit_l_etat_de_chargement():
    page = _formulaire()

    assert "data-formulaire-analyse" in page
    assert "data-bouton-analyse" in page
    assert 'aria-hidden="true"' in page and "data-spinner" in page  # la roue est décorative
    # Zone annoncée par les lecteurs d'écran, présente dès le chargement de la page
    assert 'id="etat-analyse"' in page and 'role="status"' in page and 'aria-live="polite"' in page


def test_le_script_de_chargement_est_charge_de_facon_differee():
    page = _formulaire()

    assert "js/formulaire-analyse.js" in page
    assert "defer" in page


def test_le_script_gere_le_retour_arriere_et_le_double_envoi():
    code = (RACINE / "app" / "static" / "js" / "formulaire-analyse.js").read_text(encoding="utf-8")

    assert "pageshow" in code, "le bouton doit se débloquer au retour arrière (page restaurée)"
    assert "preventDefault" in code, "un second envoi doit être bloqué"
    assert "aria-disabled" in code, "aria-disabled garde le focus clavier, contrairement à disabled"


def test_la_page_d_erreur_du_resultat_propose_de_modifier_la_selection():
    app = create_app()
    with app.test_request_context("/analyse/resultat?commune=1&culture=1&horizon=1"):
        page = render_template("analyse/resultat.html", erreur="Le service est indisponible.")

    assert 'role="alert"' in page and "Le service est indisponible." in page
    assert "Réessayer" in page
    assert "Modifier ma sélection" in page


def test_le_formulaire_prevoit_un_message_d_attente_visible_pour_les_analyses_longues():
    page = _formulaire()

    # Affiché à l'écran, mais masqué pour les lecteurs d'écran : la zone role="status" annonce déjà la même phrase.
    balise = page[page.index("data-attente") - 80: page.index("data-attente") + 60]
    assert 'aria-hidden="true"' in balise and "hidden" in balise


def test_le_script_previent_quand_l_analyse_est_longue():
    code = (RACINE / "app" / "static" / "js" / "formulaire-analyse.js").read_text(encoding="utf-8")

    assert "setTimeout" in code and "clearTimeout" in code, "messages différés, annulés au retour arrière"
    assert "8000" in code and "25000" in code
    assert "première consultation" in code, "le message doit expliquer pourquoi c'est long"


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js n'est pas installé")
def test_comportement_du_script_de_chargement_avec_un_faux_dom():
    resultat = subprocess.run(
        ["node", str(RACINE / "tests" / "js" / "formulaire-analyse.test.js")],
        capture_output=True, text=True,
    )

    assert resultat.returncode == 0, resultat.stderr