#!/usr/bin/env python3
"""
Product Catalog Scraper + Shopify/WooCommerce CSV Formatter.

Scrapes product catalogs from e-commerce sites and outputs import-ready
CSV files for Shopify or WooCommerce.

Usage:
    python scraper.py --url https://books.toscrape.com --format shopify
    python scraper.py --url https://books.toscrape.com --format woocommerce --output products.csv
    python scraper.py --url https://books.toscrape.com --download-images --output-dir ./export
"""

import argparse
import csv
import hashlib
import logging
import os
import re
import time
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from tqdm import tqdm

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

SHOPIFY_HEADERS = [
    "Handle", "Title", "Body (HTML)", "Vendor", "Type", "Tags",
    "Published", "Option1 Name", "Option1 Value", "Variant SKU",
    "Variant Price", "Variant Compare At Price", "Variant Requires Shipping",
    "Variant Taxable", "Image Src", "Image Position", "SEO Title", "SEO Description",
]

WOOCOMMERCE_HEADERS = [
    "ID", "Type", "SKU", "Name", "Published", "Short description",
    "Description", "Regular price", "Sale price", "Categories", "Tags",
    "Images", "Stock", "Backorders allowed?",
]


def slugify(text: str) -> str:
    """Create a URL-safe handle from text."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def scrape_books_toscrape(base_url: str, max_pages: int = 50) -> list[dict]:
    """Scrape books.toscrape.com (demo target)."""
    products = []
    page = 1
    session = requests.Session()
    session.headers["User-Agent"] = "CatalogScraper/1.0"

    with tqdm(desc="Scraping pages", unit="page") as pbar:
        while page <= max_pages:
            url = f"{base_url}/catalogue/page-{page}.html" if page > 1 else f"{base_url}/index.html"
            try:
                resp = session.get(url, timeout=15)
                if resp.status_code == 404:
                    break
                resp.raise_for_status()
            except requests.RequestException as e:
                logger.warning(f"Page {page} failed: {e}")
                break

            soup = BeautifulSoup(resp.text, "html.parser")
            articles = soup.select("article.product_pod")
            if not articles:
                break

            for article in articles:
                title_tag = article.select_one("h3 a")
                price_tag = article.select_one(".price_color")
                img_tag = article.select_one("img")
                rating_tag = article.select_one("p.star-rating")
                avail_tag = article.select_one(".availability")

                title = title_tag["title"] if title_tag else "Unknown"
                detail_url = urljoin(url, title_tag["href"]) if title_tag else ""
                price = price_tag.text.strip().replace("£", "") if price_tag else "0.00"
                img_url = urljoin(base_url, img_tag["src"].replace("../", "")) if img_tag else ""
                rating = rating_tag["class"][1] if rating_tag else "Zero"
                availability = avail_tag.text.strip() if avail_tag else "Unknown"

                # Fetch detail page for description
                description = ""
                category = "Books"
                if detail_url:
                    try:
                        detail = session.get(detail_url, timeout=10)
                        detail_soup = BeautifulSoup(detail.text, "html.parser")
                        desc_tag = detail_soup.select_one("#product_description ~ p")
                        description = desc_tag.text.strip() if desc_tag else ""
                        breadcrumb = detail_soup.select("ul.breadcrumb li")
                        if len(breadcrumb) >= 3:
                            category = breadcrumb[2].text.strip()
                        time.sleep(0.2)
                    except Exception:
                        pass

                products.append({
                    "title": title,
                    "handle": slugify(title),
                    "price": price,
                    "description": description,
                    "image_url": img_url,
                    "category": category,
                    "availability": "In Stock" in availability,
                    "rating": rating,
                    "source_url": detail_url,
                    "sku": hashlib.md5(title.encode()).hexdigest()[:8].upper(),
                })

            page += 1
            pbar.update(1)
            time.sleep(0.3)

    logger.info(f"Scraped {len(products)} products from {page - 1} pages")
    return products


def to_shopify_csv(products: list[dict], output: Path):
    """Export products in Shopify import CSV format."""
    with open(output, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=SHOPIFY_HEADERS)
        writer.writeheader()
        for p in products:
            writer.writerow({
                "Handle": p["handle"],
                "Title": p["title"],
                "Body (HTML)": f"<p>{p['description']}</p>" if p["description"] else "",
                "Vendor": "Imported",
                "Type": p["category"],
                "Tags": f"{p['category']}, {p['rating']}-star",
                "Published": "TRUE" if p["availability"] else "FALSE",
                "Option1 Name": "Title",
                "Option1 Value": "Default Title",
                "Variant SKU": p["sku"],
                "Variant Price": p["price"],
                "Variant Compare At Price": "",
                "Variant Requires Shipping": "FALSE",
                "Variant Taxable": "TRUE",
                "Image Src": p["image_url"],
                "Image Position": "1",
                "SEO Title": p["title"],
                "SEO Description": p["description"][:160] if p["description"] else "",
            })
    logger.info(f"✅ Shopify CSV written to {output} ({len(products)} products)")


def to_woocommerce_csv(products: list[dict], output: Path):
    """Export products in WooCommerce import CSV format."""
    with open(output, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=WOOCOMMERCE_HEADERS)
        writer.writeheader()
        for i, p in enumerate(products, 1):
            writer.writerow({
                "ID": i,
                "Type": "simple",
                "SKU": p["sku"],
                "Name": p["title"],
                "Published": 1 if p["availability"] else 0,
                "Short description": p["description"][:200] if p["description"] else "",
                "Description": p["description"],
                "Regular price": p["price"],
                "Sale price": "",
                "Categories": p["category"],
                "Tags": f"{p['rating']}-star",
                "Images": p["image_url"],
                "Stock": "instock" if p["availability"] else "outofstock",
                "Backorders allowed?": 0,
            })
    logger.info(f"✅ WooCommerce CSV written to {output} ({len(products)} products)")


def download_images(products: list[dict], output_dir: Path):
    """Download all product images to a local directory."""
    img_dir = output_dir / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    for p in tqdm(products, desc="Downloading images"):
        if not p["image_url"]:
            continue
        ext = Path(p["image_url"]).suffix or ".jpg"
        dest = img_dir / f"{p['sku']}{ext}"
        try:
            resp = requests.get(p["image_url"], timeout=10)
            resp.raise_for_status()
            dest.write_bytes(resp.content)
        except Exception as e:
            logger.warning(f"Image download failed for {p['title']}: {e}")


def main():
    parser = argparse.ArgumentParser(description="Product Catalog Scraper + E-commerce CSV Formatter")
    parser.add_argument("--url", default="https://books.toscrape.com", help="Target catalog URL")
    parser.add_argument("--format", choices=["shopify", "woocommerce"], default="shopify", help="Output CSV format")
    parser.add_argument("--output", help="Output CSV path (default: auto-generated)")
    parser.add_argument("--output-dir", default=".", help="Output directory for images")
    parser.add_argument("--max-pages", type=int, default=50, help="Max pages to scrape")
    parser.add_argument("--download-images", action="store_true", help="Download product images locally")
    args = parser.parse_args()

    products = scrape_books_toscrape(args.url, args.max_pages)
    if not products:
        logger.error("No products scraped.")
        return

    output = Path(args.output) if args.output else Path(f"products_{args.format}.csv")
    if args.format == "shopify":
        to_shopify_csv(products, output)
    else:
        to_woocommerce_csv(products, output)

    if args.download_images:
        download_images(products, Path(args.output_dir))


if __name__ == "__main__":
    main()
