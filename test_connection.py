import streamlit as st
import gspread
from oauth2client.service_account import ServiceAccountCredentials

SHEET_ID = "1rpuXdpfwjy0BQcaZcn0Acbh-Se6L3PvyNGiNu4NLcPA"
CRED_FILE = "credentials.json"

st.title("🔍 Connection Test")

# Test 1: credentials.json exists?
import os
if os.path.exists(CRED_FILE):
    st.success("✅ credentials.json found")
else:
    st.error("❌ credentials.json NOT found!")
    st.stop()

# Test 2: Google Sheets connection
try:
    scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
    creds = ServiceAccountCredentials.from_json_keyfile_name(CRED_FILE, scope)
    client = gspread.authorize(creds)
    st.success("✅ Google Sheets connection OK")
    
    # Test 3: Sheet access
    sheet = client.open_by_key(SHEET_ID)
    st.success(f"✅ Sheet accessible: {sheet.title}")
    
    # Test 4: Users tab
    try:
        users_tab = sheet.worksheet("Users")
        st.success("✅ Users tab found")
        data = users_tab.get_all_records()
        st.write("Users data:", data)
    except:
        st.error("❌ Users tab NOT found or empty")
        
except Exception as e:
    st.error(f"❌ Connection failed: {str(e)}")
