# 5. Troubleshooting and checklists

## Errors we actually hit, and what each meant
| What we saw | Real cause | Fix |
|-------------|-----------|-----|
| `(#10) This endpoint requires 'pages_read_engagement' ...` when reading the Instagram id | The token was a **user** token; that route wants a **Page** token, and the user had no Page | Use a Page token (Facebook route) or a system-user token (what we did) |
| `me/accounts` returned `[]` although permissions were granted | The Facebook login ("Dharnish DP") managed **no Pages**. `tech.with.dp` on Facebook was a profile in professional mode, not a Page | Create a real Page, or use the system-user route |
| `granular_scopes` had no Page or Instagram ids | The Facebook consent pop-up was approved without ticking any Page or account | Re-run the pop-up and tick assets, or remove the app at `facebook.com/settings?tab=business_tools` and redo |
| `INSTAGRAM_USER_ID` was `tech.with.dp` | The *username* was pasted, but the API needs the *numeric* id | The numeric id (`17841...`) is shown next to the account on the app's Instagram setup page |
| "Business Name Not Allowed" | Portfolio name `ideawithdp` rejected by validation | Use `Ideawithdp` (capital, letters only) |
| "No compatible configurations found" | The Unified login setup needs a configuration | Create one: login variation General, System-user access token, assets: the Instagram account |
| "Log in to Business Tools from Meta" with two buttons | Meta asks which identity authorises the token | Choose **Continue with Instagram** (the account that owns the Reel) |
| `graph.instagram.com` said "Cannot parse access token" | The token is an `EAA...` system-user token, which belongs to `graph.facebook.com` | Keep the poster on `graph.facebook.com` |
| Token expired within about an hour | It was a short-lived Explorer token | Do not store Explorer tokens; use the system-user token |
| `post --dry-run` would consume the queued video | Dry run still writes `posted` and deletes the file | Do not dry-run on the real DB (see doc 4) |

## Quick diagnostic order
1. **Is the token alive?** `debug_token`: `is_valid`, `type`, `expires_at`, `scopes`.
2. **Can it see the account?** `GET /{ig-id}?fields=username,media_count`.
3. **Is the account professional and in the portfolio?** Business settings, Accounts, Instagram accounts.
4. **Is the person/Instagram account allowed on the app?** App roles (Instagram Tester accepted).
5. **Only then** look at the video: vertical 9:16, MP4/MOV, H.264 + AAC, 3 s to 15 minutes.

## Checklist: add another Instagram account (e.g. TradeWithDP)
- [ ] Switch the Instagram account to Professional.
- [ ] Add it to the business portfolio (Business settings, Accounts, Instagram accounts).
- [ ] Add it as **Instagram Tester** on the app and accept the invite on Instagram.
- [ ] On the app's Instagram setup page, add the account, **Generate token**, copy the numeric id.
- [ ] Create a separate `tradewithdp/.env` and `config.yaml` (separate bot, group, token, ids).
- [ ] Read-only check with `debug_token` and the `IGID` lookup. Then one real post.

## Checklist: Facebook Page posting later
- [ ] Create a real Facebook Page (not a professional-mode profile) while logged in as the admin profile.
- [ ] Add the Page to the portfolio.
- [ ] Generate a Page token with `pages_manage_posts` (and `pages_read_engagement`).
- [ ] Put `FACEBOOK_PAGE_ID` and `FACEBOOK_PAGE_TOKEN` in `.env`, set `facebook: true`, test one post.
- [ ] Remember the Facebook poster is also untested live.

## Security hygiene
- Never paste tokens or the app secret into chats, tickets or commits. `.env` is git-ignored.
- After setup, delete `FACEBOOK_APP_SECRET` from `.env` if nothing uses it.
- A token pasted anywhere shared should be treated as leaked: regenerate it (delete the old one in Business settings, System users).
- Prefer the narrowest permissions. Regenerate the token with only `instagram_basic` and `instagram_content_publish` when convenient.
