import pytest
from flask import Flask
from sqlalchemy import text

from app.extensions import db
from app.services.calcul_indicateurs import VERSION_CALCUL
from app.services.indicateurs import lire_indicateurs


PARAMETRES = {
    "id_commune": 13,
    "id_culture": 1,
    "id_temps": 2,
    "id_modele": 1,
}


@pytest.fixture
def base_de_test():
    # Base temporaire pour ne jamais modifier AlwaysData.
    app = Flask(__name__)
    app.config["TESTING"] = True
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"

    db.init_app(app)

    with app.app_context():
        db.session.execute(text("""
            CREATE TABLE Fact_Indicateur (
                id_commune INTEGER,
                id_culture INTEGER,
                id_temps INTEGER,
                id_modele INTEGER,
                id_session TEXT,
                id_utilisateur INTEGER,
                id_verdict INTEGER,
                jours_gel REAL,
                gdd REAL,
                jours_stress_thermique REAL,
                bilan_hydrique_mm REAL,
                version_calcul TEXT,
                serie_incomplete INTEGER,
                nb_annees INTEGER,
                nb_annees_incompletes INTEGER,
                nb_jours_ignores INTEGER,
                date_calcul TEXT,
                UNIQUE (
                    id_commune, id_culture,
                    id_temps, id_modele
                )
            )
        """))

        db.session.execute(text("""
            INSERT INTO Fact_Indicateur VALUES (
                13, 1, 2, 1, 'session_test', 5,
                1, 3.0, 1800.0, 8.0, -120.0,
                :version, 0, 10, 1, 2, '2026-11-30'
            )
        """), {"version": VERSION_CALCUL})

        db.session.commit()

        yield


def test_resultat_existant(base_de_test):
    resultat = lire_indicateurs(**PARAMETRES)

    assert resultat is not None
    assert resultat["jours_gel"] == 3.0
    assert resultat["gdd"] == 1800.0
    assert resultat["jours_stress_thermique"] == 8.0
    assert resultat["bilan_hydrique_mm"] == -120.0


@pytest.mark.parametrize("champ,valeur", [
    ("id_commune", 99),
    ("id_culture", 2),
    ("id_temps", 1),
    ("id_modele", 2),
])
def test_resultat_non_correspondant(base_de_test, champ, valeur):
    parametres = {**PARAMETRES, champ: valeur}

    assert lire_indicateurs(**parametres) is None


def test_ancienne_version_non_reutilisee(base_de_test):
    db.session.execute(text("""
        UPDATE Fact_Indicateur
        SET version_calcul = 'j3-annee'
    """))

    assert lire_indicateurs(**PARAMETRES) is None


def test_resultat_partage_entre_visiteurs(base_de_test):
    premier = lire_indicateurs(**PARAMETRES)

    db.session.execute(text("""
        UPDATE Fact_Indicateur
        SET id_session = 'autre_session',
            id_utilisateur = 99
    """))

    second = lire_indicateurs(**PARAMETRES)

    assert premier is not None
    assert premier == second
    assert "id_session" not in second
    assert "id_utilisateur" not in second


def test_resultat_colza_reutilisable(base_de_test):
    db.session.execute(text("""
        UPDATE Fact_Indicateur
        SET id_culture = 3
    """))

    parametres = {**PARAMETRES, "id_culture": 3}

    assert lire_indicateurs(**parametres) is not None


def test_serie_incomplete_non_reutilisee(base_de_test):
    db.session.execute(text("""
        UPDATE Fact_Indicateur
        SET serie_incomplete = 1
    """))

    assert lire_indicateurs(**PARAMETRES) is None


def test_resultat_sans_completude_non_reutilise(base_de_test):
    db.session.execute(text("""
        UPDATE Fact_Indicateur
        SET nb_annees = NULL
    """))

    assert lire_indicateurs(**PARAMETRES) is None


def test_resultat_sans_gdd_non_reutilise(base_de_test):
    db.session.execute(text("""
        UPDATE Fact_Indicateur
        SET gdd = NULL
    """))

    assert lire_indicateurs(**PARAMETRES) is None


def test_informations_completude_conservees(base_de_test):
    resultat = lire_indicateurs(**PARAMETRES)

    assert resultat["serie_incomplete"] == 0
    assert resultat["nb_annees"] == 10
    assert resultat["nb_annees_incompletes"] == 1
    assert resultat["nb_jours_ignores"] == 2
    assert resultat["version_calcul"] == VERSION_CALCUL


def test_bilan_hydrique_null_accepte(base_de_test):
    db.session.execute(text("""
        UPDATE Fact_Indicateur
        SET bilan_hydrique_mm = NULL
    """))

    resultat = lire_indicateurs(**PARAMETRES)

    assert resultat is not None
    assert resultat["bilan_hydrique_mm"] is None