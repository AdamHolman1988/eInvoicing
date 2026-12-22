# MsgValidator – eInvoicing

[CZ](#cz) · [EN](#en) · **[⬇ MsgValidator.exe](https://github.com/AdamHolman1988/eInvoicing/releases/latest/download/MsgValidator.exe)** (Windows, no install)

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/01-home-dark.png"><img src="docs/screenshots/01-home.png" alt="Kontrola souboru"></picture>

## CZ

**Co to je:** lokální validátor a gap analýza e-faktur. Přetáhnete soubor, nástroj rozpozná formát a ukáže, co oproti cílovému standardu chybí, co se musí odvodit a co nesedí.

**Formáty:** EDIFACT INVOIC (D.96A, D.01B), ORION XML / TXT, EDITEL INHOUSE, EDISONE INHOUSE, SAP IDoc, UBL / CII, Peppol SBDH, PDF ZUGFeRD / Factur-X, neznámé XML (odhad mapování).

**Cíle:** Peppol BIS 3.0 (Billing i Self-Billing), EN 16931, SK CIUS, XRechnung, ZUGFeRD 2.5.2 / Factur-X 1.09.2 (profily MINIMUM až EXTENDED; ZUGFeRD i jako cílový standard – teoretické mapování libovolného vstupu na CII EN 16931) a retailer profily (GS1 SK FMCG, BILLA, COOP, Lidl).

**Proč:**
- konec dohadů „sedí tenhle vzorek na specifikaci?“ – odpověď za pár sekund, po jednotlivých BT
- oficiální pravidla (KoSIT, CEN, Peppol) i nad ne-XML formáty přes „virtuální UBL“
- mapování klienta (SAP IDoc, vlastní XML) naklikáte bez programování
- u každého nálezu vysvětlení běžnou řečí („Co to znamená?“), kontrola SK IČO / DIČ / IČ DPH
- PDF faktura: tisková sestava v obvyklé podobě pro účetní z jakéhokoli vstupního formátu (i ve vzhledu ORION)
- ZUGFeRD / Factur-X podle vlastního profilu – oficiální XSD + Schematron FNFE-MPE, včetně EXTENDED
- schémata typů dokladů (BT-3) po zemích – Slovensko a Německo: kterým směrem jde faktura, dobropis, opravná faktura i samofakturace a co je u nich povinné
- vše běží lokálně, soubory nikam neodcházejí

## EN

**What:** a local e-invoice validator and gap analysis. Drop a file, it detects the format and shows what is missing against the target standard, what has to be derived and what is wrong.

**Formats:** EDIFACT INVOIC (D.96A, D.01B), ORION XML / TXT, EDITEL INHOUSE, EDISONE INHOUSE, SAP IDoc, UBL / CII, Peppol SBDH, PDF ZUGFeRD / Factur-X, unknown XML (mapping guess).

**Targets:** Peppol BIS 3.0 (Billing and Self-Billing), EN 16931, SK CIUS, XRechnung, ZUGFeRD 2.5.2 / Factur-X 1.09.2 (profiles MINIMUM to EXTENDED; ZUGFeRD also as a target standard – theoretical mapping of any input to CII EN 16931) and retailer profiles (GS1 SK FMCG, BILLA, COOP, Lidl).

**Why:**
- no more guessing whether a sample matches the spec – answer in seconds, per business term
- official rules (KoSIT, CEN, Peppol) even for non-XML formats via a "virtual UBL"
- client mappings (SAP IDoc, custom XML) built by clicking, no coding
- every finding explained in plain language ("What does it mean?"), Slovak company / tax ID checks
- PDF invoice: a conventional print layout for accountants from any input format (also in ORION look)
- ZUGFeRD / Factur-X checked against its own profile – official FNFE-MPE XSD + Schematron, incl. EXTENDED
- document type (BT-3) diagrams per country – Slovakia and Germany: which way invoices, credit notes, corrections and self-billing go and what they require
- runs locally, files never leave your machine

## Screenshots

<table>
<tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/02-official-rules-dark.png"><img src="docs/screenshots/02-official-rules.png" alt="Official rules"></picture><br>Official rules (KoSIT)</td><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/03-gap-analysis-dark.png"><img src="docs/screenshots/03-gap-analysis.png" alt="Gap analysis"></picture><br>Gap analysis vs. profiles</td></tr>
<tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/04-mapper-dark.png"><img src="docs/screenshots/04-mapper.png" alt="Client mapping"></picture><br>Client mapping</td><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/05-samples-dark.png"><img src="docs/screenshots/05-samples.png" alt="Samples"></picture><br>Sample documents</td></tr>
<tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/06-zugferd-dark.png"><img src="docs/screenshots/06-zugferd.png" alt="ZUGFeRD / Factur-X"></picture><br>ZUGFeRD / Factur-X EXTENDED</td><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/07-schemas-dark.png"><img src="docs/screenshots/07-schemas.png" alt="Document type diagrams"></picture><br>Document type diagrams (SK, DE)</td></tr>
</table>

Screenshots follow your GitHub theme (light / dark).

## Run

```powershell
pip install -e .
python -m msgvalidator                      # UI in browser
python -m msgvalidator check invoice.edi    # text report
.\build.ps1                                 # -> dist\MsgValidator.exe (pip install -e .[dev])
```

License: AGPL-3.0
