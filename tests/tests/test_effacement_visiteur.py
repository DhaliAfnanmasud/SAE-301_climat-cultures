"""Test du bouton « Effacer mes données » : droit à l'effacement d'un visiteur."""

import re
import pytest

from app import create_app
from app.blueprints.analyse import routes as routes_analyse
from app.config import DevConfig
from app.extensions import db
from app.models import Utilisateur

EMAIL = "noa@exemple.fr"
MOT_DE_PASSE = "Motdepasse123"


class ConfigTest(DevConfig):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False


class ConfigTestAvecCsrf(ConfigTest):
    WTF_CSRF_ENABLED = True


def _preparer(config):
    app = create_app(config)
    contexte = app.app_context()
    contexte.push()
    db.create_all()
    utilisateur = Utilisateur(email=EMAIL)
    utilisateur.definir_mot_de_passe(MOT_DE_PASSE)
    utilisateur.donner_consentement()
    db.session.add(utilisateur)
    db.session.commit()
    return app, contexte


@pytest.fixture
def client():
    app, contexte = _preparer(ConfigTest)
    yield app.test_client()
    db.session.remove()
    db.drop_all()
    contexte.pop()


def _connecter(client, souvenir=False):
    donnees = {"email": EMAIL, "mot_de_passe": MOT_DE_PASSE}
    if souvenir:
        donnees["souvenir"] = "on"
    return client.post("/compte/connexion", data=donnees)


def _est_connecte(client):
    with client.session_transaction() as session:
        return "_user_id" in session


# --- Le bouton -------------------------------------------------------------------------------------------------------

def test_la_page_de_confidentialite_propose_le_bouton_a_un_visiteur(client):
    page = client.get("/rgpd").get_data(as_text=True)
    assert "Effacer mes données" in page
    assert 'action="/rgpd/effacer"' in page
    assert 'method="post"' in page


def test_un_utilisateur_connecte_est_renvoye_vers_mon_compte_au_lieu_du_bouton(client):
    _connecter(client)
    page = client.get("/rgpd").get_data(as_text=True)
    assert 'action="/rgpd/effacer"' not in page
    assert 'href="/compte/mon-compte"' in page


def test_le_formulaire_contient_un_jeton_csrf():
    app, contexte = _preparer(ConfigTestAvecCsrf)
    try:
        page = app.test_client().get("/rgpd").get_data(as_text=True)
        assert re.search(r'name="csrf_token" value="[^"]+"', page)
    finally:
        db.session.remove()
        db.drop_all()
        contexte.pop()


# --- Ce que fait la route ----------------------------------------------------------------------------------------------

def test_la_route_refuse_les_requetes_get(client):
    assert client.get("/rgpd/effacer").status_code == 405


def test_sans_jeton_csrf_la_demande_est_refusee():
    app, contexte = _preparer(ConfigTestAvecCsrf)
    try:
        client = app.test_client()
        with client.session_transaction() as session:
            session["id_session"] = "sess_a_garder"
        assert client.post("/rgpd/effacer").status_code == 400
        with client.session_transaction() as session:
            assert session.get("id_session") == "sess_a_garder"  # rien n'a été effacé
    finally:
        db.session.remove()
        db.drop_all()
        contexte.pop()


def test_l_identifiant_de_session_du_visiteur_est_efface(client):
    with client.session_transaction() as session:
        session["id_session"] = "sess_du_visiteur"

    reponse = client.post("/rgpd/effacer")

    assert reponse.status_code == 302 and reponse.headers["Location"].endswith("/rgpd")
    with client.session_transaction() as session:
        assert "id_session" not in session


def test_le_visiteur_voit_un_message_de_confirmation(client):
    page = client.post("/rgpd/effacer", follow_redirects=True).get_data(as_text=True)
    assert "Les données de ce navigateur ont été effacées" in page


def test_un_visiteur_sans_session_peut_cliquer_sans_erreur(client):
    assert client.post("/rgpd/effacer").status_code == 302


def test_un_utilisateur_connecte_est_deconnecte_mais_son_compte_reste(client):
    _connecter(client)
    page = client.post("/rgpd/effacer", follow_redirects=True).get_data(as_text=True)

    assert not _est_connecte(client)
    assert db.session.scalar(db.select(db.func.count()).select_from(Utilisateur)) == 1
    assert "vous êtes déconnecté" in page and "Mon compte" in page


def test_le_cookie_se_souvenir_de_moi_est_aussi_efface(client):
    _connecter(client, souvenir=True)
    reponse = client.post("/rgpd/effacer")
    cookies = [c for c in reponse.headers.getlist("Set-Cookie") if c.startswith("remember_token=")]
    assert cookies and "Expires=Thu, 01 Jan 1970" in cookies[0]


# --- Rien à effacer côté base : aucune identité n'est écrite dans Fact_Indicateur ------------------------------------------

def test_aucune_identite_n_est_ecrite_dans_fact_indicateur(client, monkeypatch):
    recu = {}
    monkeypatch.setenv("ENREGISTRER_FACT", "1")
    monkeypatch.setattr(routes_analyse, "ecrire_fact", lambda connexion, resultat: recu.update(resultat))

    routes_analyse._enregistrer_resultat(
        {"id_commune": 13, "id_culture": 1, "id_session": "sess_du_visiteur", "id_utilisateur": 42}
    )

    assert recu["id_session"] == ""
    assert recu["id_utilisateur"] is None