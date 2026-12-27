from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2 import service_account

from src.ssl_context import ssl_context

SHEETS_SCOPE = "https://www.googleapis.com/auth/spreadsheets"
SHEETS_API = "https://sheets.googleapis.com/v4/spreadsheets"


class SheetsError(RuntimeError):
    pass


def _credentials():
    path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    if not path:
        raise SheetsError("GOOGLE_APPLICATION_CREDENTIALS is not set")
    creds = service_account.Credentials.from_service_account_file(
        path,
        scopes=[SHEETS_SCOPE],
    )
    creds.refresh(Request())
    return creds


def _request(method: str, url: str, token: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=60, context=ssl_context()) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        raise SheetsError(f"Sheets HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise SheetsError(f"Sheets request failed: {exc.reason}") from exc


def column_letter(index: int) -> str:
    if index < 1:
        raise ValueError("Column index is 1-based")
    letters = []
    current = index
    while current:
        current, remainder = divmod(current - 1, 26)
        letters.append(chr(65 + remainder))
    return "".join(reversed(letters))


def ensure_month_column(
    *,
    spreadsheet_id: str,
    worksheet_title: str,
    month_label: str,
    header_row: int,
) -> str:
    creds = _credentials()
    range_name = urllib.parse.quote(f"{worksheet_title}!{header_row}:{header_row}")
    url = f"{SHEETS_API}/{spreadsheet_id}/values/{range_name}"
    body = _request("GET", url, creds.token)
    headers = (body.get("values") or [[]])[0]
    if month_label in headers:
        return column_letter(headers.index(month_label) + 1)

    next_index = max(len(headers), 1) + 1
    # Keep column A as labels; months start at column B.
    if next_index < 2:
        next_index = 2
    column = column_letter(next_index)
    update_range = urllib.parse.quote(f"{worksheet_title}!{column}{header_row}")
    update_url = (
        f"{SHEETS_API}/{spreadsheet_id}/values/{update_range}"
        "?valueInputOption=USER_ENTERED"
    )
    _request("PUT", update_url, creds.token, {"values": [[month_label]]})
    return column


def write_metric(
    *,
    spreadsheet_id: str,
    worksheet_title: str,
    column: str,
    row: int,
    value: object,
) -> None:
    creds = _credentials()
    update_range = urllib.parse.quote(f"{worksheet_title}!{column}{row}")
    url = (
        f"{SHEETS_API}/{spreadsheet_id}/values/{update_range}"
        "?valueInputOption=USER_ENTERED"
    )
    _request("PUT", url, creds.token, {"values": [[value]]})


def write_headers_if_empty(
    *,
    spreadsheet_id: str,
    worksheet_title: str,
    labels: list[tuple[int, str]],
) -> None:
    creds = _credentials()
    range_name = urllib.parse.quote(f"{worksheet_title}!A1:D1")
    url = f"{SHEETS_API}/{spreadsheet_id}/values/{range_name}"
    body = _request("GET", url, creds.token)
    existing = body.get("values") or []
    if existing and existing[0] and str(existing[0][0]).strip():
        return
    _request(
        "PUT",
        f"{SHEETS_API}/{spreadsheet_id}/values/{urllib.parse.quote(f'{worksheet_title}!A1')}?valueInputOption=USER_ENTERED",
        creds.token,
        {"values": [["KPI"]]},
    )
    for row, label in labels:
        cell = urllib.parse.quote(f"{worksheet_title}!A{row}")
        _request(
            "PUT",
            f"{SHEETS_API}/{spreadsheet_id}/values/{cell}?valueInputOption=USER_ENTERED",
            creds.token,
            {"values": [[label]]},
        )
