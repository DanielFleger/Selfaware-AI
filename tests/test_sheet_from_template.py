"""sheet_from_template.panel: the advice carries its short label (data-rat) only when the point names one.
blatt-pruefen.py (dd-portal-2026) stops every sheet dated 05.12.2026 or later whose advice has no label (seen 11.12.2026)."""

from selfaware.tools.analysis.sheet_from_template import panel


def test_advice_gets_label():
    html = panel(1, {"titel": "T", "html": "<p>x</p>", "rat": "R", "marke": "ansehen"})
    assert '<p class="rat" data-rat="ansehen"><b>Mein Rat:</b> R</p>' in html


def test_no_label_no_attribute():
    html = panel(2, {"titel": "T", "html": "<p>x</p>", "rat": "R"})
    assert '<p class="rat"><b>Mein Rat:</b> R</p>' in html
    assert "data-rat" not in html
