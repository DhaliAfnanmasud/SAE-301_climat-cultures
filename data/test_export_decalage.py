# tests de export_decalage.py (pas besoin de la base, on invente des lignes)
import unittest
from export_decalage import construire_decalage, evolution

MRI, CMCC = "MRI_AGCM3_2_S", "CMCC_CM2_VHR4"


def ligne(commune, culture, horizon, modele, verdict, incomplete=0):
    return {"commune": commune, "lat": 43.6, "lon": 1.4, "culture": culture, "horizon": horizon,
            "modele": modele, "jours_gel": 1.0, "gdd": 1500.0, "jours_stress_thermique": 2.0,
            "bilan_hydrique_mm": -50.0, "verdict": verdict, "serie_incomplete": incomplete,
            "nb_annees": 10, "nb_annees_incompletes": 0, "nb_jours_ignores": 0}


def jeu(commune, culture, v):
    """v = {modele: (verdict_ref, verdict_2050)}"""
    out = []
    for m, (a, b) in v.items():
        out += [ligne(commune, culture, "reference", m, a), ligne(commune, culture, "2050", m, b)]
    return out


class TestDecalage(unittest.TestCase):
    def cat(self, lignes):
        return construire_decalage(lignes)["decalages"][0]

    def test_evolution_modele(self):
        self.assertEqual(evolution("viable", "menacee"), "se_degrade")
        self.assertEqual(evolution("menacee", "viable"), "s_ameliore")
        self.assertEqual(evolution("menacee", "menacee"), "stable")

    def test_degradation_les_deux_modeles(self):
        d = self.cat(jeu("Bordeaux", "Colza", {MRI: ("menacee", "non_viable"), CMCC: ("menacee", "non_viable")}))
        self.assertEqual(d["evolution_globale"], "degradation")
        self.assertTrue(d["accord_modeles"])

    def test_stable(self):
        d = self.cat(jeu("Toulouse", "Maïs", {MRI: ("viable", "viable"), CMCC: ("viable", "viable")}))
        self.assertEqual(d["evolution_globale"], "stable")

    def test_amelioration(self):
        d = self.cat(jeu("Lille", "Maïs", {MRI: ("menacee", "viable"), CMCC: ("non_viable", "menacee")}))
        self.assertEqual(d["evolution_globale"], "amelioration")

    def test_divergence(self):
        d = self.cat(jeu("Montpellier", "Colza", {MRI: ("menacee", "non_viable"), CMCC: ("menacee", "menacee")}))
        self.assertEqual(d["evolution_globale"], "divergence")
        self.assertFalse(d["accord_modeles"])

    def test_un_seul_modele(self):
        d = self.cat(jeu("Brest", "Tournesol", {MRI: ("viable", "viable")}))
        self.assertEqual(d["evolution_globale"], "donnees_insuffisantes")
        self.assertIsNone(d["accord_modeles"])
        self.assertIn("qualite", d)

    def test_horizon_manquant(self):
        l = jeu("Brest", "Tournesol", {MRI: ("viable", "viable"), CMCC: ("viable", "viable")})
        l = [x for x in l if not (x["modele"] == CMCC and x["horizon"] == "2050")]
        self.assertEqual(self.cat(l)["evolution_globale"], "donnees_insuffisantes")

    def test_serie_incomplete(self):
        l = jeu("Brest", "Tournesol", {MRI: ("viable", "viable"), CMCC: ("viable", "viable")})
        l[0]["serie_incomplete"] = 1
        self.assertEqual(self.cat(l)["evolution_globale"], "donnees_insuffisantes")

    def test_fourchette_et_structure(self):
        l = jeu("Toulouse", "Maïs", {MRI: ("viable", "viable"), CMCC: ("viable", "viable")})
        l[1]["gdd"] = 1700.0   # MRI 2050
        d = self.cat(l)
        self.assertEqual(d["indicateurs"]["2050"]["gdd"]["max"], 1700.0)
        self.assertEqual(d["indicateurs"]["2050"]["gdd"]["repere"], 1700.0)
        self.assertEqual(d["indicateurs"]["2050"]["gdd"]["nb_modeles"], 2)
        self.assertEqual(len(d["modeles"]), 2)

    def test_verdict_null_pas_de_keyerror(self):
        l = jeu("Brest", "Tournesol", {MRI: ("viable", "viable"), CMCC: ("viable", "viable")})
        l[3]["verdict"] = None   # CMCC 2050
        d = self.cat(l)
        self.assertEqual(d["evolution_globale"], "donnees_insuffisantes")
        self.assertIn("verdict indisponible", d["qualite"]["raison"])

    def test_couple_absent_est_exporte(self):
        l = jeu("A", "X", {MRI: ("viable", "viable"), CMCC: ("viable", "viable")}) + \
            jeu("B", "Y", {MRI: ("viable", "viable"), CMCC: ("viable", "viable")})
        res = construire_decalage(l)["decalages"]
        self.assertEqual(len(res), 4)   # 2 communes x 2 cultures
        absent = [d for d in res if d["commune"] == "A" and d["culture"] == "Y"][0]
        self.assertEqual(absent["evolution_globale"], "donnees_insuffisantes")
        self.assertEqual(absent["modeles"], [])
        self.assertEqual(absent["indicateurs"]["2050"]["gdd"]["nb_modeles"], 0)
        self.assertIn("aucune ligne", absent["qualite"]["raison"])

    def test_un_seul_horizon_fourchette(self):
        # CMCC n'a que l'horizon reference : sa valeur compte dans la fourchette de reference mais pas dans celle de 2050
        l = jeu("Brest", "Tournesol", {MRI: ("viable", "viable"), CMCC: ("viable", "viable")})
        l = [x for x in l if not (x["modele"] == CMCC and x["horizon"] == "2050")]
        l[2]["gdd"] = 1800.0   # CMCC reference
        d = self.cat(l)
        self.assertEqual(d["indicateurs"]["reference"]["gdd"]["nb_modeles"], 2)
        self.assertEqual(d["indicateurs"]["reference"]["gdd"]["max"], 1800.0)
        self.assertEqual(d["indicateurs"]["2050"]["gdd"]["nb_modeles"], 1)
        self.assertEqual(len(d["modeles"]), 1)   # CMCC n'est pas dans la liste des modeles
        self.assertEqual(d["evolution_globale"], "donnees_insuffisantes")

    def test_meta_pas_fictif(self):
        meta = construire_decalage(jeu("A", "X", {MRI: ("viable", "viable"), CMCC: ("viable", "viable")}))["meta"]
        self.assertIs(meta["exemple_fictif"], False)

    def test_une_entree_par_commune_et_culture(self):
        l = jeu("A", "X", {MRI: ("viable", "viable"), CMCC: ("viable", "viable")}) + \
            jeu("A", "Y", {MRI: ("viable", "viable"), CMCC: ("viable", "viable")})
        self.assertEqual(len(construire_decalage(l)["decalages"]), 2)


if __name__ == "__main__":
    unittest.main()
