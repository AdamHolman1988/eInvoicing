"""Target profile ZUGFeRD / Factur-X (EN 16931): theoretical mapping of any source format to CII + FNFE rules."""
import pathlib
import re

import pytest

from msgvalidator import samples
from msgvalidator.cii.writer import write_virtual
from msgvalidator.profiles.loader import load
from msgvalidator.validate import FACTURX_EN16931_ID, validate
from msgvalidator.xmlval import kosit

S = pathlib.Path(__file__).parent / "samples"
ZF = ["zugferd-en16931"]


def run(m, target="facturx"):
    return next(r for r in m.rules_info["runs"] if r["target"] == target)


def test_profile_is_en16931_core_without_peppol_extras():
    p = load("zugferd-en16931")
    assert p.rules == "facturx"
    assert not {"BT-23", "BT-34", "BT-49", "BT-10"} & set(p.requirements)
    assert {"BT-1", "BT-2", "BT-27", "BT-44", "BT-115"} <= {k for k, r in p.requirements.items() if r.level == "required"}


@pytest.mark.parametrize("scenario", list(samples.SCENARIOS))
def test_virtual_cii_of_samples_passes_facturx(scenario):
    """The writer itself must not produce findings: every sample invoice converted to CII is accepted."""
    sem = samples.build(scenario)
    sem.document.values["BT-24"][0].value = FACTURX_EN16931_ID
    r = kosit.validate(write_virtual(sem).xml, "facturx")
    assert r.scenario == "ZUGFeRD / Factur-X EN 16931 (COMFORT)"
    assert r.accepted, [(m.code, m.text) for m in r.messages if m.level == "error"]


def test_flat_credit_note_to_zugferd():
    rep = validate((S / "flat" / "inhouse_d01b_creditnote.txt").read_bytes(), "cn.txt", ZF)
    m = rep.messages[0]
    assert run(m)["accepted"]
    assert m.virtual_cii and b"CrossIndustryInvoice" in m.virtual_cii and b"<ram:TypeCode>381" in m.virtual_cii
    assert m.virtual_xml is None  # only the ZUGFeRD target: no virtual UBL
    assert not any(f.code == "GAP-MISSING" and f.bt in ("BT-23", "BT-34", "BT-49") for f in m.gaps)


def test_findings_point_back_to_source():
    rep = validate((S / "edifact" / "mig_d01b_example1.edi").read_bytes(), "x.edi", ZF)
    m = rep.messages[0]
    fx = [f for f in m.rules if "ZUGFeRD" in " ".join(f.profiles)]
    assert fx and any(f.hint and f.hint.startswith("virtuální CII") and f.segment for f in fx)


def test_ubl_input_gets_theoretical_cii():
    rep = validate((S / "ubl" / "peppol_base-example.xml").read_bytes(), "ubl.xml", ["peppol-bis3"] + ZF)
    m = rep.messages[0]
    assert run(m, "peppol")["accepted"]
    assert m.virtual_cii
    assert not any(f.code == "cvc-xsd" for f in m.rules)


def test_schematron_runs_after_xsd_error():
    """KoSIT stops at an XSD error; the business rules still run (informatively) so content errors show up."""
    cii = samples.cii(samples.build("allowance-charge")).decode("utf-8")
    cii = re.sub(r"<ram:GuidelineSpecifiedDocumentContextParameter>\s*<ram:ID>[^<]*",
                 f"<ram:GuidelineSpecifiedDocumentContextParameter><ram:ID>{FACTURX_EN16931_ID}", cii, count=1)
    # break the element order (PaymentReference after the currency) and the VAT base
    cii = re.sub(r"(<ram:InvoiceCurrencyCode>[A-Z]{3}</ram:InvoiceCurrencyCode>)", r"\1<ram:PaymentReference>X</ram:PaymentReference>", cii, count=1)
    cii = re.sub(r"<ram:BasisAmount>([0-9.]+)</ram:BasisAmount>", "<ram:BasisAmount>999999.00</ram:BasisAmount>", cii, count=1)
    r = kosit.validate(cii.encode("utf-8"), "facturx")
    assert not r.accepted
    assert any(m.code == "cvc-xsd" for m in r.messages)
    assert any(m.step.endswith("(informativně – dokument neprošel XSD)") and m.code.startswith("BR-") for m in r.messages)


def test_wrong_vat_base_is_not_reported_as_wrong_vat():
    from msgvalidator.profiles.checker import Finding
    from msgvalidator.semantic import arith
    sem = samples.build("allowance-charge")
    for t in sem.groups["BG-23"]:
        t.values["BT-116"][0].value = "999999.00"
    codes = {f.code for f in arith.check(sem, Finding)}
    assert "ARITH-VAT-BASE" in codes and "ARITH-VAT" not in codes


def test_mapper_opens_hybrid_pdf():
    """The mapping editor takes a ZUGFeRD PDF: it unwraps the XML and does not guess a mapping for standard CII."""
    from msgvalidator.idoc import editor
    pdf = (S / "pdf" / "facturx_en16931.pdf").read_bytes()
    o = editor.open_file(pdf, ZF)
    assert o["idoc"]["standard"] == "CII" and o["idoc"]["wrapped"].endswith("z PDF")
    assert o["guess"] is None and not o["client"]["terms"]
    p = editor.preview(pdf, o["client"], ZF)
    assert p["label"] == "UN/CEFACT CII" and {"BT-1", "BT-2", "BT-112"} <= set(p["values"])


def test_findings_show_sent_value_and_code():
    """A rule finding shows what was sent (value incl. attributes, XML fragment); repeated places are listed one by one."""
    cii = samples.cii(samples.build("allowance-charge")).decode("utf-8")
    cii = re.sub(r'unitCode="[^"]+"', 'unitCode="CS"', cii)
    rep = validate(cii.encode("utf-8"), "x.xml", ["peppol-bis3"])
    f = next(f for f in rep.messages[0].rules if f.code == "BR-CL-23")
    places = f.locations or [{"value": f.value, "excerpt": f.excerpt}]
    assert all('unitCode="CS"' in p["value"] for p in places)
    assert 'unitCode="CS"' in (places[0]["excerpt"] or "")
    assert not f.contexts  # places are not repeated in the description


def test_source_lines_for_non_xml_findings():
    rep = validate((S / "flat" / "orion_ccv_invoice.txt").read_bytes(), "x.txt", ["peppol-bis3"])
    with_lines = [f for m in rep.messages for f in m.gaps + m.values if f.line]
    lines = (S / "flat" / "orion_ccv_invoice.txt").read_bytes().splitlines()
    short = [f for f in with_lines if len(lines[f.line - 1]) <= 400]  # 2000-char records are not shown whole
    assert short and all(f.excerpt and f.excerpt_line for f in short)
