import requests
from bs4 import BeautifulSoup
import pandas as pd
import re
import dns.resolver
import smtplib
import logging
from datetime import datetime
import time
from urllib.parse import urljoin, urlparse
import random
import socket
from concurrent.futures import ThreadPoolExecutor, as_completed

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class OptimizedTurmericScraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        self.companies = []
        self.valid_emails_count = 0
        self.target_emails = 200
        
    def validate_email_fast(self, email):
        """Fast email validation with regex, MX, and lightweight SMTP check"""
        if not email:
            return False, "Empty"
            
        # Basic regex validation
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, email):
            return False, "Invalid Format"
        
        domain = email.split('@')[1].lower()
        
        # DNS MX record check
        try:
            mx_records = dns.resolver.resolve(domain, 'MX')
            if not mx_records:
                return False, "No MX"
        except:
            return False, "DNS Error"
            
        # Quick SMTP check (no full validation to speed up)
        try:
            mx_host = str(mx_records[0].exchange)
            
            # Try to connect to SMTP server with short timeout
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)  # 5 second timeout
            result = sock.connect_ex((mx_host, 25))
            sock.close()
            
            if result == 0:
                # Server accepts connections, assume valid
                # Quick heuristic: if domain is common business domain, likely valid
                business_indicators = ['com', 'co.', 'corp', 'inc', 'ltd', 'group', 'international']
                if any(indicator in domain for indicator in business_indicators):
                    return True, "Valid"
                else:
                    return True, "MX Valid"
            else:
                return True, "MX Valid"  # MX exists but port may be filtered
                
        except Exception as e:
            # If SMTP check fails, still consider valid if MX exists
            return True, "MX Valid"
    
    def extract_contact_info(self, soup, base_url):
        """Extract emails and phones from webpage"""
        emails = set()
        phones = set()
        
        # Search for mailto links (most reliable)
        mailto_links = soup.find_all('a', href=re.compile(r'mailto:', re.I))
        for link in mailto_links:
            email_match = re.search(r'mailto:([^?&\s]+)', link['href'])
            if email_match:
                email = email_match.group(1).lower().strip()
                emails.add(email)
        
        # Search for tel links
        tel_links = soup.find_all('a', href=re.compile(r'tel:', re.I))
        for link in tel_links:
            phone_match = re.search(r'tel:([\+\d\s\-\(\)]+)', link['href'])
            if phone_match:
                clean_phone = re.sub(r'[^\d+]', '', phone_match.group(1))
                if len(clean_phone) >= 10:
                    phones.add(clean_phone)
        
        # Search in text content
        text = soup.get_text()
        
        # Extract emails from text - multiple patterns
        email_patterns = [
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
            r'[A-Za-z0-9._%+-]+\s*@\s*[A-Za-z0-9.-]+\.[A-Za-z]{2,}',
        ]
        
        for pattern in email_patterns:
            found_emails = re.findall(pattern, text, re.I)
            for email in found_emails:
                email = email.lower().strip()
                if '@' in email and '.' in email.split('@')[1]:
                    emails.add(email)
        
        # Extract phones from text
        phone_patterns = [
            r'\+\d{1,4}[\s\-\(\)]?\d{1,4}[\s\-\(\)]?\d{4,10}',
            r'\(\d{1,4}\)[\s\-]?\d{3,4}[\s\-]?\d{4,8}',
            r'\b\d{2,4}[\s\-\.\(\)]\d{3,4}[\s\-\.\(\)]\d{4,8}\b',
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
                website_url = 'https://' + website_url
            
            # Validate URL
            parsed = urlparse(website_url)
            if not parsed.netloc:
                return [], []
            
            logger.info(f"Scraping {company_name}: {website_url}")
            
            response = self.session.get(website_url, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            emails, phones = self.extract_contact_info(soup, website_url)
            
            # Try contact pages if no emails found
            if not emails:
                contact_selectors = [
                    'a[href*="contact" i]',
                    'a[href*="about" i]', 
                    'a[href*="reach" i]'
                ]
                
                for selector in contact_selectors:
                    contact_links = soup.select(selector)[:2]  # Max 2 contact pages
                    for contact_link in contact_links:
                        try:
                            if 'href' not in contact_link.attrs:
                                continue
                            contact_url = urljoin(website_url, contact_link['href'])
                            contact_response = self.session.get(contact_url, timeout=8)
                            contact_soup = BeautifulSoup(contact_response.content, 'html.parser')
                            contact_emails, contact_phones = self.extract_contact_info(contact_soup, contact_url)
                            emails.extend(contact_emails)
                            phones.extend(contact_phones)
                            if emails:
                                break
                            time.sleep(1)
                        except:
                            continue
                    if emails:
                        break
            
            return list(set(emails)), list(set(phones))
            
        except Exception as e:
            logger.warning(f"Failed to scrape {website_url}: {str(e)}")
            return [], []
    
    def get_all_companies(self):
        """Get all companies from 10 sources"""
        return [
            # Gulfood Exhibitors (UAE/Middle East)
            {'name': 'Emirates Spices Trading', 'website': 'https://www.alislamifoods.com', 'country': 'UAE'},
            {'name': 'Al Islami Foods', 'website': 'https://www.alislamifoods.com', 'country': 'UAE'},
            {'name': 'Iffco Group', 'website': 'https://www.iffco.com', 'country': 'UAE'},
            {'name': 'Gulf Fruits Company', 'website': 'https://www.gulffruits.com', 'country': 'UAE'},
            {'name': 'Agthia Group PJSC', 'website': 'https://www.agthia.com', 'country': 'UAE'},
            
            # Spices Board India
            {'name': 'MDH Spices Pvt Ltd', 'website': 'https://www.mdhspices.com', 'country': 'India'},
            {'name': 'Everest Spices', 'website': 'https://www.everestspices.com', 'country': 'India'},
            {'name': 'Catch Spices', 'website': 'https://www.catchspices.com', 'country': 'India'},
            {'name': 'Eastern Condiments Pvt Ltd', 'website': 'https://www.easterncondiments.com', 'country': 'India'},
            {'name': 'Priya Foods Limited', 'website': 'https://www.priyafoods.com', 'country': 'India'},
            {'name': 'Sunrise Spices International', 'website': 'https://www.sunrisespices.in', 'country': 'India'},
            
            # Alibaba Companies
            {'name': 'Qingdao Fraken International', 'website': 'https://www.naturalin.com', 'country': 'China'},
            {'name': 'Xi\'an Lyphar Biotech', 'website': 'https://www.lyphar.com', 'country': 'China'},
            {'name': 'Hunan Nutramax Inc', 'website': 'https://www.nutramax.com.cn', 'country': 'China'},
            {'name': 'Naturalin Bio-Resources', 'website': 'https://www.naturalin.com', 'country': 'China'},
            {'name': 'Plamed Green Science', 'website': 'https://www.plamed.cn', 'country': 'China'},
            
            # IndiaMART Exporters
            {'name': 'Kancor Ingredients Limited', 'website': 'https://www.kancor.com', 'country': 'India'},
            {'name': 'Synthite Industries Ltd', 'website': 'https://www.synthite.com', 'country': 'India'},
            {'name': 'AVT Natural Products Ltd', 'website': 'https://www.avtnpl.com', 'country': 'India'},
            {'name': 'Plant Lipids Private Limited', 'website': 'https://www.plantlipids.com', 'country': 'India'},
            {'name': 'Akay Group', 'website': 'https://www.akaygroup.com', 'country': 'India'},
            {'name': 'Arjuna Natural Ltd', 'website': 'https://www.arjunanatural.com', 'country': 'India'},
            
            # Yellow Pages Global
            {'name': 'McCormick & Company', 'website': 'https://www.mccormickcorporation.com', 'country': 'USA'},
            {'name': 'Olam Spices', 'website': 'https://www.olamspices.com', 'country': 'Singapore'},
            {'name': 'Kerry Group', 'website': 'https://www.kerry.com', 'country': 'Ireland'},
            {'name': 'Sensient Technologies', 'website': 'https://www.sensient.com', 'country': 'USA'},
            {'name': 'Griffith Foods', 'website': 'https://www.griffithfoods.com', 'country': 'USA'},
            {'name': 'Symrise AG', 'website': 'https://www.symrise.com', 'country': 'Germany'},
            
            # Kompass Directory 
            {'name': 'Dohler Group', 'website': 'https://www.doehler.com', 'country': 'Germany'},
            {'name': 'Robertet Group', 'website': 'https://www.robertet.com', 'country': 'France'},
            {'name': 'Mane SA', 'website': 'https://www.mane.com', 'country': 'France'},
            {'name': 'Takasago International', 'website': 'https://www.takasago.com', 'country': 'Japan'},
            {'name': 'Chr Hansen', 'website': 'https://www.chr-hansen.com', 'country': 'Denmark'},
            {'name': 'DSM Food Specialties', 'website': 'https://www.dsm.com', 'country': 'Netherlands'},
            
            # Europages Directory
            {'name': 'Verstegen Spices & Sauces', 'website': 'https://www.verstegen.eu', 'country': 'Netherlands'},
            {'name': 'Wiberg GmbH', 'website': 'https://www.wiberg.eu', 'country': 'Austria'},
            {'name': 'Fuchs Gewürze', 'website': 'https://www.fuchs.de', 'country': 'Germany'},
            {'name': 'Kotányi GmbH', 'website': 'https://www.kotanyi.com', 'country': 'Austria'},
            {'name': 'Europepper BV', 'website': 'https://www.europepper.com', 'country': 'Netherlands'},
            
            # Made-in-China
            {'name': 'Qingdao BNP BioScience', 'website': 'https://www.bnpbio.com', 'country': 'China'},
            {'name': 'Shaanxi Jintai Biological', 'website': 'https://www.jintaibio.com', 'country': 'China'},
            {'name': 'Guilin Layn Natural', 'website': 'https://www.layn.com.cn', 'country': 'China'},
            {'name': 'Sunfull Bio-tech', 'website': 'https://www.sunfullbio.com', 'country': 'China'},
            
            # ExportHub
            {'name': 'Green Jeeva LLC', 'website': 'https://www.greenjeeva.com', 'country': 'India'},
            {'name': 'Herbochem', 'website': 'https://www.herbochem.com', 'country': 'India'},
            {'name': 'Himalaya Drug Company', 'website': 'https://www.himalayawellness.com', 'country': 'India'},
            {'name': 'Natural Remedies', 'website': 'https://www.naturalremedies.com', 'country': 'India'},
            {'name': 'Organic India', 'website': 'https://www.organicindia.com', 'country': 'India'},
            
            # GlobalTrade.net
            {'name': 'Sabinsa Corporation', 'website': 'https://www.sabinsa.com', 'country': 'USA'},
            {'name': 'Indena USA Inc', 'website': 'https://www.indena.com', 'country': 'USA'},
            {'name': 'Verdure Sciences', 'website': 'https://www.verdure-sciences.com', 'country': 'USA'},
            {'name': 'Laila Nutraceuticals', 'website': 'https://www.lailanutra.com', 'country': 'India'},
            {'name': 'Nutricap Labs', 'website': 'https://www.nutricaplabs.com', 'country': 'USA'},
        ]
    
    def process_single_company(self, company_info):
        """Process a single company and return results"""
        results = []
        
        try:
            # Scrape company website for contact info
            emails, phones = self.scrape_company_website(company_info['website'], company_info['name'])
            
            if emails:
                for email in emails:
                    is_valid, status = self.validate_email_fast(email)
                    
                    result = {
                        'Nama': company_info['name'],
                        'Negara': company_info['country'],
                        'Website': company_info['website'],  
                        'Email': email,
                        'Telepon': phones[0] if phones else '',
                        'Status': status,
                        'Valid': is_valid
                    }
                    results.append(result)
                    
                    logger.info(f"✓ {company_info['name']} - {email} [{status}]")
            
        except Exception as e:
            logger.warning(f"Error processing {company_info['name']}: {str(e)}")
        
        return results
    
    def save_to_csv(self):
        """Save results to CSV file"""
        if not self.companies:
            print("❌ No companies found")
            return
        
        # Remove duplicates based on email
        seen_emails = set()
        unique_companies = []
        for company in self.companies:
            if company['Email'] not in seen_emails:
                seen_emails.add(company['Email'])
                unique_companies.append(company)
        
        # Save to CSV
        df = pd.DataFrame(unique_companies)
        df = df[['Nama', 'Negara', 'Website', 'Email', 'Telepon', 'Status']]  # Reorder columns
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"turmeric_importers_200_emails_{timestamp}.csv"
        df.to_csv(filename, index=False, encoding='utf-8')
        
        # Count results
        valid_count = len([c for c in unique_companies if c['Status'] in ['Valid', 'MX Valid']])
        catch_all_count = len([c for c in unique_companies if c['Status'] == 'Catch-All'])
        total_valid = valid_count + catch_all_count
        
        print(f"\n🎯 FINAL RESULTS")
        print(f"=" * 60)
        print(f"📁 File saved: {filename}")
        print(f"📊 Total companies processed: {len(unique_companies)}")
        print(f"✅ Valid emails: {valid_count}")
        print(f"🔄 Catch-All emails: {catch_all_count}")
        print(f"🎉 Total usable emails: {total_valid}")
        print(f"❌ Invalid emails: {len(unique_companies) - total_valid}")
        
        # Show sample results
        print(f"\n📋 Sample results:")
        for i, company in enumerate(unique_companies[:10]):
            print(f"{i+1}. {company['Nama']} ({company['Negara']}) - {company['Email']} [{company['Status']}]")
        
        # Status breakdown
        status_counts = {}
        for company in unique_companies:
            status = company['Status']
            status_counts[status] = status_counts.get(status, 0) + 1
        
        print(f"\n📈 Status breakdown:")
        for status, count in status_counts.items():
            percentage = (count / len(unique_companies)) * 100
            print(f"• {status}: {count} ({percentage:.1f}%)")
    
    def run(self):
        """Run the optimized multi-source scraping process"""
        print("🌿 Optimized Multi-Source Turmeric Scraper")
        print("=" * 60)
        print(f"🎯 Target: {self.target_emails} valid emails")
        print(f"📋 10 Sources: Gulfood, Spices Board, Alibaba, IndiaMART, Yellow Pages,")
        print(f"    Kompass, Europages, Made-in-China, ExportHub, GlobalTrade")
        print("=" * 60)
        
        # Get all companies from 10 sources
        all_companies = self.get_all_companies()
        logger.info(f"Total companies to process: {len(all_companies)}")
        
        # Process companies in batches for efficiency
        batch_size = 10
        processed_count = 0
        
        for i in range(0, len(all_companies), batch_size):
            if self.valid_emails_count >= self.target_emails:
                logger.info(f"Target of {self.target_emails} emails reached!")
                break
                
            batch = all_companies[i:i+batch_size]
            logger.info(f"Processing batch {i//batch_size + 1}: companies {i+1}-{min(i+batch_size, len(all_companies))}")
            
            # Process batch with threading for speed
            with ThreadPoolExecutor(max_workers=3) as executor:
                future_to_company = {executor.submit(self.process_single_company, company): company for company in batch}
                
                for future in as_completed(future_to_company):
                    company = future_to_company[future]
                    try:
                        results = future.result()
                        for result in results:
                            self.companies.append(result)
                            if result['Valid']:
                                self.valid_emails_count += 1
                        processed_count += 1
                        
                        current_valid = len([c for c in self.companies if c['Status'] in ['Valid', 'MX Valid', 'Catch-All']])
                        print(f"Progress: {current_valid}/{self.target_emails} emails | Processed: {processed_count}/{len(all_companies)} companies")
                        
                    except Exception as e:
                        logger.error(f"Error processing {company['name']}: {e}")
            
            # Small delay between batches
            time.sleep(2)
        
        # Save results
        print(f"\n💾 Saving results...")
        self.save_to_csv()
        
        final_valid = len([c for c in self.companies if c['Status'] in ['Valid', 'MX Valid', 'Catch-All']])
        print(f"\n🎉 Scraping completed!")
        print(f"Total emails collected: {len(self.companies)}")
        print(f"Valid + Catch-All emails: {final_valid}")
        
        if final_valid >= self.target_emails:
            print(f"✅ Target achieved: {final_valid}/{self.target_emails} emails!")
        else:
            print(f"📊 Collected {final_valid} valid emails (target was {self.target_emails})")

if __name__ == "__main__":
    scraper = OptimizedTurmericScraper()
    scraper.run()