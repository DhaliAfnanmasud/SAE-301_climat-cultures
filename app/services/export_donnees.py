"""Droit d'accès (RGPD) : contenu de l'export des données d'un compte."""
from datetime import datetime, timezone


def _iso(date):
    return date.isoformat() if date else None


def exporter_donnees(utilisateur, maintenant=None):
    """Renvoie, sous forme de dictionnaire, tout ce que l'application garde sur ce compte.

    Le mot de passe n'y figure jamais, pas même sous forme chiffrée. Les résultats
    d'analyse n'y figurent pas non plus.
    """
    maintenant = maintenant or datetime.now(timezone.utc)
    return {
        "genere_le": maintenant.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "compte": {
            "email": utilisateur.email,
            "date_creation": _iso(utilisateur.date_creation),
            "consentement_rgpd": bool(utilisateur.consentement_rgpd),
            "date_consentement": _iso(utilisateur.date_consentement),
        },
        "remarques": [
            "Votre mot de passe n'est pas inclus : il n'est conservé que sous forme chiffrée.",
            "Les résultats d'analyse enregistrés par l'application sont partagés entre tous les visiteurs "
            "et ne contiennent aucune donnée vous concernant : ils ne figurent donc pas ici.",
        ],
    }