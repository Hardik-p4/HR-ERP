import uuid
import logging
import hashlib
from typing import List, Dict, Any, Optional
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams
from app.config.settings import settings

logger = logging.getLogger(__name__)


def get_dummy_vector(text: str, reason: str = "Unconfigured OPENAI_API_KEY") -> List[float]:
    """Generates a deterministic 384-dimensional fallback vector from input text
    for testing without external network LLM embedding dependencies.
    Logs a warning and increments the telemetry counter whenever triggered.
    """
    logger.warning(
        f"[EMBEDDING FALLBACK WARNING] SHA-256 dummy vector generator triggered for text '{text[:40]}...' Reason: {reason}. "
        "Real semantic memory embeddings require OPENAI_API_KEY."
    )
    try:
        from app.telemetry.configure import increment_embedding_fallback_counter
        increment_embedding_fallback_counter()
    except Exception:
        pass

    res = []
    for i in range(384):
        h = hashlib.sha256(f"{text}:{i}".encode()).hexdigest()
        val = int(h[:8], 16) / 4294967295.0
        res.append(val)
    return res


def get_embedding(text: str) -> List[float]:
    """Generates a 384-dimensional vector embedding for input text.
    Uses OpenAI's text-embedding-3-small model with dimensions=384 when OPENAI_API_KEY or LITELLM_API_KEY
    is configured, otherwise falls back to deterministic dummy vectors with warning logs.
    """
    api_key = settings.LITELLM_API_KEY or settings.OPENAI_API_KEY
    base_url = settings.LITELLM_BASE_URL or settings.OPENAI_API_BASE
    if api_key:
        try:
            from openai import OpenAI
            client_kwargs = {"api_key": api_key}
            if base_url:
                client_kwargs["base_url"] = base_url
            client = OpenAI(**client_kwargs)
            resp = client.embeddings.create(
                input=text,
                model="text-embedding-3-small",
                dimensions=384
            )
            return resp.data[0].embedding
        except Exception as e:
            return get_dummy_vector(text, reason=f"Embedding API error ({e})")
    return get_dummy_vector(text, reason="Unconfigured OPENAI_API_KEY / LITELLM_API_KEY")


class QdrantMemory:
    def __init__(self):
        self.collection_name = "conversation_memory"
        self.client: Optional[QdrantClient] = None
        self._initialize_client()

    def _initialize_client(self):
        try:
            logger.info(f"Connecting to Qdrant at {settings.QDRANT_URL}...")
            self.client = QdrantClient(url=settings.QDRANT_URL, timeout=3)
            self._ensure_collection()
        except Exception as e:
            logger.warning(f"Failed to connect to remote Qdrant database: {e}. Falling back to in-memory store.")
            self.client = QdrantClient(location=":memory:")
            self._ensure_collection()

    def _ensure_collection(self):
        if not self.client:
            return
        try:
            collections = self.client.get_collections().collections
            exists = any(c.name == self.collection_name for c in collections)
            if not exists:
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(size=384, distance=Distance.COSINE)
                )
                logger.info(f"Created Qdrant collection: {self.collection_name}")
        except Exception as e:
            logger.error(f"Error ensuring Qdrant collection: {e}")

    def add_memory(self, session_id: str, text: str, vector: Optional[List[float]], organization_id: str, employee_id: Optional[str] = None):
        """Saves a conversation record to the semantic memory vector store, scoped by organization_id and employee_id."""
        if not self.client:
            return
        if vector is None:
            vector = get_embedding(text)
        try:
            from qdrant_client.models import PointStruct
            payload = {
                "session_id": session_id,
                "text": text,
                "organization_id": organization_id
            }
            if employee_id:
                payload["employee_id"] = employee_id

            self.client.upsert(
                collection_name=self.collection_name,
                points=[
                    PointStruct(
                        id=str(uuid.uuid4()),
                        vector=vector,
                        payload=payload
                    )
                ]
            )
        except Exception as e:
            logger.error(f"Failed to save semantic memory: {e}")

    def search_memory(
        self,
        query_vector: Optional[List[float]],
        organization_id: str,
        employee_id: Optional[str] = None,
        text: Optional[str] = None,
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """Queries semantic memory filtered by organization_id AND employee_id to enforce tenant and user isolation."""
        if not self.client:
            return []
        if query_vector is None and text:
            query_vector = get_embedding(text)
        if query_vector is None:
            return []

        try:
            from qdrant_client.models import Filter, FieldCondition, MatchValue

            must_conditions = [
                FieldCondition(
                    key="organization_id",
                    match=MatchValue(value=organization_id)
                )
            ]
            if employee_id:
                must_conditions.append(
                    FieldCondition(
                        key="employee_id",
                        match=MatchValue(value=employee_id)
                    )
                )

            tenant_filter = Filter(must=must_conditions)

            response = self.client.query_points(
                collection_name=self.collection_name,
                query=query_vector,
                query_filter=tenant_filter,
                limit=limit
            )
            return [
                {
                    "score": r.score,
                    "text": r.payload.get("text") if r.payload else None,
                    "session_id": r.payload.get("session_id") if r.payload else None,
                    "employee_id": r.payload.get("employee_id") if r.payload else None
                }
                for r in response.points
            ]
        except Exception as e:
            logger.error(f"Failed to query semantic memory: {e}")
            return []


qdrant_memory = QdrantMemory()
