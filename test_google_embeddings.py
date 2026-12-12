import os
from google import genai
from dotenv import load_dotenv

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GOOGLE_API_KEY")
)

texts = [
    "How do I handle a conveyor belt emergency?",
    "What is the procedure for stopping machinery?"
]

response = client.models.embed_content(
    model="gemini-embedding-001",
    contents=texts
)

for i, embedding in enumerate(response.embeddings):
    print(f"\nText {i + 1}: {texts[i]}")
    print("Embedding dimensions:", len(embedding.values))
    print("First 5 values:", embedding.values[:5])
