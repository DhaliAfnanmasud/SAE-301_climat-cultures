"""Tests du partial partials/explications.html (phrases sous les indicateurs).

Ils vérifient que les textes existent, que les macros s'affichent bien, et que la période de calcul
est correcte pour chaque saison de culture.
"""
import html
import pytest
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from app.services.calcul_indicateurs import CULTURES

CLES = ("jours_gel", "gdd", "jours_stress_thermique", "bilan_hydrique_mm")


@pytest.fixture(scope="module")
def partial():
    """Le partial chargé comme le fait Flask (échappement HTML activé)."""
    racine = Path(__file__).resolve().parent.parent
    chemin = next(racine.rglob("partials/explications.html"))
    env = Environment(loader=FileSystemLoader(str(chemin.parent.parent)), autoescape=True)
    return env.get_template("partials/explications.html").module


def texte(sortie):
    """Texte lisible : on retire les espaces en trop et on décode &#39; en apostrophe."""
    return " ".join(html.unescape(str(sortie)).split())


def test_chaque_indicateur_a_une_phrase_et_un_sens(partial):
    for cle in CLES:
        assert partial.EXPLICATIONS[cle]["phrase"].strip(), cle
        assert partial.EXPLICATIONS[cle]["sens"].strip(), cle


def test_explication_affiche_phrase_sens_et_identifiant(partial):
    for cle in CLES:
        sortie = texte(partial.explication(cle, "expl-test"))
        assert 'id="expl-test"' in sortie
        assert partial.EXPLICATIONS[cle]["phrase"] in sortie
        assert partial.EXPLICATIONS[cle]["sens"] in sortie


def test_indicateurs_precisent_saison_et_moyenne_par_an(partial):
    for cle in CLES:
        assert "saison de culture" in partial.EXPLICATIONS[cle]["phrase"], cle
        assert "moyenne par an" in partial.EXPLICATIONS[cle]["phrase"] or "par an" in partial.EXPLICATIONS[cle]["phrase"], cle


def test_verdict_cite_les_trois_criteres_et_exclut_le_bilan(partial):
    t = texte(partial.explication_verdict())
    assert "chaleur" in t and "gel" in t
    assert "bilan hydrique n'entre pas" in t


def test_periode_exemples(partial):
    assert texte(partial.periode(4, 10)) == "Calculé d'avril à octobre."
    assert texte(partial.periode(3, 9)) == "Calculé de mars à septembre."
    assert texte(partial.periode(9, 7)) == "Calculé de septembre à juillet."
    assert texte(partial.periode(8, 10)) == "Calculé d'août à octobre."


def test_periode_sans_saison_donne_annee_entiere(partial):
    assert texte(partial.periode(None, None)) == "Calculé sur l'année entière."


def test_periode_pour_toutes_les_cultures_du_module(partial):
    """Chaque saison définie dans CULTURES doit produire une phrase de période valide."""
    for id_culture, c in CULTURES.items():
        saison = c.get("saison")
        debut, fin = saison if saison else (None, None)
        t = texte(partial.periode(debut, fin))
        assert t.startswith("Calculé ") and t.endswith("."), (id_culture, t)



SEUILS_MAIS = {"gdd_maturite": 1600, "seuil_gel": 0, "gel_tolere": 3, "seuil_stress": 35, "stress_tolere": 18}


def test_seuils_affiches_sous_les_indicateurs(partial):
    assert "à partir de 35 °C" in texte(partial.explication("jours_stress_thermique", "x", SEUILS_MAIS))
    assert "Jusqu'à 18 jours par an" in texte(partial.explication("jours_stress_thermique", "x", SEUILS_MAIS))
    assert "gel sous 0 °C" in texte(partial.explication("jours_gel", "x", SEUILS_MAIS))
    assert "Jusqu'à 3 jours par an" in texte(partial.explication("jours_gel", "x", SEUILS_MAIS))


def test_gel_sans_tolerance(partial):
    seuils = {**SEUILS_MAIS, "gel_tolere": 0}
    assert "Aucun jour de gel toléré" in texte(partial.explication("jours_gel", "x", seuils))


def test_pas_de_seuil_pour_le_bilan_ni_sans_seuils(partial):
    assert "Seuil de cette culture" not in texte(partial.explication("bilan_hydrique_mm", "x", SEUILS_MAIS))
    assert "Seuil de cette culture" not in texte(partial.explication("jours_gel", "x"))


def test_verdict_dit_que_seul_le_gdd_rend_non_viable(partial):
    assert "Seul le manque de chaleur peut rendre la culture « non viable »" in texte(partial.explication_verdict())