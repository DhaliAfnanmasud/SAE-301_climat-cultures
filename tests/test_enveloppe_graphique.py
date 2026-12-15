"""Enveloppe accessible du graphique d'évolution : titre, phrases de fourchette, mentions, aria-label, légende et tableau."""

import json
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from app.services.calcul_indicateurs import calculer_fourchette
from app.filtres import nombre_fr

RACINE = Path(__file__).resolve().parents[1]
CLES = ["jours_gel", "gdd", "jours_stress_thermique", "bilan_hydrique_mm"]
BASE = {"id_commune": 13, "id_culture": 1, "id_temps": 2, "serie_incomplete": False}


def _res(id_modele, gel, gdd, stress, bilan, verdict=1):
    return {**BASE, "id_modele": id_modele, "jours_gel": gel, "gdd": gdd, "jours_stress_thermique": stress,
            "bilan_hydrique_mm": bilan, "id_verdict": verdict}


MRI = _res(1, 3.0, 2854.7, 14.7, -351.0)
CMCC = _res(2, 8.0, 2958.8, 20.7, -419.2, 2)
TROIS = _res(3, 5.5, 2900.0, 17.0, -380.0)


def _horizon(libelle, resultats, choisi=False, echec=()):
    return {"id_temps": 1, "libelle": libelle, "est_selectionne": choisi,
            "fourchette": calculer_fourchette(resultats) if resultats else None,
            "par_modele": [], "modeles_en_echec": list(echec)}


def _par_modele():
    base = {c: 1.5 for c in CLES}
    return [{**base, "id_modele": 1, "nom": "MRI", "est_repere": True, "libelle_verdict": "Viable"}]


def _rendre(par_horizon, defaut=None):
    arg = f", defaut='{defaut}'" if defaut else ""
    gabarit = ("{% from 'analyse/_enveloppe_graphique.html' import enveloppe_graphique %}"
               "{% call(aria_label) enveloppe_graphique(pm, ph, '2050 (2040–2050)'" + arg + ") %}"
               "<canvas id=\"graphique-evolution-incertitude\" role=\"img\" aria-label=\"{{ aria_label }}\"></canvas>"
               "{% endcall %}")
    env = Environment(loader=FileSystemLoader(RACINE / "app" / "templates"), undefined=StrictUndefined, autoescape=True)
    env.filters["nombre_fr"] = nombre_fr
    return env.from_string(gabarit).render(pm=_par_modele(), ph=par_horizon) 

def _texte(html):
    return " ".join(re.sub(r"<[^>]+>", " ", html).replace("&#39;", "'").replace("&amp;", "&").split())


class _Blocs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.blocs, self.titres, self.attrs = {}, [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.attrs.append((tag, a))
        if "data-resume-indicateur" in a:
            self.blocs[a["data-resume-indicateur"]] = a
        if tag in ("h2", "h3"):
            self.titres.append(int(tag[1]))


def _relever(html):
    r = _Blocs()
    r.feed(html)
    return r


def _deux():
    return [_horizon("2030 (2030–2040)", [MRI, CMCC]), _horizon("2050 (2040–2050)", [MRI, CMCC], choisi=True)]


# --- Structure -------------------------------------------------------------------------------------------------

def test_section_nommee_quatre_blocs_un_seul_visible():
    html = _rendre(_deux())
    r = _relever(html)
    assert 'aria-labelledby="titre-evolution-incertitude"' in html and 'id="titre-evolution-incertitude"' in html
    assert list(r.blocs) == CLES
    visibles = [c for c, a in r.blocs.items() if "hidden" not in a]
    assert visibles == ["jours_gel"]


def test_indicateur_par_defaut_modifiable():
    r = _relever(_rendre(_deux(), defaut="gdd"))
    assert [c for c, a in r.blocs.items() if "hidden" not in a] == ["gdd"]


def test_hierarchie_des_titres_h2_puis_h3():
    r = _relever(_rendre(_deux()))
    assert r.titres[0] == 2 and set(r.titres[1:]) == {3}


def test_selecteur_et_tableau_sont_dans_l_enveloppe():
    html = _rendre(_deux())
    assert html.count('name="indicateur-evolution"') == 4
    assert "Voir les données" in html and html.count("<table") == 2


def test_rien_n_est_affiche_sans_horizon():
    assert _rendre([]).strip() == ""


# --- Phrase de fourchette --------------------------------------------------------------------------------------

def test_phrase_de_fourchette_avec_repere_et_unite():
    t = _texte(_rendre(_deux()))
    assert "Jours de gel, horizon 2050 (2040–2050) : entre 3,0 et 8,0 jours par an selon les modèles (repère MRI : 3,0)." in t
    assert "Écart entre modèles : 5,0 jours par an" in t


def test_phrase_pour_chaque_indicateur_avec_son_unite():
    t = _texte(_rendre(_deux()))
    assert "entre 2 854,7 et 2 958,8 °C·jour par an" in t
    assert "entre -419,2 et -351,0 mm par an" in t


def test_modeles_qui_concordent():
    ph = [_horizon("2050 (2040–2050)", [MRI, {**MRI, "id_modele": 2}], choisi=True)]
    t = _texte(_rendre(ph))
    assert "les modèles concordent : 3,0 jours par an" in t


def test_un_seul_modele_pas_de_fourchette():
    ph = [_horizon("2050 (2040–2050)", [MRI], choisi=True)]
    t = _texte(_rendre(ph))
    assert "une seule valeur (3,0 jours par an), pas de fourchette" in t
    assert "Écart entre modèles" not in t and "entre 3,0 et" not in t


def test_horizon_sans_aucune_donnee_ne_plante_pas():
    ph = [_horizon("2030 (2030–2040)", [MRI, CMCC]), _horizon("2050 (2040–2050)", [], choisi=True, echec=["MRI", "CMCC"])]
    t = _texte(_rendre(ph))
    assert "horizon 2050 (2040–2050) : donnée non disponible" in t
    assert "Fourchette calculée sur 0 modèle sur 2" in t


def test_valeur_absente_pour_un_indicateur_jamais_zero():
    sans_bilan = [{**MRI, "bilan_hydrique_mm": None}, {**CMCC, "bilan_hydrique_mm": None}]
    t = _texte(_rendre([_horizon("2050 (2040–2050)", sans_bilan, choisi=True)]))
    assert "Bilan hydrique, horizon 2050 (2040–2050) : donnée non disponible." in t


# --- Mentions --------------------------------------------------------------------------------------------------

def test_mention_deux_modeles_sur_trois():
    ph = [_horizon("2050 (2040–2050)", [MRI, CMCC], choisi=True, echec=["EC_Earth3P_HR"])]
    html = _rendre(ph)
    assert "Fourchette calculée sur 2 modèles sur 3 : EC_Earth3P_HR indisponible." in _texte(html)
    assert 'role="status"' in html


def test_pas_de_mention_quand_tous_les_modeles_repondent():
    html = _rendre(_deux())
    # les messages de repli du graphique contiennent « indisponible » mais restent cachés afin qu'on vérifie les alertes
    assert "Fourchette calculée sur" not in _texte(html) and "alert alert-warning" not in html


def test_mention_repere_absent_dans_le_texte_la_legende_et_la_phrase():
    ph = [_horizon("2050 (2040–2050)", [CMCC, TROIS], choisi=True)]  # pas de MRI (id 1)
    t = _texte(_rendre(ph))
    assert "Le modèle repère MRI est indisponible : aucune valeur repère n'est affichée." in t
    assert "(repère MRI indisponible)" in t
    assert "MRI (Japon), modèle de référence, le plus complet (tirets)" not in t   # la légende ne promet pas une courbe absente


# --- aria-label du canvas --------------------------------------------------------------------------------------

def test_aria_label_initial_resume_le_graphique_pour_chaque_horizon():
    html = _rendre(_deux())
    m = re.search(r'<canvas[^>]*aria-label="([^"]+)"', html)
    assert m, "le canvas doit recevoir un aria-label initial"
    label = " ".join(m.group(1).replace("&#39;", "'").split())
    assert label.startswith("Graphique d'évolution : Jours de gel (jours par an) selon l'horizon")
    assert "2030 (2030–2040) : entre 3,0 et 8,0 jours par an" in label
    assert "2050 (2040–2050) : entre 3,0 et 8,0 jours par an" in label and label.endswith(".")


def test_chaque_bloc_a_son_aria_label_pret_pour_le_javascript():
    r = _relever(_rendre(_deux()))
    for cle, a in r.blocs.items():
        label = a["data-aria-label"].replace("&#39;", "'")
        assert len(label) > 60 and label.startswith("Graphique d'évolution"), cle
    assert "°C·jour par an" in r.blocs["gdd"]["data-aria-label"] and "mm par an" in r.blocs["bilan_hydrique_mm"]["data-aria-label"]


# --- Légende ---------------------------------------------------------------------------------------------------

def test_legende_dit_le_style_de_trait_en_toutes_lettres_et_rappelle_la_projection():
    t = _texte(_rendre(_deux()))
    assert "Maximum (trait continu)" in t and "MRI (Japon), modèle de référence, le plus complet (tirets)" in t and "Minimum (pointillés)" in t
    assert "projections" in t and "pas des prédictions" in t
    html = _rendre(_deux())
    assert html.index("Maximum (trait continu)") < html.index('id="graphique-evolution-incertitude"')
    assert html.index("Minimum (pointillés)") < html.index('id="graphique-fourchettes-horizons"')


# --- Palette : styles du graphique d'évolution -----------------------------------------------------------------

def _luminance(h):
    r, g, b = (int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


@pytest.fixture(scope="module")
def evolution():
    if not shutil.which("node"):
        pytest.skip("Node.js absent")
    chemin = RACINE / "app" / "static" / "js" / "palette-accessible.js"
    sortie = subprocess.run(["node", "-e", f"console.log(JSON.stringify(require({json.dumps(str(chemin))}).evolution))"],
                            capture_output=True, text=True, check=True).stdout
    return json.loads(sortie)


def test_palette_evolution_formes_de_la_legende(evolution):
    assert evolution["maximum"]["point"] == "rectRot" and evolution["maximum"]["tirets"] == []
    assert evolution["repere"]["point"] == "circle" and evolution["repere"]["tirets"] == [8, 4]
    assert evolution["minimum"]["point"] == "triangle" and evolution["minimum"]["tirets"] == [2, 3]


def test_palette_evolution_contrastes_et_trois_styles_differents(evolution):
    courbes = [evolution[k] for k in ("maximum", "repere", "minimum")]
    for c in courbes + [{"couleur": evolution["bande"]["contour"]}]:
        assert 1.05 / (_luminance(c["couleur"]) + 0.05) >= 3, c
    assert len({tuple(c["tirets"]) for c in courbes}) == 3 and len({c["point"] for c in courbes}) == 3