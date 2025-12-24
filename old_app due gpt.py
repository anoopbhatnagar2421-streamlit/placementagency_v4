# ====================================================
# PAGE CONFIG
# ====================================================
import streamlit as st
st.set_page_config(
    page_title="Placement Agency",
    page_icon="💼",
    layout="wide"
)

import pandas as pd
from datetime import datetime
import gspread
from rapidfuzz import fuzz
from oauth2client.service_account import ServiceAccountCredentials
import os
import json

# Import modular filters
from filter_candidates import render_filter_section as render_candidate_filter
from filter_companies import render_filter_section as render_company_filter
# Import export utilities
from export_utils import export_single_match, export_to_interview_sheet
# Import candidate wizard for internal use
from candidate_wizard_module_old import render_wizard

# ====================================================
# GOOGLE SHEETS CONNECTION
# ====================================================
SHEET_ID = "1rpuXdpfwjy0BQcaZcn0Acbh-Se6L3PvyNGiNu4NLcPA"

# All required columns for Candidates sheet
REQUIRED_COLUMNS = [
    "Candidate ID", "Date Applied", "Full Name", "Father Name", "DOB",
    "Gender", "Marital Status", "Category", "Aadhaar", "PAN",
    "Mobile", "Alt Mobile", "Email", "WhatsApp",
    "Current Address", "Current City", "Current District", "Current State", "Current PIN",
    "Permanent Address", "Permanent City", "Permanent District", "Permanent State", "Permanent PIN",
    "Job Pref 1", "Job Pref 2", "Job Pref 3", "Preferred Location",
    "Expected Salary", "Notice Period", "Willing to Relocate",
    "10th Board", "10th Year", "10th Percentage",
    "12th Board", "12th Stream", "12th Year", "12th Percentage",
    "Graduation Degree", "Graduation University", "Graduation Specialization", "Graduation Year", "Graduation Percentage",
    "Computer Skills", "Technical Skills", "Other Skills",
    "Hindi Level", "English Level",
    "Is Fresher", "Experience Years", "Experience Months", "Current CTC",
    "Disability", "Disability Details", "Own Vehicle", "Driving License",
    "Reference 1 Name", "Reference 1 Designation", "Reference 1 Organization", "Reference 1 Contact",
    "Reference 2 Name", "Reference 2 Contact",
    "Status",
]

# ✅ Deployment ke liye (local vs Streamlit Cloud)
if os.path.exists("credentials.json"):
    CRED_FILE = "credentials.json"  # Local development
else:
    CRED_FILE = None  # Streamlit Cloud - use secrets


@st.cache_resource
def get_google_sheets_client():
    """Connect to Google Sheets"""
    try:
        scope = [
            "https://spreadsheets.google.com/feeds",
            "https://www.googleapis.com/auth/drive",
        ]

        if CRED_FILE:
            # Local development
            credentials = ServiceAccountCredentials.from_json_keyfile_name(
                CRED_FILE, scope
            )
        else:
            # Streamlit Cloud deployment
            creds_dict = st.secrets["gcp_service_account"]
            credentials = ServiceAccountCredentials.from_json_keyfile_dict(
                creds_dict, scope
            )

        client = gspread.authorize(credentials)
        return client
    except Exception as e:
        st.error(f"❌ Google Sheets connection error: {e}")
        return None


# ====================================================
# VERIFY AND ADD MISSING COLUMNS (SAFE - NO DATA LOSS)
# ====================================================
@st.cache_resource
def verify_sheet_columns():
    """
    Check and add missing columns to Candidates sheet.
    SAFE: Only adds headers, never modifies or deletes existing data.
    Also removes duplicate column headers.
    """
    try:
        client = get_google_sheets_client()
        if client is None:
            return
        
        spreadsheet = client.open_by_key(SHEET_ID)
        worksheet = spreadsheet.worksheet("Candidates")
        
        # Get existing headers (Row 1 only)
        existing_headers = worksheet.row_values(1)
        
        # Check for duplicate headers and remove them
        if len(existing_headers) != len(set(existing_headers)):
            print("⚠️ Duplicate column headers detected, cleaning up...")
            
            # Keep only first occurrence of each column
            seen = set()
            clean_headers = []
            duplicate_cols = []
            
            for i, header in enumerate(existing_headers):
                if header in seen:
                    duplicate_cols.append((i+1, header))  # 1-based index for gspread
                else:
                    clean_headers.append(header)
                    seen.add(header)
            
            if duplicate_cols:
                # Remove duplicates (delete from right to left to avoid index shift)
                for col_index, col_name in sorted(duplicate_cols, reverse=True):
                    worksheet.delete_columns(col_index)
                    print(f"  ✅ Removed duplicate: {col_name}")
                
                existing_headers = clean_headers
                print("✅ Sheet cleaned up")
        
        # Find missing columns
        missing = [col for col in REQUIRED_COLUMNS if col not in existing_headers]
        
        if missing:
            # SAFETY CHECK: Ensure we have at least 1 row of data before adding columns
            total_rows = len(worksheet.get_all_values())
            
            if total_rows > 0:
                # Add missing columns to the right of existing headers
                last_col = len(existing_headers)
                for i, col in enumerate(missing):
                    # update_cell only updates the cell, doesn't modify data
                    worksheet.update_cell(1, last_col + i + 1, col)
                
                print(f"✅ Added {len(missing)} missing columns (No data affected)")
        
        return True
    except Exception as e:
        print(f"⚠️ Could not verify columns: {e}")
        return False


# ====================================================
# SMALL HELPER: MAKE ALL COLUMNS STRING
# ====================================================
def _to_str_df(data):
    """Convert dict/records → DataFrame and force all columns to string."""
    df = pd.DataFrame(data)
    if not df.empty:
        for col in df.columns:
            df[col] = df[col].astype(str)
    return df


# ====================================================
# DATA FETCHERS
# ====================================================
@st.cache_data(ttl=300)
def get_companies():
    """Fetch companies from CID sheet"""
    try:
        client = get_google_sheets_client()
        if client:
            sheet = client.open_by_key(SHEET_ID).worksheet("CID")
            data = sheet.get_all_records()
            return _to_str_df(data)
        return pd.DataFrame()
    except Exception as e:
        st.warning(f"⚠️ Error fetching companies: {e}")
        return pd.DataFrame()


@st.cache_data(ttl=300)
def get_vacancies():
    """Fetch vacancies from Sheet4"""
    try:
        client = get_google_sheets_client()
        if client:
            sheet = client.open_by_key(SHEET_ID).worksheet("Sheet4")
            data = sheet.get_all_records()
            return _to_str_df(data)
        return pd.DataFrame()
    except Exception as e:
        st.warning(f"⚠️ Error fetching vacancies: {e}")
        return pd.DataFrame()


@st.cache_data(ttl=300)
def get_candidates():
    """Fetch candidates from Candidates sheet"""
    try:
        client = get_google_sheets_client()
        if client:
            sheet = client.open_by_key(SHEET_ID).worksheet("Candidates")
            data = sheet.get_all_records()
            return _to_str_df(data)
        return pd.DataFrame()
    except Exception as e:
        st.warning(f"⚠️ Error fetching candidates: {e}")
        return pd.DataFrame()


@st.cache_data(ttl=300)
def get_interviews():
    """Fetch interviews from Interview_Records sheet"""
    try:
        client = get_google_sheets_client()
        if client:
            sheet = client.open_by_key(SHEET_ID).worksheet("Interview_Records")
            data = sheet.get_all_records()
            return _to_str_df(data)
        return pd.DataFrame()
    except Exception as e:
        st.warning(f"⚠️ Error fetching interviews: {e}")
        return pd.DataFrame()


# ====================================================
# GENERIC APPEND TO SHEET
# ====================================================
def add_to_sheet(sheet_name, data_dict):
    """Add new row to Google Sheet with dynamic header matching"""
    try:
        client = get_google_sheets_client()
        if client:
            sheet = client.open_by_key(SHEET_ID).worksheet(sheet_name)
            headers = sheet.row_values(1)

            # Create row with values in correct column order
            row = []
            for header in headers:
                clean_header = header.strip()
                value = data_dict.get(clean_header, "")
                row.append(value)

            sheet.append_row(row)
            st.success("✅ Data added to Google Sheets!")
            st.cache_data.clear()
            return True
        else:
            st.error("❌ Cannot connect to Google Sheets")
            return False
    except Exception as e:
        st.error(f"❌ Error adding data: {e}")
        return False


# ====================================================
# COMPANY ID GENERATOR
# ====================================================
def generate_next_cid():
    """Generate next CID in format CID0001, CID0002, etc."""
    try:
        companies_df = get_companies()
        if len(companies_df) == 0 or "CID" not in companies_df.columns:
            return "CID0001"
        existing_cids = companies_df["CID"].tolist()
        numbers = []
        for cid in existing_cids:
            if isinstance(cid, str) and cid.startswith("CID"):
                try:
                    num = int(cid.replace("CID", ""))
                    numbers.append(num)
                except Exception:
                    pass
        next_num = max(numbers) + 1 if numbers else 1
        return f"CID{next_num:04d}"
    except Exception as e:
        st.warning(f"⚠️ CID generation error: {e}")
        return f"CID{pd.Timestamp.now().strftime('%Y%m%d%H%M')}"


# ====================================================
# SESSION STATE INITIALIZATION
# ====================================================
# Initialize session state
if "user" not in st.session_state:
    st.session_state["user"] = None
if "role" not in st.session_state:
    st.session_state["role"] = None
if "active_candidate_tab" not in st.session_state:
    st.session_state["active_candidate_tab"] = "View All Candidates"

# ====================================================
# DUMMY USERS (for now)
# ====================================================
USERS_DATA = {
    "admin": {"password": "admin", "role": "admin"},
    "company1": {"password": "company1", "role": "company"},
    "candidate1": {"password": "candidate1", "role": "candidate"},
}


# ====================================================
# LOGIN PAGE
# ====================================================
def login_page():
    st.title("🔐 Placement Agency Login")
    col1, col2 = st.columns([1, 2])
    with col1:
        username = st.text_input("Username", key="login_user")
        password = st.text_input("Password", type="password", key="login_pass")
        if st.button("Login", use_container_width=True):
            if username in USERS_DATA and USERS_DATA[username]["password"] == password:
                st.session_state["user"] = username
                st.session_state["role"] = USERS_DATA[username]["role"]
                st.success(
                    f"✅ Login Success! Role: {st.session_state['role'].upper()}"
                )
                st.rerun()
            else:
                st.error("❌ Invalid credentials!")


# ====================================================
# ADMIN TAB ROUTER
# ====================================================
def admin_tab():
    st.title("👨‍💼 Admin Dashboard")
    admin_menu = st.sidebar.radio(
        "Admin Menu",
        [
            "📊 Dashboard",
            "🏢 Company Management",
            "💼 Vacancy Management",
            "👥 Candidate Management",
            "🔍 Advanced Filtering",
            "🎯 Job Matching",
            "📋 Interview Management",
            "📈 Reports & Analytics",
        ],
    )
    if admin_menu == "📊 Dashboard":
        admin_dashboard()
    elif admin_menu == "🏢 Company Management":
        admin_company_mgmt()
    elif admin_menu == "💼 Vacancy Management":
        admin_vacancy_mgmt()
    elif admin_menu == "👥 Candidate Management":
        admin_candidate_mgmt()
    elif admin_menu == "🔍 Advanced Filtering":
        admin_advanced_filtering()
    elif admin_menu == "🎯 Job Matching":
        admin_job_matching()
    elif admin_menu == "📋 Interview Management":
        admin_interview_mgmt()
    elif admin_menu == "📈 Reports & Analytics":
        admin_reports()


# ====================================================
# ADMIN: DASHBOARD
# ====================================================
def admin_dashboard():
    st.subheader("📊 Dashboard Overview")
    companies_df = get_companies()
    vacancies_df = get_vacancies()
    candidates_df = get_candidates()
    interviews_df = get_interviews()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Companies", len(companies_df))
    col2.metric("Total Vacancies", len(vacancies_df))
    col3.metric("Total Candidates", len(candidates_df))
    col4.metric("Total Interviews", len(interviews_df))

    st.write("---")
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("📋 Recent Interviews")
        if len(interviews_df) > 0:
            st.dataframe(interviews_df.head(5), use_container_width=True)
        else:
            st.info("No interviews yet")
    with col2:
        st.subheader("📊 Interview Status")
        if len(interviews_df) > 0 and "Status" in interviews_df.columns:
            status_count = interviews_df["Status"].value_counts()
            st.bar_chart(status_count)
        else:
            st.info("No data available")


# ====================================================
# ADMIN: COMPANY MANAGEMENT
# ====================================================
def admin_company_mgmt():
    st.subheader("🏢 Company Management")
    tab1, tab2, tab3 = st.tabs(
        ["View All Companies", "Add Company", "Edit/Delete Company"]
    )

    # View tab
    with tab1:
        st.write("### All Companies")
        companies_df = get_companies()
        if len(companies_df) > 0:
            st.dataframe(companies_df, use_container_width=True)
        else:
            st.info("No companies found")

    # Add tab
    with tab2:
        st.write("### Add New Company")
        with st.form("add_company_form"):
            col1, col2 = st.columns(2)
            with col1:
                name = st.text_input("Company Name *")
                industry = st.selectbox(
                    "Industry *",
                    [
                        "IT/Software",
                        "Finance/Banking",
                        "Healthcare/Medical",
                        "Education/Training",
                        "Manufacturing",
                        "Retail/E-commerce",
                        "Construction/Real Estate",
                        "Hospitality/Tourism",
                        "Transportation/Logistics",
                        "Telecommunications",
                        "Media/Entertainment",
                        "Agriculture/Farming",
                        "Automotive",
                        "Pharmaceuticals",
                        "Energy/Utilities",
                        "Food & Beverage",
                        "Fashion/Textiles",
                        "Consulting",
                        "Legal Services",
                        "Marketing/Advertising",
                        "Insurance",
                        "NGO/Non-Profit",
                        "Government",
                        "Other",
                    ],
                )
                contact = st.text_input("Contact Email")
                phone = st.text_input("Contact Number")
                alt_phone = st.text_input("Alternate Number")
            with col2:
                description = st.text_area("Company Description")
                address = st.text_area("Address of Company")
                city = st.text_input("City")
                state = st.text_input("State")
                pin_code = st.text_input("PIN Code")
                website = st.text_input("Website")
            submitted = st.form_submit_button("➕ Add Company")

        if submitted:
            if not name:
                st.error("⚠️ Company Name is required!")
            else:
                final_cid = generate_next_cid()
                data = {
                    "Company Name": name,
                    "CID": final_cid,
                    "Industry": industry,
                    "Company Description": description,
                    "Contact Number": phone,
                    "Address of Company": address,
                    "City": city,
                    "State": state,
                    "PIN Code": pin_code,
                    "Email": contact,
                    "Website": website,
                    "Date Added": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "alternateNumber": alt_phone,
                }
                if add_to_sheet("CID", data):
                    st.success(
                        f"✅ Company '{name}' added successfully with CID: {final_cid}"
                    )
                    st.balloons()
                    import time

                    time.sleep(3)
                    st.rerun()

    # Edit tab
    with tab3:
        st.write("### Edit/Delete Company")
        st.info("⚠️ Edit/Delete functionality - Update directly in Google Sheets")
        companies_df = get_companies()
        if len(companies_df) > 0:
            st.dataframe(companies_df, use_container_width=True)


# ====================================================
# COMMON HELPERS FOR VACANCIES
# ====================================================
def _norm(s: str) -> str:
    return str(s).strip().lower().replace("_", " ").replace("-", " ")


def normalize_series(vals):
    return sorted({str(x).strip() for x in vals if str(x).strip()})


@st.cache_data(ttl=300)
def get_company_name_options():
    df = get_companies()
    pick = (
        "Company Name"
        if "Company Name" in df.columns
        else ("Company_Name" if "Company_Name" in df.columns else None)
    )
    return normalize_series(df[pick].dropna().tolist()) if pick else []


@st.cache_data(ttl=300)
def get_designation_options():
    client = get_google_sheets_client()
    if not client:
        return []
    ws = client.open_by_key(SHEET_ID).worksheet("Sheet2")
    rows = ws.get_all_records()
    df = pd.DataFrame(rows)
    return (
        normalize_series(df["Designation"].dropna().tolist())
        if "Designation" in df.columns
        else []
    )


@st.cache_data(ttl=300)
def get_sheet2_df():
    try:
        client = get_google_sheets_client()
        if not client:
            return pd.DataFrame()
        ws = client.open_by_key(SHEET_ID).worksheet("Sheet2")
        rows = ws.get_all_records()
        return pd.DataFrame(rows)
    except Exception:
        return pd.DataFrame()


def lookup_cid(company_name: str) -> str:
    df = get_companies()
    if df.empty:
        return ""
    name_col = (
        "Company Name"
        if "Company Name" in df.columns
        else ("Company_Name" if "Company_Name" in df.columns else None)
    )
    if not name_col or "CID" not in df.columns:
        return ""
    key = str(company_name).strip().lower()
    hit = df[df[name_col].astype(str).str.strip().str.lower() == key]
    return str(hit.iloc[0]["CID"]) if not hit.empty and "CID" in hit.columns else ""


def lookup_dgn_id(job_title: str) -> str:
    df2 = get_sheet2_df()
    if df2.empty:
        return ""
    des_col = "Designation" if "Designation" in df2.columns else None
    dgn_col = (
        "DGN ID"
        if "DGN ID" in df2.columns
        else ("DGN_ID" if "DGN_ID" in df2.columns else None)
    )
    if not des_col or not dgn_col:
        return ""
    key = str(job_title).strip().lower()
    hit = df2[df2[des_col].astype(str).str.strip().str.lower() == key]
    return str(hit.iloc[0][dgn_col]) if not hit.empty else ""


@st.cache_data(ttl=300)
def get_education_options():
    """
    Priority:
    1) Sheet title case-insensitive: 'education' → column 'Academic Education'
    2) Fallback: 'Sheet4' → column 'Education Required'
    3) Final defaults list
    """
    try:
        client = get_google_sheets_client()
        if not client:
            return ["12th", "Diploma", "B.Sc", "B.Tech", "M.Sc", "MBA"]

        ss = client.open_by_key(SHEET_ID)
        titles = [ws.title for ws in ss.worksheets()]
        edu_title = next(
            (t for t in titles if t.strip().lower() == "education"), None
        )

        if edu_title:
            try:
                ws = ss.worksheet(edu_title)
                rows = ws.get_all_records()
                if rows:
                    df = pd.DataFrame(rows)
                    if "Academic Education" in df.columns:
                        return normalize_series(
                            df["Academic Education"].dropna().tolist()
                        )
            except gspread.exceptions.WorksheetNotFound:
                pass

        if "Sheet4" in titles:
            try:
                ws4 = ss.worksheet("Sheet4")
                rows4 = ws4.get_all_records()
                if rows4:
                    df4 = pd.DataFrame(rows4)
                    if "Education Required" in df4.columns:
                        return normalize_series(
                            df4["Education Required"].dropna().tolist()
                        )
            except gspread.exceptions.WorksheetNotFound:
                pass

        return ["12th", "Diploma", "B.Sc", "B.Tech", "M.Sc", "MBA"]
    except Exception:
        return ["12th", "Diploma", "B.Sc", "B.Tech", "M.Sc", "MBA"]


def add_to_sheet_safe(sheet_name, data_dict):
    """Header-insensitive append; maps keys to Sheet first-row headers after normalizing."""
    try:
        client = get_google_sheets_client()
        if not client:
            st.error("❌ Cannot connect to Google Sheets")
            return False
        ws = client.open_by_key(SHEET_ID).worksheet(sheet_name)
        headers = ws.row_values(1)
        norm_map = {
            _norm(k): (v.strip() if isinstance(v, str) else v)
            for k, v in data_dict.items()
        }
        row = [norm_map.get(_norm(h), "") for h in headers]
        ws.append_row(row)
        st.cache_data.clear()
        return True
    except Exception as e:
        st.error(f"❌ Error adding data: {e}")
        return False


# ====================================================
# ADMIN: VACANCY MANAGEMENT
# ====================================================
def admin_vacancy_mgmt():
    st.subheader("💼 Vacancy Management")
    tab1, tab2 = st.tabs(["View All Vacancies", "Add Vacancy"])

    # View tab
    with tab1:
        st.write("### All Vacancies")
        vacancies_df = get_vacancies()
        if len(vacancies_df) > 0:
            st.dataframe(vacancies_df, use_container_width=True)
        else:
            st.info("No vacancies found")

    # Add tab
    with tab2:
        st.write("### Add New Vacancy")

        company_opts = get_company_name_options()
        dgn_opts = get_designation_options()
        edu_opts = get_education_options()

        if "vac_step" not in st.session_state:
            st.session_state.vac_step = 0  # reserved if multi-step later

        with st.form("add_vacancy_form", clear_on_submit=True):
            t_basic, t_req, t_log = st.tabs(["Basic", "Requirements", "Logistics"])

            # Basic
            with t_basic:
                col1, col2 = st.columns(2)
                with col1:
                    company_name = st.selectbox(
                        "Company Name",
                        company_opts,
                        index=0 if company_opts else None,
                        placeholder="Select company",
                    )
                    job_title = st.selectbox(
                        "Job Title (Designation)",
                        dgn_opts,
                        index=0 if dgn_opts else None,
                        placeholder="Select designation",
                    )
                    vacancy_count = st.number_input(
                        "Vacancy Count", min_value=0, step=1, value=1
                    )
                with col2:
                    salary = st.text_input("Salary")
                    job_desc = st.text_area("Job Description", height=120)

            # Requirements
            with t_req:
                col1, col2 = st.columns(2)
                with col1:
                    edu_req = st.selectbox(
                        "Education Required",
                        edu_opts
                        if edu_opts
                        else ["12th", "Diploma", "B.Sc", "B.Tech", "M.Sc", "MBA"],
                        index=0,
                        placeholder="Select education",
                    )
                    skills_req = st.text_input("Skills Required")
                    exp_req = st.text_input("Experience Required")
                    gender_pref = st.selectbox(
                        "Gender Preference", ["Any", "Male", "Female", "Other"]
                    )
                with col2:
                    urgency = st.selectbox(
                        "Urgency Level", ["Low", "Medium", "High", "Critical"], index=0
                    )
                    age_min = st.number_input(
                        "Age Range Min", min_value=0, max_value=100, value=18, step=1
                    )
                    age_max = st.number_input(
                        "Age Range Max", min_value=0, max_value=100, value=60, step=1
                    )
                    pref_loc = st.text_input("Preferred Candidate Location")

            # Logistics
            with t_log:
                col1, col2 = st.columns(2)
                with col1:
                    job_city = st.text_input("Job Location/City")
                    job_type = st.selectbox(
                        "Job Type",
                        ["Full-time", "Part-time", "Contract", "Internship"],
                    )
                    work_mode = st.selectbox(
                        "Work Mode", ["Onsite", "Remote", "Hybrid"]
                    )
                    job_timing = st.text_input("Job Timing")
                with col2:
                    shift_timings = st.text_input("Shift Timings")
                    notice_ok = st.selectbox(
                        "Notice Period Acceptable",
                        ["Any", "Immediate", "15 days", "30 days", "60 days"],
                    )
                    contact_person = st.text_input("Contact Person")
                    contact_number = st.text_input("Contact Number")
                notes = st.text_area("Additional Notes", height=100)

            submit_vac = st.form_submit_button("➕ Add Vacancy", type="primary")

        if submit_vac:
            if not str(company_name).strip() or not str(job_title).strip():
                st.error("⚠️ Company Name और Job Title आवश्यक हैं!")
            else:
                cid_val = lookup_cid(company_name)
                dgn_id_val = lookup_dgn_id(job_title)

                data = {
                    "Company Name": str(company_name).strip(),
                    "CID": cid_val,
                    "Job Title": str(job_title).strip(),
                    "DGN ID": dgn_id_val,
                    "Salary": str(salary).strip(),
                    "Job Description": str(job_desc).strip(),
                    "Education Required": str(edu_req).strip(),
                    "Skills Required": str(skills_req).strip(),
                    "Experience Required": str(exp_req).strip(),
                    "Vacancy Count": vacancy_count,
                    "Contact Person": str(contact_person).strip(),
                    "Contact Number": str(contact_number).strip(),
                    "Additional Notes": str(notes).strip(),
                    "Date Added": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "Job Location/City": str(job_city).strip(),
                    "Gender Preference": str(gender_pref).strip(),
                    "Job Type": str(job_type).strip(),
                    "Job Timing": str(job_timing).strip(),
                    "Shift Timings": str(shift_timings).strip(),
                    "Notice Period Acceptable": str(notice_ok).strip(),
                    "Work Mode": str(work_mode).strip(),
                    "Age Range Min": age_min,
                    "Age Range Max": age_max,
                    "Preferred Candidate Location": str(pref_loc).strip(),
                    "status": "Open",
                    "Urgency Level": str(urgency).strip(),
                }

                if add_to_sheet_safe("Sheet4", data):
                    st.success(f"✅ Vacancy for '{job_title}' added!")
                    st.balloons()
                    import time

                    time.sleep(3)
                    st.rerun()


# ====================================================
# ADMIN: CANDIDATE MANAGEMENT
# ====================================================
def admin_candidate_mgmt():
    st.subheader("👥 Candidate Management")
    
    # Define tab names
    tab_names = [
        "View All Candidates", 
        "Add Candidate (Quick)", 
        "Add Candidate (Full Form)"
    ]
    
    # Get current active tab from session state
    if "active_candidate_tab" not in st.session_state:
        st.session_state["active_candidate_tab"] = tab_names[0]
    
    # Create tabs
    tab1, tab2, tab3 = st.tabs(tab_names)
    
    # TAB 1: View All Candidates
    with tab1:
        st.write("### All Candidates")
        st.info(
            "💡 Tip: Use 'Advanced Filtering' menu for detailed filtering with 70+ columns"
        )
        candidates_df = get_candidates()
        if len(candidates_df) > 0:
            st.dataframe(candidates_df, use_container_width=True, height=400)
            csv = candidates_df.to_csv(index=False)
            st.download_button(
                label="📤 Download All Candidates (CSV)",
                data=csv,
                file_name="all_candidates.csv",
                mime="text/csv",
            )
        else:
            st.info("No candidates found")

    # TAB 2: Quick Form
    with tab2:
        st.write("### Add Candidate (Quick Form)")
        with st.form("add_candidate_form"):
            col1, col2 = st.columns(2)
            with col1:
                cand_id = st.text_input("Candidate ID")
                name = st.text_input("Full Name")
                email = st.text_input("Email")
                phone = st.text_input("Phone")
                gender = st.radio("Gender", ["Male", "Female", "Other"])
            with col2:
                address = st.text_input("Address")
                education = st.selectbox(
                    "Education", ["12th", "B.Tech", "B.Sc", "M.Tech", "M.Sc", "MBA"]
                )
                skills = st.text_input("Skills (comma separated)")
                salary_exp = st.number_input("Expected Salary", min_value=0)
                experience = st.text_input("Experience (years)")
            location_pref = st.text_input("Location Preference")
            cand_submitted = st.form_submit_button("➕ Add Candidate")
        
        if cand_submitted:
            if not name or not email or not phone:
                st.error("⚠️ Name, Email, and Phone are required!")
            else:
                data = {
                    "Candidate_ID": cand_id,
                    "Name": name,
                    "Email": email,
                    "Phone": phone,
                    "Address": address,
                    "Education": education,
                    "Gender": gender,
                    "Skills": skills,
                    "Salary_Expected": salary_exp,
                    "Experience": experience,
                    "Location_Preference": location_pref,
                }
                if add_to_sheet_safe("Candidates", data):
                    st.success(f"✅ Candidate '{name}' added!")
                    # Stay on this tab
                    st.session_state["active_candidate_tab"] = tab_names[1]
    
    # TAB 3: Full Form (Wizard)
    with tab3:
        st.write("### Add Candidate (Full 70+ Field Form)")
        st.info("📝 Complete candidate registration with all details")
        
        # Set active tab when this tab is accessed
        st.session_state["active_candidate_tab"] = tab_names[2]
        
        # Call the wizard module
        render_wizard()
# ====================================================
# ADMIN: ADVANCED FILTERING
# ====================================================
def admin_advanced_filtering():
    st.subheader("🔍 Advanced Filtering System")
    st.markdown(
        "Filter candidates and companies with dynamic column selection - All 70+ columns available!"
    )
    st.info("💡 Pro Tip: Apply multiple cascading filters to narrow down results precisely")

    tab1, tab2 = st.tabs(["🔎 Filter Candidates", "🏢 Filter Companies"])
    with tab1:
        st.markdown("### Filter Candidates (All 70+ Columns)")
        st.markdown(
            "Select any column, apply filters, and download filtered results"
        )
        render_candidate_filter()
    with tab2:
        st.markdown("### Filter Companies/Vacancies (All Columns)")
        st.markdown(
            "Select any column, apply filters, and download filtered results"
        )
        render_company_filter()


# ====================================================
# JOB MATCHING (keep your existing implementation here)
# ====================================================
def admin_job_matching():
    # TODO: paste your existing job matching implementation here
    st.info("Job Matching module placeholder – add your existing logic here.")


# ====================================================
# INTERVIEW MANAGEMENT (keep your existing implementation here)
# ====================================================
def admin_interview_mgmt():
    # TODO: paste your existing interview management implementation here
    st.info("Interview Management module placeholder – add your existing logic here.")


# ====================================================
# REPORTS & ANALYTICS (keep your existing implementation here)
# ====================================================
def admin_reports():
    # TODO: paste your existing reports implementation here
    st.info("Reports & Analytics module placeholder – add your existing logic here.")


# ====================================================
# COMPANY PORTAL
# ====================================================
def company_tab():
    st.title("🏢 Company Portal")
    company_menu = st.sidebar.radio(
        "Company Menu",
        ["➕ New Company Registration", "💼 Post Vacancy", "View Vacancies", "View Applications"],
    )

    if company_menu == "➕ New Company Registration":
        st.subheader("Register New Company")
        with st.form("company_reg_form"):
            cid = st.text_input("Company ID")
            name = st.text_input("Company Name")
            industry = st.selectbox(
                "Industry", ["IT", "Finance", "Healthcare", "Education", "Manufacturing", "Other"]
            )
            contact = st.text_input("Contact Email")
            location = st.text_input("Location")
            submitted = st.form_submit_button("✅ Register Company")
        if submitted:
            data = {
                "CID": cid,
                "Company_Name": name,
                "Industry": industry,
                "Contact": contact,
                "Location": location,
            }
            if add_to_sheet("CID", data):
                st.success("✅ Company registered successfully!")

    elif company_menu == "💼 Post Vacancy":
        st.subheader("Post New Vacancy")
        with st.form("post_vacancy_form"):
            job_title = st.text_input("Job Title")
            salary = st.number_input("Salary", min_value=0)
            location = st.text_input("Location")
            skills = st.text_input("Skills (comma separated)")
            experience = st.text_input("Experience Required")
            education = st.selectbox(
                "Education Required", ["12th", "B.Tech", "B.Sc", "M.Tech", "M.Sc", "MBA"]
            )
            v_submitted = st.form_submit_button("📤 Post Vacancy")
        if v_submitted:
            data = {
                "Job_Title": job_title,
                "Salary": salary,
                "Location": location,
                "Skills": skills,
                "Experience": experience,
                "Education": education,
            }
            if add_to_sheet("Sheet4", data):
                st.success("✅ Vacancy posted successfully!")

    elif company_menu == "View Vacancies":
        st.subheader("Your Posted Vacancies")
        vacancies_df = get_vacancies()
        if len(vacancies_df) > 0:
            st.dataframe(vacancies_df, use_container_width=True)
        else:
            st.info("No vacancies posted yet")

    elif company_menu == "View Applications":
        st.subheader("Applications to Your Vacancies")
        candidates_df = get_candidates()
        if len(candidates_df) > 0:
            st.dataframe(candidates_df, use_container_width=True, height=400)
        else:
            st.info("No applications yet")


# ====================================================
# CANDIDATE PORTAL (INCLUDES FULL WIZARD)
# ====================================================
def candidate_tab():
    st.title("👥 Candidate Portal")
    candidate_menu = st.sidebar.radio(
        "Candidate Menu",
        [
            "➕ Quick Registration",
            "📝 Full Application Form",
            "💼 Apply for Job",
            "📋 My Applications",
            "🏢 View Company Info",
        ],
    )

    # QUICK REGISTRATION
    if candidate_menu == "➕ Quick Registration":
        st.subheader("Quick Candidate Registration")
        st.info("⚡ Fast registration with basic information")

        with st.form("candidate_reg_form"):
            col1, col2 = st.columns(2)
            with col1:
                cand_id = st.text_input("Candidate ID")
                name = st.text_input("Full Name")
                email = st.text_input("Email")
                phone = st.text_input("Phone")
                gender = st.radio("Gender", ["Male", "Female", "Other"])
            with col2:
                address = st.text_input("Address")
                education = st.selectbox(
                    "Education", ["12th", "B.Tech", "B.Sc", "M.Tech", "M.Sc", "MBA"]
                )
                skills = st.text_input("Skills (comma separated)")
                salary_exp = st.number_input("Expected Salary", min_value=0)
                experience = st.text_input("Experience (years)")
            location_pref = st.text_input("Location Preference")
            reg_submitted = st.form_submit_button("✅ Register")

        if reg_submitted:
            data = {
                "Candidate ID": cand_id,
                "Name": name,
                "Email": email,
                "Mobile": phone,
                "Address": address,
                "Education": education,
                "Gender": gender,
                "Skills": skills,
                "Expected Salary": salary_exp,
                "Experience": experience,
                "Preferred Location": location_pref,
            }
            if add_to_sheet("Candidates", data):
                st.success("✅ Registration successful!")
                st.balloons()

    # FULL WIZARD (INTERNAL)
    elif candidate_menu == "📝 Full Application Form":
        st.subheader("Full Candidate Application (7-Step Wizard)")
        st.info("Use this detailed form for complete candidate profile.")
        
        # Ensure wizard stays persistent
        if "candidate_portal_wizard" not in st.session_state:
            st.session_state["candidate_portal_wizard"] = True
        
        # Wizard UI is fully handled inside candidate_wizard_module
        render_wizard()

    # APPLY FOR JOB
    elif candidate_menu == "💼 Apply for Job":
        st.subheader("Browse & Apply for Jobs")
        vacancies_df = get_vacancies()
        if len(vacancies_df) > 0:
            # Handle both Job_Title / Job Title
            job_col = (
                "Job_Title"
                if "Job_Title" in vacancies_df.columns
                else ("Job Title" if "Job Title" in vacancies_df.columns else None)
            )
            if job_col:
                selected_job = st.selectbox(
                    "Select Job to Apply", vacancies_df[job_col].tolist()
                )
                job_details = vacancies_df[vacancies_df[job_col] == selected_job].iloc[0]
                col1, col2 = st.columns(2)
                with col1:
                    st.write(f"**Job Title:** {job_details.get(job_col, 'N/A')}")
                    st.write(f"**Salary:** {job_details.get('Salary', 'N/A')}")
                    st.write(
                        f"**Location:** {job_details.get('Job Location/City', job_details.get('Location', 'N/A'))}"
                    )
                with col2:
                    st.write(
                        f"**Skills:** {job_details.get('Skills Required', job_details.get('Skills', 'N/A'))}"
                    )
                    st.write(
                        f"**Experience:** {job_details.get('Experience Required', job_details.get('Experience', 'N/A'))}"
                    )
                    st.write(
                        f"**Education:** {job_details.get('Education Required', job_details.get('Education', 'N/A'))}"
                    )
                if st.button("✅ Apply Now"):
                    st.success(
                        "✅ Application submitted successfully! (Application workflow to be integrated)"
                    )
            else:
                st.info("Vacancies sheet is missing Job Title column.")
        else:
            st.info("No vacancies available")

    # MY APPLICATIONS
    elif candidate_menu == "📋 My Applications":
        st.subheader("My Applications")
        interviews_df = get_interviews()
        if len(interviews_df) > 0:
            st.dataframe(interviews_df, use_container_width=True)
        else:
            st.info("No applications yet")

    # COMPANY INFO
    elif candidate_menu == "🏢 View Company Info":
        st.subheader("Company Information")
        companies_df = get_companies()
        if len(companies_df) > 0:
            if "Company_Name" in companies_df.columns and "Location" in companies_df.columns:
                limited_companies = companies_df[["Company_Name", "Industry", "Location"]]
                st.dataframe(limited_companies, use_container_width=True)
            else:
                st.dataframe(companies_df, use_container_width=True)
        else:
            st.info("No companies found")


# ====================================================
# MAIN APP ROUTER
# ====================================================
def main():
    # Verify and add missing columns on app startup
    verify_sheet_columns()
    
    if st.session_state["user"] is None:
        login_page()
        return

    st.sidebar.title(f"👤 {st.session_state['user'].upper()}")
    st.sidebar.write(f"**Role:** {st.session_state['role'].upper()}")
    if st.sidebar.button("Logout"):
        st.session_state["user"] = None
        st.session_state["role"] = None
        st.rerun()

    st.sidebar.markdown("---")
    role = st.session_state["role"]

    if role == "admin":
        admin_tab()
    elif role == "company":
        company_tab()
    elif role == "candidate":
        candidate_tab()
    else:
        st.error("Unknown role")


if __name__ == "__main__":
    main()
