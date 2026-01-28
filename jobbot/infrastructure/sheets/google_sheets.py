from typing import List

import gspread
from google.oauth2.service_account import Credentials
from gspread.utils import rowcol_to_a1


class GoogleSheetsRepository:
    def __init__(self, sheet_url: str, credentials_path: str, worksheet_name: str = "") -> None:
        if not sheet_url:
            raise RuntimeError("config.sheet_url is required.")
        if not credentials_path:
            raise RuntimeError("config.credentials_path is required.")
        self._sheet_url = sheet_url
        self._credentials_path = credentials_path
        self._worksheet_name = worksheet_name
        self._worksheet = None

    def _open_worksheet(self):
        if self._worksheet is not None:
            return self._worksheet
        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
        creds = Credentials.from_service_account_file(self._credentials_path, scopes=scopes)
        client = gspread.authorize(creds)
        spreadsheet = client.open_by_url(self._sheet_url)
        if self._worksheet_name:
            self._worksheet = spreadsheet.worksheet(self._worksheet_name)
        else:
            self._worksheet = spreadsheet.sheet1
        return self._worksheet

    def get_all_values(self) -> List[List[str]]:
        worksheet = self._open_worksheet()
        return worksheet.get_all_values()

    def append_rows(self, rows: List[List[str]]) -> None:
        worksheet = self._open_worksheet()
        worksheet.append_rows(rows, value_input_option="USER_ENTERED")

    def update_rows(self, start_row: int, rows: List[List[str]], total_columns: int) -> None:
        worksheet = self._open_worksheet()
        start_cell = rowcol_to_a1(start_row, 1)
        end_cell = rowcol_to_a1(start_row + len(rows) - 1, total_columns)
        worksheet.update(f"{start_cell}:{end_cell}", rows, value_input_option="USER_ENTERED")

    def get_headers(self) -> List[str]:
        worksheet = self._open_worksheet()
        return worksheet.row_values(1)
