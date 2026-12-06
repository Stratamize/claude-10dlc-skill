# P1 Legal pages: opt-in, SMS terms, privacy policy

## Build

```
python scripts/render.py business.json out/
python scripts/check.py out/ business.json
```

Output: `out/sms/index.html` (opt-in form), `out/sms/terms.html`, `out/privacy/index.html`, `out/campaign.json`, `out/campaign.md`.

## What carriers look for (and what the templates already do)

Opt-in page:
- Mobile number field and a consent checkbox that starts **unchecked**.
- Business name, what messages they will get, "Msg frequency varies" (or a number per month), "Msg & data rates may apply", HELP and STOP instructions, links to SMS Terms and Privacy Policy, a clear submit button.
- Marketing texts on a **separate** unchecked box. "Consent is not a condition of purchase."
- SMS consent must not be bundled into general website terms or required to buy.

SMS terms:
- Program name and description, "Message and data rates may apply", frequency, support contact, **HELP and STOP instructions in bold**, "Carriers are not liable for any delayed or undelivered messages", link to the privacy policy.

Privacy policy:
- Titled "Privacy Policy", names the business, says what data is collected and how it is used.
- The key sentence: "We do not sell or share your SMS opt-in data or personal information with third parties for marketing purposes."

## Publish

The owner (or their web person) publishes the three pages at the URLs in `business.json`. If the site uses a builder (WordPress, Wix, Squarespace, Shopify), paste the page body into a new page and keep the wording; the form can post to their existing form tool as long as the checkbox stays unchecked by default and the wording is unchanged.

If the real form is behind a login, publish a public page with a screenshot of the form and its wording, and use that URL in the campaign.

Then: `python scripts/check.py --live business.json` must print PASS.

## STOP 1

Show the owner the three live URLs and the PASS line. Continue only after they approve the wording.
