"""What to do after the user says they acted: steps by scam type and by what they did."""

import json
import re
from itertools import combinations
from pathlib import Path
from typing import Any

import pytest

from app.complaints.data import load_followups
from app.data import load_templates
from app.pipeline.playbooks import (
    BANK_FIRST_SITUATIONS,
    Playbooks,
    build_playbook,
    load_playbooks,
    parse_playbooks,
)
from app.schemas import ScamType

DATA = Path(__file__).resolve().parents[1] / "app" / "data"
COVERED = (ScamType.OTP, ScamType.BNK, ScamType.IMP, ScamType.APK)
WHATSAPP = "Hi, send me the WhatsApp code you just got by SMS."
ENGLISH = load_templates("en")


def raw() -> dict[str, Any]:
    return json.loads((DATA / "playbooks.json").read_text(encoding="utf-8"))


def acted_keys(scam: ScamType) -> list[str]:
    f = load_followups()
    return [k for k in f.by_type[scam.value] if k in f.acted_keys]


def plan(scam: ScamType, *said: str, text: str = "", lang: str = "en"):
    book = build_playbook(scam, text, lang)  # type: ignore[arg-type]
    assert book is not None
    return next(p for p in book.plans if set(p.when) == set(said))


# --- The data file -----------------------------------------------------------------------------


def test_the_four_scam_types_are_covered() -> None:
    assert set(load_playbooks().by_type) == {s.value for s in COVERED}


@pytest.mark.parametrize("scam", COVERED)
def test_every_acted_answer_of_a_covered_type_has_steps(scam: ScamType) -> None:
    assert set(load_playbooks().by_type[scam.value]) == set(acted_keys(scam))


def test_every_step_and_banner_has_english_wording() -> None:
    books = load_playbooks()
    for key in books.steps:
        assert ENGLISH.get(f"step.{key}.title", "").strip(), key
        assert ENGLISH.get(f"step.{key}.body", "").strip(), key
    for key in ("open", "urgent.title", "urgent.sub", "calm.title", "calm.sub"):
        assert ENGLISH.get(f"playbook.{key}", "").strip(), key


def test_step_wording_never_calls_anything_safe_or_names_a_contact() -> None:
    for key, value in ENGLISH.items():
        if key.startswith(("step.", "playbook.")):
            assert not re.search(r"\bsafe\b", value, re.I), key
            assert not re.search(r"\d{3}|@|https?://|www\.", value), key


def test_every_step_in_the_file_is_used() -> None:
    books = load_playbooks()
    used = {
        k
        for situations in books.by_type.values()
        for s in situations.values()
        for k in (*s.steps, *(k for v in s.variants.values() for k in v))
    }
    assert used == set(books.steps)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda r: r["by_type"].update(XYZ=r["by_type"]["OTP"]), "unknown scam type"),
        (lambda r: r["by_type"]["OTP"].pop("sent_money"), "sent_money"),
        (lambda r: r["by_type"]["OTP"]["sent_money"]["steps"].append("nope"), "unknown step"),
        (lambda r: r["by_type"]["OTP"]["sent_money"].update(steps=[]), "no steps"),
        (lambda r: r["steps"]["report"].update(action="email"), "action"),
        (
            lambda r: r["by_type"]["OTP"]["sent_money"].update(steps=["keep_evidence", "report"]),
            "bank",
        ),
        (
            lambda r: r["by_type"]["OTP"]["shared_code"]["variants"].update(telegram=["report"]),
            "unknown variant",
        ),
        (lambda r: r["priority"].remove("sent_money"), "priority"),
        (lambda r: r["steps"]["report"].update(note="call 0112345678"), "contact details"),
    ],
)
def test_a_bad_file_is_refused(change: Any, message: str) -> None:
    data = raw()
    change(data)
    with pytest.raises(ValueError, match=message):
        parse_playbooks(data)


def test_the_real_file_parses() -> None:
    assert isinstance(parse_playbooks(raw()), Playbooks)


# --- The plans the app gets --------------------------------------------------------------------


@pytest.mark.parametrize("scam", COVERED)
def test_there_is_one_plan_for_every_combination_of_answers(scam: ScamType) -> None:
    keys = acted_keys(scam)
    book = build_playbook(scam, "", "en")
    assert book is not None
    want = {frozenset(c) for n in range(1, len(keys) + 1) for c in combinations(keys, n)}
    assert {frozenset(p.when) for p in book.plans} == want
    assert len(book.plans) == len(want)


@pytest.mark.parametrize("scam", COVERED)
@pytest.mark.parametrize("text", ["", WHATSAPP])
def test_the_bank_is_the_first_step_when_money_or_credentials_are_involved(
    scam: ScamType, text: str
) -> None:
    """Constitution IV: whatever the scam type."""
    book = build_playbook(scam, text, "en")
    assert book is not None
    for p in book.plans:
        if set(p.when) & set(BANK_FIRST_SITUATIONS):
            assert p.steps[0].action == "call_bank", (scam, p.when)


@pytest.mark.parametrize("scam", COVERED)
@pytest.mark.parametrize("text", ["", WHATSAPP])
def test_no_plan_repeats_a_step_or_asks_for_two_bank_calls(scam: ScamType, text: str) -> None:
    book = build_playbook(scam, text, "en")
    assert book is not None
    for p in book.plans:
        keys = [s.key for s in p.steps]
        assert len(keys) == len(set(keys)), p.when
        assert [s.action for s in p.steps].count("call_bank") <= 1, p.when
        assert [s.action for s in p.steps].count("report") <= 1, p.when


@pytest.mark.parametrize("scam", COVERED)
def test_the_report_step_comes_last(scam: ScamType) -> None:
    book = build_playbook(scam, "", "en")
    assert book is not None
    for p in book.plans:
        actions = [s.action for s in p.steps]
        if "report" in actions:
            assert actions[-1] == "report", p.when


def test_steps_differ_by_scam_type_and_by_what_the_user_did() -> None:
    whatsapp = [s.key for s in plan(ScamType.OTP, "shared_code", text=WHATSAPP).steps]
    bank_link = [s.key for s in plan(ScamType.BNK, "shared_code").steps]
    installed = [s.key for s in plan(ScamType.APK, "installed_app").steps]
    assert "whatsapp_reregister" in whatsapp and "whatsapp_reregister" not in bank_link
    assert "change_bank_password" in bank_link and "change_bank_password" not in whatsapp
    assert installed[:2] == ["flight_mode", "uninstall_app"]
    assert [s.key for s in plan(ScamType.BNK, "sent_money").steps] != bank_link


def test_whatsapp_steps_only_when_the_message_names_whatsapp() -> None:
    other = [s.key for s in plan(ScamType.OTP, "shared_code", text="Send me the code").steps]
    named = [s.key for s in plan(ScamType.OTP, "shared_code", text="WHATS APP code please").steps]
    assert "whatsapp_reregister" not in other and "recover_account" in other
    assert "whatsapp_reregister" in named and "recover_account" not in named


def test_only_opening_the_link_is_calm_and_anything_more_is_urgent() -> None:
    opened = plan(ScamType.BNK, "opened_link")
    assert opened.urgent is False
    assert opened.title == ENGLISH["playbook.calm.title"]
    assert all(s.action is None for s in opened.steps)
    both = plan(ScamType.BNK, "opened_link", "shared_code")
    assert both.urgent is True and both.title == ENGLISH["playbook.urgent.title"]
    # Opening the link adds nothing once a code was shared.
    assert [s.key for s in both.steps] == [s.key for s in plan(ScamType.BNK, "shared_code").steps]


def test_answers_combine_with_the_bank_call_first_and_once() -> None:
    steps = [s.key for s in plan(ScamType.APK, "installed_app", "sent_money").steps]
    assert steps[0] == "stop_payment"
    assert "flight_mode" in steps and "uninstall_app" in steps
    assert "bank_after_app" not in steps and steps[-1] == "report"


def test_step_text_comes_from_the_templates() -> None:
    book = build_playbook(ScamType.OTP, WHATSAPP, "en")
    assert book is not None and book.open_label == ENGLISH["playbook.open"]
    for p in book.plans:
        for s in p.steps:
            assert s.title == ENGLISH[f"step.{s.key}.title"]
            assert s.body == ENGLISH[f"step.{s.key}.body"]


def test_scam_types_without_a_playbook_get_none() -> None:
    assert build_playbook(ScamType.JOB, "", "en") is None
    assert build_playbook(ScamType.OK, "", "en") is None


@pytest.mark.parametrize("lang", ["si", "ta"])
def test_a_language_gets_the_steps_only_once_all_of_them_are_translated(lang: str) -> None:
    """No English steps on a Sinhala or Tamil screen: the app keeps its general screen instead."""
    own = {
        k
        for k in json.loads((DATA / "templates" / f"{lang}.json").read_text(encoding="utf-8"))
        if not k.startswith("_")
    }
    needed = {k for k in ENGLISH if k.startswith(("step.", "playbook."))}
    book = build_playbook(ScamType.OTP, WHATSAPP, lang)  # type: ignore[arg-type]
    if needed <= own:
        assert book is not None
        native = load_templates(lang)
        assert all(s.title == native[f"step.{s.key}.title"] for p in book.plans for s in p.steps)
    else:
        assert book is None
