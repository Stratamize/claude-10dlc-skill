# G Guide: a shareable HTML write-up

```
python scripts/build_guide.py business.json out/ guide/ [--shots shots/]
```

Builds `guide/index.html` plus `guide/img/`: a step-by-step guide for this business (or the sample business for a white-label version) with the rendered pages, the campaign copy and the fee table filled in.

## Screenshots

Put PNGs in a `shots/` folder; the guide picks up any of these names:

| File | What to capture |
|---|---|
| `signup.png`, `terms.png`, `privacy.png` | The rendered pages (open them over `python -m http.server` and screenshot with Claude in Chrome) |
| `trust-hub.png` | Trust Hub → Customer Profiles screen |
| `brand.png` | The brand registration screen |
| `messaging-service.png` | The Messaging Service sender pool |
| `campaign.png` | The campaign form |
| `campaign-status.png` | The campaign list showing status |

Before saving any Console screenshot, hide private data in the page first with a JavaScript call that blurs it (account SIDs `AC…`, brand `BN…`, campaign `QE…`, profile `BU…`, service `MG…` IDs, balances, phone numbers, emails, EIN, names): for example `document.querySelectorAll('body *')` text nodes matching those patterns → `filter: blur(6px)`. Then look at the screenshot yourself before it goes in the guide.

## Share

Publish `guide/` with whatever page host the user names. Do not choose a public host for them.
