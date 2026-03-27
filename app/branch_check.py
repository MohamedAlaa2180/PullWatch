from __future__ import annotations

import re

_WHITESPACE = re.compile(r"\s")


def validate_branch_name(
    ref: str,
    allowed_prefixes: frozenset[str] | None,
) -> list[str]:
    msgs: list[str] = []
    if not ref.strip():
        msgs.append("Branch name is empty.")
        return msgs
    if _WHITESPACE.search(ref):
        msgs.append("Branch name must not contain whitespace.")
    if "_" in ref:
        msgs.append("Branch name must not contain underscores (`_`); use hyphens instead.")
    if allowed_prefixes:
        segment = ref.split("/")[0]
        if segment not in allowed_prefixes:
            allowed = ", ".join(sorted(allowed_prefixes))
            msgs.append(f"Branch must use an allowed prefix: {allowed}. First segment: `{segment}`.")
    return msgs


def format_branch_section(messages: list[str]) -> str:
    lines = ["## Branch name", ""]
    for m in messages:
        lines.append(f"- {m}")
    return "\n".join(lines) + "\n"
