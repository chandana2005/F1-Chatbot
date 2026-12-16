"""
Test script for verifying Google Gemini API connection and configuration.
Uses the official google-genai SDK with the Gemini Interactions API.
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Locate and load the root .env file
ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT_DIR / ".env"
load_dotenv(dotenv_path=ENV_PATH)


def test_gemini_connection():
    api_key = os.getenv("GEMINI_API_KEY")

    # Validate that the API key exists and is not the default placeholder
    if not api_key or not api_key.strip() or api_key == "your_gemini_api_key_here":
        print("\n[!] Error: GEMINI_API_KEY is missing or not configured.")
        print(f"Please create/update your '.env' file at: {ENV_PATH}")
        print("Add your Gemini API key: GEMINI_API_KEY=your_actual_key\n")
        sys.exit(1)

    print("[*] GEMINI_API_KEY found.")
    print("[*] Initializing Google GenAI client...")

    try:
        from google import genai

        # Initialize GenAI client with API key (never logging the key itself)
        client = genai.Client(api_key=api_key)

        model_name = "gemini-3.5-flash-lite"
        prompt = "Explain what Formula 1 DRS is in three simple sentences."

        print(f"[*] Sending prompt via Interactions API to model '{model_name}':")
        print(f"    \"{prompt}\"\n")

        # Create interaction using the Interactions API
        interaction = client.interactions.create(
            model=model_name,
            input=prompt,
        )

        print("=== Gemini Response ===")
        print(interaction.output_text)
        print("========================")
        print("[+] Connection test successful!\n")

    except ImportError:
        print("\n[!] Error: 'google-genai' package is not installed.")
        print("Please run: pip install -r requirements.txt\n")
        sys.exit(1)
    except Exception as e:
        print(f"\n[!] Gemini API Error encountered: {e}")
        print("Please check your API key validity and network connection.\n")
        sys.exit(1)


if __name__ == "__main__":
    test_gemini_connection()
