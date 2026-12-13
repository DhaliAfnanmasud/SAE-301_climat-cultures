"""Graphiques climatiques mensuels : tableau de données accessible et styles accessibles"""

import re
from html.parser import HTMLParser
from pathlib import Path
from flask import render_template
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from app import create_app
from app.filtres import nombre_fr

RACINE = Path(__file__).resolve().parents[1]

INDICATEURS = {
    "id_commune": 13, "id_culture": 1, "id_temps": 2, "id_modele": 1,
    "jours_gel": 2.5, "gdd": 3300.0, "jours_stress_thermique": 10.0, "bilan_hydrique_mm": -150.3, "id_verdict": 1,
    "verdict": "viable", "nb_annees": 11, "nb_annees_incompletes": 0, "serie_incomplete": False,
    "nb_jours_ignores": 0, "mois_debut": 4, "mois_fin": 10,
}
DONNEES = {"labels": ["2040-01", "2040-02", "2040-03"], "t_min": [1.0, None, 3.25], "t_max": [9.0, 10.0, 12.0],
           "t_moy": [5.0, 6.0, 7.5], "precip": [20.0, 30.5, 0.0]}


def _tableau(donnees):
    env = Environment(loader=FileSystemLoader(RACINE / "app" / "templates"), undefined=StrictUndefined, autoescape=True)
    env.filters["nombre_fr"] = nombre_fr
    return env.from_string("{% from 'analyse/_tableau_climat.html' import tableau_climat %}{{ tableau_climat(d) }}").render(d=donnees)


def _page(**extra):
    contexte = dict(erreur=None, indicateurs=INDICATEURS, classe_verdict="success", libelle_verdict="Viable",
                    nom_commune="Toulouse", nom_culture="Maïs grain", libelle_horizon="2050 (2040–2050)",
                    nb_jours=4018, donnees=DONNEES, resultat_reutilise=False)
    contexte.update(extra)
    with create_app().test_request_context("/analyse/resultat?commune=13&culture=1&horizon=2"):
        return render_template("analyse/resultat.html", **contexte)


class _Relevé(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.th, self.tr = [], [], 0
        self.attrs = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append(tag)
        self.attrs.append((tag, a))
        if tag == "th":
            self.th.append(a.get("scope"))
        if tag == "tr":
            self.tr += 1


def _relever(html):
    r = _Relevé()
    r.feed(html)
    return r


# --- Tableau ---------------------------------------------------------------------------------------------------

def test_tableau_derriere_un_details_natif_avec_legende_et_en_tetes():
    r = _relever(_tableau(DONNEES))
    assert "details" in r.tags and "summary" in r.tags and "caption" in r.tags
    assert r.th.count("col") == 5 and r.th.count("row") == 3   # 5 colonnes, un en-tête de ligne par mois


def test_tableau_une_ligne_par_mois():
    assert _relever(_tableau(DONNEES)).tr == 1 + len(DONNEES["labels"])


def test_tableau_zone_defilante_atteignable_au_clavier():
    zones = [a for t, a in _relever(_tableau(DONNEES)).attrs if t == "div" and "table-responsive" in a.get("class", "")]
    assert zones and zones[0].get("tabindex") == "0" and zones[0].get("role") == "region" and zones[0].get("aria-labelledby")


def test_tableau_virgule_francaise_et_valeur_absente_jamais_zero():
    html = _tableau(DONNEES)
    assert "3,2" in html and "30,5" in html and "n.d." in html
    assert "<td>n.d.</td>" in html and "<td>0,0</td>" in html   # un vrai 0 reste 0, une absence devient n.d.


def test_tableau_rien_sans_donnees():
    assert _tableau(None).strip() == "" and _tableau({"labels": []}).strip() == ""


# --- Page résultat ---------------------------------------------------------------------------------------------

def test_la_page_resultat_contient_le_tableau_du_graphique_climatique():
    page = _page()
    assert 'id="tableau-climat"' in page and "Voir les données du graphique climatique" in page


def test_pas_de_tableau_quand_le_graphique_n_existe_pas():
    page = _page(donnees=None)
    assert 'id="tableau-climat"' not in page and "Graphique climatique non disponible" in page


def test_la_palette_est_chargee_avant_le_script_du_graphique():
    page = _page()
    assert "palette-accessible.js" in page
    assert page.index("palette-accessible.js") < page.index('new Chart(document.getElementById("graphique-climat")')


def test_le_graphique_climatique_n_utilise_plus_les_anciennes_couleurs_faibles():
    page = _page()
    for ancien in ("#d9534f", "#4baf50", "#4f8fc0", "rgba(84, 114, 91, 0.35)"):
        assert ancien not in page, ancien


def test_chaque_courbe_a_un_style_de_trait_et_une_forme():
    page = _page()
    for serie in ("t_max", "t_moy", "t_min"):
        assert f"...styleSerie(window.PaletteCC.series.{serie})" in page
    assert "borderDash: s.tirets" in page and "pointStyle: s.point" in page
    assert re.search(r"precipitations\.contour", page), "les barres de précipitations doivent avoir un contour"