# Tests du jalon 4.1 : GDD, stress thermique, bilan hydrique (P - ET0 Hargreaves).
# Les valeurs attendues sont calculees a la main (voir les commentaires), donc
# si le module change de comportement, un test doit echouer.
# Lancer : python -m pytest test_j41.py -v      (ou : python test_j41.py)
import json
import os
import unittest

from app.services.calcul_indicateurs import calculer_indicateurs, ecrire_fact

ICI = os.path.dirname(os.path.abspath(__file__))


def jour(date, t_min, t_max, precip=0.0):
    return {"date": date, "t_min": t_min, "t_max": t_max, "precip": precip}


def payload(series, id_culture=1, latitude=None):
    # id_culture 1 = mais grain : base 6, plafond 30, gel 0, stress 35
    p = {"id_commune": 13, "id_culture": id_culture, "id_temps": 2, "id_modele": 1,
         "id_session": "test_j41", "series": series}
    if latitude is not None:
        p["latitude"] = latitude
    return p


# 3 jours du mais, calcul a la main :
#  j1 : 10 / 20       -> GDD (10+20)/2 - 6 = 9      pas de gel, pas de stress
#  j2 : -1 / 36       -> gel (-1 < 0), stress (36 >= 35), GDD : tmin->6, tmax->30 => (6+30)/2-6 = 12
#  j3 : 0 / 35        -> pas de gel (0 n'est pas < 0), stress (35 >= 35), GDD = 12
# total : gel 1, stress 2, GDD 33
TROIS_JOURS = [jour("2030-05-01", 10, 20, 0), jour("2030-05-02", -1, 36, 2), jour("2030-05-03", 0, 35, 1)]


class TestIndicateursALaMain(unittest.TestCase):

    def test_gel_stress_gdd_calcules_a_la_main(self):
        r = calculer_indicateurs(payload(TROIS_JOURS))
        self.assertEqual(r["jours_gel"], 1.0)
        self.assertEqual(r["jours_stress_thermique"], 2.0)
        self.assertEqual(r["gdd"], 33.0)

    def test_valeur_egale_au_seuil_de_gel_n_est_pas_un_gel(self):
        r = calculer_indicateurs(payload([jour("2030-05-01", 0, 10)]))   # tmin = seuil (0)
        self.assertEqual(r["jours_gel"], 0.0)

    def test_valeur_egale_au_seuil_de_stress_est_un_stress(self):
        r = calculer_indicateurs(payload([jour("2030-05-01", 20, 35)]))  # tmax = seuil (35)
        self.assertEqual(r["jours_stress_thermique"], 1.0)

    def test_annee_sans_gel_donne_zero(self):
        r = calculer_indicateurs(payload([jour("2030-07-01", 15, 25), jour("2030-07-02", 16, 27)]))
        self.assertEqual(r["jours_gel"], 0.0)

    def test_gdd_plafonne(self):
        # tmax = 45 doit compter comme 30 : (6+30)/2 - 6 = 12 (et pas (6+45)/2 - 6)
        r = calculer_indicateurs(payload([jour("2030-07-01", 6, 45)]))
        self.assertEqual(r["gdd"], 12.0)


class TestBilanHydrique(unittest.TestCase):

    def test_sans_latitude_pas_de_bilan(self):
        r = calculer_indicateurs(payload(TROIS_JOURS))
        self.assertIsNone(r["bilan_hydrique_mm"])

    def test_et0_nulle_si_tmax_egale_tmin(self):
        # Hargreaves : racine(tmax - tmin) = 0 donc ET0 = 0 -> bilan = somme des pluies = 5
        r = calculer_indicateurs(payload([jour("2030-06-01", 10, 10, 5.0)], latitude=43.6))
        self.assertEqual(r["bilan_hydrique_mm"], 5.0)

    def test_bilan_negatif_quand_il_ne_pleut_pas(self):
        # journee chaude et seche : ET0 > 0 et pluie = 0 -> bilan < 0
        r = calculer_indicateurs(payload([jour("2030-07-15", 15, 32, 0.0)], latitude=43.6))
        self.assertLess(r["bilan_hydrique_mm"], 0)

    def test_la_pluie_fait_monter_le_bilan(self):
        sec = calculer_indicateurs(payload([jour("2030-07-15", 15, 32, 0.0)], latitude=43.6))
        humide = calculer_indicateurs(payload([jour("2030-07-15", 15, 32, 10.0)], latitude=43.6))
        self.assertAlmostEqual(humide["bilan_hydrique_mm"] - sec["bilan_hydrique_mm"], 10.0, places=1)


class TestCasLimites(unittest.TestCase):

    def test_jour_sans_valeur_est_ignore_et_compte(self):
        avec_null = TROIS_JOURS + [jour("2030-05-04", None, None, None)]
        r = calculer_indicateurs(payload(avec_null))
        self.assertEqual(r["nb_jours_ignores"], 1)
        self.assertEqual(r["gdd"], 33.0)          # les autres valeurs ne changent pas
        self.assertEqual(r["jours_gel"], 1.0)

    def test_serie_vide_refusee(self):
        with self.assertRaises(ValueError):
            calculer_indicateurs(payload([]))

    def test_champ_obligatoire_manquant(self):
        p = payload(TROIS_JOURS)
        del p["id_modele"]
        with self.assertRaises(ValueError):
            calculer_indicateurs(p)

    def test_latitude_hors_limites_refusee(self):
        with self.assertRaises(ValueError):
            calculer_indicateurs(payload(TROIS_JOURS, latitude=120))

    def test_culture_inconnue_refusee(self):
        with self.assertRaises(ValueError):
            calculer_indicateurs(payload(TROIS_JOURS, id_culture=99))


class TestSaison(unittest.TestCase):
    """J4.1 : seuls les jours de la saison de culture comptent."""

    def test_gel_de_janvier_ignore_pour_le_mais(self):
        # mais : saison avril-octobre -> un gel en janvier ne compte pas
        r = calculer_indicateurs(payload([jour("2030-01-10", -8, 2), jour("2030-05-10", 10, 20)]))
        self.assertEqual(r["jours_gel"], 0.0)

    def test_gel_de_janvier_compte_pour_le_colza(self):
        # colza : annee entiere -> un gel a -20 en janvier compte (seuil -15)
        r = calculer_indicateurs(payload([jour("2030-01-10", -20, 0), jour("2030-05-10", 10, 20)], id_culture=3))
        self.assertEqual(r["jours_gel"], 1.0)

    def test_gdd_hors_saison_ignore(self):
        # un jour de decembre (hors saison du mais) ne doit pas ajouter de GDD
        seul = calculer_indicateurs(payload([jour("2030-05-10", 10, 20)]))
        avec = calculer_indicateurs(payload([jour("2030-05-10", 10, 20), jour("2030-12-10", 15, 25)]))
        self.assertEqual(seul["gdd"], avec["gdd"])

    def test_serie_entierement_hors_saison_refusee(self):
        with self.assertRaises(ValueError):
            calculer_indicateurs(payload([jour("2030-12-10", 5, 10), jour("2030-12-11", 4, 9)]))

    def test_pomme_de_terre_octobre_hors_saison(self):
        # pomme de terre : saison mars-septembre -> un jour d'octobre est ignore
        r = calculer_indicateurs(payload([jour("2030-06-10", 10, 20), jour("2030-10-10", 15, 30)], id_culture=4))
        self.assertEqual(r["jours_stress_thermique"], 0.0)   # 30 >= 28 mais en octobre : ne compte pas


class TestVersionEtEcriture(unittest.TestCase):
    """Nouvelles colonnes de Fact_Indicateur : version et infos de completude."""

    def test_le_resultat_contient_la_version_et_la_completude(self):
        r = calculer_indicateurs(payload(TROIS_JOURS + [jour("2030-05-04", None, None, None)]))
        self.assertEqual(r["version_calcul"], "j4.5-seuils-calibres")
        self.assertEqual(r["nb_annees"], 1)
        self.assertEqual(r["nb_jours_ignores"], 1)
        self.assertTrue(r["serie_incomplete"])        # 3 jours seulement : aucune annee complete

    def test_le_resultat_donne_la_saison_utilisee(self):
        # Maïs : avril à octobre
        mais = calculer_indicateurs(payload(TROIS_JOURS))
        self.assertEqual(
            (mais["mois_debut"], mais["mois_fin"]), (4, 10)
        )

        # Colza : septembre à juillet
        colza = calculer_indicateurs(
            payload(TROIS_JOURS, id_culture=3)
        )
        self.assertEqual(
            (colza["mois_debut"], colza["mois_fin"]), (9, 7)
        )

    def test_ecrire_fact_envoie_les_nouvelles_colonnes(self):
        # fausse connexion : on regarde juste ce que la requete recoit (pas de vraie base)
        class FauxCurseur:
            def __init__(self): self.appels = []
            def execute(self, sql, params): self.appels.append((sql, params))
            def __enter__(self): return self
            def __exit__(self, *a): return False
        class FausseConnexion:
            def __init__(self): self.curseur = FauxCurseur(); self.valide = False
            def cursor(self): return self.curseur
            def commit(self): self.valide = True
        conn = FausseConnexion()
        r = calculer_indicateurs(payload(TROIS_JOURS))
        ecrire_fact(conn, r)
        sql, params = conn.curseur.appels[0]
        self.assertIn("version_calcul", sql)
        self.assertEqual(sql.count("%s"), len(params))      # autant de valeurs que de colonnes
        self.assertEqual(params[11], "j4.5-seuils-calibres")
        self.assertEqual(params[12], 1)                      # serie_incomplete (0/1)
        self.assertTrue(conn.valide)


class TestPayloadReelDev(unittest.TestCase):
    """Valeurs de reference : Toulouse, mais, 2050, MRI (payload.json du DEV, 11 annees)."""

    def test_valeurs_de_reference(self):
        chemin = os.path.join(ICI, "payload.json")
        if not os.path.exists(chemin):
            self.skipTest("payload.json absent du dossier")
        with open(chemin, encoding="utf-8") as f:
            r = calculer_indicateurs(json.load(f))
        self.assertEqual(r["nb_annees"], 11)
        # J4.1 : saison du mais = avril a octobre (avant, annee entiere : 6.7 / 3514.6 / 14.7 / -241.4)
        self.assertEqual(r["jours_gel"], 0.0)
        self.assertEqual(r["gdd"], 2854.7)
        self.assertEqual(r["jours_stress_thermique"], 14.7)
        self.assertEqual(r["bilan_hydrique_mm"], -351.0)
        self.assertEqual(r["verdict"], "viable")


if __name__ == "__main__":
    unittest.main(verbosity=2)
