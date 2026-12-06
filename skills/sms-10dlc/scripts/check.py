#!/usr/bin/env python3
"""Lint rendered (or downloaded live) SMS pages and campaign copy against the
A2P 10DLC requirements carriers vet. Standard library only.

Usage: python check.py <out_dir> <business.json>
       python check.py --live <business.json>   (fetch the live public URLs)
Exit codes: 0 pass, 1 failures found, 2 usage error.
"""
from __future__ import annotations

import html
import json
import pathlib
import re
import sys
import urllib.request

SHORTENERS = ("bit.ly", "tinyurl.com", "goo.gl", "t.co/", "ow.ly", "is.gd", "buff.ly",
              "rebrand.ly", "cutt.ly", "shorturl.at", "tiny.cc", "rb.gy")


def _text(page: str) -> str:
    no_tags = re.sub(r"<[^>]+>", " ", page)
    return re.sub(r"\s+", " ", html.unescape(no_tags))


def _has(text: str, *phrases: str) -> bool:
    low = text.lower()
    return any(p.lower() in low for p in phrases)


def check_signup(page: str, biz: dict) -> list[str]:
    f = []
    boxes = re.findall(r"<input[^>]*type=\"checkbox\"[^>]*>", page, flags=re.I)
    if not boxes:
        f.append("signup: no consent checkbox found")
    if any(re.search(r"\bchecked\b", b, flags=re.I) for b in boxes):
        f.append("signup: consent checkbox is pre-checked; it must start unchecked")
    t = _text(page)
    if not _has(t, biz["business_name"]):
        f.append("signup: business name missing")
    if not _has(t, "msg & data rates may apply", "message and data rates may apply"):
        f.append("signup: 'Msg & data rates may apply' missing")
    if not _has(t, "frequency", "msgs/month", "messages per month"):
        f.append("signup: message frequency disclosure missing")
    if not _has(t, "HELP"):
        f.append("signup: HELP instruction missing")
    if not _has(t, "STOP"):
        f.append("signup: STOP instruction missing")
    for key, label in (("terms_url", "SMS Terms"), ("privacy_url", "Privacy Policy")):
        if biz[key] not in page:
            f.append(f"signup: link to {label} ({biz[key]}) missing")
    return f


def check_terms(page: str, biz: dict) -> list[str]:
    f = []
    t = _text(page)
    if not _has(t, biz["program_name"], biz["business_name"]):
        f.append("terms: program or business name missing")
    if not _has(t, "message and data rates may apply", "msg & data rates may apply"):
        f.append("terms: 'Message and data rates may apply' (rates) missing")
    if not _has(t, "frequency"):
        f.append("terms: message frequency missing")
    if not (_has(t, biz["support_email"]) or _has(t, biz["support_phone"])):
        f.append("terms: support contact missing")
    if not re.search(r"<(b|strong)>[^<]*HELP[^<]*STOP[^<]*</\1>", page, flags=re.I):
        f.append("terms: HELP and STOP instructions must appear in bold")
    if not _has(t, "carriers are not liable"):
        f.append("terms: 'Carriers are not liable for any delayed or undelivered messages' missing")
    if biz["privacy_url"] not in page:
        f.append("terms: link to privacy policy missing")
    return f


def check_privacy(page: str, biz: dict) -> list[str]:
    f = []
    t = _text(page)
    if not _has(t, "privacy policy"):
        f.append("privacy: page must be titled Privacy Policy")
    if not _has(t, biz["business_name"], biz["legal_name"]):
        f.append("privacy: brand name missing")
    if not re.search(r"(do not|will not|never)\s+(sell or share|share or sell|share|sell)", t, flags=re.I):
        f.append("privacy: must say SMS opt-in data is not sold or shared with third parties for marketing")
    if not _has(t, "third parties"):
        f.append("privacy: third-party sharing statement missing")
    return f


def check_campaign(c: dict, biz: dict) -> list[str]:
    f = []
    d, flow = c.get("description", ""), c.get("message_flow", "")
    if not 40 <= len(d) <= 4096:
        f.append(f"campaign: description must be 40-4096 characters (is {len(d)})")
    if not 40 <= len(flow) <= 2048:
        f.append(f"campaign: message flow must be 40-2048 characters (is {len(flow)})")
    samples = c.get("message_samples", [])
    if not 2 <= len(samples) <= 5:
        f.append(f"campaign: need 2-5 samples (have {len(samples)})")
    name = biz["business_name"].lower()
    for i, s in enumerate(samples, 1):
        if len(s) < 20:
            f.append(f"campaign: sample {i} shorter than 20 characters")
        if name not in s.lower():
            f.append(f"campaign: sample {i} must include the brand name")
    if samples and not any("stop" in s.lower() for s in samples):
        f.append("campaign: at least one sample must include 'Reply STOP' opt-out language")
    blob = " ".join([d, flow, *samples]).lower()
    for s in SHORTENERS:
        if s in blob:
            f.append(f"campaign: public URL shortener {s} found; use full links on your own domain")
    for key in ("opt_in_message", "help_message", "opt_out_message"):
        msg = c.get(key)
        if msg is not None and not 20 <= len(msg) <= 320:
            f.append(f"campaign: {key} must be 20-320 characters")
    for key in ("privacy_policy_url", "terms_and_conditions_url"):
        if key in c and not c[key]:
            f.append(f"campaign: {key} is required (errors 30908 / 30882 without it)")
    if "{{" in blob:
        f.append("campaign: unfilled {{placeholder}} left in copy")
    return f


def check_dir(out_dir, biz: dict) -> dict:
    out = pathlib.Path(out_dir)
    pages = {
        "signup": (out / "sms/index.html", check_signup),
        "terms": (out / "sms/terms.html", check_terms),
        "privacy": (out / "privacy/index.html", check_privacy),
    }
    failures = []
    for name, (path, fn) in pages.items():
        if not path.is_file():
            failures.append(f"{name}: file {path} missing")
            continue
        failures += fn(path.read_text(encoding="utf-8"), biz)
    cpath = out / "campaign.json"
    if cpath.is_file():
        failures += check_campaign(json.loads(cpath.read_text(encoding="utf-8")), biz)
    else:
        failures.append("campaign: campaign.json missing")
    return {"failures": failures, "passed": not failures}


def _fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "sms-10dlc-check/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:  # noqa: S310 - https only, validated upstream
        return r.read().decode("utf-8", errors="replace")


def check_live(biz: dict) -> dict:
    failures = []
    for key, fn in (("sms_page_url", check_signup), ("terms_url", check_terms), ("privacy_url", check_privacy)):
        url = biz[key]
        if not url.startswith("https://"):
            failures.append(f"{key}: must be https")
            continue
        try:
            failures += fn(_fetch(url), biz)
        except Exception as e:  # report every unreachable page, keep going
            failures.append(f"{key}: could not load {url} publicly ({e}); carriers must reach it without a login")
    return {"failures": failures, "passed": not failures}


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "--live":
        biz = json.loads(pathlib.Path(argv[2]).read_text(encoding="utf-8"))
        report = check_live(biz)
    elif len(argv) == 3:
        biz = json.loads(pathlib.Path(argv[2]).read_text(encoding="utf-8"))
        report = check_dir(argv[1], biz)
    else:
        print(__doc__)
        return 2
    if report["passed"]:
        print("PASS: all 10DLC page and campaign checks passed")
        return 0
    print(f"FAIL: {len(report['failures'])} problem(s)")
    for line in report["failures"]:
        print(f"  - {line}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
