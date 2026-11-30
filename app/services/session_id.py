import uuid

from flask import session

# Nom de la clé sous laquelle l'identifiant est rangé dans la session Flask
# La session est stockée côté navigateur, dans un cookie signé avec SECRET_KEY.
CLE_SESSION = "id_session"


def obtenir_id_session():
    """Renvoie l'identifiant anonyme du visiteur."""

    identifiant = session.get(CLE_SESSION)

    if not isinstance(identifiant, str) or not identifiant.strip():
        session[CLE_SESSION] = "sess_" + uuid.uuid4().hex

    return session[CLE_SESSION]