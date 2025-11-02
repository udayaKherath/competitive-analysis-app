"""Singer retailer scraper"""
from selenium.webdriver.common.by import By 
from selenium.common.exceptions import NoSuchElementException
from bs4 import BeautifulSoup
import re 
import time 
from utils.common_extractors import get_product_type, get_brand, get_capacity, get_inverter_type

class SingerScraper:
    def __init__(self, driver):
        self.driver = driver
        self.retailer_name = "singersl"


    def extract_availability(self, soup):
        """
        Extract availability status from BeautifulSoup object
        
        Args:
            soup: BeautifulSoup parsed HTML
        
        Returns:
            str: "in stock", "out of stock", or "unknown"
        """

        # Method 0: Singer-specific structure - Look for badge with "Available" text
        singer_availability = soup.find('span', class_='badge bg-success')
        if singer_availability:
            text = singer_availability.get_text(strip=True).lower()
            if 'available' in text:
                return "in stock"
        
        # Method 0.5: Look for div with class "avelble" (Singer typo)
        avelble_div = soup.find('div', class_='avelble')
        if avelble_div:
            # Check for success badge or "AVAILABLE" text
            badge = avelble_div.find('span', class_='badge')
            if badge and 'bg-success' in badge.get('class', []):
                return "in stock"
            # Or check for text content
            text = avelble_div.get_text(strip=True).lower()
            if 'available' in text and 'unavailable' not in text:
                return "in stock"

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
        
        # Method 1.5: Look for checkmark icon + "AVAILABLE" text pattern
        # Find elements with success/check icons
        check_icons = soup.find_all('i', class_=re.compile(r'check|success'))
        for icon in check_icons:
            # Look for nearby text
            parent = icon.find_parent()
            if parent:
                text = parent.get_text(strip=True).lower()
                if 'available' in text and 'unavailable' not in text:
                    return "in stock"
        
        # Method 1.75: Look for text-success class with AVAILABLE text
        success_elements = soup.find_all(class_=re.compile(r'text-success|ms-2'))
        for elem in success_elements:
            text = elem.get_text(strip=True).lower()
            if text == 'available' or text.startswith('available'):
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
        Extract warranty information from Singer product page
        Returns warranty details as a list of strings
        """
        warranty_info = []
        
        try:
            page_source = self.driver.page_source
            soup = BeautifulSoup(page_source, 'html.parser')
            
            # Strategy 1: Look for manufacturer warranty (in <p> tags)
            manufacturer_warranty = soup.find_all('p', class_='text-muted')
            
            if debug:
                print(f"\nFound {len(manufacturer_warranty)} text-muted paragraphs")
            
            for p in manufacturer_warranty:
                text = p.get_text(separator=' ', strip=True)
                
                # Clean up the text
                text = text.replace('\xa0', ' ').replace('&nbsp;', ' ')
                text = ' '.join(text.split())  # Normalize whitespace
                
                if debug:
                    print(f"Paragraph text: {text}")
                
                # Check if it contains warranty info
                warranty_keywords = ['warranty', 'year', 'manufacturer']
                
                if any(keyword.lower() in text.lower() for keyword in warranty_keywords):
                    if text not in warranty_info and len(text) > 5:
                        warranty_info.append(text)
                        if debug:
                            print(f"Added manufacturer warranty: {text}")
            
            # Strategy 2: Look for extended warranty options (in form-check labels)
            warranty_labels = soup.find_all('label', class_='form-check-label')
            
            if debug:
                print(f"\nFound {len(warranty_labels)} warranty labels")
            
            for label in warranty_labels:
                text = label.get_text(separator=' ', strip=True)
                
                # Clean up the text
                text = text.replace('\xa0', ' ').replace('&nbsp;', ' ')
                text = ' '.join(text.split())  # Normalize whitespace
                
                if debug:
                    print(f"Label text: {text}")
                
                # Filter for relevant warranty/terms info
                warranty_keywords = ['warranty', 'extended', 'year', 'years', 'cover', 'inclusion', 'disaster']
                
                if any(keyword.lower() in text.lower() for keyword in warranty_keywords):
                    if text not in warranty_info and len(text) > 10:
                        warranty_info.append(text)
                        if debug:
                            print(f"Added extended warranty: {text}")
            
            # Strategy 3: Look for warranty modal button text
            warranty_buttons = soup.find_all('a', {'data-bs-toggle': 'modal', 'data-bs-target': '#WarrantyModal'})
            
            if debug:
                print(f"\nFound {len(warranty_buttons)} warranty modal buttons")
            
            for button in warranty_buttons:
                text = button.get_text(separator=' ', strip=True)
                
                if text and text not in warranty_info:
                    warranty_info.append(text)
                    if debug:
                        print(f"Added from button: {text}")
            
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
    
    def extract_prices(self, debug=False):
        """
        Extract price information from Singer using Selenium
        Returns a dictionary with price information
        """
        import re
        
        prices = {
            'selling_price': None,
            'original_price': None,
            'all_prices': []
        }
        
        try:
            if debug:
                print("\n=== Starting Price Extraction ===")
            
            # Strategy 1: Look for the main price container (h4 with both prices)
            try:
                # Use contains for class because there might be leading/trailing spaces
                h4_elem = self.driver.find_element(By.XPATH, "//h4[contains(@class, 'sing-pro-price')]")
                text = h4_elem.text.strip()
                
                if debug:
                    print(f"Found h4 with sing-pro-price: '{text}'")
                
                # The h4 contains both prices, extract all numbers
                # Use findall to get ALL price patterns
                price_matches = re.findall(r'Rs\.?\s*([0-9,]+)', text)
                
                if debug:
                    print(f"Extracted price strings: {price_matches}")
                
                extracted_prices = []
                for match in price_matches:
                    # Remove commas and convert to float
                    price_str = match.replace(',', '')
                    try:
                        price = float(price_str)
                        extracted_prices.append(price)
                    except ValueError:
                        continue
                
                if debug:
                    print(f"Converted to numbers: {extracted_prices}")
                
                # First price is selling price (the lower one usually)
                if len(extracted_prices) >= 1:
                    prices['selling_price'] = extracted_prices[0]
                    if extracted_prices[0] not in prices['all_prices']:
                        prices['all_prices'].append(extracted_prices[0])
                    
                # Second price (if exists) could be original price
                if len(extracted_prices) >= 2:
                    if extracted_prices[1] not in prices['all_prices']:
                        prices['all_prices'].append(extracted_prices[1])
                    # Don't set as original_price yet, wait for Strategy 2 confirmation
                    
            except NoSuchElementException:
                if debug:
                    print("Could not find h4 with sing-pro-price")
            except Exception as e:
                if debug:
                    print(f"Error in Strategy 1: {e}")
            
            # Strategy 2: Look for the strikethrough span (original price - this is definitive)
            try:
                span_elem = self.driver.find_element(By.CSS_SELECTOR, 'span.text-decoration-line-through.text-muted')
                text = span_elem.text.strip()
                
                if debug:
                    print(f"Found strikethrough span: '{text}'")
                
                # Extract price from strikethrough
                price_match = re.search(r'Rs\.?\s*([0-9,]+)', text)
                if price_match:
                    price_str = price_match.group(1).replace(',', '')
                    try:
                        price = float(price_str)
                        prices['original_price'] = price
                        if price not in prices['all_prices']:
                            prices['all_prices'].append(price)
                    except ValueError:
                        pass
                        
            except NoSuchElementException:
                if debug:
                    print("Could not find strikethrough span")
            except Exception as e:
                if debug:
                    print(f"Error in Strategy 2: {e}")
            
            # If we have 2 prices in all_prices but no selling_price assigned, 
            # the lower one is usually the selling price
            if prices['selling_price'] is None and len(prices['all_prices']) >= 2:
                sorted_prices = sorted(prices['all_prices'])
                prices['selling_price'] = sorted_prices[0]
                prices['original_price'] = sorted_prices[1]
            
            # If we have selling_price and original_price is None, 
            # but we have 2 prices in all_prices, assign the other one
            if prices['selling_price'] is not None and prices['original_price'] is None:
                if len(prices['all_prices']) >= 2:
                    for p in prices['all_prices']:
                        if p != prices['selling_price']:
                            prices['original_price'] = p
                            break
            
            # Strategy 3: Parse with BeautifulSoup if Strategy 1 & 2 failed
            if not prices['all_prices']:
                if debug:
                    print("\n=== Strategy 3: Parsing page source with BeautifulSoup ===")
                
                page_source = self.driver.page_source
                soup = BeautifulSoup(page_source, 'html.parser')
                
                # Look for h4 with sing-pro-price
                h4_elem = soup.find('h4', class_=lambda x: x and 'sing-pro-price' in x)
                if h4_elem:
                    text = h4_elem.get_text(strip=True)
                    if debug:
                        print(f"Found h4: '{text}'")
                    
                    price_matches = re.findall(r'Rs\.?\s*([0-9,]+)', text)
                    for match in price_matches:
                        price_str = match.replace(',', '')
                        try:
                            price = float(price_str)
                            if price not in prices['all_prices']:
                                prices['all_prices'].append(price)
                        except ValueError:
                            continue
                
                # Look for strikethrough span
                span_elem = soup.find('span', class_=lambda x: x and 'text-decoration-line-through' in x)
                if span_elem:
                    text = span_elem.get_text(strip=True)
                    if debug:
                        print(f"Found span: '{text}'")
                    
                    price_match = re.search(r'Rs\.?\s*([0-9,]+)', text)
                    if price_match:
                        price_str = price_match.group(1).replace(',', '')
                        try:
                            price = float(price_str)
                            prices['original_price'] = price
                            if price not in prices['all_prices']:
                                prices['all_prices'].append(price)
                        except ValueError:
                            pass
                
                # Assign selling and original prices if we have multiple
                if len(prices['all_prices']) >= 2:
                    sorted_prices = sorted(prices['all_prices'])
                    if prices['selling_price'] is None:
                        prices['selling_price'] = sorted_prices[0]
                    if prices['original_price'] is None:
                        prices['original_price'] = sorted_prices[1]
            
            # Strategy 4: Search all text containing Rs/LKR as last resort
            if not prices['all_prices']:
                if debug:
                    print("\n=== Strategy 4: Searching all page text ===")
                
                try:
                    page_text = self.driver.find_element(By.TAG_NAME, 'body').text
                    matches = re.finditer(r'Rs\.?\s*([0-9,]+)', page_text, re.IGNORECASE)
                    
                    for match in matches:
                        price_str = match.group(1).replace(',', '')
                        try:
                            price = float(price_str)
                            if price not in prices['all_prices']:
                                prices['all_prices'].append(price)
                                if debug:
                                    print(f"Found price in text: {price}")
                                
                                # Limit to reasonable number of prices
                                if len(prices['all_prices']) >= 10:
                                    break
                        except ValueError:
                            continue
                except Exception as text_error:
                    if debug:
                        print(f"Error in text search: {text_error}")
            
            if debug:
                print(f"\n=== Final Results ===")
                print(f"All prices found: {prices['all_prices']}")
                print(f"Selling price: {prices['selling_price']}")
                print(f"Original price: {prices['original_price']}")
            
        except Exception as e:
            if debug:
                print(f"\n!!! Main Error: {str(e)}")
                import traceback
                traceback.print_exc()
        
        return prices
    

    def scrape_product(self, url, debug=False):
        """Main scraping method for Singer"""
        try:
            if debug:
                print(f"\nScraping Singer: {url}")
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

            product_data = {
                'url': url,
                'availability': 'unknown',
                'title': '',
                'product_type': '',
                'brand': '',
                'capacity': '',
                'inverter_type': '',
                'price': [0.0, 0.0],
                'warranty': [],
                #'selling_price': 0.0,
                #'market_price': 0.0,
                'current_price': 0.0,
                'original_price': 0.0,
                'success': True
            }

            # Extract tilte
            try:
                title_selectors = [
                    (By.CSS_SELECTOR, 'h5.single-page-product-title'),
                    (By.CSS_SELECTOR, '.product-title'),
                    (By.TAG_NAME, 'h1'),
                ]

                for by, selector in title_selectors:
                    try:
                        title_elem = self.driver.find_element(by, selector)
                        product_data['title'] = title_elem.text.strip()
                        break
                    except NoSuchElementException:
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

            # Extract availability
            try:
                page_source = self.driver.page_source
                soup = BeautifulSoup(page_source, 'html.parser')
                #from utils.common_extractors import extract_availability
                product_data['availability'] = self.extract_availability(soup)
            except Exception as e:
                if debug:
                   print(f"Error extracting availability: {str(e)}")

            # Extract prices
            price_info = self.extract_prices(debug=debug)

            # Format prices according to the structure
            if price_info['selling_price'] and price_info['original_price']:
                product_data['price'] = [price_info['selling_price'], price_info['original_price']]
                #product_data['selling_price'] = price_info['selling_price']
                #product_data['market_price'] = price_info['original_price']
                product_data['current_price'] = price_info['selling_price']
                product_data['original_price'] = price_info['original_price']
            elif price_info['selling_price']:
                product_data['price'] = [price_info['selling_price'], price_info['selling_price']]
                #product_data['selling_price'] = price_info['selling_price']
                product_data['current_price'] = price_info['selling_price']
                product_data['original_price'] = price_info['selling_price']

            # Extract warranty
            product_data['warranty'] = self.extract_warranty_info(debug=debug)

            return product_data
        
        except Exception as e:
            return {
                'url': url,
                'availability': 'unknown',
                'title': 'Error scraping product',
                'product_type': 'unknown',
                'brand': '',
                'capacity': '',
                'inverter_type': '',
                'price': [0.0, 0.0],
                'warranty': [f"Error: {str(e)}"],
                #'selling_price': 0.0,
                #'market_price': 0.0,
                'current_price': 0.0,
                'original_price': 0.0,
                'success': False,
            }