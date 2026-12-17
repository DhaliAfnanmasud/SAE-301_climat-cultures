"""Seuils affichés sous les indicateurs : ce sont ceux du module de calcul de DATA (règle finale)."""

from app.filtres import nombre_fr
from app.services.calcul_indicateurs import CULTURES
from app.services.seuils import seuils_culture


def test_seuils_du_mais_grain():
    assert seuils_culture(1) == {
        "gdd_maturite": 1600, "seuil_gel": 0, "gel_tolere": 3,
        "seuil_stress": 35, "stress_tolere": 18,
    }


def test_chaque_culture_a_ses_seuils():
    for id_culture in CULTURES:
        seuils = seuils_culture(id_culture)
        assert seuils is not None and None not in seuils.values(), id_culture


def test_culture_inconnue_sans_seuils():
    assert seuils_culture(999) is None


def test_nombre_fr_sans_decimale():
    assert nombre_fr(1600, 0) == "1\u202f600"