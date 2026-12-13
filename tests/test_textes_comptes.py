"""Textes des pages de compte : ils ne promettent que ce que l'application fait vraiment."""

import re

import pytest

from app import create_app
from app.blueprints.auth.validation import valider_inscription


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def _texte(client, adresse):
    return " ".join(client.get(adresse).get_data(as_text=True).split())


@pytest.mark.parametrize("adresse", ["/compte/inscription", "/compte/connexion"])
def test_aucune_page_ne_promet_de_retrouver_ses_analyses(client, adresse):
    texte = _texte(client, adresse).lower()
    assert "retrouver vos analyses" not in texte and "retrouvez vos analyses" not in texte


@pytest.mark.parametrize("adresse", ["/compte/inscription", "/compte/connexion"])
def test_les_pages_precisent_que_les_analyses_ne_sont_pas_liees_au_compte(client, adresse):
    assert "elles ne sont pas liées à votre compte" in _texte(client, adresse)


def test_aucune_mention_de_conditions_d_utilisation_inexistantes(client):
    assert "conditions d'utilisation" not in _texte(client, "/compte/inscription")
    erreurs = " ".join(valider_inscription("a@b.fr", "Motdepasse123", False))
    assert "conditions" not in erreurs


def test_la_case_de_consentement_renvoie_vers_une_page_qui_existe(client):
    page = client.get("/compte/inscription").get_data(as_text=True)
    etiquette = re.search(r'<label[^>]*for="consentement"[^>]*>(.*?)</label>', page, re.S).group(1)
    assert 'href="/rgpd"' in etiquette and "politique de confidentialité" in etiquette
    assert client.get("/rgpd").status_code == 200


def test_le_message_d_erreur_du_consentement_cite_la_politique_de_confidentialite():
    erreurs = valider_inscription("a@b.fr", "Motdepasse123", False)
    assert erreurs == ["Vous devez accepter la politique de confidentialité pour créer un compte."]