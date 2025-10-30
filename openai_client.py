import os
import logging

from dotenv import load_dotenv
from openai import OpenAI

# -----------------------
# Configuration & Setup
# -----------------------
load_dotenv()  # loads .env in current directory if present

OPENROUTER_KEY = os.environ.get("OPENROUTER_API_KEY")
BASE_URL = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")

# Ensure valid OpenRouter config
if BASE_URL and "deepseek" in BASE_URL.lower():
    print("⚠️ Detected incorrect BASE_URL. Resetting to https://openrouter.ai/api/v1")
    BASE_URL = "https://openrouter.ai/api/v1"

# Basic validation and helpful error messages
if not OPENROUTER_KEY:
    raise RuntimeError(
        "❌ OPENROUTER_API_KEY not set.\n"
        "Please set it in your environment or in a .env file:\n"
        "OPENROUTER_API_KEY=sk-xxxxx"
    )

if not BASE_URL.startswith("http"):
    # Defensive check to avoid malformed base URL causing confusing 405s.
    logging.warning(
        "BASE_URL looks suspicious: %s. "
        "Defaulting to https://openrouter.ai/api/v1", BASE_URL
    )
    BASE_URL = "https://openrouter.ai/api/v1"

# Logging configuration
logging.basicConfig(
    filename="dita_app.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s: %(message)s",
)

# OpenAI / OpenRouter client
client = OpenAI(base_url=BASE_URL, api_key=OPENROUTER_KEY)