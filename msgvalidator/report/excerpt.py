"""Show what was actually sent: the value and a few source lines around every finding.

Rule findings over XML already carry the located element (xmlval/kosit.located); everything else
(EDIFACT, fixed width, ORION, IDoc, gaps, value checks, virtual UBL / CII mapped back to the source)
gets the source lines around its line number."""
from __future__ import annotations

AROUND = 1  # lines before / after the reported line
MAX_LINE = 400  # longer lines (one-line EDIFACT, minified XML) are not shown


def _text(data: bytes) -> list[str]:
    for enc in ("utf-8-sig", "cp1250", "latin-1"):
        try:
            return data.decode(enc).splitlines()
        except UnicodeDecodeError:
            continue
    return []


def _fill(target: dict, lines: list[str]) -> None:
    n = target.get("line")
    if target.get("excerpt") or not n or n > len(lines) or len(lines[n - 1]) > MAX_LINE:
        return
    start = max(1, n - AROUND)
    chunk = [ln.rstrip()[:MAX_LINE] for ln in lines[start - 1:n + AROUND]]
    target["excerpt"], target["excerpt_line"] = "\n".join(chunk), start


def attach(findings, data: bytes) -> None:
    lines = _text(data)
    if not lines:
        return
    for f in findings:
        d = {"line": f.line, "excerpt": f.excerpt}
        _fill(d, lines)
        if d.get("excerpt_line"):
            f.excerpt, f.excerpt_line = d["excerpt"], d["excerpt_line"]
        for p in f.locations:
            _fill(p, lines)
