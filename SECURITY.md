---
lang: en-GB
---

# Security policy

Security fixes target the latest main branch. Include the affected tag or commit in your report.

## Reporting a vulnerability

Use [GitHub private vulnerability reporting](https://github.com/cantwalkwontrun/BotW-Mods/security/advisories/new). Describe the impact, platform, Python version and minimal steps to reproduce with synthetic data. Keep security reports private until a fix is available.

Exclude game files, console keys, saves, credentials, personal paths and unredacted logs from reports. For a malformed input, describe its structure or provide a small synthetic example.

## Local files

Use a separate output directory and retain a copy of existing overrides before installing. The generator checks selected actor packs against known stock hashes. Review ZIP contents and destinations before extracting, especially when merging into an existing installation.
