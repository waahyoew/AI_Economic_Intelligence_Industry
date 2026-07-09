"""
embeddings.py — Layanan untuk mengubah teks menjadi vector embeddings.
Menggunakan model multilingual-e5-small yang sangat efisien dan mendukung bahasa Indonesia.
"""

from typing import List, Union
import numpy as np
from sentence_transformers import SentenceTransformer
from app.core.logger import get_logger

logger = get_logger(__name__)

class EmbeddingService:
    def __init__(self, model_name: str = "intfloat/multilingual-e5-small"):
        """
        Inisialisasi model embedding. Akan mendownload model pada run pertama.
        """
        logger.info(f"Loading embedding model: {model_name}...")
        self.model = SentenceTransformer(model_name)
        logger.info("Embedding model loaded successfully.")

    def embed_documents(self, texts: Union[str, List[str]]) -> np.ndarray:
        """
        Mengubah dokumen (artikel/berita) menjadi vektor.
        Model E5 merekomendasikan prefix 'passage: ' untuk dokumen yang akan disimpan.
        """
        if isinstance(texts, str):
            texts = [texts]
        
        # Tambahkan prefix 'passage: ' sesuai spesifikasi E5
        passages = [f"passage: {text}" for text in texts]
        
        embeddings = self.model.encode(passages, normalize_embeddings=True)
        return np.array(embeddings, dtype=np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        """
        Mengubah pertanyaan user menjadi vektor.
        Model E5 merekomendasikan prefix 'query: ' untuk pertanyaan pencarian.
        """
        # Tambahkan prefix 'query: ' sesuai spesifikasi E5
        formatted_query = f"query: {query}"
        
        # Kembalikan sebagai 2D array: (1, vector_dim)
        embedding = self.model.encode([formatted_query], normalize_embeddings=True)
        return np.array(embedding, dtype=np.float32)

    @property
    def dimension(self) -> int:
        """Mendapatkan dimensi vektor dari model."""
        return self.model.get_sentence_embedding_dimension()

# Singleton instance
_embedding_service_instance = None

def get_embedding_service() -> EmbeddingService:
    global _embedding_service_instance
    if _embedding_service_instance is None:
        _embedding_service_instance = EmbeddingService()
    return _embedding_service_instance
