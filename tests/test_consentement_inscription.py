"""Consentement RGPD à l'inscription : case obligatoire, jamais précochée et liée à la politique de confidentialité."""

import re
import pytest
from app import create_app
from app.config import DevConfig
from app.extensions import db
from app.models import Utilisateur

EMAIL = "camille@exemple.fr"
MOT_DE_PASSE = "Motdepasse123"


class ConfigTest(DevConfig):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False


@pytest.fixture
def client():
    app = create_app(ConfigTest)
    with app.app_context():
        db.create_all()
        yield app.test_client()
        db.session.remove()
        db.drop_all()


def _nombre_de_comptes():
    return db.session.scalar(db.select(db.func.count()).select_from(Utilisateur))


def test_sans_la_case_cochee_aucun_compte_n_est_cree(client):
    reponse = client.post("/compte/inscription", data={"email": EMAIL, "mot_de_passe": MOT_DE_PASSE})
    assert reponse.status_code == 200
    assert _nombre_de_comptes() == 0
    assert "Vous devez accepter" in reponse.get_data(as_text=True)


def test_une_valeur_de_consentement_autre_que_on_est_refusee(client):
    for valeur in ("", "off", "oui", "true"):
        client.post("/compte/inscription",
                    data={"email": EMAIL, "mot_de_passe": MOT_DE_PASSE, "consentement": valeur})
    assert _nombre_de_comptes() == 0


def test_avec_la_case_cochee_le_consentement_et_sa_date_sont_enregistres(client):
    client.post("/compte/inscription",
                data={"email": EMAIL, "mot_de_passe": MOT_DE_PASSE, "consentement": "on"})
    utilisateur = db.session.execute(db.select(Utilisateur).filter_by(email=EMAIL)).scalar_one()
    assert utilisateur.consentement_rgpd is True
    assert utilisateur.date_consentement is not None


def test_la_case_est_obligatoire_et_jamais_precochee(client):
    page = client.get("/compte/inscription").get_data(as_text=True)
    case = re.search(r'<input[^>]*id="consentement"[^>]*>', page, re.S).group(0)
    assert 'type="checkbox"' in case
    assert "required" in case
    assert "checked" not in case


def test_la_case_a_une_etiquette_et_renvoie_vers_la_politique_de_confidentialite(client):
    page = client.get("/compte/inscription").get_data(as_text=True)
    assert 'for="consentement"' in page
    assert 'href="/rgpd"' in page


def test_la_page_inscription_informe_avant_le_consentement(client):
    page = " ".join(client.get("/compte/inscription").get_data(as_text=True).split())
    assert "Nous conservons uniquement votre adresse e-mail et votre mot de passe" in page
    assert "jusqu'à la suppression de votre compte" in page