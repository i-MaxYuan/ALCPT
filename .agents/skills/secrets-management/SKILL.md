---
name: secrets-management
description: Move, audit, or rotate secrets safely. Use when handling API keys, passwords, tokens, private keys, .env files, environment variables, secret scanning, or credential rotation.
---

# Secrets Management

Use this skill to remove secrets from code and manage them through safer channels.

## Workflow

1. Identify the secret type, owner, scope, runtime location, and whether it may already be exposed.
2. Move secrets out of source code into environment variables, local `.env` files, a secret manager, or deployment platform secrets.
3. Ensure secret-bearing files are ignored by version control and provide a committed example file with placeholder values when useful.
4. Search the working tree for remaining hard-coded values and high-risk patterns.
5. If a secret was committed or shared, treat it as compromised and recommend rotation.
6. Update application configuration to fail clearly when required production secrets are missing.
7. Verify the app still starts or tests pass using local non-committed secrets.

## Safety

- Never print full secrets in logs, summaries, diffs, or documentation.
- Do not commit `.env`, private keys, certificates with private material, token files, or credential exports.
- Request explicit confirmation before rotating, revoking, or deleting credentials.
- Use placeholders in committed examples, such as `change-me`, not realistic secrets.
