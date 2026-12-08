"""Name normalisation. Mirrors src/domain/normalize.ts exactly."""

from __future__ import annotations

import re
import unicodedata

_PERCENT = re.compile(r"[0-9]+(?:[.,][0-9]+)?\s*%")


def _is_alnum(ch: str) -> bool:
    return unicodedata.category(ch)[0] in ("L", "N")


def normalize(s: str) -> str:
    """NFKD, strip combining marks, lowercase, collapse every run of non-alphanumerics to one space, trim.

    "  PALM OIL ", "Palm-Oil" and "palm oil" all become "palm oil".
    """
    decomposed = unicodedata.normalize("NFKD", s)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch)[0] != "M").lower()
    out: list[str] = []
    gap = False
    for ch in stripped:
        if _is_alnum(ch):
            if gap and out:
                out.append(" ")
            out.append(ch)
            gap = False
        else:
            gap = True
    return "".join(out)


def normalize_label_text(s: str) -> str:
    """Normalise label text, dropping percentages such as "68%" or "(2.5 %)"."""
    return normalize(_PERCENT.sub(" ", s))
