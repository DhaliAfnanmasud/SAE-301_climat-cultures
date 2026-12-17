# calcul_tous.py - jalon 4.2 (DATA)
# But : remplir Fact_Indicateur pour toutes les communes, pour avoir de quoi
# faire les courbes et la carte (16 communes x 4 cultures x 2 horizons x 2 modeles = 256 lignes).
#
# Une serie climatique (commune + modele + horizon) sert pour les 4 cultures,
# donc il y a seulement 64 appels a Open-Meteo.
#
# Par defaut le script NE ECRIT RIEN dans la base (il affiche juste les resultats).
# Pour ecrire pour de vrai : python calcul_tous.py --ecrire
#
# Le mot de passe de la base n'est PAS dans ce fichier. On le met dans des
# variables d'environnement (voir le mode d'emploi) :
#   DB_HOST, DB_NAME, DB_USER, DB_PASSWORD

import argparse
import json
import os
import sys
import time
from pathlib import Path

import requests

from calcul_indicateurs import CULTURES, calculer_indicateurs, ecrire_fact

ENDPOINT = "https://climate-api.open-meteo.com/v1/climate"
VARIABLES = "temperature_2m_min,temperature_2m_max,temperature_2m_mean,precipitation_sum"
# meme correspondance que le client du pole DEV (nom Open-Meteo -> nom du contrat)
CHAMPS = {"temperature_2m_min": "t_min", "temperature_2m_max": "t_max",
          "temperature_2m_mean": "t_moy", "precipitation_sum": "precip"}
SESSION_BATCH = ""   # pas de donnee perso dans Fact_Indicateur (decision RGPD v1.8) : session vide
DOSSIER_CACHE = Path("cache_series")  # on garde les series pour ne pas re-appeler l'API (ne pas mettre dans le rendu)


def se_connecter():
    """Connexion a la base avec les variables d'environnement."""
    manque = [v for v in ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD") if not os.environ.get(v)]
    if manque:
        sys.exit("Variables d'environnement manquantes : " + ", ".join(manque))
    try:
        import pymysql
    except ImportError:
        sys.exit("Il manque pymysql : pip install pymysql")
    return pymysql.connect(host=os.environ["DB_HOST"], user=os.environ["DB_USER"],
                           password=os.environ["DB_PASSWORD"], database=os.environ["DB_NAME"],
                           charset="utf8mb4")


def lire_dimensions(conn):
    """Lit les communes, les horizons et les modeles dans la base (pas de valeurs ecrites en dur)."""
    with conn.cursor() as cur:
        cur.execute("SELECT id_commune, nom_commune, latitude FROM Dim_Commune ORDER BY id_commune")
        communes = cur.fetchall()
        cur.execute("SELECT id_commune, latitude, longitude FROM Dim_Commune")
        coords = {r[0]: (float(r[1]), float(r[2])) for r in cur.fetchall()}
        cur.execute("SELECT id_temps, horizon, annee_debut, annee_fin FROM Dim_Temps ORDER BY id_temps")
        temps = cur.fetchall()
        cur.execute("SELECT id_modele, code_api FROM Dim_Modele ORDER BY id_modele")
        modeles = cur.fetchall()
    return communes, coords, temps, modeles


def transformer(daily):
    """Tableaux paralleles d'Open-Meteo -> liste de jours {date, t_min, t_max, t_moy, precip}.
    Une valeur manquante reste None, on n'invente rien."""
    dates = daily.get("time") or []
    serie = []
    for i, d in enumerate(dates):
        jour = {"date": d}
        for cle_api, champ in CHAMPS.items():
            vals = daily.get(cle_api) or []
            jour[champ] = vals[i] if i < len(vals) else None
        serie.append(jour)
    return serie


def appeler_api(lat, lon, modele, debut, fin):
    """Un appel a Open-Meteo, avec jusqu'a 5 essais si le serveur est occupe."""
    params = {"latitude": lat, "longitude": lon, "start_date": debut, "end_date": fin,
              "models": modele, "daily": VARIABLES, "timezone": "Europe/Paris"}
    for essai in range(5):
        try:
            rep = requests.get(ENDPOINT, params=params, timeout=60)
        except requests.RequestException:
            time.sleep(5)
            continue
        if rep.status_code == 200:
            daily = rep.json().get("daily")
            if not daily or not daily.get("time"):
                raise RuntimeError("donnees indisponibles pour ce modele")
            return daily
        if rep.status_code == 429 and "Daily API request limit exceeded" in rep.text:
            sys.exit("Quota journalier Open-Meteo depasse : on relance demain.")
        if rep.status_code == 429 and "Hourly API request limit exceeded" in rep.text:
            sys.exit("Quota par heure Open-Meteo depasse : attends 1 heure puis relance la meme commande.")
        if rep.status_code in (429,) or rep.status_code >= 500:
            time.sleep(20 * (essai + 1))   # on attend de plus en plus longtemps (limite par minute)
            continue
        raise RuntimeError(f"erreur API {rep.status_code}")
    raise RuntimeError("service indisponible apres 5 essais")


def lire_serie(id_commune, lat, lon, id_modele, code_modele, id_temps, a_debut, a_fin):
    """Serie du cache si on l'a deja, sinon appel a l'API."""
    DOSSIER_CACHE.mkdir(exist_ok=True)
    fichier = DOSSIER_CACHE / f"c{id_commune}_m{id_modele}_t{id_temps}.json"
    if fichier.exists():
        return json.loads(fichier.read_text(encoding="utf-8"))
    daily = appeler_api(lat, lon, code_modele, f"{a_debut}-01-01", f"{a_fin}-12-31")
    serie = transformer(daily)
    fichier.write_text(json.dumps(serie), encoding="utf-8")
    time.sleep(2)      # on laisse respirer l'API (limite de requetes)
    return serie


def main():
    ap = argparse.ArgumentParser(description="Calcule les indicateurs pour toutes les communes.")
    ap.add_argument("--ecrire", action="store_true", help="ecrit dans Fact_Indicateur (sinon on affiche seulement)")
    ap.add_argument("--commune", type=int, help="une seule commune (id_commune), pour tester")
    args = ap.parse_args()

    conn = se_connecter()
    communes, coords, temps, modeles = lire_dimensions(conn)
    if args.commune:
        communes = [c for c in communes if c[0] == args.commune]
        if not communes:
            sys.exit(f"id_commune {args.commune} inconnu")

    ok, erreurs, incompletes = 0, [], []
    print(f"{'commune':<18}{'horizon':<11}{'modele':<15}{'culture':<16}{'gel':>6}{'GDD':>8}{'stress':>8}{'bilan':>9}  verdict")
    for id_c, nom_c, _ in communes:
        lat, lon = coords[id_c]
        for id_t, horizon, a_debut, a_fin in temps:
            for id_m, code_m in modeles:
                try:
                    serie = lire_serie(id_c, lat, lon, id_m, code_m, id_t, a_debut, a_fin)
                except RuntimeError as e:
                    erreurs.append((nom_c, horizon, code_m, str(e)))
                    print(f"{nom_c:<18}{horizon:<11}{code_m:<15}  ERREUR : {e}")
                    continue
                for id_cu in sorted(CULTURES):
                    payload = {"id_commune": id_c, "id_culture": id_cu, "id_temps": id_t,
                               "id_modele": id_m, "id_session": SESSION_BATCH,
                               "id_utilisateur": None, "latitude": lat, "series": serie}
                    try:
                        r = calculer_indicateurs(payload)
                    except ValueError as e:
                        erreurs.append((nom_c, horizon, code_m, f"culture {id_cu} : {e}"))
                        print(f"{nom_c:<18}{horizon:<11}{code_m:<15}culture {id_cu} ERREUR : {e}")
                        continue
                    if r["serie_incomplete"] or r["nb_jours_ignores"]:
                        incompletes.append((nom_c, horizon, code_m, id_cu, r["nb_annees"], r["nb_jours_ignores"]))
                    print(f"{nom_c:<18}{horizon:<11}{code_m:<15}{CULTURES[id_cu]['nom']:<16}"
                          f"{r['jours_gel']:>6}{r['gdd']:>8}{r['jours_stress_thermique']:>8}"
                          f"{str(r['bilan_hydrique_mm']):>9}  {r['verdict']}")
                    if args.ecrire:
                        ecrire_fact(conn, r)
                    ok += 1

    print()
    print(f"{ok} lignes calculees" + (" et ECRITES en base." if args.ecrire else " (rien ecrit : ajoute --ecrire pour ecrire)."))
    print(f"{len(incompletes)} avec serie incomplete ou jours ignores, {len(erreurs)} erreurs.")
    for e in erreurs:
        print("  erreur :", e)
    conn.close()


if __name__ == "__main__":
    main()
