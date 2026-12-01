"""Semantic model (EN 16931 BTs) -> UN/CEFACT CII D16B CrossIndustryInvoice.

Two uses:
* the sample generator (msgvalidator/samples.py): ``write(sem) -> bytes``;
* the "theoretical" ZUGFeRD / Factur-X mapping of any source format (EDIFACT, ORION, IDoc, UBL …):
  ``write_virtual(sem) -> VirtualDoc`` – every written element remembers the business term and the source value
  it came from, so rule findings point back to the original segment (same as the virtual UBL).

Covers the EN 16931 core (profile EN 16931 / COMFORT). Element order follows the CII D16B XSD
(and the Factur-X EN16931 restriction of it).
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from lxml import etree

from ..semantic.model import Context, Semantic, Value
from ..ubl.writer import VirtualDoc

RSM = "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"
RAM = "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"
UDT = "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100"
QDT = "urn:un:unece:uncefact:data:standard:QualifiedDataType:100"
NSMAP = {"rsm": RSM, "ram": RAM, "udt": UDT, "qdt": QDT}
URI = {"rsm": RSM, "ram": RAM, "udt": UDT, "qdt": QDT}

# BT-8 (VAT point date code): UBL / EN 16931 semantic uses UNCL2005, CII uses UNCL2475
BT8_TO_2475 = {"3": "5", "35": "29", "432": "72"}
# amounts / quantities whose sign is flipped for a credit note delivered with negative amounts
SIGNED = {"LineTotalAmount", "ActualAmount", "BasisAmount", "CalculatedAmount", "TaxBasisTotalAmount",
          "TaxTotalAmount", "GrandTotalAmount", "DuePayableAmount", "ChargeTotalAmount", "AllowanceTotalAmount",
          "TotalPrepaidAmount", "RoundingAmount", "BilledQuantity"}


def _v(ctx: Context, bt: str):
    vals = ctx.values.get(bt)
    return vals[0] if vals else None


def _num(v: Value | None):
    if v is None:
        return None
    try:
        return Decimal(v.value.replace(",", "."))
    except InvalidOperation:
        return None


class _W:
    def __init__(self, sem: Semantic):
        self.sem = sem
        cur = _v(sem.document, "BT-5")
        self.cur = cur.value if cur else None
        self.prov: dict[etree._Element, tuple[str, Value]] = {}
        self.notes: list[str] = []

    def el(self, parent, tag: str, text=None, **attrs):
        ns, local = tag.split(":")
        e = etree.SubElement(parent, f"{{{URI[ns]}}}{local}")
        if text is not None:
            e.text = str(text)
        for k, v in attrs.items():
            if v:
                e.set(k, v)
        return e

    def val(self, parent, tag, bt, v: Value, scheme_attr=None, **attrs):
        """Write one value (also one of several values of a repeatable BT)."""
        if scheme_attr and v.scheme:
            attrs[scheme_attr] = v.scheme
        e = self.el(parent, tag, v.value, **attrs)
        self.prov[e] = (bt, v)
        return e

    def put(self, parent, tag, ctx, bt, scheme_attr=None, **attrs):
        v = _v(ctx, bt)
        if v is None:
            return None
        return self.val(parent, tag, bt, v, scheme_attr, **attrs)

    def date(self, parent, tag, ctx, bt, inner="udt:DateTimeString"):
        v = _v(ctx, bt)
        if v is None:
            return None
        w = self.el(parent, tag)
        e = self.el(w, inner, v.value.replace("-", "")[:8], format="102")
        self.prov[e] = (bt, v)
        return w

    def has(self, ctx, *bts):
        return any(b and _v(ctx, b) for b in bts)

    # ------------------------------------------------------------------ parts
    def address(self, parent, ctx, zipc, street, add, city, country, sub, line3=None):
        if not self.has(ctx, zipc, street, add, city, country, sub):
            return
        a = self.el(parent, "ram:PostalTradeAddress")
        self.put(a, "ram:PostcodeCode", ctx, zipc)
        self.put(a, "ram:LineOne", ctx, street)
        if add:
            self.put(a, "ram:LineTwo", ctx, add)
        if line3:
            self.put(a, "ram:LineThree", ctx, line3)
        self.put(a, "ram:CityName", ctx, city)
        self.put(a, "ram:CountryID", ctx, country)
        if sub:
            self.put(a, "ram:CountrySubDivisionName", ctx, sub)

    def ids(self, parent, ctx, bt):
        """Party / item identifiers: with a scheme → GlobalID, without → ID (ID first, as in the XSD)."""
        vals = ctx.values.get(bt, []) if bt else []
        for v in vals:
            if not v.scheme:
                self.val(parent, "ram:ID", bt, v)
        for v in vals:
            if v.scheme:
                self.val(parent, "ram:GlobalID", bt, v, "schemeID")

    def party(self, parent, tag, d, *, name, ident=None, trading=None, legal=None, info=None, contact=None,
              addr=None, endpoint=None, vat=None, tax=None):
        p = self.el(parent, tag)
        self.ids(p, d, ident)
        self.put(p, "ram:Name", d, name)
        if info:
            self.put(p, "ram:Description", d, info)
        if self.has(d, legal, trading):
            lo = self.el(p, "ram:SpecifiedLegalOrganization")
            self.put(lo, "ram:ID", d, legal, "schemeID")
            self.put(lo, "ram:TradingBusinessName", d, trading)
        if contact and self.has(d, *contact):
            c = self.el(p, "ram:DefinedTradeContact")
            self.put(c, "ram:PersonName", d, contact[0])
            if _v(d, contact[1]):
                self.put(self.el(c, "ram:TelephoneUniversalCommunication"), "ram:CompleteNumber", d, contact[1])
            if _v(d, contact[2]):
                self.put(self.el(c, "ram:EmailURIUniversalCommunication"), "ram:URIID", d, contact[2])
        if addr:
            self.address(p, d, *addr)
        if endpoint and _v(d, endpoint):
            self.put(self.el(p, "ram:URIUniversalCommunication"), "ram:URIID", d, endpoint, "schemeID")
        if vat and _v(d, vat):
            self.put(self.el(p, "ram:SpecifiedTaxRegistration"), "ram:ID", d, vat, schemeID="VA")
        if tax and _v(d, tax):
            self.put(self.el(p, "ram:SpecifiedTaxRegistration"), "ram:ID", d, tax, schemeID="FC")
        return p

    def allowance(self, parent, ctx, charge: bool, bts, tax=True):
        amount, base, pct, cat, rate, reason, code = bts
        ac = self.el(parent, "ram:SpecifiedTradeAllowanceCharge")
        self.el(self.el(ac, "ram:ChargeIndicator"), "udt:Indicator", "true" if charge else "false")
        if pct:
            self.put(ac, "ram:CalculationPercent", ctx, pct)
        if base:
            self.put(ac, "ram:BasisAmount", ctx, base)
        self.put(ac, "ram:ActualAmount", ctx, amount)
        self.put(ac, "ram:ReasonCode", ctx, code)
        self.put(ac, "ram:Reason", ctx, reason)
        if tax and cat and _v(ctx, cat):
            t = self.el(ac, "ram:CategoryTradeTax")
            self.el(t, "ram:TypeCode", "VAT")
            self.put(t, "ram:CategoryCode", ctx, cat)
            self.put(t, "ram:RateApplicablePercent", ctx, rate)

    def children(self, bg, ln):
        return [c for c in self.sem.groups.get(bg, []) if c.parent is ln]

    def line(self, parent, ln: Context):
        li = self.el(parent, "ram:IncludedSupplyChainTradeLineItem")
        doc = self.el(li, "ram:AssociatedDocumentLineDocument")
        self.put(doc, "ram:LineID", ln, "BT-126")
        for n in ln.values.get("BT-127", []):
            self.val(self.el(doc, "ram:IncludedNote"), "ram:Content", "BT-127", n)
        pr = self.el(li, "ram:SpecifiedTradeProduct")
        self.put(pr, "ram:GlobalID", ln, "BT-157", "schemeID")
        self.put(pr, "ram:SellerAssignedID", ln, "BT-155")
        self.put(pr, "ram:BuyerAssignedID", ln, "BT-156")
        self.put(pr, "ram:Name", ln, "BT-153")
        self.put(pr, "ram:Description", ln, "BT-154")
        attrs = self.children("BG-32", ln)
        if attrs:
            pairs = [(_v(a, "BT-160"), _v(a, "BT-161")) for a in attrs]
        else:
            pairs = list(zip(ln.values.get("BT-160", []), ln.values.get("BT-161", [])))
        for name, value in pairs:
            ch = self.el(pr, "ram:ApplicableProductCharacteristic")
            if name is not None:
                self.val(ch, "ram:Description", "BT-160", name)
            if value is not None:
                self.val(ch, "ram:Value", "BT-161", value)
        for c in ln.values.get("BT-158", []):
            self.val(self.el(pr, "ram:DesignatedProductClassification"), "ram:ClassCode", "BT-158", c, "listID")
        if _v(ln, "BT-159"):
            self.put(self.el(pr, "ram:OriginTradeCountry"), "ram:ID", ln, "BT-159")

        ag = self.el(li, "ram:SpecifiedLineTradeAgreement")
        if _v(ln, "BT-132"):
            self.put(self.el(ag, "ram:BuyerOrderReferencedDocument"), "ram:LineID", ln, "BT-132")
        unit = _v(ln, "BT-150") or _v(ln, "BT-130")
        if self.has(ln, "BT-148", "BT-147"):
            g = self.el(ag, "ram:GrossPriceProductTradePrice")
            if self.put(g, "ram:ChargeAmount", ln, "BT-148") is None:
                gross = (_num(_v(ln, "BT-146")) or 0) + (_num(_v(ln, "BT-147")) or 0)
                self.el(g, "ram:ChargeAmount", f"{gross:f}")
                self.notes.append(f"{ln.label}: sleva z ceny (BT-147) bez hrubé ceny (BT-148) – konverze doplní "
                                  f"hrubou cenu {gross:f} (čistá cena + sleva).")
            self.put(g, "ram:BasisQuantity", ln, "BT-149", unitCode=unit.value if unit else None)
            if _v(ln, "BT-147"):
                ac = self.el(g, "ram:AppliedTradeAllowanceCharge")
                self.el(self.el(ac, "ram:ChargeIndicator"), "udt:Indicator", "false")
                self.put(ac, "ram:ActualAmount", ln, "BT-147")
        np = self.el(ag, "ram:NetPriceProductTradePrice")
        self.put(np, "ram:ChargeAmount", ln, "BT-146")
        self.put(np, "ram:BasisQuantity", ln, "BT-149", unitCode=unit.value if unit else None)

        dl = self.el(li, "ram:SpecifiedLineTradeDelivery")
        u = _v(ln, "BT-130")
        self.put(dl, "ram:BilledQuantity", ln, "BT-129", unitCode=u.value if u else None)

        st = self.el(li, "ram:SpecifiedLineTradeSettlement")
        t = self.el(st, "ram:ApplicableTradeTax")
        self.el(t, "ram:TypeCode", "VAT")
        self.put(t, "ram:CategoryCode", ln, "BT-151")
        self.put(t, "ram:RateApplicablePercent", ln, "BT-152")
        if self.has(ln, "BT-134", "BT-135"):
            per = self.el(st, "ram:BillingSpecifiedPeriod")
            self.date(per, "ram:StartDateTime", ln, "BT-134")
            self.date(per, "ram:EndDateTime", ln, "BT-135")
        for ac in self.children("BG-27", ln):
            self.allowance(st, ac, False, ("BT-136", "BT-137", "BT-138", None, None, "BT-139", "BT-140"), tax=False)
        for ac in self.children("BG-28", ln):
            self.allowance(st, ac, True, ("BT-141", "BT-142", "BT-143", None, None, "BT-144", "BT-145"), tax=False)
        sm = self.el(st, "ram:SpecifiedTradeSettlementLineMonetarySummation")
        self.put(sm, "ram:LineTotalAmount", ln, "BT-131")
        if _v(ln, "BT-128"):
            r = self.el(st, "ram:AdditionalReferencedDocument")
            self.put(r, "ram:IssuerAssignedID", ln, "BT-128")
            self.el(r, "ram:TypeCode", "130")
            if _v(ln, "BT-128").scheme:
                self.el(r, "ram:ReferenceTypeCode", _v(ln, "BT-128").scheme)
        if _v(ln, "BT-133"):
            self.put(self.el(st, "ram:ReceivableSpecifiedTradeAccountingAccount"), "ram:ID", ln, "BT-133")

    # ------------------------------------------------------------------ document
    def build(self) -> etree._Element:
        d = self.sem.document
        root = etree.Element(f"{{{RSM}}}CrossIndustryInvoice", nsmap=NSMAP)
        ctx = self.el(root, "rsm:ExchangedDocumentContext")
        if _v(d, "BT-23"):
            self.put(self.el(ctx, "ram:BusinessProcessSpecifiedDocumentContextParameter"), "ram:ID", d, "BT-23")
        self.put(self.el(ctx, "ram:GuidelineSpecifiedDocumentContextParameter"), "ram:ID", d, "BT-24")

        ed = self.el(root, "rsm:ExchangedDocument")
        self.put(ed, "ram:ID", d, "BT-1")
        self.put(ed, "ram:TypeCode", d, "BT-3")
        self.date(ed, "ram:IssueDateTime", d, "BT-2")
        codes = d.values.get("BT-21", [])
        for i, n in enumerate(d.values.get("BT-22", [])):
            note = self.el(ed, "ram:IncludedNote")
            self.val(note, "ram:Content", "BT-22", n)
            if i < len(codes):
                self.val(note, "ram:SubjectCode", "BT-21", codes[i])

        tx = self.el(root, "rsm:SupplyChainTradeTransaction")
        for ln in self.sem.groups.get("BG-25", []):
            self.line(tx, ln)

        # ---- agreement
        ag = self.el(tx, "ram:ApplicableHeaderTradeAgreement")
        self.put(ag, "ram:BuyerReference", d, "BT-10")
        self.party(ag, "ram:SellerTradeParty", d, name="BT-27", ident="BT-29", trading="BT-28", legal="BT-30",
                   info="BT-33", contact=("BT-41", "BT-42", "BT-43"),
                   addr=("BT-38", "BT-35", "BT-36", "BT-37", "BT-40", "BT-39", "BT-162"),
                   endpoint="BT-34", vat="BT-31", tax="BT-32")
        self.party(ag, "ram:BuyerTradeParty", d, name="BT-44", ident="BT-46", trading="BT-45", legal="BT-47",
                   contact=("BT-56", "BT-57", "BT-58"),
                   addr=("BT-53", "BT-50", "BT-51", "BT-52", "BT-55", "BT-54", "BT-163"),
                   endpoint="BT-49", vat="BT-48")
        if self.has(d, "BT-62", "BT-63"):
            self.party(ag, "ram:SellerTaxRepresentativeTradeParty", d, name="BT-62",
                       addr=("BT-67", "BT-64", "BT-65", "BT-66", "BT-69", "BT-68", "BT-164"), vat="BT-63")
        if _v(d, "BT-14"):
            self.put(self.el(ag, "ram:SellerOrderReferencedDocument"), "ram:IssuerAssignedID", d, "BT-14")
        if _v(d, "BT-13"):
            self.put(self.el(ag, "ram:BuyerOrderReferencedDocument"), "ram:IssuerAssignedID", d, "BT-13")
        if _v(d, "BT-12"):
            self.put(self.el(ag, "ram:ContractReferencedDocument"), "ram:IssuerAssignedID", d, "BT-12")
        supp = self.sem.groups.get("BG-24") or ([d] if _v(d, "BT-122") else [])
        for s in supp:
            r = self.el(ag, "ram:AdditionalReferencedDocument")
            self.put(r, "ram:IssuerAssignedID", s, "BT-122")
            self.put(r, "ram:URIID", s, "BT-124")
            self.el(r, "ram:TypeCode", "916")
            self.put(r, "ram:Name", s, "BT-123")
        if _v(d, "BT-17"):
            r = self.el(ag, "ram:AdditionalReferencedDocument")
            self.put(r, "ram:IssuerAssignedID", d, "BT-17")
            self.el(r, "ram:TypeCode", "50")
        if _v(d, "BT-18"):
            r = self.el(ag, "ram:AdditionalReferencedDocument")
            self.put(r, "ram:IssuerAssignedID", d, "BT-18")
            self.el(r, "ram:TypeCode", "130")
            if _v(d, "BT-18").scheme:
                self.el(r, "ram:ReferenceTypeCode", _v(d, "BT-18").scheme)
        if _v(d, "BT-11"):
            pp = self.el(ag, "ram:SpecifiedProcuringProject")
            self.put(pp, "ram:ID", d, "BT-11")
            self.el(pp, "ram:Name", "Project reference")

        # ---- delivery
        dl = self.el(tx, "ram:ApplicableHeaderTradeDelivery")
        if self.has(d, "BT-70", "BT-71", "BT-75", "BT-77", "BT-78", "BT-80"):
            st = self.el(dl, "ram:ShipToTradeParty")
            self.ids(st, d, "BT-71")
            self.put(st, "ram:Name", d, "BT-70")
            self.address(st, d, "BT-78", "BT-75", "BT-76", "BT-77", "BT-80", "BT-79", "BT-165")
        if _v(d, "BT-72"):
            self.date(self.el(dl, "ram:ActualDeliverySupplyChainEvent"), "ram:OccurrenceDateTime", d, "BT-72")
        if _v(d, "BT-16"):
            self.put(self.el(dl, "ram:DespatchAdviceReferencedDocument"), "ram:IssuerAssignedID", d, "BT-16")
        if _v(d, "BT-15"):
            self.put(self.el(dl, "ram:ReceivingAdviceReferencedDocument"), "ram:IssuerAssignedID", d, "BT-15")

        # ---- settlement
        s = self.el(tx, "ram:ApplicableHeaderTradeSettlement")
        self.put(s, "ram:CreditorReferenceID", d, "BT-90")
        self.put(s, "ram:PaymentReference", d, "BT-83")
        self.put(s, "ram:TaxCurrencyCode", d, "BT-6")
        self.put(s, "ram:InvoiceCurrencyCode", d, "BT-5")
        if _v(d, "BT-59"):
            self.party(s, "ram:PayeeTradeParty", d, name="BT-59", ident="BT-60", legal="BT-61")
        self.payment_means(s, d)
        line_rates = {_num(_v(ln, "BT-152")) for ln in self.sem.groups.get("BG-25", [])}
        for t in self.sem.groups.get("BG-23", []):
            base, tax, rate = (_num(_v(t, b)) for b in ("BT-116", "BT-117", "BT-119"))
            if not base and not tax and rate not in line_rates:
                self.notes.append(f"BG-23 {t.label}: prázdný rozpis DPH (základ i daň 0, žádný řádek s touto sazbou) vynechán.")
                continue
            tt = self.el(s, "ram:ApplicableTradeTax")
            self.put(tt, "ram:CalculatedAmount", t, "BT-117")
            self.el(tt, "ram:TypeCode", "VAT")
            self.put(tt, "ram:ExemptionReason", t, "BT-120")
            self.put(tt, "ram:BasisAmount", t, "BT-116")
            self.put(tt, "ram:CategoryCode", t, "BT-118")
            self.put(tt, "ram:ExemptionReasonCode", t, "BT-121")
            if _v(d, "BT-7"):
                self.date(tt, "ram:TaxPointDate", d, "BT-7", inner="udt:DateString")
            elif _v(d, "BT-8"):
                v = _v(d, "BT-8")
                e = self.el(tt, "ram:DueDateTypeCode", BT8_TO_2475.get(v.value, v.value))
                self.prov[e] = ("BT-8", v)
            self.put(tt, "ram:RateApplicablePercent", t, "BT-119")
        if self.has(d, "BT-73", "BT-74"):
            per = self.el(s, "ram:BillingSpecifiedPeriod")
            self.date(per, "ram:StartDateTime", d, "BT-73")
            self.date(per, "ram:EndDateTime", d, "BT-74")
        for a in self.sem.groups.get("BG-20", []):
            self.allowance(s, a, False, ("BT-92", "BT-93", "BT-94", "BT-95", "BT-96", "BT-97", "BT-98"))
        for c in self.sem.groups.get("BG-21", []):
            self.allowance(s, c, True, ("BT-99", "BT-100", "BT-101", "BT-102", "BT-103", "BT-104", "BT-105"))
        if self.has(d, "BT-9", "BT-20", "BT-89"):
            pt = self.el(s, "ram:SpecifiedTradePaymentTerms")
            self.put(pt, "ram:Description", d, "BT-20")
            self.date(pt, "ram:DueDateDateTime", d, "BT-9")
            self.put(pt, "ram:DirectDebitMandateID", d, "BT-89")
        sm = self.el(s, "ram:SpecifiedTradeSettlementHeaderMonetarySummation")
        self.put(sm, "ram:LineTotalAmount", d, "BT-106")
        self.put(sm, "ram:ChargeTotalAmount", d, "BT-108")
        self.put(sm, "ram:AllowanceTotalAmount", d, "BT-107")
        self.put(sm, "ram:TaxBasisTotalAmount", d, "BT-109")
        self.put(sm, "ram:TaxTotalAmount", d, "BT-110", currencyID=self.cur)
        tax_cur = _v(d, "BT-6")
        if tax_cur:
            self.put(sm, "ram:TaxTotalAmount", d, "BT-111", currencyID=tax_cur.value)
        self.put(sm, "ram:RoundingAmount", d, "BT-114")
        self.put(sm, "ram:GrandTotalAmount", d, "BT-112")
        self.put(sm, "ram:TotalPrepaidAmount", d, "BT-113")
        self.put(sm, "ram:DuePayableAmount", d, "BT-115")
        refs = self.sem.groups.get("BG-3") or ([d] if _v(d, "BT-25") else [])
        for ref in refs:
            r = self.el(s, "ram:InvoiceReferencedDocument")
            self.put(r, "ram:IssuerAssignedID", ref, "BT-25")
            self.date(r, "ram:FormattedIssueDateTime", ref, "BT-26", inner="qdt:DateTimeString")
        if _v(d, "BT-19"):
            self.put(self.el(s, "ram:ReceivableSpecifiedTradeAccountingAccount"), "ram:ID", d, "BT-19")
        if self.sem.doc_kind == "CreditNote":
            self.credit_note_signs(root)
        return root

    def payment_means(self, s, d) -> None:
        if not self.has(d, "BT-81", "BT-84", "BT-87", "BT-91"):
            return
        pm = self.el(s, "ram:SpecifiedTradeSettlementPaymentMeans")
        if self.put(pm, "ram:TypeCode", d, "BT-81") is None:
            # the XSD requires the code; without it the XSD fails and no Schematron rule runs at all
            self.el(pm, "ram:TypeCode", "1")
            self.notes.append("BT-81 Payment means type code chybí – do virtuálního CII doplněn zástupný kód 1 "
                              "(nedefinováno), aby šlo spustit pravidla. Skutečný kód je potřeba doplnit (viz gap analýza).")
        self.put(pm, "ram:Information", d, "BT-82")
        if _v(d, "BT-87"):
            card = self.el(pm, "ram:ApplicableTradeSettlementFinancialCard")
            self.put(card, "ram:ID", d, "BT-87")
            self.put(card, "ram:CardholderName", d, "BT-88")
        if _v(d, "BT-91"):
            self.put(self.el(pm, "ram:PayerPartyDebtorFinancialAccount"), "ram:IBANID", d, "BT-91")
        if _v(d, "BT-84"):
            fa = self.el(pm, "ram:PayeePartyCreditorFinancialAccount")
            acc = _v(d, "BT-84")
            # IBAN → IBANID, anything else (national account number) → ProprietaryID
            iban = len(acc.value) > 4 and acc.value[:2].isalpha() and acc.value[2:4].isdigit()
            if iban:
                self.val(fa, "ram:IBANID", "BT-84", acc)
            self.put(fa, "ram:AccountName", d, "BT-85")  # XSD order: IBANID, AccountName, ProprietaryID
            if not iban:
                self.val(fa, "ram:ProprietaryID", "BT-84", acc)
        if _v(d, "BT-86"):
            self.put(self.el(pm, "ram:PayeeSpecifiedCreditorFinancialInstitution"), "ram:BICID", d, "BT-86")

    def credit_note_signs(self, root) -> None:
        """Like the virtual UBL: a credit note (381) carries positive amounts; source formats often send negative
        ones. Prices stay as they are (BR-27: never negative)."""
        total = next((_num(_v(self.sem.document, bt)) for bt in ("BT-109", "BT-106", "BT-112", "BT-115")
                      if _v(self.sem.document, bt) is not None), None)
        if total is None or total >= 0:
            return
        flipped = 0
        for e in root.iter():
            if not isinstance(e.tag, str) or etree.QName(e).localname not in SIGNED:
                continue
            if any(etree.QName(a).localname.endswith("PriceProductTradePrice") for a in e.iterancestors()):
                continue
            t = (e.text or "").strip()
            if not t or _num(Value("", t)) in (None, 0):
                continue
            e.text = t[1:] if t.startswith("-") else "-" + t
            flipped += 1
        self.notes.append(f"Dobropis má ve zdrojovém formátu záporné částky (celkem {total}) – v CII dobropisu (381) se "
                          f"posílají kladné. Konverze otočí znaménka ({flipped} částek / množství, ceny beze změny).")


def write(sem: Semantic) -> bytes:
    return etree.tostring(_W(sem).build(), xml_declaration=True, encoding="UTF-8", pretty_print=True)


def write_virtual(sem: Semantic) -> VirtualDoc:
    """Virtual CII with provenance (element path -> (BT, source value)) – see ubl.writer.provenance_for."""
    w = _W(sem)
    root = w.build()
    tree = etree.ElementTree(root)
    prov = {tree.getpath(e): p for e, p in w.prov.items()}
    xml = etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)
    return VirtualDoc(xml, sem.doc_kind, prov, w.notes)
