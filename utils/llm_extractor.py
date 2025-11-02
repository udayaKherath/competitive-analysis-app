"""LLM-based product information extraction"""
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage
from config import Config
import json 
import os 
import re
import traceback

# Initialize LLM
llm = None
if Config.GROQ_API_KEY:
    try:
        llm = ChatGroq(
            groq_api_key=Config.GROQ_API_KEY,
            model=Config.LLM_MODEL
        )
        print(f"✓ LLM initialized: {Config.LLM_MODEL}")
    except Exception as e:
        print(f"⚠️ Failed to initialize LLM: {str(e)}")
        llm = None

else:
    print("⚠️ GROQ_API_KEY not found. LLM extraction disabled.")



def extract_product_info_with_llm_singer(raw_content, custom_llm=None, debug=False):
    """
    Extract product information from raw HTML/text content using LLM

    Args:
        raw_content: Raw content from the tavily api
        custom_llm: Optional custom LLM instance (uses global LLM if None)
        debug: Enable debug output

    Returns:
        dict: Product information in the standard format
    """

    llm_to_use = custom_llm or llm

    if not llm_to_use:
        if debug:
            print("⚠️ LLM not available, skipping extraction")
        return None
    
    try:
        prompt = f"""
        Extract the following product information from the given content and return ONLY a valid JSON object with no additional text:

        {{
            "title": "product title",
            "price": [selling_price, original_price],
            "availability": "in stock or out of stock",
            "warranty": ["warranty point 1", "warranty point 2"]
        }}

        Rules:
        - If original price is not found, use selling price for both values in the price array
        - Return prices as numbers without currency symbols
        - Warranty should be a list of strings
        - If information is not found, use empty string or empty list
        - Return ONLY the JSON object, no markdown formatting, no explanations

        Content:
        {raw_content[:5000]}
        """
        if debug:
            print(f"\n=== Sending to LLM ===")
            print(f"Content length: {len(raw_content)} chars")

        # Send to LLM
        response = llm_to_use.invoke([HumanMessage(content=prompt)])

        # Parse response
        response_text = response.content.strip()

        if debug:
            print(f"\n=== LLM Response ===")
            print(response_text[:500])

        # Clean up response (remove markdown code blocks if present)
        if response_text.startswith("```json"):
            response_text = response_text.replace("```json", "").replace("```", "").strip()
        elif response_text.startswith("```"):
            response_text = response_text.replace("```", "").strip()

        # Parse JSON
        product_info = json.loads(response_text)

        # Format to match the structure
        formatted_product = {
            'title': product_info.get('title', ''),
            'price': product_info.get('price', [0.0, 0.0]),
            'availability': product_info.get('availability', 'unknown'),
            'warranty': product_info.get('warranty', []),
            'selling_price': 0.0,
            'market_price': 0.0,
            'current_price': 0.0,
            'original_price': 0.0,
            'success': True,
        }

        # Populate price fields
        if formatted_product['price'] and len(formatted_product['price']) >= 2:
            formatted_product['selling_price'] = formatted_product['price'][0]
            formatted_product['market_price'] = formatted_product['price'][1]
            formatted_product['current_price'] = formatted_product['price'][0]
            formatted_product['original_price'] = formatted_product['price'][1]
        elif formatted_product['price'] and len(formatted_product['price']) == 1:
            formatted_product['selling_price'] = formatted_product['price'][0]
            formatted_product['current_price'] = formatted_product['price'][0]

        if debug:
            print(f"\n✓ Successfully extracted: {formatted_product['title']}")

        return formatted_product
    
    except json.JSONDecodeError as e:
        if debug:
            print(f"❌ Failed to parse LLM response as JSON: {str(e)}")
            print(f"Response was: {response_text}")
        return None
    except Exception as e:
        if debug:
            print(f"❌ Error in LLM extraction: {str(e)}")
            traceback.print_exc()
        return None
    


def extract_product_info_with_llm_brownsdeals(raw_content, custom_llm=None, debug=False):
    """
    Extract product information from raw HTML/text content using LLM

    Args:
        raw_content: Raw content from the tavily api
        custom_llm: Optional custom LLM instance (uses global LLM if None)
        debug: Enable debug output

    Returns:
        dict: Product information in the standard format
    """

    llm_to_use = custom_llm or llm

    if not llm_to_use:
        if debug:
            print("⚠️ LLM not available, skipping extraction")
        return None
    
    try:
        prompt = f"""
        Extract the following warranty information from the text below. Return the information in JSON format.
        Required fields:
        1. warranty_info: Complete warranty details as a structured object with:
            - unit_warranty: warranty period for the unit (e.g., "1 year")
            - compressor_warranty: warranty period for compressor if applicable (e.g., "5 years")
            - additional_details: any other warranty information (array of strings)

        Return ONLY valid JSON, no additional text or explanation.

        Product Content:
        {raw_content[:6000]}

        Expected JSON format:
        {{
            "warranty_info": {{
                "unit_warranty": "2 year",
                "compressor_warranty": "10 years",
                "additional_details": ["4 free services", "Free installation within 4 meters"]
            }}
        }}
        """
        if debug:
            print(f"\n=== Sending to LLM ===")
            print(f"Content length: {len(raw_content)} chars")

        
        # Send to LLM
        response = llm_to_use.invoke([HumanMessage(content=prompt)])

        # Parse response
        content = response.content if hasattr(response, 'content') else str(response)

        if debug:
            print(f"\n=== LLM Response ===")
            print(content[:500])

        # Clean up response (remove markdown code blocks if present)
        if content.startswith("```json"):
            content = content.replace("```json", "").replace("```", "").strip()
        elif content.startswith("```"):
            content = content.replace("```", "").strip()

        content = re.sub(r'```json\s*', '', content)
        content = re.sub(r'```\s*', '', content)

        # Parse JSON
        result = json.loads(content)

        formatted_product = {
            'title': result.get('title', 'Unknown Product'),
            'warranty': [result.get('warranty_info', {})],  # Note: array format to match expected structure
            'warranty_info': result.get('warranty_info', {}),
            'success': True
        }

        if debug:
            print(f"✓ Successfully extracted warranty info")

        return formatted_product
        
    except Exception as e:
        if debug:
            print(f"❌ Failed to parse LLM response as JSON: {str(e)}")
            print(f"Response was: {content}")
        return {
            "title": "Extraction Failed",
            "warranty": [f"JSON parsing error: {str(e)}"],
            "warranty_info": {
                "unit_warranty": "unknown",
                "compressor_warranty": "unknown",
                "additional_details": []
            },
            "error": f"JSON parsing error: {str(e)}",
            'success': False
        }

    except json.JSONDecodeError as e:
        if debug:
            print(f"❌ Error in LLM extraction: {str(e)}")
            import traceback
            traceback.print_exc()
        return {
            "warranty_info": {
                "unit_warranty": "unknown",
                "compressor_warranty": "unknown",
                "additional_details": []
            },
            "error": str(e),
            'success': False
        }