---
name: mfa-setup
description: Configure multi-factor authentication for accounts or teams. Use when enabling authenticator apps, passkeys, hardware keys, backup codes, conditional access, or MFA recovery.
---

# MFA Setup

Use this skill to plan or perform MFA setup with account recovery kept intact.

## Workflow

1. Identify the account, provider, user role, and whether this is personal, admin, or organization-wide MFA.
2. Prefer phishing-resistant MFA when available: passkeys, FIDO2/WebAuthn security keys, or platform authenticators.
3. Keep at least two recovery paths before enforcing MFA: a second device, backup security key, recovery code storage, or admin recovery.
4. Configure MFA enrollment, then verify sign-in from a fresh session.
5. Remove weaker factors only after stronger factors and recovery paths are confirmed.
6. For teams, define rollout groups, exception handling, break-glass accounts, and enforcement date.
7. Provide concise final instructions for the user to complete any required UI confirmation.

## Safety

- Never request or record one-time codes, backup codes, seed secrets, QR contents, private keys, or recovery keys.
- Do not disable the user's only working sign-in method.
- Request explicit confirmation before enforcing MFA organization-wide or removing an existing factor.
- Treat screenshots of MFA QR codes or backup codes as secrets.
