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


def clear_worksheet(*, spreadsheet_id: str, worksheet_title: str) -> None:
    creds = _credentials()
    range_name = urllib.parse.quote(f"{worksheet_title}")
    url = f"{SHEETS_API}/{spreadsheet_id}/values/{range_name}:clear"
    _request("POST", url, creds.token, {})


def write_range(
    *,
    spreadsheet_id: str,
    worksheet_title: str,
    start_cell: str,
    values: list[list[object]],
) -> None:
    creds = _credentials()
    update_range = urllib.parse.quote(f"{worksheet_title}!{start_cell}")
    url = (
        f"{SHEETS_API}/{spreadsheet_id}/values/{update_range}"
        "?valueInputOption=USER_ENTERED"
    )
    _request("PUT", url, creds.token, {"values": values})


def read_row(
    *,
    spreadsheet_id: str,
    worksheet_title: str,
    row: int,
) -> list[str]:
    creds = _credentials()
    range_name = urllib.parse.quote(f"{worksheet_title}!{row}:{row}")
    url = f"{SHEETS_API}/{spreadsheet_id}/values/{range_name}"
    body = _request("GET", url, creds.token)
    values = (body.get("values") or [[]])[0]
    return [str(item) for item in values]


def header_column(headers: list[str], label: str) -> str:
    if label not in headers:
        raise SheetsError(f"Header not found: {label}")
    return column_letter(headers.index(label) + 1)


def write_metric(
    *,
    spreadsheet_id: str,
    worksheet_title: str,
    column: str,
    row: int,
    value: object,
) -> None:
    write_range(
        spreadsheet_id=spreadsheet_id,
        worksheet_title=worksheet_title,
        start_cell=f"{column}{row}",
        values=[[value]],
    )


def year_worksheet_title(year: int) -> str:
    return f"Y{year}"


def list_worksheets(*, spreadsheet_id: str) -> list[dict[str, Any]]:
    creds = _credentials()
    url = f"{SHEETS_API}/{spreadsheet_id}?fields=sheets.properties"
    body = _request("GET", url, creds.token)
    sheets = body.get("sheets") or []
    return [item.get("properties") or {} for item in sheets]


def batch_update(*, spreadsheet_id: str, requests: list[dict[str, Any]]) -> dict[str, Any]:
    creds = _credentials()
    url = f"{SHEETS_API}/{spreadsheet_id}:batchUpdate"
    return _request("POST", url, creds.token, {"requests": requests})


def ensure_year_worksheet(*, spreadsheet_id: str, year: int) -> str:
    title = year_worksheet_title(year)
    worksheets = list_worksheets(spreadsheet_id=spreadsheet_id)
    titles = {str(item.get("title") or "") for item in worksheets}
    if title in titles:
        return title

    sheet1 = next((item for item in worksheets if item.get("title") == "Sheet1"), None)
    if year == 2026 and sheet1 is not None:
        sheet_id = sheet1.get("sheetId")
        if sheet_id is None:
            raise SheetsError("Sheet1 is missing sheetId")
        batch_update(
            spreadsheet_id=spreadsheet_id,
            requests=[
                {
                    "updateSheetProperties": {
                        "properties": {"sheetId": sheet_id, "title": title},
                        "fields": "title",
                    }
                }
            ],
        )
        return title

    batch_update(
        spreadsheet_id=spreadsheet_id,
        requests=[{"addSheet": {"properties": {"title": title}}}],
    )
    return title


def format_year_worksheet(*, spreadsheet_id: str, worksheet_title: str) -> None:
    worksheets = list_worksheets(spreadsheet_id=spreadsheet_id)
    match = next((item for item in worksheets if item.get("title") == worksheet_title), None)
    if match is None:
        raise SheetsError(f"Worksheet not found: {worksheet_title}")
    sheet_id = match.get("sheetId")
    if sheet_id is None:
        raise SheetsError(f"Worksheet is missing sheetId: {worksheet_title}")
    batch_update(
        spreadsheet_id=spreadsheet_id,
        requests=[
            {
                "updateDimensionProperties": {
                    "range": {
                        "sheetId": sheet_id,
                        "dimension": "COLUMNS",
                        "startIndex": 0,
                        "endIndex": 1,
                    },
                    "properties": {"pixelSize": 240},
                    "fields": "pixelSize",
                }
            },
            {
                "updateSheetProperties": {
                    "properties": {
                        "sheetId": sheet_id,
                        "gridProperties": {
                            "frozenRowCount": 1,
                            "frozenColumnCount": 1,
                        },
                    },
                    "fields": "gridProperties.frozenRowCount,gridProperties.frozenColumnCount",
                }
            },
        ],
    )
