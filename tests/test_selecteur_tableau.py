"""Garde-fous : sélecteur d'indicateur, tableau de données accessible, palette des graphiques.
"""

import json
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from app.filtres import nombre_fr

RACINE = Path(__file__).resolve().parents[1]
CLES = ["jours_gel", "gdd", "jours_stress_thermique", "bilan_hydrique_mm"]

def _env():
    env = Environment(loader=FileSystemLoader(RACINE / "app" / "templates"), undefined=StrictUndefined, autoescape=True)
    env.filters["nombre_fr"] = nombre_fr
    return env

def _fourchette(valeurs=(1.0, 2.5, 4.0), nb=2):
    return {
        "nb_modeles": nb,
        "indicateurs": {c: {"min": valeurs[0], "repere": valeurs[1], "max": valeurs[2], "nb_modeles": nb} for c in CLES},
    }


def _par_modele():
    base = {c: 1.5 for c in CLES}
    return [
        {**base, "id_modele": 1, "nom": "MRI", "est_repere": True, "libelle_verdict": "Viable"},
        {**base, "id_modele": 2, "nom": "CMCC", "est_repere": False, "libelle_verdict": "Menacée", "bilan_hydrique_mm": None},
    ]


def _par_horizon(fourchette_vide=False):
    return [
        {"libelle": "2030 (2030–2040)", "est_selectionne": False, "fourchette": _fourchette(), "modeles_en_echec": []},
        {"libelle": "2050 (2040–2050)", "est_selectionne": True,
         "fourchette": None if fourchette_vide else _fourchette(), "modeles_en_echec": ["CMCC"]},
    ]


def _rendre(macro_fichier, appel):
    return _env().from_string("{% from '" + macro_fichier + "' import " + appel.split("(")[0] + " %}{{ " + appel + " }}").render(
        par_modele=_par_modele(), par_horizon=_par_horizon(), ph_vide=_par_horizon(True))


class _Relevé(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.inputs, self.labels_for, self.th, self.caption = [], [], set(), [], False
        self.attrs_par_tag = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append(tag)
        self.attrs_par_tag.setdefault(tag, []).append(a)
        if tag == "input":
            self.inputs.append(a)
        if tag == "label" and a.get("for"):
            self.labels_for.add(a["for"])
        if tag == "th":
            self.th.append(a.get("scope"))


def _relever(html):
    r = _Relevé()
    r.feed(html)
    return r


# --- Sélecteur -------------------------------------------------------------------------------------------------

def test_selecteur_quatre_radios_nommes_comme_convenu_avec_dev_b():
    r = _relever(_rendre("analyse/_selecteur_evolution.html", "selecteur_evolution()"))
    radios = [i for i in r.inputs if i.get("type") == "radio"]
    assert [i["value"] for i in radios] == CLES
    assert {i["name"] for i in radios} == {"indicateur-evolution"}
    assert sum("checked" in i for i in radios) == 1


def test_selecteur_accessible_au_clavier_et_aux_lecteurs_d_ecran():
    html = _rendre("analyse/_selecteur_evolution.html", "selecteur_evolution()")
    r = _relever(html)
    assert "fieldset" in r.tags and "legend" in r.tags
    assert all(i["id"] in r.labels_for for i in r.inputs)
    assert all(i.get("aria-controls") == "graphique-evolution-incertitude" for i in r.inputs)
    assert 'id="annonce-evolution"' in html and 'aria-live="polite"' in html
    assert "tabindex" not in html  # un groupe de radios natif gère déjà Tab et les flèches


def test_selecteur_indicateur_par_defaut_modifiable():
    r = _relever(_rendre("analyse/_selecteur_evolution.html", "selecteur_evolution('gdd')"))
    assert [i["value"] for i in r.inputs if "checked" in i] == ["gdd"]


# --- Tableaux --------------------------------------------------------------------------------------------------

def _tableaux():
    return _rendre("analyse/_tableau_donnees.html", "tableau_donnees(par_modele, par_horizon, '2050 (2040–2050)')")


def test_tableaux_derriere_un_details_natif():
    r = _relever(_tableaux())
    assert "details" in r.tags and "summary" in r.tags
    assert r.tags.count("table") == 2 and r.tags.count("caption") == 2


def test_tableaux_en_tetes_associes_aux_cellules():
    r = _relever(_tableaux())
    assert r.th and all(s in ("col", "row") for s in r.th)
    assert "col" in r.th and "row" in r.th


def test_tableaux_zones_defilantes_atteignables_au_clavier():
    r = _relever(_tableaux())
    zones = [a for a in r.attrs_par_tag["div"] if "table-responsive" in a.get("class", "")]
    assert zones and all(z.get("tabindex") == "0" and z.get("role") == "region" and z.get("aria-labelledby") for z in zones)


def test_tableaux_valeur_absente_affichee_n_d_et_jamais_zero():
    html = _tableaux()
    assert "n.d." in html            # bilan hydrique de CMCC absent
    assert "1,5" in html and "2,5" in html  # virgule française


def test_tableaux_repere_et_horizon_choisi_dits_en_texte():
    html = _tableaux()
    assert "MRI (repère)" in html and "(horizon choisi)" in html
    assert "Modèles indisponibles" in html and "CMCC" in html


def test_tableaux_horizon_sans_fourchette_ne_plante_pas():
    html = _env().from_string(
        "{% from 'analyse/_tableau_donnees.html' import tableau_donnees %}{{ tableau_donnees(none, ph_vide) }}"
    ).render(ph_vide=_par_horizon(True))
    assert "n.d." in html and "<td>0</td>" in html


# --- Palette ---------------------------------------------------------------------------------------------------

def _luminance(h):
    r, g, b = (int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _contraste_sur_blanc(h):
    return 1.05 / (_luminance(h) + 0.05)


@pytest.fixture(scope="module")
def palette():
    if not shutil.which("node"):
        pytest.skip("Node.js absent")
    chemin = RACINE / "app" / "static" / "js" / "palette-accessible.js"
    sortie = subprocess.run(["node", "-e", f"console.log(JSON.stringify(require({json.dumps(str(chemin))})))"],
                            capture_output=True, text=True, check=True).stdout
    return json.loads(sortie)


def test_palette_traits_contraste_3_pour_1_sur_blanc(palette):
    couleurs = list(palette["traits"].values()) + [s["couleur"] for s in palette["series"].values()] + [palette["precipitations"]["contour"]]
    for c in couleurs:
        assert _contraste_sur_blanc(c) >= 3, f"{c} : {_contraste_sur_blanc(c):.2f}:1"


def test_palette_la_couleur_n_est_jamais_seule(palette):
    series = palette["series"].values()
    assert len({tuple(s["tirets"]) for s in series}) == len(series)   # trait différent par série
    assert len({s["point"] for s in series}) == len(series)           # forme différente par série
    assert all(s["rayon"] > 0 for s in series)                        # les formes sont réellement dessinées


def test_palette_formes_identiques_a_la_legende(palette):
    assert palette["series"]["t_max"]["point"] == "rectRot"    # ◆ maximum
    assert palette["series"]["t_moy"]["point"] == "circle"     # ○ repère
    assert palette["series"]["t_min"]["point"] == "triangle"   # ▲ minimum