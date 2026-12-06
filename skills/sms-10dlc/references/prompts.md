# Prompts to paste into Claude Code

Install the skill first (`install.sh` or `install.ps1`). Put the Twilio credentials in your secrets manager (see `A-api-and-secrets.md`). Never paste a key into chat.

## Full setup (API key in a secrets manager)

```
Use the sms-10dlc skill to register my business for Twilio A2P 10DLC and set up quote texts.

Business: [legal name], doing business as [name customers know], website [https://…].
Services we quote: [service 1], [service 2], [service 3].
We also want promotional texts: [yes, up to N a month / no].

My Twilio credentials are already in my secrets manager as TWILIO_ACCOUNT_SID and
TWILIO_API_KEY_SID / TWILIO_API_KEY_SECRET. Run Twilio commands with:
[sops exec-env secrets.enc.yaml '<command>' | op run --env-file=twilio.env.tpl -- <command> | doppler run -- <command>]

Rules: never print, echo, cat or decrypt my credentials to the screen, and never ask me to paste them.
Start with the read-only doctor check. For each service, ask me the 1-3 questions you need to price it.
Show me every step and its fee, and wait for my yes before anything that costs money or submits a form.
```

## Pages only (no Twilio yet)

```
Use the sms-10dlc skill in PAGES mode for [business], website [https://…]. Services: [list].
Build the quote form, SMS terms, privacy policy and text playbook, and run the checks.
```

## Fix a rejection

```
Use the sms-10dlc skill in FIX mode. My campaign failed with [error codes / reason text].
Credentials are loaded with [command]. Do not print them. Find the cause, fix the pages or copy,
and show me the edit before resubmitting. Never delete and recreate the campaign.
```

## Send a quote text

```
Use the sms-10dlc skill to send the "quote ready" text for [service] to [+1XXXXXXXXXX],
first name [Ann], quote [$240]. Check consent.csv first and show me the dry run before sending.
Credentials are loaded with [command].
```
