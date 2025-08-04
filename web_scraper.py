import requests
import time
import random
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service
import logging
import re
from typing import List, Dict, Any, Optional
from email_validator import EmailValidator

class TurmericImporterScraper:
    """Web scraper untuk mengumpulkan data importir kunyit dari berbagai situs"""
    
    def __init__(self, delay_range: tuple = (2, 4)):
        self.delay_range = delay_range
        self.logger = logging.getLogger(__name__)
        self.email_validator = EmailValidator()
        self.session = requests.Session()
        
        # Headers untuk requests
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        }
        self.session.headers.update(self.headers)
        
        # Setup Chrome untuk Selenium
        self.setup_selenium()
    
    def setup_selenium(self):
        """Setup Selenium Chrome driver untuk situs yang memerlukan JavaScript"""
        try:
            chrome_options = Options()
            chrome_options.add_argument('--headless')
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--window-size=1920,1080')
            chrome_options.add_argument(f'--user-agent={self.headers["User-Agent"]}')
            
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=chrome_options)
            self.driver.implicitly_wait(10)
            self.logger.info("Selenium Chrome driver berhasil disetup")
            
        except Exception as e:
            self.logger.error(f"Error setup Selenium: {str(e)}")
            self.driver = None
    
    def add_delay(self):
        """Tambahkan delay acak untuk menghindari deteksi bot"""
        delay = random.uniform(self.delay_range[0], self.delay_range[1])
        time.sleep(delay)
    
    def extract_email_from_text(self, text: str) -> List[str]:
        """Ekstrak alamat email dari teks menggunakan regex"""
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        emails = re.findall(email_pattern, text)
        return list(set(emails))  # Hapus duplikat
    
    def clean_text(self, text: str) -> str:
        """Bersihkan teks dari karakter yang tidak perlu"""
        if not text:
            return ""
        
        # Hapus karakter khusus dan spasi berlebih
        text = re.sub(r'\s+', ' ', text.strip())
        text = re.sub(r'[^\w\s@.,-]', '', text)
        return text
    
    def scrape_tradekey_buyers(self, max_pages: int = 50, keyword: str = "turmeric") -> List[Dict[str, Any]]:
        """
        Scrape data buyers kunyit dari TradeKey
        
        Args:
            max_pages (int): Maksimal halaman yang akan di-scrape
            keyword (str): Kata kunci pencarian
            
        Returns:
            List[Dict[str, Any]]: List data perusahaan importir
        """
        companies = []
        base_url = "https://www.tradekey.com"
        search_url = f"{base_url}/buy-offers/{keyword}"
        
        self.logger.info(f"Memulai scraping TradeKey untuk '{keyword}' (max {max_pages} halaman)")
        
        try:
            for page in range(1, max_pages + 1):
                self.logger.info(f"Scraping halaman {page}/{max_pages}")
                
                # URL untuk halaman tertentu
                page_url = f"{search_url}?page={page}" if page > 1 else search_url
                
                try:
                    response = self.session.get(page_url, timeout=30)
                    response.raise_for_status()
                    
                    soup = BeautifulSoup(response.content, 'html.parser')
                    
                    # Cari div yang berisi buying leads
                    buying_leads = soup.find_all('div', class_=['item-wrap', 'lead-item', 'buying-lead'])
                    
                    if not buying_leads:
                        # Coba selector lain jika tidak ditemukan
                        buying_leads = soup.find_all('div', {'class': re.compile(r'.*lead.*|.*item.*|.*buyer.*')})
                    
                    if not buying_leads:
                        self.logger.warning(f"Tidak ditemukan buying leads pada halaman {page}")
                        continue
                    
                    page_companies = 0
                    for lead in buying_leads:
                        try:
                            company_data = self.extract_tradekey_company_data(lead, base_url)
                            if company_data and company_data.get('email'):
                                companies.append(company_data)
                                page_companies += 1
                                self.logger.info(f"✓ Ditemukan: {company_data['name']} - {company_data['email']}")
                        
                        except Exception as e:
                            self.logger.error(f"Error parsing lead: {str(e)}")
                            continue
                    
                    self.logger.info(f"Halaman {page}: Ditemukan {page_companies} perusahaan dengan email")
                    
                    # Jika tidak ada data di halaman ini, mungkin sudah habis
                    if page_companies == 0:
                        self.logger.info("Tidak ada data lagi, menghentikan scraping")
                        break
                
                except requests.RequestException as e:
                    self.logger.error(f"Error mengakses halaman {page}: {str(e)}")
                    continue
                
                # Delay sebelum halaman berikutnya
                self.add_delay()
        
        except Exception as e:
            self.logger.error(f"Error dalam scraping TradeKey: {str(e)}")
        
        self.logger.info(f"Selesai scraping TradeKey: {len(companies)} perusahaan ditemukan")
        return companies
    
    def extract_tradekey_company_data(self, lead_element, base_url: str) -> Optional[Dict[str, Any]]:
        """
        Ekstrak data perusahaan dari elemen HTML TradeKey
        
        Args:
            lead_element: BeautifulSoup element
            base_url: Base URL untuk link relatif
            
        Returns:
            Dict atau None jika data tidak valid
        """
        try:
            company_data = {
                'name': '',
                'email': '',
                'phone': '',
                'address': '',
                'country': '',
                'contact_person': '',
                'website': '',
                'product_details': '',
                'source': 'TradeKey'
            }
            
            # Ekstrak nama perusahaan
            name_selectors = [
                '.company-name', '.comp-name', '.buyer-name', 
                'h3', 'h4', '.title', '.lead-title'
            ]
            
            for selector in name_selectors:
                name_elem = lead_element.select_one(selector)
                if name_elem and name_elem.get_text(strip=True):
                    company_data['name'] = self.clean_text(name_elem.get_text())
                    break
            
            # Ekstrak informasi kontak
            contact_info = lead_element.get_text()
            
            # Cari email
            emails = self.extract_email_from_text(contact_info)
            if emails:
                company_data['email'] = emails[0]  # Ambil email pertama
            
            # Ekstrak negara
            country_selectors = [
                '.country', '.location', '.flag', '[class*="country"]'
            ]
            
            for selector in country_selectors:
                country_elem = lead_element.select_one(selector)
                if country_elem and country_elem.get_text(strip=True):
                    company_data['country'] = self.clean_text(country_elem.get_text())
                    break
            
            # Ekstrak nomor telepon
            phone_pattern = r'(\+?\d{1,4}[-.\s]?\(?\d{1,3}\)?[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9})'
            phones = re.findall(phone_pattern, contact_info)
            if phones:
                company_data['phone'] = phones[0]
            
            # Ekstrak detail produk
            product_selectors = [
                '.product-name', '.requirement', '.description', '.details'
            ]
            
            for selector in product_selectors:
                product_elem = lead_element.select_one(selector)
                if product_elem and product_elem.get_text(strip=True):
                    company_data['product_details'] = self.clean_text(product_elem.get_text())
                    break
            
            # Ekstrak alamat
            address_text = contact_info.lower()
            address_keywords = ['address', 'alamat', 'location', 'based in', 'from']
            for keyword in address_keywords:
                if keyword in address_text:
                    # Coba ekstrak alamat berdasarkan konteks
                    lines = contact_info.split('\n')
                    for line in lines:
                        if keyword in line.lower() and len(line.strip()) > 10:
                            company_data['address'] = self.clean_text(line)
                            break
            
            # Validasi data minimal
            if not company_data['name'] and not company_data['email']:
                return None
            
            # Jika tidak ada nama, gunakan email sebagai identifier
            if not company_data['name'] and company_data['email']:
                company_data['name'] = company_data['email'].split('@')[0].replace('.', ' ').title()
            
            return company_data
            
        except Exception as e:
            self.logger.error(f"Error ekstraksi data perusahaan: {str(e)}")
            return None
    
    def scrape_with_selenium(self, url: str, max_pages: int = 10) -> List[Dict[str, Any]]:
        """
        Scrape menggunakan Selenium untuk situs yang memerlukan JavaScript
        
        Args:
            url (str): URL yang akan di-scrape
            max_pages (int): Maksimal halaman
            
        Returns:
            List[Dict[str, Any]]: List data perusahaan
        """
        if not self.driver:
            self.logger.error("Selenium driver tidak tersedia")
            return []
        
        companies = []
        
        try:
            self.logger.info(f"Mengakses {url} dengan Selenium")
            self.driver.get(url)
            
            # Tunggu halaman load
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            
            for page in range(1, max_pages + 1):
                self.logger.info(f"Scraping halaman {page} dengan Selenium")
                
                # Ambil konten halaman
                page_source = self.driver.page_source
                soup = BeautifulSoup(page_source, 'html.parser')
                
                # Ekstrak data (implementasi sesuai struktur situs)
                page_companies = self.extract_companies_from_page(soup)
                companies.extend(page_companies)
                
                # Cari tombol next atau link halaman berikutnya
                try:
                    next_button = self.driver.find_element(By.XPATH, "//a[contains(text(), 'Next')] | //a[contains(@class, 'next')]")
                    if next_button and next_button.is_enabled():
                        next_button.click()
                        self.add_delay()
                    else:
                        break
                except:
                    self.logger.info("Tidak ditemukan tombol Next, scraping selesai")
                    break
        
        except Exception as e:
            self.logger.error(f"Error scraping dengan Selenium: {str(e)}")
        
        return companies
    
    def extract_companies_from_page(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """
        Ekstrak data perusahaan dari halaman yang sudah di-parse
        
        Args:
            soup: BeautifulSoup object
            
        Returns:
            List[Dict[str, Any]]: List data perusahaan dari halaman
        """
        companies = []
        
        # Implementasi umum untuk berbagai struktur situs
        # Cari semua elemen yang mungkin berisi informasi perusahaan
        
        potential_elements = soup.find_all(['div', 'article', 'section'], 
                                         class_=re.compile(r'.*company.*|.*business.*|.*contact.*|.*buyer.*|.*supplier.*', re.I))
        
        for element in potential_elements:
            try:
                text_content = element.get_text()
                emails = self.extract_email_from_text(text_content)
                
                if emails:
                    company_data = {
                        'name': '',
                        'email': emails[0],
                        'phone': '',
                        'address': '',
                        'country': '',
                        'contact_person': '',
                        'website': '',
                        'product_details': text_content[:200],  # First 200 chars
                        'source': 'Selenium Scraping'
                    }
                    
                    # Coba ekstrak nama dari judul atau header
                    title_elem = element.find(['h1', 'h2', 'h3', 'h4', 'h5'])
                    if title_elem:
                        company_data['name'] = self.clean_text(title_elem.get_text())
                    
                    companies.append(company_data)
            
            except Exception as e:
                continue
        
        return companies
    
    def validate_scraped_emails(self, companies: List[Dict[str, Any]], 
                              check_syntax: bool = True,
                              check_mx: bool = True, 
                              check_smtp: bool = False) -> List[Dict[str, Any]]:
        """
        Validasi email dari data yang sudah di-scrape
        
        Args:
            companies: List data perusahaan
            check_syntax: Validasi sintaks email
            check_mx: Validasi MX record
            check_smtp: Validasi SMTP (opsional)
            
        Returns:
            List[Dict[str, Any]]: List perusahaan dengan email valid
        """
        valid_companies = []
        total = len(companies)
        
        self.logger.info(f"Memulai validasi {total} email...")
        
        for i, company in enumerate(companies, 1):
            email = company.get('email', '')
            if not email:
                continue
            
            self.logger.info(f"Validasi {i}/{total}: {email}")
            
            try:
                # Validasi komprehensif
                validation_result = self.email_validator.validate_email_comprehensive(
                    email, check_syntax, check_mx, check_smtp
                )
                
                # Tambahkan hasil validasi ke data perusahaan
                company['email_valid'] = validation_result['is_valid']
                company['validation_details'] = validation_result['details']
                
                if validation_result['is_valid']:
                    valid_companies.append(company)
                    self.logger.info(f"✓ Valid: {company['name']} - {email}")
                else:
                    self.logger.info(f"✗ Invalid: {company['name']} - {email}")
            
            except Exception as e:
                self.logger.error(f"Error validasi {email}: {str(e)}")
                company['email_valid'] = False
                company['validation_details'] = {'error': str(e)}
        
        self.logger.info(f"Validasi selesai: {len(valid_companies)}/{total} email valid")
        return valid_companies
    
    def scrape_multiple_sources(self, max_pages_per_source: int = 20) -> List[Dict[str, Any]]:
        """
        Scrape dari multiple sumber
        
        Args:
            max_pages_per_source: Maksimal halaman per sumber
            
        Returns:
            List[Dict[str, Any]]: Gabungan data dari semua sumber
        """
        all_companies = []
        
        # TradeKey - Turmeric Buyers
        self.logger.info("=== Scraping TradeKey ===")
        tradekey_companies = self.scrape_tradekey_buyers(
            max_pages=max_pages_per_source, 
            keyword="turmeric"
        )
        all_companies.extend(tradekey_companies)
        
        # Tambahkan sumber lain di sini jika diperlukan
        # Misalnya: Alibaba, Global Sources, etc.
        
        # Hapus duplikat berdasarkan email
        unique_companies = {}
        for company in all_companies:
            email = company.get('email', '')
            if email and email not in unique_companies:
                unique_companies[email] = company
        
        final_companies = list(unique_companies.values())
        self.logger.info(f"Total perusahaan unik: {len(final_companies)}")
        
        return final_companies
    
    def close(self):
        """Tutup driver Selenium"""
        if hasattr(self, 'driver') and self.driver:
            self.driver.quit()
            self.logger.info("Selenium driver ditutup")