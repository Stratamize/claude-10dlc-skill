#!/usr/bin/env python3
"""Build a shareable, white-label HTML guide for one business's Twilio A2P
10DLC setup from business.json, the render.py output folder and optional
screenshots. Standard library only.

Usage: python build_guide.py <business.json> <render_out_dir> <guide_dir> [--shots <dir>]
"""
from __future__ import annotations

import html
import json
import pathlib
import shutil
import sys

SHOT_NAMES = ["signup", "terms", "privacy", "trust-hub", "brand", "messaging-service",
              "campaign", "campaign-status", "phone"]

CSS = """
:root{--ink:#16202c;--mut:#5a6573;--line:#e2e6ec;--bg:#f6f7f9;--acc:#1a5fd0;--ok:#1d7a46;--warn:#9a5b00}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--ink);background:var(--bg);line-height:1.6}
header.hero{background:var(--ink);color:#fff;padding:56px 24px 48px}
.in{max-width:880px;margin:0 auto;padding:0 24px}
.hero .kick{font-size:13px;letter-spacing:.12em;text-transform:uppercase;opacity:.75}
.hero h1{font-size:clamp(30px,5vw,46px);line-height:1.1;margin:10px 0 14px}
.hero p{max-width:640px;opacity:.88;margin:0}
nav.toc{background:#fff;border-bottom:1px solid var(--line);position:sticky;top:0;z-index:2}
nav.toc .in{display:flex;gap:18px;overflow-x:auto;padding:12px 24px;font-size:14px;white-space:nowrap}
nav.toc a{color:var(--mut);text-decoration:none}nav.toc a:hover{color:var(--acc)}
section{padding:40px 0;border-bottom:1px solid var(--line)}
section h2{font-size:26px;margin:0 0 6px;display:flex;gap:12px;align-items:baseline}
.num{font-size:14px;font-weight:700;color:#fff;background:var(--acc);border-radius:999px;padding:2px 10px}
.lead{color:var(--mut);margin:0 0 18px}
.path{font-family:ui-monospace,Consolas,monospace;font-size:13px;background:#fff;border:1px solid var(--line);border-left:4px solid var(--acc);padding:10px 14px;border-radius:6px;margin:12px 0}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid var(--line);border-radius:8px;overflow:hidden;font-size:14px;margin:12px 0}
th,td{text-align:left;padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:top}th{background:#eef1f5;font-size:13px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:16px;margin:16px 0}
.grid.one{grid-template-columns:minmax(0,380px)}
figure a{display:block;cursor:zoom-in}
figure{margin:0;background:#fff;border:1px solid var(--line);border-radius:10px;overflow:hidden}
figure img{display:block;width:100%;height:auto}figcaption{font-size:13px;color:var(--mut);padding:8px 12px;border-top:1px solid var(--line)}
pre{white-space:pre-wrap;background:#fff;border:1px solid var(--line);border-radius:8px;padding:12px 14px;font-size:13px;margin:6px 0 14px}
.label{font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.06em;color:var(--mut);margin-top:14px}
.stop{background:#fff8eb;border:1px solid #f0d49a;border-radius:8px;padding:12px 14px;margin:14px 0;color:var(--warn)}
.stop b{color:#6b3f00}
ul.tick{padding-left:20px}ul.tick li{margin:4px 0}
footer{padding:32px 0 56px;color:var(--mut);font-size:13px}
@media print{nav.toc{display:none}section{break-inside:avoid}}
"""


def e(v) -> str:
    return html.escape(str(v), quote=True)


def shot(name: str, caption: str, have: set) -> str:
    if name not in have:
        return ""
    return (f'<figure><a href="img/{name}.png" target="_blank" rel="noopener">'
            f'<img src="img/{name}.png" alt="{e(caption)}" loading="lazy"></a>'
            f'<figcaption>{e(caption)} (click to enlarge)</figcaption></figure>')


def shots_grid(items, have) -> str:
    figs = [shot(n, c, have) for n, c in items]
    figs = [f for f in figs if f]
    if not figs:
        return ""
    cls = "grid one" if len(figs) == 1 else "grid"
    return f'<div class="{cls}">{"".join(figs)}</div>'


def copy_block(label: str, value) -> str:
    if isinstance(value, list):
        value = "\n\n".join(value)
    return f'<div class="label">{e(label)}</div><pre>{e(value)}</pre>'


def stop(text: str) -> str:
    return f'<div class="stop"><b>Stop and approve:</b> {text}</div>'


def build(biz: dict, render_out, guide_dir, shots_dir) -> pathlib.Path:
    guide = pathlib.Path(guide_dir)
    (guide / "img").mkdir(parents=True, exist_ok=True)
    have = set()
    if shots_dir:
        for n in SHOT_NAMES:
            src = pathlib.Path(shots_dir) / f"{n}.png"
            if src.is_file():
                shutil.copyfile(src, guide / "img" / f"{n}.png")
                have.add(n)
    c = json.loads((pathlib.Path(render_out) / "campaign.json").read_text(encoding="utf-8"))
    name = e(biz["business_name"])
    updated = e(biz.get("updated", ""))

    toc = ["Overview", "Legal pages", "Trust Hub", "Brand", "Messaging Service", "Campaign", "Launch", "Rejections"]
    nav = "".join(f'<a href="#s{i}">{t}</a>' for i, t in enumerate(toc))

    body = f"""
<header class="hero"><div class="in">
<div class="kick">Texting setup guide · updated {updated}</div>
<h1>Text your customers legally with Twilio A2P 10DLC</h1>
<p>The step-by-step path {name} follows to register its business, brand and texting campaign with US carriers, with the sign-up page, SMS terms and privacy policy carriers expect to see.</p>
</div></header>
<nav class="toc"><div class="in">{nav}</div></nav>
<main class="in">

<section id="s0"><h2>Overview</h2>
<p class="lead">US carriers block business texts from regular 10-digit numbers unless the business, its brand and each texting program are registered (A2P 10DLC). Plan on one to two weeks end to end.</p>
<table><tr><th>Step</th><th>What happens</th><th>Cost (read 2026-12-05)</th></tr>
<tr><td>1 Legal pages</td><td>Publish the opt-in page, SMS terms and privacy policy</td><td>Free</td></tr>
<tr><td>2 Trust Hub</td><td>Verify the business with Twilio (about 72 hours)</td><td>Free</td></tr>
<tr><td>3 Brand</td><td>Register the business with The Campaign Registry</td><td>$4.50 Low-Volume Standard · $46 Standard</td></tr>
<tr><td>4 Messaging Service</td><td>Group the sending number(s)</td><td>Number about $1.15/month</td></tr>
<tr><td>5 Campaign</td><td>Describe the texts, consent and samples; carriers vet it (up to about 5 business days)</td><td>$15 once + $1.50/month Low Volume Mixed or $10/month standard</td></tr>
<tr><td>6 Launch</td><td>Test HELP and STOP, keep consent records</td><td>Per-message fees</td></tr></table>
<p class="label">Have ready</p>
<ul class="tick"><li>The IRS CP 575 or 147C letter (exact legal name, EIN and address)</li>
<li>A live website on the business's own domain, and a support email on that domain (not gmail or yahoo)</li>
<li>A paid (upgraded) Twilio account; trial accounts cannot register</li>
<li>A clear list of the kinds of texts you will send</li></ul>
</section>

<section id="s1"><h2><span class="num">1</span>Legal pages</h2>
<p class="lead">Carriers open these pages during review. They must be public (no login) and the links must match the ones in the campaign.</p>
{shots_grid([("signup", "Opt-in page: unchecked boxes, rates, frequency, HELP/STOP, links"), ("terms", "SMS Terms: HELP and STOP in bold, carrier disclaimer"), ("privacy", "Privacy Policy: no selling or sharing of SMS opt-in data")], have)}
<table><tr><th>Page</th><th>Must include</th></tr>
<tr><td>Opt-in page<br><small>{e(biz['sms_page_url'])}</small></td><td>Phone field; consent box that starts unchecked; business name; message types; "Msg frequency varies"; "Msg &amp; data rates may apply"; HELP and STOP; links to terms and privacy. Marketing on its own unchecked box and never required to buy.</td></tr>
<tr><td>SMS terms<br><small>{e(biz['terms_url'])}</small></td><td>Program name and description, rates, frequency, support contact, <b>HELP and STOP in bold</b>, "Carriers are not liable for any delayed or undelivered messages", privacy link.</td></tr>
<tr><td>Privacy policy<br><small>{e(biz['privacy_url'])}</small></td><td>What is collected and why, and: "We do not sell or share your SMS opt-in data or personal information with third parties for marketing purposes."</td></tr></table>
</section>

<section id="s2"><h2><span class="num">2</span>Twilio account and Trust Hub profile</h2>
<p class="lead">Upgrade the account, then verify the business. Use the Trust Hub screens, not the A2P wizard, so nothing is charged yet.</p>
<div class="path">Console → Trust Hub → Customer Profiles → Primary Business Profile → Get Started</div>
{shots_grid([("trust-hub", "Trust Hub customer profile")], have)}
<p>Enter the legal name exactly as on the IRS letter, business type, industry, EIN (type it yourself), website, the IRS address, and an authorized representative with a business email. Approval usually takes up to 72 hours.</p>
</section>

<section id="s3"><h2><span class="num">3</span>Brand</h2>
<div class="path">Console → Messaging → Regulatory Compliance → Onboarding (A2P 10DLC)</div>
{shots_grid([("brand", "Brand registration")], have)}
<table><tr><th>Type</th><th>When</th><th>Fee</th></tr>
<tr><td>Low-Volume Standard</td><td>Has an EIN, under 2,000 texts a day to T-Mobile</td><td>$4.50 once</td></tr>
<tr><td>Standard</td><td>Has an EIN, higher volume</td><td>$46 once (includes vetting)</td></tr>
<tr><td>Sole Proprietor</td><td>No EIN at all; one number only</td><td>$4.50 once</td></tr></table>
{stop("check every field against the IRS letter before you submit. A failed Console brand has to be deleted and resubmitted, which charges the fee again.")}
</section>

<section id="s4"><h2><span class="num">4</span>Messaging Service and number</h2>
<div class="path">Console → Messaging → Services → Create Messaging Service → Add Senders</div>
{shots_grid([("messaging-service", "Messaging Service sender pool")], have)}
<p>Name the service after the program, add every number you will text from, and turn on Advanced Opt-Out with the HELP and STOP replies below. One service holds one campaign; never delete it later (a new service needs a new $15 campaign).</p>
</section>

<section id="s5"><h2><span class="num">5</span>Campaign</h2>
<div class="path">Console → Messaging → Regulatory Compliance → Campaigns → Create</div>
{shots_grid([("campaign", "Campaign form")], have)}
<p class="lead">Paste these into the matching fields. Use case: <b>{e(c['use_case'])}</b>.</p>
{copy_block("Campaign description", c["description"])}
{copy_block("Message flow (how customers opt in)", c["message_flow"])}
{copy_block("Sample messages", c["message_samples"])}
{copy_block("Opt-in confirmation", c["opt_in_message"])}
{copy_block("Help reply", c["help_message"])}
{copy_block("Opt-out reply", c["opt_out_message"])}
{copy_block("Privacy Policy URL / Terms URL", [c["privacy_policy_url"], c["terms_and_conditions_url"]])}
{stop("the $15 vetting fee is charged on submit and is not refunded. If the campaign fails, edit and resubmit the same campaign; do not delete it.")}
</section>

<section id="s6"><h2><span class="num">6</span>Launch and stay compliant</h2>
{shots_grid([("campaign-status", "Campaign status"), ("phone", "Confirmation, HELP and STOP on a test phone")], have)}
<ul class="tick"><li>When the campaign shows <b>Verified</b>, sign up a test phone, then reply HELP and STOP and check the replies.</li>
<li>Keep a consent record for every number: date and time, page, exact wording shown, boxes ticked.</li>
<li>Put the business name in every text and only text about what people agreed to.</li>
<li>Honor STOP at once; send between 8 a.m. and 9 p.m. local time; no bit.ly-style shorteners.</li></ul>
</section>

<section id="s7"><h2>Common rejections</h2>
<table><tr><th>Error</th><th>Usual cause</th><th>Fix</th></tr>
<tr><td>30034</td><td>Number not in an approved campaign</td><td>Finish registration; add the number to the service</td></tr>
<tr><td>30882</td><td>Terms missing or consent buried in general terms</td><td>Publish SMS terms; separate checkbox</td></tr>
<tr><td>30908</td><td>Privacy policy missing or shares data</td><td>Add the "do not sell or share" sentence and the URL</td></tr>
<tr><td>30886 / 30893</td><td>Vague description or weak samples</td><td>Who sends, who receives, why; brand name and STOP in samples</td></tr>
<tr><td>30892</td><td>Public link shortener</td><td>Full links on your own domain</td></tr>
<tr><td>Brand failed</td><td>Name, EIN or address not matching the IRS record</td><td>Copy the CP 575 / 147C exactly and resubmit</td></tr></table>
</section>

<footer>This guide is general information, not legal advice. Have counsel review any marketing-text program. Fees and rules come from Twilio's public documentation as read on 2026-12-05 and can change; check Twilio's pricing and A2P 10DLC pages before you register.</footer>
</main>"""
    page = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>Twilio A2P 10DLC setup guide | {name}</title><style>{CSS}</style></head><body>{body}</body></html>')
    target = guide / "index.html"
    target.write_text(page, encoding="utf-8")
    return target


def main(argv: list[str]) -> int:
    args = argv[1:]
    shots = None
    if "--shots" in args:
        i = args.index("--shots")
        shots = args[i + 1]
        args = args[:i] + args[i + 2:]
    if len(args) != 3:
        print(__doc__)
        return 2
    biz = json.loads(pathlib.Path(args[0]).read_text(encoding="utf-8"))
    print(f"guide written to {build(biz, args[1], args[2], shots)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
