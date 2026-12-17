# export_donnees.py : sort les resultats de Fact_Indicateur en JSON pour la partie DEV
# (courbes d'incertitude, cartes, affichage de la qualite des donnees).
#
# Lancement (meme fenetre PowerShell, avec les 4 variables DB_HOST, DB_NAME, DB_USER, DB_PASSWORD) :
#     python export_donnees.py
# Ca cree donnees_j42.json a cote du script (le nom date de J4.2, on le garde pour ne pas casser ce qui le lit ;
# le contenu suit la version de calcul en cours, voir meta.version_calcul).
# Le mot de passe n'est jamais ecrit dans le fichier, il vient des variables d'environnement.

import json
import os
import sys
from datetime import datetime

SORTIE = "donnees_j42.json"
from calcul_indicateurs import VERSION_CALCUL   # la meme version que le calcul (on ne lit que ces lignes)
MODELE_REPERE = "MRI_AGCM3_2_S"   # le modele repere (id 1 dans Dim_Modele)
INDICATEURS = ("jours_gel", "gdd", "jours_stress_thermique", "bilan_hydrique_mm")


def lire_base():
    """Lit Fact_Indicateur + les dimensions (meme requete que graphiques.py, avec les champs qualite en plus)."""
    manque = [v for v in ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD") if not os.environ.get(v)]
    if manque:
        sys.exit("Variables d'environnement manquantes : " + ", ".join(manque))
    import pymysql
    conn = pymysql.connect(host=os.environ["DB_HOST"], user=os.environ["DB_USER"],
                           password=os.environ["DB_PASSWORD"], database=os.environ["DB_NAME"],
                           charset="utf8mb4")
    sql = """SELECT c.nom_commune, c.latitude, c.longitude, cu.nom_culture, t.horizon, m.code_api,
                    f.jours_gel, f.gdd, f.jours_stress_thermique, f.bilan_hydrique_mm, v.libelle,
                    f.serie_incomplete, f.nb_annees, f.nb_annees_incompletes, f.nb_jours_ignores
             FROM Fact_Indicateur f
             JOIN Dim_Commune c ON c.id_commune = f.id_commune
             JOIN Dim_Culture cu ON cu.id_culture = f.id_culture
             JOIN Dim_Temps t ON t.id_temps = f.id_temps
             JOIN Dim_Modele m ON m.id_modele = f.id_modele
             JOIN Dim_Verdict v ON v.id_verdict = f.id_verdict
             WHERE f.version_calcul = %s
             ORDER BY c.nom_commune, cu.nom_culture, t.horizon, m.code_api"""
    with conn.cursor() as cur:
        cur.execute(sql, (VERSION_CALCUL,))
        lignes = cur.fetchall()
    conn.close()
    cles = ["commune", "lat", "lon", "culture", "horizon", "modele",
            "jours_gel", "gdd", "jours_stress_thermique", "bilan_hydrique_mm", "verdict",
            "serie_incomplete", "nb_annees", "nb_annees_incompletes", "nb_jours_ignores"]
    return [dict(zip(cles, l)) for l in lignes]


def en_nombre(x):
    # la base renvoie des Decimal, on les passe en float pour le JSON
    return None if x is None else float(x)


def fourchette(modeles):
    """min / max / repere de chaque indicateur sur les modeles d'une meme commune + culture + horizon."""
    res = {}
    for nom in INDICATEURS:
        valeurs = [m[nom] for m in modeles if m[nom] is not None]
        repere = [m[nom] for m in modeles if m["modele"] == MODELE_REPERE and m[nom] is not None]
        res[nom] = {
            "min": min(valeurs) if valeurs else None,
            "max": max(valeurs) if valeurs else None,
            "repere": repere[0] if repere else None,
            "nb_modeles": len(valeurs),
        }
    return res


def construire(lignes):
    """Transforme la liste de lignes en structure commune -> culture -> horizon -> modeles."""
    communes = {}
    for l in lignes:
        com = communes.setdefault(l["commune"], {"nom": l["commune"], "lat": en_nombre(l["lat"]),
                                                  "lon": en_nombre(l["lon"]), "cultures": {}})
        cul = com["cultures"].setdefault(l["culture"], {})
        hor = cul.setdefault(l["horizon"], {"modeles": []})
        hor["modeles"].append({
            "modele": l["modele"],
            "jours_gel": en_nombre(l["jours_gel"]),
            "gdd": en_nombre(l["gdd"]),
            "jours_stress_thermique": en_nombre(l["jours_stress_thermique"]),
            "bilan_hydrique_mm": en_nombre(l["bilan_hydrique_mm"]),
            "verdict": l["verdict"],
            "qualite": {
                "serie_incomplete": bool(l["serie_incomplete"]),
                "nb_annees": l["nb_annees"],
                "nb_annees_incompletes": l["nb_annees_incompletes"],
                "nb_jours_ignores": l["nb_jours_ignores"],
            },
        })
    # fourchette + verdicts une fois que tous les modeles sont dans la liste
    for com in communes.values():
        for cul in com["cultures"].values():
            for hor in cul.values():
                mods = hor["modeles"]
                hor["fourchette"] = fourchette(mods)
                hor["fourchette_valide"] = len(mods) >= 2
                hor["verdicts_concordants"] = len({m["verdict"] for m in mods}) == 1
    return {
        "meta": {
            "genere_le": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "version_calcul": VERSION_CALCUL,
            "modele_repere": MODELE_REPERE,
            "verdict_provisoire": False,
            "note": "Projections climatiques Open-Meteo (pas des previsions). "
                    "Regle de verdict finale validee par l'equipe (chaleur, stress thermique, gel ; seuils calibres par culture).",
            "nb_lignes": len(lignes),
        },
        "communes": list(communes.values()),
    }


def main():
    lignes = lire_base()
    if not lignes:
        sys.exit("Aucune ligne lue : verifie la version_calcul et la connexion.")
    donnees = construire(lignes)
    with open(SORTIE, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=2)
    print(f"{len(lignes)} lignes exportees dans {SORTIE} ({len(donnees['communes'])} communes).")


if __name__ == "__main__":
    main()
