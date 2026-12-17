# sensibilite.py - test de robustesse du verdict (SAE 3.01, pole DATA)
#
# Question posee : "si on change un seuil du verdict, est-ce que les conclusions changent ?"
# Methode : les indicateurs (gel, GDD, stress...) ne dependent PAS des seuils du verdict.
# On les calcule donc une seule fois a partir des series deja en cache (cache_series/),
# puis on rejoue seulement la regle de verdict avec des seuils modifies.
# Pour chaque variation on compte combien des 64 couples commune x culture changent
# de categorie d'evolution (stable / degradation / amelioration / divergence).
#
# Rien n'est ecrit en base, aucun appel API, pas de mot de passe.
#
# Usage (dans le dossier de calcul_tous.py, a cote de calcul_indicateurs.py et cache_series/) :
#   python sensibilite.py
#   python sensibilite.py --ref 1 --cible 2 --communes communes-reference.csv --sortie sensibilite.csv
#
# Categories d'evolution (definition utilisee ICI, a comparer avec celle de export_decalage.py) :
#   pour chaque modele : delta = verdict(cible) - verdict(reference)   (1 viable, 2 menacee, 3 non viable)
#   tous les modeles delta = 0       -> stable
#   tous delta > 0                   -> degradation
#   tous delta < 0                   -> amelioration
#   signes differents entre modeles  -> divergence

import argparse
import csv
import itertools
import json
import re
import sys
from collections import Counter
from pathlib import Path

import calcul_indicateurs as ci

DEMO = {(5, 3): "Paris - colza", (12, 3): "Bordeaux - colza",
        (16, 1): "Briancon - mais grain", (13, 1): "Toulouse - mais grain"}
FICHIER = re.compile(r"c(\d+)_m(\d+)_t(\d+)\.json$")


def lire_communes(chemin):
    """(latitudes, noms) par id_commune. Le nom est cherche dans 'nom' ou 'nom_commune'."""
    lats, noms = {}, {}
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            i = int(r["id_commune"])
            lats[i] = float(r["latitude"])
            noms[i] = r.get("nom") or r.get("nom_commune") or str(i)
    return lats, noms


def indexer_cache(dossier):
    """{(commune, modele, temps): fichier}"""
    idx = {}
    for f in Path(dossier).glob("c*_m*_t*.json"):
        m = FICHIER.search(f.name)
        if m:
            idx[tuple(int(x) for x in m.groups())] = f
    return idx


def calculer_base(idx, lats, t_ref, t_cible):
    """Indicateurs de base (independants des seuils de verdict) pour chaque couple."""
    base = {}   # (commune, culture, modele, temps) -> (gdd, stress, gel, sigma)
    series = {}
    for (c, m, t), f in sorted(idx.items()):
        if t not in (t_ref, t_cible) or c not in lats:
            continue
        series[(c, m, t)] = json.loads(f.read_text(encoding="utf-8"))
    for (c, m, t), serie in series.items():
        for cu in sorted(ci.CULTURES):
            r = ci.calculer_indicateurs({"id_commune": c, "id_culture": cu, "id_temps": t, "id_modele": m,
                                         "id_session": "", "id_utilisateur": None,
                                         "latitude": lats[c], "series": serie})
            base[(c, cu, m, t)] = (r["gdd"], r["jours_stress_thermique"], r["jours_gel"], r["gdd_ecart_type"])
    return base


def categories(base, regles, t_ref, t_cible):
    """Categorie d'evolution de chaque (commune, culture) avec un jeu de regles."""
    couples = sorted({(c, cu) for (c, cu, m, t) in base})
    modeles = sorted({m for (c, cu, m, t) in base})
    res = {}
    for c, cu in couples:
        deltas = []
        for m in modeles:
            if (c, cu, m, t_ref) not in base or (c, cu, m, t_cible) not in base:
                continue
            v = []
            for t in (t_ref, t_cible):
                gdd, stress, gel, sigma = base[(c, cu, m, t)]
                v.append(ci._verdict(gdd, stress, ci.CULTURES[cu], gel, regles[cu], sigma))
            deltas.append(v[1] - v[0])
        if not deltas:
            continue
        if all(d == 0 for d in deltas):
            res[(c, cu)] = "stable"
        elif all(d > 0 for d in deltas):
            res[(c, cu)] = "degradation"
        elif all(d < 0 for d in deltas):
            res[(c, cu)] = "amelioration"
        else:
            res[(c, cu)] = "divergence"
    return res


def appliquer(regle, param, valeur):
    """Applique une variation a UNE regle de culture.
    stress_viable : valeur = facteur multiplicatif de la valeur de la culture (0.8 = -20 %)
    gel_menacee   : valeur = decalage en jours (+1 = un jour de plus toleres), jamais en dessous de 0
    marge_gdd_sigma : valeur absolue (en ecarts-types)"""
    r = dict(regle)
    if param == "stress_viable":
        r[param] = regle[param] * valeur
    elif param == "gel_menacee":
        r[param] = max(0, regle[param] + valeur)
    else:
        r[param] = valeur
    return r


def regles_modifiees(param, valeur):
    """Regles de toutes les cultures, avec UN parametre varie autour de la valeur propre a chaque culture."""
    return {cu: appliquer(ci._regle(cu), param, valeur) for cu in ci.CULTURES}


# Grille de variation simultanee : on encadre chaque valeur actuelle d'environ +/- 30 a 35 %.
GRILLE = {
    "stress_viable": [0.67, 0.8, 1.0, 1.2, 1.33],   # facteurs : -33 %, -20 %, valeur calibree, +20 %, +33 %
    "gel_menacee": [-1, 0, 1, 2],                   # decalages en jours (jamais sous 0)
    "marge_gdd_sigma": [0.5, 0.84, 1.2],            # ecarts-types
}
SEUIL_ROBUSTE, SEUIL_SENSIBLE = 0.90, 0.70


def analyse_couples(base, cat0, noms, t_ref, t_cible, fichier):
    """Pour chaque couple : part des combinaisons de seuils qui donnent la MEME evolution que la regle actuelle."""
    noms_p = list(GRILLE)
    combos = [dict(zip(noms_p, v)) for v in itertools.product(*GRILLE.values())]
    identiques = Counter()
    autres = {k: Counter() for k in cat0}
    for combo in combos:
        regles = {}
        for cu in ci.CULTURES:
            r = ci._regle(cu)
            for p, v in combo.items():
                r = appliquer(r, p, v)
            regles[cu] = r
        cat = categories(base, regles, t_ref, t_cible)
        for k in cat0:
            if cat.get(k) == cat0[k]:
                identiques[k] += 1
            else:
                autres[k][cat.get(k)] += 1
    n = len(combos)
    lignes = []
    for k in sorted(cat0):
        part = identiques[k] / n
        niveau = "robuste" if part >= SEUIL_ROBUSTE else "sensible" if part >= SEUIL_SENSIBLE else "fragile"
        lignes.append({"commune": noms.get(k[0], k[0]), "culture": ci.CULTURES[k[1]]["nom"],
                       "evolution_actuelle": cat0[k], "part_identique": round(part, 3), "niveau": niveau,
                       "bascule_vers": ", ".join(f"{c} ({v})" for c, v in autres[k].most_common())})
    nb = Counter(l["niveau"] for l in lignes)
    print(f"\n=== ROBUSTESSE PAR COUPLE ({n} combinaisons de seuils testees en meme temps) ===")
    print(f"robuste (>= {SEUIL_ROBUSTE:.0%} identique) : {nb['robuste']}   sensible : {nb['sensible']}   "
          f"fragile (< {SEUIL_SENSIBLE:.0%}) : {nb['fragile']}   sur {len(lignes)} couples")
    # par evolution : une 'stable' fragile est plus genante qu'une 'divergence' (qui est deja un message d'incertitude)
    for evo in ("stable", "degradation", "amelioration", "divergence"):
        sous = [l for l in lignes if l["evolution_actuelle"] == evo]
        if sous:
            print(f"  {evo:<13}: " + ", ".join(f"{c} {sum(1 for l in sous if l['niveau']==c)}" for c in ("robuste", "sensible", "fragile")))
    print("\nCouples de la demo :")
    for (c, cu), nom in DEMO.items():
        l = next((x for x in lignes if x["commune"] == noms.get(c) and x["culture"] == ci.CULTURES[cu]["nom"]), None)
        if l:
            print(f"  {nom:<24} {l['evolution_actuelle']:<13} {l['part_identique']:.0%} identique  -> {l['niveau']}"
                  + (f"   (bascule : {l['bascule_vers']})" if l["bascule_vers"] else ""))
    with open(fichier, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0])); w.writeheader(); w.writerows(lignes)
    print(f"Detail par couple ecrit dans {fichier}")


def main():
    ap = argparse.ArgumentParser(description="Robustesse du verdict aux seuils.")
    ap.add_argument("--cache", default="cache_series")
    ap.add_argument("--communes", default="communes-reference.csv")
    ap.add_argument("--ref", type=int, help="id_temps de la reference (defaut : le plus petit du cache)")
    ap.add_argument("--cible", type=int, help="id_temps de 2050 (defaut : le plus grand du cache)")
    ap.add_argument("--sortie", default="sensibilite.csv")
    ap.add_argument("--sortie-couples", default="robustesse_couples.csv")
    args = ap.parse_args()

    idx = indexer_cache(args.cache)
    if not idx:
        sys.exit(f"Aucune serie dans {args.cache}/ : lance d'abord calcul_tous.py (au moins une fois).")
    temps_dispo = sorted({t for (_, _, t) in idx})
    t_ref = args.ref or temps_dispo[0]
    t_cible = args.cible or temps_dispo[-1]
    print(f"id_temps utilises : reference={t_ref}, cible={t_cible} (disponibles : {temps_dispo})")
    lats, noms = lire_communes(args.communes)
    print(f"{len(idx)} series en cache, {len(lats)} communes.")

    base = calculer_base(idx, lats, t_ref, t_cible)
    ref_regles = {cu: ci._regle(cu) for cu in ci.CULTURES}
    cat0 = categories(base, ref_regles, t_ref, t_cible)
    print("\nREFERENCE (regles actuelles) :", dict(Counter(cat0.values())), f"sur {len(cat0)} couples")
    print("A comparer avec l'export : le total doit etre identique (64) ;"
          " la repartition depend de la version du calcul.\n")
    for k, nom in DEMO.items():
        print(f"  demo {nom:<24} -> {cat0.get(k, 'absent')}")

    # (parametre, valeurs testees) : on encadre largement la valeur actuelle
    plan = [
        ("stress_viable", [0.5, 0.67, 0.8, 1.0, 1.2, 1.33, 1.5]),   # facteur sur la valeur calibree de chaque culture
        ("gel_menacee", [-1, 0, 1, 2, 3]),                          # decalage en jours
        ("marge_gdd_sigma", [0.0, 0.5, 0.84, 1.2, 2.0]),
    ]
    lignes = []
    print(f"\n{'parametre':<18}{'variation':>10}{'couples changes':>18}{'dont demo':>12}")
    for param, valeurs in plan:
        actuelle = {"stress_viable": 1.0, "gel_menacee": 0, "marge_gdd_sigma": ci._regle(1)["marge_gdd_sigma"]}[param]
        for v in valeurs:
            cat = categories(base, regles_modifiees(param, v), t_ref, t_cible)
            chg = [k for k in cat0 if cat.get(k) != cat0[k]]
            chg_demo = [DEMO[k] for k in chg if k in DEMO]
            marque = "  <- actuel" if v == actuelle else ""
            print(f"{param:<18}{v:>10}{len(chg):>12} / {len(cat0)}{len(chg_demo):>8}{marque}")
            lignes.append({"parametre": param, "valeur": v, "couples_changes": len(chg),
                           "total": len(cat0), "demo_changes": "; ".join(chg_demo), "actuel": v == actuelle})

    analyse_couples(base, cat0, noms, t_ref, t_cible, args.sortie_couples)

    with open(args.sortie, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0]))
        w.writeheader()
        w.writerows(lignes)
    print(f"\nTableau ecrit dans {args.sortie} (a mettre en annexe).")


if __name__ == "__main__":
    main()
