# HemaPWA 1.1.0 · Chinese and English

- Switch between 中文 and English before or after sign-in. The interface remembers the choice without replacing source text or clearing an unfinished note.
- Export reviewed labs as an experimental FHIR R4 collection from Records. Each export generates fresh IDs. Dates and custom labels can still contain sensitive information.
- Install the standalone hemapwa-terms 0.1.0 package from the backend folder. Short diagnosis aliases no longer match inside unrelated English words.
- Run the mobile bilingual review and download checks in CI alongside the backend tests and Docker demo.

## 中文说明

新增中英文界面切换、已确认检验的 FHIR R4 单向导出和独立术语包。仅供虚构病例演示。无数据库迁移。未接入真实医院系统，未验证临床准确性。

[中文使用指南](https://github.com/dydguang/HemaPWA/blob/v1.1.0/docs/zh-CN.md) · [Exchange guide](https://github.com/dydguang/HemaPWA/blob/v1.1.0/docs/exchange.md)


## HemaPWA 1.0.0 · First public demo release

- Run a disposable, loopback-only Docker Compose demo with one invented admission, two confirmed lab results and a pending draft.
- Inspect every lab item in the mobile preview, expand the source fields and review the draft.
- Fix OCR status response validation, manifest serving and navigation offsets on narrow screens.
- Exercise authentication, pending versus confirmed records and duplicate confirmation in the API regression suite. Verify the container on GitHub Actions.

## Scope

For evaluation with synthetic data only. No production migration is required. The demo does not run an OCR worker or connect to a model provider. PostgreSQL, real devices and clinical accuracy are outside this release's validation.
