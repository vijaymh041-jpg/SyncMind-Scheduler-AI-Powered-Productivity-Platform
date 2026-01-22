from google import genai
from google.genai import types
import os
import time

# --- CONFIGURATION ---
MY_API_KEY = "AIzaSyBAecgdsvDKcFjppMqVXi0RE4ExrKX2SQA" 

client = genai.Client(api_key=MY_API_KEY)

try:
    print("Sending message...")
    
    # We switch to 1.5-flash for better stability on the free tier
    response = client.models.generate_content(
        model="gemini-1.5-flash-002", 
        contents="Write a 3-line poem about coding."
    )
    print("\n--- GEMINI SAYS: ---")
    print(response.text)

except Exception as e:
    # If the error contains "429", it prints a friendly message
    if "429" in str(e):
        print("\n[!] You hit the speed limit. Please wait 60 seconds and try again.")
    else:
        print(f"\nError: {e}")