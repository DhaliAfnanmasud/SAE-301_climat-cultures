"""Parcours RGPD complet : inscription, connexion, effacement visiteur, suppression de compte.

Ces tests vérifient que le consentement, les cookies, l'effacement, la suppression, que la politique de
confidentialité fonctionnent et décrit bien les données réellement stockées.
"""

import re
import pytest
from app import create_app
from app.config import DevConfig
from app.extensions import db
from app.models import Utilisateur

EMAIL = "alex@exemple.fr"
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


def _page(client, adresse):
    return client.get(adresse, follow_redirects=True).get_data(as_text=True)


def _emails():
    return set(db.session.scalars(db.select(Utilisateur.email)))


def _est_connecte(client):
    with client.session_transaction() as session:
        return "_user_id" in session


# --- Le parcours complet ---------------------------------------------------------------------------------------------------

def test_parcours_complet_inscription_connexion_effacement_puis_suppression(client):
    # 1. Un visiteur lit la politique et voit l'information sur les cookies et le bouton d'effacement.
    politique = _page(client, "/rgpd")
    assert 'id="info-cookies"' in politique and 'action="/rgpd/effacer"' in politique

    # 2. L'inscription est impossible sans consentement, possible avec.
    client.post("/compte/inscription", data={"email": EMAIL, "mot_de_passe": MOT_DE_PASSE})
    assert _emails() == set()
    client.post("/compte/inscription", data={"email": EMAIL, "mot_de_passe": MOT_DE_PASSE, "consentement": "on"})
    assert _emails() == {EMAIL}

    # 3. Connexion, puis la page « Mon compte » propose la suppression.
    client.post("/compte/connexion", data={"email": EMAIL, "mot_de_passe": MOT_DE_PASSE})
    assert _est_connecte(client)
    assert 'href="/compte/supprimer"' in _page(client, "/compte/mon-compte")

    # 4. « Effacer mes données » déconnecte mais ne supprime pas le compte.
    client.post("/rgpd/effacer")
    assert not _est_connecte(client) and _emails() == {EMAIL}

    # 5. Reconnexion, puis suppression du compte : un mot de passe faux ne supprime rien, le bon oui.
    client.post("/compte/connexion", data={"email": EMAIL, "mot_de_passe": MOT_DE_PASSE})
    client.post("/compte/supprimer", data={"mot_de_passe": "faux-mot-de-passe", "confirmation": "on"})
    assert _emails() == {EMAIL}
    client.post("/compte/supprimer", data={"mot_de_passe": MOT_DE_PASSE, "confirmation": "on"})
    assert _emails() == set() and not _est_connecte(client)

    # 6. Plus aucune donnée du compte nulle part : connexion impossible, page protégée fermée.
    client.post("/compte/connexion", data={"email": EMAIL, "mot_de_passe": MOT_DE_PASSE})
    assert not _est_connecte(client)
    assert client.get("/compte/mon-compte").status_code == 302


# --- La politique décrit ce qui est réellement stocké ------------------------------------------------------------------------

# Chaque colonne de la table Utilisateur doit être expliquée dans la politique de confidentialité.
MENTION_DANS_LA_POLITIQUE = {
    "id_utilisateur": "Date de création du compte",   # simple numéro interne rattaché au compte
    "email": "Adresse e-mail",
    "mot_de_passe_hash": "Mot de passe",
    "date_creation": "Date de création du compte",
    "consentement_rgpd": "Consentement",
    "date_consentement": "Consentement",
}


def test_chaque_donnee_stockee_pour_un_compte_est_expliquee_dans_la_politique(client):
    colonnes = {colonne.name for colonne in Utilisateur.__table__.columns}
    inconnues = colonnes - set(MENTION_DANS_LA_POLITIQUE)
    assert not inconnues, (
        f"Nouvelle donnée personnelle {sorted(inconnues)} : ajoutez-la à la politique de "
        "confidentialité (rgpd.html) puis à MENTION_DANS_LA_POLITIQUE."
    )
    politique = _page(client, "/rgpd")
    for mention in set(MENTION_DANS_LA_POLITIQUE.values()):
        assert mention in politique, mention


def test_le_mot_de_passe_n_est_jamais_stocke_en_clair(client):
    client.post("/compte/inscription", data={"email": EMAIL, "mot_de_passe": MOT_DE_PASSE, "consentement": "on"})
    utilisateur = db.session.execute(db.select(Utilisateur).filter_by(email=EMAIL)).scalar_one()
    assert MOT_DE_PASSE not in utilisateur.mot_de_passe_hash


# --- Pas de lien mort, pas de formulaire sans protection ------------------------------------------------------------------------

PAGES_A_PARCOURIR = ["/", "/rgpd", "/faq", "/contact", "/assistance", "/compte/inscription", "/compte/connexion"]


def _liens_internes(html):
    for adresse in re.findall(r'href="(/[^"]*)"', html):
        if not adresse.startswith(("/static", "/analyse")) and not adresse.startswith("//"):
            yield adresse


def test_les_liens_internes_des_pages_publiques_menent_quelque_part(client):
    for page in PAGES_A_PARCOURIR:
        for adresse in _liens_internes(client.get(page).get_data(as_text=True)):
            chemin, _, ancre = adresse.partition("#")
            reponse = client.get(chemin or page)
            assert reponse.status_code in (200, 302), f"{adresse} (depuis {page}) : {reponse.status_code}"
            if ancre and reponse.status_code == 200:
                assert f'id="{ancre}"' in reponse.get_data(as_text=True), f"ancre manquante : {adresse}"


def test_chaque_formulaire_en_post_contient_un_jeton_csrf(client):
    client.post("/compte/inscription", data={"email": EMAIL, "mot_de_passe": MOT_DE_PASSE, "consentement": "on"})
    client.post("/compte/connexion", data={"email": EMAIL, "mot_de_passe": MOT_DE_PASSE})
    for page in ["/rgpd", "/compte/inscription", "/compte/mon-compte", "/compte/supprimer"]:
        html = _page(client, page)
        for formulaire in re.findall(r"<form[^>]*method=\"post\"[^>]*>.*?</form>", html, re.S):
            assert 'name="csrf_token"' in formulaire, f"{page} : formulaire sans jeton CSRF"