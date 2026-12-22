from msgvalidator.ui import schemas_page


def test_countries_load_and_render():
    cs = schemas_page.countries()
    assert [c["code"] for c in cs][:2] == ["sk", "de"]
    for c in cs:
        for lang in ("cs", "en"):
            out = schemas_page.body(lang, c["code"])
            for s in c["sections"]:
                for f in s["flows"]:
                    assert str(f["code"]) in out


def test_unknown_country_falls_back_to_first():
    assert "Slovensko" in schemas_page.body("cs", "zz")


def test_text_is_escaped():
    assert "<b>" in schemas_page._md("**a** <script>") and "<script>" not in schemas_page._md("<script>")
