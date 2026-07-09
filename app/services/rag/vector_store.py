"""
vector_store.py — Layanan untuk menyimpan dan mencari vektor menggunakan FAISS.
Mendukung sinkronisasi ID dari MySQL ke dalam Index FAISS.
"""

import os
import faiss
import numpy as np
from typing import List, Tuple
from app.core.logger import get_logger

logger = get_logger(__name__)

class FaissStore:
    def __init__(self, dimension: int = 384, index_path: str = "vector_db/faiss_index.bin"):
        """
        Inisialisasi FAISS Index.
        Dimensi default 384 adalah untuk model intfloat/multilingual-e5-small.
        Menggunakan IndexIDMap agar ID FAISS sinkron dengan ID MySQL.
        """
        self.dimension = dimension
        self.index_path = index_path
        self.index = None
        
        # Buat folder jika belum ada
        os.makedirs(os.path.dirname(self.index_path), exist_ok=True)
        
        self.load_local()

    def _create_new_index(self):
        """Membuat index FAISS baru yang mendukung custom ID (MySQL ID)."""
        logger.info(f"Creating new FAISS IndexIDMap with dimension {self.dimension}")
        # IndexFlatIP (Inner Product) lebih cocok untuk normalized embeddings (Cosine Similarity)
        # Tapi IndexFlatL2 juga bekerja dengan baik untuk normalized embeddings. Kita gunakan FlatL2.
        base_index = faiss.IndexFlatL2(self.dimension)
        self.index = faiss.IndexIDMap(base_index)

    def load_local(self):
        """Memuat index FAISS dari file jika ada."""
        if os.path.exists(self.index_path):
            try:
                self.index = faiss.read_index(self.index_path)
                logger.info(f"Loaded FAISS index from {self.index_path}. Total vectors: {self.index.ntotal}")
            except Exception as e:
                logger.error(f"Failed to load FAISS index: {e}. Creating a new one.")
                self._create_new_index()
        else:
            self._create_new_index()

    def save_local(self):
        """Menyimpan index FAISS saat ini ke disk."""
        if self.index is not None:
            faiss.write_index(self.index, self.index_path)
            logger.info(f"Saved FAISS index to {self.index_path}. Total vectors: {self.index.ntotal}")

    def add_vectors(self, ids: List[int], embeddings: np.ndarray):
        """
        Menambahkan vektor baru ke dalam index beserta custom ID-nya.
        
        Args:
            ids: List of integer (Article ID dari MySQL)
            embeddings: Numpy array of shape (N, dimension)
        """
        if len(ids) != embeddings.shape[0]:
            raise ValueError("Jumlah ID harus sama dengan jumlah vektor embedding.")
            
        if self.index is None:
            self._create_new_index()
            
        # FAISS IndexIDMap membutuhkan ID dalam bentuk numpy array bertipe int64
        np_ids = np.array(ids, dtype=np.int64)
        
        self.index.add_with_ids(embeddings, np_ids)
        logger.info(f"Added {len(ids)} vectors to FAISS index. Total vectors now: {self.index.ntotal}")

    def search(self, query_vector: np.ndarray, top_k: int = 5) -> Tuple[List[int], List[float]]:
        """
        Mencari top_k vektor yang paling mirip dengan query_vector.
        
        Args:
            query_vector: Numpy array of shape (1, dimension)
            top_k: Jumlah hasil maksimum
            
        Returns:
            Tuple containing:
                - List of matched IDs (Article ID dari MySQL)
                - List of corresponding distances (L2 distances)
        """
        if self.index is None or self.index.ntotal == 0:
            logger.warning("FAISS index is empty or not initialized. Search aborted.")
            return [], []
            
        # Lakukan pencarian
        distances, indices = self.index.search(query_vector, top_k)
        
        # Ambil baris pertama (karena query_vector hanya ada 1)
        matched_ids = indices[0].tolist()
        matched_distances = distances[0].tolist()
        
        # Filter -1 (FAISS mengembalikan -1 jika tidak menemukan cukup hasil)
        valid_results = [(int(m_id), dist) for m_id, dist in zip(matched_ids, matched_distances) if m_id != -1]
        
        if not valid_results:
            return [], []
            
        filtered_ids = [res[0] for res in valid_results]
        filtered_distances = [res[1] for res in valid_results]
        
        return filtered_ids, filtered_distances

# Singleton instance
_faiss_store_instance = None

def get_faiss_store() -> FaissStore:
    global _faiss_store_instance
    if _faiss_store_instance is None:
        from app.services.rag.embeddings import get_embedding_service
        dimension = get_embedding_service().dimension
        _faiss_store_instance = FaissStore(dimension=dimension)
    return _faiss_store_instance
