# Authentication — admin MCP

The admin MCP (`/admin-mcp`, registered as the `konecty-admin` server) requires a
token from a user with `admin: true`, sent through the HTTP `Authorization` header.
Tools are called **without** any token argument.

## OAuth `admin` scope — allowlisted user (ADR-0021)

Konecty grants the `admin` OAuth scope at consent when **all** hold:

1. The client asked for `admin`.
2. The consenting user has `admin === true`.
3. The user's `_id` is in the namespace **`mcpAdminUserIds`** allowlist
   (deny-by-default, see [namespace.md](namespace.md)) — this works for any
   client, DCR included. Servers that predate the allowlist offer `admin` only to
   a **trusted client** provisioned via `OAUTH_CLIENTS_JSON` (`trustedFirstParty:
   true`, `admin` in `allowedScopes`; ADR-0011), and that path still works.
4. The user **explicitly selects** `admin` (shown unchecked, with a risk warning)
   and passes a **step-up** — fresh password, OTP or passkey proof on the consent
   screen. Without it the decision fails with `step_up_required`.

The runtime gate: the token carries `admin`, the user has `admin === true` and is
in `mcpAdminUserIds`. Missing any link, the `meta_*` tools are simply not
registered (`tools/list` omits them) — never a 403. The `admin` grant has limited
validity: after it expires the token keeps `read`/`write` and loses the meta tools
until a new consent (with step-up).

Registration with a trusted client uses `--client-id <trusted-client>` /
`--callback-port <registered-port>` on `claude mcp add` (the redirect URI is
matched exactly) — see **konecty-setup** for the command templates.

## Re-authenticating

If `meta_*` calls start failing with `401`/`UNAUTHORIZED`, the token expired or
was revoked. Reconnect/re-authorize the `konecty-admin` server (in Claude Code,
`/mcp` → reconnect) so the host redoes the OAuth handshake. Admin gating is
enforced server-side: `admin: true` on the user AND `mcpAdminEnabled` on the
namespace (503 when off).

## Errors

| Signal | Meaning | Next step |
|--------|---------|-----------|
| 503 (admin MCP unavailable) | `mcpAdminEnabled` is off | Enable it on the namespace (requires another working admin path) |
| 401 / `UNAUTHORIZED` | OAuth token expired or rejected | Reconnect/re-authorize the `konecty-admin` server |
| `meta_*` tools missing / "tool not found" | User not in `mcpAdminUserIds`, not `admin: true`, or token lacks the `admin` scope | An admin adds the `_id` to `mcpAdminUserIds`; reconnect selecting `admin` at consent |
| `step_up_required` at consent | Selecting `admin` needs fresh credential proof | Complete the step-up on the consent screen, then approve |
| Audience mismatch (token accepted nowhere) | Deployment's OAuth audience env vars misaligned with the MCP URL | Server-side fix — align `PLATFORM_MCP_RESOURCE_URL`; konecty-setup's doctor detects it |
