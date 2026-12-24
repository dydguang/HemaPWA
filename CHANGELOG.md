# HemaPWA 1.0.0 · First public demo release

- Run a disposable, loopback-only Docker Compose demo with one invented admission, two confirmed lab results and a pending draft.
- Inspect every lab item in the mobile preview, expand the source fields and review the draft.
- Fix OCR status response validation, manifest serving and navigation offsets on narrow screens.
- Exercise authentication, pending versus confirmed records and duplicate confirmation in the API regression suite. Verify the container on GitHub Actions.

## Scope

For evaluation with synthetic data only. No production migration is required. The demo does not run an OCR worker or connect to a model provider. PostgreSQL, real devices and clinical accuracy are outside this release's validation.
