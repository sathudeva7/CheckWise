import json
import re
from pathlib import Path

from app.data import load_directory, load_scam_types, load_templates
from app.pipeline.analyse import load_system_prompt
from app.schemas import ScamType

TEMPLATES = Path(__file__).resolve().parents[1] / "app" / "data" / "templates"


def test_every_contact_has_a_source() -> None:
    for c in load_directory(require_verified=False):
        assert c.source.startswith("https://"), c.id


def test_production_shows_only_verified_contacts() -> None:
    assert all(c.verified_on for c in load_directory(require_verified=True))


def test_templates_never_contain_phone_numbers() -> None:
    for path in TEMPLATES.glob("*.json"):
        for key, value in json.loads(path.read_text()).items():
            assert not re.search(r"\d{3}", value), (
                f"{path.name}:{key} has digits; use directory.json"
            )


def test_translations_only_use_english_keys() -> None:
    english = set(json.loads((TEMPLATES / "en.json").read_text()))
    for lang in ("si", "ta"):
        keys = {
            k for k in json.loads((TEMPLATES / f"{lang}.json").read_text()) if not k.startswith("_")
        }
        assert keys <= english, f"{lang}.json has keys en.json does not"
        assert set(load_templates(lang)) >= {k for k in english if not k.startswith("_")}


def test_scam_types_match_schema_and_prompt() -> None:
    codes = {t["code"] for t in load_scam_types()}
    assert codes == {s.value for s in ScamType}
    prompt = load_system_prompt()
    for code in codes:
        assert f"| {code} |" in prompt


def test_every_rule_and_enrichment_signal_has_a_flag_template() -> None:
    from app.pipeline.guard import ENRICHMENT_FLAG_KEYS
    from app.pipeline.rules import RULES

    english = json.loads((TEMPLATES / "en.json").read_text())
    for key in [r.id for r in RULES] + list(ENRICHMENT_FLAG_KEYS):
        assert f"flag.{key}" in english, f"missing flag.{key} in en.json"
    assert "bank_note" in english


def test_every_scam_type_has_a_plain_name() -> None:
    english = json.loads((TEMPLATES / "en.json").read_text())
    for code in [s.value for s in ScamType] + ["unknown"]:
        assert f"type.{code}" in english
