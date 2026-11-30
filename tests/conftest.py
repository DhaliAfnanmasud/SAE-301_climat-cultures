import os

import pytest
import pymysql


# Configuration fictive chargee avant les modules de l'application.
# Les tests ne doivent jamais utiliser la BDD partagee AlwaysData.
os.environ.update({
    "FLASK_ENV": "development",
    "DB_HOST": "127.0.0.1",
    "DB_NAME": "test_only",
    "DB_USER": "test_only",
    "DB_PASSWORD": "",
    "DATABASE_URL": "mysql+pymysql://test_only@127.0.0.1/test_only",
    "SECRET_KEY": "cle-test-uniquement",
    "ENREGISTRER_FACT": "0",
})


@pytest.fixture(autouse=True)
def desactiver_ecriture_bdd(monkeypatch):
    """Desactive les ecritures Flask par defaut pendant les tests."""
    monkeypatch.setenv("ENREGISTRER_FACT", "0")


@pytest.fixture(scope="session", autouse=True)
def bloquer_connexions_mariadb():
    """Interdit les connexions reelles a MariaDB pendant les tests."""

    def connexion_interdite(*args, **kwargs):
        pytest.fail(
            "Connexion MariaDB interdite pendant les tests.",
            pytrace=False
        )

    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(
            pymysql.connections.Connection,
            "connect",
            connexion_interdite
        )
        yield