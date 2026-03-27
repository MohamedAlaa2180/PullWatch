from __future__ import annotations

import re
from dataclasses import dataclass

import hunspell

from app.config import Settings

_WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")


@dataclass(frozen=True)
class SpellIssue:
    word: str
    suggestions: list[str]
    context: str


class SpellChecker:
    def __init__(self, settings: Settings) -> None:
        self._hs = hunspell.HunSpell(settings.hunspell_dic_path, settings.hunspell_aff_path)

    def check_text(self, text: str) -> list[SpellIssue]:
        if not text:
            return []
        seen: set[str] = set()
        issues: list[SpellIssue] = []
        for m in _WORD.finditer(text):
            word = m.group(0)
            if len(word) < 2:
                continue
            key = word.lower()
            if key in seen:
                continue
            if self._hs.spell(word):
                continue
            seen.add(key)
            raw = self._hs.suggest(word)[:5]
            sug = [s.decode("utf-8") if isinstance(s, bytes) else str(s) for s in raw]
            ctx = _context_snippet(text, m.start(), m.end())
            issues.append(SpellIssue(word=word, suggestions=list(sug), context=ctx))
        return issues


def _context_snippet(text: str, start: int, end: int, radius: int = 40) -> str:
    lo = max(0, start - radius)
    hi = min(len(text), end + radius)
    left = "..." if lo > 0 else ""
    right = "..." if hi < len(text) else ""
    return f"{left}{text[lo:hi].strip()}{right}"


def format_comment_body(issues: list[SpellIssue]) -> str:
    if not issues:
        return "## Typo check (Hunspell)\n\nNo issues detected.\n"
    lines = [
        "## Typo check (Hunspell)",
        "",
        "Possible issues:",
        "",
    ]
    for issue in issues:
        sug = ", ".join(issue.suggestions) if issue.suggestions else "(no suggestions)"
        lines.append(f"- **{issue.word}** - suggestions: {sug}")
        lines.append(f'  - Context: "{issue.context}"')
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
