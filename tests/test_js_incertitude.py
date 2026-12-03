import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.skipif(
    shutil.which("node") is None,
    reason="Node.js non installé"
)
def test_javascript_incertitude():
    """Execute les tests JavaScript des graphiques d'incertitude."""
    racine = Path(__file__).resolve().parents[1]

    resultat = subprocess.run(
        ["node", "tests/js/incertitude.test.js"],
        cwd=racine,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30
    )

    assert resultat.returncode == 0, resultat.stderr
    assert "6 scénarios OK" in resultat.stdout