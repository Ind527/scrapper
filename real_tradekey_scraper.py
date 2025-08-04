import requests
import time
import re
from bs4 import BeautifulSoup
import pandas as pd
from datetime import datetime
import logging
from urllib.parse import urljoin, urlparse
import random
from email_validator import EmailValidator

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class RealTradeKeyScraper:
    """Real scraper untuk TradeKey dengan data asli"""
    
    def __init__(self, delay_range=(2, 4)):
        self.delay_range = delay_range
        self.session = requests.Session()
        self.email_validator = EmailValidator()
        
        # Headers yang menyerupai browser asli
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'DNT': '1'
        }
        self.session.headers.update(self.headers)
        
        # Base URLs untuk TradeKey
        self.base_url = "https://www.tradekey.com"
        self.search_patterns = [
            "/buy-offers/turmeric",
            "/buying-leads/turmeric",
            "/buy/turmeric",
            "/buyers/turmeric"
        ]
    
    def add_delay(self):
        """Tambahkan delay random untuk menghindari deteksi bot"""
        delay = random.uniform(self.delay_range[0], self.delay_range[1])
        logger.info(f"Delay {delay:.1f} detik...")
        time.sleep(delay)
    
    def extract_emails_from_text(self, text):
        """Ekstrak email dari teks dengan pattern yang ketat"""
        # Pattern email yang lebih ketat untuk menghindari false positive
        email_pattern = r'\b[A-Za-z0-9][A-Za-z0-9._%+-]*@[A-Za-z0-9][A-Za-z0-9.-]*\.[A-Za-z]{2,}\b'
        emails = re.findall(email_pattern, text)
        
        # Filter email yang valid
        valid_emails = []
        for email in emails:
            # Skip email yang terlalu umum atau tidak valid
            if not any(skip in email.lower() for skip in ['noreply', 'no-reply', 'donotreply', 'example.com', 'test.com', 'sample.com']):
                if self.email_validator.validate_syntax(email):
                    valid_emails.append(email)
        
        return list(set(valid_emails))  # Remove duplicates
    
    def clean_text(self, text):
        """Bersihkan teks dari karakter yang tidak perlu"""
        if not text:
            return ""
        
        # Hapus HTML entities dan karakter khusus
        text = re.sub(r'&[a-zA-Z0-9#]+;', ' ', text)
        text = re.sub(r'[^\w\s@.,()-]', ' ', text)
        text = re.sub(r'\s+', ' ', text.strip())
        return text
    
    def extract_phone_from_text(self, text):
        """Ekstrak nomor telepon dari teks"""
        # Pattern untuk berbagai format nomor telepon internasional
        phone_patterns = [
            r'\+\d{1,4}[-.\s]?\(?\d{1,4}\)?[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9}',
            r'\(\d{3,4}\)\s?\d{3,4}[-.\s]?\d{4,6}',
            r'\d{3,4}[-.\s]?\d{3,4}[-.\s]?\d{4,6}'
        ]
        
        for pattern in phone_patterns:
            phones = re.findall(pattern, text)
            if phones:
                return phones[0].strip()
        return ""
    
    def scrape_tradekey_page(self, url, page_num=1):
        """Scrape satu halaman TradeKey"""
        companies = []
        
        try:
            logger.info(f"Mengakses halaman {page_num}: {url}")
            
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Cari berbagai selector yang mungkin berisi buying leads
            selectors_to_try = [
                'div[class*="lead"]',
                'div[class*="item"]',
                'div[class*="buyer"]',
                'div[class*="offer"]',
                'div[class*="posting"]',
                'div[class*="product"]',
                '.lead-item',
                '.buyer-item',
                '.offer-item',
                '.posting-item'
            ]
            
            leads_found = []
            for selector in selectors_to_try:
                elements = soup.select(selector)
                if elements:
                    leads_found.extend(elements)
                    logger.info(f"Ditemukan {len(elements)} elements dengan selector: {selector}")
            
            if not leads_found:
                # Fallback: cari semua div yang mungkin berisi konten
                leads_found = soup.find_all('div', string=re.compile(r'turmeric|spice|import', re.I))
                logger.info(f"Fallback: ditemukan {len(leads_found)} elements dengan keyword matching")
            
            for i, lead_element in enumerate(leads_found):
                try:
                    company_data = self.extract_company_from_element(lead_element)
                    if company_data and company_data.get('email'):
                        companies.append(company_data)
                        logger.info(f"✓ Extracted: {company_data['name']} - {company_data['email']}")
                    
                except Exception as e:
                    logger.debug(f"Error parsing element {i}: {str(e)}")
                    continue
            
            logger.info(f"Halaman {page_num}: ditemukan {len(companies)} perusahaan dengan email")
            
        except requests.RequestException as e:
            logger.error(f"Error mengakses {url}: {str(e)}")
        except Exception as e:
            logger.error(f"Error parsing halaman {page_num}: {str(e)}")
        
        return companies
    
    def extract_company_from_element(self, element):
        """Ekstrak data perusahaan dari HTML element"""
        try:
            # Ambil semua teks dari element
            text_content = element.get_text(separator=' ', strip=True)
            
            if len(text_content) < 20:  # Skip elemen yang terlalu pendek
                return None
            
            # Cek apakah mengandung keyword yang relevan
            relevant_keywords = ['turmeric', 'spice', 'import', 'export', 'trade', 'buy', 'purchase', 'supply']
            if not any(keyword in text_content.lower() for keyword in relevant_keywords):
                return None
            
            # Ekstrak email
            emails = self.extract_emails_from_text(text_content)
            if not emails:
                return None
            
            # Ekstrak nama perusahaan
            company_name = self.extract_company_name(element, text_content)
            
            # Ekstrak informasi lainnya
            phone = self.extract_phone_from_text(text_content)
            country = self.extract_country_from_text(text_content)
            
            company_data = {
                'name': company_name or f"Company-{emails[0].split('@')[0]}",
                'email': emails[0],  # Ambil email pertama
                'phone': phone,
                'country': country,
                'contact_person': self.extract_contact_person(text_content),
                'address': self.extract_address(text_content),
                'website': self.extract_website(text_content),
                'product_details': text_content[:200],  # First 200 chars as product details
                'source': 'TradeKey',
                'scraped_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'raw_text': text_content[:500]  # For debugging
            }
            
            return company_data
            
        except Exception as e:
            logger.debug(f"Error extracting company data: {str(e)}")
            return None
    
    def extract_company_name(self, element, text_content):
        """Ekstrak nama perusahaan dari element"""
        # Cari dalam tag heading
        for tag in ['h1', 'h2', 'h3', 'h4', 'h5']:
            heading = element.find(tag)
            if heading and heading.get_text(strip=True):
                name = self.clean_text(heading.get_text())
                if len(name) > 3 and len(name) < 100:
                    return name
        
        # Cari dalam class yang mengandung 'company', 'name', 'title'
        for class_pattern in ['company', 'name', 'title', 'firm']:
            elements = element.find_all(attrs={'class': re.compile(class_pattern, re.I)})
            for elem in elements:
                name = self.clean_text(elem.get_text())
                if len(name) > 3 and len(name) < 100:
                    return name
        
        # Fallback: ambil dari teks pertama yang terlihat seperti nama perusahaan
        lines = text_content.split('\n')
        for line in lines[:5]:  # Check first 5 lines
            line = line.strip()
            if len(line) > 10 and len(line) < 80:
                # Skip lines yang terlihat seperti deskripsi
                if not any(word in line.lower() for word in ['we are', 'we supply', 'we manufacture', 'looking for', 'required']):
                    return self.clean_text(line)
        
        return ""
    
    def extract_country_from_text(self, text):
        """Ekstrak negara dari teks"""
        # Daftar negara yang umum untuk importir kunyit
        countries = [
            'India', 'USA', 'United States', 'UK', 'United Kingdom', 'Germany', 'France',
            'Italy', 'Spain', 'Netherlands', 'Belgium', 'Canada', 'Australia', 'Japan',
            'Singapore', 'Malaysia', 'Thailand', 'Indonesia', 'China', 'South Korea',
            'UAE', 'Saudi Arabia', 'Brazil', 'Mexico', 'South Africa', 'Turkey',
            'Bangladesh', 'Pakistan', 'Sri Lanka', 'Nepal', 'Myanmar'
        ]
        
        text_lower = text.lower()
        for country in countries:
            if country.lower() in text_lower:
                return country
        
        return ""
    
    def extract_contact_person(self, text):
        """Ekstrak nama kontak dari teks"""
        # Pattern untuk nama orang
        name_patterns = [
            r'Contact\s*Person\s*:?\s*([A-Z][a-z]+\s+[A-Z][a-z]+)',
            r'Mr\.?\s*([A-Z][a-z]+\s+[A-Z][a-z]+)',
            r'Ms\.?\s*([A-Z][a-z]+\s+[A-Z][a-z]+)',
            r'Contact\s*:?\s*([A-Z][a-z]+\s+[A-Z][a-z]+)'
        ]
        
        for pattern in name_patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1).strip()
        
        return ""
    
    def extract_address(self, text):
        """Ekstrak alamat dari teks"""
        # Cari pattern alamat
        address_patterns = [
            r'Address\s*:?\s*([^,\n]{10,80})',
            r'Located?\s*:?\s*([^,\n]{10,80})',
            r'Based\s*in\s*:?\s*([^,\n]{10,80})'
        ]
        
        for pattern in address_patterns:
            match = re.search(pattern, text, re.I)
            if match:
                return match.group(1).strip()
        
        return ""
    
    def extract_website(self, text):
        """Ekstrak website dari teks"""
        # Pattern untuk URL
        url_pattern = r'(?:https?://)?(?:www\.)?([a-zA-Z0-9][a-zA-Z0-9.-]*\.[a-zA-Z]{2,})'
        urls = re.findall(url_pattern, text)
        
        for url in urls:
            if not any(skip in url.lower() for skip in ['tradekey.com', 'facebook.com', 'linkedin.com', 'google.com']):
                return f"www.{url}" if not url.startswith('www.') else url
        
        return ""
    
    def scrape_tradekey_turmeric_buyers(self, max_pages=5):
        """Scrape buyers kunyit dari TradeKey"""
        all_companies = []
        
        logger.info(f"Memulai scraping TradeKey untuk importir kunyit (max {max_pages} halaman)")
        
        # URL yang akan dicoba
        urls_to_try = [
            f"{self.base_url}/buy-offers/turmeric",
            f"{self.base_url}/buying-leads/turmeric",
            f"{self.base_url}/buyers/turmeric-powder",
            f"{self.base_url}/buy/turmeric-suppliers"
        ]
        
        for base_url in urls_to_try:
            logger.info(f"Mencoba URL: {base_url}")
            
            for page in range(1, min(max_pages + 1, 6)):  # Limit per URL
                try:
                    # Construct page URL
                    if page == 1:
                        page_url = base_url
                    else:
                        page_url = f"{base_url}?page={page}"
                    
                    companies = self.scrape_tradekey_page(page_url, page)
                    all_companies.extend(companies)
                    
                    # Jika tidak ada data di halaman ini, stop untuk URL ini
                    if not companies:
                        logger.info(f"Tidak ada data di halaman {page} untuk {base_url}")
                        break
                    
                    # Delay antar halaman
                    self.add_delay()
                    
                except Exception as e:
                    logger.error(f"Error scraping page {page} of {base_url}: {str(e)}")
                    continue
            
            if len(all_companies) >= max_pages * 2:  # Stop jika sudah cukup data
                break
        
        # Remove duplicates berdasarkan email
        unique_companies = {}
        for company in all_companies:
            email = company.get('email', '')
            if email and email not in unique_companies:
                unique_companies[email] = company
        
        final_companies = list(unique_companies.values())
        logger.info(f"Total perusahaan unik ditemukan: {len(final_companies)}")
        
        return final_companies
    
    def validate_companies(self, companies, check_mx=True, check_smtp=False):
        """Validasi perusahaan dengan email validation"""
        valid_companies = []
        
        logger.info(f"Memvalidasi {len(companies)} perusahaan...")
        
        for i, company in enumerate(companies, 1):
            email = company.get('email', '')
            logger.info(f"Validasi {i}/{len(companies)}: {email}")
            
            try:
                # Validasi komprehensif
                validation_result = self.email_validator.validate_email_comprehensive(
                    email, 
                    check_syntax=True,
                    check_mx=check_mx,
                    check_smtp=check_smtp
                )
                
                company['email_valid'] = validation_result['is_valid']
                company['validation_details'] = validation_result['details']
                
                if validation_result['is_valid']:
                    valid_companies.append(company)
                    logger.info(f"✓ Valid: {company['name']} - {email}")
                else:
                    logger.info(f"✗ Invalid: {company['name']} - {email}")
                
            except Exception as e:
                logger.error(f"Error validating {email}: {str(e)}")
                company['email_valid'] = False
                company['validation_details'] = {'error': str(e)}
        
        logger.info(f"Validasi selesai: {len(valid_companies)}/{len(companies)} email valid")
        return valid_companies
    
    def run_real_scraping(self, max_pages=10, validate_emails=True):
        """Jalankan scraping real dari TradeKey"""
        logger.info("🚀 Memulai real scraping dari TradeKey...")
        
        # Scrape data
        companies = self.scrape_tradekey_turmeric_buyers(max_pages)
        
        if not companies:
            logger.warning("Tidak ditemukan perusahaan dari TradeKey")
            return {
                'total_scraped': 0,
                'valid_emails': 0,
                'companies': [],
                'message': 'Tidak ditemukan data dari TradeKey. Mungkin situs memblokir atau struktur berubah.'
            }
        
        # Validasi email jika diminta
        if validate_emails:
            valid_companies = self.validate_companies(companies, check_mx=True, check_smtp=False)
        else:
            valid_companies = companies
        
        return {
            'total_scraped': len(companies),
            'valid_emails': len(valid_companies),
            'companies': valid_companies,
            'message': f'Berhasil scraping {len(valid_companies)} perusahaan valid dari {len(companies)} total'
        }

if __name__ == "__main__":
    scraper = RealTradeKeyScraper()
    results = scraper.run_real_scraping(max_pages=5)
    print(f"Hasil: {results['message']}")
    
    if results['companies']:
        # Simpan ke CSV
        df = pd.DataFrame(results['companies'])
        filename = f"real_importir_kunyit_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        df.to_csv(filename, index=False, encoding='utf-8')
        print(f"Data disimpan ke {filename}")