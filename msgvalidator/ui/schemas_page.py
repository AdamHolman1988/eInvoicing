"""Tab "Schémata": document-type flow diagrams per country (data/schemas/<cc>.yaml), drawn in HTML/CSS.

Each country file lists sections of flows (BT-3 code, name, direction supplier→customer or back, UBL root,
badges, meta). Country sub-tabs switch via ?c=<code>. Texts come in Czech with optional *_en keys.
"""
from __future__ import annotations

import html
import re

import yaml

from ..resources import data_path

ORDER = ("sk", "de")  # sub-tab order; other files are appended alphabetically

LEGEND = {"cs": (("out-inv", "Faktura dodavatel → odběratel"), ("out-cor", "Oprava / dobropis"),
                 ("in-inv", "Samofakturace odběratel → dodavatel"), ("in-cor", "Oprava samofakturace"),
                 ("formal", "Nedaňová oprava")),
          "en": (("out-inv", "Invoice supplier → customer"), ("out-cor", "Correction / credit note"),
                 ("in-inv", "Self-billing customer → supplier"), ("in-cor", "Self-billing correction"),
                 ("formal", "Non-tax correction"))}

UI = {"cs": {"note": "Poznámka", "sources": "Zdroje", "req": "Povinný", "none": "Žádná schémata."},
      "en": {"note": "Note", "sources": "Sources", "req": "Required", "none": "No diagrams."}}


def countries() -> list[dict]:
    files = {p.stem: p for p in data_path("schemas").glob("*.yaml")}
    keys = [k for k in ORDER if k in files] + sorted(k for k in files if k not in ORDER)
    return [yaml.safe_load(files[k].read_text(encoding="utf-8")) for k in keys]


def _t(d: dict, key: str, lang: str):
    return d.get(f"{key}_en", d.get(key)) if lang == "en" else d.get(key)


def _md(s: str) -> str:
    """Escape, then allow **bold** only."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(s or ""))


def _badge(b, lang: str) -> str:
    if isinstance(b, str):  # plain "BT-25" = required reference
        return f'<span class="sc-chip req">{UI[lang]["req"]} {html.escape(b)}</span>'
    return f'<span class="sc-chip {html.escape(b.get("kind", "warn"))}">{html.escape(_t(b, "text", lang))}</span>'


def _flow(f: dict, lang: str) -> str:
    left = f.get("dir") == "left"
    role = "formal" if f.get("kind") == "formal" else (
        ("in" if left else "out") + ("-cor" if f.get("kind") == "correction" else "-inv"))
    chips = "".join(_badge(b, lang) for b in f.get("badges") or [])
    if f.get("ubl"):
        chips += f'<span class="sc-chip ubl">UBL: {html.escape(f["ubl"])}</span>'
    codes = str(f["code"])
    meta = [f"BT-3: {codes}"] + ([f"UBL: {f['ubl']}"] if f.get("ubl") else []) + list(_t(f, "meta", lang) or [])
    for b in f.get("badges") or []:
        if isinstance(b, str):
            meta.append(f'{UI[lang]["req"]} {b}')
    cls = "sc-arrow" + (" left" if left else "") + (" dashed" if f.get("dashed") else "")
    return (f'<div class="sc-flow" style="--c:var(--{role})">'
            f'<div class="sc-top"><span class="sc-code">{html.escape(codes)}</span>'
            f'<span class="sc-name">{html.escape(_t(f, "name", lang))}</span><span class="sc-chips">{chips}</span></div>'
            f'<div class="sc-desc">{_md(_t(f, "desc", lang))}</div>'
            f'<div class="{cls}"><u class="s"></u><i></i><u class="e"></u></div>'
            f'<div class="sc-meta">{html.escape(" • ".join(meta))}</div></div>')


def _diagram(c: dict, lang: str) -> str:
    p = c.get("parties") or {}
    party = lambda x: (f'<div class="sc-party"><b>{html.escape(_t(x, "title", lang))}</b>'
                       f'<small>{html.escape(_t(x, "sub", lang) or "")}</small></div>')
    leg = "".join(f'<span><i style="background:var(--{k})"></i>{html.escape(t)}</span>' for k, t in LEGEND[lang])
    out = [f'<div class="sc-parties">{party(p.get("left", {}))}{party(p.get("right", {}))}</div>']
    for s in c.get("sections") or []:
        out.append(f'<div class="sc-sec {html.escape(s.get("style", ""))}"><span>{html.escape(_t(s, "title", lang))}</span></div>')
        out.extend(_flow(f, lang) for f in s.get("flows") or [])
    return f'<div class="sc-legend">{leg}</div><div class="sc-dia">{"".join(out)}</div>'


def body(lang: str, code: str | None) -> str:
    lang = "en" if lang == "en" else "cs"
    cs = countries()
    if not cs:
        return f"<p>{UI[lang]['none']}</p>"
    cur = next((c for c in cs if c.get("code") == (code or "").lower()), cs[0])
    tabs = "".join(f'<a href="/schemas?c={html.escape(c["code"])}" class="{"on" if c is cur else ""}">'
                   f'<span class="cc">{html.escape(c["code"].upper())}</span>{html.escape(_t(c, "label", lang))}</a>'
                   for c in cs)
    notes = "".join(f'<div class="sc-note">{_md(_t(n, "text", lang))}</div>' for n in cur.get("notes") or [])
    srcs = "".join(f"<li>{html.escape(s)}</li>" for s in cur.get("sources") or [])
    return (f'<nav class="sc-tabs">{tabs}</nav>'
            f'<h1>{html.escape(_t(cur, "title", lang))}</h1><p class="lead">{html.escape(_t(cur, "lead", lang) or "")}</p>'
            f'{_diagram(cur, lang)}{notes}'
            + (f'<h2>{UI[lang]["sources"]}</h2><ul class="sc-src">{srcs}</ul>' if srcs else ""))


CSS = """
/* Four colours: direction (supplier→customer blue, reverse teal) × kind (invoice / correction).
   Light mode: invoice dark, correction light; dark mode the other way round. */
:root{--out-inv:#1d4ed8;--out-cor:#7ea6f2;--in-inv:#0f766e;--in-cor:#6bbab0;--formal:#8a8f9c;--party:#2857af;--party-sub:#d3def5;--party-line:var(--out-inv)}
@media (prefers-color-scheme: dark){:root:not([data-theme=light]){--out-inv:#93b4ff;--out-cor:#3d64cf;--in-inv:#7dd3c4;--in-cor:#2a8a7e;--formal:#6b7080;--party:#22407f;--party-sub:#b9c8ea;--party-line:transparent}}
:root[data-theme=dark]{--out-inv:#93b4ff;--out-cor:#3d64cf;--in-inv:#7dd3c4;--in-cor:#2a8a7e;--formal:#6b7080;--party:#22407f;--party-sub:#b9c8ea;--party-line:transparent}
.doc.wide{max-width:1080px}
.sc-tabs{display:flex;gap:0;border-bottom:1px solid var(--line);margin:0 0 22px}
.sc-tabs a{padding:8px 16px;text-decoration:none;color:var(--muted);font-weight:600;font-size:14px;border-bottom:3px solid transparent;margin-bottom:-1px;display:flex;gap:8px;align-items:center}
.sc-tabs a:hover{color:var(--fg)}.sc-tabs a.on{color:var(--fg);border-bottom-color:var(--accent)}
.sc-tabs .cc{font:600 11px Consolas,monospace;background:var(--soft);padding:2px 5px;color:var(--fg)}
.sc-dia{position:relative;background:var(--surface);border:1px solid var(--line);padding:20px 24px 28px;margin:18px 0}
.sc-dia::before,.sc-dia::after{content:"";position:absolute;top:40px;bottom:16px;border-left:2px dashed color-mix(in srgb,var(--muted) 45%,transparent)}
.sc-dia::before{left:calc(24px + (100% - 48px) * .15)}.sc-dia::after{right:calc(24px + (100% - 48px) * .15)}
.sc-parties{display:flex;justify-content:space-between;margin-bottom:22px}
.sc-party{width:30%;background:var(--party);color:#fff;border-bottom:3px solid var(--party-line);text-align:center;padding:14px 10px;position:relative;z-index:1}
.sc-party b{display:block;font-size:15px;letter-spacing:.02em}
.sc-party small{display:block;font:12px Consolas,monospace;color:var(--party-sub);margin-top:4px}
.sc-sec{position:relative;z-index:1;text-align:center;margin:10px 0 6px}
.sc-sec span{display:inline-block;background:var(--soft);border:1px solid var(--line);padding:7px 22px;font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:var(--accent)}
.sc-sec.formal{margin-top:26px}.sc-sec.formal span{color:var(--fg)}
.sc-sec.formal::before{content:"";position:absolute;left:-24px;right:-24px;top:50%;border-top:2px dashed var(--line);z-index:-1}
.sc-flow{position:relative;z-index:1;padding:16px 0 6px}
.sc-top,.sc-desc,.sc-meta{margin-left:calc(15% + 20px);margin-right:calc(15% - 10px)}
.sc-top{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.sc-code{font:700 14px Consolas,monospace;color:var(--fg);background:color-mix(in srgb,var(--c) 16%,transparent);border:1px solid var(--c);padding:3px 10px}
.sc-name{font-weight:700;font-size:17px;flex:1;min-width:180px}
.sc-chips{display:flex;gap:6px;flex-wrap:wrap}
.sc-chip{font:600 11.5px Consolas,monospace;padding:3px 9px;border:1px solid var(--line);background:var(--soft);color:var(--fg);white-space:nowrap}
.sc-chip.req{border-color:var(--c);background:color-mix(in srgb,var(--c) 12%,transparent)}
.sc-chip.info{color:var(--muted)}
.sc-desc{color:var(--muted);font-size:14px;margin-top:6px;line-height:1.45}
.sc-meta{font:12px Consolas,monospace;color:var(--muted);margin-top:4px}
.sc-arrow{position:relative;height:16px;margin:8px calc(15% - 8px)}
.sc-arrow::before{content:"";position:absolute;left:14px;right:14px;top:6.5px;border-top:3px solid var(--c)}
.sc-arrow.dashed::before{border-top-style:dashed}
.sc-arrow i{position:absolute;right:18px;top:1px;border-left:16px solid var(--c);border-top:7px solid transparent;border-bottom:7px solid transparent}
.sc-arrow.left i{right:auto;left:18px;border-left:0;border-right:16px solid var(--c)}
.sc-arrow u{position:absolute;top:0;width:16px;height:16px;box-sizing:border-box;border-radius:50%;border:3px solid var(--c);background:var(--surface)}
.sc-arrow u.s{left:0;background:var(--c)}.sc-arrow u.e{right:0}
.sc-arrow.left u.s{left:auto;right:0}.sc-arrow.left u.e{right:auto;left:0}
.sc-legend{display:flex;flex-wrap:wrap;gap:6px 20px;font-size:12.5px;color:var(--muted);margin:0 0 16px}
.sc-legend span{display:flex;align-items:center;gap:7px}.sc-legend i{width:22px;height:4px;display:inline-block}
.sc-note{background:var(--soft);border:1px solid var(--line);padding:12px 16px;margin:10px 0;font-size:14px}
.sc-src{font-size:13px;color:var(--muted)}
@media (max-width:720px){.sc-top,.sc-desc,.sc-meta{margin-left:0;margin-right:0}.sc-dia::before,.sc-dia::after{display:none}}
"""
