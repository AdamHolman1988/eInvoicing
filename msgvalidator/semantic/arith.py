"""Strict arithmetic checks that the official rules tolerate.

BR-CO-17 (EN 16931 Schematron 1.3.x) accepts a VAT category tax amount within ±1 currency unit of
taxable amount × rate, so a VAT amount off by a cent (wrong rounding) passes Peppol validation unnoticed –
yet the tax on the document is wrong. Here the amount must equal the rounded product exactly."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")


def _num(ctx, bt) -> tuple[Decimal | None, object]:
    vals = ctx.values.get(bt)
    if not vals:
        return None, None
    try:
        return Decimal(vals[0].value.replace(",", ".")), vals[0]
    except InvalidOperation:
        return None, vals[0]


def _bases_from_lines(sem) -> dict | None:
    """(category, rate) -> sum of line net amounts + document charges − allowances (BR-S-08, BR-Z-08 …);
    None when a line lacks the amount or the rate (nothing reliable to compare)."""
    out: dict = {}
    for bg, amount, cat, rate, sign in (("BG-25", "BT-131", "BT-151", "BT-152", 1), ("BG-21", "BT-99", "BT-102", "BT-103", 1),
                                        ("BG-20", "BT-92", "BT-95", "BT-96", -1)):
        for ctx in sem.groups.get(bg, []):
            a, _ = _num(ctx, amount)
            r, _ = _num(ctx, rate)
            c = (ctx.values.get(cat) or [None])[0]
            if a is None or (r is None and bg == "BG-25"):
                return None
            key = ((c.value if c else ""), r if r is not None else Decimal(0))
            out[key] = out.get(key, Decimal(0)) + sign * a
    return out if sem.groups.get("BG-25") else None


def check(sem, finding) -> list:
    """finding = Finding constructor (avoids an import cycle)."""
    out = []
    diff_sum = Decimal(0)
    sums = _bases_from_lines(sem)
    for ctx in sem.groups.get("BG-23", []):
        base, bv = _num(ctx, "BT-116")
        tax, tv = _num(ctx, "BT-117")
        rate, _ = _num(ctx, "BT-119")
        if base is None or tax is None or rate is None or tv.how != "explicit":
            continue  # derived tax is computed exactly; nothing to compare
        cat = (ctx.values.get("BT-118") or [None])[0]
        lines = sums.get(((cat.value if cat else ""), rate)) if sums else None
        if lines is not None and abs(lines - base) >= CENT:
            from_lines = (lines * rate / 100).quantize(CENT, rounding=ROUND_HALF_UP)
            fits = "odpovídá" if from_lines == tax else "neodpovídá"
            out.append(finding(
                "warning", "ARITH-VAT-BASE",
                f"BT-116 základ DPH za sazbu {rate.normalize():f} % ({cat.value if cat else '?'}): {base} ≠ součet řádků "
                f"a příplatků/srážek {lines} (rozdíl {base - lines:+}). DPH {tax} {fits} součtu řádků × sazba ({from_lines}).",
                bt="BT-116", contexts=[ctx.label], line=bv.line if bv else None, segment=bv.segment if bv else None,
                hint="Oficiální pravidlo BR-S-08 (resp. BR-Z-08, BR-E-08 …) vyžaduje, aby základ v rozpisu DPH byl "
                     "součtem čistých částek řádků + příplatků − srážek dané kategorie a sazby. Chyba je v základu, "
                     "ne nutně v částce DPH."))
            continue  # the VAT amount cannot be judged against a wrong base
        exact = base * rate / 100
        expected = exact.quantize(CENT, rounding=ROUND_HALF_UP)
        diff = tax - expected
        if diff == 0:
            continue
        diff_sum += diff
        out.append(finding(
            "warning", "ARITH-VAT",
            f"BT-117 DPH za sazbu {rate.normalize():f} %: {tax} ≠ základ {base} × {rate.normalize():f} % = {exact:f} "
            f"→ správně {expected} (rozdíl {diff:+}).",
            bt="BT-117", contexts=[ctx.label], line=tv.line, segment=tv.segment,
            hint="Oficiální pravidlo BR-CO-17 toleruje odchylku ±1 jednotky měny, takže Peppol validace projde – "
                 "částka DPH na dokladu je ale chybně zaokrouhlená. Ověřte výpočet DPH u vystavitele."))
    if diff_sum and out:
        tt, tv = _num(sem.document, "BT-110")
        tot, gv = _num(sem.document, "BT-112")
        parts = []
        if tt is not None:
            parts.append(f"DPH celkem (BT-110) {tt} → {tt - diff_sum}")
        if tot is not None:
            parts.append(f"celkem s DPH (BT-112) {tot} → {tot - diff_sum}")
        if parts:
            v = tv or gv
            out.append(finding("warning", "ARITH-VAT-TOTAL",
                               "Chybné zaokrouhlení DPH se promítá do součtů: " + ", ".join(parts) + ".",
                               bt="BT-110" if tv else "BT-112", contexts=["doklad"],
                               line=v.line, segment=v.segment))
    return out
