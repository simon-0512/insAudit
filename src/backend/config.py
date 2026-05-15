"""Configuration for the compliance review system."""
import os

# Bailian API (OpenAI compatible)
API_KEY = os.getenv("DASHSCOPE_API_KEY", "sk-9bc02c3e17144b76b7be4c9cf4798aaf")
BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
TEXT_MODEL = "qwen-max"
VISION_MODEL = "qwen-vl-max"
EMBEDDING_MODEL = "text-embedding-v3"

# ChromaDB
CHROMA_PERSIST_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "chroma_db")
REGULATIONS_JSON = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "regulations_enriched.json")

# RAG
TOP_K = 10
