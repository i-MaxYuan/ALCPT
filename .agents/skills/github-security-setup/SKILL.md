---
name: github-security-setup
description: Configure GitHub repository or organization security. Use when setting branch protection, required reviews, secret scanning, Dependabot, code scanning, permissions, deploy keys, or Actions security.
---

# GitHub Security Setup

Use this skill to harden GitHub repositories and organizations.

## Workflow

1. Identify whether the target is a personal repo, organization repo, or organization-wide policy.
2. Review collaborator access, teams, deploy keys, fine-grained tokens, GitHub Apps, webhooks, environments, and Actions settings.
3. Configure branch protection or rulesets for important branches: required PR review, status checks, linear history, signed commits, or restricted pushes as appropriate.
4. Enable secret scanning, push protection, Dependabot alerts/updates, code scanning, and dependency review where available.
5. Harden Actions: least-privilege token permissions, pinned actions where practical, protected environments, and limited third-party workflow risk.
6. Validate that normal contribution and deployment workflows still function.
7. Summarize changed settings, remaining risks, and any plan limitations.

## Safety

- Do not request or display personal access tokens, deploy keys, or webhook secrets.
- Request explicit confirmation before removing access, changing organization-wide policy, disabling workflows, or enforcing branch/ruleset restrictions.
- Prefer least privilege for users, apps, workflow tokens, and deploy credentials.
- Treat repository secrets and environment variables as confidential even when names are visible.
