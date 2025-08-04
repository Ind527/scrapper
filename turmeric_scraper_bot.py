#!/usr/bin/env python3
"""
Bot Python untuk scraping data importir kunyit dari TradeKey dan situs legal lainnya.
Menggunakan validasi email 3 tingkat dan delay anti-bot.

Fitur:
- Scrape multiple halaman (configurable)
- Validasi email: syntax, MX record, SMTP ping
- Export ke CSV dengan nama file "importir_kunyit_valid.csv"
- Delay antar request (2-3 detik default)
- Progress logging
- Modular dan mudah dikonfigurasi

Dependencies: requests, beautifulsoup4, pandas, dnspython, selenium, webdriver-manager

Author: Replit AI Assistant
Date: August 2025
"""

import sys
import os
import pandas as pd
import logging
from datetime import datetime
from web_scraper import TurmericImporterScraper
from email_validator import EmailValidator

# Konfigurasi logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('turmeric_scraper.log'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

class TurmericScraperBot:
    """Bot utama untuk scraping importir kunyit"""
    
    def __init__(self):
        # Konfigurasi default (bisa diubah sesuai kebutuhan)
        self.config = {
            'max_pages': 50,  # Maksimal halaman yang di-scrape
            'keyword': 'turmeric',  # Kata kunci pencarian
            'delay_range': (2, 4),  # Delay antar request (min, max) dalam detik
            'output_file': 'importir_kunyit_valid.csv',  # File output
            'validate_syntax': True,  # Validasi syntax email
            'validate_mx': True,  # Validasi MX record
            'validate_smtp': False,  # Validasi SMTP (opsional, lebih lambat)
            'sources': ['tradekey']  # Sumber scraping
        }
        
        self.scraper = None
        self.results = {
            'total_scraped': 0,
            'valid_emails': 0,
            'companies': [],
            'failed_validations': []
        }
    
    def print_banner(self):
        """Tampilkan banner bot"""
        banner = """
╔══════════════════════════════════════════════════════════════╗
║              🌿 TURMERIC IMPORTER SCRAPER BOT 🌿              ║
╠══════════════════════════════════════════════════════════════╣
║  • Scrape data importir kunyit dari TradeKey & situs legal   ║
║  • Validasi email 3 tingkat (syntax, MX, SMTP)              ║
║  • Export ke CSV dengan email valid                          ║
║  • Anti-bot delay & progress logging                         ║
╚══════════════════════════════════════════════════════════════╝
        """
        print(banner)
    
    def configure_from_args(self):
        """Konfigurasi dari command line arguments"""
        import argparse
        
        parser = argparse.ArgumentParser(
            description='Bot scraper importir kunyit dengan validasi email',
            formatter_class=argparse.RawDescriptionHelpFormatter,
            epilog="""
Contoh penggunaan:
  python turmeric_scraper_bot.py                    # Default settings
  python turmeric_scraper_bot.py --pages 30         # Scrape 30 halaman
  python turmeric_scraper_bot.py --keyword "spice"  # Ganti keyword
  python turmeric_scraper_bot.py --smtp             # Aktifkan SMTP validation
  python turmeric_scraper_bot.py --output my_data.csv  # Custom output file
            """
        )
        
        parser.add_argument('--pages', '-p', type=int, default=self.config['max_pages'],
                          help=f'Maksimal halaman yang di-scrape (default: {self.config["max_pages"]})')
        
        parser.add_argument('--keyword', '-k', type=str, default=self.config['keyword'],
                          help=f'Kata kunci pencarian (default: {self.config["keyword"]})')
        
        parser.add_argument('--output', '-o', type=str, default=self.config['output_file'],
                          help=f'File output CSV (default: {self.config["output_file"]})')
        
        parser.add_argument('--delay-min', type=int, default=self.config['delay_range'][0],
                          help=f'Delay minimum antar request dalam detik (default: {self.config["delay_range"][0]})')
        
        parser.add_argument('--delay-max', type=int, default=self.config['delay_range'][1],
                          help=f'Delay maksimum antar request dalam detik (default: {self.config["delay_range"][1]})')
        
        parser.add_argument('--no-syntax', action='store_true',
                          help='Disable syntax validation')
        
        parser.add_argument('--no-mx', action='store_true',
                          help='Disable MX record validation')
        
        parser.add_argument('--smtp', action='store_true',
                          help='Enable SMTP validation (lebih lambat tapi lebih akurat)')
        
        parser.add_argument('--verbose', '-v', action='store_true',
                          help='Enable verbose logging')
        
        args = parser.parse_args()
        
        # Update konfigurasi berdasarkan arguments
        self.config.update({
            'max_pages': args.pages,
            'keyword': args.keyword,
            'output_file': args.output,
            'delay_range': (args.delay_min, args.delay_max),
            'validate_syntax': not args.no_syntax,
            'validate_mx': not args.no_mx,
            'validate_smtp': args.smtp
        })
        
        if args.verbose:
            logging.getLogger().setLevel(logging.DEBUG)
        
        logger.info(f"Konfigurasi bot: {self.config}")
    
    def initialize_scraper(self):
        """Inisialisasi scraper dengan konfigurasi"""
        try:
            logger.info("Menginisialisasi scraper...")
            self.scraper = TurmericImporterScraper(delay_range=self.config['delay_range'])
            logger.info("✅ Scraper berhasil diinisialisasi")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error inisialisasi scraper: {str(e)}")
            return False
    
    def run_scraping(self):
        """Jalankan proses scraping"""
        logger.info("🚀 Memulai proses scraping...")
        logger.info(f"Target: {self.config['max_pages']} halaman untuk keyword '{self.config['keyword']}'")
        
        try:
            # Scraping dari TradeKey
            logger.info("📥 Scraping data dari TradeKey...")
            if self.scraper:
                companies = self.scraper.scrape_tradekey_buyers(
                    max_pages=self.config['max_pages'],
                    keyword=self.config['keyword']
                )
            else:
                companies = []
            
            if not companies:
                logger.warning("⚠️  Tidak ditemukan data perusahaan")
                return False
            
            logger.info(f"✅ Berhasil scraping {len(companies)} perusahaan")
            self.results['total_scraped'] = len(companies)
            
            # Validasi email
            logger.info("🔍 Memulai validasi email...")
            if self.scraper:
                valid_companies = self.scraper.validate_scraped_emails(
                    companies,
                    check_syntax=self.config['validate_syntax'],
                    check_mx=self.config['validate_mx'],
                    check_smtp=self.config['validate_smtp']
                )
            else:
                valid_companies = []
            
            self.results['valid_emails'] = len(valid_companies)
            self.results['companies'] = valid_companies
            
            # Identifikasi email yang gagal validasi
            failed_emails = [c for c in companies if c not in valid_companies]
            self.results['failed_validations'] = failed_emails
            
            logger.info(f"✅ Validasi selesai: {len(valid_companies)}/{len(companies)} email valid")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Error dalam scraping: {str(e)}")
            return False
    
    def save_results(self):
        """Simpan hasil ke CSV"""
        if not self.results['companies']:
            logger.warning("⚠️  Tidak ada data valid untuk disimpan")
            return False
        
        try:
            logger.info(f"💾 Menyimpan hasil ke {self.config['output_file']}...")
            
            # Konversi ke DataFrame
            df = pd.DataFrame(self.results['companies'])
            
            # Tambahkan metadata
            df['scraped_date'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            df['scraped_keyword'] = self.config['keyword']
            
            # Reorder kolom untuk output yang lebih baik
            column_order = [
                'name', 'email', 'phone', 'country', 'contact_person', 
                'address', 'website', 'product_details', 'source',
                'email_valid', 'scraped_date', 'scraped_keyword'
            ]
            
            # Filter kolom yang ada
            available_columns = [col for col in column_order if col in df.columns]
            df = df[available_columns]
            
            # Simpan ke CSV
            df.to_csv(self.config['output_file'], index=False, encoding='utf-8')
            
            logger.info(f"✅ Berhasil menyimpan {len(df)} perusahaan ke {self.config['output_file']}")
            
            # Simpan juga log validasi yang gagal (untuk debugging)
            if self.results['failed_validations']:
                failed_file = self.config['output_file'].replace('.csv', '_failed.csv')
                df_failed = pd.DataFrame(self.results['failed_validations'])
                df_failed.to_csv(failed_file, index=False, encoding='utf-8')
                logger.info(f"📋 Log email gagal disimpan ke {failed_file}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Error menyimpan hasil: {str(e)}")
            return False
    
    def print_summary(self):
        """Tampilkan ringkasan hasil"""
        print("\n" + "="*60)
        print("📊 RINGKASAN HASIL SCRAPING")
        print("="*60)
        print(f"🎯 Keyword: {self.config['keyword']}")
        print(f"📄 Halaman di-scrape: {self.config['max_pages']}")
        print(f"🏢 Total perusahaan ditemukan: {self.results['total_scraped']}")
        print(f"✅ Email valid: {self.results['valid_emails']}")
        print(f"❌ Email tidak valid: {self.results['total_scraped'] - self.results['valid_emails']}")
        
        if self.results['total_scraped'] > 0:
            success_rate = (self.results['valid_emails'] / self.results['total_scraped']) * 100
            print(f"📈 Success rate: {success_rate:.1f}%")
        
        print(f"💾 File output: {self.config['output_file']}")
        print(f"⏰ Selesai pada: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("="*60)
        
        # Tampilkan beberapa contoh hasil
        if self.results['companies']:
            print("\n📋 CONTOH HASIL (5 perusahaan pertama):")
            print("-" * 60)
            for i, company in enumerate(self.results['companies'][:5], 1):
                print(f"{i}. {company.get('name', 'N/A')} - {company.get('email', 'N/A')}")
                print(f"   Country: {company.get('country', 'N/A')} | Phone: {company.get('phone', 'N/A')}")
                print()
    
    def cleanup(self):
        """Bersihkan resources"""
        if self.scraper:
            self.scraper.close()
            logger.info("🧹 Scraper resources dibersihkan")
    
    def run(self):
        """Jalankan bot scraper"""
        try:
            self.print_banner()
            self.configure_from_args()
            
            if not self.initialize_scraper():
                return False
            
            if not self.run_scraping():
                return False
            
            if not self.save_results():
                return False
            
            self.print_summary()
            return True
            
        except KeyboardInterrupt:
            logger.info("\n⏹️  Bot dihentikan oleh user")
            return False
            
        except Exception as e:
            logger.error(f"❌ Error tidak terduga: {str(e)}")
            return False
            
        finally:
            self.cleanup()

def main():
    """Entry point utama"""
    bot = TurmericScraperBot()
    success = bot.run()
    
    if success:
        print("\n🎉 Bot scraper selesai dengan sukses!")
        print(f"📁 Cek file {bot.config['output_file']} untuk hasil scraping")
        sys.exit(0)
    else:
        print("\n❌ Bot scraper gagal. Cek log untuk detail error.")
        sys.exit(1)

if __name__ == "__main__":
    main()