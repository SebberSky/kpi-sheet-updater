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
from src.nr_crash_free import fetch_crash_free
from src.sheets_writer import ensure_month_column, write_headers_if_empty, write_metric

TZ = timezone(timedelta(hours=7))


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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Update monthly Crash Free User KPI sheet")
    parser.add_argument("--month", default="auto", help="YYYY-MM or auto (last full month)")
    parser.add_argument("--dry-run", action="store_true", help="Print metrics without writing the sheet")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    year, month = parse_month(args.month)
    month_label = f"{year:04d}-{month:02d}"
    apps = load_apps()
    cell_map = load_cell_map()

    results = []
    for metric in cell_map["metrics"]:
        row = fetch_crash_free(
            apps=apps,
            os_name=metric["os_name"],
            year=year,
            month=month,
        )
        row["key"] = metric["key"]
        row["label"] = metric["label"]
        row["sheet_row"] = int(metric["row"])
        results.append(row)
        print(
            f"{month_label} {metric['label']}: {row['crash_free_percent']:.2f}% "
            f"(sessions={row['session_users']} crashes={row['crash_users']})"
        )

    if args.dry_run:
        print("dry-run: sheet not updated")
        return 0

    sheet = apps["sheet"]
    write_headers_if_empty(
        spreadsheet_id=sheet["spreadsheet_id"],
        worksheet_title=sheet["worksheet_title"],
        labels=[(int(metric["row"]), metric["label"]) for metric in cell_map["metrics"]],
    )
    column = ensure_month_column(
        spreadsheet_id=sheet["spreadsheet_id"],
        worksheet_title=sheet["worksheet_title"],
        month_label=month_label,
        header_row=int(cell_map["header_row"]),
    )
    for row in results:
        write_metric(
            spreadsheet_id=sheet["spreadsheet_id"],
            worksheet_title=sheet["worksheet_title"],
            column=column,
            row=row["sheet_row"],
            value=row["crash_free_percent"],
        )
    write_metric(
        spreadsheet_id=sheet["spreadsheet_id"],
        worksheet_title=sheet["worksheet_title"],
        column="A",
        row=int(cell_map.get("updated_at_row", 5)),
        value="updated_at",
    )
    write_metric(
        spreadsheet_id=sheet["spreadsheet_id"],
        worksheet_title=sheet["worksheet_title"],
        column="B",
        row=int(cell_map.get("updated_at_row", 5)),
        value=datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S%z"),
    )
    print(f"wrote {month_label} to column {column}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
