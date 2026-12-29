import os
from pathlib import Path

from dotenv import load_dotenv

# The .env file in the project folder, next to main.py.
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
REQUIRED_KEYS = ["ANTHROPIC_API_KEY", "HUME_API_KEY", "LANGCHAIN_API_KEY"]


def load_api_keys():
    """
    Load the API keys from the project's .env file.

    Values in the file win over environment variables that are already set on the computer.

    Raises:
        RuntimeError: If the file or any of the required keys is missing.
    """
    if not ENV_FILE.exists():
        raise RuntimeError(f"No .env file found. Copy .env.example to {ENV_FILE} and add your API keys.")

    load_dotenv(ENV_FILE, override=True)
    missing = [key for key in REQUIRED_KEYS if not os.getenv(key)]
    if missing:
        raise RuntimeError(f"Add these keys to {ENV_FILE}: {', '.join(missing)}")
