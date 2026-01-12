import logging
from typing import Optional

import openai

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class EmbeddingService:
    """Service for generating text embeddings using OpenAI."""

    def __init__(self, model: str = "text-embedding-3-small"):
        self.model = model
        self.client = openai.AsyncOpenAI(api_key=settings.openai_api_key)

    async def generate_embedding(self, text: str) -> Optional[list[float]]:
        """
        Generate embedding for a single text.

        Returns 1536-dimensional vector for text-embedding-3-small.
        """
        if not text or not text.strip():
            return None

        try:
            response = await self.client.embeddings.create(
                model=self.model,
                input=text.strip()[:8000],  # Limit input length
            )
            return response.data[0].embedding

        except openai.APIError as e:
            logger.error(f"OpenAI API error: {e}")
            return None
        except Exception as e:
            logger.error(f"Error generating embedding: {e}")
            return None

    async def generate_embeddings_batch(
        self, texts: list[str], batch_size: int = 100
    ) -> list[Optional[list[float]]]:
        """
        Generate embeddings for multiple texts.

        Processes in batches to respect rate limits.
        """
        results = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            # Filter empty texts
            valid_texts = [t.strip()[:8000] for t in batch if t and t.strip()]

            if not valid_texts:
                results.extend([None] * len(batch))
                continue

            try:
                response = await self.client.embeddings.create(
                    model=self.model,
                    input=valid_texts,
                )

                # Map embeddings back to original positions
                embedding_idx = 0
                for text in batch:
                    if text and text.strip():
                        results.append(response.data[embedding_idx].embedding)
                        embedding_idx += 1
                    else:
                        results.append(None)

            except Exception as e:
                logger.error(f"Error generating batch embeddings: {e}")
                results.extend([None] * len(batch))

        return results

    async def find_similar(
        self,
        query_embedding: list[float],
        db_session,
        table_name: str = "articles",
        limit: int = 10,
        threshold: float = 0.7,
    ) -> list[dict]:
        """
        Find similar items using vector similarity search.

        Uses cosine similarity via pgvector.
        """
        # This would be implemented with actual database query
        # Example query:
        # SELECT *, 1 - (embedding <=> $1) as similarity
        # FROM {table_name}
        # WHERE embedding IS NOT NULL
        # ORDER BY embedding <=> $1
        # LIMIT $2
        pass
