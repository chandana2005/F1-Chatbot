import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from google import genai
from backend.app.config import settings

client = genai.Client(api_key=settings.gemini_api_key)

print("Testing Gemini with Google Search...")

interaction = client.interactions.create(
    model="gemini-3.5-flash-lite",
    input=(
        "Who won the 2025 Formula 1 Drivers' World Championship? "
        "Give the winner, points, and sources. Use current web search."
    ),
    tools=[{"type": "google_search"}],
)

print("\n--- CHATBOT RESPONSE ---")
print(interaction.output_text)

print("\nGoogle Search test completed.")
