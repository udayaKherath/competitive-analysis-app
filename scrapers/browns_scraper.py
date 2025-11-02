"""BrownsDeals retailer scraper"""
import requests
from bs4 import BeautifulSoup
import pandas as pd
import re
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import AIMessage
import json
import os
import time 
from utils.common_extractors import get_product_type, get_brand, get_capacity, get_inverter_type

class BrownsDealsScraper:
    def __init__(self, driver):
        self.driver = driver
        self.retailer_name = "brownsdeals"

    def extract_warranty_info_brownsdeals(self, headless=True, debug=False):
        """
        Extract warranty information from Browns Deals product page
        Returns warranty details as a list of strings
        """

        warranty_info = []
        
        try:
            page_source = self.driver.page_source
            soup = BeautifulSoup(page_source, 'html.parser')
            
            # Strategy 1: Look for the Description section with warranty info
            description_div = soup.find('div', class_='product-template__description')
            
            if description_div:
                # Find all paragraphs with class "MsoNormal" inside the description
                warranty_paragraphs = description_div.find_all('p', class_='MsoNormal')
                
                if debug:
                    print(f"\nFound {len(warranty_paragraphs)} MsoNormal paragraphs in description")
                
                for p in warranty_paragraphs:
                    # Get text, including text within <b> tags
                    text = p.get_text(separator=' ', strip=True)
                    
                    # Clean up the text
                    text = text.replace('\xa0', ' ').replace('&nbsp;', ' ')
                    text = ' '.join(text.split())  # Normalize whitespace
                    
                    if debug:
                        print(f"Paragraph text: {text}")
                    
                    # Check if it contains warranty-related keywords
                    warranty_keywords = ['warranty', 'year', 'compressor', 'unit', 'installation', 'service', 'free services']
                    
                    if any(keyword.lower() in text.lower() for keyword in warranty_keywords):
                        if text not in warranty_info and len(text) > 10:
                            warranty_info.append(text)
                            if debug:
                                print(f"✓ Added warranty info: {text}")
            
            # Strategy 2: Look specifically for bold warranty text
            if description_div:
                bold_tags = description_div.find_all('b')
                
                if debug:
                    print(f"\nFound {len(bold_tags)} bold tags in description")
                
                for b in bold_tags:
                    text = b.get_text(separator=' ', strip=True)
                    
                    # Clean up
                    text = text.replace('\xa0', ' ').replace('&nbsp;', ' ')
                    text = ' '.join(text.split())
                    
                    if debug:
                        print(f"Bold text: {text}")
                    
                    # Check for warranty keywords
                    warranty_keywords = ['warranty', 'year', 'compressor', 'unit']
                    
                    if any(keyword.lower() in text.lower() for keyword in warranty_keywords):
                        if text not in warranty_info and len(text) > 10:
                            warranty_info.append(text)
                            if debug:
                                print(f"✓ Added from bold: {text}")
            
            # Strategy 3: Look for the content area paragraphs (backup)
            content_area = soup.find('div', class_='product-template__content-area')
            
            if content_area and not warranty_info:
                paragraphs = content_area.find_all('p', class_='MsoNormal')
                
                if debug:
                    print(f"\nBackup: Found {len(paragraphs)} paragraphs in content area")
                
                for p in paragraphs:
                    text = p.get_text(separator=' ', strip=True)
                    text = text.replace('\xa0', ' ').replace('&nbsp;', ' ')
                    text = ' '.join(text.split())
                    
                    warranty_keywords = ['warranty', 'year', 'compressor', 'installation', 'service']
                    
                    if any(keyword.lower() in text.lower() for keyword in warranty_keywords):
                        if text not in warranty_info and len(text) > 10:
                            warranty_info.append(text)
                            if debug:
                                print(f"✓ Added from content area: {text}")
            
            # Remove duplicates while preserving order
            seen = set()
            unique_warranty = []
            for item in warranty_info:
                normalized = item.lower().strip()
                if normalized not in seen:
                    seen.add(normalized)
                    unique_warranty.append(item)
            
            warranty_info = unique_warranty
            
            if debug:
                print(f"\n=== Final Warranty Info ({len(warranty_info)} items) ===")
                for i, item in enumerate(warranty_info, 1):
                    print(f"{i}. {item}")
        
        except Exception as e:
            if debug:
                print(f"Error extracting warranty info: {str(e)}")
                import traceback
                traceback.print_exc()
        
        return warranty_info


    def extract_price(self, text: str):
        """"Extract price from text"""

        # Look for patterns like Rs 1000.00 or LKR 1000
        match = re.search(r'Rs\s*([0-9,]+(?:\.[0-9]{2})?)', text)
        if match:
            price_str = match.group(1).replace(',', '')
            try:
                return float(price_str)
            except:
                return None
        return None

    
    def is_navigation_dropdown(self, select_element):
        """Check if a dropdown is likely a navigation menu"""
        # Check for common navigation indicators
        nav_indicators = [
            'category', 'categories', 'nav', 'menu', 'filter',
            'sort', 'collection', 'browse'
        ]

        # Check select element attributes
        select_attrs = str(select_element.get('class', [])).lower() + \
                        str(select_element.get('id', '')).lower() + \
                        str(select_element.get('name', '')).lower()
        
        for indicator in nav_indicators:
            if indicator in select_attrs:
                return True
            
        # Check if options contain many product categories
        options = select_element.find_all('option')
        if len(options) > 20:  # Navigation menus usually have many options
            return True
        
        return False

    def scrape_product(self, url: str, debug=False):
        """Main scraping method for Browns Deals"""
        try:
            if debug:
                print(f"\nScraping Browns Deals: {url}")

            try:
                self.driver.get(url)
                time.sleep(3) # Let JS to execute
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
                'options': [],
                'regular_price': 0.0,
                'warranty': [],  # Initialize warranty here
                'success': True
            }

            # Extract availability
            try:
                from utils.common_extractors import extract_availability
                product_data['availability'] = extract_availability(soup)
            except Exception as e:
                if debug:
                    print(f"Error extracting availability: {str(e)}")
            
            # Try to find product title
            title_selectors = [
                'h1.product-title',
                'h1.product-name', 
                '.product-title',
                '.product-name',
                'h1[itemprop="name"]',
                '.page-title',
                'h1',
                'title'  # Fallback to page title
            ]
            for selector in title_selectors:
                title_elem = soup.select_one(selector)
                if title_elem:
                    product_data['title'] = title_elem.get_text(strip=True)
                    break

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
            
            # Look for product-specific dropdowns (filter out navigation)
            select_elements = soup.find_all('select')
            for select in select_elements:
                # Skip navigation dropdowns
                if self.is_navigation_dropdown(select):
                    continue
                
                options = select.find_all('option')
                for option in options:
                    option_text = option.get_text(strip=True)
                    
                    # Skip empty or placeholder options
                    if not option_text or option_text.lower() in ['select', 'choose', 'select option']:
                        continue
                    
                    # Extract price if present in option text
                    price = self.extract_price(option_text)
                    
                    # Clean option text (remove price for cleaner display)
                    clean_text = re.sub(r'-?\s*Rs\s*[0-9,]+(?:\.[0-9]{2})?', '', option_text).strip()
                    
                    if price is not None:
                        product_data['options'].append({
                            'text': clean_text,
                            'price': price,
                            #'raw_text': option_text
                        })
            
            # Extract warranty (MOVED OUTSIDE THE LOOP)
            try:
                #product_data['warranty'] = self.extract_warranty_info_brownsdeals(debug=debug)
                warranty_lines = self.extract_warranty_info_brownsdeals(debug=debug)
                pattern = re.compile(r"trusted\s+Browns\s+warranty.*?compressor", re.IGNORECASE)
                main_warranty = next((line for line in warranty_lines if pattern.search(line)), None)
                product_data['warranty'] = [main_warranty] if main_warranty else []

                # Re-format the price
                product_data["price"] = [option["price"]for option in product_data["options"]]
                product_data["without_installation"] = product_data["options"][0]["price"]
                product_data["with_installation"] = product_data["options"][1]["price"]

                del product_data["options"]

            except Exception as e:
                if debug:
                    print(f"Error extracting warranty: {str(e)}")
                product_data['warranty'] = []

            
            # Extract regular price if available (using Selenium since prices are JS-loaded)
            try:
                from selenium.webdriver.common.by import By
                from selenium.webdriver.support.ui import WebDriverWait
                from selenium.webdriver.support import expected_conditions as EC
                
                # Wait for price elements to load and look for the strikethrough regular price
                try:
                    regular_price_elem = WebDriverWait(self.driver, 5).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, 's.price-item--regular'))
                    )
                    price_text = regular_price_elem.text
                    extracted_price = self.extract_price(price_text)
                    product_data['regular_price'] = extracted_price if extracted_price else 0.0
                    if debug:
                        print(f"Extracted regular price: {product_data['regular_price']}")
                except:
                    product_data['regular_price'] = 0.0
                    if debug:
                        print("No regular price found (product not on sale)")
            except Exception as e:
                if debug:
                    print(f"Error extracting regular price: {str(e)}")
                product_data['regular_price'] = 0.0
            
            return product_data
            
        except Exception as e:
            return {
                'url': url,
                'availability': 'unknown',
                'title': 'Error scraping product',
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
                'error': str(e)
            }