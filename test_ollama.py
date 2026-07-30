from ollama import Client
from dotenv import load_dotenv
import os

load_dotenv()

client = Client(
    host="https://ollama.com/api",
    headers={
        "Authorization": f"Bearer {os.getenv('OLLAMA_API_KEY')}"
    }
)

models = client.list()

print(models)