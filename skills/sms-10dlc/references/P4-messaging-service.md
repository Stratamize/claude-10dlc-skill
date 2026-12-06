# P4 Messaging Service and number

1. Console: **Messaging → Services → Create Messaging Service.** Name it after the program (e.g. "Acme Text Alerts"). Use case: "Notify my users" or as closest. Free.
2. Sender pool: **Add Senders → Phone Number.** If the business has no Twilio number yet, buy one local number in their area code (Phone Numbers → Buy a number, SMS capable). About $1.15/month.
3. Opt-out tab: turn on **Advanced Opt-Out** and paste `help_message` and `opt_out_message` from `out/campaign.md`, so the live replies match the campaign. (Once on, it can only be turned off through Twilio Support.)
4. Integration: set the inbound webhook if the business has software that reads replies; otherwise leave the default.

## STOP 3

Buying a number is a purchase. Show the owner the number, its monthly price and the account it bills to; buy only after a clear yes.

## Rules

- One Messaging Service links to one campaign. Never delete or replace the service once a campaign is on it: a new service needs a new campaign and a new $15.
- Add every number the business will text from **before** submitting the campaign.
