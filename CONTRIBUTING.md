# Contributing

Use a fresh clone with synthetic data only. Read [SECURITY.md](SECURITY.md) first.

1. Describe a reproducible problem or user need. Include the version, browser width and expected versus actual behavior. Never paste a clinical note, report, application log or credential into an issue.
2. Branch from main. Keep one change per pull request. Explain data model or API changes and include a regression test. For a terminology alias, include both a match and a case that should stay unchanged.
3. Run the backend tests in an isolated environment and the frontend build as shown in the README. Check the Docker demo after changes to the review workflow.
4. For mobile changes, verify 390px width, keyboard navigation and the draft-to-confirmation path. Only attach screenshots from the disposable demo.

## Useful first contributions

- Add a test covering the rejection path and confirm the lab count remains unchanged.
- Improve keyboard focus after navigating between admission and draft sections.
- Document a reproducible local OCR setup using a generated report.

Maintainers should check the privacy boundary, review test evidence and verify release notes before tagging. A pushed v* tag publishes a release after both verification jobs pass.
