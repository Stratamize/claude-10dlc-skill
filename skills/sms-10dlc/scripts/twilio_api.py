#!/usr/bin/env python3
"""Run the Twilio A2P 10DLC registration through the Twilio REST API.

Credentials come ONLY from environment variables, injected by your secrets
manager (never typed into chat, never stored in business.json):
    TWILIO_ACCOUNT_SID                       required
    TWILIO_API_KEY_SID + TWILIO_API_KEY_SECRET   preferred
    TWILIO_AUTH_TOKEN                        fallback
The script never prints a credential and masks every Twilio SID it prints.

Usage:
    python twilio_api.py doctor  <business.json>               read-only: where are we, what is next
    python twilio_api.py status  <business.json>               read-only: brand and campaign status
    python twilio_api.py trust-product <business.json> [--approve]   free
    python twilio_api.py brand   <business.json> [--approve]   $4.50 Low-Volume / $46 Standard
    python twilio_api.py service <business.json> [--approve]   free
    python twilio_api.py number  <business.json> [--approve]   about $1.15/month
    python twilio_api.py campaign <business.json> <campaign.json> [--approve]   $15 + monthly fee

Without --approve a step only prints what it would do and the fee.
State (SIDs only, never secrets) is kept in state.json next to business.json.
Exit codes: 0 ok, 1 blocked, 2 usage or credentials, 3 Twilio error, 4 needs approval.
"""
from __future__ import annotations

import base64
import json
import os
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request

OK, BLOCKED, USAGE, TWILIO_ERR, NEEDS_APPROVAL = 0, 1, 2, 3, 4
A2P_POLICY = "RNb0d4771c2c98518d916a3d4cd70a8f8b"  # A2P Messaging Trust Product policy (Twilio static value)
API = "https://api.twilio.com/2010-04-01"
TRUSTHUB = "https://trusthub.twilio.com/v1"
MESSAGING = "https://messaging.twilio.com/v1"
FEES = {
    "LOW_VOLUME_STANDARD": "$4.50 one-time brand registration (no secondary vetting)",
    "STANDARD": "$46.00 one-time ($4.50 registration + $41.50 secondary vetting)",
    "number": "about $1.15 per month for one local number",
    "campaign": "$15 one-time vetting (non-refundable) + monthly campaign fee ($1.50 Low Volume Mixed, $10 standard use cases)",
}


class MissingCreds(Exception):
    pass


class TwilioError(Exception):
    def __init__(self, status: int, code, message: str):
        super().__init__(f"Twilio HTTP {status} error {code}: {message}")
        self.status, self.code = status, code


def mask(sid: str) -> str:
    sid = str(sid or "")
    return f"{sid[:2]}...{sid[-4:]}" if len(sid) > 8 else "..."


def creds_from_env(env=None):
    env = os.environ if env is None else env
    sid = env.get("TWILIO_ACCOUNT_SID")
    if env.get("TWILIO_API_KEY_SID") and env.get("TWILIO_API_KEY_SECRET"):
        user, pw = env["TWILIO_API_KEY_SID"], env["TWILIO_API_KEY_SECRET"]
    else:
        user, pw = sid, env.get("TWILIO_AUTH_TOKEN")
    missing = [n for n, v in (("TWILIO_ACCOUNT_SID", sid),
                              ("TWILIO_API_KEY_SID + TWILIO_API_KEY_SECRET, or TWILIO_AUTH_TOKEN", pw)) if not v]
    if missing:
        raise MissingCreds("missing environment variables: " + "; ".join(missing)
                           + ". Load them from your secrets manager; never paste them into chat.")
    return sid, user, pw


def _urllib_transport(method, url, headers, body):
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310 - fixed Twilio https hosts
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


class Client:
    def __init__(self, account_sid, user, password, transport=None):
        self.account_sid = account_sid
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        self._headers = {"Authorization": f"Basic {token}", "Accept": "application/json",
                         "User-Agent": "sms-10dlc-skill/1.0"}
        self._transport = transport or _urllib_transport

    def __repr__(self):  # never show credentials, even in a traceback
        return f"Client(account={mask(self.account_sid)})"

    def request(self, method, url, data=None, query=None):
        if query:
            url = f"{url}?{urllib.parse.urlencode(query)}"
        body = None
        headers = dict(self._headers)
        if data is not None:
            body = urllib.parse.urlencode(data, doseq=True).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        status, raw = self._transport(method, url, headers, body)
        payload = json.loads(raw or b"{}")
        if status >= 400:
            raise TwilioError(status, payload.get("code"), str(payload.get("message", "")))
        return payload

    def get(self, url, **query):
        return self.request("GET", url, query=query or None)

    def post(self, url, data):
        return self.request("POST", url, data=data)

    def list(self, url, key=None, **query):
        page = self.get(url, PageSize=50, **query)
        items = page.get(key) if key else None
        if items is None:  # Twilio list keys differ by API; take the one list in the page
            items = next((v for k, v in page.items() if isinstance(v, list) and k != "meta"), [])
        return items

    # resource URLs
    def account_url(self):
        return f"{API}/Accounts/{self.account_sid}.json"

    def numbers_url(self):
        return f"{API}/Accounts/{self.account_sid}/IncomingPhoneNumbers.json"

    def messages_url(self):
        return f"{API}/Accounts/{self.account_sid}/Messages.json"


# ---- state ----------------------------------------------------------------

def load_state(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def save_state(path: pathlib.Path, state: dict) -> None:
    path.write_text(json.dumps(state, indent=2), encoding="utf-8")


# ---- lookups --------------------------------------------------------------

def approved_profile(c: Client):
    profiles = c.list(f"{TRUSTHUB}/CustomerProfiles", "results")
    approved = [p for p in profiles if p.get("status") == "twilio-approved"]
    return profiles, approved


def a2p_product(c: Client):
    products = [p for p in c.list(f"{TRUSTHUB}/TrustProducts", "results") if p.get("policy_sid") == A2P_POLICY]
    return products[0] if products else None


def find_service(c: Client, biz: dict):
    name = (biz.get("api") or {}).get("messaging_service_name") or biz["program_name"]
    matches = [s for s in c.list(f"{MESSAGING}/Services", "services") if s.get("friendly_name") == name]
    return name, matches


# ---- doctor ---------------------------------------------------------------

def doctor(c: Client, biz: dict, state: dict) -> dict:
    lines, nxt = [], None
    acct = c.get(c.account_url())
    lines.append(f"Account {mask(c.account_sid)}: type {acct.get('type')}, status {acct.get('status')}")
    if acct.get("type") == "Trial":
        return {"lines": lines + ["Trial accounts cannot register A2P 10DLC. Upgrade in the Console (owner pays)."],
                "next": "upgrade"}
    profiles, approved = approved_profile(c)
    lines.append(f"Customer profiles: {len(profiles)} ({len(approved)} approved)")
    if not approved:
        return {"lines": lines + ["Create the Primary Customer Profile in the Console (Trust Hub). "
                                  "Twilio does not allow it by API. See references/P2-twilio-profile.md."],
                "next": "customer-profile" if not profiles else "wait-customer-profile"}
    product = a2p_product(c)
    lines.append(f"A2P trust product: {mask(product['sid']) + ' ' + product.get('status', '') if product else 'none'}")
    if not product:
        return {"lines": lines, "next": "trust-product"}
    if product.get("status") != "twilio-approved":
        return {"lines": lines, "next": "wait-trust-product"}
    brands = c.list(f"{MESSAGING}/a2p/BrandRegistrations", "data")
    lines.append("Brands: " + (", ".join(f"{mask(b['sid'])} {b.get('status')}" for b in brands) or "none"))
    if not brands:
        return {"lines": lines, "next": "brand"}
    if brands[0].get("status") != "APPROVED":
        return {"lines": lines, "next": "wait-brand" if brands[0].get("status") != "FAILED" else "fix-brand"}
    name, services = find_service(c, biz)
    lines.append(f"Messaging Service '{name}': {', '.join(mask(s['sid']) for s in services) or 'none'}")
    if not services:
        return {"lines": lines, "next": "service"}
    mg = services[0]["sid"]
    numbers = c.list(f"{MESSAGING}/Services/{mg}/PhoneNumbers", "phone_numbers")
    lines.append(f"Numbers in service: {len(numbers)}")
    if not numbers:
        return {"lines": lines, "next": "number"}
    campaigns = c.list(f"{MESSAGING}/Services/{mg}/Compliance/Usa2p", "compliance")
    lines.append("Campaigns: " + (", ".join(f"{mask(x['sid'])} {x.get('campaign_status')}" for x in campaigns) or "none"))
    if not campaigns:
        return {"lines": lines, "next": "campaign"}
    status = campaigns[0].get("campaign_status")
    return {"lines": lines, "next": "done" if status == "VERIFIED" else ("fix-campaign" if status == "FAILED" else "wait-campaign")}


# ---- steps ----------------------------------------------------------------

def _gate(approve: bool, summary: list[str], fee: str) -> bool:
    print("Will do:")
    for s in summary:
        print(f"  - {s}")
    print(f"Fee: {fee}")
    if not approve:
        print("Not done. Show this to the business owner; re-run with --approve after a clear yes.")
    return approve


def step_trust_product(c: Client, biz: dict, state: dict, approve: bool) -> int:
    _, approved = approved_profile(c)
    if len(approved) != 1:
        print("Blocked: need exactly one approved Primary Customer Profile (Console, Trust Hub).")
        return BLOCKED
    if a2p_product(c):
        print("Blocked: an A2P trust product already exists; reuse it.")
        return BLOCKED
    api_cfg = biz.get("api") or {}
    email = api_cfg.get("brand_contact_email") or biz["support_email"]
    if not _gate(approve, [f"create A2P trust product for {biz['legal_name']}",
                           f"company type {api_cfg.get('company_type', 'private')}, brand contact {email}",
                           "attach the approved customer profile, evaluate, submit for review"], "free"):
        return NEEDS_APPROVAL
    product = c.post(f"{TRUSTHUB}/TrustProducts",
                     [("FriendlyName", f"{biz['business_name']} A2P"), ("Email", email), ("PolicySid", A2P_POLICY)])
    attrs = {"company_type": api_cfg.get("company_type", "private"), "brand_contact_email": email}
    for k in ("stock_exchange", "stock_ticker"):
        if api_cfg.get(k):
            attrs[k] = api_cfg[k]
    user = c.post(f"{TRUSTHUB}/EndUsers", [("Type", "us_a2p_messaging_profile_information"),
                                            ("FriendlyName", f"{biz['business_name']} A2P profile"),
                                            ("Attributes", json.dumps(attrs))])
    for obj in (user["sid"], approved[0]["sid"]):
        c.post(f"{TRUSTHUB}/TrustProducts/{product['sid']}/EntityAssignments", [("ObjectSid", obj)])
    ev = c.post(f"{TRUSTHUB}/TrustProducts/{product['sid']}/Evaluations", [("PolicySid", A2P_POLICY)])
    state["trust_product_sid"] = product["sid"]
    if ev.get("status") != "compliant":
        print(f"Evaluation {ev.get('status')}: fix these, then submit in the Console:")
        for r in ev.get("results", []):
            for bad in r.get("invalid", []) or []:
                print(f"  - {bad.get('friendly_name')}: {bad.get('failure_reason')}")
        return BLOCKED
    c.post(f"{TRUSTHUB}/TrustProducts/{product['sid']}", [("Status", "pending-review")])
    print(f"Trust product {mask(product['sid'])} submitted for review.")
    return OK


def step_brand(c: Client, biz: dict, state: dict, approve: bool) -> int:
    _, approved = approved_profile(c)
    product = a2p_product(c)
    if len(approved) != 1 or not product or product.get("status") != "twilio-approved":
        print("Blocked: wait until the customer profile and the A2P trust product are both twilio-approved.")
        return BLOCKED
    brands = c.list(f"{MESSAGING}/a2p/BrandRegistrations", "data")
    if brands:
        print(f"Blocked: brand {mask(brands[0]['sid'])} already exists ({brands[0].get('status')}). "
              "Never create a second brand; fix and resubmit the existing one.")
        return BLOCKED
    brand_type = (biz.get("api") or {}).get("brand_type", "LOW_VOLUME_STANDARD")
    if brand_type not in FEES:
        print("Blocked: api.brand_type must be LOW_VOLUME_STANDARD or STANDARD.")
        return BLOCKED
    if not _gate(approve, [f"register brand for {biz['legal_name']} as {brand_type}",
                           "data comes from the approved customer profile: check it against the IRS letter first"],
                 FEES[brand_type]):
        return NEEDS_APPROVAL
    data = [("CustomerProfileBundleSid", approved[0]["sid"]), ("A2PProfileBundleSid", product["sid"]),
            ("BrandType", "STANDARD")]
    if brand_type == "LOW_VOLUME_STANDARD":
        data.append(("SkipAutomaticSecVet", "true"))
    brand = c.post(f"{MESSAGING}/a2p/BrandRegistrations", data)
    state["brand_sid"] = brand["sid"]
    print(f"Brand {mask(brand['sid'])} created, status {brand.get('status')}. Do not create another.")
    return OK


def step_service(c: Client, biz: dict, state: dict, approve: bool) -> int:
    name, matches = find_service(c, biz)
    if len(matches) > 1:
        print(f"Blocked: {len(matches)} Messaging Services named '{name}'. Keep one, then re-run.")
        return BLOCKED
    if matches:
        state["service_sid"] = matches[0]["sid"]
        print(f"Reusing Messaging Service {mask(matches[0]['sid'])}.")
        return OK
    if not _gate(approve, [f"create Messaging Service '{name}'"], "free"):
        return NEEDS_APPROVAL
    svc = c.post(f"{MESSAGING}/Services", [("FriendlyName", name)])
    state["service_sid"] = svc["sid"]
    print(f"Messaging Service {mask(svc['sid'])} created. Turn on Advanced Opt-Out in the Console.")
    return OK


def step_number(c: Client, biz: dict, state: dict, approve: bool) -> int:
    name, matches = find_service(c, biz)
    if len(matches) != 1:
        print("Blocked: run the service step first.")
        return BLOCKED
    mg = matches[0]["sid"]
    if c.list(f"{MESSAGING}/Services/{mg}/PhoneNumbers", "phone_numbers"):
        print("Service already has a number. Nothing to buy.")
        return OK
    area = (biz.get("api") or {}).get("area_code")
    query = {"SmsEnabled": "true"}
    if area:
        query["AreaCode"] = area
    found = c.list(f"{API}/Accounts/{c.account_sid}/AvailablePhoneNumbers/US/Local.json", "available_phone_numbers", **query)
    if not found:
        print(f"Blocked: no SMS-capable local numbers found{' in area code ' + area if area else ''}.")
        return BLOCKED
    number = found[0]["phone_number"]
    if not _gate(approve, [f"buy {found[0].get('friendly_name', number)} and add it to '{name}'"], FEES["number"]):
        return NEEDS_APPROVAL
    bought = c.post(c.numbers_url(), [("PhoneNumber", number)])
    c.post(f"{MESSAGING}/Services/{mg}/PhoneNumbers", [("PhoneNumberSid", bought["sid"])])
    state["number_sid"] = bought["sid"]
    print(f"Bought {found[0].get('friendly_name', number)} and added it to the service.")
    return OK


def campaign_form(campaign: dict, brand_sid: str) -> list:
    b = lambda v: "true" if v else "false"  # noqa: E731
    data = [("BrandRegistrationSid", brand_sid), ("Description", campaign["description"]),
            ("MessageFlow", campaign["message_flow"]), ("UsAppToPersonUsecase", campaign["use_case"]),
            ("HasEmbeddedLinks", b(campaign["has_embedded_links"])), ("HasEmbeddedPhone", b(campaign["has_embedded_phone"])),
            ("SubscriberOptIn", b(campaign.get("subscriber_opt_in", True))), ("AgeGated", b(campaign.get("age_gated"))),
            ("DirectLending", b(campaign.get("direct_lending"))),
            ("OptInMessage", campaign["opt_in_message"]), ("OptOutMessage", campaign["opt_out_message"]),
            ("HelpMessage", campaign["help_message"]),
            ("PrivacyPolicyUrl", campaign["privacy_policy_url"]),
            ("TermsAndConditionsUrl", campaign["terms_and_conditions_url"])]
    data += [("MessageSamples", s) for s in campaign["message_samples"]]
    data += [("OptInKeywords", k) for k in campaign["opt_in_keywords"]]
    data += [("OptOutKeywords", k) for k in campaign["opt_out_keywords"]]
    data += [("HelpKeywords", k) for k in campaign["help_keywords"]]
    return data


def step_campaign(c: Client, biz: dict, state: dict, campaign: dict, approve: bool) -> int:
    brands = [x for x in c.list(f"{MESSAGING}/a2p/BrandRegistrations", "data") if x.get("status") == "APPROVED"]
    if not brands:
        print("Blocked: the brand must be APPROVED first.")
        return BLOCKED
    _, matches = find_service(c, biz)
    if len(matches) != 1:
        print("Blocked: run the service step first.")
        return BLOCKED
    mg = matches[0]["sid"]
    if not c.list(f"{MESSAGING}/Services/{mg}/PhoneNumbers", "phone_numbers"):
        print("Blocked: add every sending number to the service before the campaign.")
        return BLOCKED
    url = f"{MESSAGING}/Services/{mg}/Compliance/Usa2p"
    existing = c.list(url, "compliance")
    if existing:
        print(f"Blocked: campaign {mask(existing[0]['sid'])} already exists ({existing[0].get('campaign_status')}). "
              "Edit it in the Console; never delete and recreate.")
        return BLOCKED
    if not _gate(approve, [f"submit {campaign['use_case']} campaign with {len(campaign['message_samples'])} samples",
                           f"privacy {campaign['privacy_policy_url']} · terms {campaign['terms_and_conditions_url']}",
                           "note: a campaign made by API may not be editable for free if it fails; "
                           "the Console path in references/P5-campaign.md keeps free edits"], FEES["campaign"]):
        return NEEDS_APPROVAL
    created = c.post(url, campaign_form(campaign, brands[0]["sid"]))
    state["campaign_sid"] = created["sid"]
    print(f"Campaign {mask(created['sid'])} submitted, status {created.get('campaign_status')}.")
    return OK


def status(c: Client, biz: dict) -> int:
    for b in c.list(f"{MESSAGING}/a2p/BrandRegistrations", "data"):
        print(f"Brand {mask(b['sid'])}: {b.get('status')} {b.get('failure_reason') or ''}".rstrip())
    _, matches = find_service(c, biz)
    for s in matches:
        for x in c.list(f"{MESSAGING}/Services/{s['sid']}/Compliance/Usa2p", "compliance"):
            print(f"Campaign {mask(x['sid'])}: {x.get('campaign_status')}")
            for err in x.get("errors") or []:
                print(f"  - {err.get('error_code')}: {err.get('description') or err}")
    return OK


# ---- CLI ------------------------------------------------------------------

def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if a != "--approve"]
    approve = "--approve" in argv
    if len(args) < 2:
        print(__doc__)
        return USAGE
    cmd, biz_path = args[0], pathlib.Path(args[1])
    biz = json.loads(biz_path.read_text(encoding="utf-8"))
    state_path = biz_path.with_name("state.json")
    state = load_state(state_path)
    try:
        c = Client(*creds_from_env())
        if cmd == "doctor":
            r = doctor(c, biz, state)
            print("\n".join(r["lines"]))
            print(f"Next step: {r['next']}")
            rc = OK
        elif cmd == "status":
            rc = status(c, biz)
        elif cmd in ("trust-product", "brand", "service", "number"):
            fn = {"trust-product": step_trust_product, "brand": step_brand,
                  "service": step_service, "number": step_number}[cmd]
            rc = fn(c, biz, state, approve)
        elif cmd == "campaign" and len(args) == 3:
            campaign = json.loads(pathlib.Path(args[2]).read_text(encoding="utf-8"))
            rc = step_campaign(c, biz, state, campaign, approve)
        else:
            print(__doc__)
            return USAGE
    except MissingCreds as e:
        print(f"Credentials: {e}")
        return USAGE
    except TwilioError as e:
        print(f"Stopped: {e}")
        return TWILIO_ERR
    save_state(state_path, state)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
