"""RAG module using ChromaDB for regulation retrieval."""
import json
import os
from typing import Any

import chromadb
from chromadb.config import Settings

from .config import CHROMA_PERSIST_DIR, REGULATIONS_JSON, TOP_K
from .llm import get_embedding

# Module-level collection reference
_collection = None


def init_chroma() -> chromadb.Collection:
    """Initialize or load the ChromaDB collection.

    Returns:
        The ChromaDB collection for regulations.
    """
    global _collection

    os.makedirs(CHROMA_PERSIST_DIR, exist_ok=True)

    client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
    _collection = client.get_or_create_collection(
        name="regulations",
        metadata={"hnsw:space": "cosine"},
    )

    return _collection


async def build_index(regulations_json_path: str | None = None) -> int:
    """Build the vector index from regulations JSON file.

    Args:
        regulations_json_path: Path to the regulations JSON file.
            Defaults to REGULATIONS_JSON from config.

    Returns:
        Number of documents indexed.
    """
    global _collection

    if _collection is None:
        init_chroma()

    json_path = regulations_json_path or REGULATIONS_JSON

    if not os.path.exists(json_path):
        raise FileNotFoundError(f"Regulations file not found: {json_path}")

    with open(json_path, "r", encoding="utf-8") as f:
        regulations = json.load(f)

    # Clear existing data
    if _collection.count() > 0:
        all_ids = _collection.get()["ids"]
        if all_ids:
            _collection.delete(ids=all_ids)

    # Index each regulation article
    ids = []
    documents = []
    metadatas = []
    embeddings = []

    for i, reg in enumerate(regulations):
        doc_id = f"reg_{i}"
        # Build a searchable text from the regulation fields
        content = reg.get("content", "")
        doc_text = f"{reg.get('document', '')} {reg.get('article_number', '')} {content}"
        # Truncate for embedding (max ~500 chars for efficiency)
        if len(doc_text) > 500:
            doc_text = doc_text[:500]

        embedding = await get_embedding(doc_text)

        ids.append(doc_id)
        documents.append(doc_text)
        metadatas.append({
            "rule_id": reg.get("id", doc_id),
            "document": reg.get("document", ""),
            "article": reg.get("article_number", ""),
            "content": content[:800],
            "chapter": reg.get("chapter", ""),
            "preconditions": reg.get("preconditions", "无")[:200],
            "exceptions": reg.get("exceptions", "无")[:200],
            "implicit_logic": reg.get("implicit_logic", "无")[:200],
            "is_prohibition": str(reg.get("is_prohibition", False)),
        })
        embeddings.append(embedding)

    # Add to collection in batches
    batch_size = 100
    for start in range(0, len(ids), batch_size):
        end = min(start + batch_size, len(ids))
        _collection.add(
            ids=ids[start:end],
            documents=documents[start:end],
            metadatas=metadatas[start:end],
            embeddings=embeddings[start:end],
        )

    return len(ids)


async def search(query_text: str, top_k: int | None = None) -> list[dict[str, Any]]:
    """Search ChromaDB for relevant regulation articles.

    Args:
        query_text: The content text to search regulations for.
        top_k: Number of results to return. Defaults to TOP_K from config.

    Returns:
        List of dicts with regulation metadata and relevance info.
    """
    global _collection

    if _collection is None:
        init_chroma()

    k = top_k or TOP_K

    # If collection is empty, return empty results
    if _collection.count() == 0:
        return []

    # Get embedding for query
    query_embedding = await get_embedding(query_text)

    # Query ChromaDB
    results = _collection.query(
        query_embeddings=[query_embedding],
        n_results=min(k, _collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    # Format results
    formatted = []
    if results and results["metadatas"] and results["metadatas"][0]:
        for i, metadata in enumerate(results["metadatas"][0]):
            formatted.append({
                "rule_id": metadata.get("rule_id", ""),
                "document": metadata.get("document", ""),
                "article": metadata.get("article", ""),
                "content": metadata.get("content", ""),
                "preconditions": metadata.get("preconditions", "无"),
                "exceptions": metadata.get("exceptions", "无"),
                "implicit_logic": metadata.get("implicit_logic", "无"),
                "is_prohibition": metadata.get("is_prohibition", "False") == "True",
                "distance": results["distances"][0][i] if results["distances"] else None,
            })

    return formatted
