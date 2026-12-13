"""Droit d'accès : export JSON des données d'un compte."""
import json
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app import create_app
from app.config import DevConfig
from app.extensions import db
from app.models import Utilisateur
from app.services.export_donnees import exporter_donnees

EMAIL = "alice@exemple.fr"
MOT_DE_PASSE = "Motdepasse123"
ADRESSE = "/compte/exporter-mes-donnees"


class ConfigTest(DevConfig):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False


# --- Contenu de l'export (sans base de données) -------------------------------------

def _compte(**extra):
    valeurs = dict(email=EMAIL, date_creation=datetime(2026, 12, 1, 9, 30), consentement_rgpd=True,
                   date_consentement=datetime(2026, 12, 1, 9, 30), mot_de_passe_hash="scrypt:32768:8:1$secret$abc")
    valeurs.update(extra)
    return SimpleNamespace(**valeurs)


def test_l_export_contient_les_donnees_du_compte():
    export = exporter_donnees(_compte(), maintenant=datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc))

    assert export["genere_le"] == "2026-12-15T08:00:00Z"
    assert export["compte"] == {
        "email": EMAIL, "date_creation": "2026-12-01T09:30:00", "consentement_rgpd": True,
        "date_consentement": "2026-12-01T09:30:00",
    }


def test_l_export_ne_contient_jamais_le_mot_de_passe_meme_chiffre():
    texte = json.dumps(exporter_donnees(_compte()), ensure_ascii=False)

    assert "scrypt" not in texte and "secret" not in texte and "mot_de_passe_hash" not in texte


def test_dates_absentes_deviennent_null():
    export = exporter_donnees(_compte(date_creation=None, consentement_rgpd=False, date_consentement=None))

    assert export["compte"]["date_creation"] is None and export["compte"]["date_consentement"] is None
    assert export["compte"]["consentement_rgpd"] is False


def test_l_export_explique_ce_qui_n_y_figure_pas():
    remarques = " ".join(exporter_donnees(_compte())["remarques"])

    assert "mot de passe" in remarques and "partagés entre tous les visiteurs" in remarques


# --- Route (base SQLite en mémoire) ---------------------------------------------------

@pytest.fixture
def client():
    app = create_app(ConfigTest)
    with app.app_context():
        db.create_all()
        yield app.test_client()
        db.session.remove()
        db.drop_all()


def _creer_et_connecter(client, email=EMAIL):
    client.post("/compte/inscription", data={"email": email, "mot_de_passe": MOT_DE_PASSE, "consentement": "on"})
    client.post("/compte/connexion", data={"email": email, "mot_de_passe": MOT_DE_PASSE})


def test_l_export_exige_d_etre_connecte(client):
    reponse = client.get(ADRESSE)

    assert reponse.status_code == 302 and "/compte/connexion" in reponse.headers["Location"]


def test_l_export_est_un_fichier_json_a_telecharger_et_non_mis_en_cache(client):
    _creer_et_connecter(client)

    reponse = client.get(ADRESSE)

    assert reponse.status_code == 200
    assert reponse.mimetype == "application/json"
    assert "attachment" in reponse.headers["Content-Disposition"] and ".json" in reponse.headers["Content-Disposition"]
    assert reponse.headers["Cache-Control"] == "no-store"
    assert reponse.headers["X-Content-Type-Options"] == "nosniff"


def test_l_export_ne_contient_que_les_donnees_du_compte_connecte(client):
    _creer_et_connecter(client, "alice@exemple.fr")
    client.post("/compte/deconnexion")
    _creer_et_connecter(client, "bob@exemple.fr")

    contenu = json.loads(client.get(ADRESSE).get_data(as_text=True))

    assert contenu["compte"]["email"] == "bob@exemple.fr"
    assert "alice@exemple.fr" not in json.dumps(contenu)
    assert contenu["compte"]["consentement_rgpd"] is True
    assert "mot_de_passe_hash" not in json.dumps(contenu)


def test_la_page_mon_compte_propose_le_telechargement(client):
    _creer_et_connecter(client)

    page = client.get("/compte/mon-compte").get_data(as_text=True)

    assert ADRESSE in page and "Télécharger mes données" in page