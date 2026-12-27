from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from calendar import monthrange
from typing import Any

from src.ssl_context import ssl_context

MONTH_NAMES = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


class NewRelicError(RuntimeError):
    pass


def month_bounds(year: int, month: int) -> tuple[str, str]:
    if month < 1 or month > 12:
        raise ValueError(f"Invalid month: {month}")
    last_day = monthrange(year, month)[1]
    start = f"{year:04d}-{month:02d}-01"
    if month == 12:
        end = f"{year + 1:04d}-01-01"
    else:
        end = f"{year:04d}-{month + 1:02d}-01"
    _ = last_day
    return start, end


def quarter_bounds(year: int, quarter: int) -> tuple[str, str]:
    if quarter < 1 or quarter > 4:
        raise ValueError(f"Invalid quarter: {quarter}")
    start_month = (quarter - 1) * 3 + 1
    start, _ = month_bounds(year, start_month)
    _, end = month_bounds(year, start_month + 2)
    return start, end


def year_bounds(year: int) -> tuple[str, str]:
    return f"{year:04d}-01-01", f"{year + 1:04d}-01-01"


def quarter_for_month(month: int) -> int:
    if month < 1 or month > 12:
        raise ValueError(f"Invalid month: {month}")
    return (month - 1) // 3 + 1


def month_label(month: int) -> str:
    if month < 1 or month > 12:
        raise ValueError(f"Invalid month: {month}")
    return MONTH_NAMES[month - 1]


def quarter_label(quarter: int) -> str:
    if quarter < 1 or quarter > 4:
        raise ValueError(f"Invalid quarter: {quarter}")
    return f"Q{quarter}"


def year_value_label(year: int) -> str:
    return f"Y{year} Value"


def year_headers(year: int) -> list[str]:
    headers = ["KPIs"]
    for month in range(1, 13):
        headers.append(month_label(month))
        if month % 3 == 0:
            headers.append(quarter_label(quarter_for_month(month)))
    headers.append(year_value_label(year))
    return headers


def crash_free_percent(session_users: int, crash_users: int) -> float:
    if session_users <= 0:
        raise NewRelicError("No MobileSession users for the requested period")
    if crash_users < 0:
        raise NewRelicError("Crash user count cannot be negative")
    bounded_crash_users = min(crash_users, session_users)
    return (1 - (bounded_crash_users / session_users)) * 100


def _api_key() -> str:
    key = os.environ.get("NEW_RELIC_USER_API_KEY", "").strip()
    if not key:
        raise NewRelicError("NEW_RELIC_USER_API_KEY is not set")
    return key


def nrql_unique_users(
    *,
    graphql_url: str,
    account_id: int,
    event_type: str,
    app_name: str,
    os_name: str,
    start: str,
    end: str,
    timezone: str,
) -> int:
    query = (
        f"SELECT uniqueCount(uuid) FROM {event_type} "
        f"WHERE appName = '{app_name}' AND osName = '{os_name}' "
        f"SINCE '{start}' UNTIL '{end}' WITH TIMEZONE '{timezone}'"
    )
    payload = {
        "query": (
            "{ actor { account(id: %d) { nrql(query: %s, timeout: 120) { results } } } }"
            % (account_id, json.dumps(query))
        )
    }
    request = urllib.request.Request(
        graphql_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "API-Key": _api_key(),
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120, context=ssl_context()) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise NewRelicError(f"New Relic HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise NewRelicError(f"New Relic request failed: {exc.reason}") from exc

    if body.get("errors"):
        raise NewRelicError(f"New Relic GraphQL error: {body['errors'][0]}")

    results = (
        ((body.get("data") or {}).get("actor") or {})
        .get("account", {})
        .get("nrql", {})
        .get("results")
        or []
    )
    if not results:
        return 0
    value = results[0].get("uniqueCount.uuid", results[0].get("uniqueCount"))
    return int(value or 0)


def fetch_crash_free_range(
    *,
    apps: dict[str, Any],
    os_name: str,
    start: str,
    end: str,
) -> dict[str, Any]:
    nr_cfg = apps["new_relic"]
    common = {
        "graphql_url": nr_cfg["graphql_url"],
        "account_id": int(nr_cfg["account_id"]),
        "app_name": nr_cfg["app_name"],
        "os_name": os_name,
        "start": start,
        "end": end,
        "timezone": nr_cfg["timezone"],
    }
    session_users = nrql_unique_users(event_type="MobileSession", **common)
    crash_users = nrql_unique_users(event_type="MobileCrash", **common)
    percent = crash_free_percent(session_users, crash_users)
    return {
        "os_name": os_name,
        "session_users": session_users,
        "crash_users": crash_users,
        "crash_free_percent": round(percent, 2),
        "start": start,
        "end": end,
    }


def fetch_crash_free(
    *,
    apps: dict[str, Any],
    os_name: str,
    year: int,
    month: int,
) -> dict[str, Any]:
    start, end = month_bounds(year, month)
    return fetch_crash_free_range(apps=apps, os_name=os_name, start=start, end=end)
