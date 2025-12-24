# ====================================================
# JOB MATCHING SYSTEM - STREAMLIT VERSION
# Converted from Google Colab
# ====================================================

import streamlit as st
import pandas as pd
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from rapidfuzz import fuzz
from datetime import datetime
import json

# ====================================================
# PAGE CONFIG
# ====================================================
st.set_page_config(
    page_title="Job Matching System",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ====================================================
# GOOGLE SHEETS CONNECTION
# ====================================================
@st.cache_resource
def init_google_sheets():
    """Initialize Google Sheets connection"""
    try:
        scope = [
            'https://spreadsheets.google.com/feeds',
            'https://www.googleapis.com/auth/drive'
        ]
        
        # Load credentials from file
        creds = ServiceAccountCredentials.from_json_keyfile_name(
            'credentials.json', 
            scope
        )
        
        client = gspread.authorize(creds)
        return client
    except Exception as e:
        st.error(f"❌ Error connecting to Google Sheets: {str(e)}")
        return None

# ====================================================
# DATA LOADING FUNCTIONS
# ====================================================
@st.cache_data(ttl=300)  # Cache for 5 minutes
def load_sheet_data(sheet_id, gid):
    """Load data from Google Sheets via CSV export"""
    try:
        url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid={gid}"
        df = pd.read_csv(url)
        return df
    except Exception as e:
        st.error(f"Error loading data: {str(e)}")
        return pd.DataFrame()

def load_all_data():
    """Load all sheets data"""
    sheet_id = "1rpuXdpfwjy0BQcaZcn0Acbh-Se6L3PvyNGiNu4NLcPA"
    
    # GIDs for each sheet
    gid_candidates = "1282014632"
    gid_cid = "0"
    gid_sheet4 = "526795080"
    
    # Load data
    df_candidates = load_sheet_data(sheet_id, gid_candidates)
    df_cid = load_sheet_data(sheet_id, gid_cid)
    df_sheet4 = load_sheet_data(sheet_id, gid_sheet4)
    
    # Merge company data
    df_companies = pd.merge(df_cid, df_sheet4, on="CID", how="outer")
    
    return df_candidates, df_companies, sheet_id

# ====================================================
# MATCHING ALGORITHM (From Colab)
# ====================================================
def calculate_field_match(val1, val2):
    """Calculate match percentage between two values"""
    if pd.isna(val1) or pd.isna(val2):
        return 0
    
    try:
        # Try numeric comparison
        v1 = float(val1)
        v2 = float(val2)
        if max(v1, v2) > 0:
            diff_pct = abs(v1 - v2) / max(v1, v2)
            if diff_pct <= 0.3:
                return int(100 - (diff_pct * 100))
        return 0
    except:
        # String comparison using fuzzy matching
        return fuzz.token_sort_ratio(str(val1).lower().strip(), str(val2).lower().strip())

def match_candidate_to_companies(candidate_row, companies_df):
    """Match one candidate to all companies"""
    matches = []
    
    for _, company_row in companies_df.iterrows():
        critical_score = 0
        
        # Job Title (40%)
        job_prefs = [
            candidate_row.get('Job Pref 1', candidate_row.get('Job Preference 1')),
            candidate_row.get('Job Pref 2', candidate_row.get('Job Preference 2')),
            candidate_row.get('Job Pref 3', candidate_row.get('Job Preference 3'))
        ]
        
        job_title_match = 0
        for jp in job_prefs:
            if pd.notna(jp):
                match_score = calculate_field_match(jp, company_row.get('Job Title'))
                if match_score > job_title_match:
                    job_title_match = match_score
        
        if job_title_match > 50:
            critical_score += job_title_match * 0.4
        
        # Location (30%)
        location_match = max(
            calculate_field_match(candidate_row.get('Preferred Location'), company_row.get('City')),
            calculate_field_match(candidate_row.get('Current City'), company_row.get('City'))
        )
        if location_match > 50:
            critical_score += location_match * 0.3
        
        # Salary (30%)
        salary_match = calculate_field_match(
            candidate_row.get('Expected Salary'),
            company_row.get('Salary')
        )
        if salary_match > 50:
            critical_score += salary_match * 0.3
        
        # Optional fields bonus (20%)
        optional_scores = []
        
        skills = calculate_field_match(
            candidate_row.get('Technical Skills'),
            company_row.get('Skills Required')
        )
        if skills > 50:
            optional_scores.append(skills)
        
        edu = calculate_field_match(
            candidate_row.get('Graduation Degree'),
            company_row.get('Education Required')
        )
        if edu > 50:
            optional_scores.append(edu)
        
        exp = calculate_field_match(
            candidate_row.get('Experience Years'),
            company_row.get('Experience Required')
        )
        if exp > 50:
            optional_scores.append(exp)
        
        if optional_scores:
            avg_optional = sum(optional_scores) / len(optional_scores)
            total_score = int(critical_score + (avg_optional * 0.2))
        else:
            total_score = int(critical_score)
        
        # Threshold: 40%
        if total_score >= 40:
            matches.append({
                'Candidate ID': candidate_row.get('Candidate ID'),
                'Full Name': candidate_row.get('Full Name'),
                'Company Name': company_row.get('Company Name_y', company_row.get('Company Name_x', company_row.get('Company Name'))),
                'CID': company_row.get('CID'),
                'Job Title': company_row.get('Job Title'),
                'Match Score': total_score,
                'Industry': company_row.get('Industry', 'N/A'),
                'Contact': company_row.get('Contact Person', 'N/A'),
                'Phone': company_row.get('Contact Number_y', company_row.get('Contact Number_x', 'N/A')),
                'Salary': company_row.get('Salary', 'N/A')
            })
    
    return sorted(matches, key=lambda x: x['Match Score'], reverse=True)[:5]

def run_matching(candidates_df, companies_df):
    """Run matching for all candidates"""
    all_matches = []
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    total = len(candidates_df)
    for idx, (_, candidate) in enumerate(candidates_df.iterrows()):
        matches = match_candidate_to_companies(candidate, companies_df)
        all_matches.extend(matches)
        
        # Update progress
        progress = (idx + 1) / total
        progress_bar.progress(progress)
        status_text.text(f"Processing: {idx + 1}/{total} candidates...")
    
    progress_bar.empty()
    status_text.empty()
    
    return pd.DataFrame(all_matches)

# ====================================================
# EXPORT FUNCTIONS
# ====================================================
def get_existing_records(gc, sheet_id):
    """Get existing interview records"""
    try:
        sh = gc.open_by_key(sheet_id)
        interview_sheet = sh.worksheet("Interview_Records")
        existing_data = interview_sheet.get_all_values()
        
        existing_ids = [row[0] for row in existing_data[1:] if len(row) > 0]
        scheduled_pairs = set((row[2], row[5]) for row in existing_data[1:] if len(row) >= 6)
        
        return existing_ids, scheduled_pairs, interview_sheet
    except Exception as e:
        st.error(f"Error accessing Interview_Records sheet: {str(e)}")
        return [], set(), None

def generate_record_id(existing_ids):
    """Generate new interview record ID"""
    if len(existing_ids) == 0:
        return "IR001"
    numbers = [int(rid[2:]) for rid in existing_ids if isinstance(rid, str) and rid.startswith("IR") and len(rid) > 2]
    if len(numbers) == 0:
        return "IR001"
    return f"IR{max(numbers) + 1:03d}"

def create_record_row(match, record_id):
    """Create interview record row"""
    timestamp = datetime.now().strftime("%d-%b-%Y %H:%M:%S")
    return [
        record_id,
        datetime.now().strftime("%d-%b-%Y"),
        str(match['Candidate ID']),
        str(match['Full Name']),
        str(match['Company Name']),
        str(match['CID']),
        str(match['Job Title']),
        f"{match['Match Score']}%",
        "Matched",
        "", "", "",
        "Pending",
        "", "", "",
        timestamp,
        "System"
    ]

def export_to_interview_sheet(gc, sheet_id, matches):
    """Export selected matches to Interview_Records sheet"""
    try:
        existing_ids, scheduled_pairs, interview_sheet = get_existing_records(gc, sheet_id)
        
        if interview_sheet is None:
            return False, "Could not access Interview_Records sheet"
        
        records_to_insert = []
        added_count = 0
        skipped_count = 0
        
        for match in matches:
            pair = (str(match['Candidate ID']), str(match['CID']))
            
            if pair in scheduled_pairs:
                skipped_count += 1
                continue
            
            record_id = generate_record_id(existing_ids)
            existing_ids.append(record_id)
            records_to_insert.append(create_record_row(match, record_id))
            added_count += 1
        
        if len(records_to_insert) > 0:
            interview_sheet.append_rows(records_to_insert, value_input_option='USER_ENTERED')
            
            message = f"Successfully added {added_count} records!"
            if skipped_count > 0:
                message += f" (Skipped {skipped_count} duplicates)"
            
            return True, message
        else:
            return False, "No new records to add (all duplicates)"
    
    except Exception as e:
        return False, f"Error: {str(e)}"
# ====================================================
# STREAMLIT UI - MAIN APP
# ====================================================

def main():
    # Initialize Google Sheets client
    gc = init_google_sheets()
    
    # Sidebar
    st.sidebar.title("🎯 Job Matching System")
    st.sidebar.markdown("---")
    
    page = st.sidebar.radio(
        "Navigation",
        ["🏠 Dashboard", "👥 Filter Candidates", "🏢 Filter Companies", "🔍 Match & Export"]
    )
    
    st.sidebar.markdown("---")
    st.sidebar.info("**Developed for Placement Agency**\n\nPowered by Google Sheets & Streamlit")
    
    # Load data
    df_candidates, df_companies, sheet_id = load_all_data()
    
    # Initialize session state for filtered data
    if 'filtered_candidates' not in st.session_state:
        st.session_state['filtered_candidates'] = df_candidates.copy()
    
    if 'filtered_companies' not in st.session_state:
        st.session_state['filtered_companies'] = df_companies.copy()
    
    # ====================================================
    # PAGE 1: DASHBOARD
    # ====================================================
    if page == "🏠 Dashboard":
        st.title("📊 Dashboard")
        st.markdown("### Welcome to Job Matching System")
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Candidates", len(df_candidates))
        
        with col2:
            st.metric("Total Companies", len(df_companies['CID'].dropna().unique()))
        
        with col3:
            st.metric("Total Vacancies", len(df_companies))
        
        with col4:
            filtered_count = len(st.session_state['filtered_candidates'])
            st.metric("Filtered Candidates", filtered_count)
        
        st.markdown("---")
        
        # Quick stats
        st.subheader("📈 Quick Statistics")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("**Top Job Preferences:**")
            if 'Job Pref 1' in df_candidates.columns:
                top_jobs = df_candidates['Job Pref 1'].value_counts().head(5)
                st.dataframe(top_jobs, use_container_width=True)
        
        with col2:
            st.markdown("**Top Industries:**")
            if 'Industry' in df_companies.columns:
                top_industries = df_companies['Industry'].value_counts().head(5)
                st.dataframe(top_industries, use_container_width=True)
    
    # ====================================================
    # PAGE 2: FILTER CANDIDATES
    # ====================================================
    elif page == "👥 Filter Candidates":
        st.title("👥 Filter Candidates")
        
        st.markdown("### Apply Filters")
        
        # Create filter form
        with st.form("candidate_filters"):
            col1, col2, col3 = st.columns(3)
            
            filters = {}
            
            with col1:
                if 'Gender' in df_candidates.columns:
                    gender_options = ['All'] + sorted(df_candidates['Gender'].dropna().unique().tolist())
                    filters['Gender'] = st.selectbox("Gender", gender_options)
            
            with col2:
                if 'Current City' in df_candidates.columns:
                    city_options = ['All'] + sorted(df_candidates['Current City'].dropna().unique().tolist())
                    filters['City'] = st.selectbox("Current City", city_options)
            
            with col3:
                if 'Job Pref 1' in df_candidates.columns:
                    job_options = ['All'] + sorted(df_candidates['Job Pref 1'].dropna().unique().tolist())
                    filters['Job'] = st.selectbox("Job Preference", job_options)
            
            col4, col5, col6 = st.columns(3)
            
            with col4:
                if 'Graduation Degree' in df_candidates.columns:
                    edu_options = ['All'] + sorted(df_candidates['Graduation Degree'].dropna().unique().tolist())
                    filters['Education'] = st.selectbox("Education", edu_options)
            
            with col5:
                if 'Experience Years' in df_candidates.columns:
                    exp_options = ['All'] + sorted(df_candidates['Experience Years'].dropna().astype(str).unique().tolist())
                    filters['Experience'] = st.selectbox("Experience", exp_options)
            
            with col6:
                if 'Preferred Location' in df_candidates.columns:
                    loc_options = ['All'] + sorted(df_candidates['Preferred Location'].dropna().unique().tolist())
                    filters['Location'] = st.selectbox("Preferred Location", loc_options)
            
            submitted = st.form_submit_button("🔍 Apply Filters", use_container_width=True)
        
        if submitted:
            filtered_df = df_candidates.copy()
            
            # Apply filters
            if filters.get('Gender') and filters['Gender'] != 'All':
                filtered_df = filtered_df[filtered_df['Gender'] == filters['Gender']]
            
            if filters.get('City') and filters['City'] != 'All':
                filtered_df = filtered_df[filtered_df['Current City'] == filters['City']]
            
            if filters.get('Job') and filters['Job'] != 'All':
                filtered_df = filtered_df[filtered_df['Job Pref 1'] == filters['Job']]
            
            if filters.get('Education') and filters['Education'] != 'All':
                filtered_df = filtered_df[filtered_df['Graduation Degree'] == filters['Education']]
            
            if filters.get('Experience') and filters['Experience'] != 'All':
                filtered_df = filtered_df[filtered_df['Experience Years'].astype(str) == filters['Experience']]
            
            if filters.get('Location') and filters['Location'] != 'All':
                filtered_df = filtered_df[filtered_df['Preferred Location'] == filters['Location']]
            
            st.session_state['filtered_candidates'] = filtered_df
            st.success(f"✅ Filters applied! Found {len(filtered_df)} candidates")
        
        # Display filtered data
        st.markdown("---")
        st.subheader(f"📋 Filtered Candidates ({len(st.session_state['filtered_candidates'])})")
        
        if len(st.session_state['filtered_candidates']) > 0:
            # Select important columns to display
            display_cols = ['Candidate ID', 'Full Name', 'Gender', 'Mobile', 'Current City', 
                          'Job Pref 1', 'Graduation Degree', 'Experience Years', 'Expected Salary']
            display_cols = [col for col in display_cols if col in st.session_state['filtered_candidates'].columns]
            
            st.dataframe(
                st.session_state['filtered_candidates'][display_cols],
                use_container_width=True,
                height=400
            )
        else:
            st.warning("No candidates match the selected filters")
        
        # Reset button
        if st.button("🔄 Reset Filters"):
            st.session_state['filtered_candidates'] = df_candidates.copy()
            st.rerun()
    
    # ====================================================
    # PAGE 3: FILTER COMPANIES
    # ====================================================
    elif page == "🏢 Filter Companies":
        st.title("🏢 Filter Companies / Vacancies")
        
        st.markdown("### Apply Filters")
        
        with st.form("company_filters"):
            col1, col2, col3 = st.columns(3)
            
            filters = {}
            
            with col1:
                if 'Industry' in df_companies.columns:
                    industry_options = ['All'] + sorted(df_companies['Industry'].dropna().unique().tolist())
                    filters['Industry'] = st.selectbox("Industry", industry_options)
            
            with col2:
                if 'City' in df_companies.columns:
                    city_options = ['All'] + sorted(df_companies['City'].dropna().unique().tolist())
                    filters['City'] = st.selectbox("City", city_options)
            
            with col3:
                if 'Job Title' in df_companies.columns:
                    job_options = ['All'] + sorted(df_companies['Job Title'].dropna().unique().tolist())
                    filters['Job'] = st.selectbox("Job Title", job_options)
            
            col4, col5 = st.columns(2)
            
            with col4:
                if 'Salary' in df_companies.columns:
                    filters['Min_Salary'] = st.number_input("Min Salary", min_value=0, value=0, step=1000)
            
            with col5:
                if 'Salary' in df_companies.columns:
                    filters['Max_Salary'] = st.number_input("Max Salary", min_value=0, value=100000, step=1000)
            
            submitted = st.form_submit_button("🔍 Apply Filters", use_container_width=True)
        
        if submitted:
            filtered_df = df_companies.copy()
            
            if filters.get('Industry') and filters['Industry'] != 'All':
                filtered_df = filtered_df[filtered_df['Industry'] == filters['Industry']]
            
            if filters.get('City') and filters['City'] != 'All':
                filtered_df = filtered_df[filtered_df['City'] == filters['City']]
            
            if filters.get('Job') and filters['Job'] != 'All':
                filtered_df = filtered_df[filtered_df['Job Title'] == filters['Job']]
            
            if 'Salary' in filtered_df.columns:
                filtered_df = filtered_df[
                    (pd.to_numeric(filtered_df['Salary'], errors='coerce') >= filters['Min_Salary']) &
                    (pd.to_numeric(filtered_df['Salary'], errors='coerce') <= filters['Max_Salary'])
                ]
            
            st.session_state['filtered_companies'] = filtered_df
            st.success(f"✅ Filters applied! Found {len(filtered_df)} vacancies")
        
        st.markdown("---")
        st.subheader(f"📋 Filtered Vacancies ({len(st.session_state['filtered_companies'])})")
        
        if len(st.session_state['filtered_companies']) > 0:
            display_cols = ['Company Name_y', 'CID', 'Industry', 'City', 'Job Title', 
                          'Salary', 'Skills Required', 'Experience Required', 'Vacancy Count']
            display_cols = [col for col in display_cols if col in st.session_state['filtered_companies'].columns]
            
            st.dataframe(
                st.session_state['filtered_companies'][display_cols],
                use_container_width=True,
                height=400
            )
        else:
            st.warning("No vacancies match the selected filters")
        
        if st.button("🔄 Reset Filters"):
            st.session_state['filtered_companies'] = df_companies.copy()
            st.rerun()
    
    # ====================================================
    # PAGE 4: MATCH & EXPORT
    # ====================================================
    elif page == "🔍 Match & Export":
        st.title("🔍 Job Matching & Export")
        
        st.markdown(f"**Using:** {len(st.session_state['filtered_candidates'])} candidates × "
                   f"{len(st.session_state['filtered_companies'])} vacancies")
        
        if st.button("🎯 Run Matching Algorithm", type="primary", use_container_width=True):
            if len(st.session_state['filtered_candidates']) == 0:
                st.error("❌ No candidates to match! Apply filters first.")
            elif len(st.session_state['filtered_companies']) == 0:
                st.error("❌ No vacancies to match! Apply filters first.")
            else:
                with st.spinner("🔄 Running matching algorithm..."):
                    matched_df = run_matching(
                        st.session_state['filtered_candidates'],
                        st.session_state['filtered_companies']
                    )
                    st.session_state['matches'] = matched_df
        
        if 'matches' in st.session_state and len(st.session_state['matches']) > 0:
            st.success(f"✅ Found {len(st.session_state['matches'])} matches!")
            
            st.markdown("---")
            st.subheader("📊 Match Results")
            
            # Display matches with selection
            matches_df = st.session_state['matches']
            
            # Add selection column
            selected_indices = []
            
            for idx, match in matches_df.iterrows():
                col1, col2, col3 = st.columns([0.1, 0.7, 0.2])
                
                with col1:
                    if st.checkbox("", key=f"select_{idx}"):
                        selected_indices.append(idx)
                
                with col2:
                    st.markdown(f"**{match['Full Name']}** → **{match['Company Name']}**")
                    st.caption(f"Job: {match['Job Title']} | Match Score: **{match['Match Score']}%** | "
                             f"Contact: {match['Contact']} ({match['Phone']})")
                
                with col3:
                    if st.button("Quick Add", key=f"quick_{idx}"):
                        if gc:
                            success, message = export_to_interview_sheet(
                                gc, sheet_id, [match.to_dict()]
                            )
                            if success:
                                st.success(message)
                            else:
                                st.error(message)
                        else:
                            st.error("Google Sheets connection failed")
                
                st.markdown("---")
            
            # Batch export
            if len(selected_indices) > 0:
                st.markdown(f"**Selected: {len(selected_indices)} matches**")
                
                if st.button(f"📤 Export {len(selected_indices)} Selected Matches", type="primary"):
                    if gc:
                        selected_matches = [matches_df.iloc[idx].to_dict() for idx in selected_indices]
                        success, message = export_to_interview_sheet(gc, sheet_id, selected_matches)
                        
                        if success:
                            st.success(message)
                            st.balloons()
                        else:
                            st.error(message)
                    else:
                        st.error("Google Sheets connection failed")

# ====================================================
# RUN APP
# ====================================================
if __name__ == "__main__":
    main()
