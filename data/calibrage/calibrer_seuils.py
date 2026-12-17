"""
calibrer_seuils.py - SAE 3.01 (pole DATA) : calibre les seuils de stress thermique et de gel du verdict
sur les 16 communes de reference (aucune commune ajoutee).

Idee : un seuil n'est pas "choisi", il est LU dans les zones ou la culture est cultivee aujourd'hui.
Pour chaque culture, on prend les communes de reference situees en zone de production (ZONES ci-dessous),
et pour chacune le nombre de jours de stress thermique et de jours de gel de chaque annee de la serie
"passe", dans la saison de la culture. Le seuil est le quantile (90 % par defaut) de ces valeurs :
    "une commune est menacee si elle subit plus de stress (ou de gel) que 9 commune-annees sur 10
     dans les zones de production actuelles".

Avec seulement 2 a 4 communes par culture, le quantile est approximatif : le script affiche donc aussi
la valeur de CHAQUE commune pour que le choix reste lisible et discutable.

Entrees :
  - data/communes-reference.csv (les 16 communes)
  - un dossier de series "passe" : commune_<id>_passe.json (meme format que export_series/ ;
    liste de jours {date, t_min, t_max, precip}, ou dict avec "series", ou format Open-Meteo "daily").
    Les series sont celles de la base : aucune incoherence de source.
    Option --open-meteo : telecharge les fichiers manquants depuis l'archive Open-Meteo (2015-2025).

Sortie : tableau a l'ecran + seuils_calibres.json (valeurs a recopier dans REGLES_VERDICT, avec leur origine).

Lancement (racine du projet) :
    python app/services/calibrer_seuils.py --series-dir export_series
    python app/services/calibrer_seuils.py --series-dir export_series --open-meteo --q 0.9
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calcul_indicateurs as ci  # noqa: E402

# Communes de reference situees en zone de production de chaque culture (id_commune de communes-reference.csv).
# Critere : departement qui fournit au moins ~1 % de la production nationale (INSEE, productions vegetales 2024 :
# pommes de terre et oleagineux) ; pour le mais grain : bassins Sud-Ouest et Alsace (Agreste). A CONFIRMER avec la SAA
# d'Agreste (surfaces par departement et par culture) avant de citer dans le rapport.
ZONES = {
    1: [7, 12, 13],        # Mais grain      : Strasbourg (Bas-Rhin), Bordeaux (Gironde), Toulouse (Haute-Garonne)
    2: [13, 6],            # Tournesol       : Toulouse (Haute-Garonne), Orleans (Loiret)
    3: [4, 9, 8, 6],       # Colza           : Reims (Marne), Dijon (Cote-d'Or), Nancy (Meurthe-et-Moselle), Orleans (Loiret)
    4: [1, 4, 2, 6],       # Pomme de terre  : Lille (Nord), Reims (Marne), Brest (Finistere), Orleans (Loiret)
}


def http_json(url: str, essais: int = 4):
    for k in range(essais):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.load(r)
        except Exception as e:
            if k == essais - 1:
                raise RuntimeError(f"echec de la requete {url[:90]}... : {e}")
            time.sleep(2 ** k)


def lire_communes(chemin: str) -> dict:
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        return {int(r["id_commune"]): r for r in csv.DictReader(f)}


def normaliser(data) -> list[dict]:
    """Accepte : liste de jours, dict {'series': [...]}, ou format Open-Meteo {'daily': {...}}."""
    if isinstance(data, dict) and "series" in data:
        data = data["series"]
    if isinstance(data, dict) and "daily" in data:
        d = data["daily"]
        return [{"date": t, "t_min": mn, "t_max": mx, "precip": p}
                for t, mn, mx, p in zip(d["time"], d["temperature_2m_min"], d["temperature_2m_max"],
                                        d.get("precipitation_sum", [None] * len(d["time"])))]
    if isinstance(data, list):
        return data
    raise ValueError("format de serie non reconnu")


def charger_serie(id_commune: int, commune: dict, dossier: str, open_meteo: bool) -> list[dict]:
    chemin = os.path.join(dossier, f"commune_{id_commune}_passe.json")
    if os.path.exists(chemin):
        with open(chemin, encoding="utf-8") as f:
            return normaliser(json.load(f))
    if not open_meteo:
        raise FileNotFoundError(f"{chemin} introuvable (ajoutez --open-meteo pour le telecharger)")
    url = "https://archive-api.open-meteo.com/v1/archive?" + urllib.parse.urlencode({
        "latitude": commune["latitude"], "longitude": commune["longitude"],
        "start_date": "2015-01-01", "end_date": "2025-12-31",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum", "timezone": "Europe/Paris"})
    data = http_json(url)
    os.makedirs(dossier, exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(normaliser(data), f)
    time.sleep(0.5)
    return normaliser(data)


def valeurs_annuelles(serie: list[dict], culture: dict) -> list[tuple[int, int, int]]:
    """[(annee, jours_stress, jours_gel)] pour les annees completes de la saison de la culture."""
    jours = [j for j in ci._lire_serie(serie) if ci._dans_saison(j[0], culture["saison"])]
    par_annee = defaultdict(list)
    for j in jours:
        par_annee[j[0].year].append(j)
    sortie = []
    for annee, js in sorted(par_annee.items()):
        if len(js) < ci.COUVERTURE_MIN * ci._jours_attendus(annee, culture["saison"]):
            continue                                # annee incomplete : exclue, comme dans le module
        r = ci._indicateurs_annee(js, culture, None)
        sortie.append((annee, r["jours_stress_thermique"], r["jours_gel"]))
    return sortie


def quantile(valeurs, q):
    """Plus petite valeur v telle qu'au moins q des valeurs sont <= v."""
    v = sorted(valeurs)
    return v[max(0, math.ceil(q * len(v) - 1e-9) - 1)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--communes", default="data/communes-reference.csv" if os.path.exists("data/communes-reference.csv") else "communes-reference.csv")
    ap.add_argument("--series-dir", default="export_series")
    ap.add_argument("--open-meteo", action="store_true", help="telecharge les series 'passe' manquantes")
    ap.add_argument("--q", type=float, default=0.90, help="quantile (defaut 0.90)")
    ap.add_argument("--sortie", default="seuils_calibres.json")
    a = ap.parse_args()

    communes = lire_communes(a.communes)
    resultat = {}
    print(f"\nCalibrage sur les communes de reference en zone de production (quantile {a.q:.0%})\n")
    for ident, culture in ci.CULTURES.items():
        vs, vg = [], []
        print(f"== {culture['nom']} (seuil stress {culture['seuil_stress']} C, seuil gel {culture['seuil_gel']} C, "
              f"saison mois {culture['saison'][0]}-{culture['saison'][1]})")
        print(f"   {'commune':18} {'annees':>6} {'stress moy':>10} {'stress max':>10} {'gel moy':>8} {'gel max':>8}")
        for idc in ZONES[ident]:
            c = communes[idc]
            val = valeurs_annuelles(charger_serie(idc, c, a.series_dir, a.open_meteo), culture)
            if not val:
                print(f"   {c['nom']:18} aucune annee complete")
                continue
            s, g = [v[1] for v in val], [v[2] for v in val]
            vs += s
            vg += g
            print(f"   {c['nom']:18} {len(val):>6} {sum(s)/len(s):>10.1f} {max(s):>10} {sum(g)/len(g):>8.1f} {max(g):>8}")
        if not vs:
            continue
        sq, gq = quantile(vs, a.q), quantile(vg, a.q)
        p15 = sum(v > 15 for v in vs) / len(vs)
        p2 = sum(v > 2 for v in vg) / len(vg)
        print(f"   -> quantile {a.q:.0%} sur {len(vs)} commune-annees : stress_viable = {sq} jours, gel_menacee = {gq} jours")
        print(f"   -> avec les valeurs actuelles : {p15:.0%} des commune-annees de production depassent 15 j de stress, "
              f"{p2:.0%} depassent 2 j de gel\n")
        resultat[ident] = {"nom": culture["nom"], "stress_viable": int(sq), "gel_menacee": int(gq),
                           "quantile": a.q, "communes": [communes[i]["nom"] for i in ZONES[ident]],
                           "nb_commune_annees": len(vs), "source_zones": "INSEE productions vegetales 2024 / Agreste"}
    with open(a.sortie, "w", encoding="utf-8") as f:
        json.dump(resultat, f, ensure_ascii=False, indent=2)
    print(f"Ecrit : {a.sortie}  (a recopier dans REGLES_VERDICT avec le commentaire d'origine)")


if __name__ == "__main__":
    main()