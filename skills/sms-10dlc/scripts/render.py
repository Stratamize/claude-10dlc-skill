#!/usr/bin/env python3
"""Render the SMS sign-up page, SMS terms, privacy policy and campaign copy
for one business from a business.json file. Standard library only.

Usage: python render.py <business.json> <out_dir>
Exit codes: 0 ok, 2 invalid business.json.
"""
from __future__ import annotations

import html
import json
import pathlib
import re
import sys

import messages

SKILL_DIR = pathlib.Path(__file__).resolve().parents[1]
TEMPLATES = SKILL_DIR / "templates"

REQUIRED = [
    "business_name", "legal_name", "website", "sms_page_url", "terms_url",
    "privacy_url", "support_email", "support_phone", "privacy_email",
    "address", "program_name", "transactional", "updated",
]
URL_FIELDS = ["website", "sms_page_url", "terms_url", "privacy_url", "quote_page_url", "review_url"]
EMAIL_FIELDS = ["support_email", "privacy_email"]
FREE_MAIL = {
    "gmail.com", "googlemail.com", "yahoo.com", "hotmail.com", "outlook.com",
    "live.com", "aol.com", "icloud.com", "me.com", "proton.me", "protonmail.com",
    "gmx.com", "mail.com", "yandex.com", "zoho.com",
}
OPT_OUT_KEYWORDS = ["STOP", "STOPALL", "UNSUBSCRIBE", "CANCEL", "END", "QUIT", "REVOKE", "OPTOUT"]

PAGES = {
    "signup.html": "sms/index.html",
    "terms.html": "sms/terms.html",
    "privacy.html": "privacy/index.html",
}


def validate_business(biz: dict) -> list[str]:
    """Return a list of human-readable problems; empty means usable."""
    errors = [f"missing field: {k}" for k in REQUIRED if not biz.get(k)]
    for k in URL_FIELDS:
        v = biz.get(k)
        if v and not str(v).startswith("https://"):
            errors.append(f"{k} must be a public https:// URL (got {v})")
    for k in EMAIL_FIELDS:
        v = str(biz.get(k) or "")
        domain = v.rsplit("@", 1)[-1].lower() if "@" in v else ""
        if v and not domain:
            errors.append(f"{k} is not an email address: {v}")
        elif domain in FREE_MAIL:
            errors.append(f"{k} uses free mail domain {domain}; use an address on the business domain")
    tx = biz.get("transactional") or {}
    if isinstance(tx, dict) and tx.get("enabled", True) and not tx.get("what"):
        errors.append("transactional.what must describe the messages (e.g. appointment reminders)")
    mk = biz.get("marketing") or {}
    if mk.get("enabled"):
        if not mk.get("what"):
            errors.append("marketing.what must describe the promotions")
        if not isinstance(mk.get("max_per_month"), int) or mk["max_per_month"] < 1:
            errors.append("marketing.max_per_month must be a whole number of 1 or more")
    errors += _validate_services(biz)
    return errors


SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")


def _validate_services(biz: dict) -> list[str]:
    services = biz.get("services")
    if not services:
        return []
    errors = []
    if not biz.get("quote_page_url"):
        errors.append("quote_page_url is required when services are listed")
    ids = set()
    for i, s in enumerate(services):
        where = f"services[{i}]"
        if not SLUG.match(str(s.get("id", ""))):
            errors.append(f"{where}.id must be lowercase letters, numbers and dashes")
        if s.get("id") in ids:
            errors.append(f"{where}.id {s.get('id')} is used twice")
        ids.add(s.get("id"))
        if not s.get("name"):
            errors.append(f"{where}.name is required")
        qs = s.get("questions", [])
        if not isinstance(qs, list) or len(qs) > 3:
            errors.append(f"{where}.questions must be a list of up to 3 short questions")
    return errors


build_messages = messages.build_messages


def _context(biz: dict) -> dict:
    mk = biz.get("marketing") or {}
    raw = {
        "business_name": biz["business_name"],
        "legal_name": biz["legal_name"],
        "program_name": biz["program_name"],
        "sms_page_url": biz["sms_page_url"],
        "terms_url": biz["terms_url"],
        "privacy_url": biz["privacy_url"],
        "support_email": biz["support_email"],
        "support_phone": biz["support_phone"],
        "privacy_email": biz["privacy_email"],
        "address": biz["address"],
        "updated": biz["updated"],
        "transactional_what": biz["transactional"]["what"],
        "marketing_what": mk.get("what", ""),
        "marketing_max": str(mk.get("max_per_month", "")),
    }
    ctx = {k: html.escape(str(v), quote=True) for k, v in raw.items()}
    ctx["css"] = (TEMPLATES / "page.css").read_text(encoding="utf-8")
    ctx["service_options"] = "".join(
        f'<label><input type="checkbox" name="services" value="{html.escape(s["id"], quote=True)}">'
        f'{html.escape(s["name"][:1].upper() + s["name"][1:])}</label>'
        for s in biz.get("services") or [])
    return ctx


def fill(template: str, ctx: dict, flags: dict) -> str:
    """Fill {{key}} values and keep or drop {{#flag}}...{{/flag}} sections."""
    def section(m: re.Match) -> str:
        return m.group(2) if flags.get(m.group(1)) else ""

    text = re.sub(r"\{\{#(\w+)\}\}(.*?)\{\{/\1\}\}", section, template, flags=re.S)

    def value(m: re.Match) -> str:
        key = m.group(1)
        if key not in ctx:
            raise KeyError(f"template uses unknown field {{{{{key}}}}}")
        return ctx[key]

    return re.sub(r"\{\{(\w+)\}\}", value, text)


def build_campaign(biz: dict) -> dict:
    name = biz["business_name"]
    tx = biz["transactional"]["what"]
    mk = biz.get("marketing") or {}
    marketing = bool(mk.get("enabled"))
    services = bool(biz.get("services"))
    confirm = (f"{name}: Thanks for signing up for text alerts! Msg frequency varies. "
               "Msg & data rates may apply. Reply HELP for help, STOP to cancel.")
    description = (
        f"Messages are sent by {name} ({biz['legal_name']}) to its customers who opt in on "
        f"{biz['sms_page_url']} to receive {tx}"
        + (f", and, only for customers who tick a separate promotional box, {mk['what']}" if marketing else "")
        + (", including quote confirmations, questions about the requested service, quotes and quote "
           "follow-ups, booking confirmations, appointment reminders and job updates" if services else "")
        + ". Recipients are existing and prospective customers who gave consent on our web forms."
    )
    flow = (
        f"Customers opt in on our public web form at {biz['sms_page_url']} by entering their mobile "
        "number and ticking an unchecked checkbox. The checkbox text names the program and "
        f"{name}, the message types, 'Msg frequency varies', 'Msg & data rates may apply', HELP and "
        f"STOP instructions, and links to our SMS Terms ({biz['terms_url']}) and Privacy Policy "
        f"({biz['privacy_url']})."
        + (" Promotional texts use a second, separate unchecked box and consent is not a condition of purchase."
           if marketing else "")
        + (f" Customers can also opt in when they request a quote at {biz['quote_page_url']}: the quote form "
           "has the same optional, unchecked text box and disclosures, and texting is not required to get a quote."
           if services else "")
        + f" After opt-in we send this confirmation: \"{confirm}\""
    )
    if services:
        samples = messages.pick_samples(messages.build_messages(biz), biz)
    else:
        samples = [
            f"{name}: Reminder, your appointment is [Thu 2:00 PM]. Reply C to confirm or call {biz['support_phone']}. Reply STOP to opt out.",
            f"{name}: Your [service] update: [status details]. Questions? Call {biz['support_phone']}. Reply STOP to opt out.",
        ]
        if marketing:
            samples.append(f"{name}: [Seasonal deal details], this week only. Reply STOP to opt out.")
    return {
        "use_case": biz.get("use_case") or ("LOW_VOLUME" if marketing or services else "ACCOUNT_NOTIFICATION"),
        "description": description,
        "message_flow": flow,
        "message_samples": samples,
        "has_embedded_links": any("https://" in x for x in samples),
        "has_embedded_phone": True,
        "subscriber_opt_in": True,
        "age_gated": False,
        "direct_lending": False,
        "opt_in_keywords": ["START"],
        "opt_in_message": confirm,
        "help_keywords": ["HELP", "INFO"],
        "help_message": f"{name}: Help is at {biz['support_email']} or {biz['support_phone']}. Msg & data rates may apply. Reply STOP to cancel.",
        "opt_out_keywords": OPT_OUT_KEYWORDS,
        "opt_out_message": f"{name}: You are unsubscribed and will receive no more messages. Reply START to rejoin.",
        "privacy_policy_url": biz["privacy_url"],
        "terms_and_conditions_url": biz["terms_url"],
    }


CONSOLE_FIELDS = [
    ("Campaign use case", "use_case"),
    ("Campaign description", "description"),
    ("How do end-users consent to receive messages? (Message flow)", "message_flow"),
    ("Privacy Policy URL", "privacy_policy_url"),
    ("Terms and Conditions URL", "terms_and_conditions_url"),
    ("Opt-in message", "opt_in_message"),
    ("Opt-out message", "opt_out_message"),
    ("Help message", "help_message"),
]


def campaign_markdown(c: dict) -> str:
    lines = ["# Campaign copy sheet", "", "Paste each block into the matching Twilio Console field.", ""]
    for label, key in CONSOLE_FIELDS:
        lines += [f"## {label}", "", "```", str(c[key]), "```", ""]
    lines += ["## Sample messages", ""]
    for i, s in enumerate(c["message_samples"], 1):
        lines += [f"Sample {i}:", "", "```", s, "```", ""]
    lines += [
        "## Checkboxes", "",
        f"- Messages include embedded links: {'Yes' if c['has_embedded_links'] else 'No'}",
        f"- Messages include phone numbers: {'Yes' if c['has_embedded_phone'] else 'No'}",
        "- Age-gated content: No", "- Direct lending or loan arrangement: No", "",
        f"Opt-out keywords: {', '.join(c['opt_out_keywords'])}  ",
        f"Help keywords: {', '.join(c['help_keywords'])}  ",
        f"Opt-in keywords: {', '.join(c['opt_in_keywords'])}", "",
    ]
    return "\n".join(lines)


PHONE_CSS = """body{margin:0;background:#f4f5f7;font-family:system-ui,"Segoe UI",sans-serif;display:flex;justify-content:center;padding:24px}
.phone{width:360px;background:#fff;border:10px solid #1d2430;border-radius:34px;padding:14px 12px 22px}
.top{text-align:center;font-size:12px;color:#5b6573;border-bottom:1px solid #eee;padding-bottom:8px;margin-bottom:8px}
.m{max-width:80%;padding:9px 12px;border-radius:16px;font-size:13px;line-height:1.4;margin:7px 0;clear:both}
.in{background:#e9ecf1;float:left;border-bottom-left-radius:4px}.out{background:#1a5fd0;color:#fff;float:right;border-bottom-right-radius:4px}
.phone::after{content:"";display:block;clear:both}"""


def phone_preview(c: dict) -> str:
    """A phone-style preview of the confirmation, HELP and STOP exchange."""
    thread = [("in", c["opt_in_message"]), ("out", "HELP"), ("in", c["help_message"]),
              ("in", c["message_samples"][0]), ("out", "STOP"), ("in", c["opt_out_message"])]
    bubbles = "".join(f'<div class="m {side}">{html.escape(text)}</div>' for side, text in thread)
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Text preview</title>'
            f'<style>{PHONE_CSS}</style></head><body><div class="phone"><div class="top">Text message preview</div>'
            f'{bubbles}</div></body></html>')


def render_all(biz: dict, out_dir) -> pathlib.Path:
    errors = validate_business(biz)
    if errors:
        raise ValueError("; ".join(errors))
    out = pathlib.Path(out_dir)
    ctx = _context(biz)
    flags = {"marketing": bool((biz.get("marketing") or {}).get("enabled"))}
    for src, dest in PAGES.items():
        target = out / dest
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(fill((TEMPLATES / src).read_text(encoding="utf-8"), ctx, flags), encoding="utf-8")
    campaign = build_campaign(biz)
    (out / "campaign.json").write_text(json.dumps(campaign, indent=2), encoding="utf-8")
    (out / "campaign.md").write_text(campaign_markdown(campaign), encoding="utf-8")
    (out / "preview").mkdir(parents=True, exist_ok=True)
    (out / "preview" / "phone.html").write_text(phone_preview(campaign), encoding="utf-8")
    if biz.get("services"):
        quote = out / "quote" / "index.html"
        quote.parent.mkdir(parents=True, exist_ok=True)
        quote.write_text(fill((TEMPLATES / "quote.html").read_text(encoding="utf-8"), ctx, flags), encoding="utf-8")
    lib = messages.build_messages(biz)
    (out / "messages.json").write_text(json.dumps(lib, indent=2), encoding="utf-8")
    (out / "messages").mkdir(parents=True, exist_ok=True)
    (out / "messages" / "index.html").write_text(messages.playbook_html(lib, biz, ctx["css"]), encoding="utf-8")
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    biz = json.loads(pathlib.Path(argv[1]).read_text(encoding="utf-8"))
    errors = validate_business(biz)
    if errors:
        print("business.json problems:")
        for e in errors:
            print(f"  - {e}")
        return 2
    out = render_all(biz, argv[2])
    print(f"rendered to {out}")
    extra = ["quote/index.html"] if biz.get("services") else []
    for dest in list(PAGES.values()) + extra + ["campaign.json", "campaign.md", "messages.json", "messages/index.html", "preview/phone.html"]:
        print(f"  {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
