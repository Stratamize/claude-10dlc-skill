"""Tests for twilio_api.py. All HTTP is faked; nothing reaches Twilio."""
import json
import pathlib
import sys
import urllib.parse

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "sms-10dlc" / "scripts"
EXAMPLE = ROOT / "skills" / "sms-10dlc" / "examples" / "sample-business" / "business.json"
sys.path.insert(0, str(SCRIPTS))

import render  # noqa: E402
import twilio_api as api  # noqa: E402

AC = "AC" + "a" * 32
SECRET = "super-secret-token-value"


class Fake:
    """Routes (METHOD, url-without-query) to canned JSON; records every call."""

    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def __call__(self, method, url, headers, body):
        base = url.split("?")[0]
        self.calls.append((method, base, body.decode() if body else ""))
        for (m, prefix), resp in self.routes.items():
            if m == method and base == prefix:
                status, payload = resp if isinstance(resp, tuple) else (200, resp)
                return status, json.dumps(payload).encode()
        return 404, json.dumps({"code": 20404, "message": f"not found {base}"}).encode()

    def posts(self):
        return [c for c in self.calls if c[0] == "POST"]


ACCOUNT = f"https://api.twilio.com/2010-04-01/Accounts/{AC}.json"
PROFILES = "https://trusthub.twilio.com/v1/CustomerProfiles"
PRODUCTS = "https://trusthub.twilio.com/v1/TrustProducts"
BRANDS = "https://messaging.twilio.com/v1/a2p/BrandRegistrations"
SERVICES = "https://messaging.twilio.com/v1/Services"
NUMBERS = f"https://api.twilio.com/2010-04-01/Accounts/{AC}/IncomingPhoneNumbers.json"


def base_routes(over=None):
    r = {
        ("GET", ACCOUNT): {"sid": AC, "type": "Full", "status": "active"},
        ("GET", PROFILES): {"results": [{"sid": "BU" + "1" * 32, "status": "twilio-approved", "policy_sid": "RN" + "9" * 32}], "meta": {}},
        ("GET", PRODUCTS): {"results": [], "meta": {}},
        ("GET", BRANDS): {"data": [], "meta": {}},
        ("GET", SERVICES): {"services": [], "meta": {}},
        ("GET", NUMBERS): {"incoming_phone_numbers": []},
    }
    r.update(over or {})
    return r


def biz():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def client(fake):
    return api.Client(AC, AC, SECRET, transport=fake)


def test_creds_from_env_prefers_api_key_and_never_leaks():
    env = {"TWILIO_ACCOUNT_SID": AC, "TWILIO_API_KEY_SID": "SK" + "b" * 32, "TWILIO_API_KEY_SECRET": SECRET, "TWILIO_AUTH_TOKEN": "x"}
    sid, user, pw = api.creds_from_env(env)
    assert (sid, user, pw) == (AC, "SK" + "b" * 32, SECRET)
    with pytest.raises(api.MissingCreds) as e:
        api.creds_from_env({"TWILIO_ACCOUNT_SID": AC})
    assert "TWILIO_AUTH_TOKEN" in str(e.value) and SECRET not in str(e.value)


def test_mask_hides_middle_of_sid():
    assert api.mask(AC) == "AC...aaaa"


def test_doctor_stops_on_trial_account_without_writes():
    fake = Fake(base_routes({("GET", ACCOUNT): {"sid": AC, "type": "Trial"}}))
    report = api.doctor(client(fake), biz(), {})
    assert report["next"] == "upgrade"
    assert fake.posts() == []


def test_doctor_points_to_console_profile_when_none():
    fake = Fake(base_routes({("GET", PROFILES): {"results": [], "meta": {}}}))
    report = api.doctor(client(fake), biz(), {})
    assert report["next"] == "customer-profile"


def test_doctor_next_is_trust_product_when_profile_approved():
    report = api.doctor(client(Fake(base_routes())), biz(), {})
    assert report["next"] == "trust-product"


def test_brand_without_approve_makes_no_post_and_shows_fee(capsys):
    routes = base_routes({("GET", PRODUCTS): {"results": [{"sid": "BU" + "2" * 32, "status": "twilio-approved", "policy_sid": api.A2P_POLICY}], "meta": {}}})
    fake = Fake(routes)
    rc = api.step_brand(client(fake), biz(), {}, approve=False)
    out = capsys.readouterr().out
    assert rc == api.NEEDS_APPROVAL
    assert "$4.50" in out
    assert fake.posts() == []


def test_brand_with_approve_posts_lvs_payload_once():
    routes = base_routes({
        ("GET", PRODUCTS): {"results": [{"sid": "BU" + "2" * 32, "status": "twilio-approved", "policy_sid": api.A2P_POLICY}], "meta": {}},
        ("POST", BRANDS): (201, {"sid": "BN" + "3" * 32, "status": "PENDING"}),
    })
    fake = Fake(routes)
    state = {}
    rc = api.step_brand(client(fake), biz(), state, approve=True)
    assert rc == api.OK
    posts = fake.posts()
    assert len(posts) == 1
    form = urllib.parse.parse_qs(posts[0][2])
    assert form["BrandType"] == ["STANDARD"]
    assert form["SkipAutomaticSecVet"] == ["true"]
    assert "Mock" not in form
    assert state["brand_sid"] == "BN" + "3" * 32


def test_brand_refuses_duplicate():
    routes = base_routes({
        ("GET", PRODUCTS): {"results": [{"sid": "BU" + "2" * 32, "status": "twilio-approved", "policy_sid": api.A2P_POLICY}], "meta": {}},
        ("GET", BRANDS): {"data": [{"sid": "BN" + "4" * 32, "status": "FAILED"}], "meta": {}},
    })
    fake = Fake(routes)
    rc = api.step_brand(client(fake), biz(), {}, approve=True)
    assert rc == api.BLOCKED
    assert fake.posts() == []


def test_brand_blocked_until_trust_product_approved():
    routes = base_routes({("GET", PRODUCTS): {"results": [{"sid": "BU" + "2" * 32, "status": "pending-review", "policy_sid": api.A2P_POLICY}], "meta": {}}})
    fake = Fake(routes)
    assert api.step_brand(client(fake), biz(), {}, approve=True) == api.BLOCKED
    assert fake.posts() == []


def test_campaign_payload_has_repeated_samples_and_urls(tmp_path):
    b = biz()
    render.render_all(b, tmp_path)
    campaign = json.loads((tmp_path / "campaign.json").read_text(encoding="utf-8"))
    mg = "MG" + "5" * 32
    usa2p = f"{SERVICES}/{mg}/Compliance/Usa2p"
    routes = base_routes({
        ("GET", BRANDS): {"data": [{"sid": "BN" + "3" * 32, "status": "APPROVED"}], "meta": {}},
        ("GET", SERVICES): {"services": [{"sid": mg, "friendly_name": b["program_name"]}], "meta": {}},
        ("GET", f"{SERVICES}/{mg}/PhoneNumbers"): {"phone_numbers": [{"sid": "PN" + "6" * 32}], "meta": {}},
        ("GET", usa2p): {"compliance": [], "meta": {}},
        ("POST", usa2p): (201, {"sid": "QE" + "7" * 32, "campaign_status": "PENDING"}),
    })
    fake = Fake(routes)
    state = {}
    assert api.step_campaign(client(fake), b, state, campaign, approve=True) == api.OK
    form = urllib.parse.parse_qs(fake.posts()[0][2])
    assert len(form["MessageSamples"]) == len(campaign["message_samples"])
    assert form["PrivacyPolicyUrl"] == [b["privacy_url"]]
    assert form["TermsAndConditionsUrl"] == [b["terms_url"]]
    assert form["UsAppToPersonUsecase"] == [campaign["use_case"]]
    assert state["campaign_sid"].startswith("QE")


def test_campaign_blocked_when_service_has_no_number(tmp_path):
    b = biz()
    render.render_all(b, tmp_path)
    campaign = json.loads((tmp_path / "campaign.json").read_text(encoding="utf-8"))
    mg = "MG" + "5" * 32
    routes = base_routes({
        ("GET", BRANDS): {"data": [{"sid": "BN" + "3" * 32, "status": "APPROVED"}], "meta": {}},
        ("GET", SERVICES): {"services": [{"sid": mg, "friendly_name": b["program_name"]}], "meta": {}},
        ("GET", f"{SERVICES}/{mg}/PhoneNumbers"): {"phone_numbers": [], "meta": {}},
    })
    fake = Fake(routes)
    assert api.step_campaign(client(fake), b, {}, campaign, approve=True) == api.BLOCKED
    assert fake.posts() == []


def test_service_reuses_existing_by_name():
    b = biz()
    mg = "MG" + "8" * 32
    fake = Fake(base_routes({("GET", SERVICES): {"services": [{"sid": mg, "friendly_name": b["program_name"]}], "meta": {}}}))
    state = {}
    assert api.step_service(client(fake), b, state, approve=True) == api.OK
    assert fake.posts() == []
    assert state["service_sid"] == mg


def test_twilio_error_is_reported_without_secret(capsys):
    fake = Fake(base_routes({("GET", ACCOUNT): (401, {"code": 20003, "message": "Authenticate"})}))
    with pytest.raises(api.TwilioError) as e:
        api.doctor(client(fake), biz(), {})
    assert e.value.code == 20003
    assert SECRET not in str(e.value)
