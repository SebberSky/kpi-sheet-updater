import unittest
from unittest.mock import patch

from src.nr_crash_free import year_headers
from src.sheets_writer import ensure_year_worksheet


class EnsureYearWorksheetTests(unittest.TestCase):
    def test_EnsureYearWorksheet_WhenSheet1And2026_ThenRenamesToY2026(self):
        requests = []

        def fake_batch_update(*, spreadsheet_id, requests):
            requests_holder.extend(requests)
            return {}

        requests_holder = requests
        with patch(
            "src.sheets_writer.list_worksheets",
            return_value=[{"title": "Sheet1", "sheetId": 0}],
        ), patch("src.sheets_writer.batch_update", side_effect=fake_batch_update):
            title = ensure_year_worksheet(spreadsheet_id="sheet", year=2026)

        self.assertEqual(title, "Y2026")
        self.assertEqual(len(requests), 1)
        self.assertEqual(
            requests[0]["updateSheetProperties"]["properties"]["title"],
            "Y2026",
        )
        self.assertNotIn("addSheet", requests[0])

    def test_EnsureYearWorksheet_WhenY2027Missing_ThenAddsY2027(self):
        requests = []

        def fake_batch_update(*, spreadsheet_id, requests):
            requests_holder.extend(requests)
            return {}

        requests_holder = requests
        with patch(
            "src.sheets_writer.list_worksheets",
            return_value=[{"title": "Y2026", "sheetId": 0}],
        ), patch("src.sheets_writer.batch_update", side_effect=fake_batch_update):
            title = ensure_year_worksheet(spreadsheet_id="sheet", year=2027)

        self.assertEqual(title, "Y2027")
        self.assertEqual(requests, [{"addSheet": {"properties": {"title": "Y2027"}}}])

    def test_EnsureYearWorksheet_WhenY2026Exists_ThenDoesNotRenameSheet1(self):
        with patch(
            "src.sheets_writer.list_worksheets",
            return_value=[
                {"title": "Y2026", "sheetId": 1},
                {"title": "Sheet1", "sheetId": 0},
            ],
        ), patch("src.sheets_writer.batch_update") as batch_update:
            title = ensure_year_worksheet(spreadsheet_id="sheet", year=2026)

        self.assertEqual(title, "Y2026")
        batch_update.assert_not_called()


class MainYearTabTests(unittest.TestCase):
    def _metric_row(self, _apps, metric, _start, _end):
        return {
            "crash_free_percent": 99.1,
            "session_users": 10,
            "crash_users": 1,
            "key": metric["key"],
            "label": metric["label"],
            "sheet_row": int(metric["row"]),
        }

    def _run_month(self, month: str) -> list[str]:
        written_tabs: list[str] = []

        def fake_sheet_for_year(sheet, year):
            prepared = dict(sheet)
            prepared["worksheet_title"] = f"Y{year}"
            return prepared

        def fake_ensure_year_layout(sheet, cell_map, year):
            written_tabs.append(sheet["worksheet_title"])
            return year_headers(year)

        def fake_write_period_column(*, sheet, headers, header, rows):
            written_tabs.append(sheet["worksheet_title"])

        with patch("cli.fetch_period", side_effect=self._metric_row), patch(
            "cli.sheet_for_year", side_effect=fake_sheet_for_year
        ), patch(
            "cli.ensure_year_layout", side_effect=fake_ensure_year_layout
        ), patch(
            "cli.write_period_column", side_effect=fake_write_period_column
        ), patch(
            "cli.write_note_and_timestamp"
        ), patch(
            "cli.clear_worksheet"
        ) as clear_worksheet:
            from cli import main

            self.assertEqual(main(["--month", month]), 0)
            clear_worksheet.assert_not_called()
        return written_tabs

    def test_Main_WhenMonth202612_ThenWritesY2026(self):
        tabs = self._run_month("2026-12")
        self.assertTrue(tabs)
        self.assertTrue(all(tab == "Y2026" for tab in tabs))
        self.assertNotIn("Y2027", tabs)

    def test_Main_WhenMonth202701_ThenWritesY2027(self):
        tabs = self._run_month("2027-01")
        self.assertTrue(tabs)
        self.assertTrue(all(tab == "Y2027" for tab in tabs))
        self.assertNotIn("Y2026", tabs)


if __name__ == "__main__":
    unittest.main()
