import streamlit as st
import pandas as pd
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import logging

# Logger setup
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Google Sheets configuration
SPREADSHEET_ID = "1rpuXdpfwjy0BQcaZcn0Acbh-Se6L3PvyNGiNu4NLcPA"
SHEET_NAME = "Candidates"
CREDENTIALS_FILE = "credentials.json"

def get_credentials():
    """Get Google Sheets credentials"""
    try:
        scopes = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
        creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scopes)
        return creds
    except Exception as e:
        logger.error(f"Credentials error: {e}")
        return None

def fetch_data():
    """Fetch data from Google Sheets"""
    try:
        logger.info("Fetching data from Google Sheets...")
        creds = get_credentials()
        if creds is None:
            return None
        
        client = gspread.authorize(creds)
        spreadsheet = client.open_by_key(SPREADSHEET_ID)
        worksheet = spreadsheet.worksheet(SHEET_NAME)
        data = worksheet.get_all_records()
        df = pd.DataFrame(data)
        logger.info(f"Fetched {len(df)} records")
        return df
    except Exception as e:
        logger.error(f"Error fetching data: {e}")
        st.error(f"❌ Error fetching data: {e}")
        return None

def apply_filter(df, column, value):
    """Apply filter to dataframe"""
    try:
        return df[df[column] == value]
    except Exception as e:
        logger.error(f"Filter error: {e}")
        return df

def main():
    st.set_page_config(page_title="Test Filter", layout="wide")
    st.title("🧪 Test Filter - With Filtering")
    
    # Initialize session state
    if 'filters' not in st.session_state:
        st.session_state.filters = []
    if 'filtered_df' not in st.session_state:
        st.session_state.filtered_df = None
    if 'show_new_filter' not in st.session_state:
        st.session_state.show_new_filter = True
    
    # ============================================
    # STEP 1: Fetch data
    # ============================================
    logger.info("STEP 1: Starting data fetch...")
    st.info("🔄 STEP 1: Fetching data from Google Sheets...")
    
    original_df = fetch_data()
    
    if original_df is None:
        st.error("Failed to fetch data")
        return
    
    st.success("✅ STEP 1: Data fetched successfully!")
    logger.info(f"STEP 1: Fetched {len(original_df)} records")
    
    # ============================================
    # STEP 2: Exclude Selected candidates
    # ============================================
    logger.info("STEP 2: Excluding selected candidates...")
    st.info("🔍 STEP 2: Removing 'selected' candidates...")
    
    if 'Status' in original_df.columns:
        # Case-insensitive check
        selected_mask = original_df['Status'].str.lower() == 'selected'
        selected_df = original_df[selected_mask]
        excluded_count = len(selected_df)
        
        original_df = original_df[~selected_mask]
        
        st.success("✅ STEP 2: Selected candidates removed!")
        logger.info(f"STEP 2: Excluded {excluded_count} selected candidates, {len(original_df)} remaining")
    else:
        st.error("Status column not found!")
        logger.error("STEP 2: Status column not found")
        return
    
    if len(original_df) == 0:
        st.warning("⚠️ No candidates available for filtering.")
        return
    
    # ============================================
    # STEP 3: Get available columns for filtering
    # ============================================
    logger.info("STEP 3: Getting filter columns...")
    st.info("📋 STEP 3: Preparing filter columns...")
    
    headers = original_df.columns.tolist()
    st.success("✅ STEP 3: Filter columns prepared!")
    logger.info(f"STEP 3: Available columns: {headers}")
    
    # ============================================
    # STEP 4: Display applied filters
    # ============================================
    st.markdown("---")
    st.subheader("🔎 Applied Filters")
    
    if st.session_state.filters:
        for i, filter_item in enumerate(st.session_state.filters):
            col1, col2, col3 = st.columns([2, 2, 1])
            with col1:
                st.write(f"**Filter {i+1}:** {filter_item['column']}")
            with col2:
                st.write(f"= {filter_item['value']}")
            with col3:
                if st.button("Remove", key=f"remove_{i}"):
                    st.session_state.filters.pop(i)
                    logger.info(f"Filter {i+1} removed")
                    st.rerun()
    
    # ============================================
    # STEP 5: Add new filter
    # ============================================
    st.markdown("---")
    st.subheader("➕ Add New Filter")
    
    if st.session_state.show_new_filter:
        col1, col2, col3 = st.columns([2, 2, 1])
        
        with col1:
            selected_column = st.selectbox(
                "Select Column",
                headers,
                key="new_filter_column"
            )
        
        with col2:
            if selected_column:
                # Get unique values from current data (after previous filters)
                working_df = original_df.copy()
                for f in st.session_state.filters:
                    working_df = apply_filter(working_df, f['column'], f['value'])
                
                unique_vals = working_df[selected_column].unique().tolist()
                selected_value = st.selectbox(
                    "Select Value",
                    unique_vals,
                    key="new_filter_value"
                )
            else:
                selected_value = None
        
        with col3:
            if st.button("Apply Filter", key="apply_filter"):
                if selected_column and selected_value is not None:
                    st.session_state.filters.append({
                        'column': selected_column,
                        'value': selected_value
                    })
                    logger.info(f"Filter added: {selected_column} = {selected_value}")
                    st.session_state.show_new_filter = False
                    st.rerun()
    else:
        if st.button("➕ Add More Filter"):
            st.session_state.show_new_filter = True
            st.rerun()
    
    # ============================================
    # STEP 6: Apply all filters to data
    # ============================================
    logger.info("STEP 6: Applying filters...")
    
    working_df = original_df.copy()
    for filter_item in st.session_state.filters:
        working_df = apply_filter(working_df, filter_item['column'], filter_item['value'])
    
    st.session_state.filtered_df = working_df
    logger.info(f"STEP 6: {len(working_df)} candidates after filters")
    
    # ============================================
    # STEP 7: Display results
    # ============================================
    st.markdown("---")
    st.subheader(f"📋 Final Results ({len(st.session_state.filtered_df)} candidates)")
    
    if len(st.session_state.filtered_df) > 0:
        st.dataframe(
            st.session_state.filtered_df,
            use_container_width=True,
            height=400
        )
        logger.info(f"Displaying {len(st.session_state.filtered_df)} candidates")
    else:
        st.warning("⚠️ No candidates match the filters.")
        logger.warning("No candidates match current filters")

if __name__ == "__main__":
    main()