"""Régénère le tableau de app/templates/main/_donnees_cartes.html à partir de donnees_j42.json.

Usage (depuis data/) :
    python generer_tableau_cartes.py donnees_j42.json ../app/templates/main/_donnees_cartes.html

Seul le bloc  {% set lignes = { ... } %}  et la date de la 1re ligne sont réécrits ;
le reste du template (macro, en-têtes du tableau) n'est pas touché.
"""
import json
import re
import sys

SLUGS = [("mais_grain", "Maïs grain"), ("tournesol", "Tournesol"),
         ("colza", "Colza"), ("pomme_de_terre", "Pomme de terre")]
HORIZONS = [("reference", "Référence (2015–2025)"), ("2050", "2050 (2040–2050)")]
MODELES = [("MRI_AGCM3_2_S", "MRI-AGCM3.2S"), ("CMCC_CM2_VHR4", "CMCC-CM2-VHR4")]
VERDICTS = {"viable": "Viable", "menacee": "Menacée", "non_viable": "Non viable"}


def fr(x):
    return f"{x:.1f}".replace(".", ",")


def lignes_depuis_json(donnees):
    resultat = {slug: [] for slug, _ in SLUGS}
    for commune in donnees["communes"]:
        for slug, nom_culture in SLUGS:
            culture = commune["cultures"].get(nom_culture)
            if not culture:
                continue
            for cle_h, lib_h in HORIZONS:
                modeles = {m["modele"]: m for m in culture.get(cle_h, {}).get("modeles", [])}
                for cle_m, lib_m in MODELES:
                    m = modeles.get(cle_m)
                    if not m:
                        continue
                    q = m["qualite"]
                    resultat[slug].append([
                        commune["nom"], lib_h, lib_m,
                        fr(m["jours_gel"]), fr(m["gdd"]), fr(m["jours_stress_thermique"]),
                        fr(m["bilan_hydrique_mm"]), VERDICTS[m["verdict"]],
                        str(q["nb_annees"]), str(q["nb_annees_incompletes"]),
                        str(q["nb_jours_ignores"]), "Oui" if q["serie_incomplete"] else "Non",
                    ])
    return resultat


def bloc_jinja(lignes):
    parties = []
    for slug, _ in SLUGS:
        rows = ",\n".join(
            "    [" + ", ".join("'" + v + "'" for v in r) + "]" for r in lignes[slug])
        parties.append(f"  '{slug}': [\n{rows}\n  ]")
    return "{% set lignes = {\n" + ",\n".join(parties) + "\n} %}"


def main(chemin_json, chemin_html):
    with open(chemin_json, encoding="utf-8") as f:
        donnees = json.load(f)
    with open(chemin_html, encoding="utf-8", newline="") as f:
        html = f.read()
    fin_de_ligne = "\r\n" if "\r\n" in html else "\n"
    html = html.replace("\r\n", "\n")

    motif = re.compile(r"\{% set lignes = \{.*?\n\} %\}", re.S)
    if not motif.search(html):
        sys.exit("Bloc '{% set lignes = {...} %}' introuvable dans le template.")
    lignes = lignes_depuis_json(donnees)
    html = motif.sub(lambda _: bloc_jinja(lignes), html, count=1)

    date = donnees["meta"]["genere_le"][:10].split("-")
    html = re.sub(r"\(export DATA du [0-9/]+\)",
                  f"(export DATA du {date[2]}/{date[1]}/{date[0]})", html, count=1)

    with open(chemin_html, "w", encoding="utf-8", newline="") as f:
        f.write(html.replace("\n", fin_de_ligne))
    print({slug: len(r) for slug, r in lignes.items()}, "lignes écrites dans", chemin_html)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
