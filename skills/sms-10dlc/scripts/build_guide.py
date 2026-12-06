#!/usr/bin/env python3
"""Build a shareable, white-label HTML guide for one business's Twilio A2P
10DLC setup from business.json, the render.py output folder and optional
screenshots. Standard library only.

Usage: python build_guide.py <business.json> <render_out_dir> <guide_dir> [--shots <dir>] [--theme <dir>]

A theme folder (see themes/stratamize) holds theme.json, stylesheets, fonts and
header/footer HTML; without one the guide uses a neutral built-in style.
"""
from __future__ import annotations

import base64
import html
import json
import pathlib
import re
import shutil
import sys

import messages

SHOT_NAMES = ["signup", "terms", "privacy", "quote", "playbook", "trust-hub", "brand", "messaging-service",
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
ul.tick,ol.tick{padding-left:20px}.tick li{margin:4px 0}
code{font-family:ui-monospace,Consolas,monospace;font-size:.92em;background:#eef1f5;padding:1px 5px;border-radius:4px}
small{color:var(--mut)}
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


def prompt_section(biz: dict) -> str:
    services = ", ".join(s["name"] for s in biz.get("services") or []) or "[the services or texts you send]"
    mk = biz.get("marketing") or {}
    promo = f"yes, up to {mk.get('max_per_month')} a month" if mk.get("enabled") else "no"
    prompt = (
        "Use the sms-10dlc skill to register my business for Twilio A2P 10DLC and set up quote texts.\n\n"
        f"Business: {biz['legal_name']}, doing business as {biz['business_name']}, website {biz['website']}.\n"
        f"Services we quote: {services}.\n"
        f"We also want promotional texts: {promo}.\n\n"
        "My Twilio credentials are already in my secrets manager as TWILIO_ACCOUNT_SID and\n"
        "TWILIO_API_KEY_SID / TWILIO_API_KEY_SECRET. Run Twilio commands with:\n"
        "[your command, e.g. op run --env-file=twilio.env.tpl -- <command>]\n\n"
        "Rules: never print, echo, cat or decrypt my credentials to the screen, and never ask me to paste them.\n"
        "Start with the read-only doctor check. For each service, ask me the 1-3 questions you need to price it.\n"
        "Show me every step and its fee, and wait for my yes before anything that costs money or submits a form.")
    return f"""
<section id="prompt"><h2>Start here: the prompt</h2>
<p class="lead">Install the skill, put your Twilio API key in your secrets manager, then paste this into Claude Code. Claude does the writing, checks and API calls; you approve every paid step.</p>
<ol class="tick"><li>Install: run <code>install.sh</code> (Mac/Linux) or <code>install.ps1</code> (Windows) from the skill repo, then restart Claude Code.</li>
<li>In Twilio, create a Standard API key for this job (Console → Account menu → API keys &amp; tokens). Save the Account SID, key SID and secret in your secrets manager (1Password, Doppler, Infisical, SOPS…) as <code>TWILIO_ACCOUNT_SID</code>, <code>TWILIO_API_KEY_SID</code>, <code>TWILIO_API_KEY_SECRET</code>. Never paste them into the chat.</li>
<li>Paste the prompt, filling the bracket with the command your secrets manager uses to run a program with those variables.</li></ol>
<pre>{e(prompt)}</pre>
<div class="stop"><b>Keep secrets out of the chat:</b> the skill reads credentials only from environment variables, never prints them, and shortens every Twilio ID it shows (AC...1234). If a key ever lands in the chat, revoke it in Twilio and make a new one.</div>
</section>"""


def quotes_section(biz: dict, have: set) -> str:
    if not biz.get("services"):
        return ""
    lib = messages.build_messages(biz)
    first = biz["services"][0]["id"]
    rows = "".join(
        f"<tr><td><b>{e(ev['name'])}</b><br><small>{e(ev['sent_by'])}</small></td><td>{e(ev['timing'])}</td>"
        f"<td>{e(ev['by_service'].get(first) or next(iter(ev['by_service'].values())))}</td></tr>"
        for ev in lib["events"])
    svc_rows = "".join(
        f"<tr><td>{e(s['name'][:1].upper() + s['name'][1:])}</td><td>{e(messages.join_questions(s.get('questions', [])) or '-')}</td>"
        f"<td>{e(s.get('turnaround', ''))}</td></tr>" for s in biz["services"])
    return f"""
<section id="quotes"><h2>Quote texts</h2>
<p class="lead">Customers pick services on the quote form and can tick an optional text box. Ticked boxes start a ready-made text sequence for each service; unticked means you call or email instead.</p>
{shots_grid([("quote", "Quote form: services, optional unticked text box, disclosures"), ("playbook", "Playbook: every text, when it goes out, who sends it")], have)}
<p class="label">Services and the questions each one asks</p>
<table><tr><th>Service</th><th>Questions in the first text</th><th>Reply promise</th></tr>{svc_rows}</table>
<p class="label">The texts (shown for {e(biz['services'][0]['name'])})</p>
<table><tr><th>Text</th><th>When</th><th>Message</th></tr>{rows}</table>
<p class="label">Set it up</p>
<ol class="tick"><li>List each service with up to 3 questions and a reply promise in <code>business.json</code>, then run <code>render.py</code> and <code>check.py</code>.</li>
<li>Publish the quote form at {e(biz.get('quote_page_url', ''))}; keep every box unticked and texting optional.</li>
<li>Save each consent (phone, which boxes, time, page, wording) and mark opt-outs at once.</li>
<li>Send "Quote received" and "Service questions" automatically on submit; staff send the rest. Use <code>send.py</code>, your CRM, or an automation tool sending through the Messaging Service. Schedule follow-ups and reminders (Twilio allows 15 minutes to 35 days ahead) and cancel them if the customer replies.</li>
<li>Point incoming replies at the inbox or CRM your team watches; Twilio handles STOP, HELP and START.</li></ol>
</section>"""


def api_section() -> str:
    doctor = ("$ <secrets-run> python scripts/twilio_api.py doctor business.json\n"
              "Account AC...1234: type Full, status active\n"
              "Customer profiles: 1 (1 approved)\n"
              "A2P trust product: BU...5678 twilio-approved\n"
              "Brands: none\n"
              "Next step: brand")
    return f"""
<section id="api"><h2>Automate with an API key</h2>
<p class="lead">With the key in your secrets manager, Claude runs the registration by API. Two things stay manual: upgrading and paying in Twilio, and the one-time Primary Customer Profile, which Twilio only allows in the Console.</p>
<pre>{e(doctor)}</pre>
<table><tr><th>Command</th><th>Does</th><th>Cost</th></tr>
<tr><td><code>doctor</code></td><td>Read-only: what exists, what is next</td><td>Free</td></tr>
<tr><td><code>trust-product</code></td><td>A2P profile, evaluation, submit</td><td>Free</td></tr>
<tr><td><code>brand</code></td><td>Register the brand once (Low-Volume skips paid vetting)</td><td>$4.50 / $46</td></tr>
<tr><td><code>service</code> · <code>number</code></td><td>Messaging Service, buy and attach a number</td><td>Free · about $1.15/month</td></tr>
<tr><td><code>campaign</code></td><td>Submit the campaign from campaign.json</td><td>$15 + monthly</td></tr>
<tr><td><code>status</code></td><td>Brand and campaign status with error codes</td><td>Free</td></tr></table>
<p>Each paid command only prints what it would do and the fee until it is re-run with <code>--approve</code>, which Claude does only after your yes. A campaign made by API may not be editable for free if it fails, so you can choose to submit the campaign in the Console instead.</p>
</section>"""


def _inline_fonts(css: str, base: pathlib.Path, root: pathlib.Path) -> str:
    def sub(m):
        f = (base / m.group(1)).resolve()
        if root not in f.parents or not f.is_file():
            raise ValueError(f"theme font not found inside the theme folder: {m.group(1)}")
        return 'url("data:font/woff2;base64,%s")' % base64.b64encode(f.read_bytes()).decode()
    return re.sub(r"""url\(["']?([^)"':]+\.woff2)["']?\)""", sub, css)


def load_theme(theme_dir) -> dict:
    """Read a theme folder: theme.json lists css files (inlined in order, fonts
    embedded), optional header/footer HTML and attributes for the <html> tag."""
    root = pathlib.Path(theme_dir).resolve()
    cfg = json.loads((root / "theme.json").read_text(encoding="utf-8"))

    def inside(rel: str) -> pathlib.Path:
        f = (root / rel).resolve()
        if root not in f.parents:
            raise ValueError(f"theme file outside the theme folder: {rel}")
        return f

    css = "".join(_inline_fonts(inside(c).read_text(encoding="utf-8"), inside(c).parent, root) for c in cfg["css"])
    part = lambda k: inside(cfg[k]).read_text(encoding="utf-8") if cfg.get(k) else ""
    return {"css": css, "header": part("header"), "footer": part("footer"), "html_attrs": cfg.get("html_attrs", "")}


def build(biz: dict, render_out, guide_dir, shots_dir, theme_dir=None) -> pathlib.Path:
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

    toc = [("s0", "Overview"), ("prompt", "Start here"), ("s1", "Legal pages")]
    if biz.get("services"):
        toc.append(("quotes", "Quote texts"))
    toc += [("s2", "Trust Hub"), ("s3", "Brand"), ("s4", "Messaging Service"), ("s5", "Campaign"),
            ("s6", "Launch"), ("api", "API key"), ("s7", "Rejections")]
    nav = "".join(f'<a href="#{i}">{t}</a>' for i, t in toc)
    prompt_html, quotes_html, api_html = prompt_section(biz), quotes_section(biz, have), api_section()

    body = f"""
<header class="hero"><div class="in">
<div class="kick stz-dash-heading">Texting setup guide · updated {updated}</div>
<h1>Text your customers legally with Twilio A2P 10DLC</h1>
<p>The step-by-step path {name} follows to register its business, brand and texting campaign with US carriers, with the sign-up page, SMS terms and privacy policy carriers expect to see.</p>
</div></header>
<nav class="toc"><div class="in">{nav}</div></nav>
<main class="in" id="main">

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
{prompt_html}

<section id="s1"><h2><span class="num stz-numeral-outline stz-numeral-outline--sm">1</span>Legal pages</h2>
<p class="lead">These are the terms and policy pages to add to your website. Carriers open them during review. They must be public (no login) and the links must match the ones in the campaign.</p>
{shots_grid([("signup", "Opt-in page: unchecked boxes, rates, frequency, HELP/STOP, links"), ("terms", "SMS Terms: HELP and STOP in bold, carrier disclaimer"), ("privacy", "Privacy Policy: no selling or sharing of SMS opt-in data")], have)}
<table><tr><th>Page</th><th>Must include</th></tr>
<tr><td>Opt-in page<br><small>{e(biz['sms_page_url'])}</small></td><td>Phone field; consent box that starts unchecked; business name; message types; "Msg frequency varies"; "Msg &amp; data rates may apply"; HELP and STOP; links to terms and privacy. Marketing on its own unchecked box and never required to buy.</td></tr>
<tr><td>SMS terms<br><small>{e(biz['terms_url'])}</small></td><td>Program name and description, rates, frequency, support contact, <b>HELP and STOP in bold</b>, "Carriers are not liable for any delayed or undelivered messages", privacy link.</td></tr>
<tr><td>Privacy policy<br><small>{e(biz['privacy_url'])}</small></td><td>What is collected and why, and: "We do not sell or share your SMS opt-in data or personal information with third parties for marketing purposes."</td></tr></table>
</section>

{quotes_html}
<section id="s2"><h2><span class="num stz-numeral-outline stz-numeral-outline--sm">2</span>Twilio account and Trust Hub profile</h2>
<p class="lead">Upgrade the account, then verify the business. Use the Trust Hub screens, not the A2P wizard, so nothing is charged yet.</p>
<div class="path">Console → Trust Hub → Customer Profiles → Primary Business Profile → Get Started</div>
{shots_grid([("trust-hub", "Trust Hub customer profile")], have)}
<p>Enter the legal name exactly as on the IRS letter, business type, industry, EIN (type it yourself), website, the IRS address, and an authorized representative with a business email. Approval usually takes up to 72 hours.</p>
</section>

<section id="s3"><h2><span class="num stz-numeral-outline stz-numeral-outline--sm">3</span>Brand</h2>
<div class="path">Console → Messaging → Regulatory Compliance → Onboarding (A2P 10DLC)</div>
{shots_grid([("brand", "Brand registration")], have)}
<table><tr><th>Type</th><th>When</th><th>Fee</th></tr>
<tr><td>Low-Volume Standard</td><td>Has an EIN, under 2,000 texts a day to T-Mobile</td><td>$4.50 once</td></tr>
<tr><td>Standard</td><td>Has an EIN, higher volume</td><td>$46 once (includes vetting)</td></tr>
<tr><td>Sole Proprietor</td><td>No EIN at all; one number only</td><td>$4.50 once</td></tr></table>
{stop("check every field against the IRS letter before you submit. A failed Console brand has to be deleted and resubmitted, which charges the fee again.")}
</section>

<section id="s4"><h2><span class="num stz-numeral-outline stz-numeral-outline--sm">4</span>Messaging Service and number</h2>
<div class="path">Console → Messaging → Services → Create Messaging Service → Add Senders</div>
{shots_grid([("messaging-service", "Messaging Service sender pool")], have)}
<p>Name the service after the program, add every number you will text from, and turn on Advanced Opt-Out with the HELP and STOP replies below. One service holds one campaign; never delete it later (a new service needs a new $15 campaign).</p>
</section>

<section id="s5"><h2><span class="num stz-numeral-outline stz-numeral-outline--sm">5</span>Campaign</h2>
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

<section id="s6"><h2><span class="num stz-numeral-outline stz-numeral-outline--sm">6</span>Launch and stay compliant</h2>
{shots_grid([("campaign-status", "Campaign status"), ("phone", "Confirmation, HELP and STOP on a test phone")], have)}
<ul class="tick"><li>When the campaign shows <b>Verified</b>, sign up a test phone, then reply HELP and STOP and check the replies.</li>
<li>Keep a consent record for every number: date and time, page, exact wording shown, boxes ticked.</li>
<li>Put the business name in every text and only text about what people agreed to.</li>
<li>Honor STOP at once; send between 8 a.m. and 9 p.m. local time; no bit.ly-style shorteners.</li></ul>
</section>

{api_html}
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
    theme = load_theme(theme_dir) if theme_dir else {"css": CSS, "header": "", "footer": "", "html_attrs": ""}
    attrs = (" " + theme["html_attrs"]) if theme["html_attrs"] else ""
    page = (f'<!DOCTYPE html><html lang="en"{attrs}><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>Twilio A2P 10DLC setup guide | {name}</title><style>{theme["css"]}</style></head>'
            f'<body>{theme["header"]}{body}{theme["footer"]}</body></html>')
    target = guide / "index.html"
    target.write_text(page, encoding="utf-8")
    return target


def main(argv: list[str]) -> int:
    args = argv[1:]
    opts = {"--shots": None, "--theme": None}
    for flag in opts:
        if flag in args:
            i = args.index(flag)
            if i + 1 >= len(args):
                print(__doc__)
                return 2
            opts[flag] = args[i + 1]
            args = args[:i] + args[i + 2:]
    if len(args) != 3:
        print(__doc__)
        return 2
    biz = json.loads(pathlib.Path(args[0]).read_text(encoding="utf-8"))
    print(f"guide written to {build(biz, args[1], args[2], opts["--shots"], opts["--theme"])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
