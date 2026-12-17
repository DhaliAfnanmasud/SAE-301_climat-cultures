# graphiques.py - jalon 4.5 (DATA, regle de verdict finale) : courbes d'evolution + cartes
# Lit Fact_Indicateur (base en ligne) et fabrique des images PNG dans le dossier "graphiques".
#
# Utilisation :
#   python graphiques.py              -> lit la base (variables DB_HOST, DB_NAME, DB_USER, DB_PASSWORD)
#   python graphiques.py --csv x.csv  -> lit un fichier csv (pour tester sans la base)
#
# Il faut matplotlib : pip install matplotlib   (et pymysql si on lit la base)

import textwrap
import argparse
import csv
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                      # pas de fenetre, on enregistre juste les images
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

import unicodedata

from calcul_indicateurs import CULTURES, VERSION_CALCUL, REGLE_VERDICT_DEFAUT, REGLES_VERDICT

SORTIE = Path("graphiques")
HORIZONS = ["reference", "2050"]
LABEL_HORIZON = {"reference": "Référence\n(2015-2025)", "2050": "Projection\n(2040-2050)"}
MODELES = ["MRI_AGCM3_2_S", "CMCC_CM2_VHR4"]
COULEUR_MODELE = {"MRI_AGCM3_2_S": "#1f5fa8", "CMCC_CM2_VHR4": "#d9730d"}
# verdicts : couleur + forme (pour ne pas dependre que de la couleur)
STYLE_VERDICT = {"viable": ("#2e8b57", "o", "Viable"),
                 "menacee": ("#e0a100", "s", "Menacée"),
                 "non_viable": ("#c0392b", "^", "Non viable")}
# une serie (commune + modele) est signalee par une * si, pour la culture, un des deux horizons
# a au moins ce nombre de jours ignores (sur les 11 ans). Les nombres viennent de la base (nb_jours_ignores),
# donc ils suivent le JSON et changent d'une culture a l'autre (la saison n'est pas la meme).
SEUIL_JOURS_IGNORES = 50

# decalage (en points) et alignement du nom de chaque ville sur la carte, pour que les noms ne se chevauchent pas
DECALAGE_NOM = {"Lyon": (8, -13, "left"), "Clermont-Ferrand": (-8, 5, "right"), "Montpellier": (-9, -14, "right"),
                "Avignon": (9, 3, "left"), "Paris": (-8, 5, "right"), "Brest": (6, 6, "left")}

# contour tres simplifie de la France metropolitaine (lon, lat), juste pour situer les villes
FRANCE = [(-4.8, 48.4), (-4.3, 48.7), (-3.0, 48.8), (-1.6, 48.7), (-1.5, 49.4), (-1.2, 49.7), (0.2, 49.7),
          (1.6, 50.2), (2.5, 51.1), (3.0, 50.8), (4.2, 50.0), (4.9, 49.8), (5.8, 49.5), (6.4, 49.5),
          (8.2, 49.0), (7.6, 48.0), (7.6, 47.6), (6.9, 47.4), (6.1, 46.4), (6.8, 46.0), (7.0, 45.9),
          (7.1, 45.3), (6.9, 44.4), (7.7, 44.1), (7.5, 43.8), (6.5, 43.2), (5.4, 43.2), (4.6, 43.4),
          (3.1, 43.1), (3.2, 42.4), (1.7, 42.5), (0.7, 42.8), (-0.7, 43.2), (-1.8, 43.4), (-1.2, 44.6),
          (-1.1, 45.5), (-1.2, 46.2), (-2.2, 47.0), (-2.5, 47.3), (-4.4, 47.8), (-4.8, 48.4)]


def lire_base():
    """Lit Fact_Indicateur + les dimensions dans la base."""
    manque = [v for v in ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD") if not os.environ.get(v)]
    if manque:
        sys.exit("Variables d'environnement manquantes : " + ", ".join(manque))
    import pymysql
    conn = pymysql.connect(host=os.environ["DB_HOST"], user=os.environ["DB_USER"],
                           password=os.environ["DB_PASSWORD"], database=os.environ["DB_NAME"],
                           charset="utf8mb4")
    sql = """SELECT c.nom_commune, c.latitude, c.longitude, cu.nom_culture, t.horizon, m.code_api,
                    f.jours_gel, f.gdd, f.jours_stress_thermique, f.bilan_hydrique_mm, v.libelle,
                    f.nb_jours_ignores
             FROM Fact_Indicateur f
             JOIN Dim_Commune c ON c.id_commune = f.id_commune
             JOIN Dim_Culture cu ON cu.id_culture = f.id_culture
             JOIN Dim_Temps t ON t.id_temps = f.id_temps
             JOIN Dim_Modele m ON m.id_modele = f.id_modele
             JOIN Dim_Verdict v ON v.id_verdict = f.id_verdict
             WHERE f.version_calcul = %s"""
    with conn.cursor() as cur:
        cur.execute(sql, (VERSION_CALCUL,))
        lignes = cur.fetchall()
    conn.close()
    cles = ["commune", "lat", "lon", "culture", "horizon", "modele", "gel", "gdd", "stress", "bilan", "verdict",
            "ignores"]
    return [dict(zip(cles, l)) for l in lignes]


def lire_csv(chemin):
    with open(chemin, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def indexer(lignes):
    """dictionnaire (commune, culture, horizon, modele) -> ligne, avec les nombres convertis."""
    d = {}
    for l in lignes:
        for k in ("lat", "lon", "gel", "gdd", "stress", "bilan"):
            l[k] = float(l[k])
        l["ignores"] = int(float(l.get("ignores") or 0))     # le csv de test peut ne pas avoir cette colonne
        d[(l["commune"], l["culture"], l["horizon"], l["modele"])] = l
    return d


def series_avec_trous(d, culture):
    """{(commune, modele): texte} pour les series de cette culture avec beaucoup de jours ignores."""
    trous = {}
    for (com, cu, h, m), l in d.items():
        if cu != culture or l["ignores"] < SEUIL_JOURS_IGNORES:
            continue
        # on prend les nombres des deux horizons pour que le texte colle au JSON
        ref = d.get((com, cu, "reference", m), {}).get("ignores", 0)
        p50 = d.get((com, cu, "2050", m), {}).get("ignores", 0)
        trous[(com, m)] = f"{ref} jours ignorés (référence), {p50} (2050)"
    return trous


def regle_culture(nom_culture):
    """Regle de verdict de la culture (seuils de stress et de gel propres a chaque culture, J4.5)."""
    for id_c, c in CULTURES.items():
        if c["nom"] == nom_culture:
            return {**REGLE_VERDICT_DEFAUT, **REGLES_VERDICT.get(id_c, {})}
    return REGLE_VERDICT_DEFAUT


def nom_fichier(nom_culture):
    """ex : 'Maïs grain' -> 'mais_grain' (minuscules, sans accent, comme les noms utilises par l'appli)."""
    sans_accent = unicodedata.normalize("NFD", nom_culture).encode("ascii", "ignore").decode()
    return sans_accent.lower().replace(" ", "_")


def saison_texte(nom_culture):
    """ex : 'avril à octobre' ou 'année entière', lu dans CULTURES du module."""
    mois = ["", "janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
            "septembre", "octobre", "novembre", "décembre"]
    for c in CULTURES.values():
        if c["nom"] == nom_culture:
            return "année entière" if c["saison"] is None else f"{mois[c['saison'][0]]} à {mois[c['saison'][1]]}"
    return ""


def courbes_stress(d, communes, culture):
    """Une image par culture : 16 petits graphiques (un par commune), reference -> 2050, 2 modeles."""
    fig, axes = plt.subplots(4, 4, figsize=(14, 12), sharey=True)
    ymax = max(l["stress"] for k, l in d.items() if k[1] == culture) * 1.1 + 5
    series_trous = series_avec_trous(d, culture)
    seuil_stress = regle_culture(culture)["stress_viable"]    # seuil propre a la culture
    ymax = max(ymax, seuil_stress * 1.5)
    for ax, com in zip(axes.flat, communes):
        vals = {m: [d[(com, culture, h, m)]["stress"] for h in HORIZONS] for m in MODELES if all((com, culture, h, m) in d for h in HORIZONS)}
        # zone entre les 2 modeles = incertitude
        if len(vals) == 2:
            ax.fill_between([0, 1], vals[MODELES[0]], vals[MODELES[1]], color="#888888", alpha=0.25, linewidth=0)
        for m, y in vals.items():
            ax.plot([0, 1], y, marker="o", color=COULEUR_MODELE[m], linewidth=2)
        # le stress ne rend jamais non viable : deux zones seulement (viable / menacee)
        ax.axhspan(0, seuil_stress, color="#2e8b57", alpha=0.08)
        ax.axhspan(seuil_stress, ymax, color="#e0a100", alpha=0.10)
        ax.set_xlim(-0.25, 1.25)
        ax.set_ylim(0, ymax)
        ax.set_xticks([0, 1])
        ax.set_xticklabels([LABEL_HORIZON[h] for h in HORIZONS], fontsize=8)
        trou = [m for (c, m) in series_trous if c == com]
        ax.set_title(com + (" *" if trou else ""), fontsize=11, fontweight="bold")
        ax.grid(axis="y", alpha=0.3)
    for ax in axes[:, 0]:
        ax.set_ylabel("Jours de stress\nthermique par an", fontsize=9)
    fig.suptitle(f"{culture} : évolution du stress thermique entre la période de référence et 2050\n"
                 f"(moyenne par an sur la saison de culture : {saison_texte(culture)})", fontsize=14, fontweight="bold")
    legende = [Line2D([0], [0], color=COULEUR_MODELE[m], marker="o", lw=2, label=f"Modèle {m.replace('_', '-')}") for m in MODELES]
    legende += [plt.Rectangle((0, 0), 1, 1, color="#888888", alpha=0.25, label="Écart entre les 2 modèles (incertitude)"),
                plt.Rectangle((0, 0), 1, 1, color="#2e8b57", alpha=0.2, label=f"Viable (≤ {seuil_stress} jours)"),
                plt.Rectangle((0, 0), 1, 1, color="#e0a100", alpha=0.25, label=f"Menacée (> {seuil_stress} jours)")]
    fig.legend(handles=legende, loc="lower center", bbox_to_anchor=(0.5, 0.0), ncol=4, fontsize=9, frameon=False)
    note = ("Ces graphiques montrent le stress thermique seul ; le verdict complet prend aussi en compte le GDD et le gel (le stress seul ne rend jamais non viable). "
            "Données : Open-Meteo, projections (2 modèles), pas des prévisions.")
    if series_trous:
        trous = "* " + " ; ".join(f"{c} ({m.replace('_','-')}) : {t}" for (c, m), t in sorted(series_trous.items())) \
                + " (valeurs manquantes sur 11 ans)."
    else:
        trous = "Aucune série avec beaucoup de valeurs manquantes pour cette culture."
    fig.text(0.5, 0.082, note, ha="center", fontsize=8, color="#444444")
    fig.text(0.5, 0.064, trous, ha="center", fontsize=8, color="#444444")
    fig.tight_layout(rect=(0, 0.105, 1, 0.94))
    fichier = SORTIE / f"courbes_stress_{nom_fichier(culture)}.png"
    fig.savefig(fichier, dpi=150)
    plt.close(fig)
    return fichier


def carte_verdict(d, communes, coords, culture):
    """Une image par culture : 4 cartes (reference/2050 x 2 modeles) avec le verdict de chaque commune."""
    fig, axes = plt.subplots(2, 2, figsize=(12, 12.5))
    series_trous = series_avec_trous(d, culture)
    for i, m in enumerate(MODELES):
        for j, h in enumerate(HORIZONS):
            ax = axes[i][j]
            xs, ys = zip(*FRANCE)
            ax.fill(xs, ys, color="#f1efe8", edgecolor="#999999", linewidth=1)
            for com in communes:
                l = d.get((com, culture, h, m))
                if not l:
                    continue
                lon, lat = coords[com]
                couleur, forme, _ = STYLE_VERDICT[l["verdict"]]
                ax.scatter(lon, lat, s=170, c=couleur, marker=forme, edgecolors="black", linewidths=0.8, zorder=3)
                nom = com + (" *" if (com, m) in series_trous else "")
                dx, dy, ha = DECALAGE_NOM.get(com, (7, 4, "left"))
                ax.annotate(nom, (lon, lat), xytext=(dx, dy), textcoords="offset points", fontsize=8.5, ha=ha, zorder=4)
            ax.set_xlim(-5.5, 9)
            ax.set_ylim(42, 51.5)
            ax.set_aspect(1.45)
            ax.set_title(f"{LABEL_HORIZON[h].replace(chr(10), ' ')} · modèle {m.replace('_', '-')}", fontsize=11)
            ax.set_xticks([])
            ax.set_yticks([])
    fig.suptitle(f"{culture} : la culture est-elle viable ? (saison : {saison_texte(culture)})", fontsize=15, fontweight="bold")
    legende = [Line2D([0], [0], marker=f, color="w", markerfacecolor=c, markeredgecolor="black", markersize=11, label=t)
               for c, f, t in STYLE_VERDICT.values()]
    fig.legend(handles=legende, loc="lower center", bbox_to_anchor=(0.5, 0.0), ncol=3, fontsize=11, frameon=False)
    sigma = REGLE_VERDICT_DEFAUT["marge_gdd_sigma"]   # marge sur le GDD = nb d'ecarts-types (J4.4)
    regle = regle_culture(culture)
    stress_max = regle["stress_viable"]
    gel_max = regle["gel_menacee"]
    if series_trous:
        trous = "* " + " ; ".join(f"{c} ({m.replace('_','-')}) : {t}" for (c, m), t in sorted(series_trous.items())) \
                + " (valeurs manquantes sur 11 ans)."
    else:
        trous = "Aucune série avec beaucoup de valeurs manquantes pour cette culture."
    # texte du bas coupé en lignes courtes, sinon il dépasse de l'image
    lignes = ["Verdict = le pire de 3 critères. Seule la chaleur peut donner « non viable ».",
              f"Chaleur : GDD sous le besoin de maturité = non viable ; moins de {sigma:g} écart-type au-dessus du besoin = menacée.",
              f"Stress thermique : plus de {stress_max} jours par an = menacée (jamais non viable à cause du stress seul).",
              f"Gel : plus de {gel_max} jours par an = menacée (jamais non viable). Le bilan hydrique n'entre pas dans le verdict.",
              "Seuils de stress et de gel calibrés sur les zones de production actuelles (quantile 90 %).",
              "Contour de la France simplifié. Source : Open-Meteo, projections climatiques."]
    lignes += textwrap.wrap(trous, 120)
    pas = 0.0175
    y = 0.04 + pas * len(lignes)
    for ligne in lignes:
        fig.text(0.5, y, ligne, ha="center", fontsize=8, color="#444444")
        y -= pas
    fig.tight_layout(rect=(0, 0.05 + pas * len(lignes), 1, 0.95), h_pad=3)
    fichier = SORTIE / f"carte_verdict_{nom_fichier(culture)}.png"
    fig.savefig(fichier, dpi=150)
    plt.close(fig)
    return fichier


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", help="lire un csv au lieu de la base")
    args = ap.parse_args()
    lignes = lire_csv(args.csv) if args.csv else lire_base()
    d = indexer(lignes)
    coords = {l["commune"]: (l["lon"], l["lat"]) for l in d.values()}
    communes = sorted(coords, key=lambda c: -coords[c][1])      # du nord au sud
    cultures = [c["nom"] for _, c in sorted(CULTURES.items())]
    SORTIE.mkdir(exist_ok=True)
    attendu = len(communes) * len(cultures) * len(HORIZONS) * len(MODELES)
    print(f"{len(d)} lignes lues (attendu : {attendu}).")
    if len(d) != attendu:
        print("ATTENTION : il manque des lignes, les graphiques seront incomplets.")
    for cu in cultures:
        print(courbes_stress(d, communes, cu))
        print(carte_verdict(d, communes, coords, cu))


if __name__ == "__main__":
    main()
