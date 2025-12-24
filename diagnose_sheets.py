"""
Script to diagnose Google Sheets column issues
"""

import gspread
from google.oauth2.service_account import Credentials

SCOPE = [
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/drive'
]

SHEET_ID = "1rpuXdpfwjy0BQcaZcn0Acbh-Se6L3PvyNGiNu4NLcPA"

def diagnose():
    try:
        # Authenticate
        creds = Credentials.from_service_account_file('credentials.json', scopes=SCOPE)
        client = gspread.authorize(creds)
        
        # Open sheet
        spreadsheet = client.open_by_key(SHEET_ID)
        worksheet = spreadsheet.worksheet("Candidates")
        
        # Get headers
        headers = worksheet.row_values(1)
        
        print("\n" + "="*80)
        print("GOOGLE SHEETS DIAGNOSIS")
        print("="*80)
        
        print(f"\n📊 Total Columns: {len(headers)}\n")
        
        # Looking for specific columns
        target_columns = [
            "Current CTC",
            "Reference 1 Organization",
            "Reference 2 Contact",
            "Preferred Location"
        ]
        
        print("🔍 Looking for target columns:\n")
        
        for target in target_columns:
            found = False
            for i, header in enumerate(headers, 1):
                if target.lower() == header.lower():
                    print(f"  ✅ '{target}'")
                    print(f"     Column {i}: '{header}'")
                    print(f"     Exact match: {target == header}")
                    print(f"     Length: {len(header)} chars")
                    found = True
                    break
            
            if not found:
                print(f"  ❌ '{target}' - NOT FOUND")
                # Look for similar names
                similar = [h for h in headers if target.lower() in h.lower() or h.lower() in target.lower()]
                if similar:
                    print(f"     Similar columns found: {similar}")
            print()
        
        print("\n" + "="*80)
        print("ALL COLUMN HEADERS (1-indexed):")
        print("="*80 + "\n")
        
        for i, header in enumerate(headers, 1):
            print(f"{i:3d}. '{header}'")
        
        print("\n" + "="*80)
        
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        print("Make sure credentials.json exists in the project folder")

if __name__ == "__main__":
    diagnose()
