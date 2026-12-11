import json
import math
from pathlib import Path

CATEGORIES_EVOLUTION = {
    "amelioration": {
        "symbole": "▲",
        "libelle": "Amélioration",
        "icone": "bi-arrow-up-circle-fill",
        "couleur": "success"
    },
    "stable": {
        "symbole": "●",
        "libelle": "Stable",
        "icone": "bi-dash-circle-fill",
        "couleur": "primary"
    },
    "degradation": {
        "symbole": "▼",
        "libelle": "Dégradation",
        "icone": "bi-arrow-down-circle-fill",
        "couleur": "danger"
    },
    "divergence": {
        "symbole": "◆",
        "libelle": "Divergence des modèles",
        "icone": "bi-exclamation-triangle-fill",
        "couleur": "warning"
    },
    "donnees_insuffisantes": {
        "symbole": "■",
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

    if (type(meta.get("nb_decalages")) is not int
            or meta["nb_decalages"] != len(decalages)):
        raise ValueError("Nombre de décalages incohérent.")

    if type(meta.get("verdict_provisoire")) is not bool:
        raise ValueError("Règle de verdict non précisée.")

    couples = set()
    for ligne in decalages:
        verifier_decalage(ligne)
        couple = (ligne["commune"], ligne["culture"])
        if couple in couples:
            raise ValueError("Couple commune/culture en double.")
        couples.add(couple)

    return donnees


def verifier_decalage(ligne):
    """Vérifie les champs utilisés par l'interface, sans recalcul DATA."""
    if not isinstance(ligne, dict):
        raise ValueError("Résultat invalide.")
    for cle in ("commune", "culture", "evolution_globale"):
        if not isinstance(ligne.get(cle), str) or not ligne[cle].strip():
            raise ValueError(f"Champ invalide : {cle}.")
    if ligne["evolution_globale"] not in CATEGORIES_EVOLUTION:
        raise ValueError("Catégorie d'évolution inconnue.")
    accord = ligne.get("accord_modeles")
    if "accord_modeles" not in ligne or (accord is not None and type(accord) is not bool):
        raise ValueError("Accord des modèles invalide.")

    modeles = ligne.get("modeles")
    if not isinstance(modeles, list) or not all(isinstance(m, dict) for m in modeles):
        raise ValueError("Liste des modèles invalide.")
    for modele in modeles:
        for cle in ("modele", "verdict_reference", "verdict_2050", "evolution"):
            if not isinstance(modele.get(cle), str):
                raise ValueError(f"Champ de modèle invalide : {cle}.")
    qualite = ligne.get("qualite")
    if qualite is not None and (not isinstance(qualite, dict)
                               or not isinstance(qualite.get("raison"), str)):
        raise ValueError("Qualité des données invalide.")

    indicateurs = ligne.get("indicateurs")
    if not isinstance(indicateurs, dict):
        raise ValueError("Indicateurs invalides.")
    for horizon in ("reference", "2050"):
        valeurs = indicateurs.get(horizon)
        if not isinstance(valeurs, dict):
            raise ValueError("Horizon invalide.")
        for cle in ("jours_gel", "gdd", "jours_stress_thermique", "bilan_hydrique_mm"):
            f = valeurs.get(cle)
            if not isinstance(f, dict) or type(f.get("nb_modeles")) is not int:
                raise ValueError("Fourchette invalide.")
            if f["nb_modeles"] not in (0, 1, 2):
                raise ValueError("Nombre de modèles invalide.")
            for champ in ("min", "max", "repere"):
                if champ not in f or (f[champ] is not None and
                        (type(f[champ]) not in (int, float) or not math.isfinite(f[champ]))):
                    raise ValueError("Valeur de fourchette invalide.")
            if f["nb_modeles"] == 0:
                if any(f[champ] is not None for champ in ("min", "max", "repere")):
                    raise ValueError("Fourchette sans modèle incohérente.")
            elif f["min"] is None or f["max"] is None or f["min"] > f["max"]:
                raise ValueError("Bornes de fourchette incohérentes.")
            elif f["nb_modeles"] == 1 and f["min"] != f["max"]:
                raise ValueError("Fourchette à un modèle incohérente.")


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
