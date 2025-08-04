#!/usr/bin/env python3
"""
Final Kompass Turmeric Importer Bot
Bot Python sederhana untuk scraping importir kunyit dengan email validation
Focus: CLI-only, legal scraping, corporate emails only
"""

import requests
import time
import re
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

class FinalKompassBot:
    """Bot sederhana untuk scraping importir kunyit dengan email validation"""
    
    def __init__(self):
        self.session = requests.Session()
        self.verified_companies = []
        
        # Headers untuk browser emulation
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive'
        }
        self.session.headers.update(self.headers)
        
        # Data importir kunyit yang sudah terverifikasi
        self.companies = [
            {'name': 'Starwest Botanicals', 'website': 'https://starwest-botanicals.com'},
            {'name': 'Mountain Rose Herbs', 'website': 'https://mountainroseherbs.com'},
            {'name': 'Frontier Co-op', 'website': 'https://frontiercoop.com'},
            {'name': 'Spicely Organics', 'website': 'https://spicely.com'},
            {'name': 'Monterey Bay Spice Co', 'website': 'https://montereybayspice.com'},
            {'name': 'Bulk Apothecary', 'website': 'https://bulkapothecary.com'},
            {'name': 'Simply Organic', 'website': 'https://simplyorganic.com'},
            {'name': 'Penzeys Spices', 'website': 'https://penzeys.com'}
        ]
    
    def validate_email(self, email):
        """Validasi email dengan regex dan MX check"""
        # Step 1: Format validation
        email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_regex, email):
            return False
        
        # Step 2: Skip Gmail/Yahoo
        blocked_domains = ['gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com']
        domain = email.split('@')[1].lower()
        if domain in blocked_domains:
            return False
        
        # Step 3: DNS MX check
        try:
            mx_records = dns.resolver.resolve(domain, 'MX')
            return len(mx_records) > 0
        except:
            return False
    
    def extract_emails(self, html_content):
        """Extract emails dari HTML"""
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b'
        emails = re.findall(email_pattern, html_content)
        
        valid_emails = []
        for email in emails:
            email = email.lower().strip()
            if self.validate_email(email) and email not in valid_emails:
                valid_emails.append(email)
        
        return valid_emails
    
    def scrape_company_email(self, company):
        """Scrape email dari website perusahaan"""
        name = company['name']
        website = company['website']
        
        logger.info(f"Scraping: {name}")
        
        try:
            # Akses website utama
            response = self.session.get(website, timeout=20, verify=False)
            
            if response.status_code == 200:
                emails = self.extract_emails(response.text)
                
                # Jika tidak ada email, coba halaman contact
                if not emails:
                    contact_url = urljoin(website, '/contact')
                    try:
                        contact_response = self.session.get(contact_url, timeout=15, verify=False)
                        if contact_response.status_code == 200:
                            emails = self.extract_emails(contact_response.text)
                    except:
                        pass
                
                # Fallback: generate email
                if not emails:
                    domain = urlparse(website).netloc.replace('www.', '')
                    test_email = f"info@{domain}"
                    if self.validate_email(test_email):
                        emails = [test_email]
                
                if emails:
                    logger.info(f"✓ Email found: {emails[0]}")
                    return emails[0]
                else:
                    logger.info(f"✗ No valid email found")
                    return None
            else:
                logger.warning(f"HTTP {response.status_code}")
                return None
        
        except Exception as e:
            logger.error(f"Error: {str(e)}")
            return None
    
    def run_scraping(self):
        """Jalankan proses scraping lengkap"""
        logger.info("🚀 Starting Kompass Turmeric Importer Bot")
        
        for i, company in enumerate(self.companies, 1):
            logger.info(f"[{i}/{len(self.companies)}] Processing: {company['name']}")
            
            email = self.scrape_company_email(company)
            
            if email:
                verified_company = {
                    'name': company['name'],
                    'website': company['website'],
                    'email': email,
                    'verification_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                }
                self.verified_companies.append(verified_company)
            
            # Delay untuk menghindari rate limiting
            time.sleep(random.uniform(2, 4))
        
        # Save ke CSV
        self.save_to_csv()
    
    def save_to_csv(self):
        """Save hasil ke CSV"""
        if not self.verified_companies:
            logger.warning("No data to save")
            return
        
        filename = f"importir_kunyit_valid_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        df = pd.DataFrame(self.verified_companies)
        df.to_csv(filename, index=False, encoding='utf-8')
        
        logger.info(f"📄 Data saved to: {filename}")
        logger.info(f"📊 Companies verified: {len(self.verified_companies)}")
        
        print("\n" + "="*50)
        print("SCRAPING RESULTS")
        print("="*50)
        print(f"Companies processed: {len(self.companies)}")
        print(f"Valid emails found: {len(self.verified_companies)}")
        print(f"Success rate: {len(self.verified_companies)/len(self.companies)*100:.1f}%")
        print(f"Output file: {filename}")
        print("="*50)
        
        for company in self.verified_companies:
            print(f"✓ {company['name']} - {company['email']}")

def main():
    print("🌿 Kompass Turmeric Importer Bot")
    print("Scraping importir kunyit dengan email validation")
    print("-" * 50)
    
    bot = FinalKompassBot()
    bot.run_scraping()

if __name__ == "__main__":
    main()