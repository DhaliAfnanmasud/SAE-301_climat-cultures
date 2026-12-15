"""Tests DEV B du J4.3 : fichiers locaux, aucune BDD de production."""
import json
from pathlib import Path

import pytest
from app import create_app
from app.config import Config
from app.services.zones_2050 import charger_decalages, preparer_cultures

EXEMPLE = Path(__file__).parent / "fixtures/exemple_decalage_2050.json"


class ConfigTest(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    ZONES_2050_FICHIER = EXEMPLE


def ecrire(tmp_path, donnees):
    chemin = tmp_path / "decalages.json"
    chemin.write_text(json.dumps(donnees, ensure_ascii=False), encoding="utf-8")
    return chemin


def exemple():
    return charger_decalages(EXEMPLE, autoriser_fictif=True)


@pytest.fixture
def app():
    return create_app(ConfigTest)


def test_fichier_exemple():
    donnees = exemple()
    assert donnees["meta"]["exemple_fictif"] is True
    assert len(donnees["decalages"]) == 6


def test_refus_fictif_par_defaut():
    with pytest.raises(ValueError, match="fictives"):
        charger_decalages(EXEMPLE)


@pytest.mark.parametrize("culture, attendus", [
    ("Colza", [0, 0, 0, 1, 1]),
    ("Maïs grain", [0, 1, 1, 0, 0]),
    ("Tournesol", [1, 0, 0, 0, 1]),
])
def test_compteurs(culture, attendus):
    groupe = preparer_cultures(exemple()["decalages"])[culture]
    cles = ("amelioration", "stable", "degradation", "divergence", "donnees_insuffisantes")
    assert [groupe["compteurs"][cle] for cle in cles] == attendus
    assert sum(groupe["compteurs"].values()) == len(groupe["communes"]) == 2


def test_route_et_donnees_accessibles(app):
    reponse = app.test_client().get("/zones-2050")
    assert reponse.status_code == 200
    page = reponse.get_data(as_text=True)
    assert "Données fictives" in page
    assert "projections climatiques" in page
    assert "La règle de verdict est provisoire" not in page
    assert "Les verdicts utilisent les seuils de viabilité propres à chaque culture." in page
    assert 'id="interface-zones-2050" hidden' in page
    assert 'id="marqueurs-zones-2050"' in page
    assert 'class="defilement-carte-zones" tabindex="0" role="region"' in page
    assert 'aria-describedby="aide-carte-zones"' in page
    assert 'id="selecteur-commune-zones"' in page
    assert 'id="selecteur-culture"' in page
    assert 'role="status"' in page
    assert page.count('data-tableau-culture=') == 3
    assert page.count('data-index-zone=') == 6
    assert page.count('<summary>Fourchettes de ') == 6
    assert "JavaScript est indisponible" in page
    assert 'scope="col"' in page and 'scope="row"' in page
    assert "Divergence des modèles" in page
    assert "Non disponible" in page
    assert "1 modèle" in page and "2 modèles" in page
    assert "-160,0 à -110,0" in page
    assert "Viable → Non viable" in page


@pytest.mark.parametrize("cas", ["absent", "json_invalide", "structure_invalide", "compteur_invalide", "couple_duplique", "ligne_incomplete", "fourchette_invalide"])
def test_route_repli(app, tmp_path, cas):
    chemin = tmp_path / "decalages.json"
    if cas == "json_invalide":
        chemin.write_text("{", encoding="utf-8")
    elif cas == "structure_invalide":
        chemin = ecrire(tmp_path, [])
    elif cas != "absent":
        donnees = exemple()
        if cas == "compteur_invalide":
            donnees["meta"]["nb_decalages"] = 0
        elif cas == "couple_duplique":
            donnees["decalages"][1] = donnees["decalages"][0]
        elif cas == "ligne_incomplete":
            del donnees["decalages"][0]["culture"]
        elif cas == "fourchette_invalide":
            donnees["decalages"][0]["indicateurs"]["2050"]["gdd"]["min"] = "invalide"
        chemin = ecrire(tmp_path, donnees)
    app.config["ZONES_2050_FICHIER"] = chemin
    reponse = app.test_client().get("/zones-2050")
    assert reponse.status_code == 200
    page = reponse.get_data(as_text=True)
    assert "Les données de comparaison ne sont pas encore disponibles" in page
    assert 'id="donnees-zones-2050"' not in page


def test_route_refuse_fictif_hors_tests(app):
    app.config["TESTING"] = False
    page = app.test_client().get("/zones-2050").get_data(as_text=True)
    assert "Les données de comparaison ne sont pas encore disponibles" in page
    assert 'id="donnees-zones-2050"' not in page


def test_fourchettes_independantes_des_modeles_comparables(app, tmp_path):
    donnees = exemple()
    ligne = donnees["decalages"][0]  # Bordeaux, Colza : un modèle comparable
    ligne["indicateurs"]["reference"]["gdd"]["max"] = 2400
    ligne["indicateurs"]["reference"]["gdd"]["nb_modeles"] = 2
    app.config["ZONES_2050_FICHIER"] = ecrire(tmp_path, donnees)
    page = app.test_client().get("/zones-2050").get_data(as_text=True)
    assert "2\u202f300,0 à 2\u202f400,0 (2 modèles)" in page
    assert "2\u202f600,0 (1 modèle)" in page

def test_avertissement_si_regle_provisoire(app, tmp_path):
    donnees = exemple()
    donnees["meta"]["verdict_provisoire"] = True
    app.config["ZONES_2050_FICHIER"] = ecrire(tmp_path, donnees)
    page = app.test_client().get("/zones-2050").get_data(as_text=True)
    assert "La règle de verdict est provisoire" in page


def test_coherence_exports_reels():
    dossier = Path(__file__).resolve().parents[1] / "app/static/img/data"
    zones = charger_decalages(dossier / "donnees_decalage_2050.json")
    cartes = json.loads((dossier / "donnees_j42.json").read_text(encoding="utf-8"))
    assert zones["meta"]["version_calcul"] == cartes["meta"]["version_calcul"]
    assert zones["meta"]["verdict_provisoire"] is cartes["meta"]["verdict_provisoire"] is False
    assert len(zones["decalages"]) == 64
    assert cartes["meta"]["nb_lignes"] == 256
    communes = {c["nom"]: c["cultures"] for c in cartes["communes"]}
    for ligne in zones["decalages"]:
        horizons = communes[ligne["commune"]][ligne["culture"]]
        for horizon, champ in (("reference", "verdict_reference"), ("2050", "verdict_2050")):
            assert horizons[horizon]["fourchette"] == ligne["indicateurs"][horizon]
            verdicts = {m["modele"]: m["verdict"] for m in horizons[horizon]["modeles"]}
            assert verdicts == {m["modele"]: m[champ] for m in ligne["modeles"]}
