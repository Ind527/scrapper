#!/usr/bin/env python3
"""
Kompass Turmeric Importer Scraper Bot
Mengambil data importir kunyit dari Kompass public listing dan mencari email valid dari website resmi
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
        logging.FileHandler('kompass_scraper.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class KompassTurmericScraper:
    """Bot untuk scraping importir kunyit dari Kompass dengan email validation"""
    
    def __init__(self, delay_range=(2, 5)):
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
        
        # Kompass URLs untuk turmeric importers
        self.kompass_urls = [
            'https://www.kompass.com/selectcountry/trade/import/turmeric/',
            'https://us.kompass.com/buyers/turmeric/',
            'https://www.kompass.com/companies/activities/import-turmeric/',
            'https://www.kompass.com/searchresults/companies/turmeric+import/'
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
    
    def is_company_email(self, email):
        """Cek apakah email menggunakan domain perusahaan (bukan Gmail/Yahoo)"""
        email = email.lower()
        public_domains = [
            'gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com', 
            'aol.com', 'icloud.com', 'live.com', 'msn.com',
            'ymail.com', 'rocketmail.com', 'mail.com'
        ]
        
        domain = email.split('@')[1] if '@' in email else ''
        return domain not in public_domains and len(domain) > 0
    
    def extract_emails_from_page(self, html_content):
        """Ekstrak semua email dari halaman HTML"""
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b'
        emails = re.findall(email_pattern, html_content)
        
        # Filter hanya email perusahaan dan validasi format
        valid_emails = []
        for email in emails:
            email = email.lower().strip()
            if (self.validate_email_format(email) and 
                self.is_company_email(email) and 
                email not in valid_emails):
                valid_emails.append(email)
        
        return valid_emails
    
    def scrape_kompass_companies(self):
        """Scrape daftar perusahaan dari Kompass"""
        logger.info("🚀 Memulai scraping dari Kompass...")
        companies = []
        
        for url in self.kompass_urls:
            try:
                logger.info(f"Mengakses: {url}")
                response = self.session.get(url, timeout=30)
                
                if response.status_code == 200:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    page_companies = self.extract_companies_from_kompass_page(soup, url)
                    companies.extend(page_companies)
                    logger.info(f"✓ Ditemukan {len(page_companies)} perusahaan dari halaman ini")
                else:
                    logger.warning(f"HTTP {response.status_code} untuk {url}")
                
                self.add_delay()
                
            except Exception as e:
                logger.error(f"Error mengakses {url}: {str(e)}")
                continue
        
        # Remove duplicates berdasarkan website
        unique_companies = {}
        for company in companies:
            website = company.get('website', '')
            if website and website not in unique_companies:
                unique_companies[website] = company
        
        self.scraped_companies = list(unique_companies.values())
        logger.info(f"📊 Total perusahaan unik ditemukan: {len(self.scraped_companies)}")
        return self.scraped_companies
    
    def extract_companies_from_kompass_page(self, soup, source_url):
        """Ekstrak data perusahaan dari halaman Kompass"""
        companies = []
        
        # Berbagai selector yang mungkin digunakan Kompass
        company_selectors = [
            '.company-item',
            '.result-item', 
            '.listing-item',
            '.company-card',
            '[class*="company"]',
            '[class*="result"]'
        ]
        
        # Cari elements yang mengandung data perusahaan
        company_elements = []
        for selector in company_selectors:
            elements = soup.select(selector)
            if elements:
                company_elements.extend(elements)
                logger.debug(f"Ditemukan {len(elements)} elements dengan selector: {selector}")
        
        # Fallback: cari link yang mengarah ke company profiles
        if not company_elements:
            links = soup.find_all('a', href=re.compile(r'company|profile|business', re.I))
            company_elements = [link.parent for link in links if link.parent]
            logger.debug(f"Fallback: ditemukan {len(company_elements)} elements dari company links")
        
        for element in company_elements:
            try:
                company_data = self.parse_company_element(element)
                if company_data and company_data.get('website'):
                    companies.append(company_data)
            except Exception as e:
                logger.debug(f"Error parsing company element: {str(e)}")
                continue
        
        return companies
    
    def parse_company_element(self, element):
        """Parse data perusahaan dari HTML element"""
        try:
            # Ekstrak teks dari element
            text_content = element.get_text(separator=' ', strip=True)
            
            # Skip jika tidak mengandung keyword yang relevan
            relevant_keywords = ['turmeric', 'spice', 'import', 'trade', 'food', 'ingredient']
            if not any(keyword in text_content.lower() for keyword in relevant_keywords):
                return None
            
            # Cari nama perusahaan
            company_name = self.extract_company_name(element)
            
            # Cari website
            website = self.extract_website_from_element(element)
            
            if not website:
                return None
            
            company_data = {
                'name': company_name or f"Company-{website.replace('www.', '').split('.')[0]}",
                'website': website,
                'source': 'Kompass',
                'scraped_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'raw_text': text_content[:300]  # Untuk debugging
            }
            
            return company_data
            
        except Exception as e:
            logger.debug(f"Error parsing company element: {str(e)}")
            return None
    
    def extract_company_name(self, element):
        """Ekstrak nama perusahaan dari element"""
        # Cari dalam berbagai tag yang mungkin berisi nama perusahaan
        name_selectors = ['h1', 'h2', 'h3', '.company-name', '.name', '.title']
        
        for selector in name_selectors:
            name_element = element.select_one(selector)
            if name_element:
                name = name_element.get_text(strip=True)
                if len(name) > 3 and len(name) < 100:
                    return name
        
        # Fallback: ambil teks pertama yang terlihat seperti nama perusahaan
        text_lines = element.get_text().split('\n')
        for line in text_lines[:3]:
            line = line.strip()
            if len(line) > 5 and len(line) < 80:
                # Skip lines yang terlihat seperti deskripsi
                skip_patterns = ['we are', 'we supply', 'looking for', 'contact us', 'phone', 'email']
                if not any(pattern in line.lower() for pattern in skip_patterns):
                    return line
        
        return ""
    
    def extract_website_from_element(self, element):
        """Ekstrak website dari element"""
        # Cari link website
        website_links = element.find_all('a', href=True)
        
        for link in website_links:
            href = link.get('href', '')
            
            # Skip link internal Kompass
            if 'kompass.com' in href:
                continue
            
            # Cek apakah ini website perusahaan
            if self.is_valid_company_website(href):
                return self.normalize_website_url(href)
        
        # Cari dalam teks (format www.example.com)
        text_content = element.get_text()
        website_pattern = r'(?:https?://)?(?:www\.)?([a-zA-Z0-9][a-zA-Z0-9.-]*\.[a-zA-Z]{2,})'
        websites = re.findall(website_pattern, text_content)
        
        for website in websites:
            if self.is_valid_company_website(website):
                return self.normalize_website_url(website)
        
        return ""
    
    def is_valid_company_website(self, url):
        """Cek apakah URL adalah website perusahaan yang valid"""
        if not url:
            return False
        
        # Skip domain yang tidak relevan
        skip_domains = [
            'kompass.com', 'facebook.com', 'linkedin.com', 'twitter.com',
            'google.com', 'youtube.com', 'instagram.com', 'example.com'
        ]
        
        url_lower = url.lower()
        for skip_domain in skip_domains:
            if skip_domain in url_lower:
                return False
        
        # Harus mengandung TLD yang valid
        tld_pattern = r'\.[a-zA-Z]{2,}(?:/|$)'
        return re.search(tld_pattern, url) is not None
    
    def normalize_website_url(self, url):
        """Normalisasi URL website"""
        if not url.startswith(('http://', 'https://')):
            if not url.startswith('www.'):
                url = f"www.{url}"
            url = f"https://{url}"
        
        # Remove trailing slash
        return url.rstrip('/')
    
    def visit_company_website(self, company):
        """Kunjungi website perusahaan dan cari email"""
        website = company.get('website', '')
        company_name = company.get('name', 'Unknown')
        
        logger.info(f"🌐 Mengunjungi website: {company_name} - {website}")
        
        try:
            # Coba akses halaman utama
            response = self.session.get(website, timeout=20)
            
            if response.status_code == 200:
                main_page_emails = self.extract_emails_from_page(response.text)
                
                # Jika tidak ada email di halaman utama, coba halaman contact
                contact_emails = []
                if not main_page_emails:
                    contact_emails = self.scrape_contact_page(website)
                
                all_emails = main_page_emails + contact_emails
                
                # Validasi email dengan MX check
                validated_emails = []
                for email in all_emails:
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
            logger.error(f"Error mengakses {website}: {str(e)}")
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
                    'name': company['name'],
                    'website': company['website'],
                    'email': primary_email,
                    'all_emails': ', '.join(emails) if len(emails) > 1 else primary_email,
                    'verification_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'source': company['source']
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
        
        df = pd.DataFrame(self.verified_companies)
        df.to_csv(filename, index=False, encoding='utf-8')
        
        logger.info(f"💾 Data berhasil disimpan ke {filename}")
        logger.info(f"📁 Total perusahaan tersimpan: {len(self.verified_companies)}")
        
        # Tampilkan ringkasan
        print("\n" + "="*60)
        print("RINGKASAN HASIL SCRAPING")
        print("="*60)
        print(f"Total perusahaan ditemukan: {len(self.scraped_companies)}")
        print(f"Perusahaan dengan email valid: {len(self.verified_companies)}")
        print(f"Success rate: {len(self.verified_companies)/len(self.scraped_companies)*100:.1f}%" if self.scraped_companies else "0%")
        print(f"File output: {filename}")
        print("="*60)
    
    def run_full_scraping(self):
        """Jalankan proses scraping lengkap"""
        start_time = datetime.now()
        logger.info("🚀 Memulai Kompass Turmeric Importer Scraper Bot")
        
        # Step 1: Scrape companies from Kompass
        companies = self.scrape_kompass_companies()
        
        if not companies:
            logger.error("❌ Tidak ditemukan perusahaan dari Kompass")
            return
        
        # Step 2: Visit websites and collect emails
        verified_companies = self.verify_all_companies()
        
        # Step 3: Save results
        self.save_to_csv()
        
        end_time = datetime.now()
        duration = end_time - start_time
        logger.info(f"⏰ Proses selesai dalam waktu: {duration}")


def main():
    """Main function untuk menjalankan bot"""
    print("🌿 Kompass Turmeric Importer Scraper Bot")
    print("=" * 50)
    
    scraper = KompassTurmericScraper(delay_range=(2, 4))
    
    try:
        scraper.run_full_scraping()
    except KeyboardInterrupt:
        logger.info("⏹️ Scraping dihentikan oleh user")
    except Exception as e:
        logger.error(f"❌ Error dalam scraping: {str(e)}")


if __name__ == "__main__":
    main()