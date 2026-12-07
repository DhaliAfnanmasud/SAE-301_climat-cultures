"""Tests de la comparaison des modèles climatiques (J4.2) sur /analyse/resultat."""

from decimal import Decimal
from unittest.mock import MagicMock, patch

from flask import template_rendered

from app import create_app

ROUTES = "app.blueprints.analyse.routes"
URL = "/analyse/resultat?commune=13&culture=1&horizon=2"  # horizon choisi : 2050

COMMUNE = {"id_commune": 13, "nom": "Toulouse", "latitude": 43.60, "longitude": 1.44}
CULTURE = {"id_culture": 1, "nom": "Maïs grain", "mois_debut": 4, "mois_fin": 10}
HORIZONS = {
    1: {"id_temps": 1, "libelle": "reference (2015–2025)",
        "date_debut": "2015-01-01", "date_fin": "2025-12-31"},
    2: {"id_temps": 2, "libelle": "2050 (2040–2050)",
        "date_debut": "2040-01-01", "date_fin": "2050-12-31"},
}
MODELES = {
    1: {"id_modele": 1, "code_api": "MRI_AGCM3_2_S", "nom": "MRI-AGCM3.2S"},
    2: {"id_modele": 2, "code_api": "CMCC_CM2_VHR4", "nom": "CMCC-CM2-VHR4"},
}
# Jours de stress thermique par (modèle, horizon). 2050 : valeurs réelles de DATA.
STRESS = {(1, 1): 8.0, (2, 1): 9.5, (1, 2): 14.7, (2, 2): 20.7}


def _indicateurs(id_modele, id_temps):
    """Résultat simulé de calculer_indicateurs : MRI viable, CMCC menacée."""
    return {
        "id_commune": 13, "id_culture": 1, "id_temps": id_temps, "id_modele": id_modele,
        "jours_gel": 0.0, "gdd": 2900.0,
        "jours_stress_thermique": STRESS[(id_modele, id_temps)],
        "bilan_hydrique_mm": -400.0, "id_verdict": id_modele,
        "nb_annees": 11, "nb_annees_incompletes": 0, "serie_incomplete": False,
        "nb_jours_ignores": 0, "mois_debut": 4, "mois_fin": 10,
    }

def _page(pannes=(), en_base=None, climat=None, series_cache=None):
    """Affiche la page avec des modèles en panne et des résultats déjà en base."""
    en_base = en_base or {}
    # Par défaut, Open-Meteo ne répond pas : un test n'appelle jamais la vraie API.
    climat = climat or MagicMock(side_effect=RuntimeError("API coupée pendant les tests"))

    def construire_payload(commune, culture, horizon, id_modele, id_session, id_utilisateur=None):
        if id_modele in pannes or (id_modele, int(horizon)) in pannes:
            raise RuntimeError("Service indisponible.")
        return {"id_modele": id_modele, "id_temps": int(horizon), "series": []}

    def lire_indicateurs(id_commune, id_culture, id_temps, id_modele):
        ligne = en_base.get((id_modele, id_temps))
        return dict(ligne) if ligne else None

    faux_payload = MagicMock(side_effect=construire_payload)
    app = create_app()
    variables = {}

    def capturer(sender, template, context, **extra):
        variables.update(context)

    with template_rendered.connected_to(capturer, app), patch.multiple(
        ROUTES,
        lire_commune=MagicMock(return_value=COMMUNE),
        lire_culture=MagicMock(return_value=CULTURE),
        lire_horizon=MagicMock(side_effect=lambda id_temps: HORIZONS[int(id_temps)]),
        lire_horizons=MagicMock(return_value=[HORIZONS[1], HORIZONS[2]]),
        lire_modele=MagicMock(side_effect=lambda id_modele: MODELES.get(id_modele)),
        lire_indicateurs=MagicMock(side_effect=lire_indicateurs),
        lire_series_cache=MagicMock(return_value=series_cache),
        recuperer_climat=climat,
        construire_payload=faux_payload,
        calculer_indicateurs=MagicMock(
            side_effect=lambda p: _indicateurs(p["id_modele"], p["id_temps"])
        ),
    ):
        reponse = app.test_client().get(URL)
    return reponse, variables, faux_payload

def test_tous_les_modeles_repondent():
    reponse, v, _ = _page()

    assert reponse.status_code == 200
    stress = v["fourchette"]["indicateurs"]["jours_stress_thermique"]
    assert (stress["min"], stress["max"], stress["repere"]) == (14.7, 20.7, 14.7)
    assert v["fourchette"]["fourchette_valide"] is True
    assert v["modeles_en_echec"] == []
    # par_modele : repère en premier, verdict traduit pour l'affichage
    assert [(m["nom"], m["est_repere"]) for m in v["par_modele"]] == [
        ("MRI-AGCM3.2S", True), ("CMCC-CM2-VHR4", False)]
    assert [m["libelle_verdict"] for m in v["par_modele"]] == ["Viable", "Menacée"]
    assert v["modele_graphique"] == "MRI-AGCM3.2S"


def test_un_modele_en_panne_nempeche_pas_les_autres():
    reponse, v, _ = _page(pannes={2})

    assert reponse.status_code == 200
    assert [m["nom"] for m in v["par_modele"]] == ["MRI-AGCM3.2S"]
    assert v["modeles_en_echec"] == ["CMCC-CM2-VHR4"]
    assert v["fourchette"]["fourchette_valide"] is False  # un seul modèle : pas de fourchette


def test_repere_en_panne_le_modele_suivant_prend_le_relais():
    reponse, v, _ = _page(pannes={1})

    assert reponse.status_code == 200
    assert v["fourchette"]["repere_present"] is False
    assert v["fourchette"]["indicateurs"]["jours_stress_thermique"]["repere"] is None
    assert v["modele_graphique"] == "CMCC-CM2-VHR4"
    assert "Verdict : Menacée" in reponse.get_data(as_text=True)


def test_tous_les_modeles_en_panne_page_erreur():
    reponse, _, _ = _page(pannes={1, 2})

    assert reponse.status_code == 503
    page = reponse.get_data(as_text=True)
    assert "Service indisponible." in page and "Réessayer" in page


def test_modele_absent_de_dim_modele_compte_comme_un_echec():
    with patch(f"{ROUTES}.MODELES_COMPARES", [1, 2, 99]):
        reponse, v, _ = _page()

    assert reponse.status_code == 200
    assert v["modeles_en_echec"] == ["Modèle n° 99"]
    assert v["fourchette"]["nb_modeles"] == 2


def test_par_horizon_contient_tous_les_horizons():
    _, v, faux_payload = _page()

    assert [(h["libelle"], h["est_selectionne"]) for h in v["par_horizon"]] == [
        ("reference (2015–2025)", False), ("2050 (2040–2050)", True)]
    reference = v["par_horizon"][0]["fourchette"]["indicateurs"]["jours_stress_thermique"]
    assert (reference["min"], reference["max"]) == (8.0, 9.5)
    assert faux_payload.call_count == 4  # 2 modèles x 2 horizons


def test_horizon_sans_aucun_modele_reste_dans_par_horizon():
    reponse, v, _ = _page(pannes={(1, 1), (2, 1)})  # tout en panne sur la référence

    assert reponse.status_code == 200  # l'horizon choisi (2050) fonctionne
    reference = v["par_horizon"][0]
    assert reference["fourchette"] is None
    assert reference["par_modele"] == []
    assert reference["modeles_en_echec"] == ["MRI-AGCM3.2S", "CMCC-CM2-VHR4"]


def test_resultat_relu_en_base_et_resultat_calcule_ensemble():

    ligne = {"id_verdict": 1, "jours_gel": Decimal("0.0"), "gdd": Decimal("2854.7"),
             "jours_stress_thermique": Decimal("14.7"), "bilan_hydrique_mm": Decimal("-351.0"),
             "serie_incomplete": 0, "nb_annees": 11, "nb_annees_incompletes": 0,
             "nb_jours_ignores": 0}
    reponse, v, faux_payload = _page(en_base={(1, 2): ligne})

    assert reponse.status_code == 200
    assert faux_payload.call_count == 3  # MRI 2050 n'est pas recalculé
    mri = v["par_modele"][0]
    assert mri["jours_stress_thermique"] == 14.7
    assert isinstance(mri["jours_stress_thermique"], float)  # plus de DECIMAL
    stress = v["fourchette"]["indicateurs"]["jours_stress_thermique"]
    assert (stress["min"], stress["max"]) == (14.7, 20.7)




# Graphique d'un résultat relu en base : séries absentes du cache serveur.
LIGNE_BASE = {"id_verdict": 1, "jours_gel": 0.0, "gdd": 2854.7,
              "jours_stress_thermique": 14.7, "bilan_hydrique_mm": -351.0,
              "serie_incomplete": 0, "nb_annees": 11, "nb_annees_incompletes": 0,
              "nb_jours_ignores": 0}
TOUT_EN_BASE = {(m, h): LIGNE_BASE for m in (1, 2) for h in (1, 2)}
DAILY = {
    "time": ["2050-06-01", "2050-06-02"],
    "temperature_2m_min": [15.0, 16.0],
    "temperature_2m_max": [28.0, 30.0],
    "temperature_2m_mean": [21.5, 23.0],
    "precipitation_sum": [0.0, 2.4],
}


def test_series_absentes_du_cache_recuperees_pour_le_graphique():
    climat = MagicMock(return_value=DAILY)
    reponse, v, faux_payload = _page(en_base=TOUT_EN_BASE, climat=climat)

    assert reponse.status_code == 200
    faux_payload.assert_not_called()  # indicateurs relus en base, pas recalculés
    # Un seul appel : le modèle affiché (MRI) sur l'horizon choisi (2050).
    climat.assert_called_once_with(43.60, 1.44, "MRI_AGCM3_2_S", "2040-01-01", "2050-12-31")
    assert v["nb_jours"] == 2
    assert v["donnees"]["labels"] == ["2050-06"]


def test_series_deja_en_cache_pas_dappel_a_open_meteo():
    climat = MagicMock(return_value=DAILY)
    series = [{"date": "2050-06-01", "t_min": 15.0, "t_max": 28.0, "t_moy": 21.5, "precip": 0.0}]
    reponse, v, _ = _page(en_base=TOUT_EN_BASE, climat=climat, series_cache=series)

    assert reponse.status_code == 200
    climat.assert_not_called()
    assert v["nb_jours"] == 1


def test_open_meteo_en_panne_page_affichee_sans_graphique():
    reponse, v, _ = _page(en_base=TOUT_EN_BASE)  # climat par défaut : RuntimeError

    assert reponse.status_code == 200
    assert v["donnees"] is None
    assert v["par_modele"][0]["jours_stress_thermique"] == 14.7
    assert "Graphique climatique non disponible" in reponse.get_data(as_text=True)