# 1. The big picture

![Meta ecosystem](images/01-meta-ecosystem.png)

## Companies and products
- **Meta Platforms** is the company. It owns Facebook, Instagram, WhatsApp, Messenger and Threads.
- Facebook and Instagram were separate companies. Meta bought Instagram in 2012. For years they stayed technically separate, with separate logins, and they have been joined together step by step ever since.
- That history is why setup feels confusing: some parts are "Instagram things", some are "Facebook things", and some are glue added later.

## The glue: Accounts Center
- **Accounts Center** links your Facebook and Instagram identities so they can share login and settings.
- The row "Facebook: tech.with.dp" you saw on the Instagram edit-profile page comes from it.
- Linking in Accounts Center does **not** make something a Facebook Page. That mistake cost us an hour: `tech.with.dp` on Facebook looked like a Page, but it was a profile in professional mode. The API only lists real Pages.

## The two websites you use as a developer
| Site | Purpose |
|------|---------|
| `developers.facebook.com` | Create **apps**, pick permissions, generate tokens, switch Development/Live. |
| `business.facebook.com` | Business settings: **business portfolio**, which Pages / Instagram accounts / apps / system users it owns, who has access. |

They are separate sites that share one login (your Facebook profile). An app lives on the first site but is **owned by** a portfolio from the second.

## One shared API
Facebook, Instagram, WhatsApp and others are all reached through Meta's **Graph API** (`graph.facebook.com`).
Instagram also offers a second host (`graph.instagram.com`) for tokens that come from an Instagram login.
See [03-developer-platform.md](03-developer-platform.md).
