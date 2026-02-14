from __future__ import annotations

from typing import Optional, Tuple, Any, Dict
import requests


def fetch_passport_score(
    wallet: str,
    api_base: str,
    scorer_id: str,
    api_key: str,
    timeout_seconds: int = 10
) -> Tuple[Optional[float], Optional[Dict[str, Any]]]:
    """Fetch a Gitcoin/Human Passport score for a wallet.

    Defensive parsing across possible response shapes.
    Returns (score, raw_json).
    """
    if not (wallet and api_base and scorer_id and api_key):
        return (None, None)

    url = f"{api_base.rstrip('/')}/v2/stamps/{scorer_id}/score/{wallet}"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    }
    r = requests.get(url, headers=headers, timeout=timeout_seconds)
    if r.status_code == 404:
        return (0.0, r.json() if r.content else None)
    r.raise_for_status()
    data = r.json()

    if isinstance(data, dict) and isinstance(data.get("score"), (int, float)):
        return (float(data["score"]), data)

    if isinstance(data, dict) and isinstance(data.get("data"), dict):
        inner = data["data"]
        if isinstance(inner.get("score"), (int, float)):
            return (float(inner["score"]), data)
        if isinstance(inner.get("items"), list) and inner["items"]:
            item0 = inner["items"][0]
            if isinstance(item0, dict) and isinstance(item0.get("score"), (int, float)):
                return (float(item0["score"]), data)

    if isinstance(data, dict) and isinstance(data.get("evidence"), dict):
        ev = data["evidence"]
        if isinstance(ev.get("score"), (int, float)):
            return (float(ev["score"]), data)

    return (None, data)
