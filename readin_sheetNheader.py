import gspread
from oauth2client.service_account import ServiceAccountCredentials


# =========================
# GOOGLE SHEETS AUTH
# =========================
def get_gs_client():
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = ServiceAccountCredentials.from_json_keyfile_name(
        "credentials.json", scope
    )
    client = gspread.authorize(creds)
    return client


# =========================
# MAIN LOGIC
# =========================
def get_sheet_headers(spreadsheet_id: str):
    client = get_gs_client()
    spreadsheet = client.open_by_key(spreadsheet_id)

    result = {}

    worksheets = spreadsheet.worksheets()

    for ws in worksheets:
        sheet_name = ws.title

        try:
            # First row = header
            headers = ws.row_values(1)

            # Remove empty headers
            headers = [h.strip() for h in headers if h.strip()]

        except Exception:
            headers = []

        result[sheet_name] = headers

    return result


# =========================
# RUN
# =========================
if __name__ == "__main__":
    spreadsheet_id = input("Enter Google Spreadsheet ID: ").strip()

    data = get_sheet_headers(spreadsheet_id)

    print("\n=== SHEET HEADER REPORT ===\n")
    for sheet, headers in data.items():
        print(f"Sheet Name: {sheet}")
        if headers:
            print("Headers:")
            for h in headers:
                print(f"  - {h}")
        else:
            print("Headers: ❌ No headers found")
        print("-" * 40)
