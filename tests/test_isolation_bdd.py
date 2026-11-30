import pytest
import pymysql

from sqlalchemy.engine import make_url
from app.config import DevConfig, ProdConfig


def test_configuration_bdd_isolee():
    """Verifie que les tests n'utilisent pas la BDD partagee."""
    for config in (DevConfig, ProdConfig):
        url = make_url(config.SQLALCHEMY_DATABASE_URI)

        assert url.host == "127.0.0.1"
        assert url.database == "test_only"


def test_connexion_mariadb_interdite():
    """Verifie qu'une connexion reelle est bloquee."""
    with pytest.raises(
        pytest.fail.Exception,
        match="Connexion MariaDB interdite"
    ):
        pymysql.connect(
            host="127.0.0.1",
            user="test_only"
        )