# Rejections and errors: cause and fix

| Code | Meaning | Fix |
|---|---|---|
| 30034 | Message sent from a 10DLC number with no approved campaign | Finish brand + campaign; add the number to the campaign's Messaging Service sender pool. Sole Proprietor allows one number only. |
| 30882 | Terms and conditions problem: no T&C URL, consent buried in general terms, opt-in data shared, lead generation | Publish the P1 terms page, put its URL in the campaign, keep SMS consent on its own checkbox. |
| 30908 | Privacy policy problem: missing URL, says data is shared for marketing, missing rates/frequency disclosures | Publish the P1 privacy page with the "do not sell or share" sentence; add the URL. |
| 30886 | Description too vague | Say who sends, who receives and why (`description` in campaign.json already does). |
| 30892 | Public URL shortener in samples | Use full links on the business's own domain. |
| 30893 | Sample messages problem | Brand name in each, "Reply STOP" in one, match the use case, 2-5 samples. |
| 30883 / 30884 / 30885 | Content, spam or fraud rejection | Cannot be fixed by editing. Appeal through Twilio Support. Never delete and recreate. |
| 30897 | Disallowed content | Forbidden category (see F-foundation). Not fixable by rewording. |
| 21610 | Recipient opted out | Do not retry. Only the recipient can rejoin by texting START. |

## Common brand failures

- Legal name, EIN or address not matching the IRS record (use the CP 575 / 147C letter, not the W-9).
- Website dead, parked, password-protected or unrelated to the business name.
- Contact email on a free domain (gmail, yahoo…) or a distribution list.
- New EIN not yet in vetting databases (can take 30-90 days).

## The fix rule

Fix the cause, re-run `check.py --live`, then edit and resubmit the **same** brand or campaign. Deleting and recreating charges the fee again.
