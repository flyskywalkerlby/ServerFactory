from __future__ import annotations

from serverfactory.config import Settings


class UnauthorizedError(Exception):
    pass


def check_bearer_token(settings: Settings, authorization: str | None) -> None:
    if settings.api_token is None:
        return

    expected = f"Bearer {settings.api_token}"
    if authorization != expected:
        raise UnauthorizedError("Missing or invalid bearer token.")
