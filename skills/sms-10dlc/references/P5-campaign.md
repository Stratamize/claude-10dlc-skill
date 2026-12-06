# P5 Campaign registration

Console path: **Messaging → Regulatory Compliance → Campaigns → Register / Create** → pick the approved brand and the P4 Messaging Service. Create campaigns in the Console, not the API: Console campaigns can be edited and resubmitted for free if they fail.

## Fill from `out/campaign.md`

| Console field | campaign.json key |
|---|---|
| Use case | `use_case` (Low Volume Mixed = `LOW_VOLUME`) |
| Campaign description | `description` |
| Message flow / how users opt in | `message_flow` |
| Privacy Policy URL | `privacy_policy_url` |
| Terms and Conditions URL | `terms_and_conditions_url` |
| Sample messages (2-5) | `message_samples` |
| Embedded links / phone numbers | `has_embedded_links` / `has_embedded_phone` |
| Opt-in, opt-out, help keywords and messages | `opt_in_*`, `opt_out_*`, `help_*` |
| Age-gated, direct lending | No (unless true) |

Edit the samples so they match the texts the business will really send (keep the brand name, `[brackets]` for variables, and "Reply STOP" in at least one). Every kind of message the business will send needs a matching sample. Full links on the business's own domain only: no bit.ly or other public shorteners. Then re-run `check.py`.

## STOP 4

Show the owner a screenshot of the filled form, the use case and the fees: $15 one-time vetting (non-refundable) plus the monthly campaign fee ($1.50 Low Volume Mixed, $10 standard use cases, as read 2026-12-05). Submit once after a clear yes. Write down the campaign SID.

Review takes up to about 5 business days for standard use cases.
