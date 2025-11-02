"""Common extraction functions used by all retailers"""
from bs4 import BeautifulSoup
import re 

"""Common extraction functions used by all retailers"""
from bs4 import BeautifulSoup
import re 

def extract_availability(soup):
    """
    Extract availability status from BeautifulSoup object
    
    Args:
        soup: BeautifulSoup parsed HTML
    
    Returns:
        str: "in stock", "out of stock", or "unknown"
    """

    # Method 0: Check for disabled "Add to Cart" button with "Sold out" text
    add_to_cart_buttons = soup.find_all('button', {'type': 'submit', 'name': 'add'})
    for button in add_to_cart_buttons:
        if button.get('disabled') is not None:
            button_text = button.get_text(strip=True).lower()
            if 'sold out' in button_text:
                return "out of stock"
    
    # Method 0.1: General check for any disabled button with sold out text
    disabled_buttons = soup.find_all('button', disabled=True)
    for button in disabled_buttons:
        button_text = button.get_text(strip=True).lower()
        if 'sold out' in button_text or 'out of stock' in button_text:
            return "out of stock"

    # Method 0.2: Singer-specific structure - Look for badge with "Available" text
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
            elif 'out of stock' in text or 'out-of-stock' in text or 'unavailable' in text or 'sold out' in text:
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
        elif 'out of stock' in availability_text or 'out-of-stock' in availability_text or 'sold out' in availability_text:
            return "out of stock"

    # Method 3: Simple text search for standalone "AVAILABLE" or "SOLD OUT"
    # This handles cases where it's just displayed as text without a label
    if re.search(r'\bSOLD OUT\b', all_text, re.IGNORECASE):
        return "out of stock"
    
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
                elif 'out of stock' in text or 'sold out' in text:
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
        if button:
            # Check if button is disabled
            if button.get('disabled') is not None:
                button_text = button.get_text(strip=True).lower()
                if 'sold out' in button_text or 'out of stock' in button_text:
                    return "out of stock"
            elif not button.get('disabled'):
                # If button exists and is not disabled, likely in stock
                button_text = button.get_text(strip=True).lower()
                if 'add to cart' in button_text or 'buy now' in button_text:
                    return "in stock"
            
    return "unknown"

def get_product_type(title: str):
    """Extract product type from title"""
    title_lower = title.lower()

    # Define product type keywords
    product_types = {
        'AC': ['air conditioner', 'ac', 'inverter', 'airconditioner', 'a/c'],
        'TV': ['television', 'tv'],
        'Refrigerator': ['refrigerator', 'fridge', 'freezer'],
        'Washing Machine': ['washing machine', 'washer', 'wash machine'],
        'Microwave': ['microwave', 'micro wave'],
        'Oven': ['oven'],
        'Dishwasher': ['dishwasher', 'dish washer'],
        'Water Heater': ['water heater', 'geyser'],
        'Fan': ['fan', 'ceiling fan', 'table fan'],
        'Iron': ['iron', 'steam iron'],
        'Vacuum Cleaner': ['vacuum', 'vacuum cleaner'],
        'Blender': ['blender', 'mixer'],
        'Rice Cooker': ['rice cooker'],
        'Cooker': ['cooker', 'pressure cooker'],
        'Kettle': ['kettle', 'electric kettle'],
        'Toaster': ['toaster'],
        'Gas Cooker': ['gas cooker', 'gas stove'],
    }

    # Check each product type
    for product_type, keywords in product_types.items():
        for keyword in keywords:
            if keyword in title_lower:
                return product_type
            
    return 'Other'


def get_brand(title):
    """
    Extract brand name from product title using a known brand list.
    
    Args:
        title (str): Product title string
        
    Returns:
        str: Extracted brand name or 'Unknown' if not found
    """
    
    # Comprehensive list of air conditioner brands
    KNOWN_BRANDS = [
        # Major international brands
        'Samsung', 'LG', 'Daikin', 'Mitsubishi', 'Panasonic', 'Toshiba',
        'Hitachi', 'Fujitsu', 'Sharp', 'Haier', 'Gree', 'Midea',
        'Carrier', 'Trane', 'Lennox', 'Rheem', 'Goodman', 'York',
        'Frigidaire', 'GE', 'Whirlpool', 'Electrolux', 'Bosch',
        
        # Regional/Local brands (add more as needed)
        'Singer', 'Abans', 'Hyundai', 'BG', 'Innovex', 'Sisil',
        'Damro', 'Softlogic', 'Glomax', 'Sanford', 'Geepas',
        
        # Chinese brands
        'TCL', 'Hisense', 'Aux', 'Chigo', 'Kelon', 'Changhong',
        
        # Other brands
        'Voltas', 'Blue Star', 'O General', 'Mitsubishi Electric',
        'Mitsubishi Heavy', 'Lloyd', 'Godrej', 'Onida', 'Videocon'
    ]
    
    # Handle None or empty titles
    if not title or not isinstance(title, str):
        return 'Unknown'
    
    # Clean the title
    title_cleaned = title.strip()
    
    if not title_cleaned:
        return 'Unknown'
    
    # Convert to uppercase for case-insensitive comparison
    title_upper = title_cleaned.upper()
    
    # Check for exact matches at the start of the title
    for brand in KNOWN_BRANDS:
        brand_upper = brand.upper()
        
        # Check if title starts with the brand name
        # Use word boundary to avoid partial matches
        if title_upper.startswith(brand_upper):
            # Verify it's followed by a space, dash, or end of string
            next_char_pos = len(brand_upper)
            if next_char_pos >= len(title_upper) or title_upper[next_char_pos] in [' ', '-', '_']:
                return brand
    
    # Fallback: try to extract first word(s) before numbers or common keywords
    import re
    match = re.match(r'^([A-Za-z][A-Za-z\s&\.]*?)(?=\s*\d|Air|AC\b|\s*-)', title_cleaned)
    if match:
        extracted = match.group(1).strip()
        # Check if extracted brand is in known list (case-insensitive)
        for brand in KNOWN_BRANDS:
            if extracted.upper() == brand.upper():
                return brand
        return extracted
    
    # Last resort: return first word
    first_word = title_cleaned.split()[0] if title_cleaned.split() else 'Unknown'
    
    # Remove any trailing non-alphabetic characters
    first_word = re.sub(r'[^A-Za-z]+$', '', first_word)
    
    return first_word if first_word else 'Unknown'


def get_capacity(title):
    """
    Extract BTU capacity from air conditioner product title.
    
    Args:
        title (str): Product title string
        
    Returns:
        str: BTU capacity as formatted string (e.g., "12,000 BTU"), or None if not found
    """
    
    # Handle None or empty titles
    if not title or not isinstance(title, str):
        return None
    
    # Clean the title
    title_cleaned = title.strip().upper()
    
    if not title_cleaned:
        return None
    
    # Pattern 1: Look for BTU with or without space
    btu_pattern = r'(\d{1,3}(?:,?\d{3})*)\s*BTU'
    match = re.search(btu_pattern, title_cleaned)
    
    if match:
        # Extract the number and remove commas
        btu_value = int(match.group(1).replace(',', ''))
        # Format with comma separator
        return f"{btu_value:,} BTU"
    
    # Pattern 2: Common BTU values as standalone numbers
    common_btu_values = [5000, 6000, 7000, 8000, 9000, 10000, 12000, 
                         14000, 18000, 24000, 30000, 36000]
    
    numbers = re.findall(r'\b(\d{4,5})\b', title_cleaned)
    
    for num in numbers:
        num_int = int(num)
        if num_int in common_btu_values:
            return f"{num_int:,} BTU"
    
    return None


import re

def get_inverter_type(title):
    """
    Extract inverter type from air conditioner product title.
    
    Args:
        title (str): Product title string
        
    Returns:
        str: "Inverter", "Non-Inverter", or None if not found
    """
    
    # Handle None or empty titles
    if not title or not isinstance(title, str):
        return None
    
    # Clean the title
    title_cleaned = title.strip().upper()
    
    if not title_cleaned:
        return None
    
    # Pattern 1: Look for "Non-Inverter" or "Non Inverter" (check this first!)
    non_inverter_pattern = r'NON[-\s]?INVERTER'
    if re.search(non_inverter_pattern, title_cleaned):
        return "Non-Inverter"
    
    # Pattern 2: Look for "Inverter" (only if "Non-Inverter" not found)
    inverter_pattern = r'\bINVERTER\b'
    if re.search(inverter_pattern, title_cleaned):
        return "Inverter"
    
    # If neither found, return None
    return "Non-Inverter"
