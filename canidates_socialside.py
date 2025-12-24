from asyncio.log import logger
import streamlit as st
import pandas as pd
from datetime import datetime, date
import gspread
from oauth2client.service_account import ServiceAccountCredentials
# st.write("DEBUG: file loaded")  # <- imports के ठीक बाद


# =======================================================
# BASIC PAGE CONFIG (STANDALONE PORTAL)
# =======================================================
st.set_page_config(
    page_title="Candidate Registration - Placement Agency",
    page_icon="👤",
    layout="wide",
)

# =======================================================
# GOOGLE SHEETS CONFIG
# =======================================================
SHEET_ID = "1rpuXdpfwjy0BQcaZcn0Acbh-Se6L3PvyNGiNu4NLcPA"
CRED_FILE = "credentials.json"


@st.cache_resource
def get_google_sheets_client():
    logger.debug("Initializing Google Sheets client in candidate_registration_wizard.")
    try:
        logger.debug(f"Using credentials file: {CRED_FILE}")
        scope = [
            "https://spreadsheets.google.com/feeds",
            "https://www.googleapis.com/auth/drive",
        ]
        credentials = ServiceAccountCredentials.from_json_keyfile_name(
            CRED_FILE, scope
        )
        client = gspread.authorize(credentials)
        return client
    except Exception as e:
        logger.error(
            f"Error initializing Google Sheets client in candidate_registration_wizard: {e}"
        )
        return None


# =======================================================
# HELPER FUNCTIONS FOR G-SHEETS
# =======================================================
def get_job_titles():
    try:
        logger.debug("Fetching job titles from Sheet2.")
        client = get_google_sheets_client()
        if client:
            logger.debug("Google Sheets client obtained for job titles.")
            sheet = client.open_by_key(SHEET_ID).worksheet("Sheet2")
            df = pd.DataFrame(sheet.get_all_records())
            if "Designation" in df.columns:
                logger.debug("Job titles fetched successfully.")
                return sorted(df["Designation"].dropna().unique().tolist())
    except Exception as e:
        logger.error(f"Error fetching job titles: {e}")
    return []


def generate_candidate_id():
    today_prefix = f"CND{datetime.now().strftime('%Y%m%d')}"
    try:
        logger.debug("Generating new candidate ID.")
        client = get_google_sheets_client()
        sheet = client.open_by_key(SHEET_ID).worksheet("Candidates")
        df = pd.DataFrame(sheet.get_all_records())

        if len(df) == 0 or "Candidate ID" not in df.columns:
            logger.debug(
                "No existing candidates found or 'Candidate ID' column missing."
            )
            return f"{today_prefix}0001"

        ids_today = [
            int(str(CND)[-4:])
            for CND in df["Candidate ID"]
            if str(CND).startswith(today_prefix)
        ]
        next_num = max(ids_today) + 1 if ids_today else 1
        return f"{today_prefix}{next_num:04d}"
    except Exception as e:
        logger.error(f"Error generating candidate ID: {e}")
        return f"{today_prefix}0001"


def save_candidate_data(data):
    logger.debug("Saving candidate data to Google Sheets.")
    """Save candidate data to Google Sheets"""
    try:
        logger.debug(f"Saving candidate data: {data}")
        client = get_google_sheets_client()
        if not client:
            logger.error("Google Sheets client not available.")
            st.error("Google Sheets client not available.")
            return False

        sheet = client.open_by_key(SHEET_ID).worksheet("Candidates")
        logger.debug("Opened 'Candidates' worksheet.")

        # Get existing headers
        headers = sheet.row_values(1)
        logger.debug(f"Existing headers: {headers}")

        # Create row by matching data keys with headers
        row = [
            str(data.get(h, "")) if data.get(h) is not None else ""
            for h in headers
        ]
        logger.debug(f"Prepared row for insertion: {row}")

        # Append the row
        sheet.append_row(row)
        logger.debug("Candidate data appended successfully.")

        return True
    except Exception as e:
        logger.error(f"Error saving candidate data: {e}")
        st.error(f"Error saving data: {str(e)}")
        return False


# =======================================================
# SESSION INITIALIZER
# =======================================================
def init_wizard_state():
    if "current_step" not in st.session_state:
        st.session_state.current_step = 1
    if "form_data" not in st.session_state:
        logger.debug("Initializing form_data in session state.")
        st.session_state.form_data = {}
    if "candidate_id" not in st.session_state:
        logger.debug("Generating new candidate_id in session state.")
        st.session_state.candidate_id = generate_candidate_id()


# =======================================================
# HELPER: Save / Get field value
# =======================================================
def save_field(field_name, value):
    logger.debug(f"Saving field: {field_name} with value: {value}")
    """Save field value to form_data safely"""
    if value is not None:
        st.session_state.form_data[field_name] = value
    return value


def get_field(field_name, default=""):
    logger.debug(f"Getting field: {field_name} with default: {default}")
    """Get field value from form_data safely (stable for reruns)"""
    d = st.session_state.form_data
    if field_name not in d:
        return default
    val = d.get(field_name)
    if val is None:
        return default
    if isinstance(val, (int, float)):
        return str(val)
    return val


# =======================================================
# STEP VALIDATION
# =======================================================
def validate_current_step():
    """Validate required fields for current step"""
    step = st.session_state.current_step
    d = st.session_state.form_data

    required = {
        1: ["full_name", "father_name", "dob", "gender"],
        2: [
            "mobile",
            "email",
            "current_address1",
            "current_city",
            "current_district",
            "current_state",
            "current_pin",
        ],
        3: [
            "job_pref1",
            "job_pref2",
            "job_pref3",
            "expected_salary",
            "notice_period",
            "relocate",
        ],
        4: [
            "board_10th",
            "year_10th",
            "percentage_10th",
            "board_12th",
            "stream_12th",
            "year_12th",
            "percentage_12th",
        ],
        5: ["computer_skills", "hindi_level", "english_level"],
        6: ["disability", "own_vehicle", "driving_license"],
        7: ["declaration"],
    }

    if step not in required:
        return True

    missing_fields = []
    for field in required[step]:
        value = d.get(field)

        if field == "declaration":
            if not value:
                missing_fields.append(field)
        elif isinstance(value, str):
            if not value or value.strip() == "":
                missing_fields.append(field)
        elif value is None or value == "":
            missing_fields.append(field)
        elif isinstance(value, (int, float)):
            pass
        elif isinstance(value, (date, datetime, pd.Timestamp)):
            pass

    if missing_fields:
        field_names = {
            "full_name": "Full Name",
            "father_name": "Father's Name",
            "dob": "Date of Birth",
            "gender": "Gender",
            "mobile": "Mobile Number",
            "email": "Email",
            "current_address1": "Address Line 1",
            "current_city": "City",
            "current_district": "District",
            "current_state": "State",
            "current_pin": "PIN Code",
            "job_pref1": "Job Preference 1",
            "job_pref2": "Job Preference 2",
            "job_pref3": "Job Preference 3",
            "expected_salary": "Expected Salary",
            "notice_period": "Notice Period",
            "relocate": "Willing to Relocate",
            "board_10th": "10th Board",
            "year_10th": "10th Year",
            "percentage_10th": "10th Percentage",
            "board_12th": "12th Board",
            "stream_12th": "12th Stream",
            "year_12th": "12th Year",
            "percentage_12th": "12th Percentage",
            "grad_degree": "Degree Name",
            "grad_university": "University",
            "grad_specialization": "Specialization",
            "grad_year": "Graduation Year",
            "grad_percentage": "Graduation Percentage ",
            "computer_skills": "Computer Skills",
            "hindi_level": "Hindi Level",
            "english_level": "English Level",
            "disability": "Disability",
            "own_vehicle": "Vehicle",
            "driving_license": "Driving License",
            "declaration": "Declaration",
        }
        display_names = [field_names.get(f, f) for f in missing_fields]
        st.error(
            "❌ Please fill these required fields:\n\n"
            + "\n".join([f"  • {n}" for n in display_names])
        )
        return False

    return True


# =======================================================
# NAVIGATION HANDLERS
# =======================================================
def next_step():
    if validate_current_step():
        st.session_state.current_step += 1


def prev_step():
    st.session_state.current_step -= 1


def go_to_step(step):
    st.session_state.current_step = step


# =======================================================
# STEP UI RENDERERS
# =======================================================
def render_step1():
    st.subheader("👤 Step 1: Personal Information")

    col1, col2 = st.columns(2)

    with col1:
        st.session_state.form_data["full_name"] = st.text_input(
            "Full Name *",
            value=get_field("full_name"),
            key="full_name",
            placeholder="e.g., John Doe",
        )
        dob = st.date_input(
            "Date of Birth *",
            value=get_field("dob", datetime(2000, 1, 1)),
            key="dob",
        )
        st.session_state.form_data["dob"] = dob

        marital_options = ["Single", "Married", "Divorced", "Widowed"]
        current_marital = get_field("marital_status", "Single")
        marital_index = (
            marital_options.index(current_marital)
            if current_marital in marital_options
            else 0
        )
        marital = st.selectbox(
            "Marital Status",
            marital_options,
            index=marital_index,
            key="marital",
        )
        st.session_state.form_data["marital_status"] = marital

    with col2:
        st.session_state.form_data["father_name"] = st.text_input(
            "Father's/Guardian's Name *",
            value=get_field("father_name"),
            key="father_name",
            placeholder="Full name",
        )

        gender_options = ["Male", "Female", "Other"]
        current_gender = get_field("gender", "Male")
        gender_index = (
            gender_options.index(current_gender)
            if current_gender in gender_options
            else 0
        )
        gender = st.selectbox(
            "Gender *",
            gender_options,
            index=gender_index,
            key="gender",
        )
        st.session_state.form_data["gender"] = gender

        category_options = ["General", "OBC", "SC", "ST", "Other"]
        current_category = get_field("category", "General")
        category_index = (
            category_options.index(current_category)
            if current_category in category_options
            else 0
        )
        st.session_state.form_data["category"] = st.selectbox(
            "Category",
            category_options,
            index=category_index,
            key="category",
        )


def render_step2():
    st.subheader("📍 Step 2: Contact & Address")
    st.markdown("#### Contact Information")

    col1, col2 = st.columns(2)
    with col1:
        mobile = st.text_input(
            "Mobile Number *",
            value=get_field("mobile"),
            max_chars=10,
            key="mobile",
            placeholder="10 digits",
        )
        st.session_state.form_data["mobile"] = mobile

        email = st.text_input(
            "Email Address *",
            value=get_field("email"),
            key="email",
            placeholder="youremail@example.com",
        )
        st.session_state.form_data["email"] = email

    with col2:
        altmobile = st.text_input(
            "Alternate Mobile",
            value=get_field("alternate_mobile"),
            max_chars=10,
            key="altmobile",
            placeholder="Optional",
        )
        st.session_state.form_data["alternate_mobile"] = altmobile

        whatsapp = st.text_input(
            "WhatsApp Number",
            value=get_field("whatsapp"),
            max_chars=10,
            key="whatsapp",
            placeholder="Optional",
        )
        st.session_state.form_data["whatsapp"] = whatsapp

    st.markdown("#### Identity Documents")
    col1, col2 = st.columns(2)
    with col1:
        aadhaar = st.text_input(
            "Aadhaar Number",
            value=get_field("aadhaar"),
            max_chars=12,
            key="aadhaar",
            placeholder="12 digits",
        )
        st.session_state.form_data["aadhaar"] = aadhaar
    with col2:
        pan = st.text_input(
            "PAN Number",
            value=get_field("pan"),
            max_chars=10,
            key="pan",
            placeholder="e.g., ABCDE1234F",
        )
        st.session_state.form_data["pan"] = pan

    st.markdown("#### Current Address")
    address1 = st.text_input(
        "Address Line 1 *",
        value=get_field("current_address1"),
        key="addr1",
        placeholder="Street address",
    )
    st.session_state.form_data["current_address1"] = address1

    col1, col2 = st.columns(2)
    with col1:
        city = st.text_input(
            "City *",
            value=get_field("current_city"),
            key="city",
            placeholder="e.g., Jaipur",
        )
        st.session_state.form_data["current_city"] = city

        state = st.text_input(
            "State *",
            value=get_field("current_state"),
            key="state",
            placeholder="e.g., Rajasthan",
        )
        st.session_state.form_data["current_state"] = state
    with col2:
        district = st.text_input(
            "District *",
            value=get_field("current_district"),
            key="district",
            placeholder="e.g., Bhilwara",
        )
        st.session_state.form_data["current_district"] = district

        pincode = st.text_input(
            "PIN Code *",
            value=get_field("current_pin"),
            max_chars=6,
            key="pin",
            placeholder="6 digits",
        )
        st.session_state.form_data["current_pin"] = pincode

    st.markdown("#### Permanent Address (If different)")
    permanentsame = st.checkbox(
        "Same as Current Address", value=False, key="permanentsame"
    )
    if not permanentsame:
        permaddress1 = st.text_input(
            "Permanent Address Line 1",
            value=get_field("permanent_address1"),
            key="permaddr1",
            placeholder="Street address",
        )
        st.session_state.form_data["permanent_address1"] = permaddress1

        col1, col2 = st.columns(2)
        with col1:
            permcity = st.text_input(
                "City",
                value=get_field("permanent_city"),
                key="permcity",
                placeholder="e.g., Jaipur",
            )
            st.session_state.form_data["permanent_city"] = permcity

            permstate = st.text_input(
                "State",
                value=get_field("permanent_state"),
                key="permstate",
                placeholder="e.g., Rajasthan",
            )
            st.session_state.form_data["permanent_state"] = permstate
        with col2:
            permdistrict = st.text_input(
                "District",
                value=get_field("permanent_district"),
                key="permdistrict",
                placeholder="e.g., Bhilwara",
            )
            st.session_state.form_data["permanent_district"] = permdistrict

            permpin = st.text_input(
                "PIN Code",
                value=get_field("permanent_pin"),
                max_chars=6,
                key="permpin",
                placeholder="6 digits",
            )
            st.session_state.form_data["permanent_pin"] = permpin
    else:
        st.session_state.form_data["permanent_address1"] = st.session_state.form_data.get(
            "current_address1", ""
        )
        st.session_state.form_data["permanent_city"] = st.session_state.form_data.get(
            "current_city", ""
        )
        st.session_state.form_data[
            "permanent_district"
        ] = st.session_state.form_data.get("current_district", "")
        st.session_state.form_data["permanent_state"] = st.session_state.form_data.get(
            "current_state", ""
        )
        st.session_state.form_data["permanent_pin"] = st.session_state.form_data.get(
            "current_pin", ""
        )


def render_step3():
    st.subheader("🎯 Step 3: Job Preferences")

    jobs = get_job_titles() or [
        "Inside Sales",
        "Back Office",
        "Field Sales",
        "Marketing",
    ]

    currentjob1 = get_field("job_pref1", jobs[0] if jobs else "")
    job1index = jobs.index(currentjob1) if currentjob1 in jobs else 0
    job1 = st.selectbox(
        "Job Preference 1 (First Choice) *",
        jobs,
        index=job1index if jobs else 0,
        key="job1",
    )
    st.session_state.form_data["job_pref1"] = job1

    currentjob2 = get_field("job_pref2", jobs[0] if jobs else "")
    job2index = jobs.index(currentjob2) if currentjob2 in jobs else 0
    job2 = st.selectbox(
        "Job Preference 2 (Second Choice) *",
        jobs,
        index=job2index if jobs else 0,
        key="job2",
    )
    st.session_state.form_data["job_pref2"] = job2

    currentjob3 = get_field("job_pref3", jobs[0] if jobs else "")
    job3index = jobs.index(currentjob3) if currentjob3 in jobs else 0
    job3 = st.selectbox(
        "Job Preference 3 (Third Choice) *",
        jobs,
        index=job3index if jobs else 0,
        key="job3",
    )
    st.session_state.form_data["job_pref3"] = job3

    col1, col2 = st.columns(2)
    with col1:
        salaryval = int(get_field("expected_salary", 0) or 0)
        salary = st.number_input(
            "Expected Salary per month *",
            min_value=0,
            value=salaryval,
            step=1000,
            key="salary",
        )
        st.session_state.form_data["expected_salary"] = salary
    with col2:
        noticeoptions = ["Immediate", "15 Days", "1 Month", "2 Months"]
        currentnotice = get_field("notice_period", "Immediate")
        noticeindex = (
            noticeoptions.index(currentnotice)
            if currentnotice in noticeoptions
            else 0
        )
        notice = st.selectbox(
            "Notice Period *",
            noticeoptions,
            index=noticeindex,
            key="notice",
        )
        st.session_state.form_data["notice_period"] = notice

    relocateoptions = ["Yes", "No"]
    currentrelocate = get_field("relocate", "Yes")
    relocateindex = (
        relocateoptions.index(currentrelocate)
        if currentrelocate in relocateoptions
        else 0
    )
    relocate = st.selectbox(
        "Willing to Relocate? *",
        relocateoptions,
        index=relocateindex,
        key="relocate",
    )
    st.session_state.form_data["relocate"] = relocate

    st.markdown("---")
    col1, col2 = st.columns(2)
    with col1:
        st.session_state.form_data["preferred_location"] = st.text_input(
            "Preferred Location",
            value=get_field("preferred_location"),
            key="preflocation",
            placeholder="e.g., Jaipur, Delhi, Remote",
        )
    with col2:
        fresheroptions = ["Yes", "No"]
        currentfresher = get_field("is_fresher", "Yes")
        fresherindex = (
            fresheroptions.index(currentfresher)
            if currentfresher in fresheroptions
            else 0
        )
        st.session_state.form_data["is_fresher"] = st.selectbox(
            "Are you a Fresher?", fresheroptions, index=fresherindex, key="isfresher"
        )


def render_step4():
    st.subheader("🎓 Step 4: Education")

    st.markdown("#### 10th Standard")
    col1, col2, col3 = st.columns(3)
    with col1:
        board10 = st.text_input(
            "Board Name *",
            value=get_field("board_10th"),
            key="board10",
        )
        st.session_state.form_data["board_10th"] = board10
    with col2:
        year10val = int(get_field("year_10th", 2020) or 2020)
        year10 = st.number_input(
            "Year of Passing *",
            min_value=1980,
            max_value=2030,
            value=year10val,
            key="year10",
        )
        st.session_state.form_data["year_10th"] = year10
    with col3:
        perc10 = st.text_input(
            "Percentage *",
            value=get_field("percentage_10th"),
            key="perc10",
            placeholder="e.g., 85.5",
        )
        st.session_state.form_data["percentage_10th"] = perc10

    st.markdown("#### 12th Standard")
    col1, col2 = st.columns(2)
    with col1:
        board12 = st.text_input(
            "Board Name *",
            value=get_field("board_12th"),
            key="board12",
        )
        st.session_state.form_data["board_12th"] = board12

        year12val = int(get_field("year_12th", 2022) or 2022)
        year12 = st.number_input(
            "Year of Passing *",
            min_value=1980,
            max_value=2030,
            value=year12val,
            key="year12",
        )
        st.session_state.form_data["year_12th"] = year12
    with col2:
        streamoptions = ["Science", "Commerce", "Arts"]
        currentstream = get_field("stream_12th", "Science")
        streamindex = (
            streamoptions.index(currentstream)
            if currentstream in streamoptions
            else 0
        )
        stream = st.selectbox(
            "Stream *",
            streamoptions,
            index=streamindex,
            key="stream12",
        )
        st.session_state.form_data["stream_12th"] = stream

        perc12 = st.text_input(
            "Percentage *",
            value=get_field("percentage_12th"),
            key="perc12",
            placeholder="e.g., 78.5",
        )
        st.session_state.form_data["percentage_12th"] = perc12

    st.markdown("#### Graduation")
    col1, col2 = st.columns(2)
    with col1:
        graddegree = st.text_input(
            "Degree Name",
            value=get_field("grad_degree"),
            key="graddeg",
            placeholder="e.g., B.Tech, B.Com",
        )
        st.session_state.form_data["grad_degree"] = graddegree

        gradspec = st.text_input(
            "Specialization",
            value=get_field("grad_specialization"),
            key="gradspec",
            placeholder="e.g., Computer Science",
        )
        st.session_state.form_data["grad_specialization"] = gradspec
    with col2:
        graduni = st.text_input(
            "University Name",
            value=get_field("grad_university"),
            key="graduni",
            placeholder="e.g., Delhi University",
        )
        st.session_state.form_data["grad_university"] = graduni

        gradyearval = int(get_field("grad_year", 2025) or 2025)
        gradyear = st.number_input(
            "Year of Passing",
            min_value=1980,
            max_value=2030,
            value=gradyearval,
            key="gradyear",
        )
        st.session_state.form_data["grad_year"] = gradyear

    col1, col2 = st.columns(2)
    with col1:
        gradperc = st.text_input(
            "Graduation Percentage/CGPA",
            value=get_field("grad_percentage"),
            key="gradpercinput",
            placeholder="e.g., 8.5 CGPA or 75%",
        )
        st.session_state.form_data["grad_percentage"] = gradperc


def render_step5():
    st.subheader("🧠 Step 5: Skills & Experience")

    st.markdown("#### Skills")
    st.session_state.form_data["computer_skills"] = st.text_input(
        "Computer Skills *",
        value=st.session_state.form_data.get("computer_skills", ""),
        key="compskills",
        placeholder="e.g., MS Office, Excel, Tally",
    )

    col1, col2 = st.columns(2)
    with col1:
        st.session_state.form_data["technical_skills"] = st.text_input(
            "Technical Skills",
            value=st.session_state.form_data.get("technical_skills", ""),
            key="techskills",
            placeholder="Programming languages, tools",
        )

        hindioptions = ["Basic", "Intermediate", "Fluent", "Native"]
        currenthindi = st.session_state.form_data.get("hindi_level", "Basic")
        hindiindex = (
            hindioptions.index(currenthindi)
            if currenthindi in hindioptions
            else 0
        )
        st.session_state.form_data["hindi_level"] = st.selectbox(
            "Hindi Proficiency *",
            hindioptions,
            index=hindiindex,
            key="hindi",
        )
    with col2:
        st.session_state.form_data["other_skills"] = st.text_input(
            "Other Skills",
            value=st.session_state.form_data.get("other_skills", ""),
            key="otherskills",
            placeholder="Soft skills, certifications",
        )

        englishoptions = ["Basic", "Intermediate", "Fluent", "Native"]
        currentenglish = st.session_state.form_data.get("english_level", "Basic")
        englishindex = (
            englishoptions.index(currentenglish)
            if currentenglish in englishoptions
            else 0
        )
        st.session_state.form_data["english_level"] = st.selectbox(
            "English Proficiency *",
            englishoptions,
            index=englishindex,
            key="english",
        )

    st.markdown("#### Experience")
    isfresher = st.session_state.form_data.get("is_fresher", "Yes")
    if isfresher == "No":
        st.markdown("Experience Details")
        col1, col2, col3 = st.columns(3)
        with col1:
            expyears = st.number_input(
                "Years of Experience",
                min_value=0,
                max_value=60,
                value=int(get_field("exp_years", 0) or 0),
                step=1,
                key="expyears",
            )
            st.session_state.form_data["exp_years"] = expyears
        with col2:
            expmonths = st.number_input(
                "Additional Months",
                min_value=0,
                max_value=11,
                value=int(get_field("exp_months", 0) or 0),
                step=1,
                key="expmonths",
            )
            st.session_state.form_data["exp_months"] = expmonths
        with col3:
            currentctc = st.text_input(
                "Current CTC (LPA)",
                value=get_field("current_ctc"),
                key="currentctc",
                placeholder="e.g., 5.5",
            )
            st.session_state.form_data["current_ctc"] = currentctc
    else:
        st.info("You are a fresher - Experience fields will be set to 0")
        st.session_state.form_data["exp_years"] = 0
        st.session_state.form_data["exp_months"] = 0
        st.session_state.form_data["current_ctc"] = ""


def render_step6():
    st.subheader("⚙️ Step 6: Additional Information")

    col1, col2 = st.columns(2)
    with col1:
        disabilityoptions = ["No", "Yes"]
        currentdisability = get_field("disability", "No")
        disabilityindex = (
            disabilityoptions.index(currentdisability)
            if currentdisability in disabilityoptions
            else 0
        )
        st.session_state.form_data["disability"] = st.selectbox(
            "Do you have any physical disability? *",
            disabilityoptions,
            index=disabilityindex,
            key="disability",
        )
        if st.session_state.form_data.get("disability") == "Yes":
            st.session_state.form_data["disability_details"] = st.text_area(
                "Please specify disability details",
                value=get_field("disability_details"),
                key="disabilitydetails",
            )
        else:
            st.session_state.form_data["disability_details"] = ""
        vehicleoptions = ["No", "Two-wheeler", "Four-wheeler", "Both"]
        currentvehicle = get_field("own_vehicle", "No")
        vehicleindex = (
            vehicleoptions.index(currentvehicle)
            if currentvehicle in vehicleoptions
            else 0
        )
        st.session_state.form_data["own_vehicle"] = st.selectbox(
            "Do you own a vehicle? *",
            vehicleoptions,
            index=vehicleindex,
            key="vehicle",
        )
    with col2:
        licenseoptions = ["No", "Yes"]
        currentlicense = get_field("driving_license", "No")
        licenseindex = (
            licenseoptions.index(currentlicense)
            if currentlicense in licenseoptions
            else 0
        )
        st.session_state.form_data["driving_license"] = st.selectbox(
            "Valid Driving License? *",
            licenseoptions,
            index=licenseindex,
            key="license",
        )

    st.markdown("---")
    st.markdown("#### References (Optional)")
    st.info("Provide at least one professional or academic reference")

    st.markdown("Reference 1")
    col1, col2 = st.columns(2)
    with col1:
        ref1name = st.text_input(
            "Name",
            value=get_field("ref1_name"),
            key="ref1nameinput",
            placeholder="Reference person's name",
        )
        st.session_state.form_data["ref1_name"] = ref1name

        ref1designation = st.text_input(
            "Designation",
            value=get_field("ref1_designation"),
            key="ref1designationinput",
            placeholder="e.g., Manager, Professor",
        )
        st.session_state.form_data["ref1_designation"] = ref1designation
    with col2:
        ref1organization = st.text_input(
            "Organization/Institute",
            value=get_field("ref1_organization"),
            key="ref1organizationinput",
            placeholder="Company or University name",
        )
        st.session_state.form_data["ref1_organization"] = ref1organization

        ref1contact = st.text_input(
            "Contact Number",
            value=get_field("ref1_contact"),
            key="ref1contactinput",
            placeholder="Phone or Email",
        )
        st.session_state.form_data["ref1_contact"] = ref1contact

    st.markdown("Reference 2 (Optional)")
    col1, col2 = st.columns(2)
    with col1:
        ref2name = st.text_input(
            "Name",
            value=get_field("ref2_name"),
            key="ref2nameinput",
            placeholder="Reference person's name",
        )
        st.session_state.form_data["ref2_name"] = ref2name
    with col2:
        ref2contact = st.text_input(
            "Contact Number",
            value=get_field("ref2_contact"),
            key="ref2contactinput",
            placeholder="Phone or Email",
        )
        st.session_state.form_data["ref2_contact"] = ref2contact


def render_step7():
    st.subheader("✅ Step 7: Review & Submit")
    st.markdown("कृपया अपनी सारी जानकारी एक बार चेक कर लें:")

    with st.expander("View All Details", expanded=False):
        displaydata = {}
        for key, value in st.session_state.form_data.items():
            if isinstance(value, (datetime, pd.Timestamp)):
                displaydata[key] = str(value)
            else:
                displaydata[key] = value
        st.json(displaydata)

    st.markdown("---")
    st.warning("Declaration")

    currentdeclaration = st.session_state.form_data.get("declaration", False)
    st.session_state.form_data["declaration"] = st.checkbox(
        "I hereby declare that all the information provided above is true and correct to the best of my knowledge.",
        value=currentdeclaration,
        key="declarationcheckbox",
    )


def submit_application():
    if not validate_current_step():
        return

    d = st.session_state.form_data

    def to_string(value):
        if isinstance(value, (datetime, pd.Timestamp)):
            return str(value)
        elif isinstance(value, date):
            return value.strftime("%Y-%m-%d")
        else:
            return str(value) if value is not None else ""

    data = {
        "Candidate ID": st.session_state.candidate_id,
        "Date Applied": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Full Name": to_string(d.get("full_name", "")),
        "Father Name": to_string(d.get("father_name", "")),
        "DOB": to_string(d.get("dob", "")),
        "Gender": to_string(d.get("gender", "")),
        "Marital Status": to_string(d.get("marital_status", "")),
        "Category": to_string(d.get("category", "")),
        "Aadhaar": to_string(d.get("aadhaar", "")),
        "PAN": to_string(d.get("pan", "")),
        "Mobile": to_string(d.get("mobile", "")),
        "Alt Mobile": to_string(d.get("alternate_mobile", "")),
        "Email": to_string(d.get("email", "")),
        "WhatsApp": to_string(d.get("whatsapp", "")),
        "Current Address": to_string(d.get("current_address1", "")),
        "Current City": to_string(d.get("current_city", "")),
        "Current District": to_string(d.get("current_district", "")),
        "Current State": to_string(d.get("current_state", "")),
        "Current PIN": to_string(d.get("current_pin", "")),
        "Permanent Address": to_string(d.get("permanent_address1", "")),
        "Permanent City": to_string(d.get("permanent_city", "")),
        "Permanent District": to_string(d.get("permanent_district", "")),
        "Permanent State": to_string(d.get("permanent_state", "")),
        "Permanent PIN": to_string(d.get("permanent_pin", "")),
        "Job Pref 1": to_string(d.get("job_pref1", "")),
        "Job Pref 2": to_string(d.get("job_pref2", "")),
        "Job Pref 3": to_string(d.get("job_pref3", "")),
        "Preferred Location": to_string(d.get("preferred_location", "")),
        "Expected Salary": to_string(d.get("expected_salary", "")),
        "Notice Period": to_string(d.get("notice_period", "")),
        "Willing to Relocate": to_string(d.get("relocate", "")),
        "10th Board": to_string(d.get("board_10th", "")),
        "10th Year": to_string(d.get("year_10th", "")),
        "10th Percentage": to_string(d.get("percentage_10th", "")),
        "12th Board": to_string(d.get("board_12th", "")),
        "12th Stream": to_string(d.get("stream_12th", "")),
        "12th Year": to_string(d.get("year_12th", "")),
        "12th Percentage": to_string(d.get("percentage_12th", "")),
        "Graduation Degree": to_string(d.get("grad_degree", "")),
        "Graduation University": to_string(d.get("grad_university", "")),
        "Graduation Specialization": to_string(d.get("grad_specialization", "")),
        "Graduation Year": to_string(d.get("grad_year", "")),
        "Graduation Percentage": to_string(d.get("grad_percentage", "")),
        "Computer Skills": to_string(d.get("computer_skills", "")),
        "Technical Skills": to_string(d.get("technical_skills", "")),
        "Other Skills": to_string(d.get("other_skills", "")),
        "Hindi Level": to_string(d.get("hindi_level", "")),
        "English Level": to_string(d.get("english_level", "")),
        "Is Fresher": to_string(d.get("is_fresher", "")),
        "Experience Years": to_string(d.get("exp_years", "")),
        "Experience Months": to_string(d.get("exp_months", "")),
        "Current CTC": to_string(d.get("current_ctc", "")),
        "Disability": to_string(d.get("disability", "")),
        "Disability Details": to_string(d.get("disability_details", "")),
        "Own Vehicle": to_string(d.get("own_vehicle", "")),
        "Driving License": to_string(d.get("driving_license", "")),
        "Reference 1 Name": to_string(d.get("ref1_name", "")),
        "Reference 1 Designation": to_string(d.get("ref1_designation", "")),
        "Reference 1 Organization": to_string(d.get("ref1_organization", "")),
        "Reference 1 Contact": to_string(d.get("ref1_contact", "")),
        "Reference 2 Name": to_string(d.get("ref2_name", "")),
        "Reference 2 Contact": to_string(d.get("ref2_contact", "")),
        "Status": "Applied",
    }

    success = save_candidate_data(data)
    if success:
        st.success("✅ Candidate Registered Successfully!")
        st.info(f"Your Candidate ID: {st.session_state.candidate_id}")
        st.balloons()

        # reset
        st.session_state.current_step = 1
        st.session_state.form_data = {}
        st.session_state.candidate_id = generate_candidate_id()
        st.experimental_rerun()
    else:
        st.error("Error submitting data! Please check the debug information.")


# =======================================================
# MAIN WIZARD RENDERER
# =======================================================
def render_wizard():
    if "wizard_initialized" not in st.session_state:
        init_wizard_state()
        st.session_state["wizard_initialized"] = True

    step = st.session_state.current_step

    # Sticky header
    st.markdown(
        """
        <div class="sticky-header">
            <b>Candidate Registration Wizard</b>
        </div>
        """,
        unsafe_allow_html=True,
    )
    progress = step / 7
    st.progress(progress)
    st.markdown(f"Step {step} of 7")

    # Step content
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
    st.markdown(
        """
        <div class="sticky-footer"></div>
        """,
        unsafe_allow_html=True,
    )
    col1, col2, col3 = st.columns([1, 2, 1])
    with col1:
        if step > 1:
            st.button("Previous", on_click=prev_step, use_container_width=True)
    with col2:
        st.markdown(
            f"<center>Step {step} of 7</center>", unsafe_allow_html=True
        )
    with col3:
        if step < 7:
            st.button("Next", on_click=next_step, use_container_width=True)
        else:
            st.button(
                "Submit Application",
                on_click=submit_application,
                use_container_width=True,
            )

    # CSS
    st.markdown(
        """
        <style>
        .sticky-header {
            position: sticky;
            top: 0;
            background: white;
            z-index: 999;
            padding: 8px;
            border-bottom: 1px solid #ddd;
        }
        .sticky-footer {
            position: sticky;
            bottom: 0;
            background: white;
            z-index: 999;
            padding: 8px;
            border-top: 1px solid #ddd;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# =======================================================
# LANDING + PORTAL WRAPPER
# =======================================================
def landing_section():
    st.markdown(
        """
        <div style="padding:20px; border-radius:10px;
                    background:linear-gradient(135deg,#4e54c8,#8f94fb);
                    color:white; margin-bottom:20px;">
            <h2>✨ Placement Agency Candidate Portal</h2>
            <p>एक ही विस्तृत फॉर्म भरकर कई कंपनियों तक अपनी प्रोफ़ाइल पहुँचाएँ – 
            स्मार्ट जॉब‑मैचिंग और इंटरव्यू ट्रैकिंग के साथ।</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("### 🚀 आपके लिए फायदे")
        st.markdown(
            "- एक बार डिटेल भरें, कई कंपनियों में इस्तेमाल\n"
            "- जॉब प्रेफरेंस, लोकेशन और सैलरी के आधार पर स्मार्ट मैचिंग\n"
            "- इंटरव्यू और रिज़ल्ट स्टेटस ट्रैकिंग\n"
            "- 100% कैंडिडेट के लिए निशुल्क"
        )
    with col2:
        st.image(
            "https://images.pexels.com/photos/1181395/pexels-photo-1181395.jpeg",
            caption="Grow Your Career",
            width=300,
        )

    st.markdown("---")
    st.markdown("### अभी अपनी एप्लिकेशन शुरू करें")

    if st.button("📝 फुल एप्लिकेशन फॉर्म खोलें"):
        st.session_state["crw_menu"] = "📝 Full Application Form"
        st.experimental_rerun()


def render_portal():
    if "crw_menu" not in st.session_state:
        st.session_state["crw_menu"] = "📢 Overview"

    st.title("👥 Candidate Registration Portal")

    menu = st.sidebar.radio(
        "Menu",
        ["📢 Overview", "📝 Full Application Form"],
        key="crw_menu",
    )

    if menu == "📢 Overview":
        landing_section()
    elif menu == "📝 Full Application Form":
        render_wizard()


# ENTRY POINT
if __name__ == "__main__":
    #st.write("DEBUG: main block")  # <- इस line से पहले कुछ नहीं

    render_portal()
