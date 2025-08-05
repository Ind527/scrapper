import streamlit as st
import pandas as pd
import os
from datetime import datetime
from email_validator import EmailValidator
from data_manager import DataManager
from web_scraper import TurmericImporterScraper
from simple_scraper import SimpleTurmericScraper
from multi_source_scraper import MultiSourceTurmericScraper
import logging
import threading

# Initialize session state
if 'companies' not in st.session_state:
    st.session_state.companies = []
if 'current_company' not in st.session_state:
    st.session_state.current_company = {
        'name': '',
        'email': '',
        'phone': '',
        'address': '',
        'country': '',
        'contact_person': '',
        'website': ''
    }
if 'validation_results' not in st.session_state:
    st.session_state.validation_results = {}
if 'scraping_in_progress' not in st.session_state:
    st.session_state.scraping_in_progress = False
if 'scraping_results' not in st.session_state:
    st.session_state.scraping_results = []

# Initialize components
email_validator = EmailValidator()
data_manager = DataManager()

def main():
    st.title("🌿 Turmeric Importer Data Management Tool")
    st.markdown("---")
    
    # Sidebar for navigation
    st.sidebar.title("Navigation")
    page = st.sidebar.selectbox(
        "Choose a page:",
        ["Data Entry", "Web Scraper", "View & Edit Data", "Export Data", "Statistics"]
    )
    
    if page == "Data Entry":
        data_entry_page()
    elif page == "Web Scraper":
        web_scraper_page()
    elif page == "View & Edit Data":
        view_edit_page()
    elif page == "Export Data":
        export_page()
    elif page == "Statistics":
        statistics_page()

def data_entry_page():
    st.header("📝 Add New Company")
    
    # Create form for data entry
    with st.form("company_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        
        with col1:
            company_name = st.text_input("Company Name*", value=st.session_state.current_company['name'])
            email = st.text_input("Email Address*", value=st.session_state.current_company['email'])
            phone = st.text_input("Phone Number", value=st.session_state.current_company['phone'])
            website = st.text_input("Website", value=st.session_state.current_company['website'])
        
        with col2:
            contact_person = st.text_input("Contact Person", value=st.session_state.current_company['contact_person'])
            country = st.text_input("Country", value=st.session_state.current_company['country'])
            address = st.text_area("Address", value=st.session_state.current_company['address'])
        
        # Email validation options
        st.subheader("Email Validation Settings")
        validate_syntax = st.checkbox("Syntax Check", value=True)
        validate_mx = st.checkbox("MX Record Check", value=True)
        validate_smtp = st.checkbox("SMTP Ping Check (Optional)", value=False)
        
        submitted = st.form_submit_button("Add Company", type="primary")
        
        if submitted:
            if company_name and email:
                # Validate email
                validation_result = perform_email_validation(
                    email, validate_syntax, validate_mx, validate_smtp
                )
                
                if validation_result['is_valid'] or st.checkbox("Add anyway (override validation)", key="override"):
                    company_data = {
                        'name': company_name,
                        'email': email,
                        'phone': phone,
                        'address': address,
                        'country': country,
                        'contact_person': contact_person,
                        'website': website,
                        'added_date': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        'email_valid': validation_result['is_valid'],
                        'validation_details': validation_result['details']
                    }
                    
                    st.session_state.companies.append(company_data)
                    st.success(f"✅ Company '{company_name}' added successfully!")
                    
                    # Reset form
                    st.session_state.current_company = {
                        'name': '', 'email': '', 'phone': '', 'address': '',
                        'country': '', 'contact_person': '', 'website': ''
                    }
                    st.rerun()
                else:
                    st.error("❌ Email validation failed. Please check the email address or use override option.")
            else:
                st.error("❌ Company name and email are required fields.")

def perform_email_validation(email, check_syntax, check_mx, check_smtp):
    """Perform email validation based on selected options"""
    with st.spinner("🔍 Validating email..."):
        result = {
            'is_valid': True,
            'details': {}
        }
        
        # Progress tracking
        progress_container = st.container()
        
        if check_syntax:
            progress_container.info("🔍 Checking email syntax...")
            syntax_valid = email_validator.validate_syntax(email)
            result['details']['syntax'] = syntax_valid
            if not syntax_valid:
                result['is_valid'] = False
                progress_container.error("❌ Invalid email syntax")
                return result
            else:
                progress_container.success("✅ Email syntax is valid")
        
        if check_mx:
            progress_container.info("🔍 Checking MX records...")
            mx_valid = email_validator.validate_mx_record(email)
            result['details']['mx_record'] = mx_valid
            if not mx_valid:
                result['is_valid'] = False
                progress_container.error("❌ No valid MX records found")
                return result
            else:
                progress_container.success("✅ MX records found")
        
        if check_smtp:
            progress_container.info("🔍 Performing SMTP ping...")
            smtp_valid = email_validator.validate_smtp(email)
            result['details']['smtp'] = smtp_valid
            if not smtp_valid:
                result['is_valid'] = False
                progress_container.error("❌ SMTP validation failed")
            else:
                progress_container.success("✅ SMTP validation passed")
    
    return result

def web_scraper_page():
    st.header("🌐 Web Scraper - Importir Kunyit")
    
    st.markdown("""
    Bot scraper ini akan mengumpulkan data importir kunyit dari situs TradeKey dan situs legal lainnya.
    Semua email akan divalidasi dengan 3 tingkat: syntax check, domain MX check, dan SMTP ping (opsional).
    """)
    
    # Pengaturan scraping
    st.subheader("⚙️ Pengaturan Scraping")
    
    col1, col2 = st.columns(2)
    
    with col1:
        max_pages = st.number_input(
            "Maksimal halaman yang di-scrape", 
            min_value=1, 
            max_value=100, 
            value=50,
            help="Semakin banyak halaman, semakin lama prosesnya"
        )
        
        keyword = st.text_input(
            "Kata kunci pencarian", 
            value="turmeric",
            help="Kata kunci untuk mencari importir"
        )
        
        delay_min = st.number_input("Delay minimum (detik)", min_value=1, max_value=10, value=2)
        delay_max = st.number_input("Delay maksimum (detik)", min_value=2, max_value=15, value=4)
    
    with col2:
        st.subheader("🔍 Pengaturan Validasi Email")
        validate_syntax = st.checkbox("Syntax Check", value=True, help="Periksa format email")
        validate_mx = st.checkbox("MX Record Check", value=True, help="Periksa domain email")
        validate_smtp = st.checkbox("SMTP Ping Check", value=False, help="Periksa server email (lambat)")
        
        auto_save = st.checkbox("Auto-save hasil valid", value=True, help="Simpan otomatis perusahaan dengan email valid")
        
        # Mode scraper
        scraper_mode = st.selectbox(
            "Mode Scraper",
            ["Research-Based Data (Recommended)", "Sample Data (Testing)", "TradeKey Real Scraping"],
            help="Research-Based: Data asli berdasarkan riset importir kunyit, Sample Data untuk testing, TradeKey untuk scraping langsung"
        )
    
    # Status scraping
    if st.session_state.scraping_in_progress:
        st.warning("🔄 Scraping sedang berjalan... Harap tunggu.")
        
        if st.button("❌ Hentikan Scraping"):
            st.session_state.scraping_in_progress = False
            st.success("Scraping dihentikan")
            st.rerun()
    
    else:
        # Tombol mulai scraping
        if st.button("🚀 Mulai Scraping", type="primary", disabled=st.session_state.scraping_in_progress):
            start_scraping(max_pages, keyword, (delay_min, delay_max), 
                         validate_syntax, validate_mx, validate_smtp, auto_save, scraper_mode)
    
    # Tampilkan hasil scraping jika ada
    if st.session_state.scraping_results:
        display_scraping_results()

def start_scraping(max_pages, keyword, delay_range, validate_syntax, validate_mx, validate_smtp, auto_save, scraper_mode):
    """Mulai proses scraping"""
    
    st.session_state.scraping_in_progress = True
    st.session_state.scraping_results = []
    
    # Container untuk progress
    progress_container = st.container()
    progress_bar = progress_container.progress(0)
    status_text = progress_container.empty()
    results_container = progress_container.empty()
    
    try:
        if scraper_mode == "Research-Based Data (Recommended)":
            # Mode research-based data (data asli berdasarkan riset)
            status_text.info("🔬 Mode Research-Based: Menggunakan data asli berdasarkan riset...")
            progress_bar.progress(10)
            
            # Import the final comprehensive scraper
            try:
                from final_comprehensive_scraper import FinalComprehensiveScraper
                
                with st.spinner("Mempersiapkan comprehensive multi-source scraper..."):
                    comprehensive_scraper = FinalComprehensiveScraper()
                    # Set target based on max_pages for demo
                    comprehensive_scraper.target_emails = min(max_pages * 15, 100)
                    
                status_text.info("📊 Mengumpulkan data importir kunyit dari 10 sumber...")
                progress_bar.progress(30)
                
                # Run comprehensive scraping
                with st.spinner("Scraping dari 10 sumber: Gulfood, Spices Board, Alibaba, IndiaMART, dll..."):
                    comprehensive_scraper.run()
                
                # Convert to expected format
                companies = []
                for company_data in comprehensive_scraper.companies:
                    companies.append({
                        'name': company_data['Nama'],
                        'email': company_data['Email'],
                        'phone': company_data['Telepon'],
                        'address': '',
                        'country': company_data['Negara'],
                        'contact_person': '',
                        'website': company_data['Website'],
                        'timestamp': datetime.now().isoformat(),
                        'validated': True
                    })
                    
                valid_companies = companies  # Already validated
                
            except ImportError:
                st.error("Comprehensive scraper tidak ditemukan. Menggunakan fallback scraper...")
                multi_scraper = MultiSourceTurmericScraper()
                multi_scraper.run()
                companies = multi_scraper.companies
                valid_companies = companies
            
            status_text.success(f"✅ Berhasil mengumpulkan {len(valid_companies)} perusahaan valid")
            progress_bar.progress(80)
            
        elif scraper_mode == "Sample Data (Testing)":
            # Mode testing dengan sample data
            status_text.info("🧪 Mode Testing: Menggunakan sample data...")
            progress_bar.progress(10)
            
            with st.spinner("Membuat sample data..."):
                simple_scraper = SimpleTurmericScraper()
                
            status_text.info("📥 Menggenerate sample data importir kunyit...")
            progress_bar.progress(30)
            
            # Generate sample data
            companies = simple_scraper.scrape_sample_data(min(max_pages, 10))
            
            status_text.success(f"✅ Berhasil generate {len(companies)} sample perusahaan")
            progress_bar.progress(60)
            
            # Validasi sederhana
            status_text.info("🔍 Memvalidasi email (mode sederhana)...")
            valid_companies = simple_scraper.filter_valid_emails(companies)
            progress_bar.progress(80)
            
        else:
            # Mode real scraping
            status_text.info("🌐 Mode Real: Scraping dari TradeKey...")
            progress_bar.progress(10)
            
            with st.spinner("Mempersiapkan scraper..."):
                scraper = TurmericImporterScraper(delay_range=delay_range)
            
            status_text.info(f"🔍 Memulai scraping {max_pages} halaman untuk '{keyword}'...")
            
            # Phase 1: Scraping
            status_text.info("📥 Mengumpulkan data dari TradeKey...")
            progress_bar.progress(20)
            
            companies = scraper.scrape_tradekey_buyers(max_pages=max_pages, keyword=keyword)
            
            if not companies:
                status_text.error("❌ Tidak ditemukan data perusahaan")
                st.session_state.scraping_in_progress = False
                return
            
            status_text.success(f"✅ Ditemukan {len(companies)} perusahaan")
            progress_bar.progress(50)
            
            # Phase 2: Email Validation
            status_text.info("🔍 Memvalidasi email...")
            
            valid_companies = scraper.validate_scraped_emails(
                companies, validate_syntax, validate_mx, validate_smtp
            )
            
            progress_bar.progress(80)
        
        # Phase 3: Simpan hasil
        if auto_save and valid_companies:
            status_text.info("💾 Menyimpan hasil...")
            
            for company in valid_companies:
                company['added_date'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                st.session_state.companies.append(company)
            
            # Simpan ke CSV
            df = pd.DataFrame(valid_companies)
            filename = f"importir_kunyit_valid_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            df.to_csv(filename, index=False, encoding='utf-8')
            
            status_text.success(f"💾 Data tersimpan ke {filename}")
        
        progress_bar.progress(100)
        
        # Simpan hasil ke session state
        st.session_state.scraping_results = {
            'total_scraped': len(companies),
            'valid_emails': len(valid_companies),
            'companies': valid_companies,
            'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'keyword': keyword,
            'max_pages': max_pages,
            'scraper_mode': scraper_mode
        }
        
        # Bersihkan scraper jika ada
        if scraper_mode != "Sample Data (Testing)" and 'scraper' in locals():
            scraper.close()
        
        status_text.success(f"🎉 Scraping selesai! Ditemukan {len(valid_companies)} perusahaan dengan email valid dari {len(companies)} total.")
        
    except Exception as e:
        status_text.error(f"❌ Error dalam scraping: {str(e)}")
        logging.error(f"Scraping error: {str(e)}")
    
    finally:
        st.session_state.scraping_in_progress = False
        st.rerun()

def display_scraping_results():
    """Tampilkan hasil scraping"""
    
    results = st.session_state.scraping_results
    
    st.subheader("📊 Hasil Scraping")
    
    # Metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Di-scrape", results['total_scraped'])
    
    with col2:
        st.metric("Email Valid", results['valid_emails'])
    
    with col3:
        if results['total_scraped'] > 0:
            rate = (results['valid_emails'] / results['total_scraped']) * 100
            st.metric("Success Rate", f"{rate:.1f}%")
    
    with col4:
        st.metric("Waktu", results['timestamp'])
    
    # Tabel hasil
    if results['companies']:
        st.subheader("📋 Data Perusahaan dengan Email Valid")
        
        df = pd.DataFrame(results['companies'])
        display_columns = ['name', 'email', 'phone', 'country', 'contact_person', 'source']
        
        # Filter kolom yang ada
        available_columns = [col for col in display_columns if col in df.columns]
        
        st.dataframe(
            df[available_columns],
            use_container_width=True,
            column_config={
                "email": st.column_config.TextColumn("Email", width="medium"),
                "name": st.column_config.TextColumn("Nama Perusahaan", width="large")
            }
        )
        
        # Tombol download
        csv_data = df.to_csv(index=False, encoding='utf-8')
        filename = f"importir_kunyit_valid_{results['timestamp'].replace(':', '-').replace(' ', '_')}.csv"
        
        st.download_button(
            label="📥 Download CSV",
            data=csv_data,
            file_name=filename,
            mime='text/csv',
            type="secondary"
        )
        
        # Tombol tambahkan ke database utama
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("➕ Tambahkan ke Database Utama"):
                added_count = 0
                for company in results['companies']:
                    # Cek duplikat berdasarkan email
                    existing_emails = [c.get('email', '') for c in st.session_state.companies]
                    if company['email'] not in existing_emails:
                        company['added_date'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        st.session_state.companies.append(company)
                        added_count += 1
                
                if added_count > 0:
                    st.success(f"✅ {added_count} perusahaan baru ditambahkan ke database utama")
                else:
                    st.info("ℹ️ Semua perusahaan sudah ada di database utama")
                
                st.rerun()
        
        with col2:
            if st.button("🗑️ Hapus Hasil Scraping"):
                st.session_state.scraping_results = []
                st.success("✅ Hasil scraping dihapus")
                st.rerun()
    
    else:
        st.info("Tidak ada perusahaan dengan email valid ditemukan")

def view_edit_page():
    st.header("👀 View & Edit Company Data")
    
    if not st.session_state.companies:
        st.info("📝 No companies added yet. Go to 'Data Entry' to add companies.")
        return
    
    # Display companies in a table
    df = pd.DataFrame(st.session_state.companies)
    
    # Filter options
    col1, col2, col3 = st.columns(3)
    with col1:
        filter_valid = st.selectbox("Filter by Email Status", ["All", "Valid Only", "Invalid Only"])
    with col2:
        search_term = st.text_input("Search Companies", placeholder="Enter company name or email")
    with col3:
        country_filter = st.selectbox("Filter by Country", ["All"] + list(df['country'].unique()) if not df.empty else ["All"])
    
    # Apply filters
    filtered_df = df.copy()
    
    if filter_valid == "Valid Only":
        filtered_df = filtered_df[filtered_df['email_valid'] == True]
    elif filter_valid == "Invalid Only":
        filtered_df = filtered_df[filtered_df['email_valid'] == False]
    
    if search_term:
        filtered_df = filtered_df[
            filtered_df['name'].str.contains(search_term, case=False, na=False) |
            filtered_df['email'].str.contains(search_term, case=False, na=False)
        ]
    
    if country_filter != "All":
        filtered_df = filtered_df[filtered_df['country'] == country_filter]
    
    # Display filtered results
    st.write(f"📊 Showing {len(filtered_df)} of {len(df)} companies")
    
    if not filtered_df.empty:
        # Display table
        display_columns = ['name', 'email', 'phone', 'country', 'contact_person', 'email_valid', 'added_date']
        st.dataframe(
            filtered_df[display_columns],
            use_container_width=True,
            column_config={
                "email_valid": st.column_config.CheckboxColumn("Email Valid"),
                "added_date": st.column_config.DatetimeColumn("Added Date")
            }
        )
        
        # Edit/Delete options
        st.subheader("✏️ Edit or Delete Companies")
        
        selected_company = st.selectbox(
            "Select company to edit/delete:",
            options=range(len(filtered_df)),
            format_func=lambda x: f"{filtered_df.iloc[x]['name']} ({filtered_df.iloc[x]['email']})"
        )
        
        if selected_company is not None:
            company_data = filtered_df.iloc[selected_company]
            original_index = df[df['email'] == company_data['email']].index[0]
            
            col1, col2 = st.columns(2)
            
            with col1:
                if st.button("✏️ Edit Company", type="secondary"):
                    edit_company_modal(original_index, company_data)
            
            with col2:
                if st.button("🗑️ Delete Company", type="secondary"):
                    st.session_state.companies.pop(original_index)
                    st.success("✅ Company deleted successfully!")
                    st.rerun()

def edit_company_modal(index, company_data):
    """Edit company information"""
    st.subheader(f"✏️ Edit: {company_data['name']}")
    
    with st.form("edit_form"):
        col1, col2 = st.columns(2)
        
        with col1:
            new_name = st.text_input("Company Name", value=company_data['name'])
            new_email = st.text_input("Email Address", value=company_data['email'])
            new_phone = st.text_input("Phone Number", value=company_data.get('phone', ''))
            new_website = st.text_input("Website", value=company_data.get('website', ''))
        
        with col2:
            new_contact = st.text_input("Contact Person", value=company_data.get('contact_person', ''))
            new_country = st.text_input("Country", value=company_data.get('country', ''))
            new_address = st.text_area("Address", value=company_data.get('address', ''))
        
        if st.form_submit_button("💾 Save Changes", type="primary"):
            # Update company data
            st.session_state.companies[index].update({
                'name': new_name,
                'email': new_email,
                'phone': new_phone,
                'address': new_address,
                'country': new_country,
                'contact_person': new_contact,
                'website': new_website,
                'modified_date': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            })
            
            st.success("✅ Company updated successfully!")
            st.rerun()

def export_page():
    st.header("📤 Export Data")
    
    if not st.session_state.companies:
        st.info("📝 No companies to export. Add companies first.")
        return
    
    df = pd.DataFrame(st.session_state.companies)
    
    # Export options
    col1, col2 = st.columns(2)
    
    with col1:
        export_valid_only = st.checkbox("Export only companies with valid emails", value=True)
        include_validation_details = st.checkbox("Include validation details", value=False)
    
    with col2:
        custom_filename = st.text_input("Custom filename (optional)", placeholder="importir_kunyit_valid")
        if not custom_filename:
            custom_filename = "importir_kunyit_valid"
    
    # Prepare data for export
    export_df = df.copy()
    
    if export_valid_only:
        export_df = export_df[export_df['email_valid'] == True]
        st.info(f"📊 {len(export_df)} companies with valid emails will be exported")
    else:
        st.info(f"📊 All {len(export_df)} companies will be exported")
    
    if not include_validation_details:
        export_df = export_df.drop(columns=['validation_details'], errors='ignore')
    
    # Preview export data
    st.subheader("📋 Preview Export Data")
    st.dataframe(export_df, use_container_width=True)
    
    # Export button
    if st.button("📤 Export to CSV", type="primary"):
        filename = f"{custom_filename}.csv"
        
        try:
            # Save to CSV
            export_df.to_csv(filename, index=False, encoding='utf-8')
            
            # Provide download link
            with open(filename, 'rb') as f:
                st.download_button(
                    label="⬇️ Download CSV File",
                    data=f.read(),
                    file_name=filename,
                    mime='text/csv',
                    type="primary"
                )
            
            st.success(f"✅ Data exported successfully to {filename}")
            st.info(f"📊 Total records exported: {len(export_df)}")
            
        except Exception as e:
            st.error(f"❌ Error exporting data: {str(e)}")

def statistics_page():
    st.header("📊 Statistics & Analytics")
    
    if not st.session_state.companies:
        st.info("📝 No data available for statistics. Add companies first.")
        return
    
    df = pd.DataFrame(st.session_state.companies)
    
    # Overall statistics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Companies", len(df))
    
    with col2:
        valid_emails = len(df[df['email_valid'] == True])
        st.metric("Valid Emails", valid_emails)
    
    with col3:
        invalid_emails = len(df[df['email_valid'] == False])
        st.metric("Invalid Emails", invalid_emails)
    
    with col4:
        if len(df) > 0:
            validation_rate = (valid_emails / len(df)) * 100
            st.metric("Validation Rate", f"{validation_rate:.1f}%")
    
    # Charts and detailed statistics
    if len(df) > 0:
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("📈 Email Validation Status")
            validation_counts = df['email_valid'].value_counts()
            st.bar_chart(validation_counts)
        
        with col2:
            st.subheader("🌍 Companies by Country")
            if 'country' in df.columns and not df['country'].isna().all():
                country_counts = df['country'].value_counts().head(10)
                st.bar_chart(country_counts)
            else:
                st.info("No country data available")
        
        # Recent additions
        st.subheader("🕒 Recent Additions")
        recent_df = df.sort_values('added_date', ascending=False).head(5)
        st.dataframe(
            recent_df[['name', 'email', 'country', 'email_valid', 'added_date']],
            use_container_width=True
        )

if __name__ == "__main__":
    main()
