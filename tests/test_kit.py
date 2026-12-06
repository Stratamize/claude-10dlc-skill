"""Tests for the sms-10dlc render and check scripts (stdlib + pytest only)."""
import copy
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "sms-10dlc"
SCRIPTS = SKILL / "scripts"
EXAMPLE = SKILL / "examples" / "sample-business" / "business.json"

sys.path.insert(0, str(SCRIPTS))

import check  # noqa: E402
import render  # noqa: E402


def load_example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def build(tmp_path, business=None):
    out = tmp_path / "out"
    render.render_all(business or load_example(), out)
    return out


def test_render_writes_pages_and_campaign(tmp_path):
    out = build(tmp_path)
    for rel in ["sms/index.html", "sms/terms.html", "privacy/index.html", "campaign.json", "campaign.md", "preview/phone.html"]:
        assert (out / rel).is_file(), rel
    signup = (out / "sms/index.html").read_text(encoding="utf-8")
    assert "Sample Home Services" in signup
    assert "{{" not in signup


def test_render_escapes_html(tmp_path):
    biz = load_example()
    biz["business_name"] = "Tom & Jerry <Plumbing>"
    out = build(tmp_path, biz)
    signup = (out / "sms/index.html").read_text(encoding="utf-8")
    assert "Tom &amp; Jerry &lt;Plumbing&gt;" in signup
    assert "<Plumbing>" not in signup


def test_marketing_box_only_when_enabled(tmp_path):
    biz = load_example()
    biz["marketing"]["enabled"] = False
    out = build(tmp_path, biz)
    signup = (out / "sms/index.html").read_text(encoding="utf-8")
    assert "promotional" not in signup.lower()
    campaign = json.loads((out / "campaign.json").read_text(encoding="utf-8"))
    assert all("offer" not in s.lower() for s in campaign["message_samples"])


def test_check_passes_on_rendered_example(tmp_path):
    out = build(tmp_path)
    report = check.check_dir(out, load_example())
    assert report["failures"] == [], report["failures"]


def test_check_flags_prechecked_box(tmp_path):
    out = build(tmp_path)
    page = out / "sms/index.html"
    page.write_text(page.read_text(encoding="utf-8").replace('type="checkbox"', 'type="checkbox" checked'), encoding="utf-8")
    report = check.check_dir(out, load_example())
    assert any("pre-checked" in f for f in report["failures"])


def test_check_flags_missing_rates_disclosure(tmp_path):
    out = build(tmp_path)
    page = out / "sms/terms.html"
    page.write_text(page.read_text(encoding="utf-8").replace("Message and data rates may apply", "x"), encoding="utf-8")
    report = check.check_dir(out, load_example())
    assert any("terms" in f and "rates" in f for f in report["failures"])


def test_check_flags_shortener_and_sample_count():
    campaign = {
        "description": "x" * 60,
        "message_flow": "y" * 60,
        "message_samples": ["Sample Home Services: see https://bit.ly/abc Reply STOP to opt out"],
    }
    fails = check.check_campaign(campaign, load_example())
    assert any("shortener" in f for f in fails)
    assert any("2-5 samples" in f for f in fails)


def test_check_flags_sample_without_brand():
    biz = load_example()
    campaign = {
        "description": "x" * 60,
        "message_flow": "y" * 60,
        "message_samples": ["Your appointment is tomorrow. Reply STOP to opt out.", "Sample Home Services: job done."],
    }
    fails = check.check_campaign(campaign, biz)
    assert any("brand name" in f for f in fails)


def test_validate_business_rejects_free_mail_and_missing_fields():
    biz = copy.deepcopy(load_example())
    biz["support_email"] = "owner@gmail.com"
    del biz["privacy_url"]
    errors = render.validate_business(biz)
    assert any("privacy_url" in e for e in errors)
    assert any("gmail.com" in e for e in errors)


def test_cli_exit_codes(tmp_path):
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, str(SCRIPTS / "render.py"), str(EXAMPLE), str(out)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    c = subprocess.run([sys.executable, str(SCRIPTS / "check.py"), str(out), str(EXAMPLE)], capture_output=True, text=True)
    assert c.returncode == 0, c.stdout + c.stderr
    (out / "sms/index.html").write_text("<html>empty</html>", encoding="utf-8")
    c2 = subprocess.run([sys.executable, str(SCRIPTS / "check.py"), str(out), str(EXAMPLE)], capture_output=True, text=True)
    assert c2.returncode == 1
