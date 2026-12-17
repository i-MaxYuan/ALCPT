---
name: cloudflare-security-setup
description: Configure Cloudflare security controls. Use when setting up DNS proxying, SSL/TLS, WAF, firewall rules, bot controls, access policies, rate limiting, or zone hardening.
---

# Cloudflare Security Setup

Use this skill to configure Cloudflare protections while avoiding traffic outages.

## Workflow

1. Identify the zone, current nameservers, origin host, application routes, and production impact.
2. Verify current Cloudflare product names and settings from official documentation or the Cloudflare dashboard.
3. Confirm SSL/TLS mode, origin certificate status, HTTPS redirects, HSTS risk, and authenticated origin pulls when applicable.
4. Review proxied DNS records, exposed origin IPs, WAF managed rules, custom rules, rate limiting, bot settings, and security level.
5. Configure changes in staged order, starting with low-risk monitoring or challenge rules where appropriate.
6. Validate site availability, TLS, important paths, login flows, APIs, and webhook callbacks after changes.
7. Document final settings, rules, exceptions, and rollback instructions.

## Safety

- Request explicit confirmation before changing nameservers, DNS proxy status, SSL/TLS mode, HSTS, WAF blocking rules, or rate limits.
- Do not expose Cloudflare API tokens, origin certificates, or private keys.
- Avoid blanket blocking rules unless the user explicitly accepts the outage risk.
- Keep admin and break-glass access available before enforcing restrictive access policies.
