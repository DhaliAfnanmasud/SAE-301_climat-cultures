import json
from pathlib import Path

CATEGORIES_EVOLUTION = {
    "amelioration": {
        "libelle": "Amélioration",
        "icone": "bi-arrow-up-circle-fill",
        "couleur": "success"
    },
    "stable": {
        "libelle": "Stable",
        "icone": "bi-dash-circle-fill",
        "couleur": "primary"
    },
    "degradation": {
        "libelle": "Dégradation",
        "icone": "bi-arrow-down-circle-fill",
        "couleur": "danger"
    },
    "divergence": {
        "libelle": "Divergence des modèles",
        "icone": "bi-exclamation-triangle-fill",
        "couleur": "warning"
    },
    "donnees_insuffisantes": {
        "libelle": "Données insuffisantes",
        "icone": "bi-question-circle-fill",
        "couleur": "secondary"
    }
}


def charger_decalages(chemin, autoriser_fictif=False):
    """Charge les données de décalage fournies par DATA."""

    with Path(chemin).open(encoding="utf-8") as fichier:
        donnees = json.load(fichier)

    if not isinstance(donnees, dict):
        raise ValueError("Format JSON invalide.")

    meta = donnees.get("meta")
    decalages = donnees.get("decalages")

    if not isinstance(meta, dict) or not isinstance(decalages, list):
        raise ValueError("Structure JSON invalide.")

    if type(meta.get("exemple_fictif")) is not bool:
        raise ValueError("Nature des données non précisée.")

    if meta["exemple_fictif"] and not autoriser_fictif:
        raise ValueError("Données fictives non autorisées.")

    if meta.get("nb_decalages") != len(decalages):
        raise ValueError("Nombre de décalages incohérent.")

    if not all(isinstance(d, dict) for d in decalages):
        raise ValueError("Résultats invalides.")

    return donnees


def preparer_cultures(decalages):
    """Regroupe les résultats et les compteurs par culture."""

    cultures = {}

    for ligne in decalages:
        culture = ligne["culture"]

        if culture not in cultures:
            cultures[culture] = {
                "communes": [],
                "compteurs": {
                    categorie: 0
                    for categorie in CATEGORIES_EVOLUTION
                }
            }

        cultures[culture]["communes"].append(ligne)

        categorie = ligne["evolution_globale"]

        if categorie not in CATEGORIES_EVOLUTION:
            categorie = "donnees_insuffisantes"

        cultures[culture]["compteurs"][categorie] += 1

    return dict(sorted(cultures.items()))