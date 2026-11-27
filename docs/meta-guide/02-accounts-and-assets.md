# 2. Accounts and assets

The same word, "account", is used for very different things. Separate them first.

## The identities
| Thing | What it is | Example | Can log in? | Can use the posting API? |
|-------|-----------|---------|-------------|--------------------------|
| **Facebook personal profile** | A real human. | "Dharnish DP" (`facebook.com/dharanish.dp`) | Yes | No, but it owns developer apps and administers other things |
| **Facebook Page** | A brand or public presence. Has no password of its own. People with roles manage it. | (we have none yet) | No, you act "as" it | Yes, through a Page token |
| **Facebook profile in professional mode** | A profile with followers, no friends. Looks like a Page but is not one. | `tech.with.dp` on Facebook | Yes (it is a profile) | **No**, not a Page |
| **Instagram personal account** | Normal account. | before switching | Yes | **No** |
| **Instagram professional account** (Business or Creator) | Same account after a free switch. Gets a numeric id and API access. | `tech.with.dp` on Instagram, id `17841462927795456` | Yes | **Yes** |
| **Business portfolio** (formerly Business Manager / Business Account) | A container that owns assets and controls who can use them. | "Ideawithdp" | n/a | n/a, it grants access to what it owns |

## Why does Meta require a professional ("business") account?
Meta does not publish one official sentence, so treat these as the practical reasons rather than a quote:

1. **Accountability.** A professional account has a clear owner and category. Automation on anonymous personal accounts is mostly spam, so the posting API is withheld from them.
2. **A stable id.** The API needs a numeric asset id (`17841...`) to say "post to this one". Personal accounts are not exposed to the API.
3. **Business features sit on top.** Insights, ads, messaging tools and content publishing are all "professional" features, so one account type unlocks them all.
4. **It costs nothing.** You switch in settings in a minute and can switch back. You keep followers and posts.

Creator vs Business: either works for publishing. Business adds contact buttons and ads tools, Creator adds creator-oriented insights. Pick either.

## Why a business **portfolio**?
A portfolio answers "who is allowed to do what with which asset?" in one place.

- **Ownership.** The Page, the Instagram account, the app and the token are all owned by the portfolio. If you leave, the assets do not leave with you.
- **Permission control.** You add people (or **system users**, which are robots) with specific access, and remove them later.
- **Tokens that do not die.** A **system user** can hold an access token that never expires. A token tied to your personal login breaks if your session or password changes. Our setup uses the system-user token for exactly this reason.
- **Required by Meta.** The "Unified login" setup refused to continue until a portfolio was connected ("Business portfolio selection is mandatory").
- **Cost.** Free. Name rules: letters and spaces, no special characters. `ideawithdp` was rejected and `Ideawithdp` worked, so use normal capitalisation.

## Which route needs a Page?
| Route | Needs a Facebook Page? | Token comes from |
|-------|------------------------|------------------|
| **Facebook Login** (older, "legacy") | **Yes.** Instagram is reached through the Page it is linked to. | Graph API Explorer, then exchange to a Page token |
| **Unified login / system-user token** (what we used) | **No.** Goes straight to the Instagram account inside the portfolio. | "Generate token" on the app's Instagram setup page |

For **Facebook** posting you always need a real Page, because the thing you post to is the Page.

## Rules of thumb
- One human profile can administer many Pages and many portfolios.
- Pages and Instagram accounts belong to portfolios, not to people.
- Apps belong to portfolios too, and are used by people or system users.
- If an API call says `(#10)` or returns an empty `me/accounts`, the first question is: **is there really a Page, and does this login have a role on it?**
