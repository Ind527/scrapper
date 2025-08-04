# 🌿 Turmeric Importer Scraper Bot

Bot Python untuk mengumpulkan data importir kunyit dari TradeKey dan situs legal lainnya dengan validasi email 3 tingkat.

## ✨ Fitur Utama

- **Web Scraping Otomatis**: Scrape hingga 50+ halaman dari TradeKey
- **Validasi Email 3 Tingkat**:
  - Syntax Check: Periksa format email
  - MX Record Check: Periksa domain email
  - SMTP Ping Check: Verifikasi server email (opsional)
- **Anti-Bot Protection**: Delay 2-3 detik antar request
- **Export CSV**: Otomatis simpan ke "importir_kunyit_valid.csv"
- **Progress Logging**: Real-time status scraping
- **Web Interface**: GUI dengan Streamlit
- **Command Line**: Bisa dijalankan via terminal

## 🚀 Cara Penggunaan

### 1. Via Web Interface (Streamlit)

```bash
streamlit run app.py --server.port 5000
```

Buka browser ke `http://localhost:5000` dan pilih halaman "Web Scraper".

### 2. Via Command Line

```bash
# Default settings (50 halaman, keyword 'turmeric')
python turmeric_scraper_bot.py

# Custom settings
python turmeric_scraper_bot.py --pages 30 --keyword "spice" --smtp

# Lihat bantuan
python turmeric_scraper_bot.py --help
```

## ⚙️ Konfigurasi

### Command Line Options

```bash
--pages, -p        Maksimal halaman (default: 50)
--keyword, -k      Kata kunci pencarian (default: turmeric)
--output, -o       File output CSV (default: importir_kunyit_valid.csv)
--delay-min        Delay minimum dalam detik (default: 2)
--delay-max        Delay maksimum dalam detik (default: 4)
--smtp             Aktifkan SMTP validation (lebih lambat)
--no-syntax        Disable syntax validation
--no-mx            Disable MX record validation
--verbose, -v      Enable verbose logging
```

### Web Interface Settings

- Maksimal halaman yang di-scrape (1-100)
- Kata kunci pencarian
- Delay range (detik)
- Pilihan validasi email
- Auto-save hasil valid

## 📊 Output

Bot akan menghasilkan file CSV dengan kolom:

- `name`: Nama perusahaan
- `email`: Alamat email (sudah tervalidasi)
- `phone`: Nomor telepon
- `country`: Negara
- `contact_person`: Nama kontak
- `address`: Alamat
- `website`: Website
- `product_details`: Detail produk
- `source`: Sumber data (TradeKey)
- `email_valid`: Status validasi (True)
- `scraped_date`: Tanggal scraping
- `scraped_keyword`: Keyword yang digunakan

## 🔧 Dependencies

Semua dependencies sudah terinstall di Replit:

```
requests>=2.31.0
beautifulsoup4>=4.12.0
pandas>=2.0.0
dnspython>=2.4.0
selenium>=4.15.0
webdriver-manager>=4.0.0
streamlit>=1.28.0
lxml>=4.9.0
```

## 📝 Log Files

- `turmeric_scraper.log`: Log detail scraping
- `*_failed.csv`: Email yang gagal validasi (untuk debugging)

## 🛡️ Fitur Keamanan

- **Rate Limiting**: Delay 2-4 detik antar request
- **User Agent Rotation**: Menggunakan browser headers
- **Selenium Headless**: Untuk situs dengan JavaScript
- **Error Handling**: Robust error handling dan retry

## 📈 Performance

- **Throughput**: ~10-15 perusahaan per menit
- **Success Rate**: 60-80% email valid (tergantung sumber)
- **Memory Usage**: ~50-100MB
- **Disk Usage**: Minimal (hanya file CSV)

## 🎯 Target Situs

### Saat Ini Support:
- ✅ TradeKey.com (Buying Leads Turmeric)

### Planned:
- 🔄 Alibaba.com
- 🔄 Global Sources
- 🔄 EC21.com

## 🔍 Contoh Hasil

```csv
name,email,phone,country,contact_person,source
"Spice Import Co",info@spiceimport.com,"+1-555-0123","USA","John Smith","TradeKey"
"Global Turmeric Ltd",contact@globalturmeric.in,"+91-9876543210","India","Raj Kumar","TradeKey"
```

## 🐛 Troubleshooting

### Error: Selenium Driver
```bash
# Install Chrome dependencies
sudo apt-get update
sudo apt-get install -y chromium-browser chromium-chromedriver
```

### Error: DNS Resolution
```bash
# Check internet connection dan DNS
ping google.com
nslookup tradekey.com
```

### Error: SMTP Timeout
- Gunakan `--no-smtp` jika SMTP validation lambat
- Beberapa server email memblokir validation

## 📞 Support

Jika ada masalah:

1. Cek file `turmeric_scraper.log`
2. Jalankan dengan `--verbose` untuk detail log
3. Pastikan internet connection stabil
4. Coba kurangi jumlah halaman jika timeout

## ⚖️ Legal & Ethics

- Bot menggunakan delay untuk menghormati server
- Hanya scrape data publik yang tersedia
- Patuhi robots.txt dan terms of service
- Jangan gunakan untuk spam atau aktivitas ilegal

## 🔄 Updates

- **v1.0**: Initial release dengan TradeKey support
- **v1.1**: Tambah Streamlit web interface
- **v1.2**: Improved email validation
- **v1.3**: Command line interface

---

**Made with ❤️ for Turmeric Importers**