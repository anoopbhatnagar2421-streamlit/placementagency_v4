"""
Script to check Company sheet column structure
"""

import gspread
from google.oauth2.service_account import Credentials

SCOPE = [
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/drive'
]

SHEET_ID = "1rpuXdpfwjy0BQcaZcn0Acbh-Se6L3PvyNGiNu4NLcPA"

def check_company_columns():
    try:
        creds = Credentials.from_service_account_file('credentials.json', scopes=SCOPE)
        client = gspread.authorize(creds)
        
        spreadsheet = client.open_by_key(SHEET_ID)
        worksheet = spreadsheet.worksheet("CID")
        
        headers = worksheet.row_values(1)
        
        print("\n" + "="*80)
        print("COMPANY SHEET (CID) COLUMNS")
        print("="*80 + "\n")
        
        for i, header in enumerate(headers, 1):
            print(f"{i:3d}. {header}")
        
        print("\n" + "="*80)
        print(f"Total Columns: {len(headers)}")
        print("="*80 + "\n")
        
    except Exception as e:
        print(f"❌ Error: {str(e)}")

if __name__ == "__main__":
    check_company_columns()
