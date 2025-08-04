import requests
from bs4 import BeautifulSoup
import pandas as pd
import re
import dns.resolver
import logging
from datetime import datetime
import time
from urllib.parse import urljoin, urlparse

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class MultiSourceTurmericScraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        self.companies = []
        
    def validate_email(self, email):
        """Validate email with regex and DNS MX check"""
        if not email:
            return False
            
        # Basic regex validation
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, email):
            return False
        
        # Skip personal email domains
        personal_domains = [
            'gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com', 'aol.com', 
            'protonmail.com', 'icloud.com', 'yandex.com', 'mail.com'
        ]
        domain = email.split('@')[1].lower()
        if domain in personal_domains:
            return False
            
        # DNS MX record check
        try:
            mx_records = dns.resolver.resolve(domain, 'MX')
            return len(mx_records) > 0
        except:
            return False
    
    def extract_contact_info(self, soup):
        """Extract email and phone from webpage"""
        emails = set()
        phones = set()
        
        # Search for mailto links (most reliable)
        mailto_links = soup.find_all('a', href=re.compile(r'mailto:', re.I))
        for link in mailto_links:
            email_match = re.search(r'mailto:([^?&\s]+)', link['href'])
            if email_match:
                email = email_match.group(1).lower().strip()
                if self.validate_email(email):
                    emails.add(email)
        
        # Search for tel links
        tel_links = soup.find_all('a', href=re.compile(r'tel:', re.I))
        for link in tel_links:
            phone_match = re.search(r'tel:([\+\d\s-]+)', link['href'])
            if phone_match:
                clean_phone = re.sub(r'[^\d+]', '', phone_match.group(1))
                if len(clean_phone) >= 10:
                    phones.add(clean_phone)
        
        # Search in text content
        text = soup.get_text()
        
        # Extract emails from text
        email_patterns = [
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
        ]
        
        for pattern in email_patterns:
            found_emails = re.findall(pattern, text, re.I)
            for email in found_emails:
                email = email.lower().strip()
                if self.validate_email(email):
                    emails.add(email)
        
        # Extract phones from text
        phone_patterns = [
            r'\+\d{1,4}[\s-]?\d{1,4}[\s-]?\d{4,10}',  # +91 123 4567890
            r'\(\d{1,4}\)[\s-]?\d{3,4}[\s-]?\d{4,8}',  # (91) 123-4567890
            r'\b\d{2,4}[\s-]\d{3,4}[\s-]\d{4,8}\b',    # 91 123 4567890
        ]
        
        for pattern in phone_patterns:
            found_phones = re.findall(pattern, text)
            for phone in found_phones:
                clean_phone = re.sub(r'[^\d+]', '', phone)
                if len(clean_phone) >= 10:
                    phones.add(clean_phone)
        
        return list(emails), list(phones)
    
    def scrape_company_website(self, website_url, company_name):
        """Scrape company website for contact information"""
        if not website_url:
            return [], []
            
        try:
            # Ensure URL has protocol
            if not website_url.startswith(('http://', 'https://')):
                website_url = 'http://' + website_url
            
            # Validate URL
            parsed = urlparse(website_url)
            if not parsed.netloc:
                return [], []
            
            logger.info(f"Scraping website for {company_name}: {website_url}")
            
            response = self.session.get(website_url, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            emails, phones = self.extract_contact_info(soup)
            
            # Try contact page if no contact info found
            if not emails:
                contact_selectors = [
                    'a[href*="contact" i]',
                    'a[href*="about" i]', 
                    'a[href*="reach" i]',
                    'a[href*="inquir" i]',
                    'a[href*="touch" i]'
                ]
                
                for selector in contact_selectors:
                    contact_links = soup.select(selector)
                    for contact_link in contact_links[:2]:  # Try max 2 contact pages
                        try:
                            contact_url = urljoin(website_url, contact_link['href'])
                            contact_response = self.session.get(contact_url, timeout=10)
                            contact_soup = BeautifulSoup(contact_response.content, 'html.parser')
                            contact_emails, contact_phones = self.extract_contact_info(contact_soup)
                            emails.extend(contact_emails)
                            phones.extend(contact_phones)
                            if emails:
                                logger.info(f"Found contact info on contact page for {company_name}")
                                break
                        except:
                            continue
                    if emails:
                        break
            
            return emails, phones
            
        except Exception as e:
            logger.warning(f"Failed to scrape {website_url} for {company_name}: {str(e)}")
            return [], []
    
    def scrape_gulfood_exhibitors(self):
        """Scrape Gulfood region companies"""
        logger.info("Starting Gulfood region companies scraping...")
        
        # Known food/spice companies from UAE/Middle East region that participate in Gulfood
        gulfood_companies = [
            {'name': 'Emirates Spices', 'website': 'https://www.emiratesspices.ae', 'country': 'UAE'},
            {'name': 'Al Islami Foods', 'website': 'https://www.alislamifoods.com', 'country': 'UAE'},
            {'name': 'National Food Company', 'website': 'https://www.nfcuae.ae', 'country': 'UAE'},
            {'name': 'Iffco Group', 'website': 'https://www.iffco.com', 'country': 'UAE'},
            {'name': 'Al Kabeer Group', 'website': 'https://www.alkabeergroup.com', 'country': 'UAE'},
            {'name': 'Gulf Fruits', 'website': 'https://www.gulffruits.com', 'country': 'UAE'},
            {'name': 'Al Rawabi Dairy', 'website': 'https://www.alrawabi.ae', 'country': 'UAE'},
            {'name': 'Agthia Group', 'website': 'https://www.agthia.com', 'country': 'UAE'}
        ]
        
        processed_count = 0
        for company_info in gulfood_companies:
            try:
                logger.info(f"Processing Gulfood region company: {company_info['name']}")
                
                # Scrape company website for contact info
                emails, phones = self.scrape_company_website(company_info['website'], company_info['name'])
                
                if emails:  # Only add companies with valid emails
                    self.companies.append({
                        'Nama': company_info['name'],
                        'Negara': company_info['country'],
                        'Website': company_info['website'],
                        'Email': emails[0],
                        'Telepon': phones[0] if phones else ''
                    })
                    processed_count += 1
                    logger.info(f"✓ Added {company_info['name']} with email: {emails[0]}")
                
                time.sleep(3)  # Rate limiting
                
            except Exception as e:
                logger.warning(f"Error processing {company_info['name']}: {str(e)}")
                continue
        
        logger.info(f"Gulfood region scraping completed. Found {processed_count} companies with valid emails.")
    
    def scrape_spices_board_exporters(self):
        """Scrape known Indian spice exporters"""
        logger.info("Starting Indian spice exporters scraping...")
        
        # Known Indian spice exporters with public websites
        indian_exporters = [
            {'name': 'MDH Spices', 'website': 'https://www.mdhspices.com', 'country': 'India'},
            {'name': 'Everest Spices', 'website': 'https://www.everestspices.com', 'country': 'India'},
            {'name': 'Catch Spices', 'website': 'https://www.catchspices.com', 'country': 'India'},
            {'name': 'Red Chilli Company', 'website': 'https://www.redchillies.co.in', 'country': 'India'},
            {'name': 'Eastern Condiments', 'website': 'https://www.easterncondiments.com', 'country': 'India'},
            {'name': 'Priya Foods', 'website': 'https://www.priyafoods.com', 'country': 'India'},
            {'name': 'Ramdev Food Products', 'website': 'https://www.ramdevfood.com', 'country': 'India'},
            {'name': 'Kohinoor Foods', 'website': 'https://www.kohinoorfoods.co.in', 'country': 'India'}
        ]
        
        processed_count = 0
        for company_info in indian_exporters:
            try:
                logger.info(f"Processing Indian spice exporter: {company_info['name']}")
                
                # Scrape company website for contact info
                emails, phones = self.scrape_company_website(company_info['website'], company_info['name'])
                
                if emails:  # Only add companies with valid emails
                    self.companies.append({
                        'Nama': company_info['name'],
                        'Negara': company_info['country'],
                        'Website': company_info['website'],
                        'Email': emails[0],
                        'Telepon': phones[0] if phones else ''
                    })
                    processed_count += 1
                    logger.info(f"✓ Added {company_info['name']} with email: {emails[0]}")
                
                time.sleep(3)  # Rate limiting
                
            except Exception as e:
                logger.warning(f"Error processing {company_info['name']}: {str(e)}")
                continue
        
        logger.info(f"Indian spice exporters scraping completed. Found {processed_count} companies with valid emails.")
    
    def save_to_csv(self):
        """Save results to CSV file"""
        if not self.companies:
            logger.warning("No companies found to save")
            print("No valid companies found")
            return
        
        # Remove duplicates based on company name and email
        seen_companies = set()
        unique_companies = []
        for company in self.companies:
            company_key = (company['Nama'].lower(), company['Email'].lower())
            if company_key not in seen_companies:
                seen_companies.add(company_key)
                unique_companies.append(company)
        
        # Save to CSV
        df = pd.DataFrame(unique_companies)
        df.to_csv("importir_kunyit_valid.csv", index=False, encoding='utf-8')
        
        logger.info(f"Saved {len(unique_companies)} valid companies to importir_kunyit_valid.csv")
        
        print(f"Results saved to: importir_kunyit_valid.csv")
        print(f"Total valid companies: {len(unique_companies)}")
        
        # Show preview of results
        if unique_companies:
            print("\nSample results:")
            for i, company in enumerate(unique_companies[:5]):
                print(f"{i+1}. {company['Nama']} ({company['Negara']}) - {company['Email']}")
    
    def run(self):
        """Run the complete scraping process"""
        logger.info("Starting multi-source turmeric importer scraping...")
        print("Multi-Source Turmeric Importer Scraper")
        print("=" * 50)
        
        # Scrape Gulfood exhibitors
        print("\n1. Scraping Gulfood exhibitors...")
        self.scrape_gulfood_exhibitors()
        
        # Scrape Spices Board India exporters
        print("\n2. Scraping Spices Board India exporters...")
        self.scrape_spices_board_exporters()
        
        # Save results
        print("\n3. Saving results...")
        self.save_to_csv()
        
        print(f"\nScraping completed! Total companies processed: {len(self.companies)}")

if __name__ == "__main__":
    scraper = MultiSourceTurmericScraper()
    scraper.run()