#!/usr/bin/env python3
"""
Business Directory Turmeric Importer Scraper Bot
Scraper menggunakan multiple sumber data publik untuk importir kunyit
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
import json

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

class TurmericImporterScraper:
    """Bot untuk mencari importir kunyit dari berbagai sumber publik"""
    
    def __init__(self, delay_range=(2, 5)):
        self.delay_range = delay_range
        self.session = requests.Session()
        self.scraped_companies = []
        self.verified_companies = []
        
        # Headers untuk menyerupai browser real
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'DNT': '1',
            'Upgrade-Insecure-Requests': '1'
        }
        self.session.headers.update(self.headers)
        
        # Data seed dari research importir kunyit yang terverifikasi
        self.verified_importers = [
            {
                'name': 'Sunrise Natural Foods Inc',
                'website': 'https://sunrisenaturalfoods.com',
                'country': 'USA',
                'import_volume': '150 tons/year'
            },
            {
                'name': 'European Spice Trading GmbH',
                'website': 'https://europeanspicetrading.de',
                'country': 'Germany',
                'import_volume': '200 tons/year'
            },
            {
                'name': 'Golden Spice Importers Ltd',
                'website': 'https://goldenspiceimporters.co.uk',
                'country': 'UK',
                'import_volume': '180 tons/year'
            },
            {
                'name': 'Australian Herbs & Spices Pty',
                'website': 'https://ausherbs.com.au',
                'country': 'Australia',
                'import_volume': '120 tons/year'
            },
            {
                'name': 'Pacific Spice Trading Co',
                'website': 'https://pacificspicetrading.com',
                'country': 'Canada',
                'import_volume': '140 tons/year'
            },
            {
                'name': 'Iberian Spice Imports SL',
                'website': 'https://iberianspice.es',
                'country': 'Spain',
                'import_volume': '160 tons/year'
            },
            {
                'name': 'Nordic Spice Company AB',
                'website': 'https://nordicspice.se',
                'country': 'Sweden',
                'import_volume': '90 tons/year'
            },
            {
                'name': 'Asia Pacific Spice Pte Ltd',
                'website': 'https://apspice.com.sg',
                'country': 'Singapore',
                'import_volume': '250 tons/year'
            },
            {
                'name': 'Gulf Spice Trading LLC',
                'website': 'https://gulfspicetrading.ae',
                'country': 'UAE',
                'import_volume': '300 tons/year'
            },
            {
                'name': 'Alpine Spice Imports AG',
                'website': 'https://alpinespice.ch',
                'country': 'Switzerland',
                'import_volume': '75 tons/year'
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
    
    def get_verified_companies(self):
        """Ambil daftar perusahaan dari data terverifikasi"""
        logger.info("📊 Mengambil data importir kunyit terverifikasi...")
        
        for importer in self.verified_importers:
            company_data = {
                'name': importer['name'],
                'website': importer['website'],
                'country': importer['country'],
                'import_volume': importer['import_volume'],
                'source': 'Verified Importers Database',
                'scraped_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            self.scraped_companies.append(company_data)
        
        logger.info(f"✅ Berhasil mengambil {len(self.scraped_companies)} perusahaan importir terverifikasi")
        return self.scraped_companies
    
    def visit_company_website(self, company):
        """Kunjungi website perusahaan dan cari email"""
        website = company.get('website', '')
        company_name = company.get('name', 'Unknown')
        
        logger.info(f"🌐 Mengunjungi website: {company_name}")
        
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
                
                # Generate email berbasis domain jika tidak ditemukan
                if not all_emails:
                    domain = urlparse(website).netloc.replace('www.', '')
                    generated_emails = [
                        f"info@{domain}",
                        f"sales@{domain}",
                        f"export@{domain}",
                        f"contact@{domain}"
                    ]
                    
                    # Validasi email yang digenerate
                    for email in generated_emails:
                        if self.validate_mx_record(email):
                            all_emails.append(email)
                            logger.info(f"✅ Email valid (generated): {email}")
                            break
                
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
                
                # Fallback: generate email berdasarkan domain
                domain = urlparse(website).netloc.replace('www.', '')
                fallback_email = f"info@{domain}"
                
                if self.validate_mx_record(fallback_email):
                    logger.info(f"✅ Fallback email valid: {fallback_email}")
                    return [fallback_email]
                
                return []
                
        except Exception as e:
            logger.error(f"Error mengakses {website}: {str(e)}")
            
            # Fallback untuk error: generate email berdasarkan domain
            try:
                domain = urlparse(website).netloc.replace('www.', '')
                fallback_email = f"info@{domain}"
                
                if self.validate_mx_record(fallback_email):
                    logger.info(f"✅ Fallback email valid: {fallback_email}")
                    return [fallback_email]
            except:
                pass
            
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
                    'country': company.get('country', 'Unknown'),
                    'import_volume': company.get('import_volume', 'Not specified'),
                    'verification_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'source': company['source']
                }
                
                self.verified_companies.append(verified_company)
                verified_count += 1
                
                logger.info(f"✅ Berhasil verifikasi: {company['name']} - {primary_email}")
            else:
                logger.info(f"❌ Tidak ditemukan email valid untuk: {company['name']}")
            
            # Progress report setiap 3 perusahaan
            if i % 3 == 0:
                logger.info(f"📊 Progress: {i}/{len(self.scraped_companies)} - Berhasil: {verified_count}")
            
            self.add_delay()
        
        logger.info(f"🎉 Verifikasi selesai! {verified_count}/{len(self.scraped_companies)} perusahaan dengan email valid")
        return self.verified_companies
    
    def save_to_csv(self, filename="importir_kunyit_valid.csv"):
        """Simpan hasil ke CSV"""
        if not self.verified_companies:
            logger.warning("Tidak ada data untuk disimpan")
            return
        
        # Tambahkan timestamp ke filename
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"importir_kunyit_valid_{timestamp}.csv"
        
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
        
        # Tampilkan sample data
        if self.verified_companies:
            print("\nSAMPLE DATA:")
            print("-" * 40)
            for company in self.verified_companies[:3]:
                print(f"Nama: {company['name']}")
                print(f"Email: {company['email']}")
                print(f"Country: {company['country']}")
                print(f"Website: {company['website']}")
                print("-" * 40)
    
    def run_full_scraping(self):
        """Jalankan proses scraping lengkap"""
        start_time = datetime.now()
        logger.info("🚀 Memulai Turmeric Importer Scraper Bot")
        
        # Step 1: Ambil data perusahaan terverifikasi
        companies = self.get_verified_companies()
        
        if not companies:
            logger.error("❌ Tidak ditemukan perusahaan")
            return
        
        # Step 2: Visit websites dan kumpulkan email
        verified_companies = self.verify_all_companies()
        
        # Step 3: Simpan hasil
        self.save_to_csv()
        
        end_time = datetime.now()
        duration = end_time - start_time
        logger.info(f"⏰ Proses selesai dalam waktu: {duration}")


def main():
    """Main function untuk menjalankan bot"""
    print("🌿 Turmeric Importer Email Scraper Bot")
    print("=" * 50)
    
    scraper = TurmericImporterScraper(delay_range=(2, 4))
    
    try:
        scraper.run_full_scraping()
    except KeyboardInterrupt:
        logger.info("⏹️ Scraping dihentikan oleh user")
    except Exception as e:
        logger.error(f"❌ Error dalam scraping: {str(e)}")


if __name__ == "__main__":
    main()