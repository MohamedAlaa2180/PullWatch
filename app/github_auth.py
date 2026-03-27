import time
from dataclasses import dataclass

import httpx
import jwt

from app.config import Settings


@dataclass
class CachedToken:
    token: str
    expires_at: float


class InstallationTokenCache:
    def __init__(self) -> None:
        self._cache: dict[int, CachedToken] = {}

    def get(self, installation_id: int) -> CachedToken | None:
        return self._cache.get(installation_id)

    def set(self, installation_id: int, token: str, expires_at: float) -> None:
        self._cache[installation_id] = CachedToken(token=token, expires_at=expires_at)

    def invalidate(self, installation_id: int) -> None:
        self._cache.pop(installation_id, None)


def create_app_jwt(settings: Settings) -> str:
    now = int(time.time())
    payload = {
        "iat": now - 60,
        "exp": now + 9 * 60,
        "iss": str(settings.github_app_id),
    }
    return jwt.encode(
        payload,
        settings.resolved_private_key(),
        algorithm="RS256",
    )


async def get_installation_token(
    client: httpx.AsyncClient,
    settings: Settings,
    cache: InstallationTokenCache,
    installation_id: int,
) -> str:
    now = time.time()
    cached = cache.get(installation_id)
    if cached and cached.expires_at > now + 60:
        return cached.token

    app_jwt = create_app_jwt(settings)
    url = f"{settings.github_api_base}/app/installations/{installation_id}/access_tokens"
    resp = await client.post(
        url,
        headers={
            "Authorization": f"Bearer {app_jwt}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        timeout=30.0,
    )
    resp.raise_for_status()
    data = resp.json()
    token = data["token"]
    expires_at = data.get("expires_at")
    exp_ts = now + 55 * 60
    if expires_at:
        try:
            from datetime import datetime

            exp_ts = datetime.fromisoformat(expires_at.replace("Z", "+00:00")).timestamp()
        except (ValueError, TypeError):
            pass
    cache.set(installation_id, token, exp_ts)
    return token
