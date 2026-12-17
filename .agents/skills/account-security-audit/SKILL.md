---
name: account-security-audit
description: Audit account security posture. Use when reviewing login history, recovery settings, connected apps, exposed credentials, sessions, roles, or suspicious account activity.
---

# Account Security Audit

Use this skill to inspect account risk and produce prioritized remediation steps.

## Workflow

1. Identify the provider, account type, business impact, and available access level.
2. Review recent sign-ins, active sessions, devices, connected apps, OAuth grants, recovery methods, and notification settings.
3. Check MFA strength and whether weaker fallback methods can bypass stronger factors.
4. Review roles, delegated access, API tokens, app passwords, forwarding rules, and automation.
5. Look for signs of compromise: unfamiliar locations, impossible travel, unexpected rules, unknown apps, changed recovery methods, or disabled alerts.
6. Classify findings by severity and give concrete remediation steps.
7. Separate confirmed evidence from assumptions and unavailable checks.

## Safety

- Do not ask for passwords, MFA codes, recovery codes, session cookies, or private tokens.
- Avoid publishing sensitive account details in final summaries.
- Request explicit confirmation before revoking sessions, deleting tokens, changing recovery methods, or altering admin roles.
- Preserve audit evidence without copying secrets.
