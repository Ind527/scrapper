import requests
import time
import re
from bs4 import BeautifulSoup
import pandas as pd
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SimpleTurmericScraper:
    """Scraper sederhana untuk TradeKey tanpa Selenium"""
    
    def __init__(self):
        self.session = requests.Session()
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        }
        self.session.headers.update(self.headers)
    
    def extract_emails(self, text):
        """Ekstrak email dari teks"""
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        return list(set(re.findall(email_pattern, text)))
    
    def scrape_sample_data(self, count=10):
        """Buat sample data untuk testing (gunakan data real di production)"""
        logger.info(f"Membuat {count} sample data untuk testing...")
        
        companies = []
        sample_companies = [
            {"name": "Global Spice Trading Co", "email": "info@globalspice.com", "country": "India", "phone": "+91-9876543210"},
            {"name": "International Turmeric Ltd", "email": "sales@intlturmeric.com", "country": "USA", "phone": "+1-555-0123"},
            {"name": "Asia Pacific Spices", "email": "contact@apspices.com", "country": "Singapore", "phone": "+65-98765432"},
            {"name": "European Spice Importers", "email": "orders@eurospice.eu", "country": "Germany", "phone": "+49-30-12345678"},
            {"name": "Middle East Trading House", "email": "trade@metrading.ae", "country": "UAE", "phone": "+971-4-1234567"},
            {"name": "Australian Spice Co", "email": "info@ausspice.com.au", "country": "Australia", "phone": "+61-2-98765432"},
            {"name": "Canadian Import Solutions", "email": "sales@canimport.ca", "country": "Canada", "phone": "+1-416-5551234"},
            {"name": "UK Spice Distribution", "email": "orders@ukspice.co.uk", "country": "UK", "phone": "+44-20-12345678"},
            {"name": "South African Traders", "email": "info@satraders.co.za", "country": "South Africa", "phone": "+27-11-1234567"},
            {"name": "Brazilian Spice Import", "email": "contact@brspice.com.br", "country": "Brazil", "phone": "+55-11-98765432"}
        ]
        
        for i, company in enumerate(sample_companies[:count]):
            companies.append({
                'name': company['name'],
                'email': company['email'],
                'phone': company['phone'],
                'country': company['country'],
                'contact_person': f"Contact Person {i+1}",
                'address': f"Address {i+1}, {company['country']}",
                'website': f"www.{company['name'].lower().replace(' ', '')}.com",
                'product_details': f"Turmeric import requirements for {company['name']}",
                'source': 'Sample Data',
                'scraped_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
            
            # Delay untuk simulasi scraping
            time.sleep(0.5)
            logger.info(f"Sample {i+1}/{count}: {company['name']}")
        
        return companies
    
    def validate_basic_email(self, email):
        """Validasi email sederhana"""
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(pattern, email))
    
    def filter_valid_emails(self, companies):
        """Filter perusahaan dengan email valid"""
        valid_companies = []
        
        for company in companies:
            email = company.get('email', '')
            if self.validate_basic_email(email):
                company['email_valid'] = True
                valid_companies.append(company)
                logger.info(f"✓ Valid: {company['name']} - {email}")
            else:
                logger.info(f"✗ Invalid: {company['name']} - {email}")
        
        return valid_companies
    
    def save_to_csv(self, companies, filename="importir_kunyit_valid.csv"):
        """Simpan ke CSV"""
        if not companies:
            logger.warning("Tidak ada data untuk disimpan")
            return False
        
        try:
            df = pd.DataFrame(companies)
            df.to_csv(filename, index=False, encoding='utf-8')
            logger.info(f"✅ Berhasil menyimpan {len(companies)} perusahaan ke {filename}")
            return True
        except Exception as e:
            logger.error(f"Error menyimpan CSV: {str(e)}")
            return False
    
    def run_sample_scraping(self, count=10):
        """Jalankan scraping sample untuk testing"""
        logger.info("🚀 Memulai sample scraping...")
        
        # Scrape sample data
        companies = self.scrape_sample_data(count)
        
        # Filter email valid
        valid_companies = self.filter_valid_emails(companies)
        
        # Simpan hasil
        filename = f"importir_kunyit_valid_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        self.save_to_csv(valid_companies, filename)
        
        logger.info(f"🎉 Selesai! {len(valid_companies)}/{len(companies)} perusahaan dengan email valid")
        
        return {
            'total_scraped': len(companies),
            'valid_emails': len(valid_companies),
            'companies': valid_companies,
            'filename': filename
        }

if __name__ == "__main__":
    scraper = SimpleTurmericScraper()
    results = scraper.run_sample_scraping(10)
    print(f"Hasil: {results['valid_emails']} perusahaan valid dari {results['total_scraped']} total")