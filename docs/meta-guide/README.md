# Meta guide: how Facebook, Instagram, business accounts and the API fit together

Written 27 Nov 2026 while setting up Instagram posting for TechWithDP (`video_manager`).
Meta renames menus often. The **concepts** here are stable; the exact button names may drift.

Read in this order:

| # | File | Answers |
|---|------|---------|
| 1 | [01-the-big-picture.md](01-the-big-picture.md) | Who owns what? What is Meta, Facebook, Instagram, Accounts Center? |
| 2 | [02-accounts-and-assets.md](02-accounts-and-assets.md) | Profile vs Page vs Instagram professional account vs business portfolio. **Why a business account at all?** |
| 3 | [03-developer-platform.md](03-developer-platform.md) | Meta app, permissions, tokens, Development vs Live, app review, the two login routes |
| 4 | [04-how-our-posting-works.md](04-how-our-posting-works.md) | What our code calls, step by step, and what our setup looks like |
| 5 | [05-troubleshooting-and-checklists.md](05-troubleshooting-and-checklists.md) | Every error we hit and why, plus a checklist for the next channel or platform |
| 6 | [06-glossary.md](06-glossary.md) | One-line definitions |

Pictures (SVG is the source, PNG is the same image for quick viewing):

1. `images/01-meta-ecosystem.png`: the whole Meta map, top to bottom.
2. `images/02-our-setup.png`: our actual objects and how a video travels.
3. `images/03-instagram-posting-sequence.png`: the four API calls that publish one Reel.

No secrets are stored in this folder. Tokens live only in `/Users/ddp/Desktop/video_manager/.env`.
