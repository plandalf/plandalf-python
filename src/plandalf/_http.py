from __future__ import annotations

from typing import Union
from urllib.parse import quote

import httpx

BASE_URL = "https://admin.plandalf.dev/api"


def segment(value: Union[str, int]) -> str:
    if str(value) in ("", ".", ".."):
        raise ValueError("Expected a path identifier")
    return quote(str(value), safe="")


def headers(token: str) -> dict[str, str]:
    if not token.strip():
        raise ValueError("Expected a Plandalf token")
    return {"Authorization": f"Bearer {token}", "Accept": "application/json"}


def decode(response: httpx.Response, model):
    response.raise_for_status()
    data = response.json()
    # The API can wrap a single resource in a data envelope.
    if (
        isinstance(data, dict)
        and "data" not in model.model_fields
        and isinstance(data.get("data"), dict)
    ):
        data = data["data"]
    return model.model_validate(data)
