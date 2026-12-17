import json
from pathlib import Path
from app.services.openmeteo_client import recuperer_series_commune, valider_commune

COMMUNES_A_EXPORTER = [1, 6, 12, 13]
ID_CULTURE = 1

HORIZON_PASSE = {
    "id_temps": 1,
    "date_debut": "2010-01-01",
    "date_fin": "2020-12-31",
}

HORIZON_2050 = {
    "id_temps": 2,
    "date_debut": "2040-01-01",
    "date_fin": "2050-12-31",
}

# Adapte les codes API des 3 modèles si besoin
MODELES = [
    (1, "MRI_AGCM3_2_S"),
    (2, "CMCC_CM2_VHR4"),
    (3, "EC_Earth3P_HR"),
]

dossier_sortie = Path("export_series")
dossier_sortie.mkdir(exist_ok=True)


def creer_payload(id_commune, commune, horizon, id_modele, code_api):
    resultat = recuperer_series_commune(
        id_commune, code_api, horizon["date_debut"], horizon["date_fin"]
    )
    return {
        "id_commune": resultat["id_commune"],
        "code_insee": commune["code_insee"],
        "id_culture": ID_CULTURE,
        "id_temps": horizon["id_temps"],
        "id_modele": id_modele,
        "id_session": "sess_export_calibration",
        "id_utilisateur": None,
        "latitude": resultat["latitude"],
        "series": resultat["series"],
    }


for id_commune in COMMUNES_A_EXPORTER:
    commune_csv = valider_commune(id_commune)

    id_mod_rep, code_rep = MODELES[0]
    payload_passe = creer_payload(id_commune, commune_csv, HORIZON_PASSE, id_mod_rep, code_rep)
    (dossier_sortie / f"commune_{id_commune}_passe.json").write_text(
        json.dumps(payload_passe, ensure_ascii=False), encoding="utf-8"
    )

    for id_mod, code_api in MODELES:
        payload_futur = creer_payload(id_commune, commune_csv, HORIZON_2050, id_mod, code_api)
        (dossier_sortie / f"commune_{id_commune}_2040_2050_m{id_mod}.json").write_text(
            json.dumps(payload_futur, ensure_ascii=False), encoding="utf-8"
        )

print("Terminé :", dossier_sortie.resolve())