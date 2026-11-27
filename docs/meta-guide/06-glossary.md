# 6. Glossary

| Term | One line |
|------|----------|
| **Meta** | The company that owns Facebook, Instagram, WhatsApp, Messenger, Threads. |
| **Accounts Center** | Meta's settings area that links your Facebook and Instagram identities. |
| **Profile** | A human's Facebook identity. |
| **Page** | A Facebook presence for a brand. Managed by profiles with roles. No password of its own. |
| **Professional account** | Instagram Business or Creator account. Required for API publishing. |
| **Business portfolio** | The container (business.facebook.com) that owns Pages, Instagram accounts, apps, system users. Formerly "Business Manager". |
| **Meta app** | The identity of your code on developers.facebook.com. |
| **Development mode** | App state where only people with a role can use it; no review needed. |
| **Live mode** | App open to everyone; needs approved permissions and policy URLs. |
| **App review** | Meta's check before a Live app gets advanced permissions. |
| **Permission / scope** | A named ability, e.g. `instagram_content_publish`. |
| **Access token** | A long string proving the app may act on certain assets. A password for code. |
| **System user** | A robot identity inside a portfolio. Can hold a never-expiring token. |
| **SUAT** | System-user access token. |
| **Instagram Tester** | Role that lets an Instagram account use an app in Development mode. |
| **Graph API** | Meta's web API. Hosts: `graph.facebook.com` and `graph.instagram.com`. |
| **Container (Instagram)** | An empty "media slot" created before uploading a Reel. |
| **`debug_token`** | Graph endpoint that reveals a token's type, validity, expiry and scopes. |
| **Granular scopes** | The per-asset part of a token's permissions (which Page / account ids). |
| **Reel** | Vertical short video on Instagram. |
| **PostError / PostUncertain** | Our code's two failure kinds: retry later vs never auto-retry. |
