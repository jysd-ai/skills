# Doc2X API Quick Reference

## Base URL

- `https://v2.doc2x.noedgeai.com`

## Authentication

- Header: `Authorization: Bearer <DOC2X_APIKEY>`

## PDF to Markdown Flow

1. `POST /api/v2/parse/preupload`
- Get `uid` and temporary upload `url`

2. `PUT <url>`
- Upload PDF binary bytes

3. `GET /api/v2/parse/status?uid=<uid>`
- Poll until `data.status` becomes `success` or `failed`

4. `POST /api/v2/convert/parse`
- Body example:
```json
{
  "uid": "...",
  "to": "md",
  "formula_mode": "dollar",
  "filename": "output"
}
```

5. `GET /api/v2/convert/parse/result?uid=<uid>`
- Poll until URL is available

6. Download returned zip URL
- Extract local Markdown and image files

## Image to Markdown Flow

1. `POST /api/v2/parse/img/layout`
- Request body is image binary (not multipart/form-data)
- Returns `result.pages[].md`
- May include `convert_zip` (base64 zip with image resources)

## Common Error Codes (from official docs)

- `parse_task_limit_exceeded`: too many queued tasks
- `parse_concurrency_limit`: too many pages in-flight
- `parse_quota_limit`: quota not enough
- `parse_timeout`: parsing exceeded service timeout
- `parse_page_limit_exceeded`: too many pages in one file

## Operational Limits Mentioned by Official Docs

- PDF preupload supports large files (doc says <= 1GB for this route)
- Image OCR route supports image size <= 7MB
- Status result retention is temporary (doc says 24h)
- Recommended status polling interval: roughly 1-3 seconds

## Local Official Documents in This Workspace

- `../../../docs/doc2x-official/doc2x/Doc2x-API-v2-PDF-接口文档.md`
- `../../../docs/doc2x-official/doc2x/Doc2X-API-v2-图片接口文档.md`
