"""ORION-style print layout: mimics the PDF export of the ORION e-invoicing portal (grey supplier/buyer box on the
left, document title + dates on the right, line table with GTIN / supplier code / TARIC, totals box per VAT rate).

Rendered from the semantic (EN 16931) model like the default layout, so it works for every input format.
Fields the EN model has no place for (constant symbol, despatch date, billing place) keep their label empty,
exactly as ORION prints them when the source does not carry them.
"""
from __future__ import annotations

from decimal import Decimal

from ..semantic.model import Context, Semantic
from .printout import _all, _dec, _e, _line_extras, _v

L = {
    "en": {
        "380": "TAX DOCUMENT", "381": "TAX DOCUMENT", "383": "TAX DOCUMENT", "384": "TAX DOCUMENT",
        "386": "PROFORMA INVOICE", "388": "TAX DOCUMENT", "389": "SELF-BILLED INVOICE",
        "invno": "Invoice no.", "crno": "Corrective tax document - credit note no.", "dbno": "Corrective tax document - debit note no.",
        "supplier": "Supplier:", "buyer": "Buyer:", "reg": "Registr. No.:", "vat": "VAT ID:", "gln": "GLN:",
        "bank": "Bank account:", "payref": "Payment Ref. No.:", "const": "Constant symbol:", "iban": "IBAN:",
        "swift": "SWIFT:", "means": "Payment method:", "billing": "Billing place:",
        "delplace": "Delivery place:", "issue": "Date of issue:", "taxpoint": "Date of taxable supply:",
        "due": "Due date:", "deldate": "Delivery date:", "despatch": "Despatch date:", "order": "Order:",
        "delnote": "Delivery note:", "contract": "Contract:", "preceding": "Reference document:", "of": "of:",
        "item": "Item name", "gtin": "GTIN", "suppcode": "Supplier's code", "taric": "TARIC code",
        "amount": "Amount", "mu": "MU", "price": "Price without VAT / MU without discount / with discount",
        "disc": "Discount", "total": "Total price without VAT incl. discount", "rate": "VAT rate",
        "checksum": "Checksum:", "linetotal": "Line items in total:",
        "allowance": "Allowance", "charge": "Charge",
        "invoiced": "Total invoiced", "topay": "Total to pay", "base": "Tax base", "vatr": "VAT",
        "taxexcl": "Total price without VAT", "vattotal": "VAT total", "currency": "Currency",
        "prepaid": "Paid amount", "notes": "Notes", "rounding": "Rounding",
        "disclaimer": "Visualisation of an electronic invoice – not the original document.",
    },
    "cs": {
        "380": "DAŇOVÝ DOKLAD", "381": "DAŇOVÝ DOKLAD", "383": "DAŇOVÝ DOKLAD", "384": "DAŇOVÝ DOKLAD",
        "386": "ZÁLOHOVÁ FAKTURA", "388": "DAŇOVÝ DOKLAD", "389": "DAŇOVÝ DOKLAD",
        "invno": "Faktura č.", "crno": "Opravný daňový doklad - dobropis č.", "dbno": "Opravný daňový doklad - vrubopis č.",
        "supplier": "Dodavatel:", "buyer": "Odběratel:", "reg": "IČO:", "vat": "DIČ:", "gln": "GLN:",
        "bank": "Bankovní spojení:", "payref": "Variabilní symbol:", "const": "Konstantní symbol:", "iban": "IBAN:",
        "swift": "SWIFT:", "means": "Způsob úhrady:", "billing": "Fakturační místo:",
        "delplace": "Místo dodání:", "issue": "Datum vystavení:", "taxpoint": "DUZP:",
        "due": "Datum splatnosti:", "deldate": "Datum dodání:", "despatch": "Datum vyskladnění:", "order": "Objednávka:",
        "delnote": "Dodací list:", "contract": "Smlouva:", "preceding": "Referenční doklad:", "of": "ze dne:",
        "item": "Název položky", "gtin": "GTIN", "suppcode": "Kód Dodavatel", "taric": "Celní kód",
        "amount": "Množství", "mu": "MJ", "price": "Cena bez DPH/JM před slevou / po slevě",
        "disc": "Sleva", "total": "Cena bez DPH celk. po slevě", "rate": "Sazba DPH",
        "checksum": "Kontrolní součet:", "linetotal": "Řádkové položky celkem:",
        "allowance": "Sleva", "charge": "Přirážka",
        "invoiced": "Celkem fakturováno", "topay": "Celkem k úhradě", "base": "Základ daně", "vatr": "DPH",
        "taxexcl": "Cena celkem bez DPH", "vattotal": "DPH celkem", "currency": "Měna",
        "prepaid": "Zaplaceno", "notes": "Poznámky", "rounding": "Haléřové vyrovnání",
        "disclaimer": "Vizualizace elektronické faktury – nejde o originál dokladu.",
    },
}


def _n(s, places: int | None = 2, lang: str = "en") -> str:
    """ORION prints 25,314.90 (en); the Czech variant uses 25 314,90."""
    d = _dec(s)
    if d is None:
        return _e(s or "")
    txt = f"{d:,.{places}f}" if places is not None else f"{d:,f}"
    if lang != "en":
        txt = txt.replace(",", " ").replace(".", ",")
    return txt


def _d(s) -> str:
    s = (s or "").strip()
    if len(s) == 10 and s[4] == "-" and s[7] == "-":
        return f"{s[8:10]}.{s[5:7]}.{s[:4]}"
    if len(s) == 8 and s.isdigit():
        return f"{s[6:8]}.{s[4:6]}.{s[:4]}"
    return _e(s)


def _gln(*vals) -> str:
    return next((v for v in vals if v and v.isdigit() and len(v) == 13), "")


def _addr(ctx: Context, street, street2, city, zip_, country) -> str:
    rows = [_v(ctx, street), _v(ctx, street2) if street2 else None,
            " ".join(x for x in (_v(ctx, zip_), _v(ctx, city)) if x), _v(ctx, country)]
    return "<br>".join(_e(r) for r in rows if r)


def _kv(rows) -> str:
    return "".join(f'<tr><td class="k">{k}</td><td>{v}</td></tr>' for k, v in rows)


def render(sem: Semantic, lang: str = "en", source: str = "", footer: str = "") -> str:
    t = L.get(lang, L["en"])
    d = sem.document
    cur = _v(d, "BT-5") or ""
    kind = _v(d, "BT-3") or ("381" if sem.doc_kind == "CreditNote" else "380")
    title = t.get(kind, t["380"])
    credit = kind in ("381", "396", "532") or sem.doc_kind == "CreditNote"
    nolabel = "crno" if credit else "dbno" if kind == "383" else "invno"

    # supplier / buyer box
    code81 = _v(d, "BT-81")
    means = code81 or ""
    if code81 and lang == "cs":
        from .printout import MEANS
        means = f'{code81} - {_v(d, "BT-82") or MEANS.get(code81, "")}'.rstrip(" -")
    ibans = list(dict.fromkeys(_all(d, "BT-84") + [_v(c, "BT-84") for c in sem.groups.get("BG-17", []) if _v(c, "BT-84")]))
    iban = [x for x in ibans if x[:2].isalpha()]
    other_acc = [x for x in ibans if not x[:2].isalpha()]
    bics = _all(d, "BT-86") + [_v(c, "BT-86") for c in sem.groups.get("BG-17", []) if _v(c, "BT-86")]
    sup = (f'<div class="lbl">{t["supplier"]}</div><div class="pname">{_e(_v(d, "BT-27") or _v(d, "BT-28") or "")}</div>'
           f'<div class="addr">{_addr(d, "BT-35", "BT-36", "BT-37", "BT-38", "BT-40")}</div><table class="kv">'
           + _kv([(t["reg"], _e(_v(d, "BT-30") or "")), (t["vat"], _e(_v(d, "BT-31") or _v(d, "BT-32") or "")),
                  (t["gln"], _gln(_v(d, "BT-29"), _v(d, "BT-34"))),
                  (t["bank"], "<br>".join(_e(x) for x in other_acc)), (t["payref"], _e(_v(d, "BT-83") or "")),
                  (t["const"], ""), (t["iban"], "<br>".join(_e(x) for x in iban)),
                  (t["swift"], _e(bics[0] if bics else "")), (t["means"], _e(means))]) + "</table>"
           + (f'<div class="legal">{_e(_v(d, "BT-33"))}</div>' if _v(d, "BT-33") else ""))
    billing = ""  # ORION invoicee address; EN 16931 has no separate one -> label kept empty
    buy = (f'<div class="lbl">{t["buyer"]}</div><div class="pname">{_e(_v(d, "BT-44") or _v(d, "BT-45") or "")}</div>'
           f'<div class="addr">{_addr(d, "BT-50", "BT-51", "BT-52", "BT-53", "BT-55")}</div><table class="kv">'
           + _kv([(t["reg"], _e(_v(d, "BT-47") or "")), (t["vat"], _e(_v(d, "BT-48") or "")),
                  (t["gln"], _gln(_v(d, "BT-46"), _v(d, "BT-49")))])
           + f'</table><div class="lbl2">{t["billing"]}</div><div class="addr">{billing}</div>')

    # right column: title, delivery place, dates, references
    delplace = _gln(_v(d, "BT-71")) or _e(_v(d, "BT-71") or "")
    deladdr = "<br>".join(x for x in (_e(_v(d, "BT-70") or ""), _addr(d, "BT-75", "BT-76", "BT-77", "BT-78", "BT-80")) if x)
    dates = _kv([(t["issue"], _d(_v(d, "BT-2"))), (t["taxpoint"], _d(_v(d, "BT-7"))), (t["due"], _d(_v(d, "BT-9"))),
                 (t["deldate"], _d(_v(d, "BT-72"))), (t["despatch"], "")])
    prec = [(x, _v(d, "BT-26")) for x in _all(d, "BT-25")] + [(_v(c, "BT-25"), _v(c, "BT-26")) for c in sem.groups.get("BG-3", [])]
    preceding = ", ".join(_e(n) + (f' {t["of"]} {_d(dt)}' if dt else "") for n, dt in prec if n)
    refs = [(t["order"], _e(_v(d, "BT-13") or "")), (t["delnote"], _e(_v(d, "BT-16") or ""))]
    if _v(d, "BT-12"):
        refs.append((t["contract"], _e(_v(d, "BT-12"))))
    if preceding:
        refs.append((t["preceding"], preceding))
    refs_html = "".join(f"<div>{k} {v}</div>" for k, v in refs)
    right = (f'<div class="title">{_e(title)}</div><div class="docno">{t[nolabel]} {_e(_v(d, "BT-1") or "")}</div>'
             f'<hr><div class="dl"><table class="kv"><tr><td class="k">{t["delplace"]}</td><td>{delplace}</td></tr><tr><td colspan="2" class="addr">{deladdr}</td></tr></table>'
             f'<table class="kv dates">{dates}</table></div><div class="refs">{refs_html}</div>')

    # lines
    rows, checksum = [], Decimal(0)
    for i, ln in enumerate(sem.groups.get("BG-25", []), 1):
        net, price, gross = _dec(_v(ln, "BT-131")), _dec(_v(ln, "BT-146")), _dec(_v(ln, "BT-148"))
        checksum += net or 0
        extras = _line_extras(sem, ln)
        disc = sum((_dec(a) or 0) * (1 if ch else -1) for ch, a, _r, _p in extras) if extras else None
        rate = _v(ln, "BT-152")
        rows.append(
            f'<tr><td class="c">{_e(_v(ln, "BT-126") or i)}</td><td class="nm">{_e(_v(ln, "BT-153") or "")}</td>'
            f'<td>{_e(_v(ln, "BT-157") or "")}</td><td class="r">{_e(_v(ln, "BT-155") or "")}</td>'
            f'<td class="r">{_e(_v(ln, "BT-158") or "")}</td><td class="r">{_n(_v(ln, "BT-129"), 3, lang)}</td>'
            f'<td>{_e(_v(ln, "BT-130") or "")}</td><td class="r">{_n(gross if gross is not None else price, 2, lang)}</td>'
            f'<td class="r">{_n(price, 2, lang)}</td><td class="r">{_n(disc, 2, lang) if disc else ""}</td>'
            f'<td class="r">{_n(net, 2, lang)}</td><td class="r">{_n(rate, 2, lang) + " %" if rate else _e(_v(ln, "BT-151") or "")}</td></tr>')
    # document level allowances / charges as extra rows, ORION style
    for bg, key, amt, reason, code, rate in (("BG-20", "allowance", "BT-92", "BT-97", "BT-98", "BT-96"),
                                             ("BG-21", "charge", "BT-99", "BT-104", "BT-105", "BT-103")):
        for c in sem.groups.get(bg, []):
            sign = -1 if key == "allowance" else 1
            a = (_dec(_v(c, amt)) or 0) * sign
            rows.append(f'<tr class="ac"><td></td><td class="nm" colspan="9">{t[key]}: {_e(_v(c, reason) or _v(c, code) or "")}</td>'
                        f'<td class="r">{_n(a, 2, lang)}</td><td class="r">{_n(_v(c, rate), 2, lang) + " %" if _v(c, rate) else ""}</td></tr>')
    head = (f'<tr><th class="c">#</th><th>{t["item"]}</th><th>{t["gtin"]}</th><th class="r">{t["suppcode"]}</th>'
            f'<th class="r">{t["taric"]}</th><th class="r">{t["amount"]}</th><th>{t["mu"]}</th>'
            f'<th class="c" colspan="2">{t["price"]}</th><th>{t["disc"]}</th><th class="r">{t["total"]}</th>'
            f'<th class="r">{t["rate"]}</th></tr>')
    cols = "".join(f'<col style="width:{w}%">' for w in (3, 20, 11, 8, 7, 9, 4, 7, 7, 7, 10, 7))
    lines_html = (f'<table class="lines"><colgroup>{cols}</colgroup><thead>{head}</thead><tbody>{"".join(rows)}</tbody><tfoot>'
                  f'<tr class="chk"><td colspan="10" class="r">{t["checksum"]}</td><td class="r">{_n(checksum, 2, lang)}</td><td></td></tr>'
                  f'<tr class="lt"><td colspan="10" class="r">{t["linetotal"]}</td><td class="r">{_n(_v(d, "BT-106"), 2, lang)}</td><td></td></tr>'
                  f'</tfoot></table>')

    # totals box
    tb = [f'<tr class="h"><td>{t["invoiced"]}</td><td class="r">{_n(_v(d, "BT-112"), 2, lang)}</td>'
          f'<td>{t["topay"]}</td><td class="r">{_n(_v(d, "BT-115"), 2, lang)}</td></tr>']
    for c in sem.groups.get("BG-23", []):
        r = _v(c, "BT-119")
        rl = f'{_n(r, 2, lang)} %' if r else _e(_v(c, "BT-118") or "")
        tb.append(f'<tr><td>{t["base"]} {rl}</td><td class="r">{_n(_v(c, "BT-116"), 2, lang)}</td>'
                  f'<td>{t["vatr"]} {rl}</td><td class="r">{_n(_v(c, "BT-117"), 2, lang)}</td></tr>')
    tb.append(f'<tr><td>{t["taxexcl"]}</td><td class="r">{_n(_v(d, "BT-109"), 2, lang)}</td>'
              f'<td>{t["vattotal"]}</td><td class="r">{_n(_v(d, "BT-110"), 2, lang)}</td></tr>')
    if _dec(_v(d, "BT-113")):
        tb.append(f'<tr><td>{t["prepaid"]}</td><td class="r">{_n(_v(d, "BT-113"), 2, lang)}</td><td></td><td></td></tr>')
    rnd = _v(d, "BT-114")
    rnd_cells = (f'<td class="nb">{t["rounding"]}</td><td class="r nb">{_n(rnd or 0, 2, lang)}</td>'
                 if lang == "cs" or _dec(rnd) else "<td></td><td></td>")
    tb.append(f'<tr class="h"><td>{t["currency"]}</td><td class="r">{_e(cur)}</td>{rnd_cells}</tr>')
    totals = f'<table class="tot">{"".join(tb)}</table>'

    notes = _all(d, "BT-22")
    notes_html = (f'<div class="notes"><b>{t["notes"]}</b>' + "".join(f"<div>{_e(n)}</div>" for n in notes) + "</div>") if notes else ""
    src = f"{_e(source)} · " if source else ""
    return f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8">
<title>{_e(title)} {_e(_v(d, "BT-1") or "")}</title><style>{CSS}</style></head><body>
<div class="top"><div class="box"><div class="col">{sup}</div><div class="col">{buy}</div></div><div class="right">{right}</div></div>
{lines_html}
<div class="totwrap">{totals}</div>
{notes_html}
<div class="foot">{t["disclaimer"]} {src}{_e(footer)}</div>
</body></html>"""


CSS = """
@page{size:A4;margin:10mm 8mm 12mm}
*{box-sizing:border-box}
body{font-family:Arial,Helvetica,sans-serif;font-size:7.6pt;color:#222;margin:0;background:#fff}
@media screen{body{max-width:210mm;margin:12px auto;padding:10mm 8mm;box-shadow:0 0 6px #0003}}
table{border-collapse:collapse}
.top{display:flex;gap:4mm;align-items:flex-start;margin-bottom:8mm}
.box{display:flex;width:55%;background:#eee;border:1px solid #ccc;padding:2.5mm 2mm}
.col{flex:1;min-width:0;padding-right:2mm}
.lbl{margin-bottom:2.5mm}.lbl2{margin-top:1.5mm}
.pname{font-weight:700;font-style:italic;font-size:9.5pt;margin-bottom:1mm}
.addr{font-style:italic;margin-bottom:1.5mm;min-height:3mm}
.kv td{padding:.6mm 1mm .6mm 0;vertical-align:top}.kv td.k{white-space:nowrap;padding-right:4mm}
.box .kv td.k{width:24mm}
.right{flex:1;padding-left:3mm}
.title{font-size:13pt;margin-top:3mm}
.docno{font-weight:700;font-size:8.5pt;margin-top:.5mm}
hr{border:0;border-top:1px solid #ccc;margin:4mm 0 3mm}
.dl{display:flex;gap:6mm;justify-content:space-between}
.dl .kv td.k{padding-right:5mm}
.dates td.k{width:23mm;white-space:normal!important}
.refs{margin-top:10mm}.refs div{margin-top:1.5mm}
.lines{width:100%;table-layout:fixed}
.lines td{overflow-wrap:anywhere}
.lines th{background:#f2f2f2;font-weight:700;padding:2mm 1mm;vertical-align:middle;text-align:left;border-bottom:1px solid #ccc}
.lines td{padding:1.6mm 1mm;border-bottom:1px solid #ccc;vertical-align:middle}
.lines tbody tr{page-break-inside:avoid}
.lines tfoot td{border-bottom:1px solid #ccc;padding:2mm 1mm}
.lines tfoot tr.lt td{border:0}
.r{text-align:right}.lines td.r{white-space:nowrap;overflow-wrap:normal}.c{text-align:center}
.totwrap{display:flex;justify-content:flex-end;margin-top:12mm;page-break-inside:avoid}
.tot{border:1px solid #ccc;min-width:85mm}
.tot td{padding:1.5mm 2mm;border-bottom:1px solid #ddd}
.tot tr.h td{background:#f2f2f2;font-weight:700}
.tot tr.h td.nb{background:#fff;font-weight:400}
.legal{color:#999;margin-top:1.5mm}
.notes{margin-top:8mm}.notes div{margin-top:1mm}
.foot{margin-top:10mm;border-top:1px solid #ddd;padding-top:1.5mm;font-size:6.5pt;color:#888}
"""
