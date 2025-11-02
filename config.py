"""Configuration for all retailers"""
import os
from dotenv import load_dotenv

# Load environment variables from .env file (for local development)
load_dotenv()

def get_secret(key, default=""):
    """
    Get secret from Streamlit secrets (cloud) or environment variables (local)
    """
    try:
        # Try to import streamlit and get from secrets (for Streamlit Cloud)
        import streamlit as st
        return st.secrets.get(key, default)
    except (ImportError, FileNotFoundError, KeyError):
        # Fallback to environment variables (for local development)
        return os.getenv(key, default)

class Config:
    TAVILY_API_KEY = get_secret("TAVILY_API_KEY")
    GROQ_API_KEY = get_secret("GROQ_API_KEY", "")

    RETAILERS = {
        'singersl': 'singersl.com',
        'abans': 'buyabans.com',
        'brownsdeals': 'brownsdeals.com'
    }

    OUTPUT_FILE = 'retailer_products.json'

    # Chrome options
    HEADLESS = True
    SELENIUM_TIMEOUT = 10

    # LLM settings
    LLM_MODEL = "llama-3.3-70b-versatile" #deepseek-r1-distill-llama-70b
    USE_LLM_EXTRACTION = True