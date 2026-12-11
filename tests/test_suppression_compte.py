"""Suppression de compte (droit à l'effacement) : confirmation, effets, et protection des autres comptes."""

import re
import pytest
from sqlalchemy.exc import SQLAlchemyError
from app import create_app
from app.config import DevConfig
from app.extensions import db
from app.models import Utilisateur

EMAIL = "sam@exemple.fr"
AUTRE_EMAIL = "robin@exemple.fr"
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
    for email in (EMAIL, AUTRE_EMAIL):
        utilisateur = Utilisateur(email=email)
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


def _connecter(client, email=EMAIL, souvenir=False):
    donnees = {"email": email, "mot_de_passe": MOT_DE_PASSE}
    if souvenir:
        donnees["souvenir"] = "on"
    return client.post("/compte/connexion", data=donnees)


def _est_connecte(client):
    with client.session_transaction() as session:
        return "_user_id" in session


def _emails():
    return set(db.session.scalars(db.select(Utilisateur.email)))


def _supprimer(client, mot_de_passe=MOT_DE_PASSE, confirmation=True):
    donnees = {"mot_de_passe": mot_de_passe}
    if confirmation:
        donnees["confirmation"] = "on"
    return client.post("/compte/supprimer", data=donnees)


# --- Accès et page de confirmation -------------------------------------------------------------------------------------

def test_un_visiteur_non_connecte_est_renvoye_vers_la_connexion(client):
    for reponse in (client.get("/compte/supprimer"), _supprimer(client)):
        assert reponse.status_code == 302 and "/compte/connexion" in reponse.headers["Location"]
    assert _emails() == {EMAIL, AUTRE_EMAIL}


def test_la_page_de_confirmation_previent_et_demande_le_mot_de_passe(client):
    _connecter(client)
    page = client.get("/compte/supprimer").get_data(as_text=True)
    assert "Cette action est définitive" in page
    assert EMAIL in page
    assert re.search(r'<input[^>]*id="mot_de_passe"[^>]*type="password"|<input[^>]*type="password"[^>]*id="mot_de_passe"', page, re.S)
    case = re.search(r'<input[^>]*id="confirmation"[^>]*>', page, re.S).group(0)
    assert "required" in case and "checked" not in case
    assert 'for="mot_de_passe"' in page and 'for="confirmation"' in page


def test_afficher_la_page_ne_supprime_rien(client):
    _connecter(client)
    client.get("/compte/supprimer")
    assert EMAIL in _emails() and _est_connecte(client)


def test_mon_compte_propose_la_suppression_et_n_annonce_plus_prochainement(client):
    _connecter(client)
    page = client.get("/compte/mon-compte").get_data(as_text=True)
    assert 'href="/compte/supprimer"' in page
    assert "prochainement" not in page


def test_l_inscription_renvoie_vers_mon_compte_pour_la_suppression(client):
    page = " ".join(client.get("/compte/inscription").get_data(as_text=True).split())
    assert "depuis la page « Mon compte »" in page


# --- Garde-fous : rien n'est supprimé sans confirmation ----------------------------------------------------------------

@pytest.mark.parametrize("mot_de_passe, confirmation, message", [
    (MOT_DE_PASSE, False, "Cochez la case"),
    ("mauvais-mot-de-passe", True, "Mot de passe incorrect"),
    ("", True, "Mot de passe incorrect"),
])
def test_sans_case_ou_avec_un_mauvais_mot_de_passe_le_compte_est_conserve(client, mot_de_passe, confirmation, message):
    _connecter(client)
    reponse = _supprimer(client, mot_de_passe, confirmation)

    assert reponse.status_code == 200 and message in reponse.get_data(as_text=True)
    assert EMAIL in _emails() and _est_connecte(client)


def test_sans_jeton_csrf_la_suppression_est_refusee():
    app, contexte = _preparer(ConfigTestAvecCsrf)
    try:
        client = app.test_client()
        with client.session_transaction() as session:
            session["_user_id"] = str(db.session.scalar(db.select(Utilisateur.id_utilisateur).filter_by(email=EMAIL)))
        reponse = client.post("/compte/supprimer", data={"mot_de_passe": MOT_DE_PASSE, "confirmation": "on"})
        assert reponse.status_code == 400
        assert EMAIL in _emails()
    finally:
        db.session.remove()
        db.drop_all()
        contexte.pop()


# --- La suppression ----------------------------------------------------------------------------------------------------

def test_le_compte_est_supprime_de_la_base_et_l_utilisateur_deconnecte(client):
    _connecter(client)
    with client.session_transaction() as session:
        session["id_session"] = "sess_du_compte"

    reponse = _supprimer(client)

    assert reponse.status_code == 302 and reponse.headers["Location"].endswith("/")
    assert _emails() == {AUTRE_EMAIL}
    assert not _est_connecte(client)
    with client.session_transaction() as session:
        assert "id_session" not in session


def test_un_message_confirme_la_suppression(client):
    _connecter(client)
    reponse = client.post("/compte/supprimer", data={"mot_de_passe": MOT_DE_PASSE, "confirmation": "on"},
                          follow_redirects=True)
    assert "Votre compte a été supprimé" in reponse.get_data(as_text=True)


def test_les_autres_comptes_ne_sont_pas_touches(client):
    _connecter(client)
    _supprimer(client)
    autre = db.session.execute(db.select(Utilisateur).filter_by(email=AUTRE_EMAIL)).scalar_one()
    assert autre.verifier_mot_de_passe(MOT_DE_PASSE) and autre.consentement_rgpd is True


def test_apres_suppression_on_ne_peut_plus_se_connecter_mais_l_email_est_reutilisable(client):
    _connecter(client)
    _supprimer(client)

    _connecter(client)
    assert not _est_connecte(client)

    client.post("/compte/inscription", data={"email": EMAIL, "mot_de_passe": MOT_DE_PASSE, "consentement": "on"})
    assert EMAIL in _emails()


def test_le_cookie_se_souvenir_de_moi_est_aussi_efface(client):
    _connecter(client, souvenir=True)
    reponse = _supprimer(client)
    cookies = [c for c in reponse.headers.getlist("Set-Cookie") if c.startswith("remember_token=")]
    assert cookies and "Expires=Thu, 01 Jan 1970" in cookies[0]


def test_si_la_base_echoue_le_compte_est_conserve_et_l_utilisateur_prevenu(client, monkeypatch):
    _connecter(client)

    def echec():
        raise SQLAlchemyError("base indisponible")

    monkeypatch.setattr(db.session, "commit", echec)
    reponse = _supprimer(client)
    monkeypatch.undo()

    assert reponse.status_code == 200
    assert "La suppression a échoué" in reponse.get_data(as_text=True)
    assert EMAIL in _emails() and _est_connecte(client)