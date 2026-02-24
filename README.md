# 🛒 Product Catalog Scraper + Shopify/WooCommerce CSV Formatter

Scrapes product data from e-commerce catalogs and outputs import-ready CSV files for Shopify or WooCommerce. Includes image downloading and organized exports.

## Features

- **Full pagination support** — scrapes all pages automatically
- **Shopify CSV format** — Handle, Title, Body, Variant SKU, Price, Image Src, etc.
- **WooCommerce CSV format** — compatible with WooCommerce Product Importer
- **Image downloading** — fetches all product images into organized folders
- **Progress bars** — visual feedback via tqdm
- **Rate limiting** — respectful scraping with delays between requests
- **Detail page scraping** — fetches full descriptions and categories

## Quick Start

```bash
pip install -r requirements.txt

# Scrape demo catalog → Shopify CSV
python scraper.py --format shopify

# Scrape → WooCommerce CSV
python scraper.py --format woocommerce

# With image downloads
python scraper.py --format shopify --download-images --output-dir ./export
```

## Output

```
products_shopify.csv     # Ready for Shopify Admin > Products > Import
products_woocommerce.csv # Ready for WooCommerce > Products > Import
export/images/           # Downloaded product images (optional)
```

## Sample Shopify CSV Output

| Handle | Title | Variant Price | Image Src | Type |
|--------|-------|--------------|-----------|------|
| a-light-in-the-attic | A Light in the Attic | 51.77 | https://... | Default |
| tipping-the-velvet | Tipping the Velvet | 53.74 | https://... | Historical Fiction |

## Adapting to Other Sites

The scraper is modular — swap out `scrape_books_toscrape()` with a function for your target site. The CSV formatters work with any product data that follows the internal schema:

```python
{
    "title": str,
    "handle": str,
    "price": str,
    "description": str,
    "image_url": str,
    "category": str,
    "availability": bool,
    "sku": str,
}
```

## License

MIT
