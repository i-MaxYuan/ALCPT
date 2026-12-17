---
name: dns-security-audit
description: Audit DNS security and domain exposure. Use when reviewing DNS records, nameservers, zone delegation, dangling records, SPF/DKIM/DMARC, CAA, DNSSEC, or takeover risk.
---

# DNS Security Audit

Use this skill to review DNS configuration and domain risk.

## Workflow

1. Identify the domain, registrar, DNS provider, active services, and production impact.
2. Collect current authoritative nameservers and relevant DNS records.
3. Review MX, SPF, DKIM, DMARC, CAA, TXT verification records, wildcard records, and exposed service records.
4. Look for dangling CNAME/A records, abandoned third-party verifications, broad wildcards, duplicate SPF records, and weak DMARC.
5. Check DNSSEC status where supported and appropriate.
6. Classify issues by risk: account takeover, email spoofing, traffic hijack, service outage, or information exposure.
7. Provide exact recommended DNS changes with rollback notes.

## Safety

- Do not change production DNS without explicit confirmation.
- Treat DNS API tokens and registrar credentials as secrets.
- Prefer non-destructive audit commands and provider read-only views.
- Warn clearly when a recommended record may affect mail delivery or production traffic.
