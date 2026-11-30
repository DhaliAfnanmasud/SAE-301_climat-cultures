import pytest


@pytest.fixture(autouse=True)
def desactiver_ecriture_bdd(monkeypatch):
    """Empêche les tests d'écrire dans la base partagée."""
    monkeypatch.setenv("ENREGISTRER_FACT", "0")