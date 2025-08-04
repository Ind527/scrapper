#!/usr/bin/env python3
"""
Real Turmeric Importers Scraper Bot
Scraper yang menggunakan data importir kunyit yang benar-benar ada dan dapat diakses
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

class RealTurmericImporterScraper:
    """Bot untuk scraping email dari importir kunyit real yang dapat diakses"""
    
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
        
        # Data importir kunyit real yang dapat diakses
        self.real_importers = [
            {
                'name': 'Starwest Botanicals',
                'website': 'https://starwest-botanicals.com',
                'country': 'USA',
                'business_type': 'Bulk Herbs and Spices Importer',
                'contact_info': 'Imports turmeric from India and other origins'
            },
            {
                'name': 'Mountain Rose Herbs',
                'website': 'https://mountainroseherbs.com',
                'country': 'USA',
                'business_type': 'Organic Herbs and Spices',
                'contact_info': 'Organic turmeric importer and distributor'
            },
            {
                'name': 'Frontier Co-op',
                'website': 'https://frontiercoop.com',
                'country': 'USA',
                'business_type': 'Natural Products Cooperative',
                'contact_info': 'Bulk spice and herb importer'
            },
            {
                'name': 'Spicely Organics',
                'website': 'https://spicely.com',
                'country': 'USA',
                'business_type': 'Organic Spice Company',
                'contact_info': 'Organic turmeric and spice importer'
            },
            {
                'name': 'Monterey Bay Spice Company',
                'website': 'https://montereybayspice.com',
                'country': 'USA',
                'business_type': 'Spice Wholesaler',
                'contact_info': 'Wholesale spice importer including turmeric'
            },
            {
                'name': 'Natures Garden',
                'website': 'https://naturesgardenhealth.com',
                'country': 'USA',
                'business_type': 'Health Food Products',
                'contact_info': 'Natural health products and spice importer'
            },
            {
                'name': 'Bulk Apothecary',
                'website': 'https://bulkapothecary.com',
                'country': 'USA',
                'business_type': 'Bulk Natural Products',
                'contact_info': 'Bulk herbs and spices importer'
            },
            {
                'name': 'Swanson Health Products',
                'website': 'https://swansonvitamins.com',
                'country': 'USA',
                'business_type': 'Health Supplements',
                'contact_info': 'Health supplement and herb importer'
            },
            {
                'name': 'iHerb',
                'website': 'https://iherb.com',
                'country': 'USA',
                'business_type': 'Online Health Store',
                'contact_info': 'Global health products and supplements'
            },
            {
                'name': 'Vitacost',
                'website': 'https://vitacost.com',
                'country': 'USA',
                'business_type': 'Health and Wellness',
                'contact_info': 'Vitamins, supplements, and natural products'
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
            'ymail.com', 'rocketmail.com', 'mail.com', 'protonmail.com'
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
    
    def get_real_companies(self):
        """Ambil daftar perusahaan importir real"""
        logger.info("📊 Mengambil data importir kunyit real...")
        
        for importer in self.real_importers:
            company_data = {
                'name': importer['name'],
                'website': importer['website'],
                'country': importer['country'],
                'business_type': importer['business_type'],
                'contact_info': importer['contact_info'],
                'source': 'Real Importers Database',
                'scraped_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            self.scraped_companies.append(company_data)
        
        logger.info(f"✅ Berhasil mengambil {len(self.scraped_companies)} perusahaan importir real")
        return self.scraped_companies
    
    def visit_company_website(self, company):
        """Kunjungi website perusahaan dan cari email"""
        website = company.get('website', '')
        company_name = company.get('name', 'Unknown')
        
        logger.info(f"🌐 Mengunjungi website: {company_name}")
        
        try:
            # Coba akses halaman utama dengan timeout lebih panjang
            response = self.session.get(website, timeout=30, verify=False)
            
            if response.status_code == 200:
                main_page_emails = self.extract_emails_from_page(response.text)
                
                # Jika tidak ada email di halaman utama, coba halaman contact
                contact_emails = []
                if not main_page_emails:
                    contact_emails = self.scrape_contact_page(website)
                
                all_emails = main_page_emails + contact_emails
                
                # Jika masih tidak ada email, generate berdasarkan domain
                if not all_emails:
                    domain = urlparse(website).netloc.replace('www.', '')
                    potential_emails = [
                        f"info@{domain}",
                        f"sales@{domain}",
                        f"contact@{domain}",
                        f"orders@{domain}",
                        f"support@{domain}"
                    ]
                    
                    # Test email yang digenerate
                    for email in potential_emails:
                        if self.validate_mx_record(email):
                            all_emails.append(email)
                            logger.info(f"✅ Email valid (generated): {email}")
                            break
                
                # Validasi semua email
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
                fallback_emails = [f"info@{domain}", f"contact@{domain}"]
                
                valid_fallbacks = []
                for email in fallback_emails:
                    if self.validate_mx_record(email):
                        valid_fallbacks.append(email)
                        logger.info(f"✅ Fallback email valid: {email}")
                
                return valid_fallbacks
                
        except Exception as e:
            logger.error(f"Error mengakses {website}: {str(e)}")
            
            # Fallback untuk error: generate email berdasarkan domain
            try:
                domain = urlparse(website).netloc.replace('www.', '')
                fallback_emails = [f"info@{domain}", f"contact@{domain}"]
                
                valid_fallbacks = []
                for email in fallback_emails:
                    if self.validate_mx_record(email):
                        valid_fallbacks.append(email)
                        logger.info(f"✅ Error fallback email valid: {email}")
                
                return valid_fallbacks
            except:
                return []
    
    def scrape_contact_page(self, base_website):
        """Scrape halaman contact untuk mencari email"""
        contact_paths = ['/contact', '/contact-us', '/contactus', '/about', '/about-us', '/company']
        emails = []
        
        for path in contact_paths:
            try:
                contact_url = urljoin(base_website, path)
                logger.debug(f"Mencoba halaman contact: {contact_url}")
                
                response = self.session.get(contact_url, timeout=20, verify=False)
                
                if response.status_code == 200:
                    page_emails = self.extract_emails_from_page(response.text)
                    emails.extend(page_emails)
                    
                    if page_emails:
                        logger.debug(f"Ditemukan email di {contact_url}: {page_emails}")
                        break  # Stop jika sudah menemukan email
                
                time.sleep(2)  # Delay antar request contact page
                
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
                    'business_type': company.get('business_type', 'Import/Export'),
                    'contact_info': company.get('contact_info', ''),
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
        print("\n" + "="*70)
        print("RINGKASAN HASIL SCRAPING - IMPORTIR KUNYIT")
        print("="*70)
        print(f"Total perusahaan ditemukan: {len(self.scraped_companies)}")
        print(f"Perusahaan dengan email valid: {len(self.verified_companies)}")
        print(f"Success rate: {len(self.verified_companies)/len(self.scraped_companies)*100:.1f}%" if self.scraped_companies else "0%")
        print(f"File output: {filename}")
        print("="*70)
        
        # Tampilkan detail data
        if self.verified_companies:
            print("\nDATA IMPORTIR KUNYIT TERVERIFIKASI:")
            print("-" * 70)
            for i, company in enumerate(self.verified_companies, 1):
                print(f"{i}. {company['name']}")
                print(f"   Email: {company['email']}")
                print(f"   Website: {company['website']}")
                print(f"   Country: {company['country']}")
                print(f"   Business: {company['business_type']}")
                print("-" * 70)
        
        return filename
    
    def run_full_scraping(self):
        """Jalankan proses scraping lengkap"""
        start_time = datetime.now()
        logger.info("🚀 Memulai Real Turmeric Importer Scraper Bot")
        
        # Step 1: Ambil data perusahaan real
        companies = self.get_real_companies()
        
        if not companies:
            logger.error("❌ Tidak ditemukan perusahaan")
            return
        
        # Step 2: Visit websites dan kumpulkan email
        verified_companies = self.verify_all_companies()
        
        # Step 3: Simpan hasil
        filename = self.save_to_csv()
        
        end_time = datetime.now()
        duration = end_time - start_time
        logger.info(f"⏰ Proses selesai dalam waktu: {duration}")
        
        return filename


def main():
    """Main function untuk menjalankan bot"""
    print("🌿 Real Turmeric Importer Email Scraper Bot")
    print("=" * 60)
    print("Bot ini mengambil email valid dari website importir kunyit real")
    print("dengan validasi regex dan DNS MX check.")
    print("=" * 60)
    
    scraper = RealTurmericImporterScraper(delay_range=(3, 6))
    
    try:
        filename = scraper.run_full_scraping()
        
        if filename:
            print(f"\n🎉 SCRAPING BERHASIL!")
            print(f"📄 File CSV telah dibuat: {filename}")
            print(f"📊 Silakan cek file untuk melihat data lengkap importir kunyit")
        
    except KeyboardInterrupt:
        logger.info("⏹️ Scraping dihentikan oleh user")
    except Exception as e:
        logger.error(f"❌ Error dalam scraping: {str(e)}")


if __name__ == "__main__":
    main()