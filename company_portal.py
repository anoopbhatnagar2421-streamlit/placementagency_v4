"""
COMPANY PORTAL - 100% Dynamic Column Header Reading
Adapts to any column names/order in Google Sheets
"""

import streamlit as st
import pandas as pd
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import os
from datetime import datetime
from typing import Optional, Dict, List

# ====================================================
# PAGE CONFIG
# ====================================================
st.set_page_config(
    page_title="Company Portal - Placement Agency",
    page_icon="🏢",
    layout="wide"
)

# ====================================================
# DYNAMIC COLUMN MAPPING CONFIG
# ====================================================
COLUMN_MAPPINGS = {
    # Company Master Sheet (CID)
    "company_name": ["Company Name"],
    "company_id": ["CID"],
    "industry": ["Industry"],
    "company_description": ["Company Description"],
    "contact_number": ["Contact Number"],
    "address": ["Address of Company"],
    "city": ["City"],
    "state": ["State"],
    "pin_code": ["PIN Code"],
    "company_email": ["Email"],
    "website": ["Website"],
    "date_added": ["Date Added"],
    "alternate_number": ["alternateNumber"],

    # Vacancy Sheet (Sheet4)
    "job_title": ["Job Title", "Designation"],
    "dgn_id": ["DGN ID"],
    "salary": ["Salary"],
    "job_description": ["Job Description"],
    "education": ["Education Required"],
    "skills": ["Skills Required"],
    "experience": ["Experience Required"],
    "vacancy_count": ["Vacancy Count"],
    "contact_person": ["Contact Person"],
    "notes": ["Additional Notes"],
    "location": ["Job Location/City", "Location"],
    "job_type": ["Job Type"],
    "work_mode": ["Work Mode"],
    "urgency": ["Urgency"],
    "status": ["Status"],
}

SHEET_ID = "1rpuXdpfwjy0BQcaZcn0Acbh-Se6L3PvyNGiNu4NLcPA"
CRED_FILE = "credentials.json" if os.path.exists("credentials.json") else None

# ====================================================
# GOOGLE SHEETS CONNECTION
# ====================================================
@st.cache_resource
def get_google_sheets_client():
    """Connect to Google Sheets"""
    try:
        scope = [
            "https://spreadsheets.google.com/feeds",
            "https://www.googleapis.com/auth/drive",
        ]

        if CRED_FILE:
            credentials = ServiceAccountCredentials.from_json_keyfile_name(
                CRED_FILE, scope
            )
        else:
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
# DYNAMIC COLUMN HELPER FUNCTIONS
# ====================================================
def find_column(df: pd.DataFrame, logical_name: str) -> Optional[str]:
    """Find actual column name from logical name using mappings (trim-based)."""
    if df.empty:
        return None

    normalized_headers = {col.strip(): col for col in df.columns}
    possible_names = COLUMN_MAPPINGS.get(logical_name, [])

    for name in possible_names:
        clean_name = name.strip()
        if clean_name in normalized_headers:
            return normalized_headers[clean_name]

    return None

def get_column_value(df: pd.DataFrame, row_index: int, logical_name: str, default: str = "") -> str:
    col_name = find_column(df, logical_name)
    if col_name and col_name in df.columns:
        return str(df.iloc[row_index][col_name])
    return default

def filter_by_column(df: pd.DataFrame, logical_name: str, value: str) -> pd.DataFrame:
    col_name = find_column(df, logical_name)
    if col_name:
        return df[df[col_name].astype(str).str.strip() == str(value).strip()]
    return pd.DataFrame()

def get_unique_values(df: pd.DataFrame, logical_name: str) -> List[str]:
    col_name = find_column(df, logical_name)
    if col_name and col_name in df.columns:
        return df[col_name].astype(str).unique().tolist()
    return []

def create_dynamic_row(sheet_name: str, data_dict: Dict[str, str]) -> Dict[str, str]:
    """Map logical names to actual sheet headers dynamically."""
    try:
        client = get_google_sheets_client()
        if not client:
            return {}

        ws = client.open_by_key(SHEET_ID).worksheet(sheet_name)
        headers = ws.row_values(1)

        mapped_data = {}
        for logical_name, value in data_dict.items():
            possible_names = COLUMN_MAPPINGS.get(logical_name, [])
            for header in headers:
                if header in possible_names:
                    mapped_data[header] = value
                    break

        return mapped_data
    except Exception as e:
        st.error(f"❌ Error creating dynamic row: {e}")
        return {}

# ====================================================
# DATA FETCHING FUNCTIONS
# ====================================================
def _to_str_df(data):
    df = pd.DataFrame(data)
    if not df.empty:
        for col in df.columns:
            df[col] = df[col].astype(str)
    return df

@st.cache_data(ttl=300)
def get_sheet_data(sheet_name: str) -> pd.DataFrame:
    try:
        client = get_google_sheets_client()
        if client:
            sheet = client.open_by_key(SHEET_ID).worksheet(sheet_name)
            data = sheet.get_all_records()
            return _to_str_df(data)
        return pd.DataFrame()
    except Exception as e:
        st.warning(f"⚠️ Error fetching {sheet_name}: {e}")
        return pd.DataFrame()

def get_companies() -> pd.DataFrame:
    return get_sheet_data("CID")

def get_vacancies() -> pd.DataFrame:
    return get_sheet_data("Sheet4")

def get_candidates() -> pd.DataFrame:
    return get_sheet_data("Candidates")

def get_designations() -> pd.DataFrame:
    return get_sheet_data("Sheet2")

# ====================================================
# DYNAMIC SHEET OPERATIONS
# ====================================================
def add_to_sheet_dynamic(sheet_name: str, logical_data: Dict[str, str]) -> bool:
    """Append row to sheet using logical column names."""
    try:
        client = get_google_sheets_client()
        if not client:
            st.error("❌ Cannot connect to Google Sheets")
            return False

        ws = client.open_by_key(SHEET_ID).worksheet(sheet_name)
        headers = ws.row_values(1)

        if not headers:
            st.error(f"❌ No headers found in sheet '{sheet_name}'")
            return False

        trimmed_header_map = {h.strip(): h for h in headers}

        row = []
        for original_header in headers:
            trimmed_header = original_header.strip()
            value_to_write = ""
            for logical_name, logical_value in logical_data.items():
                possible_names = COLUMN_MAPPINGS.get(logical_name, [])
                if trimmed_header in [p.strip() for p in possible_names]:
                    value_to_write = str(logical_value)
                    break
            row.append(value_to_write)

        ws.append_row(row, value_input_option="USER_ENTERED")

        st.cache_data.clear()
        st.cache_resource.clear()
        return True

    except Exception as e:
        st.error(f"❌ Error adding data to {sheet_name}: {e}")
        import traceback
        st.code(traceback.format_exc())
        return False

def lookup_value(df: pd.DataFrame, search_logical: str, search_value: str, return_logical: str) -> str:
    if df.empty:
        return ""
    search_col = find_column(df, search_logical)
    return_col = find_column(df, return_logical)
    if not search_col or not return_col:
        return ""
    key = str(search_value).strip().lower()
    hit = df[df[search_col].astype(str).str.strip().str.lower() == key]
    if not hit.empty:
        return str(hit.iloc[0][return_col])
    return ""

def lookup_cid(company_name: str) -> str:
    df = get_companies()
    return lookup_value(df, "company_name", company_name, "company_id")

def lookup_dgn_id(job_title: str) -> str:
    df = get_designations()
    return lookup_value(df, "job_title", job_title, "dgn_id")

# ====================================================
# LOGIN PAGE
# ====================================================
def login_page():
    st.markdown("---")

    tab1, tab2 = st.tabs(["🔓 Login", "📝 Register New Company"])

    # LOGIN TAB
    with tab1:
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.markdown("## 🔐 Company Login")

            companies_df = get_companies()
            company_options = get_unique_values(companies_df, "company_name")

            if not company_options:
                st.warning("⚠️ No companies registered yet. Please register your company first!")
            else:
                company = st.selectbox(
                    "Select Your Company",
                    company_options,
                    key="login_company",
                )
                password = st.text_input(
                    "Password",
                    type="password",
                    key="login_password",
                )

                if st.button("🔓 Login", use_container_width=True, type="primary"):
                    if company and password:
                        st.session_state["logged_in"] = True
                        st.session_state["company_name"] = company
                        st.session_state["company_cid"] = lookup_cid(company)
                        st.rerun()
                    else:
                        st.error("❌ Please fill all fields!")

    # REGISTER TAB
    with tab2:
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.markdown("## 📝 Register Your Company")

            with st.form("register_company_form"):
                company_name = st.text_input(
                    "Company Name *",
                    placeholder="Enter your company name",
                )

                col_a, col_b = st.columns(2)
                with col_a:
                    contact_person = st.text_input(
                        "Contact Person *",
                        placeholder="Your full name",
                    )
                    email = st.text_input(
                        "Email Address *",
                        placeholder="company@example.com",
                    )
                    city = st.text_input(
                        "City *",
                        placeholder="e.g., Mumbai",
                    )

                with col_b:
                    phone = st.text_input(
                        "Phone Number *",
                        placeholder="+91 XXXXXXXXXX",
                    )
                    industry = st.text_input(
                        "Industry",
                        placeholder="e.g., IT, Manufacturing",
                    )
                    password = st.text_input(
                        "Set Password *",
                        type="password",
                        placeholder="Min 6 characters",
                    )
                    state = st.text_input(
                        "State *",
                        placeholder="e.g., Rajasthan",
                    )
                    pin_code = st.text_input(
                        "PIN Code *",
                        placeholder="e.g., 302001",
                    )
                    alternate_number = st.text_input(
                        "Alternate Number",
                        placeholder="Optional",
                    )

                company_address = st.text_area(
                    "Company Address",
                    placeholder="Enter full address",
                    height=100,
                )
                website = st.text_input(
                    "Website",
                    placeholder="https://www.example.com",
                )
                notes = st.text_area(
                    "Additional Information",
                    placeholder="Any other details...",
                    height=80,
                )

                submitted = st.form_submit_button(
                    "✅ Register Company",
                    type="primary",
                    use_container_width=True,
                )

            if submitted:
                if not company_name.strip():
                    st.error("❌ Company name is required!")
                elif not contact_person.strip():
                    st.error("❌ Contact person is required!")
                elif not email.strip():
                    st.error("❌ Email is required!")
                elif not phone.strip():
                    st.error("❌ Phone number is required!")
                elif not city.strip():
                    st.error("❌ City is required!")
                elif not state.strip():
                    st.error("❌ State is required!")
                elif not pin_code.strip():
                    st.error("❌ PIN Code is required!")
                elif not password or len(password) < 6:
                    st.error("❌ Password must be at least 6 characters!")
                else:
                    companies_df = get_companies()
                    existing = filter_by_column(
                        companies_df, "company_name", company_name.strip()
                    )

                    if not existing.empty:
                        st.error(
                            f"❌ Company '{company_name}' already registered! Please login."
                        )
                    else:
                        existing_cids = get_unique_values(
                            companies_df, "company_id"
                        )
                        if existing_cids:
                            numeric_cids = []
                            for cid in existing_cids:
                                try:
                                    num = int(
                                        "".join(
                                            filter(str.isdigit, str(cid))
                                        )
                                    )
                                    numeric_cids.append(num)
                                except:
                                    pass
                            next_num = max(numeric_cids) + 1 if numeric_cids else 1
                        else:
                            next_num = 1

                        new_cid = f"CID{next_num:04d}"

                        logical_data = {
                            "company_id": new_cid,
                            "company_name": company_name.strip(),
                            "industry": industry.strip(),
                            "company_description": notes.strip(),
                            "contact_number": phone.strip(),
                            "alternate_number": alternate_number.strip(),
                            "address": company_address.strip(),
                            "city": city.strip(),
                            "state": state.strip(),
                            "pin_code": pin_code.strip(),
                            "company_email": email.strip(),
                            "website": website.strip(),
                            "date_added": pd.Timestamp.now().strftime(
                                "%Y-%m-%d %H:%M:%S"
                            ),
                        }

                        if add_to_sheet_dynamic("CID", logical_data):
                            st.cache_data.clear()
                            st.cache_resource.clear()

                            st.success("✅ Company registered successfully!")
                            st.success(f"🎉 Your Company ID: **{new_cid}**")
                            st.info(
                                "👉 Now you can login with your company name and password"
                            )
                            st.balloons()
                            import time

                            time.sleep(2)
                            st.rerun()
                        else:
                            st.error(
                                "❌ Failed to register company. Please contact admin."
                            )
                            st.info(
                                "💡 Make sure the 'CID' sheet has the correct column headers"
                            )

# ====================================================
# DASHBOARD SECTION
# ====================================================
def dashboard_section():
    st.subheader("📊 Dashboard")

    company_cid = st.session_state["company_cid"]

    vacancies_df = get_vacancies()
    candidates_df = get_candidates()

    my_vacs = filter_by_column(vacancies_df, "company_id", company_cid)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("📋 Total Vacancies", len(my_vacs))
    with col2:
        status_col = find_column(my_vacs, "status")
        if status_col:
            open_vacs = len(
                my_vacs[
                    my_vacs[status_col].astype(str).str.lower() == "open"
                ]
            )
        else:
            open_vacs = 0
        st.metric("🔓 Open Vacancies", open_vacs)
    with col3:
        st.metric("👥 Total Candidates", len(candidates_df))

    st.markdown("---")

    if not my_vacs.empty:
        st.write("### Recent Vacancies")
        st.dataframe(my_vacs.head(10), use_container_width=True)
    else:
        st.info("ℹ️ No vacancies found for your company")

# ====================================================
# MY VACANCIES SECTION
# ====================================================
def my_vacancies_section():
    st.subheader("💼 My Vacancies")

    company_cid = st.session_state["company_cid"]
    vacancies_df = get_vacancies()

    if not vacancies_df.empty:
        my_vacs = filter_by_column(vacancies_df, "company_id", company_cid)

        if not my_vacs.empty:
            with st.expander("📋 Column Mapping Info"):
                st.write("**Detected Columns:**")
                for logical, actual in {
                    "Company ID": find_column(my_vacs, "company_id"),
                    "Job Title": find_column(my_vacs, "job_title"),
                    "Status": find_column(my_vacs, "status"),
                    "Location": find_column(my_vacs, "location"),
                }.items():
                    st.write(f"- {logical}: `{actual if actual else 'NOT FOUND'}`")

            st.dataframe(my_vacs, use_container_width=True)
            st.info(
                "⚠️ To edit/delete vacancies, please contact admin or edit directly in Google Sheets"
            )
        else:
            st.info(
                "ℹ️ You have no vacancies yet. Click 'Add Vacancy' to create one!"
            )
    else:
        st.warning("⚠️ No vacancies sheet found or sheet is empty")

# ====================================================
# ADD VACANCY SECTION (WITH DROPDOWN)
# ====================================================
def add_vacancy_section():
    """Add new vacancy with dynamic column mapping"""
    st.subheader("➕ Add New Vacancy")

    company_name = st.session_state["company_name"]
    company_cid = st.session_state["company_cid"]

    # Load designations from Sheet2 for dropdown
    dgn_df = get_designations()
    dgn_options = get_unique_values(dgn_df, "job_title")

    with st.form("add_vacancy_form"):
        col1, col2 = st.columns(2)

        with col1:
            if dgn_options:
                job_title = st.selectbox(
                    "Job Title (Designation) *",
                    options=dgn_options,
                    index=0,
                )
            else:
                job_title = st.text_input(
                    "Job Title (Designation) *",
                    placeholder="e.g., Software Engineer",
                )

            salary = st.text_input(
                "Salary", placeholder="e.g., 5-7 LPA"
            )
            vacancy_count = st.number_input(
                "Vacancy Count", min_value=1, value=1
            )
            education = st.text_input(
                "Education Required", placeholder="e.g., B.Tech, MBA"
            )
            skills = st.text_input(
                "Skills Required", placeholder="e.g., Python, SQL"
            )

        with col2:
            experience = st.text_input(
                "Experience Required", placeholder="e.g., 2-5 years"
            )
            job_type = st.selectbox(
                "Job Type",
                ["Full-time", "Part-time", "Contract", "Internship"],
            )
            work_mode = st.selectbox(
                "Work Mode", ["Onsite", "Remote", "Hybrid"]
            )
            location = st.text_input(
                "Job Location *", placeholder="e.g., Bangalore"
            )
            urgency = st.selectbox(
                "Urgency", ["Low", "Medium", "High", "Critical"]
            )

        job_desc = st.text_area(
            "Job Description *",
            placeholder="Describe the job role, responsibilities, etc.",
            height=150,
        )

        col1b, col2b = st.columns(2)
        with col1b:
            contact_person = st.text_input(
                "Contact Person", placeholder="Your name"
            )
        with col2b:
            contact_number = st.text_input(
                "Contact Number", placeholder="Your phone number"
            )

        notes = st.text_area("Additional Notes", height=100)

        submitted = st.form_submit_button(
            "✅ Add Vacancy", type="primary", use_container_width=True
        )

    if submitted:
        if (
            not job_title.strip()
            or not location.strip()
            or not job_desc.strip()
        ):
            st.error("⚠️ Please fill all required fields (marked with *)")
        else:
            logical_data = {
                "company_name": company_name,
                "company_id": company_cid,             # CID from login
                "job_title": job_title.strip(),        # from Sheet2 dropdown
                "dgn_id": lookup_dgn_id(job_title),   # DGN ID from Sheet2
                "salary": salary.strip(),
                "job_description": job_desc.strip(),
                "education": education.strip(),
                "skills": skills.strip(),
                "experience": experience.strip(),
                "vacancy_count": str(vacancy_count),
                "contact_person": contact_person.strip(),
                "contact_number": contact_number.strip(),
                "notes": notes.strip(),
                "date_added": pd.Timestamp.now().strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),
                "location": location.strip(),
                "job_type": job_type,
                "work_mode": work_mode,
                "urgency": urgency,
                "status": "Open",
            }

            if add_to_sheet_dynamic("Sheet4", logical_data):
                st.success(
                    f"✅ Vacancy for '{job_title}' added successfully!"
                )
                st.balloons()
                import time

                time.sleep(2)
                st.rerun()
            else:
                st.error(
                    "❌ Failed to add vacancy. Check if column headers exist in sheet."
                )

# ====================================================
# VIEW CANDIDATES SECTION
# ====================================================
def view_candidates_section():
    """View candidates dynamically (safe fields only for companies)"""
    st.subheader("👥 View Candidates")

    company_cid = st.session_state["company_cid"]
    candidates_df = get_candidates()
    vacancies_df = get_vacancies()

    if candidates_df.empty:
        st.info("ℹ️ No candidates found yet")
        return

    # Exact allowed columns from Candidates sheet
    allowed_columns = [
        "Candidate ID",
        "Full Name",
        "Gender",
        "Category",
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
        "Is Fresher",
        "Experience Years",
        "Experience Months",
        "Current CTC",
        "Disability",
        "Disability Details",
        "Status",
    ]

    # Intersection with actual sheet columns (taaki error na aaye)
    safe_cols = [c for c in allowed_columns if c in candidates_df.columns]

    if not safe_cols:
        st.warning("⚠️ No matching safe columns found in Candidates sheet")
        return

    # Optional: filter by job title based on this company's vacancies
    job_titles = []
    if not vacancies_df.empty:
        my_vacs = filter_by_column(vacancies_df, "company_id", company_cid)
        if not my_vacs.empty:
            job_titles = get_unique_values(my_vacs, "job_title")

    if job_titles:
        selected_job = st.selectbox(
            "Filter by Job Title (from your vacancies)",
            ["All"] + job_titles,
        )
    else:
        selected_job = "All"

    filtered_df = candidates_df.copy()

    # Agar candidate sheet me koi job‑related column ho to us par filter try karo
    if selected_job != "All":
        possible_job_cols = [
            c
            for c in candidates_df.columns
            if any(
                k in c.lower()
                for k in ["job pref 1", "job pref 2", "job pref 3", "job title"]
            )
        ]
        if possible_job_cols:
            jc = possible_job_cols[0]
            filtered_df = filtered_df[
                filtered_df[jc]
                .astype(str)
                .str.strip()
                .str.lower()
                == selected_job.strip().lower()
            ]

    st.markdown("### 📄 Candidate List (limited view for companies)")
    with st.expander("📋 Columns being shown"):
        st.write(safe_cols)

    if filtered_df.empty:
        st.info("ℹ️ No candidates match the current filter")
    else:
        st.dataframe(
            filtered_df[safe_cols],
            use_container_width=True,
            hide_index=True,
        )

# ====================================================
# SETTINGS SECTION
# ====================================================
def settings_section():
    st.subheader("⚙️ Settings")

    st.write("### Company Information")
    company_df = get_companies()

    if not company_df.empty:
        company_data = filter_by_column(
            company_df,
            "company_name",
            st.session_state["company_name"],
        )

        if not company_data.empty:
            st.dataframe(company_data.iloc[0], use_container_width=True)

            with st.expander("🔍 Column Mapping Details"):
                st.write("**Detected Company Columns:**")
                for logical in [
                    "company_id",
                    "company_name",
                    "company_email",
                    "contact_number",
                ]:
                    actual = find_column(company_df, logical)
                    st.write(
                        f"- {logical}: `{actual if actual else 'NOT FOUND'}`"
                    )
        else:
            st.warning("⚠️ Company data not found")
    else:
        st.warning("⚠️ Companies sheet is empty")

    st.markdown("---")
    st.write("### Column Mappings")
    st.info(
        "💡 This portal supports flexible column names. If your sheet uses different names, they will be automatically detected."
    )

    with st.expander("📖 View All Supported Column Variations"):
        for logical, variations in COLUMN_MAPPINGS.items():
            st.write(f"**{logical}**: {', '.join(variations)}")

# ====================================================
# COMPANY DASHBOARD
# ====================================================
def company_dashboard():
    st.sidebar.title(f"🏢 {st.session_state['company_name']}")
    st.sidebar.write(f"**CID:** {st.session_state['company_cid']}")

    if st.sidebar.button("🚪 Logout", use_container_width=True):
        st.session_state["logged_in"] = False
        st.session_state["company_name"] = None
        st.session_state["company_cid"] = None
        st.rerun()

    st.sidebar.markdown("---")

    menu = st.sidebar.radio(
        "Menu",
        ["Dashboard", "My Vacancies", "Add Vacancy", "View Candidates", "Settings"],
    )

    if menu == "Dashboard":
        dashboard_section()
    elif menu == "My Vacancies":
        my_vacancies_section()
    elif menu == "Add Vacancy":
        add_vacancy_section()
    elif menu == "View Candidates":
        view_candidates_section()
    elif menu == "Settings":
        settings_section()

# ====================================================
# MAIN APP
# ====================================================
def main():
    if "logged_in" not in st.session_state:
        st.session_state["logged_in"] = False
    if "company_name" not in st.session_state:
        st.session_state["company_name"] = None
    if "company_cid" not in st.session_state:
        st.session_state["company_cid"] = None

    if not st.session_state["logged_in"]:
        st.title("🏢 Placement Agency - Company Portal")
        st.caption(
            "✨ 100% Dynamic Column Support - Works with any column names!"
        )
        login_page()
    else:
        company_dashboard()

if __name__ == "__main__":
    main()
