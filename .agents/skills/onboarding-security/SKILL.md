---
name: onboarding-security
description: Prepare secure onboarding for a user, developer, contractor, or team. Use when defining initial access, MFA, device requirements, least privilege, account setup, or offboarding-ready access records.
---

# Onboarding Security

Use this skill to set up access for a new person while keeping least privilege and auditability.

## Workflow

1. Identify the person's role, start date, systems needed, manager/owner, and approval source.
2. Define access by role and start with least privilege.
3. Require MFA before granting sensitive application, repository, cloud, email, or admin access.
4. Prefer group/team-based access over direct per-user grants.
5. Record ownership for accounts, devices, credentials, repositories, domains, cloud resources, and emergency access.
6. Provide first-day setup steps and verification checks without sharing secrets through insecure channels.
7. Create an offboarding-ready inventory of access granted and expiration dates for temporary access.

## Safety

- Do not send passwords, recovery codes, API tokens, or private keys in chat or committed files.
- Request explicit approval before granting admin access, production access, billing access, or domain/DNS control.
- Avoid shared accounts except documented break-glass accounts with strict controls.
- Include time limits for contractor, vendor, or temporary elevated access.
