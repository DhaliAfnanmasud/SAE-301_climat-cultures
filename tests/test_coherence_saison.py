"""Verifie que la saison de chaque culture (CULTURES) est la meme que mois_debut / mois_fin de Dim_Culture
dans creation_bdd.sql. Ignore (skip) si creation_bdd.sql est absent du depot."""
import ast
import glob
import os
import re

from app.services.calcul_indicateurs import CULTURES

ICI = os.path.dirname(os.path.abspath(__file__))


def test_saison_identique_a_dim_culture():
    fichiers = glob.glob(os.path.join(ICI, "creation_bdd.sql"))
    if not fichiers:
        try:
            import pytest
        except ImportError:
            return
        pytest.skip("creation_bdd.sql absent du depot (test du pole DATA)")
    with open(fichiers[0], encoding="utf-8") as f:
        texte = f.read()
    bloc = texte.split("INSERT INTO Dim_Culture", 1)[1].split(";", 1)[0]
    lignes = [l.strip().rstrip(",") for l in bloc.splitlines() if l.strip().startswith("('")]
    assert len(lignes) == len(CULTURES)
    for i, l in enumerate(lignes, start=1):
        v = ast.literal_eval(re.sub(r"\bNULL\b", "None", l))
        base_sql = None if v[12] is None else (v[12], v[13])      # (mois_debut, mois_fin), None = annee entiere
        assert base_sql == CULTURES[i]["saison"], (CULTURES[i]["nom"], base_sql, CULTURES[i]["saison"])
