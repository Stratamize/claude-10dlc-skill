"""Tests for the service-business quote flow: quote form, message library,
playbook, campaign samples and send.py."""
import json
import pathlib
import sys
import urllib.parse

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "sms-10dlc" / "scripts"
EXAMPLE = ROOT / "skills" / "sms-10dlc" / "examples" / "sample-business" / "business.json"
sys.path.insert(0, str(SCRIPTS))

import check  # noqa: E402
import render  # noqa: E402
import send  # noqa: E402

AC = "AC" + "a" * 32
MG = "MG" + "c" * 32


def biz():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def test_quote_page_lists_every_service_unchecked(tmp_path):
    render.render_all(biz(), tmp_path)
    page = (tmp_path / "quote/index.html").read_text(encoding="utf-8")
    for s in biz()["services"]:
        assert s["name"].lower() in page.lower()
        assert f'value="{s["id"]}"' in page
    assert " checked" not in page
    assert "Msg &amp; data rates may apply" in page
    assert check.check_quote(page, biz()) == []


def test_quote_check_flags_required_sms_consent(tmp_path):
    render.render_all(biz(), tmp_path)
    page = (tmp_path / "quote/index.html").read_text(encoding="utf-8")
    bad = page.replace('name="sms_consent"', 'name="sms_consent" required')
    assert any("optional" in f for f in check.check_quote(bad, biz()))


def test_message_library_has_events_per_service():
    lib = render.build_messages(biz())
    ids = [e["id"] for e in lib["events"]]
    for needed in ["quote_received", "questions", "quote_ready", "follow_up", "booked", "reminder", "on_the_way", "job_done", "promo"]:
        assert needed in ids
    questions = next(e for e in lib["events"] if e["id"] == "questions")
    assert set(questions["by_service"]) == {s["id"] for s in biz()["services"]}
    ac = questions["by_service"]["ac-repair"]
    assert "AC repair" in ac and "brand and age" in ac
    for e in lib["events"]:
        for text in e["by_service"].values():
            assert text.startswith("Sample Home Services:")


def test_promo_only_with_marketing():
    b = biz()
    b["marketing"]["enabled"] = False
    ids = [e["id"] for e in render.build_messages(b)["events"]]
    assert "promo" not in ids


def test_every_message_fits_two_segments_with_sample_values():
    lib = render.build_messages(biz())
    assert check.check_messages(lib, biz()) == []


def test_campaign_samples_cover_quote_flow_and_link():
    c = render.build_campaign(biz())
    assert 2 <= len(c["message_samples"]) <= 5
    joined = " ".join(c["message_samples"])
    assert "quote" in joined.lower()
    assert "{" not in joined  # runtime variables shown as [brackets]
    assert c["has_embedded_links"] is True  # review link is sent
    assert "https://example.com/review" in joined
    assert "example.com/quote" in c["message_flow"]
    assert check.check_campaign(c, biz()) == []


def test_playbook_page_rendered(tmp_path):
    render.render_all(biz(), tmp_path)
    page = (tmp_path / "messages/index.html").read_text(encoding="utf-8")
    assert "Quote received" in page and "Reminder" in page and "AC repair" in page


def test_full_check_passes_with_services(tmp_path):
    render.render_all(biz(), tmp_path)
    report = check.check_dir(tmp_path, biz())
    assert report["failures"] == [], report["failures"]


# ---- send.py -------------------------------------------------------------

def consent_file(tmp_path, rows):
    p = tmp_path / "consent.csv"
    lines = ["phone,transactional,marketing,opted_in_at,source,opted_out_at"] + rows
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def test_compose_fills_variables_and_rejects_missing():
    text = send.compose(biz(), "quote_ready", "ac-repair", {"first_name": "Ann", "quote_amount": "$240"})
    assert "$240" in text and "AC repair" in text
    with pytest.raises(send.SendError, match="quote_amount"):
        send.compose(biz(), "quote_ready", "ac-repair", {"first_name": "Ann"})


def test_consent_required_and_opt_out_respected(tmp_path):
    p = consent_file(tmp_path, [
        "+15555550100,yes,no,2026-12-01T10:00:00Z,quote form,",
        "+15555550101,yes,yes,2026-12-01T10:00:00Z,quote form,2026-12-02T09:00:00Z",
    ])
    send.require_consent(p, "+15555550100", marketing=False)
    with pytest.raises(send.SendError, match="marketing"):
        send.require_consent(p, "+15555550100", marketing=True)
    with pytest.raises(send.SendError, match="opted out"):
        send.require_consent(p, "+15555550101", marketing=False)
    with pytest.raises(send.SendError, match="no consent"):
        send.require_consent(p, "+15555550199", marketing=False)


def test_send_posts_to_messaging_service_with_schedule():
    calls = []

    def fake(method, url, headers, body):
        calls.append((method, url, body.decode()))
        return 201, json.dumps({"sid": "SM" + "d" * 32, "status": "scheduled"}).encode()

    import twilio_api
    client = twilio_api.Client(AC, AC, "secret", transport=fake)
    sid = send.send(client, MG, "+15555550100", "Sample Home Services: hi. Reply STOP to opt out.", send_at="2026-12-08T15:00:00Z")
    assert sid.startswith("SM")
    method, url, body = calls[0]
    form = urllib.parse.parse_qs(body)
    assert url.endswith(f"/Accounts/{AC}/Messages.json")
    assert form["MessagingServiceSid"] == [MG]
    assert form["ScheduleType"] == ["fixed"] and form["SendAt"] == ["2026-12-08T15:00:00Z"]
    assert "From" not in form


def test_send_at_window_validated():
    import datetime as dt
    now = dt.datetime(2026, 12, 5, 12, 0, tzinfo=dt.timezone.utc)
    send.validate_send_at("2026-12-05T12:20:00Z", now)
    with pytest.raises(send.SendError, match="15 minutes"):
        send.validate_send_at("2026-12-05T12:05:00Z", now)
    with pytest.raises(send.SendError, match="35 days"):
        send.validate_send_at("2027-02-01T12:00:00Z", now)
