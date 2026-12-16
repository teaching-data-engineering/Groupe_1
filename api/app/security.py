import os
import secrets
from typing import Annotated

from fastapi import Header, HTTPException

# Le token vient d'une variable d'environnement : il n'est écrit dans aucun fichier du projet
API_TOKEN = os.environ.get("API_TOKEN")
if not API_TOKEN:
    raise ValueError("La variable d'environnement API_TOKEN est absente : l'API ne démarre pas sans token.")


def verify_token(x_token: Annotated[str | None, Header()] = None, token: str | None = None):
    """Refuse la requête (403) si le token, dans l'en-tête X-Token ou dans l'URL, est absent ou incorrect."""
    received_token = x_token or token
    if received_token is None or not secrets.compare_digest(received_token.encode(), API_TOKEN.encode()):
        raise HTTPException(status_code=403, detail="Token absent ou invalide")
