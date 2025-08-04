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

class TargetedSpiceScraper:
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
        personal_domains = ['gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com', 'aol.com', 'protonmail.com']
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
        
        # Search in HTML attributes first (more reliable)
        # Check mailto links
        mailto_links = soup.find_all('a', href=re.compile(r'mailto:', re.I))
        for link in mailto_links:
            email_match = re.search(r'mailto:([^?&\s]+)', link['href'])
            if email_match:
                email = email_match.group(1).lower().strip()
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
        ]
        
        for pattern in phone_patterns:
            found_phones = re.findall(pattern, text)
            for phone in found_phones:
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
            if not emails:
                contact_selectors = [
                    'a[href*="contact"]',
                    'a[href*="about"]', 
                    'a[href*="reach"]',
                    'a[href*="inquir"]'
                ]
                
                for selector in contact_selectors:
                    contact_links = soup.select(selector)
                    if contact_links:
                        try:
                            contact_url = urljoin(website_url, contact_links[0]['href'])
                            contact_response = self.session.get(contact_url, timeout=10)
                            contact_soup = BeautifulSoup(contact_response.content, 'html.parser')
                            contact_emails, contact_phones = self.extract_contact_info(contact_soup, contact_url)
                            emails.extend(contact_emails)
                            phones.extend(contact_phones)
                            if emails:
                                break
                        except:
                            continue
            
            return emails, phones
            
        except Exception as e:
            logger.warning(f"Failed to scrape {website_url}: {str(e)}")
            return [], []
    
    def scrape_spices_board_directories(self):
        """Scrape from multiple spice directories"""
        logger.info("Starting spice directory scraping...")
        
        # List of known spice/food export directories
        directories = [
            {
                'name': 'Spices Board India',
                'urls': [
                    'http://www.indianspices.com/',
                    'https://www.spicesboard.gov.in/'
                ]
            },
            {
                'name': 'India Trade Portal',
                'urls': [
                    'https://www.indiatradeportal.in/vs.jsp?lang=0&id=0,30,217,221'
                ]
            }
        ]
        
        for directory in directories:
            logger.info(f"Scraping {directory['name']}...")
            
            for url in directory['urls']:
                try:
                    response = self.session.get(url, timeout=15)
                    if response.status_code != 200:
                        continue
                        
                    soup = BeautifulSoup(response.content, 'html.parser')
                    
                    # Look for company listings or exporter links
                    company_links = []
                    
                    # Try different selectors
                    selectors = [
                        'a[href*="export"]',
                        'a[href*="company"]',
                        'a[href*="member"]',
                        'a[href*="directory"]'
                    ]
                    
                    for selector in selectors:
                        links = soup.select(selector)
                        company_links.extend(links[:5])  # Limit per selector
                    
                    # Process found links
                    for link in company_links:
                        try:
                            if not link.get('href'):
                                continue
                                
                            link_url = urljoin(url, link['href'])
                            link_text = link.get_text(strip=True)
                            
                            if len(link_text) < 5:
                                continue
                            
                            logger.info(f"Processing: {link_text}")
                            
                            # Scrape the linked page
                            emails, phones = self.scrape_company_website(link_url)
                            
                            if emails:  # Only add if we found contact info
                                self.companies.append({
                                    'Nama': link_text,
                                    'Negara': 'India',
                                    'Website': link_url,
                                    'Email': emails[0],
                                    'Telepon': phones[0] if phones else ''
                                })
                            
                            time.sleep(2)  # Rate limiting
                            
                        except Exception as e:
                            logger.warning(f"Error processing link: {str(e)}")
                            continue
                    
                    time.sleep(3)  # Delay between sites
                    
                except Exception as e:
                    logger.warning(f"Error scraping {url}: {str(e)}")
                    continue
    
    def scrape_known_spice_companies(self):
        """Scrape known spice importing companies directly"""
        logger.info("Scraping known spice companies...")
        
        # Known spice importers/exporters with public websites
        known_companies = [
            {'name': 'Starwest Botanicals', 'website': 'https://www.starwest-botanicals.com', 'country': 'USA'},
            {'name': 'Mountain Rose Herbs', 'website': 'https://www.mountainroseherbs.com', 'country': 'USA'},
            {'name': 'Frontier Co-op', 'website': 'https://www.frontiercoop.com', 'country': 'USA'},
            {'name': 'Simply Organic', 'website': 'https://www.simplyorganic.com', 'country': 'USA'},
            {'name': 'Penzeys Spices', 'website': 'https://www.penzeys.com', 'country': 'USA'},
            {'name': 'The Spice House', 'website': 'https://www.thespicehouse.com', 'country': 'USA'},
            {'name': 'McCormick & Company', 'website': 'https://www.mccormick.com', 'country': 'USA'},
            {'name': 'Spice Islands', 'website': 'https://www.spiceislands.com', 'country': 'USA'},
            {'name': 'Olam Spices', 'website': 'https://www.olamgroup.com', 'country': 'Singapore'},
            {'name': 'EHL Ingredients', 'website': 'https://www.ehl.co.uk', 'country': 'UK'}
        ]
        
        for company in known_companies:
            try:
                logger.info(f"Processing known company: {company['name']}")
                
                emails, phones = self.scrape_company_website(company['website'])
                
                self.companies.append({
                    'Nama': company['name'],
                    'Negara': company['country'],
                    'Website': company['website'],
                    'Email': emails[0] if emails else '',
                    'Telepon': phones[0] if phones else ''
                })
                
                time.sleep(3)  # Rate limiting
                
            except Exception as e:
                logger.warning(f"Error processing {company['name']}: {str(e)}")
                continue
    
    def scrape_trade_directories(self):
        """Scrape public trade directories"""
        logger.info("Scraping trade directories...")
        
        try:
            # Try IndiaMART (public business directory)
            url = "https://www.indiamart.com/impcat/turmeric-powder.html"
            response = self.session.get(url, timeout=15)
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Look for company cards/listings
                company_cards = soup.select('.company-name, .company-card, .seller-name')
                
                for idx, card in enumerate(company_cards[:20]):  # Limit to 20
                    try:
                        company_name = card.get_text(strip=True)
                        if len(company_name) < 3:
                            continue
                        
                        # Look for website link
                        parent = card.find_parent()
                        website_link = None
                        if parent:
                            website_link = parent.find('a', href=re.compile(r'http'))
                        
                        website = website_link['href'] if website_link else None
                        
                        logger.info(f"Processing IndiaMART company {idx+1}: {company_name}")
                        
                        emails, phones = self.scrape_company_website(website)
                        
                        self.companies.append({
                            'Nama': company_name,
                            'Negara': 'India',
                            'Website': website or '',
                            'Email': emails[0] if emails else '',
                            'Telepon': phones[0] if phones else ''
                        })
                        
                        time.sleep(2)
                        
                    except Exception as e:
                        logger.warning(f"Error processing IndiaMART entry: {str(e)}")
                        continue
                        
        except Exception as e:
            logger.warning(f"Error scraping IndiaMART: {str(e)}")
    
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
        
        if valid_companies:
            df = pd.DataFrame(valid_companies)
            df.to_csv(filename, index=False, encoding='utf-8')
            
            logger.info(f"Saved {len(valid_companies)} valid companies to {filename}")
            
            # Also create the requested filename
            df.to_csv("importir_kunyit_valid.csv", index=False, encoding='utf-8')
            logger.info("Also saved as importir_kunyit_valid.csv")
            
            print(f"\n✅ Results saved to: {filename}")
            print(f"📊 Total valid companies with email: {len(valid_companies)}")
            
            # Show preview of results
            print("\n📋 Sample results:")
            for i, company in enumerate(valid_companies[:5]):
                print(f"{i+1}. {company['Nama']} ({company['Negara']}) - {company['Email']}")
        else:
            print("❌ No valid companies with emails found")
    
    def run(self):
        """Run the complete scraping process"""
        logger.info("Starting targeted turmeric importer scraping bot...")
        print("🌿 Targeted Turmeric Importer Scraping Bot")
        print("=" * 50)
        
        # Scrape known spice companies (most reliable)
        print("\n1. Scraping known spice companies...")
        self.scrape_known_spice_companies()
        
        # Scrape spice board directories
        print("\n2. Scraping spice board directories...")
        self.scrape_spices_board_directories()
        
        # Scrape trade directories
        print("\n3. Scraping trade directories...")
        self.scrape_trade_directories()
        
        # Save results
        print("\n4. Saving results...")
        self.save_to_csv()
        
        print(f"\n🎯 Scraping completed! Found {len(self.companies)} total companies.")

if __name__ == "__main__":
    scraper = TargetedSpiceScraper()
    scraper.run()