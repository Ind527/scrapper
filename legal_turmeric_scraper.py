
#!/usr/bin/env python3
"""
Legal Turmeric Importer Scraper Bot
Scrapes importer data from legal public sources only
"""

import requests
import time
import re
import csv
import logging
from bs4 import BeautifulSoup
import pandas as pd
from datetime import datetime
import dns.resolver
from urllib.parse import urljoin, urlparse
import random

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('legal_scraper.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class LegalTurmericImporterScraper:
    """Bot untuk scraping importir kunyit dari sumber publik yang legal"""
    
    def __init__(self, delay_range=(3, 6)):
        self.delay_range = delay_range
        self.session = requests.Session()
        self.scraped_companies = []
        self.verified_companies = []
        
        # Headers untuk menyerupai browser real
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none'
        }
        self.session.headers.update(self.headers)
        
        # Legal public sources
        self.legal_sources = [
            {
                'name': 'Gulfood Exhibitors',
                'url': 'https://www.gulfood.com/exhibitor-list',
                'type': 'exhibitor_list'
            },
            {
                'name': 'Spices Board India',
                'url': 'http://www.indianspices.com/',
                'type': 'spices_board'
            }
        ]
    
    def add_delay(self):
        """Tambahkan delay random untuk menghindari rate limiting"""
        delay = random.uniform(self.delay_range[0], self.delay_range[1])
        logger.info(f"Delay {delay:.1f} detik...")
        time.sleep(delay)
    
    def validate_email_format(self, email):
        """Validasi format email dengan regex"""
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return re.match(email_pattern, email.strip()) is not None
    
    def validate_mx_record(self, email):
        """Validasi MX record untuk domain email"""
        try:
            domain = email.split('@')[1]
            mx_records = dns.resolver.resolve(domain, 'MX')
            return len(mx_records) > 0
        except Exception as e:
            logger.debug(f"MX validation failed for {email}: {str(e)}")
            return False
    
    def is_business_email(self, email):
        """Cek apakah email menggunakan domain bisnis (bukan Gmail/Yahoo)"""
        email = email.lower()
        public_domains = [
            'gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com', 
            'aol.com', 'icloud.com', 'live.com', 'msn.com',
            'ymail.com', 'rocketmail.com', 'mail.com'
        ]
        
        domain = email.split('@')[1] if '@' in email else ''
        return domain not in public_domains and len(domain) > 0
    
    def extract_emails_from_page(self, html_content):
        """Ekstrak semua email bisnis dari halaman HTML"""
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b'
        emails = re.findall(email_pattern, html_content)
        
        # Filter hanya email bisnis dan validasi format
        valid_emails = []
        for email in emails:
            email = email.lower().strip()
            if (self.validate_email_format(email) and 
                self.is_business_email(email) and 
                email not in valid_emails):
                valid_emails.append(email)
        
        return valid_emails
    
    def extract_phone_numbers(self, text):
        """Ekstrak nomor telepon dari teks menggunakan regex"""
        # Pattern untuk berbagai format nomor telepon internasional
        phone_patterns = [
            r'\+\d{1,4}[-.\s]?\(?\d{1,3}\)?[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9}',
            r'\(\+\d{1,4}\)[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9}',
            r'\d{3,4}[-.\s]?\d{3,4}[-.\s]?\d{4,6}',
        ]
        
        phones = []
        for pattern in phone_patterns:
            matches = re.findall(pattern, text)
            phones.extend(matches)
        
        # Clean dan filter phone numbers
        clean_phones = []
        for phone in phones:
            # Remove extra spaces and common prefixes
            clean_phone = re.sub(r'[^\d\+\-\(\)\s]', '', phone).strip()
            if len(clean_phone) >= 7 and clean_phone not in clean_phones:
                clean_phones.append(clean_phone)
        
        return clean_phones[:3]  # Return max 3 phone numbers
    
    def scrape_gulfood_exhibitors(self):
        """Scrape exhibitor data dari Gulfood"""
        logger.info("🚀 Memulai scraping Gulfood exhibitors...")
        companies = []
        
        try:
            url = 'https://www.gulfood.com/exhibitor-list'
            logger.info(f"Mengakses: {url}")
            
            response = self.session.get(url, timeout=30)
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Cari exhibitor elements (struktur bisa berbeda-beda)
                exhibitor_selectors = [
                    '.exhibitor-item',
                    '.exhibitor-card', 
                    '.company-listing',
                    '[class*="exhibitor"]',
                    '[class*="company"]'
                ]
                
                exhibitors = []
                for selector in exhibitor_selectors:
                    elements = soup.select(selector)
                    if elements:
                        exhibitors.extend(elements)
                        logger.info(f"Ditemukan {len(elements)} exhibitors dengan selector: {selector}")
                        break
                
                # Fallback: cari semua link atau div yang mungkin berisi company info
                if not exhibitors:
                    potential_elements = soup.find_all(['div', 'li', 'article'], 
                                                     string=re.compile(r'spice|food|trade|import', re.I))
                    exhibitors = [elem for elem in potential_elements if elem.get_text()]
                    logger.info(f"Fallback: ditemukan {len(exhibitors)} potential exhibitors")
                
                for exhibitor in exhibitors[:50]:  # Limit untuk menghindari overload
                    try:
                        company_data = self.parse_exhibitor_data(exhibitor)
                        if company_data:
                            companies.append(company_data)
                            logger.info(f"✓ Scraped: {company_data['name']} - {company_data['country']}")
                    except Exception as e:
                        logger.debug(f"Error parsing exhibitor: {str(e)}")
                        continue
                
            else:
                logger.warning(f"HTTP {response.status_code} untuk Gulfood")
        
        except Exception as e:
            logger.error(f"Error scraping Gulfood: {str(e)}")
        
        logger.info(f"✅ Gulfood scraping selesai: {len(companies)} perusahaan")
        return companies
    
    def scrape_spices_board_india(self):
        """Scrape data dari Spices Board India"""
        logger.info("🚀 Memulai scraping Spices Board India...")
        companies = []
        
        try:
            base_url = 'http://www.indianspices.com/'
            logger.info(f"Mengakses: {base_url}")
            
            response = self.session.get(base_url, timeout=30)
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Cari link ke halaman exporters/directory
                exporter_links = soup.find_all('a', href=re.compile(r'export|directory|member', re.I))
                
                for link in exporter_links[:5]:  # Check first 5 relevant links
                    try:
                        link_url = urljoin(base_url, link.get('href', ''))
                        logger.info(f"Checking exporter page: {link_url}")
                        
                        self.add_delay()
                        page_response = self.session.get(link_url, timeout=30)
                        
                        if page_response.status_code == 200:
                            page_soup = BeautifulSoup(page_response.content, 'html.parser')
                            page_companies = self.extract_companies_from_spices_page(page_soup)
                            companies.extend(page_companies)
                            
                            if page_companies:
                                logger.info(f"✓ Ditemukan {len(page_companies)} perusahaan dari {link_url}")
                    
                    except Exception as e:
                        logger.debug(f"Error accessing {link_url}: {str(e)}")
                        continue
            
            else:
                logger.warning(f"HTTP {response.status_code} untuk Spices Board India")
        
        except Exception as e:
            logger.error(f"Error scraping Spices Board India: {str(e)}")
        
        logger.info(f"✅ Spices Board India scraping selesai: {len(companies)} perusahaan")
        return companies
    
    def parse_exhibitor_data(self, element):
        """Parse data exhibitor dari HTML element"""
        try:
            text_content = element.get_text(separator=' ', strip=True)
            
            # Skip jika tidak relevan dengan spices/food
            relevant_keywords = ['spice', 'food', 'import', 'export', 'trade', 'turmeric', 'ingredient']
            if not any(keyword in text_content.lower() for keyword in relevant_keywords):
                return None
            
            company_data = {
                'name': '',
                'country': '',
                'website': '',
                'email': '',
                'phone': '',
                'source': 'Gulfood Exhibitors'
            }
            
            # Extract company name
            name_selectors = ['h1', 'h2', 'h3', '.company-name', '.exhibitor-name', '.name']
            for selector in name_selectors:
                name_elem = element.select_one(selector)
                if name_elem and name_elem.get_text(strip=True):
                    company_data['name'] = name_elem.get_text(strip=True)
                    break
            
            # Fallback for name: first meaningful line
            if not company_data['name']:
                lines = text_content.split('\n')
                for line in lines[:3]:
                    line = line.strip()
                    if len(line) > 5 and len(line) < 80:
                        company_data['name'] = line
                        break
            
            # Extract country
            country_pattern = r'\b(USA|UK|Germany|France|Italy|Spain|India|China|Japan|Canada|Australia|Netherlands|Belgium|Switzerland|Austria|Sweden|Norway|Denmark|Finland|UAE|Singapore|Malaysia|Thailand|Indonesia|Philippines|South Korea|Taiwan|Hong Kong|Brazil|Mexico|Argentina|Chile|Turkey|Egypt|South Africa|Kenya|Nigeria|Ghana|Morocco|Tunisia|Algeria|Israel|Jordan|Lebanon|Saudi Arabia|Kuwait|Qatar|Bahrain|Oman|Pakistan|Bangladesh|Sri Lanka|Nepal|Myanmar|Vietnam|Cambodia|Laos|New Zealand|Poland|Czech Republic|Hungary|Slovakia|Slovenia|Croatia|Serbia|Bulgaria|Romania|Greece|Portugal|Ireland|Scotland|Wales|Northern Ireland)\b'
            country_match = re.search(country_pattern, text_content, re.I)
            if country_match:
                company_data['country'] = country_match.group(1)
            
            # Extract website
            website_links = element.find_all('a', href=True)
            for link in website_links:
                href = link.get('href', '')
                if href.startswith(('http://', 'https://')) and 'gulfood.com' not in href:
                    company_data['website'] = href
                    break
            
            # Extract phone
            phones = self.extract_phone_numbers(text_content)
            if phones:
                company_data['phone'] = phones[0]
            
            return company_data if company_data['name'] else None
            
        except Exception as e:
            logger.debug(f"Error parsing exhibitor data: {str(e)}")
            return None
    
    def extract_companies_from_spices_page(self, soup):
        """Extract companies dari halaman Spices Board"""
        companies = []
        
        # Cari elements yang berisi company information
        company_selectors = [
            '.member-item',
            '.company-listing',
            '.exporter-item',
            '[class*="company"]',
            '[class*="member"]',
            '[class*="exporter"]'
        ]
        
        company_elements = []
        for selector in company_selectors:
            elements = soup.select(selector)
            if elements:
                company_elements.extend(elements)
        
        # Fallback: cari table rows atau list items
        if not company_elements:
            company_elements = soup.find_all(['tr', 'li', 'div'], 
                                           string=re.compile(r'spice|export|company', re.I))
        
        for element in company_elements[:30]:  # Limit untuk performa
            try:
                text_content = element.get_text(separator=' ', strip=True)
                
                # Skip jika tidak relevan
                if len(text_content) < 20:
                    continue
                
                company_data = {
                    'name': '',
                    'country': 'India',  # Default for Spices Board India
                    'website': '',
                    'email': '',
                    'phone': '',
                    'source': 'Spices Board India'
                }
                
                # Extract company name (usually first line or header)
                lines = text_content.split('\n')
                for line in lines[:3]:
                    line = line.strip()
                    if len(line) > 5 and len(line) < 100:
                        # Skip lines that look like addresses or descriptions
                        skip_patterns = ['address', 'phone', 'email', 'website', 'contact']
                        if not any(pattern in line.lower() for pattern in skip_patterns):
                            company_data['name'] = line
                            break
                
                # Extract website
                website_links = element.find_all('a', href=True)
                for link in website_links:
                    href = link.get('href', '')
                    if href.startswith(('http://', 'https://')) and 'indianspices.com' not in href:
                        company_data['website'] = href
                        break
                
                # Extract phone
                phones = self.extract_phone_numbers(text_content)
                if phones:
                    company_data['phone'] = phones[0]
                
                if company_data['name']:
                    companies.append(company_data)
            
            except Exception as e:
                logger.debug(f"Error extracting company: {str(e)}")
                continue
        
        return companies
    
    def visit_company_website(self, company):
        """Kunjungi website perusahaan dan cari email + phone"""
        website = company.get('website', '')
        company_name = company.get('name', 'Unknown')
        
        if not website:
            logger.info(f"⏭️ Skip {company_name}: No website")
            return []
        
        logger.info(f"🌐 Mengunjungi website: {company_name} - {website}")
        
        try:
            # Coba akses halaman utama
            response = self.session.get(website, timeout=20)
            
            if response.status_code == 200:
                main_page_emails = self.extract_emails_from_page(response.text)
                main_page_phones = self.extract_phone_numbers(response.text)
                
                # Update phone jika belum ada
                if main_page_phones and not company.get('phone'):
                    company['phone'] = main_page_phones[0]
                
                # Jika tidak ada email di halaman utama, coba halaman contact
                if not main_page_emails:
                    contact_emails = self.scrape_contact_page(website)
                    main_page_emails.extend(contact_emails)
                
                # Validasi email dengan MX check
                validated_emails = []
                for email in main_page_emails:
                    if self.validate_mx_record(email):
                        validated_emails.append(email)
                        logger.info(f"✅ Email valid ditemukan: {email}")
                    else:
                        logger.debug(f"❌ Email gagal validasi MX: {email}")
                
                return validated_emails
            else:
                logger.warning(f"HTTP {response.status_code} untuk {website}")
                return []
                
        except Exception as e:
            logger.warning(f"Error mengakses {website}: {str(e)}")
            return []
    
    def scrape_contact_page(self, base_website):
        """Scrape halaman contact untuk mencari email"""
        contact_paths = ['/contact', '/contact-us', '/contactus', '/about', '/about-us']
        emails = []
        
        for path in contact_paths:
            try:
                contact_url = urljoin(base_website, path)
                logger.debug(f"Mencoba halaman contact: {contact_url}")
                
                response = self.session.get(contact_url, timeout=15)
                
                if response.status_code == 200:
                    page_emails = self.extract_emails_from_page(response.text)
                    emails.extend(page_emails)
                    
                    if page_emails:
                        logger.debug(f"Ditemukan email di {contact_url}: {page_emails}")
                        break  # Stop jika sudah menemukan email
                
                time.sleep(1)  # Short delay between contact page requests
                
            except Exception as e:
                logger.debug(f"Error mengakses {contact_url}: {str(e)}")
                continue
        
        return list(set(emails))  # Remove duplicates
    
    def scrape_all_sources(self):
        """Scrape dari semua sumber legal"""
        logger.info("🚀 Memulai scraping dari sumber legal...")
        all_companies = []
        
        # Scrape Gulfood
        try:
            gulfood_companies = self.scrape_gulfood_exhibitors()
            all_companies.extend(gulfood_companies)
            self.add_delay()
        except Exception as e:
            logger.error(f"Error scraping Gulfood: {str(e)}")
        
        # Scrape Spices Board India
        try:
            spices_companies = self.scrape_spices_board_india()
            all_companies.extend(spices_companies)
        except Exception as e:
            logger.error(f"Error scraping Spices Board: {str(e)}")
        
        # Remove duplicates berdasarkan nama dan website
        unique_companies = {}
        for company in all_companies:
            key = f"{company['name']}-{company.get('website', '')}"
            if key not in unique_companies:
                unique_companies[key] = company
        
        self.scraped_companies = list(unique_companies.values())
        logger.info(f"📊 Total perusahaan unik: {len(self.scraped_companies)}")
        return self.scraped_companies
    
    def verify_all_companies(self):
        """Verifikasi semua perusahaan dan kumpulkan email valid"""
        logger.info(f"🔍 Memulai verifikasi {len(self.scraped_companies)} perusahaan...")
        
        verified_count = 0
        
        for i, company in enumerate(self.scraped_companies, 1):
            logger.info(f"[{i}/{len(self.scraped_companies)}] Memverifikasi: {company['name']}")
            
            emails = self.visit_company_website(company)
            
            if emails:
                # Ambil email pertama yang valid
                primary_email = emails[0]
                
                verified_company = {
                    'Nama Perusahaan': company['name'],
                    'Negara': company['country'],
                    'Website': company.get('website', ''),
                    'Email': primary_email,
                    'Telepon': company.get('phone', ''),
                    'Sumber': company.get('source', ''),
                    'Tanggal Verifikasi': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                }
                
                self.verified_companies.append(verified_company)
                verified_count += 1
                
                logger.info(f"✅ Berhasil verifikasi: {company['name']} - {primary_email}")
            else:
                logger.info(f"❌ Tidak ditemukan email valid untuk: {company['name']}")
            
            # Progress report setiap 5 perusahaan
            if i % 5 == 0:
                logger.info(f"📊 Progress: {i}/{len(self.scraped_companies)} - Berhasil: {verified_count}")
            
            self.add_delay()
        
        logger.info(f"🎉 Verifikasi selesai! {verified_count}/{len(self.scraped_companies)} perusahaan dengan email valid")
        return self.verified_companies
    
    def save_to_csv(self, filename="importir_kunyit_valid.csv"):
        """Simpan hasil ke CSV"""
        if not self.verified_companies:
            logger.warning("Tidak ada data untuk disimpan")
            return
        
        # Define columns in specific order
        columns = ['Nama Perusahaan', 'Negara', 'Website', 'Email', 'Telepon']
        
        # Create DataFrame dengan kolom yang diinginkan
        df = pd.DataFrame(self.verified_companies)
        df = df[columns + [col for col in df.columns if col not in columns]]  # Reorder columns
        
        df.to_csv(filename, index=False, encoding='utf-8')
        
        logger.info(f"💾 Data berhasil disimpan ke {filename}")
        logger.info(f"📁 Total perusahaan tersimpan: {len(self.verified_companies)}")
        
        # Tampilkan ringkasan
        print("\n" + "="*80)
        print("RINGKASAN HASIL SCRAPING LEGAL")
        print("="*80)
        print(f"Total perusahaan ditemukan: {len(self.scraped_companies)}")
        print(f"Perusahaan dengan email valid: {len(self.verified_companies)}")
        success_rate = len(self.verified_companies)/len(self.scraped_companies)*100 if self.scraped_companies else 0
        print(f"Success rate: {success_rate:.1f}%")
        print(f"File output: {filename}")
        print("="*80)
        
        # Tampilkan beberapa contoh hasil
        if self.verified_companies:
            print("\nContoh hasil:")
            for i, company in enumerate(self.verified_companies[:3], 1):
                print(f"{i}. {company['Nama Perusahaan']}")
                print(f"   Email: {company['Email']}")
                print(f"   Negara: {company['Negara']}")
                print(f"   Website: {company['Website']}")
                print()
    
    def run_legal_scraping(self):
        """Jalankan proses scraping legal lengkap"""
        start_time = datetime.now()
        logger.info("🚀 Memulai Legal Turmeric Importer Scraper Bot")
        
        try:
            # Step 1: Scrape companies dari sumber legal
            companies = self.scrape_all_sources()
            
            if not companies:
                logger.error("❌ Tidak ditemukan perusahaan dari sumber legal")
                print("\n⚠️ TIDAK ADA DATA DITEMUKAN")
                print("Kemungkinan penyebab:")
                print("- Situs web menggunakan struktur yang berbeda")
                print("- Situs web memblokir automated requests") 
                print("- Koneksi internet bermasalah")
                print("- Situs web sedang maintenance")
                return
            
            # Step 2: Visit websites dan collect emails
            verified_companies = self.verify_all_companies()
            
            # Step 3: Save results
            self.save_to_csv()
            
            end_time = datetime.now()
            duration = end_time - start_time
            logger.info(f"⏰ Proses selesai dalam waktu: {duration}")
            
        except KeyboardInterrupt:
            logger.info("⏹️ Scraping dihentikan oleh user")
            if self.verified_companies:
                self.save_to_csv()
        except Exception as e:
            logger.error(f"❌ Error dalam scraping: {str(e)}")


def main():
    """Main function untuk menjalankan bot"""
    print("🌿 Legal Turmeric Importer Scraper Bot")
    print("=" * 60)
    print("Sumber legal:")
    print("- Gulfood Exhibitor List")
    print("- Spices Board India")
    print("=" * 60)
    
    scraper = LegalTurmericImporterScraper(delay_range=(3, 6))
    
    try:
        scraper.run_legal_scraping()
    except KeyboardInterrupt:
        logger.info("⏹️ Scraping dihentikan oleh user")
    except Exception as e:
        logger.error(f"❌ Error dalam scraping: {str(e)}")


if __name__ == "__main__":
    main()
