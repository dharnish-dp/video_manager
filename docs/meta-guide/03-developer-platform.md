# 3. The developer platform

## What is a Meta app?
A **Meta app** (ours is `withdp`) is the identity your *code* uses when it talks to Meta.
Your code never logs in as you. It presents an access token that was issued to the app.

- **Type: Business.** Fits apps that manage business assets.
- **Roles.** Admin, Developer, Tester, and (for Instagram) **Instagram Tester**. People and Instagram accounts need a role while the app is in Development mode.
- **Products.** Add-ons switched on per app. We use **Instagram** (setup name "API setup with Unified login").

## Development mode vs Live mode
| | Development | Live |
|---|---|---|
| Who can use the app | Only people with a role on the app (you) | Anyone, if permissions are approved |
| Needs app review for permissions | **No** | **Yes**, for "advanced access" |
| Needs privacy policy URL, data deletion URL, etc. | No | Yes |
| Fits our use | **Yes.** We post only to our own account. | Not needed |

So: **stay in Development**. App review only matters if you want to post to *other people's* accounts.

## Permissions (scopes)
A permission is a named ability, such as `instagram_content_publish` ("may publish to Instagram").
The token holds a list of them. A call fails with `(#10)` or `(#200)` when a needed one is missing.

We need only:
- `instagram_basic`: read the account.
- `instagram_content_publish`: publish Reels.

Our token also carries `ads_*`, comments and messages permissions, because they were pre-ticked when the configuration was created. They are unused. A tighter token is safer if it ever leaks.

## Access tokens
A token is a long string that proves "this app may act on these assets". Treat it like a password.

| Token type | Lifetime | Typical source | Our use |
|-----------|----------|----------------|---------|
| Short-lived user token | about 1-2 hours | Graph API Explorer | Used once to start the Page route; discarded |
| Long-lived user token | about 60 days | Exchange of the above | Not used |
| Page token (from a long-lived user token) | never expires | `/me/accounts` | Needed only for the Page / Facebook route |
| **System-user token** | **never expires** | Business settings or app setup "Generate token" | **What `.env` holds** |

You can inspect any token with `debug_token` (app id + secret needed). It tells you the type, whether it is valid, when it expires and its scopes. We used this repeatedly to diagnose problems.

## The two login routes
- **Facebook Login route**: host `graph.facebook.com`, needs a Facebook Page linked to the Instagram account. Meta labels this setup "legacy".
- **Instagram Login route**: host `graph.instagram.com`, tokens that start `IGAA...` or similar, no Page. Used when someone signs in with Instagram directly.
- **Unified login**: Meta's newer wrapper. Its "Generate token" button produced an **`EAA...` system-user token that works on `graph.facebook.com`**. We tested `graph.instagram.com` with it and got "Cannot parse access token", so the poster correctly uses `graph.facebook.com`.

Lesson: judge by the token, not by the dashboard's name for the setup. Test the host with a read-only call.

## Useful read-only checks (safe, post nothing)
Replace `TOKEN` and `IGID`. Never paste real tokens into chats or commits.
```bash
# who is this token and what can it do?
curl -s "https://graph.facebook.com/debug_token?input_token=TOKEN&access_token=APPID|APPSECRET"
# can it see the Instagram account?
curl -s "https://graph.facebook.com/v21.0/IGID?fields=username,media_count&access_token=TOKEN"
```

## API versions
URLs include a version (`v21.0`). Meta retires old versions after roughly two years. `config.yaml` has `instagram.graph_version`; raise it deliberately and re-test when needed.
