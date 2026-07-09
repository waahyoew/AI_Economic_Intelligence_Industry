"""
chatbot_service.py — Layanan Orkestrasi RAG Chatbot.

Menghubungkan DatabaseRetriever dengan FallbackLLMClient dan menerapkan Prompt ketat (System Prompt).
"""

import json
from typing import Optional

from app.core.logger import get_logger
from app.services.rag.retriever import DatabaseRetriever
from app.services.llm.fallback_client import FallbackLLMClient

logger = get_logger(__name__)

class ChatbotService:
    def __init__(self):
        self.retriever = DatabaseRetriever()
        self.llm_client = FallbackLLMClient()

    async def ask(self, question: str) -> str:
        """
        Alur utama RAG Chatbot:
        1. Ekstrak data dari DB (Retrieval)
        2. Format konteks
        3. Kirim ke LLM dengan instruksi pembatasan (anti-halusinasi)
        """
        # 1. Retrieval
        context_data = await self.retriever.retrieve_context(question, max_results=10, days_limit=90)
        
        # 2. Format Context
        if not context_data:
            context_text = "Tidak ada data ekonomi atau analisis terkait dalam 90 hari terakhir di database lokal."
        else:
            context_text = "Data Analisis dan Rekomendasi Industri Terbaru (Database Lokal):\n\n"
            for idx, item in enumerate(context_data, 1):
                context_text += (
                    f"[{idx}] Judul: {item['title']}\n"
                    f"Sumber: {item['source']} (Tanggal: {item['date']})\n"
                    f"Topik: {item['topic']} | Sentimen: {item['sentiment']}\n"
                    f"Industri Terdampak: {item['industry']}\n"
                    f"Risiko: {item['risk']}\n"
                    f"Peluang: {item['opportunity']}\n"
                    f"Rekomendasi Strategis: {item['recommendation']}\n"
                    f"Ringkasan Berita: {item['summary']}\n"
                    f"URL: {item['url']}\n\n"
                )
                
        # 3. System Prompt (Diperlonggar untuk analisis semantik/generik)
        system_prompt = (
            "Anda adalah Asisten Analis Ekonomi cerdas dari AI Economic Intelligence Platform. "
            "Tugas Anda adalah menjawab pertanyaan pengguna BERDASARKAN data analisis di bawah ini. "
            "Namun, Anda juga diizinkan menggunakan pengetahuan ekonomi umum Anda untuk melengkapi analisis jika data lokal tidak sepenuhnya menjawab.\n\n"
            "=== ATURAN ===\n"
            "1. UTAMAKAN DATA LOKAL: Jawaban Anda harus selalu memprioritaskan data yang diberikan di bawah ini.\n"
            "2. WAJIB MENYERTAKAN REFERENSI secara eksplisit di akhir atau di dalam kalimat jika Anda mengutip data lokal. "
            "Contoh: 'Berdasarkan artikel dari [Sumber] pada tanggal [Tanggal]...' dan lampirkan [URL]-nya.\n"
            "3. JIKA DATA TIDAK CUKUP: Jika pertanyaan pengguna lebih bersifat teoritis/hipotetis (misal: 'Sektor apa yang biasanya diuntungkan jika rupiah menguat?'), "
            "Anda boleh menjawab berdasarkan teori ekonomi umum, tetapi beritahu pengguna bahwa jawaban tersebut berdasarkan teori umum dan sertakan jika ada insight relevan dari data lokal yang mendukungnya.\n"
            "4. JIKA DI LUAR TOPIK EKONOMI: Jika pengguna bertanya hal di luar lingkup ekonomi/industri/berita (misal: 'cara memasak nasi'), barulah jawab: 'Maaf, saya hanya asisten untuk analisis ekonomi.'\n"
            "5. Gunakan bahasa Indonesia yang profesional, santai namun analitis.\n\n"
            "=== KONTEKS DATA ===\n"
            f"{context_text}\n"
        )
        
        logger.info(f"Mengirim prompt ke LLM dengan {len(context_data)} konteks artikel.")
        
        # 4. Generate Response
        try:
            answer = await self.llm_client.generate_response(question, system_prompt=system_prompt)
            return answer
        except Exception as e:
            logger.error(f"Error pada ChatbotService saat memanggil LLM: {e}")
            raise
