"""Presentation checks only; headless Streamlit does not compute browser CSS."""
import tomllib
from pathlib import Path

import pytest

import app
from tests.test_conversation_flow import proposal, ui


def test_light_theme_configuration_matches_brand():
    theme = tomllib.loads(Path(".streamlit/config.toml").read_text())["theme"]
    assert theme["base"] == "light"
    assert theme["primaryColor"] == app.DNA_PINK
    assert theme["backgroundColor"] == app.DNA_CANVAS
    assert theme["secondaryBackgroundColor"] == "#FFFFFF"
    assert theme["textColor"] == app.DNA_DARK


@pytest.mark.parametrize("language", ["en", "fi", "sv"])
def test_shared_css_and_final_content_remain_readable_in_markup(monkeypatch, language):
    result = proposal(primary_action="contact_operator_support", risk_level="critical", urgency="immediate")
    at = ui(monkeypatch, lambda *args: (result, "Safety Rules Fallback"))
    at.session_state.case["language"] = language
    at.run()
    assert not at.exception
    text = " ".join(item.value for item in at.markdown)
    assert "color-scheme: light" in text
    assert "prefers-color-scheme: dark" in text
    assert "white-space: normal" in text
    assert "overflow-wrap: anywhere" in text
    assert '.stLinkButton' in text
    assert 'stFormSubmitButton' in text
    assert "#B91C1C" in text
    assert "No real support agent has been contacted" in text
    assert "#20141D" not in text
    assert "#D1D5DB" not in text


def test_primary_white_text_has_sufficient_contrast():
    # Verify actual brand colors, including risk badges, against white labels.
    def luminance(color):
        rgb = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
        return sum(a * b for a, b in zip(linear, (0.2126, 0.7152, 0.0722)))
    for color in (app.DNA_PINK, app.DNA_PINK_HOVER, *app.RISK_COLOURS.values()):
        assert 1.05 / (luminance(color) + 0.05) >= 4.5
