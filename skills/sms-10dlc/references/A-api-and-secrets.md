# A API path and secrets

With a Twilio API key in a secrets manager, Claude runs most of the registration through the API instead of clicking the Console.

## What the API can and cannot do

| Step | API? | Notes |
|---|---|---|
| Upgrade from trial, payment | No | Owner, in the Console |
| Primary Customer Profile (Trust Hub) | **No** | Twilio allows it in the Console only (one time, free). Claude can fill it with Claude in Chrome; the owner types the EIN |
| A2P trust product | Yes | `twilio_api.py trust-product` (free) |
| Brand | Yes | `twilio_api.py brand` ($4.50 / $46). The API brand can be resubmitted free if it fails |
| Messaging Service | Yes | `twilio_api.py service` (free). Advanced Opt-Out is turned on in the Console |
| Number | Yes | `twilio_api.py number` (~$1.15/month) |
| Campaign | Yes, with a caveat | `twilio_api.py campaign` ($15 + monthly). A failed API-made campaign may not be editable for free; the Console path keeps free edits. Tell the owner and let them pick |
| Sending texts | Yes | `send.py` |

Always start with `python scripts/twilio_api.py doctor business.json`: read-only, it reports what exists and the next step. Every step without `--approve` only prints what it would do and the fee. Run it again with `--approve` only after the owner says yes in chat.

## Credentials

Environment variables only:

| Variable | |
|---|---|
| `TWILIO_ACCOUNT_SID` | required |
| `TWILIO_API_KEY_SID` + `TWILIO_API_KEY_SECRET` | preferred: a Standard API key made for this job, revocable on its own |
| `TWILIO_AUTH_TOKEN` | fallback |
| `TWILIO_MESSAGING_SERVICE_SID` | for `send.py`, or it reads `state.json` |

Load them at run time from the secrets manager, for example:

```
sops exec-env secrets.enc.yaml 'python scripts/twilio_api.py doctor business.json'
op run --env-file=twilio.env.tpl -- python scripts/twilio_api.py doctor business.json
doppler run -- python scripts/twilio_api.py doctor business.json
infisical run -- python scripts/twilio_api.py doctor business.json
```

## Secret rules for Claude (not optional)

1. Never ask the user to paste a key, token or password into chat. If one is pasted anyway, do not repeat it, do not use it, and tell the user to revoke it in Twilio and create a new one.
2. Never print a secret. Do not run `env`, `printenv`, `set`, `echo $TWILIO_…`, `cat .env`, `type .env`, `sops -d` / `sops decrypt` to the screen, `op read`, `doppler secrets` or `curl -v`, and never put a secret on a command line (`curl -u AC…:token`). Command lines and their output land in the transcript.
3. Run Twilio calls only through `twilio_api.py` and `send.py`. They read the environment, never print credentials, and shorten every SID they print (`AC...1234`).
4. Never write a secret to any file: not `business.json`, `state.json`, logs, commits, issue comments, guides or screenshots. `state.json` holds resource SIDs only and is git-ignored.
5. Before any commit or share, scan the changes for `AC`/`SK` followed by 32 hex characters and for anything that looks like a token; stop if found.
6. Blur account, brand, campaign and service SIDs, balances and phone numbers in Console screenshots.
7. If a command fails with an auth error, say which variable is missing; never try to show its value to debug it.
