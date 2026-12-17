# export_decalage.py : sort le decalage des zones de culture d'ici 2050 en JSON pour la partie DEV
# (page "zones 2050" de Malik : carte, selecteur de culture, tableau).
#
# Lancement (meme fenetre PowerShell, avec DB_HOST, DB_NAME, DB_USER, DB_PASSWORD) :
#     python export_decalage.py
# Ca cree donnees_decalage_2050.json a cote du script.
# Le mot de passe n'est jamais ecrit dans le fichier, il vient des variables d'environnement.
# Il faut export_donnees.py et calcul_indicateurs.py dans le meme dossier (on reutilise leur code).

import json
import sys
from datetime import datetime

from export_donnees import lire_base, fourchette, en_nombre, MODELE_REPERE, INDICATEURS
from calcul_indicateurs import VERSION_CALCUL

SORTIE = "donnees_decalage_2050.json"
RANG = {"viable": 0, "menacee": 1, "non_viable": 2}   # plus le rang est grand, pire c'est
EVO_MODELE = {1: "se_degrade", 0: "stable", -1: "s_ameliore"}
EVO_GLOBALE = {"se_degrade": "degradation", "stable": "stable", "s_ameliore": "amelioration"}


def evolution(verdict_ref, verdict_2050):
    """Compare les deux verdicts d'un meme modele : se_degrade, stable ou s_ameliore."""
    diff = RANG[verdict_2050] - RANG[verdict_ref]
    if diff > 0:
        return EVO_MODELE[1]
    if diff < 0:
        return EVO_MODELE[-1]
    return EVO_MODELE[0]


def categorie_globale(evolutions, nb_modeles_attendus, serie_incomplete):
    """Donne la categorie d'evolution globale (regle proposee a Malik)."""
    if len(evolutions) < nb_modeles_attendus or serie_incomplete:
        return "donnees_insuffisantes"
    if len(set(evolutions)) > 1:
        return "divergence"
    return EVO_GLOBALE[evolutions[0]]


def construire_decalage(lignes, nb_modeles_attendus=2):
    # on range les lignes : (commune, culture) -> modele -> horizon -> ligne
    groupes = {}
    coord = {}
    cultures = set()
    for l in lignes:
        coord[l["commune"]] = (en_nombre(l["lat"]), en_nombre(l["lon"]))
        cultures.add(l["culture"])
        groupes.setdefault((l["commune"], l["culture"]), {}).setdefault(l["modele"], {})[l["horizon"]] = l
    # un couple commune + culture qui n'a aucune ligne est quand meme exporte (donnees insuffisantes)
    for commune in coord:
        for culture in cultures:
            groupes.setdefault((commune, culture), {})

    resultat = []
    for (commune, culture), par_modele in sorted(groupes.items()):
        modeles = []
        evolutions = []
        incomplete = False
        raisons = []
        ind_ref, ind_2050 = [], []     # pour les fourchettes : tout ce qui existe, meme si un horizon manque
        if not par_modele:
            raisons.append("aucune ligne en base pour cette commune et cette culture")
        for nom_modele in sorted(par_modele, key=lambda m: (m != MODELE_REPERE, m)):   # le repere en premier
            h = par_modele[nom_modele]
            for horizon, liste in (("reference", ind_ref), ("2050", ind_2050)):
                if horizon in h:
                    liste.append(dict(h[horizon], **{k: en_nombre(h[horizon][k]) for k in INDICATEURS}))
            if "reference" not in h or "2050" not in h:
                raisons.append(f"{nom_modele} : un des deux horizons manque")
                continue
            r, f = h["reference"], h["2050"]
            if r["verdict"] not in RANG or f["verdict"] not in RANG:   # verdict null ou inconnu
                raisons.append(f"{nom_modele} : verdict indisponible")
                continue
            evo = evolution(r["verdict"], f["verdict"])
            evolutions.append(evo)
            modeles.append({"modele": nom_modele, "verdict_reference": r["verdict"],
                            "verdict_2050": f["verdict"], "evolution": evo})
            if r["serie_incomplete"] or f["serie_incomplete"]:
                incomplete = True
                raisons.append(f"{nom_modele} : serie incomplete")
        if len(evolutions) < nb_modeles_attendus and not raisons:
            raisons.append("il manque un modele")
        cat = categorie_globale(evolutions, nb_modeles_attendus, incomplete)
        ligne = {
            "commune": commune, "lat": coord[commune][0], "lon": coord[commune][1],
            "culture": culture, "modeles": modeles,
            "indicateurs": {"reference": fourchette(ind_ref), "2050": fourchette(ind_2050)},
            "accord_modeles": None if cat == "donnees_insuffisantes" else cat != "divergence",
            "evolution_globale": cat,
        }
        if cat == "donnees_insuffisantes":
            ligne["qualite"] = {"raison": " ; ".join(raisons)}
        resultat.append(ligne)

    return {
        "meta": {
            "exemple_fictif": False,   # le fichier d'exemple a True, les vraies donnees False
            "genere_le": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "version_calcul": VERSION_CALCUL,
            "verdict_provisoire": False,
            "modele_repere": MODELE_REPERE,
            "valeurs_verdict": ["viable", "menacee", "non_viable"],
            "valeurs_evolution_modele": ["se_degrade", "stable", "s_ameliore"],
            "valeurs_evolution_globale": ["amelioration", "degradation", "stable",
                                          "divergence", "donnees_insuffisantes"],
            "regle_evolution_globale": "2 modeles avec la meme evolution = cette evolution ; "
                                       "evolutions differentes = divergence ; "
                                       "ligne manquante ou serie incomplete = donnees_insuffisantes",
            "note": "Projections climatiques Open-Meteo (pas des previsions). "
                    "Regle de verdict finale validee par l'equipe (chaleur, stress thermique, gel ; seuils calibres par culture).",
            "nb_decalages": len(resultat),
        },
        "decalages": resultat,
    }


def main():
    lignes = lire_base()
    if not lignes:
        sys.exit("Aucune ligne lue : verifie la version_calcul et la connexion.")
    donnees = construire_decalage(lignes)
    with open(SORTIE, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=2)
    stats = {}
    for d in donnees["decalages"]:
        stats[d["evolution_globale"]] = stats.get(d["evolution_globale"], 0) + 1
    print(f"{len(donnees['decalages'])} decalages exportes dans {SORTIE}")
    print("Repartition :", stats)


if __name__ == "__main__":
    main()
