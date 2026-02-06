# Implementation Notes

## Goal

Provide a minimal, reusable Skill wrapper around Doc2X OCR that works with a single environment variable:

- `DOC2X_APIKEY`

## Why This Script Exists

The workspace includes `docs/doc2x-official/doc2x/doc2x.py`, copied from official examples/library context. That file references package-internal modules such as:

- `.Doc2X.ConvertV2`
- `.Doc2X.Types`
- `.Doc2X.Pages`

Those modules are not bundled in this skill directory, so a standalone script is provided:

- `scripts/doc2x_ocr.py`

## Mapping to Official Behavior

- PDF mode uses `preupload -> status polling -> convert parse -> convert result polling -> download zip`.
- Image mode uses `/parse/img/layout` and decodes `convert_zip` when present.
- Script output is local Markdown plus extracted images in the same output folder tree.

## Compatibility Notes

- Uses Python standard library only (no third-party dependency required).
- Reads `DOC2X_APIKEY` from environment.
- Supports overriding base URL with `DOC2X_BASE_URL` or `--base-url`.

## Existing Example in Workspace

- `../../../docs/doc2x-official/doc2x/docx_parse.py` demonstrates `pdfdeal.Doc2X` usage and unzip flow.
- This skill keeps the same intent but avoids package coupling for portability.
