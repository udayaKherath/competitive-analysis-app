"""Buyabans retailer scraper - Playwright version"""
import requests
from bs4 import BeautifulSoup
import pandas as pd
import re
from dotenv import load_dotenv
#from langchain_groq import ChatGroq
#from langchain_core.messages import AIMessage
import json
import os
from utils.common_extractors import get_product_type, get_brand, get_capacity, get_inverter_type

class BuyabansScraper:
    def __init__(self, page):
        self.page = page
        self.retailer_name = "buyabans"


    def extract_availabilty(self, soup):
        """
        Extract availability status from BeautifulSoup object
        
        Args:
            soup: BeautifulSoup parsed HTML
        
        Returns:
            str: "in stock", "out of stock", or "unknown"
        """

        # Method 1: Look for common availability CSS classes/IDs
        availability_selectors = [
            '.availability',
            '.stock-status',
            '#availability',
            '.product-availability',
            '[data-availability]'
        ]

        for selector in availability_selectors:
            elem = soup.select_one(selector)
            if elem:
                text = elem.get_text(strip=True).lower()
                if 'available' in text and 'unavailable' not in text:
                    return "in stock"
                elif 'in stock' in text:
                    return "in stock"
                elif 'out of stock' in text or 'out-of-stock' in text or 'unavailable' in text:
                    return "out of stock"
        
        # Method 1.5: Look for checkmark icon + "AVAILABLE" text pattern (Singer specific)
        # Find elements that contain "available" text directly
        available_elements = soup.find_all(string=re.compile(r'AVAILABLE', re.IGNORECASE))
        for elem in available_elements:
            # Check if it's near a checkmark or success icon
            parent = elem.parent
            if parent:
                parent_text = parent.get_text(strip=True).lower()
                # Check if it's just "AVAILABLE" without "not" or "un" prefix
                if parent_text == 'available' or parent_text.startswith('available'):
                    return "in stock"
                
        # Method 2: Search for "Availability:" label in the page
        # Look for text containing "Availability"
        all_text = soup.get_text()

        availability_pattern = r'availability[:\s]*([^\n<]+)'
        match = re.search(availability_pattern, all_text, re.IGNORECASE)

        if match:
            availability_text = match.group(1).strip().lower()
            
            # Check for "available" (handles Singer's "AVAILABLE" format)
            if 'available' in availability_text:
                # Make sure it's not "unavailable" or "not available"
                if 'unavailable' not in availability_text and 'not available' not in availability_text:
                    return "in stock"
                else:
                    return "out of stock"
            elif 'in stock' in availability_text:
                return "in stock"
            elif 'out of stock' in availability_text or 'out-of-stock' in availability_text:
                return "out of stock"

        # Method 3: Simple text search for standalone "AVAILABLE"
        # This handles cases where it's just displayed as text without a label
        if re.search(r'\bAVAILABLE\b', all_text, re.IGNORECASE):
            # Make sure it's not "NOT AVAILABLE" or "UNAVAILABLE"
            if not re.search(r'\b(NOT\s+AVAILABLE|UNAVAILABLE)\b', all_text, re.IGNORECASE):
                return "in stock"

        # Method 4: Check for specific product detail structures
        # Look for dt/dd pairs (definition lists often used for product details)
        dt_elements = soup.find_all('dt')
        for dt in dt_elements:
            if 'availability' in dt.get_text(strip=True).lower():
                dd = dt.find_next_sibling('dd')
                if dd:
                    text = dd.get_text(strip=True).lower()
                    
                    # Check for "available"
                    if 'available' in text:
                        if 'unavailable' not in text and 'not available' not in text:
                            return "in stock"
                        else:
                            return "out of stock"
                    elif 'in stock' in text:
                        return "in stock"
                    elif 'out of stock' in text:
                        return "out of stock"
                    
        # Method 5: Check for "Add to Cart" button (if present and enabled, likely in stock)
        add_to_cart_selectors = [
            'button[type="submit"]',
            '.add-to-cart',
            '#add-to-cart',
            'button.buy-now',
            '.add-to-basket'
        ]

        for selector in add_to_cart_selectors:
            button = soup.select_one(selector)
            if button and not button.get('disabled'):
                # If button exists and is not disabled, likely in stock
                button_text = button.get_text(strip=True).lower()
                if 'add to cart' in button_text or 'buy now' in button_text:
                    return "in stock"
                
        return "unknown"


    def extract_warranty_info(self, debug=False):
        """
        Extract warranty information from buyabans.com product page
        Returns warranty details as a list of strings
        """
        warranty_info = []
        
        try:
            page_source = self.page.content()
            soup = BeautifulSoup(page_source, 'html.parser')
            
            # Find the product details tab/section
            product_details = soup.find('li', id='product-details')
            if not product_details:
                product_details = soup.find('ul', class_='panes')
            
            if product_details:
                # Find the specific <ul> containing warranty items (not the outer <ul class="panes">)
                inner_lists = product_details.find_all('ul')
                
                for ul in inner_lists:
                    # Skip if this is the panes container itself
                    if 'panes' in ul.get('class', []):
                        continue
                        
                    # Get direct <li> children only (not nested ones)
                    list_items = ul.find_all('li', recursive=False)
                    
                    for li in list_items:
                        # Get only the direct text, not nested elements
                        text = li.get_text(separator=' ', strip=True)
                        
                        # Clean up the text
                        text = text.replace('\xa0', ' ').replace('&nbsp;', ' ')
                        text = ' '.join(text.split())  # Normalize whitespace
                        
                        # Filter for relevant warranty/terms info
                        warranty_keywords = ['warranty', 'installation', 'year', 'charged', 'compressor', 'terms']
                        
                        if any(keyword.lower() in text.lower() for keyword in warranty_keywords):
                            # Avoid very long merged texts (likely the whole section)
                            if len(text) < 500 and text not in warranty_info:
                                warranty_info.append(text)
                                if debug:
                                    print(f"Found warranty info: {text}")
            
            # Remove duplicates while preserving order
            seen = set()
            unique_warranty = []
            for item in warranty_info:
                # Create a normalized version for comparison
                normalized = item.lower().strip()
                if normalized not in seen and len(item) > 10:  # Ignore very short items
                    seen.add(normalized)
                    unique_warranty.append(item)
            
            warranty_info = unique_warranty
            
        except Exception as e:
            if debug:
                print(f"Error extracting warranty: {str(e)}")
        
        return warranty_info


    def _extract_price(self, text: str):
        """Extract price from text"""
        if not text:
            return None
        
        # Look for patterns like Rs 1000.00, LKR 1000, Rs. 184,990
        patterns = [
            r'Rs\.?\s*([0-9,]+(?:\.[0-9]{2})?)',  # Rs 1000.00 or Rs. 184,990
            r'LKR\.?\s*([0-9,]+(?:\.[0-9]{2})?)',  # LKR 1000.00
            r'$\.?\s*([0-9,]+(?:\.[0-9]{2})?)',   # dollars
            r'₨\.?\s*([0-9,]+(?:\.[0-9]{2})?)',    # Rupee symbol
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                price_str = match.group(1).replace(',', '')
                try:
                    price = float(price_str)
                    # Basic sanity check - price should be reasonable
                    if 10 <= price <= 10000000:  # Between Rs.10 and Rs.10M
                        return price
                except:
                    continue
        
        return None


    def extract_prices(self, debug=False):
        """
        Extract price information from buyabans.com using Playwright
        Returns a dictionary with price information
        """
        prices = {
            'selling_price': None,
            'market_price': None,
            'all_prices': []
        }
        
        try:
            # Strategy 1: Look for specific price elements
            price_selectors = [
                'span.selling-price-de',
                'span.market-price-de',
                '.main-price span',
                '.main-price',
            ]
            
            for selector in price_selectors:
                try:
                    elements = self.page.locator(selector).all()
                    for elem in elements:
                        text = elem.text_content().strip()
                        if debug:
                            print(f"Found element with selector '{selector}': {text}")
                        
                        price = self._extract_price(text)
                        if price and price not in prices['all_prices']:
                            prices['all_prices'].append(price)
                            
                            # Categorize prices
                            if 'selling-price-de' in selector:
                                prices['selling_price'] = price
                            elif 'market-price-de' in selector:
                                prices['market_price'] = price
                except Exception as e:
                    if debug:
                        print(f"Error with selector '{selector}': {e}")
                    continue
            
            # Strategy 2: Parse the entire page source with BeautifulSoup
            if not prices['all_prices']:
                if debug:
                    print("\nStrategy 2: Parsing page source with BeautifulSoup")
                
                page_source = self.page.content()
                soup = BeautifulSoup(page_source, 'html.parser')
                
                # Look for selling and market price elements
                selling_elem = soup.select_one('span.selling-price-de')
                if selling_elem:
                    price = self._extract_price(selling_elem.get_text(strip=True))
                    if price:
                        prices['selling_price'] = price
                        prices['all_prices'].append(price)
                        if debug:
                            print(f"Found selling price: {price}")
                
                market_elem = soup.select_one('span.market-price-de')
                if market_elem:
                    price = self._extract_price(market_elem.get_text(strip=True))
                    if price and price not in prices['all_prices']:
                        prices['market_price'] = price
                        prices['all_prices'].append(price)
                        if debug:
                            print(f"Found market price: {price}")
            
            # Strategy 3: Search all text containing Rs/LKR
            if not prices['all_prices']:
                if debug:
                    print("\nStrategy 3: Searching all page text")
                
                page_text = self.page.locator('body').text_content()
                
                # Find all price patterns
                import re as regex
                matches = regex.finditer(r'Rs\.?\s*([0-9,]+(?:\.[0-9]{2})?)', page_text, regex.IGNORECASE)
                for match in matches:
                    price = self._extract_price(match.group(0))
                    if price and price not in prices['all_prices']:
                        prices['all_prices'].append(price)
                        if debug:
                            print(f"Found price in text: {price}")
            
        except Exception as e:
            if debug:
                print(f"Error extracting prices: {str(e)}")
        
        return prices

    
    
    def scrape_product(self, url: str, debug=False):
        """Main scraping method for Buyabans"""
        try:
            if debug:
                print(f"\nScraping Buyabans: {url}")
            try:
                self.page.goto(url, timeout=60000)
                
                # Wait for initial load
                self.page.wait_for_timeout(2000)
                
                # Scroll to trigger lazy loading
                self.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                self.page.wait_for_timeout(1000)
                self.page.evaluate("window.scrollTo(0, 0)")
                self.page.wait_for_timeout(1000)
                
                # Wait for critical elements to load
                try:
                    # Wait for either title or price to appear
                    self.page.wait_for_selector('h1.product-title, .product-title, h1, .selling-price-de', timeout=10000)
                except:
                    # If specific selector fails, give more time
                    self.page.wait_for_timeout(2000)
            except Exception as e:
                if debug:
                    print(f"Failed to load URL: {str(e)}")
                return {
                    'url': url,
                    'availability': 'unknown',
                    'title': 'Error loading URL',
                    'product_type': 'unknown',
                    'brand': 'unknown',
                    'capacity': 'unknown',
                    'inverter_type': '',
                    'warranty': [],
                    'success': False,
                    'price': [],
                    'regular_price': 0.0,
                    'without_installation': 0.0,
                    'with_installation': 0.0,
                    'searched_product': '',
                    'error': f'Failed to load URL: {str(e)}'
                }

            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            product_data = {
                'url': url,
                'availability': 'unknown',
                'title': '',
                'product_type': '',
                'brand': '',
                'capacity': '',
                'inverter_type': '',
                'warranty': [],  # Initialize warranty here
                'success': True
            }

            # Extract title
            try:
                title_selectors = [
                    'h1.product-title',
                    '.product-title',
                    'h1',
                ]
                
                for selector in title_selectors:
                    try:
                        title_elem = self.page.locator(selector).first
                        if title_elem.count() > 0:
                            product_data['title'] = title_elem.text_content().strip()
                            if debug:
                                print(f"Found title: {product_data['title']}")
                            break
                    except:
                        continue
            except Exception as e:
                if debug:
                    print(f"Error extracting title: {str(e)}")

            # Extract product type from title
            if product_data['title']:
                product_data['product_type'] = get_product_type(product_data['title'])
                if debug:
                    print(f"Detected product type: {product_data['product_type']}")

            # Extract brand from title
            if product_data['title']:
                product_data['brand'] = get_brand(product_data['title'])
                if debug:
                    print(f"Detected brand: {product_data['brand']}")

            # Extract capacity from title
            if product_data['title']:
                product_data['capacity'] = get_capacity(product_data['title'])
                if debug:
                    print(f"Detected capacity: {product_data['capacity']}")

            # Extract inverter type from title
            if product_data['title']:
                product_data['inverter_type'] = get_inverter_type(product_data['title'])
                if debug:
                    print(f"Detected inverter type: {product_data['inverter_type']}")
            
            # Extract availability (use your existing function with page source)
            try:
                page_source = self.page.content()
                soup = BeautifulSoup(page_source, 'html.parser')
                # Assuming you have this function
                availability = self.extract_availabilty(soup)
                product_data['availability'] = availability
                
                # Quick availability check
                body_text = self.page.locator('body').text_content().lower()
                if 'in stock' in body_text:
                    product_data['availability'] = 'in stock'
                elif 'out of stock' in body_text:
                    product_data['availability'] = 'out of stock'
                
            except Exception as e:
                if debug:
                    print(f"Error extracting availability: {str(e)}")
            
            # Extract prices
            price_info = self.extract_prices(debug=debug)
            product_data['price'] = price_info['all_prices']

            # Extract warranty info
            warranty_info = self.extract_warranty_info()
            product_data['warranty'] = warranty_info
            
            if price_info['selling_price']:
                product_data['selling_price'] = price_info['selling_price']
            if price_info['market_price']:
                product_data['market_price'] = price_info['market_price']
            
            return product_data
            
        except Exception as e:
            return {
                'url': url,
                'availability': 'unknown',
                'title': '',
                'product_type': 'unknown',
                'brand': 'unknown',
                'capacity': '',
                'inverter_type': '',
                'price': [],
                'success': False,
                'error': str(e)
            }