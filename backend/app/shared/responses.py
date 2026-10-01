from typing import Any

from fastapi import Request

from app.shared.utils import serialize


def envelope(request: Request, data: Any, meta: dict | None = None) -> dict:
    out = {"data": serialize(data), "requestId": request.state.request_id}
    if meta is not None:
        out["meta"] = meta
    return out
