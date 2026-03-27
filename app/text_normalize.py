import re


_FENCED = re.compile(r"```[\s\S]*?```", re.MULTILINE)
_INLINE_CODE = re.compile(r"`[^`]+`")
_URL = re.compile(r"https?://[^\s)>\]]+")
_MENTION = re.compile(r"@[\w/-]+")
_ISSUE_REF = re.compile(r"(?<!\w)#\d+\b")
_MULTI_SPACE = re.compile(r"\s+")


def normalize_for_spellcheck(text: str) -> str:
    if not text:
        return ""
    t = _FENCED.sub(" ", text)
    t = _INLINE_CODE.sub(" ", t)
    t = _URL.sub(" ", t)
    t = _MENTION.sub(" ", t)
    t = _ISSUE_REF.sub(" ", t)
    t = _MULTI_SPACE.sub(" ", t).strip()
    return t
