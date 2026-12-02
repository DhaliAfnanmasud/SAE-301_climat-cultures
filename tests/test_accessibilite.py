"""Garde-fous d'accessibilité (WCAG AA) : si quelqu'un casse un de ces points,
un test échoue. Ils complètent l'audit Lighthouse sans le remplacer."""
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

from app import create_app

CSS = (Path(__file__).resolve().parent.parent / "app" / "static" / "css" / "style.css").read_text(encoding="utf-8")
PAGES = ["/", "/carte", "/faq", "/contact", "/assistance", "/rgpd", "/compte/connexion", "/compte/inscription"]


class _Analyse(HTMLParser):
    """Relève ce qui compte pour l'accessibilité dans une page HTML."""

    def __init__(self):
        super().__init__()
        self.lang = None
        self.titres, self.ids, self.images_sans_alt = [], set(), 0
        self.labels_for, self.champs, self.liens_vides = set(), [], 0
        self.liens_evitement, self.titre_page = [], ""
        self._dans_titre = False
        self._lien = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "title":
            self._dans_titre = True
        if re.fullmatch(r"h[1-6]", tag):
            self.titres.append(int(tag[1]))
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "img" and "alt" not in a:
            self.images_sans_alt += 1
        if tag == "label" and a.get("for"):
            self.labels_for.add(a["for"])
        if tag in ("input", "select", "textarea") and a.get("type") not in ("hidden", "submit", "button"):
            self.champs.append(a)
        if tag == "a":
            self._lien = {"texte": "", "aria": a.get("aria-label"), "img_alt": False}
            if a.get("href", "").startswith("#") and "skip-link" in a.get("class", ""):
                self.liens_evitement.append(a["href"][1:])
        if tag == "img" and self._lien is not None and a.get("alt"):
            self._lien["img_alt"] = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._dans_titre = False
        if tag == "a" and self._lien is not None:
            if not (self._lien["texte"].strip() or self._lien["aria"] or self._lien["img_alt"]):
                self.liens_vides += 1
            self._lien = None

    def handle_data(self, data):
        if self._dans_titre:
            self.titre_page += data
        if self._lien is not None:
            self._lien["texte"] += data


def _page(chemin, statut=200):
    reponse = create_app().test_client().get(chemin)
    assert reponse.status_code == statut
    analyse = _Analyse()
    analyse.feed(reponse.get_data(as_text=True))
    return analyse


def _luminance(hexa):
    hexa = hexa.lstrip("#")
    canaux = [int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lineaire = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canaux]
    return 0.2126 * lineaire[0] + 0.7152 * lineaire[1] + 0.0722 * lineaire[2]


def _contraste(a, b):
    clair, sombre = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (clair + 0.05) / (sombre + 0.05)


def _variable_css(nom):
    return re.search(rf"{re.escape(nom)}:\s*(#[0-9a-fA-F]{{6}})", CSS).group(1)


# --- Structure des pages -------------------------------------------------------------

@pytest.mark.parametrize("chemin", PAGES)
def test_bases_de_la_page(chemin):
    page = _page(chemin)

    assert page.lang == "fr"
    assert page.titre_page.strip(), "la page doit avoir un <title>"
    assert page.titres.count(1) == 1, "une page = un seul <h1>"


@pytest.mark.parametrize("chemin", PAGES)
def test_hierarchie_des_titres_sans_saut(chemin):
    titres = _page(chemin).titres

    assert titres[0] == 1, "le premier titre doit être le <h1>"
    for precedent, suivant in zip(titres, titres[1:]):
        assert suivant <= precedent + 1, f"saut de niveau de titre : h{precedent} puis h{suivant}"


@pytest.mark.parametrize("chemin", PAGES)
def test_lien_d_evitement_vers_le_contenu(chemin):
    page = _page(chemin)

    assert page.liens_evitement == ["contenu"]
    assert "contenu" in page.ids, "la cible du lien d'évitement est introuvable"


@pytest.mark.parametrize("chemin", PAGES)
def test_images_et_liens_ont_un_texte_alternatif(chemin):
    page = _page(chemin)

    assert page.images_sans_alt == 0
    assert page.liens_vides == 0


@pytest.mark.parametrize("chemin", ["/compte/connexion", "/compte/inscription"])
def test_chaque_champ_de_formulaire_a_une_etiquette(chemin):
    page = _page(chemin)

    assert page.champs, "formulaire attendu"
    for champ in page.champs:
        assert champ.get("id") in page.labels_for or champ.get("aria-label"), f"champ sans étiquette : {champ}"


def test_la_page_404_est_accessible_elle_aussi():
    page = _page("/cette-page-n-existe-pas", statut=404)

    assert page.lang == "fr" and page.titres.count(1) == 1
    assert page.liens_evitement == ["contenu"]


# --- Contrastes de la charte (AA : 4,5:1 pour le texte) ---------------------------------

@pytest.mark.parametrize(
    "texte, fond",
    [
        ("#ffffff", "--cc-vert-bouton"),   # texte du bouton principal
        ("#ffffff", "--cc-vert-fonce"),    # bouton au survol, panneau des pages de compte
        ("#ffffff", "--cc-fond"),          # navbar
        ("--cc-vert-vif", "--cc-fond"),    # liens de la navbar au survol
        ("--bs-link-color", "#ffffff"),    # liens sur fond blanc
        ("--bs-link-color", "--cc-clair-2"),  # liens sur le fond clair des pages de compte
    ],
)
def test_contraste_texte_de_la_charte(texte, fond):
    def couleur(valeur):
        return _variable_css(valeur) if valeur.startswith("--") else valeur

    assert _contraste(couleur(texte), couleur(fond)) >= 4.5


def test_texte_du_pied_de_page_assez_opaque():
    # Mesuré sur l'image : à 80 % d'opacité le pire contraste était de 3,97:1.
    opacite = float(re.search(r"\.footer-texte\s*\{\s*color:\s*rgba\(255,\s*255,\s*255,\s*([0-9.]+)\)", CSS).group(1))

    assert opacite >= 0.9