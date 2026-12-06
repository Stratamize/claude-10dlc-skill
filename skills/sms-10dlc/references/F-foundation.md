# F Foundation: business.json

Goal: one `business.json` with true facts, copied from `examples/sample-business/business.json`.

## Collect from the owner (ask only for what is missing)

| Field | Where it comes from | Notes |
|---|---|---|
| `business_name` | Name customers know (DBA) | Goes in every text. |
| `legal_name` | IRS CP 575 or 147C letter | Not the W-9. If the name spans lines above the address, use all lines. Never the care-of (`%`) line. |
| `website` | Live public site | Must load without a login and clearly belong to the business. |
| `sms_page_url`, `terms_url`, `privacy_url` | Where P1 pages will live | Same domain as the website. https only. |
| `support_email`, `privacy_email` | Business-domain mailboxes | No gmail / yahoo / outlook: brands fail on consumer domains. |
| `support_phone` | Number customers can call | |
| `address` | Address on the IRS record | Must match the Trust Hub profile. |
| `program_name` | e.g. "Acme Text Alerts" | |
| `transactional.what` | What account texts they send | e.g. "appointment reminders and order updates". |
| `marketing` | Only if they send promotions | `enabled`, `what`, `max_per_month`. Marketing needs its own unchecked box (written consent). |
| `services` | Service businesses that quote | List of `id`, `name`, up to 3 `questions`, `turnaround`. Drives the quote form and per-service texts (`Q-quote-texts.md`). |
| `quote_page_url` | Where the quote form will live | Required when `services` is set. |
| `review_url` | Optional | Full link for the "job complete" text. No shorteners. |
| `api` | Only for the API path | `brand_type` (`LOW_VOLUME_STANDARD` or `STANDARD`), `company_type` (`private`, `public`, `non-profit`), `brand_contact_email` (business domain), `area_code` for the number. Never credentials. |
| `use_case` | Optional | Default: `LOW_VOLUME` (Low Volume Mixed) if marketing is on, else `ACCOUNT_NOTIFICATION`. Use a Standard use case if they will send more than 2,000 segments a day to T-Mobile. |
| `updated` | Today's date | |

The EIN is **not** stored in `business.json`. The owner types it into Twilio.

## Check before moving on

- Forbidden content: cannabis/CBD, alcohol, firearms, tobacco/vape, sex, hate, payday loans, third-party debt collection, debt relief, credit repair, crypto, gambling, lead generation for others. These are refused regardless of consent. Stop and tell the owner.
- New EIN (under about 90 days)? Brand vetting may fail until it propagates. Tell the owner.
- Run `python scripts/render.py business.json out/`. It prints every problem with the file. Fix all of them.
