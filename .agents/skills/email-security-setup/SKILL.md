---
name: email-security-setup
description: Set up secure email account and client settings. Use when configuring mailbox security, recovery options, forwarding controls, app passwords, or client access policies.
---

# Email Security Setup

Use this skill to harden an email account or mailbox environment without exposing credentials.

## Workflow

1. Identify the email provider, account type, and admin scope.
2. Verify current provider behavior from official documentation or the provider UI when settings may have changed.
3. Enable MFA before changing recovery, forwarding, or app password settings.
4. Review recovery email, recovery phone, backup codes, and delegated access.
5. Disable unused app passwords, legacy authentication, POP/IMAP access, and automatic forwarding unless explicitly required.
6. Check active sessions, connected apps, OAuth grants, filters, forwarding rules, and mailbox delegates.
7. Document the final settings and any manual steps the user must complete in the provider UI.

## Safety

- Do not ask the user to paste passwords, backup codes, one-time codes, or recovery tokens.
- Do not store secrets in source code, docs, screenshots, chat, or repository files.
- Request explicit confirmation before revoking access, changing recovery methods, deleting app passwords, or signing out active sessions.
- Prefer provider-native security controls over ad hoc workarounds.
