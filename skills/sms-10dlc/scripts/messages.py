"""Pre-built text messages for a service business's quote flow.

Each event is one moment in the customer journey (quote received, questions,
quote ready, follow-up, booked, reminder, on the way, job done, promo). Every
event is rendered once per service, so a business with three services gets
three ready-to-send versions of each text.

Static fields ({biz}, {service}, {questions}, {turnaround}, {phone}, {review},
{quote_page}) are filled at build time. Runtime fields ({first_name},
{quote_amount}, {date_time}, {tech_name}, {eta}, {promo_details}) stay as
placeholders and are filled when a text is sent.
"""
from __future__ import annotations

import html
import re

RUNTIME_VARS = {
    "first_name": ("Customer first name", "Ann", "first name"),
    "quote_amount": ("Quoted price", "$240", "$ amount"),
    "date_time": ("Appointment day and time window", "Thu Dec 10, 2-4 PM", "day and time"),
    "tech_name": ("Technician first name", "Chris", "tech name"),
    "eta": ("Minutes until arrival", "25 minutes", "minutes"),
    "promo_details": ("The offer, in one short sentence", "$50 off any AC tune-up booked this week", "offer details"),
}

# id, display name, trigger, timing, sent by, consent type, template
EVENTS = [
    ("quote_received", "Quote received",
     "Customer submits the quote form and ticks the text box", "Right away", "Automatic", "transactional",
     "{biz}: Thanks {first_name}! We got your {service} quote request and will reply {turnaround}. "
     "Msg frequency varies. Msg & data rates may apply. Reply HELP for help, STOP to cancel."),
    ("questions", "Service questions",
     "Sent with the quote-received text when the service has questions", "Right away", "Automatic", "transactional",
     "{biz}: To price your {service}, please reply with {questions}. A photo helps too. Reply STOP to opt out."),
    ("quote_ready", "Quote ready",
     "Staff finishes the quote", "When the quote is ready", "Staff", "transactional",
     "{biz}: {first_name}, your {service} quote is {quote_amount}. Reply YES to book or call {phone}. "
     "Reply STOP to opt out."),
    ("follow_up", "Quote follow-up",
     "No reply to the quote", "2 days after the quote (scheduled; cancel it if they reply)", "Scheduled", "transactional",
     "{biz}: Still want to book your {service} for {quote_amount}? Reply YES to schedule or NO to close the quote. "
     "Reply STOP to opt out."),
    ("booked", "Booking confirmed",
     "Customer books (replies YES or books online)", "Right away", "Staff or automatic", "transactional",
     "{biz}: You're booked for {service} on {date_time}. Reply C to confirm or R to reschedule. Reply STOP to opt out."),
    ("reminder", "Appointment reminder",
     "Appointment is coming up", "24 hours before (scheduled)", "Scheduled", "transactional",
     "{biz}: Reminder, your {service} visit is {date_time}. Reply R to reschedule or call {phone}. Reply STOP to opt out."),
    ("on_the_way", "On the way",
     "Technician leaves for the job", "When the tech heads out", "Staff", "transactional",
     "{biz}: {tech_name} is on the way for your {service} and should arrive in about {eta}. Reply STOP to opt out."),
    ("job_done", "Job complete",
     "Job is finished", "Same day, after the visit", "Staff", "transactional",
     "{biz}: Your {service} is complete. Thank you!{review_line} Questions? Call {phone}. Reply STOP to opt out."),
    ("promo", "Promotion",
     "A seasonal offer (only to people who ticked the promotional box)", "At most the monthly limit you set", "Staff",
     "marketing",
     "{biz}: {promo_details}. Request a quote at {quote_page}. Reply STOP to opt out."),
]


def join_questions(qs: list[str]) -> str:
    if not qs:
        return ""
    if len(qs) == 1:
        return qs[0]
    return ", ".join(qs[:-1]) + " and " + qs[-1]


def _static(template: str, biz: dict, service: dict) -> str:
    review = biz.get("review_url")
    values = {
        "biz": biz["business_name"],
        "service": service["name"],
        "questions": join_questions(service.get("questions", [])),
        "turnaround": service.get("turnaround", "soon"),
        "phone": biz["support_phone"],
        "quote_page": biz.get("quote_page_url") or biz["sms_page_url"],
        "review_line": f" Tell us how we did: {review}" if review else "",
    }
    return re.sub(r"\{(\w+)\}", lambda m: values.get(m.group(1), m.group(0)), template)


def services_of(biz: dict) -> list[dict]:
    return biz.get("services") or [{"id": "general", "name": "service", "questions": [], "turnaround": "soon"}]


def build_messages(biz: dict) -> dict:
    marketing = bool((biz.get("marketing") or {}).get("enabled"))
    events = []
    for eid, name, trigger, timing, sender, consent, template in EVENTS:
        if consent == "marketing" and not marketing:
            continue
        by_service = {}
        for s in services_of(biz):
            if eid == "questions" and not s.get("questions"):
                continue
            by_service[s["id"]] = _static(template, biz, s)
        if not by_service:
            continue
        events.append({"id": eid, "name": name, "trigger": trigger, "timing": timing,
                       "sent_by": sender, "consent": consent, "by_service": by_service})
    return {
        "services": [{"id": s["id"], "name": s["name"]} for s in services_of(biz)],
        "variables": {k: v[0] for k, v in RUNTIME_VARS.items()},
        "events": events,
    }


def with_sample_values(text: str) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: RUNTIME_VARS[m.group(1)][1] if m.group(1) in RUNTIME_VARS else m.group(0), text)


def as_campaign_sample(text: str) -> str:
    """Runtime variables become [brackets], the format carriers expect in samples."""
    return re.sub(r"\{(\w+)\}", lambda m: f"[{RUNTIME_VARS[m.group(1)][2]}]" if m.group(1) in RUNTIME_VARS else m.group(0), text)


def pick_samples(lib: dict, biz: dict) -> list[str]:
    """2-5 campaign samples that cover the quote flow, any link, and promos."""
    events = {e["id"]: e for e in lib["events"]}
    order = ["quote_received", "questions", "quote_ready"]
    if "promo" in events:
        order.append("promo")
    order.append("job_done" if biz.get("review_url") else "reminder")
    order += ["reminder", "booked"]
    picked, seen = [], set()
    for eid in order:
        if eid in events and eid not in seen:
            seen.add(eid)
            picked.append(as_campaign_sample(next(iter(events[eid]["by_service"].values()))))
    return picked[:5]


def playbook_html(lib: dict, biz: dict, css: str) -> str:
    e = lambda v: html.escape(str(v), quote=True)  # noqa: E731
    names = {s["id"]: s["name"] for s in lib["services"]}
    rows = []
    for ev in lib["events"]:
        texts = "".join(
            f'<div class="msg"><span class="svc">{e(names.get(sid, sid))}</span>{e(text)}</div>'
            for sid, text in ev["by_service"].items())
        badge = ' <span class="mk">marketing consent only</span>' if ev["consent"] == "marketing" else ""
        rows.append(f"<tr><td><b>{e(ev['name'])}</b>{badge}<br><small>{e(ev['trigger'])}</small></td>"
                    f"<td>{e(ev['timing'])}<br><small>{e(ev['sent_by'])}</small></td><td>{texts}</td></tr>")
    var_rows = "".join(f"<li><code>{{{e(k)}}}</code> {e(v)}</li>" for k, v in lib["variables"].items())
    extra = """
.wrap{max-width:1040px}table{width:100%;border-collapse:collapse;font-size:13px}
td,th{border-bottom:1px solid #dfe3ea;padding:10px;vertical-align:top;text-align:left}th{background:#eef1f5}
.msg{background:#e9ecf1;border-radius:12px;padding:8px 10px;margin:0 0 6px}.svc{display:block;font-size:11px;font-weight:700;color:#5b6573;text-transform:uppercase}
.mk{font-size:11px;background:#fff3c4;border-radius:4px;padding:1px 5px}small{color:#5b6573}code{background:#eef1f5;padding:1px 4px;border-radius:3px}"""
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>Text message playbook | {e(biz["business_name"])}</title><style>{css}{extra}</style></head><body>'
            f'<header class="bar">{e(biz["business_name"])}</header><main class="wrap">'
            f'<h1>Text message playbook</h1><p class="sub">Which text goes out, when, and who sends it. Words in braces are filled in at send time.</p>'
            f'<table><tr><th>Text</th><th>When</th><th>Message by service</th></tr>{"".join(rows)}</table>'
            f'<h2>Fill-in fields</h2><ul>{var_rows}</ul>'
            f'<p class="fine">Only text numbers that ticked the text box. Promotions go only to numbers that ticked the promotional box. '
            f'Stop all texts to a number the moment it replies STOP.</p></main></body></html>')
