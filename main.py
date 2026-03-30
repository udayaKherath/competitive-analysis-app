"""Main script to run all scrapers and merge into one JSON - OPTIMIZED"""
import json
import pandas as pd
from utils.playwright_utils import create_browser
from utils.llm_extractor import extract_product_info_with_llm_singer, extract_product_info_with_llm_brownsdeals, llm
from utils.tavily_search import get_multiple_products_singer, get_multiple_products_brownsdeals, get_multiple_products_buyabans
from scrapers.singer_scraper import SingerScraper
from scrapers.abans_scraper import BuyabansScraper
from scrapers.browns_scraper import BrownsDealsScraper
from config import Config

def scrape_retailer_with_search_singer(page, scraper_class, product_info_file="product_info.json", 
                                 fallback_urls=None, debug=False):
    """
    Search for products using Tavily, then scrape them
    OPTIMIZED: Reuses existing page instead of creating new browser
    """
    products = []
    
    try:
        # Create scraper with existing page
        scraper = scraper_class(page)
        retailer_name = scraper.retailer_name
        
        print(f"\n{'='*60}")
        print(f"Step 1: Searching products for {retailer_name} using Tavily")
        print(f"{'='*60}")
        
        # Search for products using Tavily
        search_df = get_multiple_products_singer(product_info_file, retailer_name)
        
        if search_df.empty and fallback_urls:
            print(f"\n⚠️ Tavily search failed, using fallback URLs...")
            search_df = pd.DataFrame([
                {
                    'searched_product': product_name,
                    'title': product_name,
                    'url': url,
                    'raw_content': None
                }
                for product_name, url in fallback_urls.items()
            ])
        
        if search_df.empty:
            print(f"❌ No URLs found for {retailer_name}")
            return []
        
        print(f"\n{'='*60}")
        print(f"Step 2: Scraping {len(search_df)} products from {retailer_name}")
        print(f"{'='*60}")
        
        for i, row in search_df.iterrows():
            url = row['url']
            product_name = row['searched_product']
            
            print(f"\n[{i+1}/{len(search_df)}] {product_name}")
            print(f"  URL: {url}")
            
            # Check if we should use LLM extraction
            if pd.notna(row.get('raw_content')) and Config.USE_LLM_EXTRACTION:
                print(f"  🤖 Using LLM extraction (raw_content available)")
                product = extract_product_info_with_llm_singer(row['raw_content'], llm, debug=debug)

                title = product['title']
                temp_url = fallback_urls.get(title)
                temp_product = scraper.scrape_product(temp_url)
                product['availability'] = temp_product['availability']

                if not product:
                    print(f"  ⚠️ LLM extraction failed, falling back to scraping")
                    product = scraper.scrape_product(url, debug=debug)
                else:
                    product['url'] = url
            else:
                # Regular scraping
                product = scraper.scrape_product(url, debug=debug)
        
            # Add searched product name to result
            product['searched_product'] = product_name
            products.append(product)
            
            if product['success']:
                print(f"  ✓ {product['title'][:60]}...")
            else:
                print(f"  ✗ Failed: {product.get('warranty', ['Unknown error'])[0]}")
        
        print(f"\n{'='*60}")
        print(f"Completed {retailer_name}: {len(products)} products scraped")
        print(f"{'='*60}")
        
    except Exception as e:
        print(f"Error in scrape_retailer_with_search: {str(e)}")
        import traceback
        traceback.print_exc()
    
    return products


def scrape_retailer_with_search_brownsdeals(page, scraper_class, product_info_file="product_info.json",
                                            fallback_urls=None, debug=False):
    """
    Search for products using Tavily, then scrape them
    OPTIMIZED: Reuses existing page instead of creating new browser
    """
    products = []

    try:
        # Create scraper with existing page
        scraper = scraper_class(page)
        retailer_name = scraper.retailer_name
        
        print(f"\n{'='*60}")
        print(f"Step 1: Searching products for {retailer_name} using Tavily")
        print(f"{'='*60}")

        # Search for products using Tavily
        search_df = get_multiple_products_brownsdeals(product_info_file, retailer_name)
        
        with open(product_info_file, "r") as f:
            data = json.load(f)
        for retailer in data['retailers']:
            if retailer["retailer"] == retailer_name:
                num_products = len(retailer["products"])
                print(f"{retailer_name} has {num_products} products.")
                break
            else:
                print(f"Retailer '{retailer_name}' not found.")

        print(f"search dataframe contains {search_df.shape[0]} products")

        tavily_product_count = search_df.shape[0]
        fallback_product_counts = len(fallback_urls)
        if tavily_product_count != fallback_product_counts and fallback_urls:
            print(f"\n⚠️ Tavily search failed, using fallback URLs...")
            search_df = pd.DataFrame([
                {
                'searched_product': product_name,
                'title': product_name,
                'url': url,
                'raw_content': None
                }
                for product_name, url in fallback_urls.items()
            ])
            
        if search_df.empty:
            print(f"❌ No URLs found for {retailer_name}")
            return []
        
        print(f"\n{'='*60}")
        print(f"Step 2: Scraping {len(search_df)} products from {retailer_name}")
        print(f"{'='*60}")

        for i, row in search_df.iterrows():
            url = row['url']
            product_name = row['searched_product']

            print(f"\n[{i+1}/{len(search_df)}] {product_name}")
            print(f"  URL: {url}")

            product = scraper.scrape_product(url, debug=debug)

            product['searched_product'] = product_name
            products.append(product)
        
            if product['success']:
                print(f"  ✓ {product['title'][:60]}...")
            else:
                print(f"  ✗ Failed: {product.get('warranty', ['Unknown error'])[0]}")

        print(f"\n{'='*60}")
        print(f"Completed {retailer_name}: {len(products)} products scraped")
        print(f"{'='*60}")

    except Exception as e:
        print(f"Error in scrape_retailer_with_search: {str(e)}")
        import traceback
        traceback.print_exc()

    return products


def scrape_retailer_with_search_buyabans(page, scraper_class, product_info_file="product_info.json",
                                            fallback_urls=None, debug=False):
    """
    Search for products using Tavily, then scrape them
    OPTIMIZED: Reuses existing page instead of creating new browser
    """
    products = []

    try:
        # Create scraper with existing page
        scraper = scraper_class(page)
        retailer_name = scraper.retailer_name
        
        print(f"\n{'='*60}")
        print(f"Step 1: Searching products for {retailer_name} using Tavily")
        print(f"{'='*60}")

        # Search for products using Tavily
        search_df = get_multiple_products_buyabans(product_info_file, retailer_name)
        
        with open(product_info_file, "r") as f:
            data = json.load(f)
        for retailer in data['retailers']:
            if retailer["retailer"] == retailer_name:
                num_products = len(retailer["products"])
                print(f"{retailer_name} has {num_products} products.")
                break
            else:
                print(f"Retailer '{retailer_name}' not found.")

        print(f"search dataframe contains {search_df.shape[0]} products")

        tavily_product_count = search_df.shape[0]
        fallback_product_counts = len(fallback_urls)
        if tavily_product_count != fallback_product_counts and fallback_urls:
            print(f"\n⚠️ Tavily search failed, using fallback URLs...")
            search_df = pd.DataFrame([
                {
                'searched_product': product_name,
                'title': product_name,
                'url': url,
                'raw_content': None
                }
                for product_name, url in fallback_urls.items()
            ])
            
        if search_df.empty:
            print(f"❌ No URLs found for {retailer_name}")
            return []
        
        print(f"\n{'='*60}")
        print(f"Step 2: Scraping {len(search_df)} products from {retailer_name}")
        print(f"{'='*60}")

        for i, row in search_df.iterrows():
            url = row['url']
            product_name = row['searched_product']

            print(f"\n[{i+1}/{len(search_df)}] {product_name}")
            print(f"  URL: {url}")

            product = scraper.scrape_product(url, debug=debug)

            product['searched_product'] = product_name
            products.append(product)
        
            if product['success']:
                print(f"  ✓ {product['title'][:60]}...")
            else:
                print(f"  ✗ Failed: {product.get('warranty', ['Unknown error'])[0]}")

        print(f"\n{'='*60}")
        print(f"Completed {retailer_name}: {len(products)} products scraped")
        print(f"{'='*60}")

    except Exception as e:
        print(f"Error in scrape_retailer_with_search: {str(e)}")
        import traceback
        traceback.print_exc()

    return products


def scrape_retailer_direct(page, scraper_class, urls, debug=False):
    """
    Scrape products directly from URLs (no Tavily search)
    OPTIMIZED: Reuses existing page instead of creating new browser
    """
    products = []
    
    try:
        scraper = scraper_class(page)
        
        # Handle both list and dict inputs
        if isinstance(urls, dict):
            url_items = list(urls.items())
        else:
            url_items = [(None, url) for url in urls]
        
        print(f"\n{'='*60}")
        print(f"Scraping {scraper.retailer_name} - {len(url_items)} products")
        print(f"{'='*60}")
        
        for i, (product_name, url) in enumerate(url_items, 1):
            try:
                if product_name:
                    print(f"\n[{i}/{len(url_items)}] {product_name}")
                    print(f"  URL: {url}")
                else:
                    print(f"\n[{i}/{len(url_items)}] Scraping: {url}")
            
                product = scraper.scrape_product(url, debug=debug)
                
                if product_name:
                    product['searched_product'] = product_name
                
                if product['success']:
                    products.append(product)
                    print(f"  ✓ {product['title'][:60]}...")
                else:
                    print(f"  ✗ Failed - skipping: {product.get('warranty', ['Unknown error'])[0]}")
            
            except Exception as e:
                print(f"  ✗ Error scraping URL - skipping: {str(e)}")
                continue
            
        print(f"\nCompleted {scraper.retailer_name}: {len(products)} products scraped")
        
    except Exception as e:
        print(f"Error scraping {scraper_class.__name__}: {str(e)}")
    
    return products


def merge_all_retailers(retailers_data, output_file=None):
    """Merge all retailer data into single JSON file"""
    if output_file is None:
        output_file = Config.OUTPUT_FILE
    
    # Build final structure
    final_output = {
        "retailers": []
    }
    
    for retailer_name, products in retailers_data.items():
        final_output["retailers"].append({
            "retailer": retailer_name,
            "products": products
        })
    
    # Save to JSON
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(final_output, f, indent=4, ensure_ascii=False)
    
    print(f"\n{'='*60}")
    print(f"✓ All data merged and saved to: {output_file}")
    print(f"{'='*60}")
    
    # Print summary
    total_products = sum(len(products) for products in retailers_data.values())
    print(f"\nSummary:")
    for retailer_name, products in retailers_data.items():
        success_count = sum(1 for p in products if p.get('success', False))
        print(f"  {retailer_name}: {success_count}/{len(products)} successful")
    print(f"  Total: {total_products} products")


def main_mode_1_tavily():
    """MODE 1: Search with Tavily + Fallback URLs - OPTIMIZED"""
    print("\n" + "="*60)
    print("MODE 1: Using Tavily Search + Fallback URLs (OPTIMIZED)")
    print("="*60)
    
    # Define fallback URLs
    singer_fallback = {
        "Singer Air Conditioner - Smart WIFI Inverter 12000 BTU (SASI12INPRO)": "https://www.singersl.com/product/singer-air-conditioner-smart-wifi-inverter-12000-btu-sasi12inpro",
        "Samsung Air Conditioner - 12000 BTU Inverter AC - (Non-Wifi) (SMGAR50F12D0J)": "https://www.singersl.com/product/samsung-air-conditioner-12000-btu-inverter-ac-non-wifi-smgar50f12d0j",
        "Samsung Air Conditioner - 18000 BTU Inverter AC - (Wi-Fi) (SMGAR50F19D1J)": "https://www.singersl.com/product/samsung-air-conditioner-18000-btu-inverter-ac-wi-fi-smgar50f19d1j",
        "Singer Air Conditioner - Non-Inverter 9000 BTU (SAS09TCNR)": "https://www.singersl.com/product/singer-air-conditioner-non-inverter-9000-btu-sas09tcnr",
    }
    
    abans_fallback = {
        "Abans 9000BTU Air Conditioner R32 Inverter Anti-Corrosion": "https://buyabans.com/abans-9000btu-air-conditioner-r32-inverter-anti-corrosion",
        "Abans 12000BTU Air Conditioner R32 Fixed Speed Anti-Corrosion": "https://buyabans.com/abans-air-conditioner-r32-fixed-speed-12000btu-anti-corrosion-com",
        "Abans 18000BTU Air Conditioner R32 Inverter Anti-Corrosion": "https://buyabans.com/abans-air-conditioner-r32-inverter-18000btu-anti-corrosion"
    }
    
    browns_fallback = {
        "BG 12000 BTU Split Type Non Inverter Energy Efficient Air Conditioner": "https://brownsdeals.com/products/bg-12000-btu-wall-mount-split-type-non-inverter-r32-id?_pos=1&_sid=be7875eca&_ss=r",
        "Hyundai Non-Inverter 9000BTU Split Air Conditioner": "https://brownsdeals.com/products/hyundai-split-type-air-conditioner-on-off-r-410a-9000btu-hr-id?_pos=1&_sid=e6d5e5b1d&_ss=r",
        "Hyundai Non-Inverter 12000BTU Split Air Conditioner": "https://brownsdeals.com/products/hyundai-non-inverter-12000btu-split-air-conditioner?_pos=1&_sid=b5b8364d3&_ss=r",
        "SHARP 18000 BTU Energy Efficient Air Conditioner - AH-A18ZTEP": "https://brownsdeals.com/products/sharp-ah-a18ztep?_pos=1&_sid=b5da9065e&_ss=r"
    }
    
    # CREATE BROWSER ONCE - REUSE FOR ALL SCRAPERS
    print("\n🚀 Creating optimized browser (blocking images, CSS, fonts)...")
    playwright, browser, page = create_browser(headless=True)
    
    try:
        retailers_data = {}
        
        # Singer - Reuse same page
        print("\n" + "="*60)
        print("SCRAPING SINGER")
        print("="*60)
        retailers_data['singersl'] = scrape_retailer_with_search_singer(
            page,
            SingerScraper,
            product_info_file="product_info.json",
            fallback_urls=singer_fallback,
            debug=False
        )
        
        # Abans - Reuse same page
        print("\n" + "="*60)
        print("SCRAPING BUYABANS")
        print("="*60)
        retailers_data['buyabans'] = scrape_retailer_with_search_buyabans(
            page,
            BuyabansScraper,
            product_info_file="product_info.json",
            fallback_urls=abans_fallback,
            debug=False
        )

        # Browns - Reuse same page
        print("\n" + "="*60)
        print("SCRAPING BROWNSDEALS")
        print("="*60)
        retailers_data['brownsdeals'] = scrape_retailer_with_search_brownsdeals(
            page,
            BrownsDealsScraper,
            product_info_file="product_info.json",
            fallback_urls=browns_fallback,
            debug=False
        )
        
        # Merge all into one JSON
        merge_all_retailers(retailers_data)
        
    finally:
        # Close browser at the very end
        print("\n🔒 Closing browser...")
        browser.close()
        playwright.stop()


def main_mode_2_direct():
    """MODE 2: Direct Scraping from Predefined URLs (No Tavily) - OPTIMIZED"""
    print("\n" + "="*60)
    print("MODE 2: Direct Scraping from Predefined URLs (OPTIMIZED)")
    print("="*60)
    
    # Define URLs for each retailer
    singer_urls = {
        "Singer Air Conditioner - Smart WIFI Inverter 12000 BTU (SASI12INPRO)": "https://www.singersl.com/product/singer-air-conditioner-smart-wifi-inverter-12000-btu-sasi12inpro",
        "Samsung Air Conditioner - 12000 BTU Inverter AC - (Non-Wifi) (SMGAR50F12D0J)": "https://www.singersl.com/product/samsung-air-conditioner-12000-btu-inverter-ac-non-wifi-smgar50f12d0j",
        "Samsung Air Conditioner - 18000 BTU Inverter AC - (Wi-Fi) (SMGAR50F19D1J)": "https://www.singersl.com/product/samsung-air-conditioner-18000-btu-inverter-ac-wi-fi-smgar50f19d1j",
        "Singer Air Conditioner - Non-Inverter 9000 BTU (SAS09TCNR)": "https://www.singersl.com/product/singer-air-conditioner-non-inverter-9000-btu-sas09tcnr",
    }
    
    abans_urls = {
        "Abans 9000BTU Air Conditioner R32 Inverter Anti-Corrosion": "https://buyabans.com/abans-9000btu-air-conditioner-r32-inverter-anti-corrosion",
        "Abans 12000BTU Air Conditioner R32 Fixed Speed Anti-Corrosion": "https://buyabans.com/abans-air-conditioner-r32-fixed-speed-12000btu-anti-corrosion-com",
        "Abans 18000BTU Air Conditioner R32 Inverter Anti-Corrosion": "https://buyabans.com/abans-air-conditioner-r32-inverter-18000btu-anti-corrosion"
    }

    browns_urls = {
        "BG 12000 BTU Split Type Non Inverter Energy Efficient Air Conditioner": "https://brownsdeals.com/products/bg-12000-btu-wall-mount-split-type-non-inverter-r32-id?_pos=1&_sid=be7875eca&_ss=r",
        "Hyundai Non-Inverter 9000BTU Split Air Conditioner": "https://brownsdeals.com/products/hyundai-split-type-air-conditioner-on-off-r-410a-9000btu-hr-id?_pos=1&_sid=e6d5e5b1d&_ss=r",
        "Hyundai Non-Inverter 12000BTU Split Air Conditioner": "https://brownsdeals.com/products/hyundai-non-inverter-12000btu-split-air-conditioner?_pos=1&_sid=b5b8364d3&_ss=r",
        "SHARP 18000 BTU Energy Efficient Air Conditioner - AH-A18ZTEP": "https://brownsdeals.com/products/sharp-ah-a18ztep?_pos=1&_sid=b5da9065e&_ss=r"
    }
    
    # CREATE BROWSER ONCE - REUSE FOR ALL SCRAPERS
    print("\n🚀 Creating optimized browser...")
    playwright, browser, page = create_browser(headless=True)
    
    try:
        retailers_data = {}
        
        # Singer - Reuse same page
        retailers_data['singer'] = scrape_retailer_direct(
            page,
            SingerScraper, 
            singer_urls, 
            debug=False
        )
        
        # Abans - Reuse same page
        retailers_data['abans'] = scrape_retailer_direct(
            page,
            BuyabansScraper, 
            abans_urls, 
            debug=False
        )

        # Browns - Reuse same page
        retailers_data['browns'] = scrape_retailer_direct(
            page,
            BrownsDealsScraper, 
            browns_urls, 
            debug=False
        )
        
        # Merge all into one JSON
        merge_all_retailers(retailers_data)
        
    finally:
        # Close browser at the very end
        print("\n🔒 Closing browser...")
        browser.close()
        playwright.stop()


if __name__ == "__main__":

    USE_TAVILY = False
    
    if USE_TAVILY:
        main_mode_1_tavily()
    else:
        main_mode_2_direct()