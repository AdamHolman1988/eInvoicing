"""Import the EDISONE INHOUSE INVOIC D96A specification (xls) into a layout JSON.

    python tools/import_edisone.py "<...>/GRiT - Specifikace zprávy INVOICE EDISONE INHOUSE.xls"

The spreadsheet has one sheet per extension; the last one ("PDP + RECYKLAČNÍ PŘÍSPĚVKY", 1.4.2015) is a superset
of the older ones and is the one taken over. The specification has no variable names – NAMES below assigns them.
Known errors of the spreadsheet are corrected in FIXES (wrong positions).
Requires xlrd (dev only, the .xls is BIFF8).
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "msgvalidator" / "data" / "flat"
LAYOUT_ID = "edisone_inhouse_invoic_d96a"

NAMES = {
    "HDR": ["TAG", "CIS_DOKL", "DRUH_DOKL", "FN_ZPR", "DAT_VYST", "DAT_UZP", "DAT_VYSKL", "DAT_DOD", "FKT_OD_DAT",
            "FKT_DO_DAT", "DAT_SPLAT", "ZPUS_UHR", "CIS_SML", "CIS_OBJ_ZAK", "DAT_OBJ_ZAK", "CIS_OBJ_DODAV",
            "DAT_OBJ_DODAV", "CIS_DOD_LIST", "DAT_DOD_LIST", "VYZN_REF_CIS_FKT", "REF_CIS_FKT", "DAT_REF_CIS_FKT",
            "DEALER_KAT", "EAN_KUP", "ICO_KUP", "DIC_KUP", "EAN_OBJ", "EAN_MD", "EAN_FAKT_MISTA", "EAN_DOD",
            "ICO_DOD", "DIC_DOD", "EAN_SKLAD_DOD", "CIS_BNK_UCT_DOD", "KOD_BANKY", "KONST_SYMB", "VAR_SYMB_PLAT",
            "SPEC_SYMB", "KOD_MENY", "KOD_MENY_PREPOCTU", "DAT_KURZU", "KURZ", "KURZ_JEDN", "IBAN", "NAZEV_BANKY",
            "SWIFT", "INT_KOD_DODAV", "PRENES_DPH"],
    "HDD": ["TAG"] + [f"KUP_JM_{i}" for i in range(1, 6)] + [f"KUP_UL_{i}" for i in range(1, 5)] + ["KUP_MESTO", "KUP_PSC"]
           + [f"DOD_JM_{i}" for i in range(1, 6)] + [f"DOD_UL_{i}" for i in range(1, 5)] + ["DOD_MESTO", "DOD_PSC"]
           + [f"MD_JM_{i}" for i in range(1, 6)] + [f"MD_UL_{i}" for i in range(1, 5)] + ["MD_MESTO", "MD_PSC"]
           + ["KUP_ZEME", "DOD_ZEME", "MD_ZEME"],
    "LIN": ["TAG", "L_CIS_R", "L_EAN", "L_CIS_ZBO_DOD", "L_TYP_POL", "L_MNOZ", "L_CEN_JEDN_PRED_SL", "L_SLEVA_PROC",
            "L_SLV_JEDN_ABS", "L_CEN_JEDN_PO_SL", "L_CELK_CEN_ZA_POL", "L_SAZB_DPH", "L_MJ", "L_POC_SPOTR_JEDN",
            "L_SPD_SKUP", "L_SPD_ZAKLAD", "L_SPD_CASTKA", "L_EAN_OBJ", "L_EAN_MD", "L_DAT_DOD", "L_CIS_OBJ_ZAK",
            "L_DAT_OBJ_ZAK", "L_CIS_OBJ_DODAV", "L_DAT_OBJ_DODAV", "L_CIS_DOD_LIST", "L_DAT_DOD_LIST",
            "L_VYZN_REF_FKT", "L_REF_CIS_FKT", "L_DAT_REF_FKT", "L_SALDO_OBAL_CENA", "L_OBALY_DOD", "L_OBALY_VRAC",
            "L_SALDO_OBAL_CELK", "L_DOD_SPEC", "L_CIS_R_OBJ", "L_CIS_ZBO_KUP", "L_CELNI_SAZ", "L_DAN_DPH",
            "L_CELK_S_DPH", "L_SLEVA_CELK", "L_TXT_1", "L_TXT_2", "L_TXT_3", "L_TXT_4", "L_TXT_5", "L_PRENES_DPH",
            "L_HMOTNOST", "L_ZEM_PUV", "L_RECYKL_CELK", "L_AUTOR_CELK", "L_RECYKL_JEDN", "L_AUTOR_JEDN",
            "L_RECYKL_MJ", "L_AUTOR_MJ", "L_RECYKL_TYP", "L_AUTOR_TYP"],
    "TXT": ["TAG"] + [f"TXT_{i}" for i in range(1, 11)],
    "REG": ["TAG", "REG_TEXT"],
    "SUM": ["TAG", "ZAKL_DPH_0", "ZAKL_DPH_1", "ZAKL_DPH_2", "CENA_BEZ_DPH_CELK", "SAZB_DPH_1", "SAZB_DPH_2",
            "DAN_DPH_1", "DAN_DPH_2", "DAN_DPH_CELK", "SPOTR_DAN_CELK", "MNOZ_CELK", "CEN_RADK_POL_CELK",
            "SL_PROC_0", "SL_ABS_0", "SL_PROC_1", "SL_ABS_1", "SL_PROC_2", "SL_ABS_2", "SL_PROC", "SL_ABS",
            "PR_PROC_0", "PR_ABS_0", "PR_PROC_1", "PR_ABS_1", "PR_PROC_2", "PR_ABS_2", "PR_PROC", "PR_ABS",
            "FAKT_CELK", "ZAL_PROC", "ZAL_CASTKA", "ZAPL_ZAL_CELK", "K_UHRADE", "ROZD_ZAOKR", "POC_RADK",
            "ZAKL_DPH_12", "SAZB_DPH_12", "DAN_DPH_12", "SL_PROC_12", "SL_ABS_12", "PR_PROC_12", "PR_ABS_12",
            "ZAKL_PDP_1", "ZAKL_PDP_12", "ZAKL_PDP_2"],
    "ERT": ["TAG", "ZAKL_0_LM", "ZAKL_1_LM", "ZAKL_2_LM", "DAN_1_LM", "DAN_2_LM", "ZAKL_12_LM", "DAN_12_LM",
            "ZAKL_PDP_1_LM", "ZAKL_PDP_12_LM", "ZAKL_PDP_2_LM"],
}

LABELS = {"HDR": "Hlavička faktury", "HDD": "Hlavička – textové údaje (jména, adresy)", "LIN": "Řádek faktury",
          "TXT": "Volné texty", "REG": "Texty ze zákona o DPH", "SUM": "Sumární část",
          "ERT": "Rekapitulace v měně přepočtu (cizí měna)"}

# (record, field no.) -> overrides (typos of the spreadsheet)
FIXES = {
    ("LIN", 39): {"start": 496, "end": 507},  # spreadsheet: 496-207
    ("LIN", 41): {"start": 520, "end": 589},  # spreadsheet: 520-859
    ("SUM", 6): {"label": "Sazba DPH skupiny 1 (snížená)"},   # "14%" – historic CZ rate, value comes from the file
    ("SUM", 7): {"label": "Sazba DPH skupiny 2 (základní)"},  # "20%"
}

STRUCTURE = [
    {"tag": "SYS", "min": 0, "max": 1},
    {"tag": "HDR", "min": 1, "max": 1},
    {"tag": "HDD", "min": 1, "max": 1},
    {"tag": "LIN", "min": 1, "max": 25000},
    {"tag": "TXT", "min": 0, "max": 1},
    {"tag": "REG", "min": 0, "max": 1},
    {"tag": "SUM", "min": 1, "max": 1, "summary": True},
    {"tag": "ERT", "min": 0, "max": 1, "summary": True},
]

SYS = {"label": "Systémový záznam", "fields": [
    {"n": 1, "name": "TAG", "label": "uvození SYS", "type": "Char", "start": 1, "end": 3, "req": True},
    {"n": 2, "name": "PARTNER_EAN", "label": "Identifikace partnera (EAN centrály)", "type": "Char", "start": 4, "end": 17, "req": True},
    {"n": 3, "name": "STANDARD", "label": "Standard (E)", "type": "Char", "start": 18, "end": 18, "req": True},
    {"n": 4, "name": "VERZE", "label": "Verze (D  96A)", "type": "Char", "start": 19, "end": 24, "req": True},
    {"n": 5, "name": "ZPRAVA", "label": "Zpráva (INVOIC)", "type": "Char", "start": 25, "end": 30, "req": True},
    {"n": 6, "name": "TEST", "label": "Test identifikátor (T/P)", "type": "Char", "start": 31, "end": 31, "req": True},
]}

# virtual records (see msgvalidator.flat._unpivot)
UNPIVOT = {
    "VAT": {"from": "SUM", "label": "rekapitulace DPH (ze SUM)", "fields": ["SKUPINA", "ZAKLAD", "SAZBA", "DAN", "KAT"],
            "rows": [
                {"SKUPINA": "=0", "ZAKLAD": "ZAKL_DPH_0", "SAZBA": "=0", "DAN": "=0"},
                {"SKUPINA": "=1", "ZAKLAD": "ZAKL_DPH_1", "SAZBA": "SAZB_DPH_1", "DAN": "DAN_DPH_1"},
                {"SKUPINA": "=1.2", "ZAKLAD": "ZAKL_DPH_12", "SAZBA": "SAZB_DPH_12", "DAN": "DAN_DPH_12"},
                {"SKUPINA": "=2", "ZAKLAD": "ZAKL_DPH_2", "SAZBA": "SAZB_DPH_2", "DAN": "DAN_DPH_2"},
                {"SKUPINA": "=PDP 1", "ZAKLAD": "ZAKL_PDP_1", "SAZBA": "=0", "DAN": "=0", "KAT": "=AE"},
                {"SKUPINA": "=PDP 1.2", "ZAKLAD": "ZAKL_PDP_12", "SAZBA": "=0", "DAN": "=0", "KAT": "=AE"},
                {"SKUPINA": "=PDP 2", "ZAKLAD": "ZAKL_PDP_2", "SAZBA": "=0", "DAN": "=0", "KAT": "=AE"},
            ], "skip_if_zero": ["ZAKLAD", "DAN"]},
    # document level allowances / charges per tax group (SUM 14-29, 40-43)
    "SLV": {"from": "SUM", "label": "sleva na doklad (ze SUM)", "fields": ["SKUPINA", "PROC", "ABS", "SAZBA"],
            "rows": [
                {"SKUPINA": "=0", "PROC": "SL_PROC_0", "ABS": "SL_ABS_0", "SAZBA": "=0"},
                {"SKUPINA": "=1", "PROC": "SL_PROC_1", "ABS": "SL_ABS_1", "SAZBA": "SAZB_DPH_1"},
                {"SKUPINA": "=1.2", "PROC": "SL_PROC_12", "ABS": "SL_ABS_12", "SAZBA": "SAZB_DPH_12"},
                {"SKUPINA": "=2", "PROC": "SL_PROC_2", "ABS": "SL_ABS_2", "SAZBA": "SAZB_DPH_2"},
                {"SKUPINA": "=celkem", "PROC": "SL_PROC", "ABS": "SL_ABS"},
            ], "skip_if_zero": ["ABS"]},
    "PRI": {"from": "SUM", "label": "přirážka na doklad (ze SUM)", "fields": ["SKUPINA", "PROC", "ABS", "SAZBA"],
            "rows": [
                {"SKUPINA": "=0", "PROC": "PR_PROC_0", "ABS": "PR_ABS_0", "SAZBA": "=0"},
                {"SKUPINA": "=1", "PROC": "PR_PROC_1", "ABS": "PR_ABS_1", "SAZBA": "SAZB_DPH_1"},
                {"SKUPINA": "=1.2", "PROC": "PR_PROC_12", "ABS": "PR_ABS_12", "SAZBA": "SAZB_DPH_12"},
                {"SKUPINA": "=2", "PROC": "PR_PROC_2", "ABS": "PR_ABS_2", "SAZBA": "SAZB_DPH_2"},
                {"SKUPINA": "=celkem", "PROC": "PR_PROC", "ABS": "PR_ABS"},
            ], "skip_if_zero": ["ABS"]},
    "LFE": {"from": "LIN", "parent": "LIN", "label": "poplatek na řádku (z LIN)",
            "fields": ["KOD", "CASTKA", "NA_JEDNOTKU", "MJ", "TYP"],
            "rows": [
                {"KOD": "=AEO", "CASTKA": "L_RECYKL_CELK", "NA_JEDNOTKU": "L_RECYKL_JEDN", "MJ": "L_RECYKL_MJ", "TYP": "L_RECYKL_TYP"},
                {"KOD": "=AEP", "CASTKA": "L_AUTOR_CELK", "NA_JEDNOTKU": "L_AUTOR_JEDN", "MJ": "L_AUTOR_MJ", "TYP": "L_AUTOR_TYP"},
            ], "skip_if_zero": ["CASTKA"]},
}

POS_RE = re.compile(r"^(\d+)(?:\s*-\s*(\d+))?$")
DEC_RE = re.compile(r"(\d)\s*des")


def clean(v) -> str:
    return re.sub(r"\s+", " ", str(v)).strip()


def read_sheet(path: str):
    import xlrd
    wb = xlrd.open_workbook(path)
    sh = next(s for s in reversed(wb.sheets()) if "PDP" in s.name)
    records, cur = {}, None
    for r in range(sh.nrows):
        row = [clean(c.value) for c in sh.row(r)]
        if row[0] in NAMES and row[1].startswith("Struktura"):
            cur = row[0]
            records[cur] = {"label": LABELS[cur], "fields": []}
            continue
        if cur is None or not re.fullmatch(r"\d+(\.0)?", row[0]):
            if cur and not row[0] and not row[1]:
                cur = None
            continue
        n = int(float(row[0]))
        typ, length, pos, req, note = row[2], row[3], row[4], row[6], row[7]
        m = POS_RE.match(pos)
        start, end = int(m.group(1)), int(m.group(2) or m.group(1))
        names = NAMES[cur]
        f = {"n": n, "name": names[n - 1], "label": row[1], "type": "Num" if typ == "Num" else
             ("Date" if typ == "Date" else "Char"), "start": start, "end": end}
        if f["type"] == "Num":
            d = DEC_RE.search(note) if note else None
            if "." in length and not length.endswith(".0"):
                f["dec"] = int(length.split(".")[1])  # "12.2" = length 12, 2 decimals (wins over the note)
            elif d:
                f["dec"] = int(d.group(1))
        if req.upper() == "ANO":
            f["req"] = True
        elif req.upper() == "(ANO)":
            f["req"], f["cond"] = True, True  # required only for an excise duty document
        if note and "odběratele skupiny" not in note:  # spec names a specific customer group – not in a public repo
            f["note"] = note
        f.update(FIXES.get((cur, n), {}))
        records[cur]["fields"].append(f)
    for tag, rec in records.items():
        assert len(rec["fields"]) == len(NAMES[tag]), (tag, len(rec["fields"]), len(NAMES[tag]))
    return records


def main(path: str) -> None:
    records = {"SYS": SYS, **read_sheet(path)}
    out = {
        "id": LAYOUT_ID,
        "label": "EDISONE INHOUSE INVOIC D96A",
        "family": "EDISONE-INHOUSE",
        "message": "INVOIC",
        "version": "D96A",
        "source": "GRiT - Specifikace zprávy INVOICE EDISONE INHOUSE.xls (list PDP + RECYKLAČNÍ PŘÍSPĚVKY, 1.4.2015)",
        "encoding": "cp1250",
        "tag": {"start": 1, "end": 3},
        "message_start": ["SYS", "HDR"],
        "ref_field": ["HDR", "CIS_DOKL"],
        "structure": STRUCTURE,
        "unpivot": UNPIVOT,
        "records": records,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / f"{LAYOUT_ID}.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(LAYOUT_ID, {t: len(r["fields"]) for t, r in records.items()}, "->", dest)


if __name__ == "__main__":
    main(sys.argv[1])
