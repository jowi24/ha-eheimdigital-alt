"""Tests for the translation files."""

from pathlib import Path

import pytest

TRANSLATIONS = (
    Path(__file__).parents[1]
    / "custom_components"
    / "eheimdigital_alt"
    / "translations"
)


@pytest.mark.parametrize(
    "path", sorted(TRANSLATIONS.glob("*.json")), ids=lambda path: path.name
)
def test_no_key_references(path: Path) -> None:
    """Home Assistant shows references as they are in custom integrations."""
    assert "[%key:" not in path.read_text(encoding="utf-8")
