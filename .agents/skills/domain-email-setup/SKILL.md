---
name: domain-email-setup
description: Configure domain email authentication and routing. Use when setting up MX, SPF, DKIM, DMARC, mailbox routing, aliases, or provider verification for a custom domain.
---

# Domain Email Setup

Use this skill to set up reliable and authenticated email for a custom domain.

## Workflow

1. Identify the domain, DNS host, email provider, sending providers, and desired mailbox routing.
2. Verify current provider record values from official documentation or the provider admin UI.
3. Configure MX records for receiving mail.
4. Configure SPF to include all legitimate senders without creating multiple SPF records.
5. Configure DKIM for each sending provider.
6. Configure DMARC initially with reporting, then recommend a staged move toward quarantine or reject after validation.
7. Validate DNS propagation and email authentication results with provider tools or message headers.
8. Document final records, TTLs, verification status, and remaining manual checks.

## Safety

- Do not remove existing DNS records until their purpose is understood.
- Request confirmation before changing MX records, strict DMARC policy, or records that affect production email delivery.
- Never place provider admin secrets, API tokens, or private DKIM keys in repository files.
- Keep DNS instructions precise: record type, host/name, value, priority, and TTL.
