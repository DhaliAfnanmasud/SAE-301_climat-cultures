# test_calculer_fourchette.py - tests de calculer_fourchette (jalon 4.2)
# Lancer : pytest tests/test_calculer_fourchette.py   (depuis la racine du projet)
# Les valeurs viennent de nos vrais calculs : Toulouse, mais grain, 2050 (modeles MRI et CMCC).
# On essaie aussi de casser la fonction pour voir si les tests la voient.

import unittest

from app.services.calcul_indicateurs import calculer_fourchette

MRI = {"id_commune": 13, "id_culture": 1, "id_temps": 2, "id_modele": 1,
       "jours_gel": 0.0, "gdd": 2854.7, "jours_stress_thermique": 14.7, "bilan_hydrique_mm": -351.0,
       "id_verdict": 1, "serie_incomplete": False}
CMCC = {"id_commune": 13, "id_culture": 1, "id_temps": 2, "id_modele": 2,
        "jours_gel": 0.2, "gdd": 2958.8, "jours_stress_thermique": 20.7, "bilan_hydrique_mm": -419.2,
        "id_verdict": 2, "serie_incomplete": False}
TROIS = {"id_commune": 13, "id_culture": 1, "id_temps": 2, "id_modele": 3,
         "jours_gel": 0.1, "gdd": 2900.0, "jours_stress_thermique": 25.0, "bilan_hydrique_mm": -380.0,
         "id_verdict": 2, "serie_incomplete": False}


class TestFourchette(unittest.TestCase):

    def test_deux_modeles_valeurs_reelles(self):
        f = calculer_fourchette([MRI, CMCC])
        s = f["indicateurs"]["jours_stress_thermique"]
        self.assertEqual((s["min"], s["max"], s["repere"], s["nb_modeles"]), (14.7, 20.7, 14.7, 2))
        self.assertEqual(f["indicateurs"]["gdd"]["min"], 2854.7)
        self.assertEqual(f["indicateurs"]["gdd"]["max"], 2958.8)
        self.assertEqual(f["indicateurs"]["bilan_hydrique_mm"]["min"], -419.2)   # negatif : le min est le plus bas
        self.assertEqual(f["nb_modeles"], 2)
        self.assertTrue(f["fourchette_valide"])
        self.assertEqual(f["modeles_utilises"], [1, 2])

    def test_ordre_des_resultats_sans_importance(self):
        self.assertEqual(calculer_fourchette([MRI, CMCC]), calculer_fourchette([CMCC, MRI]))

    def test_trois_modeles(self):
        f = calculer_fourchette([MRI, CMCC, TROIS])
        s = f["indicateurs"]["jours_stress_thermique"]
        self.assertEqual((s["min"], s["max"], s["nb_modeles"]), (14.7, 25.0, 3))
        self.assertEqual(f["nb_modeles"], 3)

    def test_deux_sur_trois_repere_present(self):
        f = calculer_fourchette([MRI, TROIS])       # CMCC en panne : on calcule sur les 2 autres
        self.assertTrue(f["fourchette_valide"])
        self.assertEqual(f["indicateurs"]["gdd"]["nb_modeles"], 2)
        self.assertEqual(f["indicateurs"]["gdd"]["repere"], 2854.7)

    def test_un_seul_modele_pas_de_fourchette(self):
        f = calculer_fourchette([MRI])
        s = f["indicateurs"]["jours_stress_thermique"]
        self.assertEqual(s["min"], s["max"])
        self.assertFalse(f["fourchette_valide"])

    def test_repere_manquant(self):
        f = calculer_fourchette([CMCC, TROIS])      # pas de MRI
        self.assertFalse(f["repere_present"])
        self.assertIsNone(f["indicateurs"]["gdd"]["repere"])         # on n'invente rien
        self.assertEqual(f["indicateurs"]["gdd"]["min"], 2900.0)     # min/max sur les modeles restants
        self.assertIsNone(f["verdict"]["id_verdict_repere"])

    def test_indicateur_absent(self):
        sans_bilan = dict(CMCC, bilan_hydrique_mm=None)
        f = calculer_fourchette([MRI, sans_bilan])
        b = f["indicateurs"]["bilan_hydrique_mm"]
        self.assertEqual((b["min"], b["max"], b["nb_modeles"]), (-351.0, -351.0, 1))   # un seul modele a la valeur
        vide = calculer_fourchette([dict(MRI, bilan_hydrique_mm=None), sans_bilan])["indicateurs"]["bilan_hydrique_mm"]
        self.assertEqual((vide["min"], vide["max"], vide["repere"], vide["nb_modeles"]), (None, None, None, 0))

    def test_verdicts(self):
        v = calculer_fourchette([MRI, CMCC])["verdict"]
        self.assertEqual(v["id_verdict_repere"], 1)
        self.assertEqual((v["verdict_meilleur"], v["verdict_pire"]), ("viable", "menacee"))
        self.assertFalse(v["modeles_concordants"])                   # viable contre menacee
        self.assertTrue(calculer_fourchette([CMCC, TROIS])["verdict"]["modeles_concordants"])

    def test_serie_incomplete_remontee(self):
        self.assertTrue(calculer_fourchette([MRI, dict(CMCC, serie_incomplete=True)])["serie_incomplete"])
        self.assertFalse(calculer_fourchette([MRI, CMCC])["serie_incomplete"])

    def test_erreurs(self):
        with self.assertRaises(ValueError):
            calculer_fourchette([])
        with self.assertRaises(ValueError):
            calculer_fourchette([MRI, dict(CMCC, id_commune=5)])      # autre commune
        with self.assertRaises(ValueError):
            calculer_fourchette([MRI, dict(CMCC, id_culture=2)])      # autre culture
        with self.assertRaises(ValueError):
            calculer_fourchette([MRI, dict(CMCC, id_temps=1)])        # autre horizon
        with self.assertRaises(ValueError):
            calculer_fourchette([MRI, MRI])                           # meme modele 2 fois


if __name__ == "__main__":
    unittest.main(verbosity=2)
