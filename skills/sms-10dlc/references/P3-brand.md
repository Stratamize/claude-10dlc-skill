# P3 Brand registration

Console path: **Messaging → Regulatory Compliance → Onboarding (A2P 10DLC)** → choose the approved Primary Customer Profile → brand.

## Pick the brand type

| Type | Use when | One-time fee* | T-Mobile daily cap |
|---|---|---|---|
| Sole Proprietor | No EIN at all | $4.50 | 1,000 segments, one number only |
| Low-Volume Standard | Has an EIN, under 2,000 segments a day | $4.50 (no secondary vetting) | 2,000 |
| Standard | Has an EIN, more volume | $46 ($4.50 + $41.50 vetting) | Set by trust score |

*Fees from Twilio's "Pricing and Fees for A2P 10DLC Service" page, read 2026-12-05. Re-check before quoting (`references/fees.md`).

A business with an EIN cannot register as Sole Proprietor. Public for-profit companies also pass an Authentication Plus email check ($12.50 per retry).

## Before submit

- Data matches the IRS record exactly (number one cause of brand failure).
- Website, email domain and brand name clearly belong to the same business.
- Look at the brand list first: never create a second brand for the same EIN.

## STOP 2

Show the owner: brand type, legal name, EIN last 4 digits only, address, website, contact email, and the fee. Submit once after a clear yes. Never press submit twice; if the page hangs, reload and check the brand list.

## If the brand fails

Fix the Trust Hub profile data, then resubmit the same brand (Twilio allows a few free resubmissions). A brand made in the Console can only be deleted and resubmitted, which is a new $4.50: so get it right first time. Standard vetting rejections can be appealed ($11).
