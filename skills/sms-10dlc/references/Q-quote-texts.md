# Q Quote texts for service businesses

For businesses that quote jobs (HVAC, plumbing, cleaning, landscaping, roofing, auto, salons, movers…). Customers pick services on a quote form, tick an optional text box, and get ready-made texts at each stage of the quote.

## How it works

```mermaid
flowchart LR
  F[Quote form: services ticked + optional text box] --> A[Quote received + service questions: automatic]
  A --> R[Customer replies with details / photo]
  R --> Q[Quote ready: staff]
  Q -->|no reply in 2 days| FU[Follow-up: scheduled]
  Q -->|YES| B[Booked: confirm]
  FU -->|YES| B
  B --> RM[Reminder 24 h before: scheduled]
  RM --> OW[On the way: staff]
  OW --> D[Job done + review link]
```

| Text | When | Sent by |
|---|---|---|
| Quote received | Right after the form, only if the text box was ticked | Automatic |
| Service questions | With the first text, from the service's own questions | Automatic |
| Quote ready | When staff finishes the price | Staff |
| Quote follow-up | 2 days later if no reply (schedule it; cancel if they reply) | Scheduled |
| Booking confirmed | When they book | Staff or automatic |
| Appointment reminder | 24 hours before (scheduled) | Scheduled |
| On the way | When the tech heads out | Staff |
| Job complete | After the visit, with the review link if set | Staff |
| Promotion | Only to numbers that ticked the promotional box, within the monthly limit | Staff |

## Set it up

1. **List the services** in `business.json` under `services`: `id` (lowercase-with-dashes), `name` as customers say it, up to 3 short `questions` you need to price it (written to follow "please reply with …"), and a `turnaround` ("within 2 business hours"). Add `quote_page_url` and, if you want review requests, `review_url` (full link on a domain you control or your review profile, never a shortener). Ask the owner for these; do not guess prices or promises.
2. **Render**: `python scripts/render.py business.json out/`. You get `out/quote/index.html` (the quote form), `out/messages.json` (every text, per service), `out/messages/index.html` (the playbook staff read), and campaign samples that already cover the quote texts.
3. **Check**: `python scripts/check.py out/ business.json`. It fails any text over 320 characters with sample values (2 segments), any text without the brand name or STOP, and a quote form that requires texting.
4. **Publish the quote form** on the website at `quote_page_url`. Any form tool works if it keeps the wording, keeps every box unticked by default, and does not make the text box required.
5. **Record consent** for every submission in `consent.csv` (or the CRM): `phone,transactional,marketing,opted_in_at,source,opted_out_at`, plus the exact wording shown and the IP if the form tool captures it. When a customer texts STOP, fill `opted_out_at` at once.
6. **Register the campaign** (P5 or the API path) after the quote form is live, so the message flow and samples match what customers see.
7. **Send the texts**, any of these ways:
   - `scripts/send.py`: one text at a time from the library. It refuses numbers without consent, numbers that opted out, and promos to people without marketing consent. `--send-at` schedules follow-ups and reminders (Twilio allows 15 minutes to 35 days ahead). Dry run unless `--send`.
   - An automation tool or CRM that can call Twilio: copy each text from `messages.json`, trigger "Quote received" + "Service questions" on form submit, and the rest from staff actions. Send through the Messaging Service (not a single From number).
   - Twilio Content Template Builder in the Console, if the team wants the texts stored inside Twilio.
8. **Replies**: customers will reply to the questions and to YES / C / R prompts. Point the Messaging Service's incoming-message webhook at the CRM or inbox the team watches, or check replies in the Console. STOP, HELP and START are handled by Twilio (Advanced Opt-Out).

## Rules

- Text only after the box was ticked. The quote itself must never depend on agreeing to texts.
- Only the texts in the library (or ones covered by the campaign samples and description). Adding a new kind of text later, such as payment links, may need the campaign updated.
- Promotions only to marketing consent, never more than `max_per_month`.
- Keep each text short: under 320 characters keeps it to 2 segments.
