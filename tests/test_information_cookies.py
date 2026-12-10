"""Information sur les cookies : visible partout, et fidèle à ce que fait vraiment l'application."""

import pytest

from app import create_app
from app.config import DevConfig, ProdConfig
from app.extensions import db
from app.models import Utilisateur

EMAIL = "lea@exemple.fr"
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
        utilisateur = Utilisateur(email=EMAIL)
        utilisateur.definir_mot_de_passe(MOT_DE_PASSE)
        utilisateur.donner_consentement()
        db.session.add(utilisateur)
        db.session.commit()
        yield app.test_client()
        db.session.remove()
        db.drop_all()


def _cookies_poses(reponse):
    """Les en-têtes Set-Cookie d'une réponse, un par cookie."""
    return reponse.headers.getlist("Set-Cookie")


def _connecter(client, souvenir=False):
    donnees = {"email": EMAIL, "mot_de_passe": MOT_DE_PASSE}
    if souvenir:
        donnees["souvenir"] = "on"
    return client.post("/compte/connexion", data=donnees)


# --- L'information est visible ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("adresse", ["/", "/rgpd", "/faq", "/compte/connexion", "/compte/inscription"])
def test_l_information_sur_les_cookies_est_dans_le_pied_de_page_de_chaque_page(client, adresse):
    page = " ".join(client.get(adresse).get_data(as_text=True).split())
    assert 'id="info-cookies"' in page
    assert "uniquement des cookies nécessaires à son fonctionnement" in page
    assert 'href="/rgpd#cookies"' in page


def test_le_lien_en_savoir_plus_mene_a_la_section_cookies_de_la_politique(client):
    page = client.get("/rgpd").get_data(as_text=True)
    assert 'id="cookies"' in page


def test_pas_de_bandeau_accepter_refuser(client):
    page = client.get("/").get_data(as_text=True).lower()
    assert "tout accepter" not in page and "tout refuser" not in page


# --- Ce que dit la politique est vrai ----------------------------------------------------------------------------------

def test_le_cookie_de_session_est_invisible_pour_le_javascript_et_limite_aux_sites_amis(client):
    cookie = next(c for c in _cookies_poses(_connecter(client)) if c.startswith("session="))
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie


def test_le_cookie_de_session_disparait_a_la_fermeture_du_navigateur(client):
    cookie = next(c for c in _cookies_poses(_connecter(client)) if c.startswith("session="))
    assert "Expires" not in cookie and "Max-Age" not in cookie


def test_sans_se_souvenir_de_moi_aucun_cookie_de_memorisation(client):
    assert not [c for c in _cookies_poses(_connecter(client)) if c.startswith("remember_token=")]


def test_avec_se_souvenir_de_moi_le_cookie_existe_puis_disparait_a_la_deconnexion(client):
    avec = [c for c in _cookies_poses(_connecter(client, souvenir=True)) if c.startswith("remember_token=")]
    assert avec and "HttpOnly" in avec[0]

    apres = [c for c in _cookies_poses(client.post("/compte/deconnexion")) if c.startswith("remember_token=")]
    assert apres and "Expires=Thu, 01 Jan 1970" in apres[0]  # cookie effacé par le serveur


def test_en_production_les_cookies_sont_reserves_au_https():
    assert ProdConfig.SESSION_COOKIE_SECURE is True
    assert ProdConfig.REMEMBER_COOKIE_SECURE is True


def test_aucun_cookie_de_suivi_n_est_pose(client):
    noms = {c.split("=", 1)[0] for c in _cookies_poses(_connecter(client, souvenir=True))}
    assert noms <= {"session", "remember_token"}