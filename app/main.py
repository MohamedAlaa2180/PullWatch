from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, Response

from app.branch_check import format_branch_section, validate_branch_name
from app.config import Settings
from app.github_api import create_issue_comment, fetch_pull_request
from app.github_auth import InstallationTokenCache, get_installation_token
from app.spellcheck import SpellChecker, format_comment_body
from app.text_normalize import normalize_for_spellcheck

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.basicConfig(level=logging.INFO)
    settings = Settings()
    if settings.skip_webhook_verify:
        logger.warning("SKIP_WEBHOOK_VERIFY is enabled; never use in production")
    app.state.settings = settings
    app.state.cache = InstallationTokenCache()
    app.state.http = httpx.AsyncClient()
    app.state.spell = SpellChecker(settings)
    yield
    await app.state.http.aclose()


app = FastAPI(title="PR Typo Bot", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


def _verify_webhook_signature(secret: str, body: bytes, signature_header: str | None) -> bool:
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature_header[7:], digest)


@app.post("/webhook")
async def webhook(request: Request) -> Response:
    settings: Settings = request.app.state.settings
    body = await request.body()
    sig = request.headers.get("X-Hub-Signature-256")
    if not settings.skip_webhook_verify and not _verify_webhook_signature(
        settings.webhook_secret, body, sig
    ):
        return Response(status_code=401)

    event = request.headers.get("X-GitHub-Event", "")
    if event != "pull_request":
        return Response(status_code=200)

    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return Response(status_code=400)

    action = payload.get("action")
    if action not in settings.allowed_actions:
        return Response(status_code=200)

    installation = payload.get("installation")
    if not installation:
        return Response(status_code=200)

    pr_wrap = payload.get("pull_request")
    repo = payload.get("repository")
    if not pr_wrap or not repo:
        return Response(status_code=200)

    owner = repo["owner"]["login"]
    repo_name = repo["name"]
    number = int(pr_wrap["number"])
    installation_id = int(installation["id"])

    client: httpx.AsyncClient = request.app.state.http
    cache: InstallationTokenCache = request.app.state.cache
    spell: SpellChecker = request.app.state.spell

    try:
        token = await get_installation_token(client, settings, cache, installation_id)
        pr = await fetch_pull_request(client, settings.github_api_base, token, owner, repo_name, number)
        head = pr.get("head") or {}
        head_ref = head.get("ref") or ""
        branch_msgs: list[str] = []
        if settings.branch_check_enabled:
            prefixes = settings.branch_prefixes_set or None
            branch_msgs = validate_branch_name(head_ref, prefixes)

        title = pr.get("title") or ""
        body_text = pr.get("body") or ""
        combined = normalize_for_spellcheck(f"{title}\n\n{body_text}")
        issues = await asyncio.to_thread(spell.check_text, combined)
        if settings.comment_skip_if_clean and not branch_msgs and not issues:
            return Response(status_code=200)
        sections: list[str] = []
        if branch_msgs:
            sections.append(format_branch_section(branch_msgs).rstrip())
        sections.append(format_comment_body(issues).rstrip())
        comment = "\n\n".join(sections) + "\n"
        await create_issue_comment(
            client,
            settings.github_api_base,
            token,
            owner,
            repo_name,
            number,
            comment,
        )
    except httpx.HTTPStatusError as e:
        logger.exception("GitHub API error: %s", e.response.text)
        return Response(status_code=500)
    except Exception:
        logger.exception("Webhook handler failed")
        return Response(status_code=500)

    return Response(status_code=200)
