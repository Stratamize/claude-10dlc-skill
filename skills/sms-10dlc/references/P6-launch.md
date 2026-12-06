# P6 Launch, test, keep it clean

## Status

Console → Regulatory Compliance → Campaigns. PENDING / IN_PROGRESS → VERIFIED or FAILED. If FAILED, open the campaign, read every listed reason, look each one up in `references/rejections.md`, fix the pages or copy, re-run `check.py --live`, then **Edit Campaign → Update** (same campaign, no new fee). Content, spam or fraud rejections (30883 / 30884 / 30885) cannot be edited: appeal through Twilio Support.

## Test once VERIFIED

1. Sign up a test phone on the live opt-in page.
2. Send the confirmation text (`opt_in_message`).
3. Reply HELP: the help message must come back.
4. Reply STOP: the opt-out message must come back, then no more texts. Reply START to rejoin.

## Keep consent records

For every number: date and time, page URL, the exact checkbox wording shown, which boxes were ticked, IP address, and the confirmation text sent. Keep them at least until the person opts out (Twilio can ask for proof).

## Day-to-day rules for the business

- Business name in every text. Text only about what the person agreed to; new topic = new consent.
- Honor STOP and its variants at once (STOP, STOPALL, UNSUBSCRIBE, CANCEL, END, QUIT, REVOKE, OPTOUT). Never retry a send that fails with error 21610 (opted out).
- Send between 8 a.m. and 9 p.m. in the recipient's time zone; some states are stricter for marketing.
- No public link shorteners. No spreading the same text across many numbers to dodge filters.
- Re-confirm consent if a long time has passed since the person signed up.
