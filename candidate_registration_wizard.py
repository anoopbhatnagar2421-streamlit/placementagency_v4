import streamlit as st
import pandas as pd
from datetime import datetime, date
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import os

# ====================================================
# PAGE CONFIG
# ====================================================
st.set_page_config(
    page_title="Candidate Registration",
    page_icon="🧑‍💼",
    layout="wide"
)

# Simple mobile-friendly styling + sticky header/footer
st.markdown("""
<style>
    .main {
        padding-top: 0rem;
        padding-bottom: 0rem;
    }
    .sticky-header {
        position: sticky;
        top: 0;
        z-index: 999;
        background-color: white;
        padding-top: 0.75rem;
        padding-bottom: 0.5rem;
        border-bottom: 1px solid #e5e7eb;
    }
    .sticky-footer {
        position: sticky;
        bottom: 0;
        z-index: 999;
        background-color: white;
        padding-top: 0.75rem;
        padding-bottom: 0.75rem;
        border-top: 1px solid #e5e7eb;
    }
    .step-pill-complete {
        background: #10b981;
        color: white;
        padding: 6px 10px;
        border-radius: 999px;
        font-size: 0.8rem;
        text-align: center;
        font-weight: 600;
    }
    .step-pill-active {
        background: #6366f1;
        color: white;
        padding: 6px 10px;
        border-radius: 999px;
        font-size: 0.8rem;
        text-align: center;
        font-weight: 600;
    }
    .step-pill-pending {
        background: #e5e7eb;
        color: #6b7280;
        padding: 6px 10px;
        border-radius: 999px;
        font-size: 0.8rem;
        text-align: center;
        font-weight: 500;
    }
</style>
""", unsafe_allow_html=True)

# ====================================================
# GOOGLE SHEETS CONNECTION
# ====================================================
SHEET_ID = "1rpuXdpfwjy0BQcaZcn0Acbh-Se6L3PvyNGiNu4NLcPA"

# Local vs Cloud credentials handling
if os.path.exists("credentials.json"):
    CRED_FILE = "credentials.json"
else:
    CRED_FILE = None  # Will use st.secrets if available

@st.cache_resource
def get_google_sheets_client():
    """Connect to Google Sheets"""
    try:
        scope = ['https://spreadsheets.google.com/feeds',
                 'https://www.googleapis.com/auth/drive']

        if CRED_FILE:
            credentials = ServiceAccountCredentials.from_json_keyfile_name(CRED_FILE, scope)
        else:
            # Expecting credentials in st.secrets["gcp_service_account"]
            creds_dict = st.secrets["gcp_service_account"]
            credentials = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scope)

        client = gspread.authorize(credentials)
        return client
    except Exception as e:
        st.error(f"❌ Google Sheets connection error: {e}")
        return None

@st.cache_data(ttl=300)
def get_job_titles():
    """Fetch job titles from Sheet2 (Designation master)"""
    try:
        client = get_google_sheets_client()
        if client:
            sheet = client.open_by_key(SHEET_ID).worksheet("Sheet2")
            data = sheet.get_all_records()
            df = pd.DataFrame(data)
            if 'Designation' in df.columns:
                return sorted(df['Designation'].dropna().unique().tolist())
        return []
    except Exception as e:
        st.warning(f"⚠️ Error fetching job titles: {e}")
        return []

def generate_candidate_id():
    """Generate next Candidate ID in format CIDyyyymmdd#### (e.g., CID202511160001)"""
    try:
        client = get_google_sheets_client()
        today_prefix = f"CID{datetime.now().strftime('%Y%m%d')}"
        
        if client:
            sheet = client.open_by_key(SHEET_ID).worksheet("Candidates")
            data = sheet.get_all_records()
            df = pd.DataFrame(data)
            
            if len(df) == 0 or 'Candidate ID' not in df.columns:
                return f"{today_prefix}0001"
            
            # Get all IDs with today's date prefix
            existing_ids = df['Candidate ID'].tolist()
            today_numbers = []
            
            for cid in existing_ids:
                cid_str = str(cid).strip()
                if cid_str.startswith(today_prefix):
                    try:
                        # Extract last 4 digits
                        num = int(cid_str[-4:])
                        today_numbers.append(num)
                    except:
                        pass
            
            # Get next number for today
            if today_numbers:
                next_num = max(today_numbers) + 1
            else:
                next_num = 1
            
            return f"{today_prefix}{next_num:04d}"
    except Exception as e:
        st.warning(f"⚠️ ID generation error: {e}")
        return f"CID{datetime.now().strftime('%Y%m%d')}0001"

def save_candidate_data(data):
    """Save candidate data to Google Sheets"""
    try:
        client = get_google_sheets_client()
        if client:
            sheet = client.open_by_key(SHEET_ID).worksheet("Candidates")
            headers = sheet.row_values(1)
            
            # Create row with values in correct column order
            row = []
            for header in headers:
                clean_header = header.strip()
                value = data.get(clean_header, '')
                row.append(value)
            
            sheet.append_row(row)
            st.cache_data.clear()
            return True, "Success"
        else:
            return False, "Cannot connect to Google Sheets"
    except Exception as e:
        return False, str(e)

# ====================================================
# SESSION STATE INITIALIZATION
# ====================================================
def init_wizard_state():
    if 'current_step' not in st.session_state:
        st.session_state.current_step = 1

    if 'form_data' not in st.session_state:
        st.session_state.form_data = {}

    if 'candidate_id' not in st.session_state:
        st.session_state.candidate_id = generate_candidate_id()

# ====================================================
# NAVIGATION FUNCTIONS
# ====================================================
def next_step():
    if validate_current_step():
        st.session_state.current_step += 1
        st.experimental_rerun()

def prev_step():
    st.session_state.current_step -= 1
    st.experimental_rerun()

def go_to_step(step):
    st.session_state.current_step = step
    st.experimental_rerun()

# ====================================================
# VALIDATION LOGIC
# ====================================================
def validate_current_step():
    """Validate current step fields"""
    step = st.session_state.current_step
    d = st.session_state.form_data
    
    # ----- STEP 1 -----
    if step == 1:
        required = ['full_name', 'father_name', 'dob', 'gender']
        for field in required:
            if not d.get(field):
                st.error("⚠️ Please fill all required fields")
                return False
        
        # Age validation
        dob = d.get('dob')
        if dob:
            today = date.today()
            age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
            if age < 14:
                st.error(f"❌ Minimum age requirement is 14 years. Current age: {age}")
                return False
            if age > 70:
                st.error("⚠️ Age seems very high. Please verify date of birth")
                return False
    
    # ----- STEP 2 -----
    elif step == 2:
        required = ['mobile', 'email', 'current_address1', 'current_city', 
                   'current_district', 'current_state', 'current_pin']
        for field in required:
            if not d.get(field):
                st.error("⚠️ Please fill all required fields")
                return False
        
        email = d.get('email', '')
        if '@' not in email or '.' not in email:
            st.error("❌ Please enter a valid email address")
            return False
    
    # ----- STEP 3 -----
    elif step == 3:
        required = ['job_pref1', 'job_pref2', 'job_pref3', 'expected_salary', 
                   'notice_period', 'relocate']
        for field in required:
            if not d.get(field):
                st.error("⚠️ Please fill all required fields")
                return False
        
        prefs = [d.get('job_pref1'), d.get('job_pref2'), d.get('job_pref3')]
        if len(set(prefs)) != 3:
            st.error("❌ Please select three different job preferences")
            return False
    
    # ----- STEP 4 -----
    elif step == 4:
        required = ['board_10th', 'year_10th', 'percentage_10th',
                   'board_12th', 'stream_12th', 'year_12th', 'percentage_12th',
                   'grad_degree', 'grad_university', 'grad_specialization', 
                   'grad_year', 'grad_percentage']
        for field in required:
            if not d.get(field):
                st.error("⚠️ Please fill all required fields")
                return False
        
        year_10th = d.get('year_10th', 0)
        year_12th = d.get('year_12th', 0)
        grad_year = d.get('grad_year', 0)
        
        if year_12th < year_10th + 2:
            st.error(f"❌ 12th year must be at least 2 years after 10th\n10th: {year_10th} → 12th minimum: {year_10th + 2}")
            return False
        
        if grad_year < year_12th + 3:
            st.error(f"❌ Graduation must be at least 3 years after 12th\n12th: {year_12th} → Graduation minimum: {year_12th + 3}")
            return False
    
    # ----- STEP 5 -----
    elif step == 5:
        required = ['computer_skills', 'hindi_level', 'english_level']
        for field in required:
            if not d.get(field):
                st.error("⚠️ Please fill all required fields")
                return False
    
    # ----- STEP 6 -----
    elif step == 6:
        required = ['disability', 'own_vehicle', 'driving_license']
        for field in required:
            if not d.get(field):
                st.error("⚠️ Please fill all required fields")
                return False
    
    # ----- STEP 7 -----
    elif step == 7:
        if not d.get('declaration'):
            st.error("⚠️ Please accept the declaration")
            return False
    
    return True

# ====================================================
# STEP RENDERERS (same fields as earlier, but mobile-friendly layout)
# ====================================================
def render_step1():
    d = st.session_state.form_data
    st.subheader("👤 Personal Information")
    st.info("Please provide your basic personal details")
    
    # Single column for mobile friendliness
    d['full_name'] = st.text_input(
        "Full Name *", 
        value=d.get('full_name', '')
    )
    d['father_name'] = st.text_input(
        "Father's/Guardian's Name *",
        value=d.get('father_name', '')
    )
    d['dob'] = st.date_input(
        "Date of Birth *",
        value=d.get('dob', datetime(2000, 1, 1)),
        min_value=datetime(1950, 1, 1),
        max_value=datetime.now(),
    )
    
    col1, col2 = st.columns(2)
    with col1:
        d['gender'] = st.selectbox(
            "Gender *",
            ["", "Male", "Female", "Other"],
            index=["", "Male", "Female", "Other"].index(
                d.get('gender', '')
            ) if d.get('gender', '') in ["", "Male", "Female", "Other"] else 0,
        )
    with col2:
        d['marital_status'] = st.selectbox(
            "Marital Status",
            ["", "Single", "Married", "Divorced", "Widowed"],
            index=["", "Single", "Married", "Divorced", "Widowed"].index(
                d.get('marital_status', '')
            ) if d.get('marital_status', '') in ["", "Single", "Married", "Divorced", "Widowed"] else 0,
        )
    
    col1, col2 = st.columns(2)
    with col1:
        d['category'] = st.selectbox(
            "Category",
            ["", "General", "OBC", "SC", "ST", "Other"],
            index=["", "General", "OBC", "SC", "ST", "Other"].index(
                d.get('category', '')
            ) if d.get('category', '') in ["", "General", "OBC", "SC", "ST", "Other"] else 0,
        )
    with col2:
        d['aadhaar'] = st.text_input(
            "Aadhaar Number",
            value=d.get('aadhaar', ''),
            max_chars=12,
            help="12 digits only",
        )
    
    d['pan'] = st.text_input(
        "PAN Number",
        value=d.get('pan', ''),
        max_chars=10,
        help="e.g., ABCDE1234F",
    ).upper()

def render_step2():
    d = st.session_state.form_data
    st.subheader("📍 Contact & Address Details")
    
    st.markdown("#### Contact Information")
    col1, col2 = st.columns(2)
    
    with col1:
        d['mobile'] = st.text_input(
            "Mobile Number *",
            value=d.get('mobile', ''),
            max_chars=10,
        )
        d['alternate_mobile'] = st.text_input(
            "Alternate Mobile",
            value=d.get('alternate_mobile', ''),
            max_chars=10,
        )
    with col2:
        d['email'] = st.text_input(
            "Email Address *",
            value=d.get('email', ''),
        )
        d['whatsapp'] = st.text_input(
            "WhatsApp Number",
            value=d.get('whatsapp', ''),
            max_chars=10,
        )
    
    st.markdown("#### Current Address")
    d['current_address1'] = st.text_input(
        "Address Line 1 *",
        value=d.get('current_address1', ''),
    )
    d['current_address2'] = st.text_input(
        "Address Line 2",
        value=d.get('current_address2', ''),
    )
    
    col1, col2 = st.columns(2)
    with col1:
        d['current_city'] = st.text_input(
            "City *",
            value=d.get('current_city', ''),
        )
        d['current_state'] = st.text_input(
            "State *",
            value=d.get('current_state', ''),
        )
    with col2:
        d['current_district'] = st.text_input(
            "District *",
            value=d.get('current_district', ''),
        )
        d['current_pin'] = st.text_input(
            "PIN Code *",
            value=d.get('current_pin', ''),
            max_chars=6,
        )
    
    same_address = st.checkbox(
        "Permanent address is same as current address",
        value=d.get('same_address', False),
    )
    d['same_address'] = same_address

def render_step3():
    d = st.session_state.form_data
    st.subheader("💼 Job Preferences")
    st.info("Select your top 3 job preferences in order of priority")
    
    job_titles = get_job_titles()
    if not job_titles:
        st.warning("⚠️ Could not load job titles from database")
        job_titles = ["Software Developer", "Data Analyst", "Sales Executive", "HR Manager", "Marketing Specialist"]
    
    d['job_pref1'] = st.selectbox(
        "Job Preference 1 (First Choice) *",
        [""] + job_titles,
        index=([""] + job_titles).index(d.get('job_pref1', '')) 
              if d.get('job_pref1', '') in ([""] + job_titles) else 0,
    )
    
    d['job_pref2'] = st.selectbox(
        "Job Preference 2 (Second Choice) *",
        [""] + job_titles,
        index=([""] + job_titles).index(d.get('job_pref2', '')) 
              if d.get('job_pref2', '') in ([""] + job_titles) else 0,
    )
    
    d['job_pref3'] = st.selectbox(
        "Job Preference 3 (Third Choice) *",
        [""] + job_titles,
        index=([""] + job_titles).index(d.get('job_pref3', '')) 
              if d.get('job_pref3', '') in ([""] + job_titles) else 0,
    )
    
    d['expected_salary'] = st.number_input(
        "Expected Salary (per month) *",
        min_value=0,
        value=int(d.get('expected_salary', 0)),
        step=1000,
    )
    
    col1, col2 = st.columns(2)
    with col1:
        d['preferred_location'] = st.text_input(
            "Preferred Location",
            value=d.get('preferred_location', ''),
            placeholder="e.g., Delhi, Mumbai, Bangalore",
        )
    with col2:
        d['notice_period'] = st.selectbox(
            "Notice Period *",
            ["", "Immediate", "15 Days", "1 Month", "2 Months", "3 Months"],
            index=["", "Immediate", "15 Days", "1 Month", "2 Months", "3 Months"].index(
                d.get('notice_period', '')
            ) if d.get('notice_period', '') in ["", "Immediate", "15 Days", "1 Month", "2 Months", "3 Months"] else 0,
        )
    
    d['relocate'] = st.selectbox(
        "Willing to Relocate? *",
        ["", "Yes", "No"],
        index=["", "Yes", "No"].index(d.get('relocate', '')) 
              if d.get('relocate', '') in ["", "Yes", "No"] else 0,
    )

def render_step4():
    d = st.session_state.form_data
    st.subheader("🎓 Educational Qualifications")
    
    st.markdown("#### 10th Standard")
    col1, col2, col3 = st.columns(3)
    with col1:
        d['board_10th'] = st.text_input(
            "Board Name *",
            value=d.get('board_10th', ''),
        )
    with col2:
        d['year_10th'] = st.number_input(
            "Year of Passing *",
            min_value=1980,
            max_value=2030,
            value=int(d.get('year_10th', 2020)),
        )
    with col3:
        d['percentage_10th'] = st.text_input(
            "Percentage/Grade *",
            value=d.get('percentage_10th', ''),
            placeholder="e.g., 85% or A+",
        )
    
    st.markdown("#### 12th Standard")
    col1, col2 = st.columns(2)
    with col1:
        d['board_12th'] = st.text_input(
            "Board Name *",
            value=d.get('board_12th', ''),
        )
        d['year_12th'] = st.number_input(
            "Year of Passing *",
            min_value=1980,
            max_value=2030,
            value=int(d.get('year_12th', 2022)),
        )
    with col2:
        d['stream_12th'] = st.selectbox(
            "Stream *",
            ["", "Science", "Commerce", "Arts"],
            index=["", "Science", "Commerce", "Arts"].index(
                d.get('stream_12th', '')
            ) if d.get('stream_12th', '') in ["", "Science", "Commerce", "Arts"] else 0,
        )
        d['percentage_12th'] = st.text_input(
            "Percentage/Grade *",
            value=d.get('percentage_12th', ''),
        )
    
    st.markdown("#### Graduation")
    col1, col2 = st.columns(2)
    with col1:
        d['grad_degree'] = st.text_input(
            "Degree Name *",
            value=d.get('grad_degree', ''),
            placeholder="e.g., B.A., B.Com, B.Sc, B.Tech",
        )
        d['grad_university'] = st.text_input(
            "University Name *",
            value=d.get('grad_university', ''),
        )
        d['grad_percentage'] = st.text_input(
            "Percentage/Grade *",
            value=d.get('grad_percentage', ''),
        )
    with col2:
        d['grad_specialization'] = st.text_input(
            "Specialization *",
            value=d.get('grad_specialization', ''),
            placeholder="e.g., Computer Science",
        )
        d['grad_year'] = st.number_input(
            "Year of Passing *",
            min_value=1980,
            max_value=2030,
            value=int(d.get('grad_year', 2025)),
        )

def render_step5():
    d = st.session_state.form_data
    st.subheader("🏆 Skills & Work Experience")
    
    st.markdown("#### Skills")
    d['computer_skills'] = st.text_input(
        "Computer Skills *",
        value=d.get('computer_skills', ''),
        placeholder="e.g., MS Office, Excel, PowerPoint",
    )
    
    col1, col2 = st.columns(2)
    with col1:
        d['technical_skills'] = st.text_input(
            "Technical Skills",
            value=d.get('technical_skills', ''),
            placeholder="e.g., Programming, Designing",
        )
        d['hindi_level'] = st.selectbox(
            "Hindi Proficiency *",
            ["", "Basic", "Intermediate", "Fluent", "Native"],
            index=["", "Basic", "Intermediate", "Fluent", "Native"].index(
                d.get('hindi_level', '')
            ) if d.get('hindi_level', '') in ["", "Basic", "Intermediate", "Fluent", "Native"] else 0,
        )
    with col2:
        d['other_skills'] = st.text_input(
            "Other Skills",
            value=d.get('other_skills', ''),
            placeholder="e.g., Communication, Leadership",
        )
        d['english_level'] = st.selectbox(
            "English Proficiency *",
            ["", "Basic", "Intermediate", "Fluent", "Native"],
            index=["", "Basic", "Intermediate", "Fluent", "Native"].index(
                d.get('english_level', '')
            ) if d.get('english_level', '') in ["", "Basic", "Intermediate", "Fluent", "Native"] else 0,
        )
    
    st.markdown("#### Work Experience")
    d['is_fresher'] = st.checkbox(
        "I am a Fresher (No work experience)",
        value=d.get('is_fresher', False),
    )
    
    if not d['is_fresher']:
        col1, col2, col3 = st.columns(3)
        with col1:
            d['exp_years'] = st.number_input(
                "Total Years of Experience",
                min_value=0,
                max_value=50,
                value=int(d.get('exp_years', 0)),
            )
        with col2:
            d['exp_months'] = st.number_input(
                "Additional Months",
                min_value=0,
                max_value=11,
                value=int(d.get('exp_months', 0)),
            )
        with col3:
            d['current_ctc'] = st.number_input(
                "Current/Last CTC (₹ per annum)",
                min_value=0,
                value=int(d.get('current_ctc', 0)),
                step=10000,
            )
    else:
        d['exp_years'] = 0
        d['exp_months'] = 0
        d['current_ctc'] = 0

def render_step6():
    d = st.session_state.form_data
    st.subheader("📋 Additional Information")
    
    col1, col2 = st.columns(2)
    with col1:
        d['disability'] = st.selectbox(
            "Do you have any physical disability? *",
            ["", "No", "Yes"],
            index=["", "No", "Yes"].index(d.get('disability', '')) 
                  if d.get('disability', '') in ["", "No", "Yes"] else 0,
        )
        if d.get('disability') == 'Yes':
            d['disability_details'] = st.text_area(
                "Please specify disability details",
                value=d.get('disability_details', ''),
            )
        d['own_vehicle'] = st.selectbox(
            "Do you own a vehicle? *",
            ["", "No", "Two-wheeler", "Four-wheeler", "Both"],
            index=["", "No", "Two-wheeler", "Four-wheeler", "Both"].index(
                d.get('own_vehicle', '')
            ) if d.get('own_vehicle', '') in ["", "No", "Two-wheeler", "Four-wheeler", "Both"] else 0,
        )
    with col2:
        d['driving_license'] = st.selectbox(
            "Valid Driving License? *",
            ["", "No", "Yes"],
            index=["", "No", "Yes"].index(d.get('driving_license', '')) 
                  if d.get('driving_license', '') in ["", "No", "Yes"] else 0,
        )
    
    st.markdown("#### Reference 1")
    col1, col2 = st.columns(2)
    with col1:
        d['ref1_name'] = st.text_input(
            "Reference Name",
            value=d.get('ref1_name', ''),
        )
        d['ref1_organization'] = st.text_input(
            "Organization",
            value=d.get('ref1_organization', ''),
        )
    with col2:
        d['ref1_designation'] = st.text_input(
            "Designation",
            value=d.get('ref1_designation', ''),
        )
        d['ref1_contact'] = st.text_input(
            "Contact Number",
            value=d.get('ref1_contact', ''),
            max_chars=10,
        )
    
    st.markdown("#### Reference 2 (Optional)")
    col1, col2 = st.columns(2)
    with col1:
        d['ref2_name'] = st.text_input(
            "Reference Name",
            value=d.get('ref2_name', ''),
        )
    with col2:
        d['ref2_contact'] = st.text_input(
            "Contact Number",
            value=d.get('ref2_contact', ''),
            max_chars=10,
        )

def render_step7():
    d = st.session_state.form_data
    st.subheader("📝 Review Your Application")
    st.info("Please review all information before submitting. Click on any section to edit.")
    
    with st.expander("👤 Personal Information", expanded=True):
        col1, col2 = st.columns(2)
        with col1:
            st.write(f"**Full Name:** {d.get('full_name', 'N/A')}")
            st.write(f"**Date of Birth:** {d.get('dob', 'N/A')}")
            st.write(f"**Gender:** {d.get('gender', 'N/A')}")
            st.write(f"**Category:** {d.get('category', 'N/A')}")
        with col2:
            st.write(f"**Father's Name:** {d.get('father_name', 'N/A')}")
            st.write(f"**Marital Status:** {d.get('marital_status', 'N/A')}")
            st.write(f"**Aadhaar:** {d.get('aadhaar', 'N/A')}")
            st.write(f"**PAN:** {d.get('pan', 'N/A')}")
        if st.button("Edit Personal Info", key="edit1"):
            go_to_step(1)
    
    with st.expander("📍 Contact & Address", expanded=True):
        col1, col2 = st.columns(2)
        with col1:
            st.write(f"**Mobile:** {d.get('mobile', 'N/A')}")
            st.write(f"**Email:** {d.get('email', 'N/A')}")
        with col2:
            st.write(f"**Alternate Mobile:** {d.get('alternate_mobile', 'N/A')}")
            st.write(f"**WhatsApp:** {d.get('whatsapp', 'N/A')}")
        st.write(f"**Address:** {d.get('current_address1', '')}, {d.get('current_city', '')}, {d.get('current_state', '')} - {d.get('current_pin', '')}")
        if st.button("Edit Contact Info", key="edit2"):
            go_to_step(2)
    
    with st.expander("💼 Job Preferences", expanded=True):
        st.write(f"**1st Preference:** {d.get('job_pref1', 'N/A')}")
        st.write(f"**2nd Preference:** {d.get('job_pref2', 'N/A')}")
        st.write(f"**3rd Preference:** {d.get('job_pref3', 'N/A')}")
        st.write(f"**Expected Salary:** ₹{d.get('expected_salary', 0):,}/month")
        st.write(f"**Notice Period:** {d.get('notice_period', 'N/A')}")
        st.write(f"**Willing to Relocate:** {d.get('relocate', 'N/A')}")
        if st.button("Edit Job Preferences", key="edit3"):
            go_to_step(3)
    
    with st.expander("🎓 Education", expanded=True):
        st.write(f"**10th:** {d.get('board_10th', 'N/A')} ({d.get('year_10th', 'N/A')}) - {d.get('percentage_10th', 'N/A')}")
        st.write(f"**12th:** {d.get('board_12th', 'N/A')} - {d.get('stream_12th', 'N/A')} ({d.get('year_12th', 'N/A')}) - {d.get('percentage_12th', 'N/A')}")
        st.write(f"**Graduation:** {d.get('grad_degree', 'N/A')} - {d.get('grad_specialization', 'N/A')}")
        st.write(f"**University:** {d.get('grad_university', 'N/A')} ({d.get('grad_year', 'N/A')}) - {d.get('grad_percentage', 'N/A')}")
        if st.button("Edit Education", key="edit4"):
            go_to_step(4)
    
    with st.expander("🏆 Skills & Experience", expanded=True):
        st.write(f"**Computer Skills:** {d.get('computer_skills', 'N/A')}")
        st.write(f"**Technical Skills:** {d.get('technical_skills', 'N/A')}")
        st.write(f"**Other Skills:** {d.get('other_skills', 'N/A')}")
        st.write(f"**Hindi:** {d.get('hindi_level', 'N/A')} | **English:** {d.get('english_level', 'N/A')}")
        if d.get('is_fresher'):
            st.write("**Experience:** Fresher")
        else:
            st.write(f"**Experience:** {d.get('exp_years', 0)} years {d.get('exp_months', 0)} months")
            st.write(f"**Current CTC:** ₹{d.get('current_ctc', 0):,}")
        if st.button("Edit Skills", key="edit5"):
            go_to_step(5)
    
    with st.expander("📋 Additional Information", expanded=True):
        st.write(f"**Disability:** {d.get('disability', 'N/A')}")
        st.write(f"**Own Vehicle:** {d.get('own_vehicle', 'N/A')}")
        st.write(f"**Driving License:** {d.get('driving_license', 'N/A')}")
        if st.button("Edit Additional Info", key="edit6"):
            go_to_step(6)
    
    st.markdown("---")
    st.warning("⚠️ **Declaration**")
    d['declaration'] = st.checkbox(
        "I hereby declare that all the information provided above is true and correct to the best of my knowledge.",
        value=d.get('declaration', False),
    )

# ====================================================
# SUBMIT APPLICATION
# ====================================================
def submit_application():
    """Submit the application to Google Sheets"""
    if not validate_current_step():
        return
    
    d = st.session_state.form_data
    
    with st.spinner("Submitting your application..."):
        data = {
            'Candidate ID': st.session_state.candidate_id,
            'Date Applied': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'Full Name': d.get('full_name', ''),
            'Father Name': d.get('father_name', ''),
            'DOB': str(d.get('dob', '')),
            'Gender': d.get('gender', ''),
            'Marital Status': d.get('marital_status', ''),
            'Category': d.get('category', ''),
            'Aadhaar': d.get('aadhaar', ''),
            'PAN': d.get('pan', ''),
            'Mobile': d.get('mobile', ''),
            'Alt Mobile': d.get('alternate_mobile', ''),
            'Email': d.get('email', ''),
            'WhatsApp': d.get('whatsapp', ''),
            'Current Address': d.get('current_address1', '') + ' ' + d.get('current_address2', ''),
            'Current City': d.get('current_city', ''),
            'Current District': d.get('current_district', ''),
            'Current State': d.get('current_state', ''),
            'Current PIN': d.get('current_pin', ''),
            'Permanent Address': d.get('current_address1', '') if d.get('same_address') else '',
            'Permanent City': d.get('current_city', '') if d.get('same_address') else '',
            'Permanent District': d.get('current_district', '') if d.get('same_address') else '',
            'Permanent State': d.get('current_state', '') if d.get('same_address') else '',
            'Permanent PIN': d.get('current_pin', '') if d.get('same_address') else '',
            'Job Pref 1': d.get('job_pref1', ''),
            'Job Pref 2': d.get('job_pref2', ''),
            'Job Pref 3': d.get('job_pref3', ''),
            'Preferred Location': d.get('preferred_location', ''),
            'Expected Salary': d.get('expected_salary', 0),
            'Notice Period': d.get('notice_period', ''),
            'Willing to Relocate': d.get('relocate', ''),
            '10th Board': d.get('board_10th', ''),
            '10th Year': d.get('year_10th', ''),
            '10th Percentage': d.get('percentage_10th', ''),
            '12th Board': d.get('board_12th', ''),
            '12th Stream': d.get('stream_12th', ''),
            '12th Year': d.get('year_12th', ''),
            '12th Percentage': d.get('percentage_12th', ''),
            'Graduation Degree': d.get('grad_degree', ''),
            'Graduation University': d.get('grad_university', ''),
            'Graduation Specialization': d.get('grad_specialization', ''),
            'Graduation Year': d.get('grad_year', ''),
            'Graduation Percentage': d.get('grad_percentage', ''),
            'Computer Skills': d.get('computer_skills', ''),
            'Technical Skills': d.get('technical_skills', ''),
            'Other Skills': d.get('other_skills', ''),
            'Hindi Level': d.get('hindi_level', ''),
            'English Level': d.get('english_level', ''),
            'Is Fresher': 'Yes' if d.get('is_fresher') else 'No',
            'Experience Years': d.get('exp_years', 0),
            'Experience Months': d.get('exp_months', 0),
            'Current CTC': d.get('current_ctc', 0),
            'Disability': d.get('disability', ''),
            'Disability Details': d.get('disability_details', ''),
            'Own Vehicle': d.get('own_vehicle', ''),
            'Driving License': d.get('driving_license', ''),
            'Reference 1 Name': d.get('ref1_name', ''),
            'Reference 1 Designation': d.get('ref1_designation', ''),
            'Reference 1 Organization': d.get('ref1_organization', ''),
            'Reference 1 Contact': d.get('ref1_contact', ''),
            'Reference 2 Name': d.get('ref2_name', ''),
            'Reference 2 Contact': d.get('ref2_contact', ''),
            'Status': 'Applied'
        }
        
        success, message = save_candidate_data(data)
        
        if success:
            st.success("✅ Application Submitted Successfully!")
            st.balloons()
            st.info(f"**Your Candidate ID:** {st.session_state.candidate_id}")
            st.markdown("---")
            st.markdown("### 🎉 Thank you for applying!")
            st.markdown("We will contact you soon for further process.")
            
            if st.button("Submit Another Application"):
                st.session_state.current_step = 1
                st.session_state.form_data = {}
                st.session_state.candidate_id = generate_candidate_id()
                st.experimental_rerun()
        else:
            st.error(f"❌ Error submitting application: {message}")
            st.warning("Please try again or contact support.")

# ====================================================
# MAIN APP
# ====================================================
def main():
    init_wizard_state()

    # Sticky header with progress + step pills
    st.markdown('<div class="sticky-header">', unsafe_allow_html=True)
    st.markdown("### 🧑‍💼 Candidate Registration Form")
    progress = st.session_state.current_step / 7
    st.progress(progress)
    st.markdown(f"**Step {st.session_state.current_step} of 7** - {int(progress * 100)}% Complete")
    
    steps = [
        "Personal", "Contact", "Job Pref",
        "Education", "Skills", "Additional", "Review"
    ]
    cols = st.columns(7)
    for i, label in enumerate(steps, start=1):
        with cols[i-1]:
            pill_class = "step-pill-pending"
            if i < st.session_state.current_step:
                pill_class = "step-pill-complete"
            elif i == st.session_state.current_step:
                pill_class = "step-pill-active"
            st.markdown(f'<div class="{pill_class}">{i}</div>', unsafe_allow_html=True)
            st.caption(label)
    st.markdown('</div>', unsafe_allow_html=True)

    # Content area (current step)
    st.markdown("---")
    step = st.session_state.current_step
    if step == 1:
        render_step1()
    elif step == 2:
        render_step2()
    elif step == 3:
        render_step3()
    elif step == 4:
        render_step4()
    elif step == 5:
        render_step5()
    elif step == 6:
        render_step6()
    elif step == 7:
        render_step7()

    # Sticky footer navigation
    st.markdown('<div class="sticky-footer">', unsafe_allow_html=True)
    col1, col2, col3 = st.columns([1, 2, 1])
    with col1:
        if step > 1:
            st.button("← Previous", use_container_width=True, on_click=prev_step)
    with col2:
        st.markdown(f"<center>Step {step} of 7</center>", unsafe_allow_html=True)
    with col3:
        if step < 7:
            st.button("Next →", type="primary", use_container_width=True, on_click=next_step)
        else:
            st.button("Submit Application", type="primary", use_container_width=True, on_click=submit_application)
    st.markdown('</div>', unsafe_allow_html=True)

if __name__ == "__main__":
    main()
