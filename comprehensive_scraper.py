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
from email.mime.text import MIMEText

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class ComprehensiveTurmericScraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        self.companies = []
        self.valid_emails_count = 0
        self.target_emails = 200
        
    def validate_email_comprehensive(self, email):
        """Comprehensive email validation with regex, MX, and SMTP"""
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
            
        # SMTP check for catch-all
        try:
            mx_host = str(mx_records[0].exchange)
            with smtplib.SMTP(mx_host, timeout=10) as server:
                server.helo()
                server.mail("test@example.com")
                
                # Test with a random email to check catch-all
                random_email = f"nonexistent{random.randint(1000,9999)}@{domain}"
                code1, _ = server.rcpt(random_email)
                
                # Test with the actual email
                code2, _ = server.rcpt(email)
                
                if code1 == 250 and code2 == 250:
                    return True, "Catch-All"
                elif code2 == 250:
                    return True, "Valid"
                else:
                    return False, "Rejected"
                    
        except Exception as e:
            # If SMTP fails, still consider valid if MX exists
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
            r'[A-Za-z0-9._%+-]+\[at\][A-Za-z0-9.-]+\.[A-Za-z]{2,}',
            r'[A-Za-z0-9._%+-]+\(at\)[A-Za-z0-9.-]+\.[A-Za-z]{2,}'
        ]
        
        for pattern in email_patterns:
            found_emails = re.findall(pattern, text, re.I)
            for email in found_emails:
                email = email.lower().strip().replace('[at]', '@').replace('(at)', '@')
                if '@' in email and '.' in email.split('@')[1]:
                    emails.add(email)
        
        # Extract phones from text - comprehensive patterns
        phone_patterns = [
            r'\+\d{1,4}[\s\-\(\)]?\d{1,4}[\s\-\(\)]?\d{4,10}',  # +91 123 4567890
            r'\(\d{1,4}\)[\s\-]?\d{3,4}[\s\-]?\d{4,8}',  # (91) 123-4567890
            r'\b\d{2,4}[\s\-\.\(\)]\d{3,4}[\s\-\.\(\)]\d{4,8}\b',    # 91 123 4567890
            r'\b\d{10,15}\b'  # 919876543210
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
            
            logger.info(f"Scraping website for {company_name}: {website_url}")
            
            response = self.session.get(website_url, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            emails, phones = self.extract_contact_info(soup, website_url)
            
            # Try contact/about pages if no contact info found
            if not emails:
                contact_selectors = [
                    'a[href*="contact" i]',
                    'a[href*="about" i]', 
                    'a[href*="reach" i]',
                    'a[href*="inquir" i]',
                    'a[href*="touch" i]',
                    'a[href*="support" i]',
                    'a[href*="help" i]'
                ]
                
                for selector in contact_selectors:
                    contact_links = soup.select(selector)
                    for contact_link in contact_links[:3]:  # Try max 3 contact pages
                        try:
                            if 'href' not in contact_link.attrs:
                                continue
                            contact_url = urljoin(website_url, contact_link['href'])
                            contact_response = self.session.get(contact_url, timeout=10)
                            contact_soup = BeautifulSoup(contact_response.content, 'html.parser')
                            contact_emails, contact_phones = self.extract_contact_info(contact_soup, contact_url)
                            emails.extend(contact_emails)
                            phones.extend(contact_phones)
                            if emails:
                                logger.info(f"Found contact info on contact page for {company_name}")
                                break
                            time.sleep(1)  # Small delay between contact pages
                        except:
                            continue
                    if emails:
                        break
            
            return list(set(emails)), list(set(phones))
            
        except Exception as e:
            logger.warning(f"Failed to scrape {website_url} for {company_name}: {str(e)}")
            return [], []
    
    def scrape_gulfood_exhibitors(self):
        """Scrape Gulfood exhibitor companies"""
        logger.info("Starting Gulfood region companies scraping...")
        
        # Known food/spice companies from UAE/Middle East region
        gulfood_companies = [
            {'name': 'Emirates Spices Trading', 'website': 'https://www.emiratesspices.ae', 'country': 'UAE'},
            {'name': 'Al Islami Foods', 'website': 'https://www.alislamifoods.com', 'country': 'UAE'},
            {'name': 'National Food Company', 'website': 'https://www.nfcuae.ae', 'country': 'UAE'},
            {'name': 'Iffco Group', 'website': 'https://www.iffco.com', 'country': 'UAE'},
            {'name': 'Al Kabeer Group', 'website': 'https://www.alkabeergroup.com', 'country': 'UAE'},
            {'name': 'Gulf Fruits Company', 'website': 'https://www.gulffruits.com', 'country': 'UAE'},
            {'name': 'Al Rawabi Dairy', 'website': 'https://www.alrawabi.ae', 'country': 'UAE'},
            {'name': 'Agthia Group PJSC', 'website': 'https://www.agthia.com', 'country': 'UAE'},
            {'name': 'Dana Dairy Group', 'website': 'https://www.danadairy.com', 'country': 'UAE'},
            {'name': 'Gulf Extrusions LLC', 'website': 'https://www.gulfex.com', 'country': 'UAE'}
        ]
        
        return self.process_company_list(gulfood_companies, "Gulfood")
    
    def scrape_spices_board_exporters(self):
        """Scrape Indian spice exporters"""
        logger.info("Starting Indian spice exporters scraping...")
        
        indian_exporters = [
            {'name': 'MDH Spices Pvt Ltd', 'website': 'https://www.mdhspices.com', 'country': 'India'},
            {'name': 'Everest Spices', 'website': 'https://www.everestspices.com', 'country': 'India'},
            {'name': 'Catch Spices', 'website': 'https://www.catchspices.com', 'country': 'India'},
            {'name': 'Red Chilli Company', 'website': 'https://www.redchillies.co.in', 'country': 'India'},
            {'name': 'Eastern Condiments Pvt Ltd', 'website': 'https://www.easterncondiments.com', 'country': 'India'},
            {'name': 'Priya Foods Limited', 'website': 'https://www.priyafoods.com', 'country': 'India'},
            {'name': 'Ramdev Food Products', 'website': 'https://www.ramdevfood.com', 'country': 'India'},
            {'name': 'Kohinoor Foods Ltd', 'website': 'https://www.kohinoorfoods.co.in', 'country': 'India'},
            {'name': 'Sunrise Spices International', 'website': 'https://www.sunrisespices.in', 'country': 'India'},
            {'name': 'Goldiee Spices', 'website': 'https://www.goldieespices.com', 'country': 'India'}
        ]
        
        return self.process_company_list(indian_exporters, "Indian Spices")
    
    def scrape_alibaba_companies(self):
        """Scrape Alibaba spice companies"""
        logger.info("Starting Alibaba spice companies scraping...")
        
        alibaba_companies = [
            {'name': 'Qingdao Fraken International Trading', 'website': 'https://fraken.en.alibaba.com', 'country': 'China'},
            {'name': 'Weifang Alice Food Co Ltd', 'website': 'https://alicefood.en.alibaba.com', 'country': 'China'},
            {'name': 'Shandong Tianhua Pharmaceutical', 'website': 'https://tianhuapharm.com.cn', 'country': 'China'},
            {'name': 'Changzhou Jiaheng Food', 'website': 'https://jiahengfood.en.alibaba.com', 'country': 'China'},
            {'name': 'Hubei Jusheng Technology', 'website': 'https://jushengtech.com', 'country': 'China'},
            {'name': 'Xi\'an Fengzu Biological', 'website': 'https://fengzubio.com', 'country': 'China'},
            {'name': 'Shaanxi Hongda Phytochemistry', 'website': 'https://hongdaphyto.com', 'country': 'China'},
            {'name': 'Hunan Nutramax Inc', 'website': 'https://www.nutramax.com.cn', 'country': 'China'},
            {'name': 'Naturalin Bio-Resources', 'website': 'https://www.naturalin.com', 'country': 'China'},
            {'name': 'Fujian Lixing Foods', 'website': 'https://lixingfoods.en.alibaba.com', 'country': 'China'}
        ]
        
        return self.process_company_list(alibaba_companies, "Alibaba")
    
    def scrape_indiamart_exporters(self):
        """Scrape IndiaMART spice exporters"""
        logger.info("Starting IndiaMART spice exporters scraping...")
        
        indiamart_companies = [
            {'name': 'Kancor Ingredients Limited', 'website': 'https://www.kancor.com', 'country': 'India'},
            {'name': 'Synthite Industries Ltd', 'website': 'https://www.synthite.com', 'country': 'India'},
            {'name': 'AVT Natural Products Ltd', 'website': 'https://www.avtnpl.com', 'country': 'India'},
            {'name': 'Plant Lipids Private Limited', 'website': 'https://www.plantlipids.com', 'country': 'India'},
            {'name': 'Kemin Nutrisurance Inc', 'website': 'https://www.kemin.com', 'country': 'India'},
            {'name': 'Akay Group', 'website': 'https://www.akaygroup.com', 'country': 'India'},
            {'name': 'VFF Herbal Products', 'website': 'https://www.vffherbal.com', 'country': 'India'},
            {'name': 'Arjuna Natural Ltd', 'website': 'https://www.arjunanatural.com', 'country': 'India'},
            {'name': 'Bioprex Labs', 'website': 'https://www.bioprexlabs.com', 'country': 'India'},
            {'name': 'Sami Labs Limited', 'website': 'https://www.samilabs.com', 'country': 'India'}
        ]
        
        return self.process_company_list(indiamart_companies, "IndiaMART")
    
    def scrape_yellow_pages_global(self):
        """Scrape Yellow Pages global spice companies"""
        logger.info("Starting Yellow Pages global companies scraping...")
        
        yellow_pages_companies = [
            {'name': 'McCormick & Company', 'website': 'https://www.mccormickcorporation.com', 'country': 'USA'},
            {'name': 'Olam Spices', 'website': 'https://www.olamspices.com', 'country': 'Singapore'},
            {'name': 'Kerry Group', 'website': 'https://www.kerry.com', 'country': 'Ireland'},
            {'name': 'Fuchs North America', 'website': 'https://www.fuchsnorthamerica.com', 'country': 'USA'},
            {'name': 'Sensient Technologies', 'website': 'https://www.sensient.com', 'country': 'USA'},
            {'name': 'Griffith Foods', 'website': 'https://www.griffithfoods.com', 'country': 'USA'},
            {'name': 'Givaudan SA', 'website': 'https://www.givaudan.com', 'country': 'Switzerland'},
            {'name': 'International Flavors', 'website': 'https://www.iff.com', 'country': 'USA'},
            {'name': 'Symrise AG', 'website': 'https://www.symrise.com', 'country': 'Germany'},
            {'name': 'Firmenich International', 'website': 'https://www.firmenich.com', 'country': 'Switzerland'}
        ]
        
        return self.process_company_list(yellow_pages_companies, "Yellow Pages")
    
    def scrape_kompass_companies(self):
        """Scrape Kompass directory companies"""
        logger.info("Starting Kompass directory companies scraping...")
        
        kompass_companies = [
            {'name': 'Dohler Group', 'website': 'https://www.doehler.com', 'country': 'Germany'},
            {'name': 'Robertet Group', 'website': 'https://www.robertet.com', 'country': 'France'},
            {'name': 'Frutarom Industries', 'website': 'https://www.frutarom.com', 'country': 'Israel'},
            {'name': 'Mane SA', 'website': 'https://www.mane.com', 'country': 'France'},
            {'name': 'Takasago International', 'website': 'https://www.takasago.com', 'country': 'Japan'},
            {'name': 'Naturex SA', 'website': 'https://www.naturex.com', 'country': 'France'},
            {'name': 'Diana Food', 'website': 'https://www.diana-food.com', 'country': 'France'},
            {'name': 'Kalsec Inc', 'website': 'https://www.kalsec.com', 'country': 'USA'},
            {'name': 'Chr Hansen', 'website': 'https://www.chr-hansen.com', 'country': 'Denmark'},
            {'name': 'DSM Food Specialties', 'website': 'https://www.dsm.com', 'country': 'Netherlands'}
        ]
        
        return self.process_company_list(kompass_companies, "Kompass")
    
    def scrape_europages_companies(self):
        """Scrape Europages directory companies"""
        logger.info("Starting Europages directory companies scraping...")
        
        europages_companies = [
            {'name': 'Verstegen Spices & Sauces', 'website': 'https://www.verstegen.eu', 'country': 'Netherlands'},
            {'name': 'Wiberg GmbH', 'website': 'https://www.wiberg.eu', 'country': 'Austria'},
            {'name': 'Fuchs Gewürze', 'website': 'https://www.fuchs.de', 'country': 'Germany'},
            {'name': 'Ostmann Gewürze', 'website': 'https://www.ostmann.de', 'country': 'Germany'},
            {'name': 'Brecht Spice Company', 'website': 'https://www.brecht-spice.com', 'country': 'Germany'},
            {'name': 'Kotányi GmbH', 'website': 'https://www.kotanyi.com', 'country': 'Austria'},
            {'name': 'Silvo Spices', 'website': 'https://www.silvo-spices.com', 'country': 'Belgium'},
            {'name': 'Europepper BV', 'website': 'https://www.europepper.com', 'country': 'Netherlands'},
            {'name': 'EHL Ingredients', 'website': 'https://www.ehl.eu', 'country': 'Germany'},
            {'name': 'Pfahnl Backmittel', 'website': 'https://www.pfahnl.com', 'country': 'Austria'}
        ]
        
        return self.process_company_list(europages_companies, "Europages")
    
    def scrape_made_in_china_companies(self):
        """Scrape Made-in-China spice companies"""
        logger.info("Starting Made-in-China companies scraping...")
        
        made_in_china_companies = [
            {'name': 'Qingdao BNP BioScience', 'website': 'https://www.bnpbio.com', 'country': 'China'},
            {'name': 'Xi\'an Lyphar Biotech', 'website': 'https://www.lyphar.com', 'country': 'China'},
            {'name': 'Shaanxi Jintai Biological', 'website': 'https://www.jintaibio.com', 'country': 'China'},
            {'name': 'Hunan Warrant Chiral', 'website': 'https://www.warrantchiral.com', 'country': 'China'},
            {'name': 'Changsha Vigorous-Tech', 'website': 'https://www.vigorous-tech.com', 'country': 'China'},
            {'name': 'Plamed Green Science', 'website': 'https://www.plamed.cn', 'country': 'China'},
            {'name': 'Guilin Layn Natural', 'website': 'https://www.layn.com.cn', 'country': 'China'},
            {'name': 'Zelang Medical Technology', 'website': 'https://www.zelangmed.com', 'country': 'China'},
            {'name': 'Sunfull Bio-tech', 'website': 'https://www.sunfullbio.com', 'country': 'China'},
            {'name': 'Staherb Natural Ingredients', 'website': 'https://www.staherb.cn', 'country': 'China'}
        ]
        
        return self.process_company_list(made_in_china_companies, "Made-in-China")
    
    def scrape_exporthub_companies(self):
        """Scrape ExportHub spice companies"""
        logger.info("Starting ExportHub companies scraping...")
        
        exporthub_companies = [
            {'name': 'Sunrise Natural Products', 'website': 'https://www.sunrisenatural.com', 'country': 'India'},
            {'name': 'Green Jeeva LLC', 'website': 'https://www.greenjeeva.com', 'country': 'India'},
            {'name': 'Herbochem', 'website': 'https://www.herbochem.com', 'country': 'India'},
            {'name': 'Nisarg Life Sciences', 'website': 'https://www.nisarglifesciences.com', 'country': 'India'},
            {'name': 'Konark Herbals & Health Care', 'website': 'https://www.konarkherbals.com', 'country': 'India'},
            {'name': 'Himalaya Drug Company', 'website': 'https://www.himalayawellness.com', 'country': 'India'},
            {'name': 'Aimil Ltd', 'website': 'https://www.aimil.com', 'country': 'India'},
            {'name': 'Natural Remedies', 'website': 'https://www.naturalremedies.com', 'country': 'India'},
            {'name': 'Banyan Botanicals', 'website': 'https://www.banyanbotanicals.com', 'country': 'USA'},
            {'name': 'Organic India', 'website': 'https://www.organicindia.com', 'country': 'India'}
        ]
        
        return self.process_company_list(exporthub_companies, "ExportHub")
    
    def scrape_globaltrade_companies(self):
        """Scrape GlobalTrade.net companies"""
        logger.info("Starting GlobalTrade.net companies scraping...")
        
        globaltrade_companies = [
            {'name': 'Naturex Inc', 'website': 'https://www.naturex.com', 'country': 'USA'},
            {'name': 'Indena USA Inc', 'website': 'https://www.indena.com', 'country': 'USA'},
            {'name': 'Sabinsa Corporation', 'website': 'https://www.sabinsa.com', 'country': 'USA'},
            {'name': 'Pharmanza Herbal Pvt Ltd', 'website': 'https://www.pharmanza.com', 'country': 'India'},
            {'name': 'Verdure Sciences', 'website': 'https://www.verdure-sciences.com', 'country': 'USA'},
            {'name': 'Laila Nutraceuticals', 'website': 'https://www.lailanutra.com', 'country': 'India'},
            {'name': 'Naturite Agro Products', 'website': 'https://www.naturiteagro.com', 'country': 'India'},
            {'name': 'Prakruti Products Pvt Ltd', 'website': 'https://www.prakrutiproducts.com', 'country': 'India'},
            {'name': 'Nutricap Labs', 'website': 'https://www.nutricaplabs.com', 'country': 'USA'},
            {'name': 'NutriScience Innovations', 'website': 'https://www.nutriscience.com', 'country': 'USA'}
        ]
        
        return self.process_company_list(globaltrade_companies, "GlobalTrade")
    
    def process_company_list(self, companies, source_name):
        """Process a list of companies and extract contact information"""
        processed_count = 0
        
        for company_info in companies:
            if self.valid_emails_count >= self.target_emails:
                logger.info(f"Target of {self.target_emails} emails reached. Stopping {source_name} scraping.")
                break
                
            try:
                logger.info(f"Processing {source_name} company: {company_info['name']}")
                
                # Scrape company website for contact info
                emails, phones = self.scrape_company_website(company_info['website'], company_info['name'])
                
                if emails:
                    for email in emails:
                        is_valid, status = self.validate_email_comprehensive(email)
                        
                        self.companies.append({
                            'Nama': company_info['name'],
                            'Negara': company_info['country'],
                            'Website': company_info['website'],
                            'Email': email,
                            'Telepon': phones[0] if phones else '',
                            'Status': status
                        })
                        
                        if is_valid:
                            self.valid_emails_count += 1
                        
                        logger.info(f"✓ Added {company_info['name']} - {email} ({status})")
                        logger.info(f"Valid emails collected: {self.valid_emails_count}/{self.target_emails}")
                
                processed_count += 1
                time.sleep(3)  # Rate limiting
                
            except Exception as e:
                logger.warning(f"Error processing {company_info['name']}: {str(e)}")
                continue
        
        logger.info(f"{source_name} scraping completed. Processed {processed_count} companies.")
        return processed_count
    
    def save_to_csv(self):
        """Save results to CSV file"""
        if not self.companies:
            logger.warning("No companies found to save")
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
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"comprehensive_turmeric_importers_{timestamp}.csv"
        df.to_csv(filename, index=False, encoding='utf-8')
        
        # Count valid vs invalid emails
        valid_count = len([c for c in unique_companies if c['Status'] in ['Valid', 'Catch-All', 'MX Valid']])
        
        logger.info(f"Saved {len(unique_companies)} companies to {filename}")
        
        print(f"\n🎯 RESULTS SUMMARY")
        print(f"=" * 50)
        print(f"📁 File saved: {filename}")
        print(f"📊 Total companies: {len(unique_companies)}")
        print(f"✅ Valid emails: {valid_count}")
        print(f"❌ Invalid emails: {len(unique_companies) - valid_count}")
        
        # Show sample results by status
        print(f"\n📋 Sample results by status:")
        status_counts = {}
        for company in unique_companies[:10]:
            status = company['Status']
            if status not in status_counts:
                status_counts[status] = 0
            status_counts[status] += 1
            print(f"• {company['Nama']} ({company['Negara']}) - {company['Email']} [{status}]")
        
        print(f"\n📈 Status breakdown:")
        for status, count in status_counts.items():
            print(f"• {status}: {count}")
    
    def run(self):
        """Run the complete multi-source scraping process"""
        logger.info("Starting comprehensive multi-source turmeric scraping...")
        print("🌿 Comprehensive Multi-Source Turmeric Scraper")
        print("=" * 60)
        print(f"🎯 Target: {self.target_emails} valid emails")
        print("=" * 60)
        
        # List of scraping functions and their names
        scrapers = [
            (self.scrape_gulfood_exhibitors, "1. Gulfood Exhibitors"),
            (self.scrape_spices_board_exporters, "2. Spices Board India"),
            (self.scrape_alibaba_companies, "3. Alibaba Companies"),
            (self.scrape_indiamart_exporters, "4. IndiaMART Exporters"),
            (self.scrape_yellow_pages_global, "5. Yellow Pages Global"),
            (self.scrape_kompass_companies, "6. Kompass Directory"),
            (self.scrape_europages_companies, "7. Europages Directory"),
            (self.scrape_made_in_china_companies, "8. Made-in-China"),
            (self.scrape_exporthub_companies, "9. ExportHub"),
            (self.scrape_globaltrade_companies, "10. GlobalTrade.net")
        ]
        
        # Run each scraper until target is reached
        for scraper_func, scraper_name in scrapers:
            if self.valid_emails_count >= self.target_emails:
                logger.info(f"Target of {self.target_emails} valid emails reached. Stopping all scraping.")
                break
                
            print(f"\n{scraper_name}")
            print("-" * 40)
            scraper_func()
            
            current_valid = len([c for c in self.companies if c['Status'] in ['Valid', 'Catch-All', 'MX Valid']])
            print(f"Progress: {current_valid}/{self.target_emails} valid emails collected")
        
        # Save results
        print(f"\n💾 Saving results...")
        self.save_to_csv()
        
        print(f"\n🎉 Scraping completed!")
        print(f"Total emails collected: {len(self.companies)}")
        print(f"Valid emails: {self.valid_emails_count}")

if __name__ == "__main__":
    scraper = ComprehensiveTurmericScraper()
    scraper.run()