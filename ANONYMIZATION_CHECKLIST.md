# Anonymization Checklist

- The package is stored in a fresh directory outside the original repository.
- Original `.git` history was not copied.
- Proprietary raw datasets were excluded.
- No credential files or secret tokens were copied.
- No screenshots or branded UI assets were copied.
- No production frontend or backend endpoints were copied.
- Aggregate paper result files were reviewed to confirm they contain only anonymized metrics.
- Config files use placeholder or synthetic paths only.
- Synthetic sample data uses neutral campaign, segment, and region labels.
- Local absolute paths and internal URLs were removed.
- Author names, email addresses, usernames, and organization identifiers were removed.
- The validation script was run and its output saved to `anonymization_report.txt`.
- A new git repository will be initialized with anonymous commit metadata only.
- Docker instructions do not require host-specific paths, local credentials, or internal endpoints.
