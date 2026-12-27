#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config_loader import load_apps, load_cell_map
from src.nr_crash_free import (
    NewRelicError,
    fetch_crash_free_range,
    month_bounds,
    month_label,
    quarter_bounds,
    quarter_for_month,
    quarter_label,
    year_headers,
)
from src.sheets_writer import (
    clear_worksheet,
    ensure_year_worksheet,
    format_year_worksheet,
    header_column,
    read_row,
    write_metric,
    write_range,
    year_worksheet_title,
)

TZ = timezone(timedelta(hours=7))
RETENTION_NOTE = (
    "Quarter/year values use unique users over the whole period, not an average of monthly %. "
    "NR MobileSession retention is about 90 days, so months older than that stay empty."
)


def last_full_month(now: datetime | None = None) -> tuple[int, int]:
    current = now or datetime.now(TZ)
    first_of_this_month = current.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    previous = first_of_this_month - timedelta(days=1)
    return previous.year, previous.month


def parse_month(value: str) -> tuple[int, int]:
    if value == "auto":
        return last_full_month()
    year_text, month_text = value.split("-", 1)
    year = int(year_text)
    month = int(month_text)
    if month < 1 or month > 12:
        raise ValueError("month must be YYYY-MM")
    return year, month


def iter_months(start: tuple[int, int], end: tuple[int, int]) -> list[tuple[int, int]]:
    year, month = start
    months: list[tuple[int, int]] = []
    while (year, month) <= end:
        months.append((year, month))
        if month == 12:
            year += 1
            month = 1
        else:
            month += 1
    return months


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Update monthly Crash Free User KPI sheet")
    parser.add_argument("--month", default="auto", help="YYYY-MM or auto (last full month)")
    parser.add_argument("--from-month", help="Backfill start YYYY-MM")
    parser.add_argument("--backfill", action="store_true", help="Write every complete month from --from-month through --month")
    parser.add_argument("--prepare-year", type=int, help="Create an empty ticket-style tab for YYYY")
    parser.add_argument("--dry-run", action="store_true", help="Print metrics without writing the sheet")
    return parser


def print_metric(period: str, label: str, row: dict) -> None:
    print(
        f"{period} {label}: {row['crash_free_percent']:.2f}% "
        f"(sessions={row['session_users']} crashes={row['crash_users']})"
    )


def fetch_period(apps: dict, metric: dict, start: str, end: str) -> dict | None:
    try:
        row = fetch_crash_free_range(
            apps=apps,
            os_name=metric["os_name"],
            start=start,
            end=end,
        )
    except NewRelicError as exc:
        if "No MobileSession users" in str(exc):
            return None
        raise
    row["key"] = metric["key"]
    row["label"] = metric["label"]
    row["sheet_row"] = int(metric["row"])
    return row


def sheet_for_year(sheet: dict, year: int) -> dict:
    prepared = dict(sheet)
    prepared["worksheet_title"] = ensure_year_worksheet(
        spreadsheet_id=sheet["spreadsheet_id"],
        year=year,
    )
    return prepared


def ensure_year_layout(sheet: dict, cell_map: dict, year: int) -> list[str]:
    headers = year_headers(year)
    existing = read_row(
        spreadsheet_id=sheet["spreadsheet_id"],
        worksheet_title=sheet["worksheet_title"],
        row=int(cell_map["header_row"]),
    )
    if existing[: len(headers)] != headers:
        write_range(
            spreadsheet_id=sheet["spreadsheet_id"],
            worksheet_title=sheet["worksheet_title"],
            start_cell="A1",
            values=[headers],
        )
        for metric in cell_map["metrics"]:
            write_metric(
                spreadsheet_id=sheet["spreadsheet_id"],
                worksheet_title=sheet["worksheet_title"],
                column="A",
                row=int(metric["row"]),
                value=metric["label"],
            )
    format_year_worksheet(
        spreadsheet_id=sheet["spreadsheet_id"],
        worksheet_title=sheet["worksheet_title"],
    )
    return headers


def prepare_year_sheet(sheet: dict, cell_map: dict, year: int) -> str:
    year_sheet = sheet_for_year(sheet, year)
    ensure_year_layout(year_sheet, cell_map, year)
    write_metric(
        spreadsheet_id=year_sheet["spreadsheet_id"],
        worksheet_title=year_sheet["worksheet_title"],
        column="A",
        row=int(cell_map.get("note_row", 5)),
        value=(
            f"{year} tab is ready. Monthly job writes the previous full month "
            f"into January-December, then Q1-Q4 and Y{year} Value."
        ),
    )
    return year_sheet["worksheet_title"]


def write_note_and_timestamp(sheet: dict, cell_map: dict) -> None:
    write_metric(
        spreadsheet_id=sheet["spreadsheet_id"],
        worksheet_title=sheet["worksheet_title"],
        column="A",
        row=int(cell_map.get("note_row", 5)),
        value=RETENTION_NOTE,
    )
    write_metric(
        spreadsheet_id=sheet["spreadsheet_id"],
        worksheet_title=sheet["worksheet_title"],
        column="A",
        row=int(cell_map.get("updated_at_row", 6)),
        value="updated_at",
    )
    write_metric(
        spreadsheet_id=sheet["spreadsheet_id"],
        worksheet_title=sheet["worksheet_title"],
        column="B",
        row=int(cell_map.get("updated_at_row", 6)),
        value=datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S%z"),
    )


def write_period_column(
    *,
    sheet: dict,
    headers: list[str],
    header: str,
    rows: list[dict],
) -> None:
    column = header_column(headers, header)
    for row in rows:
        write_metric(
            spreadsheet_id=sheet["spreadsheet_id"],
            worksheet_title=sheet["worksheet_title"],
            column=column,
            row=row["sheet_row"],
            value=row["crash_free_percent"],
        )


def completed_quarters(months: list[tuple[int, int]]) -> list[tuple[int, int]]:
    present = set(months)
    quarters: list[tuple[int, int]] = []
    years = sorted({year for year, _ in months})
    for year in years:
        for quarter in range(1, 5):
            needed = [(year, (quarter - 1) * 3 + offset) for offset in (1, 2, 3)]
            if all(item in present for item in needed):
                quarters.append((year, quarter))
    return quarters


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    apps = load_apps()
    cell_map = load_cell_map()
    sheet = apps["sheet"]

    if args.prepare_year is not None:
        title = prepare_year_sheet(sheet, cell_map, args.prepare_year)
        print(f"prepared {title}")
        return 0

    end_year, end_month = parse_month(args.month)

    if args.backfill:
        if args.from_month:
            start_year, start_month = parse_month(args.from_month)
        else:
            start_year, start_month = end_year, 1
        months = iter_months((start_year, start_month), (end_year, end_month))
    else:
        months = [(end_year, end_month)]

    month_rows: dict[tuple[int, int], list[dict]] = {}
    for year, month in months:
        period = f"{year:04d}-{month:02d}"
        rows = []
        missing = False
        for metric in cell_map["metrics"]:
            start, end = month_bounds(year, month)
            row = fetch_period(apps, metric, start, end)
            if row is None:
                print(f"{period} {metric['label']}: no NR data")
                missing = True
                break
            print_metric(period, metric["label"], row)
            rows.append(row)
        if not missing:
            month_rows[(year, month)] = rows

    filled_months = list(month_rows)
    quarter_rows: dict[tuple[int, int], list[dict]] = {}
    quarters = completed_quarters(filled_months)
    if not args.backfill and end_month in (3, 6, 9, 12) and (end_year, end_month) in month_rows:
        quarters = [(end_year, quarter_for_month(end_month))]
    if args.backfill and filled_months:
        last_year, last_month = filled_months[-1]
        open_quarter = quarter_for_month(last_month)
        quarter_months = [
            (last_year, (open_quarter - 1) * 3 + offset) for offset in (1, 2, 3)
        ]
        available = [item for item in quarter_months if item in month_rows]
        if available and (last_year, open_quarter) not in quarters:
            start, _ = month_bounds(*available[0])
            _, end = month_bounds(*available[-1])
            rows = []
            for metric in cell_map["metrics"]:
                row = fetch_period(apps, metric, start, end)
                if row is None:
                    rows = []
                    break
                print_metric(f"{last_year} Q{open_quarter} partial", metric["label"], row)
                rows.append(row)
            if rows:
                quarter_rows[(last_year, open_quarter)] = rows

    for year, quarter in quarters:
        start, end = quarter_bounds(year, quarter)
        rows = []
        for metric in cell_map["metrics"]:
            row = fetch_period(apps, metric, start, end)
            if row is None:
                rows = []
                break
            print_metric(f"{year} Q{quarter}", metric["label"], row)
            rows.append(row)
        if rows:
            quarter_rows[(year, quarter)] = rows

    if args.dry_run:
        print("dry-run: sheet not updated")
        return 0

    years = sorted({year for year, _ in months} | {year for year, _ in month_rows} | {end_year})
    for year in years:
        year_sheet = sheet_for_year(sheet, year)
        if args.backfill:
            clear_worksheet(
                spreadsheet_id=year_sheet["spreadsheet_id"],
                worksheet_title=year_sheet["worksheet_title"],
            )
        headers = ensure_year_layout(year_sheet, cell_map, year)

        for (row_year, month), rows in month_rows.items():
            if row_year != year:
                continue
            write_period_column(
                sheet=year_sheet,
                headers=headers,
                header=month_label(month),
                rows=rows,
            )
            print(f"wrote {year:04d}-{month:02d} to {year_worksheet_title(year)} {month_label(month)}")

        for (row_year, quarter), rows in quarter_rows.items():
            if row_year != year:
                continue
            write_period_column(
                sheet=year_sheet,
                headers=headers,
                header=quarter_label(quarter),
                rows=rows,
            )
            print(f"wrote {year} {quarter_label(quarter)}")

        write_note_and_timestamp(year_sheet, cell_map)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
