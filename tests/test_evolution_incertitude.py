"""Intégration des courbes DEV B avec les gabarits de DEV C, sans accès réseau."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from flask import render_template
from app import create_app

RACINE = Path(__file__).resolve().parents[1]


def _page(**extra):
    horizons = json.loads((RACINE / "tests/fixtures/evolution_toulouse.json").read_text(encoding="utf-8"))
    h = horizons[1]
    contexte = dict(
        erreur=None, nom_commune="Toulouse", nom_culture="Maïs grain",
        libelle_horizon=h["libelle"], par_horizon=horizons, par_modele=h["par_modele"],
        fourchette=h["fourchette"], modeles_en_echec=[],
        indicateurs=dict(h["par_modele"][0], mois_debut=4, mois_fin=10, nb_annees=11,
                        nb_annees_incompletes=0, nb_jours_ignores=0, serie_incomplete=False),
        libelle_verdict="Viable", classe_verdict="success", resultat_reutilise=False,
        donnees=None, nb_jours=0,
    )
    contexte.update(extra)
    with create_app().test_request_context("/analyse/resultat"):
        return render_template("analyse/resultat.html", **contexte)


def test_evolution_sans_series_mensuelles():
    page = _page()
    assert page.count('id="graphique-evolution-incertitude"') == 1
    assert page.count('name="indicateur-evolution"') == 4
    assert page.count('data-resume-indicateur=') == 4
    assert page.count('id="annonce-evolution"') == 1
    assert page.count('chart.umd.min.js') == 1
    assert page.index('chart.umd.min.js') < page.index('chart-defaults.js') < page.index('palette-accessible.js') < page.index('evolution-incertitude.js')
    m = re.search(r'<script id="donnees-evolution" type="application/json">(.*?)</script>', page, re.S)
    assert m
    horizons = json.loads(m.group(1))
    assert len(horizons) == 2
    assert horizons[0]['fourchette']['indicateurs']['jours_stress_thermique']['min'] == 6.8
    assert horizons[1]['fourchette']['indicateurs']['jours_stress_thermique']['max'] == 20.7
    assert 'id="graphique-climat"' not in page


def test_evolution_et_graphique_mensuel_coexistent():
    page = _page(donnees=dict(labels=['2040-01'], t_min=[0], t_moy=[5], t_max=[10], precip=[20]), nb_jours=31)
    assert 'id="graphique-evolution-incertitude"' in page
    assert 'id="graphique-climat"' in page
    assert 'id="tableau-climat"' in page
    assert page.count('chart.umd.min.js') == 1
    assert page.count('palette-accessible.js') == 1


def test_pas_evolution_en_cas_erreur_ou_absence_horizon():
    for page in (_page(erreur="Erreur test"), _page(par_horizon=[])):
        assert 'id="graphique-evolution-incertitude"' not in page
        assert 'evolution-incertitude.js' not in page


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js non installé")
def test_javascript_evolution():
    resultat = subprocess.run(["node", "tests/js/evolution-incertitude.test.js"], cwd=RACINE,
                              capture_output=True, encoding="utf-8", timeout=30)
    assert resultat.returncode == 0, resultat.stderr
    assert "16 scenarios OK" in resultat.stdout


def test_barres_par_horizon_partagent_le_selecteur():
    page = _page()
    assert page.count('id="graphique-fourchettes-horizons"') == 1
    assert page.count('id="repli-fourchettes-horizons"') == 1
    assert page.count('name="indicateur-evolution"') == 4
    assert 'id="graphique-fourchettes-horizons"' not in _page(par_horizon=[])
    assert 'id="graphique-fourchettes-horizons"' not in _page(erreur="Erreur test")
