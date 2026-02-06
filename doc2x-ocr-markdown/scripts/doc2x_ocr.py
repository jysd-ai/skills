#!/usr/bin/env python3
"""Doc2X OCR wrapper: PDF/image to Markdown with extracted images.

Requirements:
- DOC2X_APIKEY environment variable
- Python 3.9+
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Dict, Optional

DEFAULT_BASE_URL = "https://v2.doc2x.noedgeai.com"


class Doc2XError(RuntimeError):
    """Raised when Doc2X API returns an error."""


def _read_file_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        raise Doc2XError(f"Cannot read file: {path} ({exc})") from exc


def _request_raw(
    method: str,
    url: str,
    headers: Optional[Dict[str, str]] = None,
    data: Optional[bytes] = None,
    timeout: int = 120,
) -> bytes:
    req = urllib.request.Request(url=url, data=data, method=method)
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        raise Doc2XError(f"HTTP {exc.code} {method} {url}: {body}") from exc
    except urllib.error.URLError as exc:
        raise Doc2XError(f"Network error {method} {url}: {exc}") from exc


def _request_json(
    method: str,
    url: str,
    headers: Optional[Dict[str, str]] = None,
    payload: Optional[Dict[str, Any]] = None,
    timeout: int = 120,
) -> Dict[str, Any]:
    body = None
    req_headers = dict(headers or {})
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")

    raw = _request_raw(method=method, url=url, headers=req_headers, data=body, timeout=timeout)
    try:
        data = json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise Doc2XError(f"Invalid JSON response from {url}") from exc

    code = data.get("code")
    if code != "success":
        msg = data.get("msg") or data.get("message") or "Unknown API error"
        raise Doc2XError(f"Doc2X API error ({code}): {msg}")
    return data


def _make_api_headers(api_key: str) -> Dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"}


def _write_md_from_pages(pages: list[dict[str, Any]], output_md: Path) -> None:
    segments: list[str] = []
    for idx, page in enumerate(pages):
        md = (page or {}).get("md", "")
        if md:
            segments.append(md.strip())
        if idx < len(pages) - 1:
            segments.append("\n\n<!-- page-break -->\n")
    output_md.write_text("\n".join(segments).strip() + "\n", encoding="utf-8")


def _extract_zip(zip_path: Path, target_dir: Path) -> None:
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(target_dir)


def _decode_and_write_zip(zip_b64: str, zip_path: Path) -> None:
    try:
        payload = base64.b64decode(zip_b64)
    except Exception as exc:
        raise Doc2XError("Failed to decode convert_zip base64 payload") from exc
    zip_path.write_bytes(payload)


def _find_first_markdown(folder: Path) -> Optional[Path]:
    candidates = sorted(folder.rglob("*.md"))
    return candidates[0] if candidates else None


def _wait_for_pdf_parse(
    base_url: str,
    api_key: str,
    uid: str,
    poll_interval: float,
    timeout_seconds: int,
) -> Dict[str, Any]:
    headers = _make_api_headers(api_key)
    status_url = f"{base_url}/api/v2/parse/status?{urllib.parse.urlencode({'uid': uid})}"
    started = time.time()

    while True:
        data = _request_json("GET", status_url, headers=headers)
        payload = data.get("data", {})
        status = payload.get("status")

        if status == "success":
            return payload.get("result", {})
        if status == "failed":
            detail = payload.get("detail", "parse failed")
            raise Doc2XError(f"PDF parse failed: {detail}")
        if status != "processing":
            raise Doc2XError(f"Unexpected parse status: {status}")

        if time.time() - started > timeout_seconds:
            raise Doc2XError(f"PDF parse timed out after {timeout_seconds}s")
        time.sleep(poll_interval)


def _wait_for_pdf_export(
    base_url: str,
    api_key: str,
    uid: str,
    initial_status: Optional[str],
    initial_url: str,
    poll_interval: float,
    timeout_seconds: int,
) -> str:
    headers = _make_api_headers(api_key)
    status = initial_status or "processing"
    export_url = initial_url or ""
    result_url = f"{base_url}/api/v2/convert/parse/result?{urllib.parse.urlencode({'uid': uid})}"
    started = time.time()

    while True:
        if status == "success" and export_url:
            return export_url.replace("\\u0026", "&")
        if status == "failed":
            raise Doc2XError("PDF export failed")

        if time.time() - started > timeout_seconds:
            raise Doc2XError(f"PDF export timed out after {timeout_seconds}s")

        time.sleep(poll_interval)
        poll = _request_json("GET", result_url, headers=headers)
        payload = poll.get("data", {})
        status = payload.get("status")
        export_url = payload.get("url", "")


def process_pdf(
    input_path: Path,
    outdir: Path,
    api_key: str,
    base_url: str,
    poll_interval: float,
    timeout_seconds: int,
    formula_mode: str,
    filename: Optional[str],
    merge_cross_page_forms: bool,
    keep_zip: bool,
) -> Dict[str, Any]:
    if not input_path.exists() or not input_path.is_file():
        raise Doc2XError(f"PDF does not exist: {input_path}")

    headers = _make_api_headers(api_key)
    preupload = _request_json("POST", f"{base_url}/api/v2/parse/preupload", headers=headers)
    upload_data = preupload.get("data", {})
    uid = upload_data.get("uid")
    upload_url = upload_data.get("url")
    if not uid or not upload_url:
        raise Doc2XError("Invalid preupload response: missing uid/url")

    file_bytes = _read_file_bytes(input_path)
    _request_raw("PUT", upload_url, headers={"Content-Type": "application/pdf"}, data=file_bytes)

    parse_result = _wait_for_pdf_parse(
        base_url=base_url,
        api_key=api_key,
        uid=uid,
        poll_interval=poll_interval,
        timeout_seconds=timeout_seconds,
    )

    export_payload = {
        "uid": uid,
        "to": "md",
        "formula_mode": formula_mode,
        "filename": filename or input_path.stem,
        "merge_cross_page_forms": merge_cross_page_forms,
    }
    export = _request_json(
        "POST",
        f"{base_url}/api/v2/convert/parse",
        headers=headers,
        payload=export_payload,
    )
    export_data = export.get("data", {})
    download_url = _wait_for_pdf_export(
        base_url=base_url,
        api_key=api_key,
        uid=uid,
        initial_status=export_data.get("status"),
        initial_url=export_data.get("url", ""),
        poll_interval=poll_interval,
        timeout_seconds=timeout_seconds,
    )

    target_dir = outdir / input_path.stem
    target_dir.mkdir(parents=True, exist_ok=True)

    zip_path = target_dir / f"{input_path.stem}.zip"
    zip_payload = _request_raw("GET", download_url, timeout=180)
    zip_path.write_bytes(zip_payload)

    _extract_zip(zip_path=zip_path, target_dir=target_dir)

    markdown_path = _find_first_markdown(target_dir)
    if markdown_path is None:
        markdown_path = target_dir / f"{input_path.stem}.md"
        pages = parse_result.get("pages", [])
        _write_md_from_pages(pages=pages, output_md=markdown_path)

    if not keep_zip:
        zip_path.unlink(missing_ok=True)

    return {
        "mode": "pdf",
        "uid": uid,
        "output_dir": str(target_dir),
        "markdown": str(markdown_path),
        "zip": str(zip_path) if keep_zip else None,
    }


def process_image(
    input_path: Path,
    outdir: Path,
    api_key: str,
    base_url: str,
    keep_zip: bool,
) -> Dict[str, Any]:
    if not input_path.exists() or not input_path.is_file():
        raise Doc2XError(f"Image does not exist: {input_path}")

    headers = _make_api_headers(api_key)
    image_bytes = _read_file_bytes(input_path)
    raw = _request_raw(
        method="POST",
        url=f"{base_url}/api/v2/parse/img/layout",
        headers=headers,
        data=image_bytes,
        timeout=180,
    )

    try:
        response = json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise Doc2XError("Invalid JSON response from image OCR endpoint") from exc

    if response.get("code") != "success":
        msg = response.get("msg") or response.get("message") or "Unknown API error"
        raise Doc2XError(f"Doc2X API error ({response.get('code')}): {msg}")

    payload = response.get("data", {})
    uid = payload.get("uid")
    pages = payload.get("result", {}).get("pages", [])
    convert_zip = payload.get("convert_zip")

    target_dir = outdir / input_path.stem
    target_dir.mkdir(parents=True, exist_ok=True)

    markdown_path = target_dir / f"{input_path.stem}.md"
    _write_md_from_pages(pages=pages, output_md=markdown_path)

    zip_path = target_dir / f"{input_path.stem}.zip"
    if convert_zip:
        _decode_and_write_zip(convert_zip, zip_path)
        _extract_zip(zip_path=zip_path, target_dir=target_dir)
        if not keep_zip:
            zip_path.unlink(missing_ok=True)
    else:
        zip_path = None

    return {
        "mode": "image",
        "uid": uid,
        "output_dir": str(target_dir),
        "markdown": str(markdown_path),
        "zip": str(zip_path) if (keep_zip and zip_path) else None,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Use Doc2X OCR to convert PDF or image files into Markdown and extract images.",
    )
    parser.add_argument("mode", choices=["pdf", "image"], help="Input file type")
    parser.add_argument("input", help="Path to input PDF/image file")
    parser.add_argument("--outdir", default="./doc2x-output", help="Output base directory")
    parser.add_argument("--base-url", default=os.environ.get("DOC2X_BASE_URL", DEFAULT_BASE_URL))
    parser.add_argument("--poll-interval", type=float, default=3.0, help="Polling interval in seconds for PDF async flow")
    parser.add_argument("--timeout", type=int, default=900, help="Timeout in seconds for each PDF async stage")
    parser.add_argument("--formula-mode", choices=["normal", "dollar"], default="dollar")
    parser.add_argument("--filename", default=None, help="Export filename (without extension preferred)")
    parser.add_argument("--merge-cross-page-forms", action="store_true", help="Merge tables/forms across pages in PDF export")
    parser.add_argument("--keep-zip", action="store_true", help="Keep downloaded/base64 zip file after extraction")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    api_key = os.environ.get("DOC2X_APIKEY", "").strip()
    if not api_key:
        print("DOC2X_APIKEY is required.", file=sys.stderr)
        return 2

    input_path = Path(args.input).expanduser().resolve()
    outdir = Path(args.outdir).expanduser().resolve()
    outdir.mkdir(parents=True, exist_ok=True)

    try:
        if args.mode == "pdf":
            result = process_pdf(
                input_path=input_path,
                outdir=outdir,
                api_key=api_key,
                base_url=args.base_url.rstrip("/"),
                poll_interval=args.poll_interval,
                timeout_seconds=args.timeout,
                formula_mode=args.formula_mode,
                filename=args.filename,
                merge_cross_page_forms=args.merge_cross_page_forms,
                keep_zip=args.keep_zip,
            )
        else:
            result = process_image(
                input_path=input_path,
                outdir=outdir,
                api_key=api_key,
                base_url=args.base_url.rstrip("/"),
                keep_zip=args.keep_zip,
            )

        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except Doc2XError as exc:
        print(f"Doc2X error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
