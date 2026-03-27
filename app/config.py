import base64
import binascii
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _parse_key_material(raw: str) -> str:
    raw = raw.strip().strip('"').strip("'")
    if raw.startswith("\ufeff"):
        raw = raw[1:]
    normalized = raw.replace("\\n", "\n").strip()
    if "-----BEGIN" in normalized:
        pem = normalized[normalized.index("-----BEGIN") :]
        if "-----END" not in pem:
            raise ValueError(
                "GITHUB_APP_PRIVATE_KEY: PEM is incomplete (include -----END ... line from GitHub)."
            )
        return pem
    pad = (-len(raw)) % 4
    padded = raw + "=" * pad
    try:
        decoded = base64.b64decode(padded, validate=True)
    except (binascii.Error, ValueError) as e:
        raise ValueError(
            "GITHUB_APP_PRIVATE_KEY: use a PEM starting with -----BEGIN (with \\n for newlines in .env), "
            "or base64-encode the entire .pem file. See README."
        ) from e
    text = decoded.decode("utf-8")
    if "-----BEGIN" not in text:
        raise ValueError(
            "GITHUB_APP_PRIVATE_KEY: base64 did not decode to a PEM. Encode the full .pem from GitHub."
        )
    return text


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    github_app_id: str
    github_app_private_key: str = ""
    github_app_private_key_file: str | None = None
    webhook_secret: str
    github_api_base: str = "https://api.github.com"
    allowed_actions: frozenset[str] = frozenset({"opened", "edited"})
    hunspell_dic_path: str = "/usr/share/hunspell/en_US.dic"
    hunspell_aff_path: str = "/usr/share/hunspell/en_US.aff"
    comment_skip_if_clean: bool = True
    skip_webhook_verify: bool = False
    branch_check_enabled: bool = True
    branch_allowed_prefixes: str = (
        "feature,feature-set,release,staging,develop,bugfix,chore,refactor,hotfix"
    )

    @property
    def branch_prefixes_set(self) -> frozenset[str]:
        raw = self.branch_allowed_prefixes.strip()
        if not raw:
            return frozenset()
        return frozenset(p.strip() for p in raw.split(",") if p.strip())

    @model_validator(mode="after")
    def require_key_source(self):
        has_file = bool(self.github_app_private_key_file and str(self.github_app_private_key_file).strip())
        has_inline = bool(self.github_app_private_key and self.github_app_private_key.strip())
        if not has_file and not has_inline:
            raise ValueError("Set GITHUB_APP_PRIVATE_KEY or GITHUB_APP_PRIVATE_KEY_FILE")
        return self

    def resolved_private_key(self) -> str:
        if self.github_app_private_key_file and str(self.github_app_private_key_file).strip():
            path = Path(self.github_app_private_key_file.strip())
            try:
                raw = path.read_text(encoding="utf-8")
            except OSError as e:
                raise ValueError(f"GITHUB_APP_PRIVATE_KEY_FILE: cannot read {path}: {e}") from e
            return _parse_key_material(raw)
        return _parse_key_material(self.github_app_private_key)
