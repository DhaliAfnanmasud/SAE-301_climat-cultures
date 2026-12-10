"""Test de la page « Politique de confidentialité » : contenu exigé par le RGPD et accessibilité de base."""

import re
import pytest
from app import create_app

@pytest.fixture
def page():
    app = create_app()
    app.config["TESTING"] = True
    reponse = app.test_client().get("/rgpd")
    assert reponse.status_code == 200
    return reponse.get_data(as_text=True)


def test_la_page_n_est_plus_en_construction(page):
    assert "en cours de construction" not in page


def test_un_seul_titre_de_niveau_1(page):
    assert len(re.findall(r"<h1[ >]", page)) == 1
    assert "Politique de confidentialité" in page


@pytest.mark.parametrize("ancre", ["donnees", "cookies", "analyses", "services-tiers", "droits"])
def test_les_cinq_sections_et_leurs_liens_du_sommaire_existent(page, ancre):
    assert f'id="{ancre}"' in page
    assert f'href="#{ancre}"' in page


def test_la_page_dit_quelles_donnees_pourquoi_et_combien_de_temps(page):
    for mot in ("Adresse e-mail", "Mot de passe", "Consentement", "Pourquoi", "Combien de temps"):
        assert mot in page


def test_le_tableau_des_donnees_est_accessible(page):
    assert "<caption>" in page
    assert page.count('scope="col"') == 3
    assert page.count('scope="row"') >= 4


def test_la_page_explique_les_cookies_et_les_droits(page):
    for mot in ("Cookie de session", "strictement nécessaires", "CNIL", "Supprimer votre compte"):
        assert mot in page


def test_la_page_dit_que_les_analyses_ne_contiennent_aucune_identite(page):
    texte = " ".join(page.split())  # les retours à la ligne du HTML ne comptent pas
    assert "ni votre adresse e-mail, ni votre numéro de compte, ni votre identifiant de session" in texte


def test_la_page_declare_le_service_tiers_jsdelivr(page):
    assert "jsDelivr" in page and "adresse IP" in page