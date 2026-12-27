# VAL-5422 KPI sheet updater

Monthly New Relic Crash Free User writer for the test Google Sheet.

Play ANR is out of scope for this round.

## Local dry-run

```bash
cd /Users/guyrocker/apps/kpi-sheet-updater
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
set -a
source ~/.cursor/secrets/newrelic.env
source ~/.cursor/secrets/kpi-sheet.env
set +a
.venv/bin/python cli.py --month auto --dry-run
.venv/bin/python cli.py --month 2026-11
.venv/bin/python cli.py --backfill --from-month 2026-10 --month 2026-11
.venv/bin/python cli.py --prepare-year 2027
```

Each year has its own tab (`Y2026`, `Y2027`). Layout matches the ticket sample: January–December, Q1–Q4, and `Y{year} Value`.
Quarter values use unique users across the quarter, not an average of monthly percents.
NR currently keeps about 90 days of MobileSession data, so older months stay empty.

## Jenkins

- Host: `https://jenkins-ios.signalbay.fyi`
- Job: `Auto Jobs/KPI-Sheet-Monthly`
- Credentials: `nr-user-api-key`, `kpi-google-sa-json`
- SCM: `https://github.com/SebberSky/kpi-sheet-updater` (HTTPS; iOS Jenkins has no GitHub SSH host key)
- Test sheet: https://docs.google.com/spreadsheets/d/1kcf3i1gquXzPCanpPH8ywQKfLnNHw-2AaPUn6JAo1PE
- Share the sheet with the writer service account as Editor

`--month auto` writes the previous calendar month in Asia/Bangkok.

Build with Parameters: `MONTH=2026-11`, `DRY_RUN=true` to print without writing.
