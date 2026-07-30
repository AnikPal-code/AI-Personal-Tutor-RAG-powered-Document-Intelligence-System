from dotenv import load_dotenv
import os

load_dotenv()

OLLAMA_API_KEY = os.getenv("OLLAMA_API_KEY")
HF_TOKEN = os.getenv("HF_TOKEN")