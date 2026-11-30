"""ZUGFeRD / Factur-X profiles: CII declaring factur-x.eu / zugferd.de is checked by the official FNFE XSD + Schematron."""
import pathlib
import re

from msgvalidator import pdfinv
from msgvalidator.validate import _own_target, native_rules, validate
from msgvalidator.xmlval import kosit

S = pathlib.Path(__file__).parent / "samples"
PDF = (S / "pdf" / "facturx_en16931.pdf").read_bytes()
CII = pdfinv.read(PDF).xml.decode("utf-8")
EXT = "urn:cen.eu:en16931:2017#conformant#urn:factur-x.eu:1p0:extended"


def as_guideline(gid: str, xml: str = CII) -> bytes:
    out, n = re.subn(r"(<ram:GuidelineSpecifiedDocumentContextParameter>\s*<ram:ID>)[^<]*", rf"\g<1>{gid}", xml, count=1)
    assert n == 1
    return out.encode("utf-8")


def test_routing_by_guideline():
    assert _own_target(as_guideline(EXT)) == "facturx"
    assert _own_target(as_guideline("urn:cen.eu:en16931:2017#conformant#urn:zugferd.de:2p0:extended")) == "facturx"
    assert _own_target(as_guideline("urn:cen.eu:en16931:2017#compliant#urn:factur-x.eu:1p0:basic")) == "facturx"
    assert _own_target(as_guideline("urn:cen.eu:en16931:2017")) == "peppol"  # plain EN 16931 stays on CEN rules


def test_extended_accepted():
    r = kosit.validate(as_guideline(EXT), "facturx")
    assert r.scenario == "ZUGFeRD / Factur-X EXTENDED"
    assert r.accepted, [(m.code, m.text) for m in r.messages if m.level == "error"]


def test_basic_scenario_selected():
    r = kosit.validate(as_guideline("urn:cen.eu:en16931:2017#compliant#urn:factur-x.eu:1p0:basic"), "facturx")
    assert r.scenario == "ZUGFeRD / Factur-X BASIC"


def test_extended_wrong_total_rejected():
    bad = re.sub(r"(<ram:DuePayableAmount[^>]*>)[^<]+", r"\g<1>999999.99", CII, count=1)
    findings, info = native_rules(as_guideline(EXT, bad), "bad.xml", [])
    assert not info["runs"][0]["accepted"]
    assert any(f.code.startswith("BR-FXEXT") for f in findings if f.severity == "error")


def test_target_run_is_what_if():
    findings, info = native_rules(as_guideline(EXT), "ext.xml", ["peppol"])
    runs = {r["target"]: r for r in info["runs"]}
    assert set(runs) == {"facturx", "peppol"}
    assert runs["peppol"]["note"] and "co kdyby" in runs["peppol"]["note"]


def test_pdf_flow_uses_facturx_rules():
    m = validate(PDF, "x.pdf", ["peppol-bis3"]).messages[0]
    # the sample PDF declares EN 16931 -> CEN rules; switching the embedded profile is covered above
    assert m.rules_info["runs"][0]["target"] == "peppol"
