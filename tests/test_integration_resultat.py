"""Branchement de l'enveloppe du graphique d'évolution dans resultat.html"""

import re
from html.parser import HTMLParser
from flask import render_template
from app import create_app
from app.services.calcul_indicateurs import calculer_fourchette

BASE = {"id_commune": 13, "id_culture": 1, "id_temps": 2, "serie_incomplete": False}
MRI = {**BASE, "id_modele": 1, "jours_gel": 3.0, "gdd": 2854.7, "jours_stress_thermique": 14.7, "bilan_hydrique_mm": -351.0, "id_verdict": 1}

CMCC = {**BASE, "id_modele": 2, "jours_gel": 8.0, "gdd": 2958.8, "jours_stress_thermique": 20.7, "bilan_hydrique_mm": -419.2, "id_verdict": 2}

INDICATEURS = {**MRI, "verdict": "viable", "nb_annees": 11, "nb_annees_incompletes": 0, "nb_jours_ignores": 0, "mois_debut": 4, "mois_fin": 10}

DONNEES = {"labels": ["2040-01", "2040-02"], "t_min": [1.0, 2.0], "t_max": [9.0, 10.0], "t_moy": [5.0, 6.0], "precip": [20.0, 30.0]}


def _page(avec_horizons=True):
    fourchette = calculer_fourchette([MRI, CMCC])
    par_modele = [{**{c: 1.5 for c in ("jours_gel", "gdd", "jours_stress_thermique", "bilan_hydrique_mm")},
                   "id_modele": 1, "nom": "MRI", "est_repere": True, "libelle_verdict": "Viable"}]
    par_horizon = [{"id_temps": 2, "libelle": "2050 (2040–2050)", "est_selectionne": True, "fourchette": fourchette,
                    "par_modele": par_modele, "modeles_en_echec": []}] if avec_horizons else []
    with create_app().test_request_context("/analyse/resultat?commune=13&culture=1&horizon=2"):
        return render_template(
            "analyse/resultat.html", erreur=None, indicateurs=INDICATEURS, classe_verdict="success", libelle_verdict="Viable",
            nom_commune="Toulouse", nom_culture="Maïs grain", libelle_horizon="2050 (2040–2050)", nb_jours=4018,
            donnees=DONNEES, resultat_reutilise=False, fourchette=fourchette, par_modele=par_modele,
            par_horizon=par_horizon, modeles_en_echec=[], modele_graphique="MRI")


class _Releve(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canvas, self.radios, self.ids = [], [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "canvas":
            self.canvas.append(a)
        if tag == "input" and a.get("type") == "radio" and a.get("name") == "indicateur-evolution":
            self.radios.append(a)


def test_le_canvas_de_dev_b_est_dans_la_page_avec_le_bon_identifiant_et_un_aria_label():
    r = _Releve()
    r.feed(_page())
    evolution = [c for c in r.canvas if c.get("id") == "graphique-evolution-incertitude"]
    assert len(evolution) == 1
    assert evolution[0].get("role") == "img" and len(evolution[0].get("aria-label", "")) > 60


def test_les_radios_sont_la_et_stress_thermique_est_coche_par_defaut():
    r = _Releve()
    r.feed(_page())
    assert [x["value"] for x in r.radios] == ["jours_gel", "gdd", "jours_stress_thermique", "bilan_hydrique_mm"]
    assert [x["value"] for x in r.radios if "checked" in x] == ["jours_stress_thermique"]


def test_le_bloc_visible_au_depart_est_celui_de_l_indicateur_coche():
    page = _page()
    visibles = [m.group(1) for m in re.finditer(r'<div data-resume-indicateur="(\w+)"([^>]*)>', page) if "hidden" not in m.group(2)]
    assert visibles == ["jours_stress_thermique"]


def test_ordre_dans_la_page_verdict_puis_evolution_incertitude_puis_graphique_climatique():
    page = _page()
    verdict = page.index("Verdict")
    evolution = page.index('id="titre-evolution-incertitude"')
    climat = page.index('id="graphique-climat"')
    assert verdict < evolution < climat


def test_aucun_identifiant_en_double_dans_la_page():
    r = _Releve()
    r.feed(_page())
    doublons = {i for i in r.ids if r.ids.count(i) > 1}
    assert not doublons, doublons


def test_sans_horizons_la_page_reste_valide_et_sans_enveloppe():
    page = _page(avec_horizons=False)
    assert "graphique-evolution-incertitude" not in page and 'id="graphique-climat"' in page


# --- Éléments dont le JavaScript des courbes (static/js/evolution-incertitude.js) a besoin ------------------------

def test_la_page_contient_tous_les_elements_lus_par_le_javascript_des_courbes():
    r = _Releve()
    r.feed(_page())
    for identifiant in ("graphique-evolution-incertitude", "donnees-evolution", "repli-evolution", "annonce-evolution",
                        "graphique-fourchettes-horizons", "repli-fourchettes-horizons"):
        assert identifiant in r.ids, identifiant
    assert "data-enveloppe-evolution" in _page()


def test_les_donnees_json_ont_la_forme_attendue_par_le_javascript():
    import json
    m = re.search(r'<script id="donnees-evolution" type="application/json">(.*?)</script>', _page(), re.S)
    horizons = json.loads(m.group(1))
    assert horizons[0]["libelle"] == "2050 (2040–2050)"
    gel = horizons[0]["fourchette"]["indicateurs"]["jours_gel"]
    assert {"min", "max", "repere", "nb_modeles"} <= set(gel) and gel["min"] == 3.0 and gel["max"] == 8.0


def test_le_second_graphique_est_cache_tant_que_le_javascript_ne_l_a_pas_affiche():
    page = _page()
    assert re.search(r'<canvas id="graphique-fourchettes-horizons"[^>]*\bhidden\b', page)