import requests
from bs4 import BeautifulSoup
import pandas as pd
import re
import dns.resolver
import logging
from datetime import datetime
import time
from urllib.parse import urljoin, urlparse
import csv

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class TurmericImporterScraper:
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
        personal_domains = ['gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com', 'aol.com']
        domain = email.split('@')[1].lower()
        if domain in personal_domains:
            return False
            
        # DNS MX record check
        try:
            mx_records = dns.resolver.resolve(domain, 'MX')
            return len(mx_records) > 0
        except:
            return False
    
    def extract_contact_info(self, soup, base_url):
        """Extract email and phone from webpage"""
        emails = set()
        phones = set()
        
        # Email patterns - more comprehensive
        email_patterns = [
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
            r'mailto:([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,})',
        ]
        
        # Phone patterns (international formats)
        phone_patterns = [
            r'\+\d{1,4}[\s-]?\d{1,4}[\s-]?\d{4,10}',  # +91 123 4567890
            r'\(\d{1,4}\)[\s-]?\d{3,4}[\s-]?\d{4,8}',  # (91) 123-4567890
            r'\d{2,4}[\s-]\d{3,4}[\s-]\d{4,8}',        # 91 123 4567890
            r'tel:[\+]?\d{10,15}',                     # tel: links
        ]
        
        # Search in HTML attributes first (more reliable)
        # Check mailto links
        mailto_links = soup.find_all('a', href=re.compile(r'mailto:', re.I))
        for link in mailto_links:
            email_match = re.search(r'mailto:([^?&\s]+)', link['href'])
            if email_match:
                email = email_match.group(1).lower()
                if self.validate_email(email):
                    emails.add(email)
        
        # Check tel links
        tel_links = soup.find_all('a', href=re.compile(r'tel:', re.I))
        for link in tel_links:
            phone_match = re.search(r'tel:([\+\d\s-]+)', link['href'])
            if phone_match:
                clean_phone = re.sub(r'[^\d+]', '', phone_match.group(1))
                if len(clean_phone) >= 10:
                    phones.add(clean_phone)
        
        # Search in text content as fallback
        text = soup.get_text()
        
        # Extract emails from text
        for pattern in email_patterns:
            found_emails = re.findall(pattern, text, re.I)
            for email in found_emails:
                email = email.lower()
                if self.validate_email(email):
                    emails.add(email)
        
        # Extract phones from text
        for pattern in phone_patterns:
            found_phones = re.findall(pattern, text)
            for phone in found_phones:
                # Clean phone number
                clean_phone = re.sub(r'[^\d+]', '', phone)
                if len(clean_phone) >= 10:
                    phones.add(clean_phone)
        
        return list(emails), list(phones)
    
    def scrape_company_website(self, website_url):
        """Scrape company website for contact information"""
        if not website_url:
            return [], []
            
        try:
            # Ensure URL has protocol
            if not website_url.startswith(('http://', 'https://')):
                website_url = 'http://' + website_url
            
            logger.info(f"Scraping website: {website_url}")
            
            response = self.session.get(website_url, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            emails, phones = self.extract_contact_info(soup, website_url)
            
            # Try contact page if no contact info found
            if not emails and not phones:
                contact_links = soup.find_all('a', href=True)
                for link in contact_links:
                    href = link['href'].lower()
                    if any(word in href for word in ['contact', 'about', 'reach']):
                        contact_url = urljoin(website_url, link['href'])
                        try:
                            contact_response = self.session.get(contact_url, timeout=10)
                            contact_soup = BeautifulSoup(contact_response.content, 'html.parser')
                            contact_emails, contact_phones = self.extract_contact_info(contact_soup, contact_url)
                            emails.extend(contact_emails)
                            phones.extend(contact_phones)
                            if emails or phones:
                                break
                        except:
                            continue
            
            return emails, phones
            
        except Exception as e:
            logger.warning(f"Failed to scrape {website_url}: {str(e)}")
            return [], []
    
    def scrape_gulfood_exhibitors(self):
        """Scrape Gulfood exhibitor list"""
        logger.info("Starting Gulfood exhibitor scraping...")
        
        # Try multiple approaches for Gulfood
        gulfood_urls = [
            "https://www.gulfood.com/en/exhibitor-list",
            "https://www.gulfood.com/exhibitor-list",
            "https://www.gulfood.com/en/visit/exhibitor-search"
        ]
        
        for url in gulfood_urls:
            try:
                logger.info(f"Trying Gulfood URL: {url}")
                response = self.session.get(url, timeout=15)
                
                if response.status_code != 200:
                    logger.warning(f"Gulfood URL {url} returned status {response.status_code}")
                    continue
                
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Look for spice/food related companies directly
                text_content = soup.get_text().lower()
                if 'spice' in text_content or 'turmeric' in text_content or 'food' in text_content:
                    logger.info("Found food/spice related content on Gulfood")
                
                # Look for exhibitor entries with different selectors
                selectors = [
                    'div[class*="exhibitor"]',
                    'div[class*="company"]', 
                    'li[class*="exhibitor"]',
                    'a[href*="exhibitor"]',
                    '.exhibitor-card',
                    '.company-card'
                ]
                
                exhibitors = []
                for selector in selectors:
                    found = soup.select(selector)
                    if found:
                        exhibitors.extend(found)
                        logger.info(f"Found {len(found)} entries with selector: {selector}")
                
                if not exhibitors:
                    # Fallback: look for any links with company names
                    exhibitors = soup.find_all('a', string=re.compile(r'[A-Z][a-z]+ (Ltd|LLC|Inc|Co|Corp|Company)', re.I))
                
                logger.info(f"Total exhibitor entries found: {len(exhibitors)}")
                
                if len(exhibitors) > 0:
                    # Process a sample of exhibitors
                    sample_size = min(30, len(exhibitors))
                    for idx, exhibitor in enumerate(exhibitors[:sample_size]):
                        try:
                            # Extract company name
                            company_name = None
                            if exhibitor.name == 'a' and exhibitor.string:
                                company_name = exhibitor.string.strip()
                            else:
                                name_elem = exhibitor.find(['h1', 'h2', 'h3', 'h4', 'h5', 'strong', 'b'])
                                if name_elem:
                                    company_name = name_elem.get_text(strip=True)
                                else:
                                    company_name = exhibitor.get_text(strip=True)[:100]
                            
                            if not company_name or len(company_name) < 3:
                                continue
                            
                            # Clean company name
                            company_name = re.sub(r'\s+', ' ', company_name).strip()
                            
                            # Extract website
                            website = None
                            if exhibitor.name == 'a' and exhibitor.get('href'):
                                href = exhibitor.get('href')
                                if 'http' in href and 'gulfood.com' not in href:
                                    website = href
                            
                            # Look for website in text
                            if not website:
                                website_match = re.search(r'(www\.[^\s]+|https?://[^\s]+)', exhibitor.get_text())
                                if website_match:
                                    website = website_match.group()
                            
                            # Assume UAE for Gulfood (Dubai-based exhibition)
                            country = "UAE"
                            
                            logger.info(f"Processing Gulfood company {idx+1}: {company_name}")
                            
                            # Scrape company website for contact info
                            emails, phones = self.scrape_company_website(website)
                            
                            self.companies.append({
                                'Nama': company_name,
                                'Negara': country,
                                'Website': website or '',
                                'Email': emails[0] if emails else '',
                                'Telepon': phones[0] if phones else ''
                            })
                            
                            time.sleep(1)  # Rate limiting
                            
                        except Exception as e:
                            logger.warning(f"Error processing Gulfood exhibitor {idx}: {str(e)}")
                            continue
                    
                    break  # Successfully processed this URL
                    
            except Exception as e:
                logger.warning(f"Failed to process Gulfood URL {url}: {str(e)}")
                continue
        
        logger.info(f"Gulfood scraping completed. Found {len([c for c in self.companies if c['Negara'] == 'UAE'])} companies.")
    
    def scrape_spices_board_india(self):
        """Scrape Spices Board India exporters"""
        logger.info("Starting Spices Board India scraping...")
        
        try:
            url = "http://www.indianspices.com/"
            response = self.session.get(url, timeout=15)
            
            if response.status_code != 200:
                logger.warning(f"Spices Board site returned status {response.status_code}")
                return
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Look for exporter/directory links
            exporter_links = soup.find_all('a', href=re.compile(r'export|directory|member|company', re.I))
            
            for link in exporter_links[:5]:  # Check first 5 relevant links
                try:
                    link_url = urljoin(url, link['href'])
                    logger.info(f"Checking exporters page: {link_url}")
                    
                    exporter_response = self.session.get(link_url, timeout=10)
                    exporter_soup = BeautifulSoup(exporter_response.content, 'html.parser')
                    
                    # Look for company listings
                    companies = exporter_soup.find_all(['div', 'li', 'tr'], class_=re.compile(r'company|member|exporter', re.I))
                    
                    if not companies:
                        companies = exporter_soup.find_all('td')  # Table cells might contain company info
                    
                    for idx, company in enumerate(companies[:30]):  # Limit per page
                        try:
                            company_text = company.get_text(strip=True)
                            
                            if len(company_text) < 10:  # Skip short entries
                                continue
                            
                            # Extract company name (first line usually)
                            lines = company_text.split('\n')
                            company_name = lines[0].strip() if lines else company_text[:50]
                            
                            # Look for India-related keywords to confirm it's Indian company
                            if not re.search(r'(India|Mumbai|Delhi|Bangalore|Chennai|Kolkata|Gujarat|Kerala)', company_text, re.I):
                                continue
                            
                            # Extract website from company info
                            website_match = re.search(r'(www\.[^\s]+|[a-zA-Z0-9.-]+\.(com|org|net|in))', company_text)
                            website = website_match.group() if website_match else None
                            
                            logger.info(f"Processing Spices Board company {idx+1}: {company_name}")
                            
                            # Scrape company website for contact info
                            emails, phones = self.scrape_company_website(website)
                            
                            self.companies.append({
                                'Nama': company_name,
                                'Negara': 'India',
                                'Website': website or '',
                                'Email': emails[0] if emails else '',
                                'Telepon': phones[0] if phones else ''
                            })
                            
                            time.sleep(2)  # Rate limiting
                            
                        except Exception as e:
                            logger.warning(f"Error processing Spices Board company {idx}: {str(e)}")
                            continue
                    
                    time.sleep(3)  # Delay between pages
                    
                except Exception as e:
                    logger.warning(f"Error processing exporter page: {str(e)}")
                    continue
        
        except Exception as e:
            logger.error(f"Failed to scrape Spices Board India: {str(e)}")
    
    def save_to_csv(self):
        """Save results to CSV file"""
        if not self.companies:
            logger.warning("No companies found to save")
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"importir_kunyit_valid_{timestamp}.csv"
        
        # Remove duplicates based on company name
        seen_names = set()
        unique_companies = []
        for company in self.companies:
            if company['Nama'] not in seen_names:
                seen_names.add(company['Nama'])
                unique_companies.append(company)
        
        # Filter out companies without email (as requested - valid companies only)
        valid_companies = [c for c in unique_companies if c['Email']]
        
        df = pd.DataFrame(valid_companies)
        df.to_csv(filename, index=False, encoding='utf-8')
        
        logger.info(f"Saved {len(valid_companies)} valid companies to {filename}")
        print(f"\nResults saved to: {filename}")
        print(f"Total valid companies with email: {len(valid_companies)}")
        
        # Also create the requested filename
        df.to_csv("importir_kunyit_valid.csv", index=False, encoding='utf-8')
        logger.info("Also saved as importir_kunyit_valid.csv")
    
    def run(self):
        """Run the complete scraping process"""
        logger.info("Starting turmeric importer scraping bot...")
        print("🌿 Turmeric Importer Scraping Bot")
        print("=" * 50)
        
        # Scrape Gulfood exhibitors
        print("\n1. Scraping Gulfood exhibitors...")
        self.scrape_gulfood_exhibitors()
        
        # Scrape Spices Board India
        print("\n2. Scraping Spices Board India exporters...")
        self.scrape_spices_board_india()
        
        # Save results
        print("\n3. Saving results...")
        self.save_to_csv()
        
        print(f"\n✅ Scraping completed! Found {len(self.companies)} total companies.")

if __name__ == "__main__":
    scraper = TurmericImporterScraper()
    scraper.run()