"""Tavily search function"""
from tavily import TavilyClient
import pandas as pd
from config import Config
import json

tavily = TavilyClient(api_key=Config.TAVILY_API_KEY)

def search_product(product_name: str, retailer_name: str, retailer_domain: str, debug=False):
    """Search for a specific product on a retailer's website"""
    query = f"{product_name} site:{retailer_domain}"

    try:
        response = tavily.search(
            query=query,
            search_depth="advanced",
            max_results=10,
            include_answer=True,
            include_domains=[retailer_domain],
            include_raw_content=True,
            include_images=False,
        )

        detailed_results = []
        for result in response.get('results', []):
            url = result.get('url', '').lower()
            title = result.get('title', '')
            title_lower = title.lower()

            # EXCLUDE collection/category pages
            is_collection_page = any([
                '/categories/' in url, '/category/' in url,
                url.endswith('/shop/'), url.endswith('/shop'),
                '/catalogue/' in url, '/catalog/' in url,
                '/browse/' in url, '/search' in url,
                '/results' in url, '/listing' in url,
                '/all-products' in url,
            ])

            ends_with_category = any(url.endswith(pattern) for pattern in
                                     ['/air-conditioners-ac', '/air-conditioners', '/ac', '/electronics', '/appliances', '/products'])
            
            # INCLUDE product page indicators
            url_path = url.split('?')[0]

            is_product_page = any([
                '/collections/' in url, '/collection/' in url,
                '/product/' in url,
                '/products/' in url and not url_path.endswith('/products') and not url_path.endswith('/products/'),
                '/item/' in url, '/p/' in url, '/dp/' in url,
                '/pd/' in url, '-p-' in url, '/sku/' in url,
            ])

            # Word matching
            product_words = set(w for w in product_name.lower().split() if len(w) > 2)
            title_words = set(w for w in title_lower.split() if len(w) > 2)
            matching_words = product_words & title_words
            word_match_ratio = len(matching_words) / len(product_words) if product_words else 0

            # Important terms (brands, models, BTU)
            important_terms = []
            for word in product_name.split():
                if any([
                    word.upper() == word and len(word) > 1,
                    'btu' in word.lower(),
                    any(c.isdigit() for c in word),
                ]):
                    important_terms.append(word.lower())

            important_match = sum(1 for term in important_terms if term in title_lower)
            important_ratio = important_match / len(important_terms) if important_terms else 0

            if debug:
                print(f"\n--- Analyzing: {title}")
                print(f"URL: {url}")
                print(f"Word match: {word_match_ratio:.2f}, Important: {important_ratio:.2f}")

            # Skip collection pages
            if is_collection_page and not is_product_page:
                if debug:
                    print("❌ SKIPPED: Collection page")
                continue

            if ends_with_category and not is_product_page and word_match_ratio < 0.7:
                if debug:
                    print("❌ SKIPPED: Category endpoint")
                continue

            # Calculate adjusted score
            adjusted_score = result.get('score', 0)
            if is_product_page:
                adjusted_score += 0.4
            if word_match_ratio > 0.4:
                adjusted_score += word_match_ratio * 0.3
            if important_ratio > 0.5:
                adjusted_score += important_ratio * 0.4
            if is_collection_page:
                adjusted_score -= 0.3

            if debug:
                print(f"✅ INCLUDED: Score: {adjusted_score:.2f}")

            detailed_results.append({
                'title': title,
                'url': result.get('url', ''),
                'content': result.get('content', ''),
                'raw_content': result.get('raw_content', ''),
                'score': result.get('score', 0),
                'adjusted_score': adjusted_score,
                'word_match_ratio': word_match_ratio,
                'important_match_ratio': important_ratio,
                'is_likely_product_page': is_product_page,
                'matching_words': list(matching_words),
            })

        detailed_results.sort(key=lambda x: x['adjusted_score'], reverse=True)
        detailed_results = detailed_results[:5]

        return {
            'retailer': retailer_name,
            'query': response.get('query', query),
            'results': detailed_results,
            'answer': response.get('answer', ''),
            'success': True,
            'total_filtered': len(detailed_results)
        }
    except Exception as e:
        return {
            'retailer': retailer_name,
            'results': [],
            'success': False,
            'error': str(e)
        }
    

def get_multiple_products_singer(product_info_file="product_info.json", retailer_name="singersl"):
    """
    Extract products from product_info.json and search for them using Tavily
    
    Returns:
        DataFrame with columns: searched_product, title, url, raw_content
    """
    
    with open(product_info_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    products = []
    for retailer in data["retailers"]:
        if retailer["retailer"] == retailer_name:
            products.extend(retailer["products"])
    
    print(f"✅ Extracted {len(products)} products from {retailer_name}")
    
    retailer_domain = Config.RETAILERS.get(retailer_name, f"{retailer_name}.com")
    
    all_results = []
    for product in products:
        print(f"🔍 Searching: {product}")
        result_data = search_product(product, retailer_name, retailer_domain)
        results = result_data["results"]
        
        if results:
            df = pd.DataFrame(results)
            
            # Case A: brochure URLs (must have raw_content)
            if retailer_name == "singersl":
                brochure_df = df[
                    df["url"].str.startswith("https://www.singersl.com/brochure/") &
                    df["raw_content"].notna()
                ]
                if not brochure_df.empty:
                    brochure_df = brochure_df.sort_values(
                        by=["score", "adjusted_score"], 
                        ascending=[False, False]
                    )
                    best_match = brochure_df.iloc[0][["title", "url", "raw_content"]].copy()
                    best_match["searched_product"] = product
                    all_results.append(best_match)
                    print(f"  ✓ Found brochure: {best_match['url']}")
                    continue
            
            # Case B: product URLs
            product_url_pattern = f"https://www.{retailer_domain}/product/"
            other_df = df[
                df["url"].str.startswith(product_url_pattern)
            ]
            
            if not other_df.empty:
                other_df = other_df.sort_values(
                    by=["score", "adjusted_score"], 
                    ascending=[False, False]
                )
                best_match = other_df.iloc[0][["title", "url", "raw_content"]].copy()
                best_match["searched_product"] = product
                all_results.append(best_match)
                print(f"  ✓ Found product: {best_match['url']}")
            else:
                print(f"  ⚠️ No valid URL found for: {product}")
    
    if all_results:
        final_df = pd.DataFrame(all_results)
        print(f"\n✅ Total results: {len(final_df)}")
        return final_df
    else:
        print("⚠️ No valid results found")
        return pd.DataFrame(columns=["searched_product", "title", "url", "raw_content"])
    


def get_multiple_products_brownsdeals(product_info_file="product_info.json", retailer_name="brownsdeals"):
    with open("product_info.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    products = []
    for retailer in data["retailers"]:
        if retailer["retailer"] == retailer_name:
            products.extend(retailer["products"])

    print(f"✅ Extracted {len(products)} products")

    retailer_domain = Config.RETAILERS.get(retailer_name, f"{retailer_name}.com")

    all_results = []

    for product in products:
        result_data = search_product(product, retailer_name, retailer_domain)
        results = result_data["results"]

        if results:
            df = pd.DataFrame(results)

            # Filter rows: correct URL + raw_content not None
            df = df[
                (
                    df["url"].str.startswith("https://brownsdeals.com/products/") | # https://brownsdeals.com/products/")
                    df["url"].str.startswith("https://brownsdeals.com/si/products/")  # https://brownsdeals.com/si/products/
                ) & 
                (df["raw_content"].notna())
            ]


            if not df.empty:
                # Sort by score and adjusted_score (descending)
                df = df.sort_values(by=["score", "adjusted_score"], ascending=[False, False])

                # Pick the top row
                best_match = df.iloc[0][["title", "url", "raw_content"]]
                best_match["searched_product"] = product
                all_results.append(best_match)

    if all_results:
        final_df = pd.DataFrame(all_results)
        return final_df
    else:
        print("⚠️ No valid results found with correct conditions.")
        return pd.DataFrame(columns=["searched_product", "title", "url", "raw_content"])
    


def get_multiple_products_buyabans(product_info_file="product_info.json", retailer_name="buyabans"):
    with open("product_info.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    products = []
    for retailer in data["retailers"]:
        if retailer["retailer"] == retailer_name:
            products.extend(retailer["products"])

    print(f"✅ Extracted {len(products)} products")

    retailer_domain = Config.RETAILERS.get(retailer_name, f"{retailer_name}.com")

    all_results = []

    for product in products:
        result_data = search_product(product, retailer_name, retailer_domain)
        results = result_data["results"]

        if results:
            df = pd.DataFrame(results)

            df = df[
                df["url"].str.startswith("https://buyabans.com/")
            ]

            if not df.empty:
                # Sort by score and adjusted_score (descending)
                df = df.sort_values(by=["word_match_ratio", "adjusted_score"], ascending=[False, False])

                # Pick the top row
                best_match = df.iloc[0][["title", "url", "raw_content"]]
                best_match["searched_product"] = product
                all_results.append(best_match)

    if all_results:
        final_df = pd.DataFrame(all_results)
        return final_df
    else:
        print("⚠️ No valid results found with correct conditions.")
        return pd.DataFrame(columns=["searched_product", "title", "url", "raw_content"])

