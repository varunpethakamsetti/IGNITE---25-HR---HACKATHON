from dotenv import load_dotenv
from google import genai
import os

# Load API key from .env
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    print("API key not found. Check your .env file.")
    exit()

# Connect to Gemini
client = genai.Client(api_key=api_key)

try:
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents="Generate one simple Mathematics question about matrices."
    )

    print("\nGemini connection successful!")
    print("\nGenerated Question:")
    print(response.text)

except Exception as e:
    print("Gemini connection failed:")
    print(e)