#!/usr/bin/env python3
"""Send (or schedule) one pre-built text from the message library to one
customer who has consented. Dry run unless --send is given.

Usage:
  python send.py <business.json> --event quote_ready --service ac-repair --to +15555550100 \
      --consent consent.csv --var first_name=Ann --var quote_amount='$240' [--send-at 2026-12-08T15:00:00Z] [--send]

Credentials: TWILIO_ACCOUNT_SID plus TWILIO_API_KEY_SID/TWILIO_API_KEY_SECRET or
TWILIO_AUTH_TOKEN, from your secrets manager. Messaging Service:
TWILIO_MESSAGING_SERVICE_SID, or service_sid in state.json next to business.json.

consent.csv columns: phone,transactional,marketing,opted_in_at,source,opted_out_at
Exit codes: 0 ok, 1 refused (consent, missing field), 2 usage, 3 Twilio error.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import pathlib
import re
import sys

import messages
import twilio_api

E164 = re.compile(r"^\+1\d{10}$")


class SendError(Exception):
    pass


def compose(biz: dict, event: str, service: str, values: dict) -> str:
    lib = messages.build_messages(biz)
    ev = next((e for e in lib["events"] if e["id"] == event), None)
    if not ev:
        raise SendError(f"unknown event {event}; choose from {', '.join(e['id'] for e in lib['events'])}")
    template = ev["by_service"].get(service)
    if template is None:
        raise SendError(f"event {event} has no message for service {service}")
    needed = re.findall(r"\{(\w+)\}", template)
    missing = [n for n in needed if not values.get(n)]
    if missing:
        raise SendError("missing --var " + ", ".join(f"{n}=..." for n in missing))
    return re.sub(r"\{(\w+)\}", lambda m: str(values[m.group(1)]), template)


def is_marketing(biz: dict, event: str) -> bool:
    ev = next((e for e in messages.build_messages(biz)["events"] if e["id"] == event), {})
    return ev.get("consent") == "marketing"


def require_consent(path, phone: str, marketing: bool) -> None:
    rows = list(csv.DictReader(pathlib.Path(path).open(encoding="utf-8", newline="")))
    row = next((r for r in reversed(rows) if r.get("phone") == phone), None)
    if not row:
        raise SendError(f"no consent on file for {phone}; only text numbers that ticked the text box")
    if (row.get("opted_out_at") or "").strip():
        raise SendError(f"{phone} opted out on {row['opted_out_at']}; never text it again unless it replies START")
    kind = "marketing" if marketing else "transactional"
    if (row.get(kind) or "").strip().lower() not in ("yes", "y", "true", "1"):
        raise SendError(f"{phone} has not given {kind} consent")


def validate_send_at(value: str, now=None) -> None:
    now = now or dt.datetime.now(dt.timezone.utc)
    when = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if when.tzinfo is None:
        raise SendError("--send-at needs a time zone, e.g. 2026-12-08T15:00:00Z")
    if when < now + dt.timedelta(minutes=15):
        raise SendError("--send-at must be at least 15 minutes from now (Twilio scheduling window)")
    if when > now + dt.timedelta(days=35):
        raise SendError("--send-at must be within 35 days (Twilio scheduling window)")


def send(client, service_sid: str, to: str, body: str, send_at=None) -> str:
    data = [("MessagingServiceSid", service_sid), ("To", to), ("Body", body)]
    if send_at:
        data += [("ScheduleType", "fixed"), ("SendAt", send_at)]
    msg = client.post(client.messages_url(), data)
    return msg["sid"]


def _args(argv):
    opts, values = {}, {}
    it = iter(argv)
    for a in it:
        if a == "--var":
            k, _, v = next(it).partition("=")
            values[k] = v
        elif a == "--send":
            opts["send"] = True
        elif a.startswith("--"):
            opts[a[2:]] = next(it)
        else:
            opts.setdefault("_pos", []).append(a)
    return opts, values


def main(argv: list[str]) -> int:
    opts, values = _args(argv[1:])
    pos = opts.get("_pos", [])
    if len(pos) != 1 or not all(k in opts for k in ("event", "service", "to", "consent")):
        print(__doc__)
        return 2
    biz_path = pathlib.Path(pos[0])
    biz = json.loads(biz_path.read_text(encoding="utf-8"))
    try:
        if not E164.match(opts["to"]):
            raise SendError("--to must be a US number in +1XXXXXXXXXX form")
        body = compose(biz, opts["event"], opts["service"], values)
        require_consent(opts["consent"], opts["to"], is_marketing(biz, opts["event"]))
        if opts.get("send-at"):
            validate_send_at(opts["send-at"])
    except SendError as e:
        print(f"Refused: {e}")
        return 1
    print(f"To: {opts['to']}\n{len(body)} characters\n---\n{body}\n---")
    if not opts.get("send"):
        print("Dry run. Add --send to send it.")
        return 0
    state = twilio_api.load_state(biz_path.with_name("state.json"))
    service_sid = os.environ.get("TWILIO_MESSAGING_SERVICE_SID") or state.get("service_sid")
    if not service_sid:
        print("Refused: no Messaging Service SID (TWILIO_MESSAGING_SERVICE_SID or state.json service_sid).")
        return 1
    try:
        client = twilio_api.Client(*twilio_api.creds_from_env())
        sid = send(client, service_sid, opts["to"], body, opts.get("send-at"))
    except twilio_api.MissingCreds as e:
        print(f"Credentials: {e}")
        return 2
    except twilio_api.TwilioError as e:
        print(f"Stopped: {e}")
        return 3
    print(f"{'Scheduled' if opts.get('send-at') else 'Sent'}: message {twilio_api.mask(sid)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
