"""Wrapper around OpenAI client for Bailian API (DashScope compatible)."""
import asyncio
import httpx
import certifi
from functools import lru_cache
from openai import OpenAI

from .config import API_KEY, BASE_URL, TEXT_MODEL, VISION_MODEL, EMBEDDING_MODEL


@lru_cache(maxsize=1)
def get_client() -> OpenAI:
    """Get a configured OpenAI client for Bailian API."""
    http_client = httpx.Client(verify=certifi.where())
    return OpenAI(
        api_key=API_KEY,
        base_url=BASE_URL,
        http_client=http_client,
    )


async def chat_completion(messages: list[dict], model: str | None = None) -> str:
    """Call the text model for chat completion.

    Args:
        messages: List of message dicts with 'role' and 'content'.
        model: Model to use. Defaults to TEXT_MODEL from config.

    Returns:
        The assistant's response text.
    """
    client = get_client()
    target_model = model or TEXT_MODEL

    loop = asyncio.get_event_loop()
    response = await loop.run_in_executor(
        None,
        lambda: client.chat.completions.create(
            model=target_model,
            messages=messages,
            temperature=0.1,
        )
    )
    return response.choices[0].message.content


async def vision_completion(image_base64: str, prompt: str) -> str:
    """Call the vision model with an image and prompt.

    Args:
        image_base64: Base64-encoded image data.
        prompt: Text prompt to accompany the image.

    Returns:
        The model's response text.
    """
    client = get_client()

    messages = [
        {
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{image_base64}"
                    },
                },
                {
                    "type": "text",
                    "text": prompt,
                },
            ],
        }
    ]

    loop = asyncio.get_event_loop()
    response = await loop.run_in_executor(
        None,
        lambda: client.chat.completions.create(
            model=VISION_MODEL,
            messages=messages,
            temperature=0.1,
        )
    )
    return response.choices[0].message.content


async def get_embedding(text: str) -> list[float]:
    """Get text embedding from the embedding model.

    Args:
        text: Text to embed.

    Returns:
        List of floats representing the embedding vector.
    """
    client = get_client()

    loop = asyncio.get_event_loop()
    response = await loop.run_in_executor(
        None,
        lambda: client.embeddings.create(
            model=EMBEDDING_MODEL,
            input=text,
        )
    )
    return response.data[0].embedding
