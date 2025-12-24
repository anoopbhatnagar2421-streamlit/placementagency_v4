"""
Script to add missing columns to Google Sheet
Run this ONCE to ensure all columns exist
"""

import gspread
from google.oauth2.service_account import Credentials

SCOPE = [
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/drive'
]

SHEET_ID = "1rpuXdpfwjy0BQcaZcn0Acbh-Se6L3PvyNGiNu4NLcPA"

# All required column headers
REQUIRED_COLUMNS = [
    "Candidate ID",
    "Date Applied",
    "Full Name",
    "Father Name",
    "DOB",
    "Gender",
    "Marital Status",
    "Category",
    "Aadhaar",
    "PAN",
    "Mobile",
    "Alt Mobile",
    "Email",
    "WhatsApp",
    "Current Address",
    "Current City",
    "Current District",
    "Current State",
    "Current PIN",
    "Permanent Address",
    "Permanent City",
    "Permanent District",
    "Permanent State",
    "Permanent PIN",
    "Job Pref 1",
    "Job Pref 2",
    "Job Pref 3",
    "Preferred Location",
    "Expected Salary",
    "Notice Period",
    "Willing to Relocate",
    "10th Board",
    "10th Year",
    "10th Percentage",
    "12th Board",
    "12th Stream",
    "12th Year",
    "12th Percentage",
    "Graduation Degree",
    "Graduation University",
    "Graduation Specialization",
    "Graduation Year",
    "Graduation Percentage",
    "Computer Skills",
    "Technical Skills",
    "Other Skills",
    "Hindi Level",
    "English Level",
    "Is Fresher",
    "Experience Years",
    "Experience Months",
    "Current CTC",
    "Disability",
    "Disability Details",  # यह column add होना चाहिए
    "Own Vehicle",
    "Driving License",
    "Reference 1 Name",
    "Reference 1 Designation",
    "Reference 1 Organization",
    "Reference 1 Contact",
    "Reference 2 Name",
    "Reference 2 Contact",
    "Status",
]

def add_missing_columns():
    try:
        # Authenticate
        creds = Credentials.from_service_account_file('credentials.json', scopes=SCOPE)
        client = gspread.authorize(creds)
        
        # Open sheet
        spreadsheet = client.open_by_key(SHEET_ID)
        worksheet = spreadsheet.worksheet("Candidates")
        
        # Get existing headers (first row)
        existing_headers = worksheet.row_values(1)
        print(f"\n📊 Existing columns ({len(existing_headers)}): {existing_headers}\n")
        
        # Find missing columns
        missing = [col for col in REQUIRED_COLUMNS if col not in existing_headers]
        
        if missing:
            print(f"❌ Missing columns ({len(missing)}):")
            for col in missing:
                print(f"  • {col}")
            
            # Add missing columns
            print(f"\n⏳ Adding {len(missing)} missing columns...")
            last_col = len(existing_headers)
            
            for i, col in enumerate(missing):
                cell = worksheet.cell(1, last_col + i + 1)
                cell.value = col
                worksheet.update_cell(1, last_col + i + 1, col)
                print(f"  ✅ Added: {col}")
            
            print("\n✨ All missing columns added successfully!")
        else:
            print("✅ All required columns already exist!")
        
        print(f"\n📊 Total columns now: {len(existing_headers) + len(missing)}")
        
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        print("Make sure credentials.json exists in the project folder")

if __name__ == "__main__":
    print("🔍 Checking Google Sheet columns...")
    add_missing_columns()
