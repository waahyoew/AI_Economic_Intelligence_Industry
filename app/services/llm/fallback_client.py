import httpx
import google.generativeai as genai
from typing import Optional
from app.core.config import settings
from app.core.logger import get_logger

logger = get_logger(__name__)

class FallbackLLMClient:
    """Client LLM dengan mekanisme Failover berantai."""
    
    def __init__(self):
        # Inisialisasi Google Gemini SDK jika API Key tersedia
        if settings.GEMINI_API_KEY:
            genai.configure(api_key=settings.GEMINI_API_KEY)

    async def generate_response(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """
        Mencoba menghasilkan teks menggunakan rantai model fallback yang dikonfigurasi.
        """
        last_error = None
        
        for config in settings.LLM_CHAIN_MODELS:
            provider = config["provider"]
            model_name = config["model"]
            
            logger.info(f"Mencoba generating response menggunakan provider: {provider} ({model_name})")
            
            try:
                if provider == "gemini":
                    response = await self._call_gemini(model_name, prompt, system_prompt)
                elif provider == "openrouter":
                    response = await self._call_openrouter(model_name, prompt, system_prompt)
                else:
                    raise ValueError(f"Provider {provider} tidak dikenali.")
                
                # Jika sukses, log dan langsung return jawabannya
                logger.info(f"Sukses mendapatkan respons dari {provider} ({model_name})")
                return response
                
            except Exception as e:
                logger.warning(f"Gagal memanggil {provider} ({model_name}). Error: {str(e)}. Beralih ke fallback berikutnya...")
                last_error = e
                continue
                
        # Jika semua provider gagal
        logger.error("Semua penyedia LLM gagal memberikan respon.")
        raise RuntimeError(f"Gagal mendapatkan respon LLM dari semua provider. Error terakhir: {last_error}")

    async def _call_gemini(self, model_name: str, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Panggilan langsung ke Google Gemini API."""
        if not settings.GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY belum dikonfigurasi.")
            
        import anyio
        
        model_kwargs = {}
        if system_prompt:
            model_kwargs["system_instruction"] = system_prompt
            
        model = genai.GenerativeModel(model_name, **model_kwargs)
        
        # Panggil API sinkron di dalam worker thread agar tidak memblokir FastAPI
        response = await anyio.to_thread.run_sync(model.generate_content, prompt)
        if not response.text:
            raise ValueError("Respons Gemini kosong.")
        return response.text

    async def _call_openrouter(self, model_name: str, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Panggilan ke API OpenRouter via HTTPX."""
        if not settings.OPENROUTER_API_KEY:
            raise ValueError("OPENROUTER_API_KEY belum dikonfigurasi.")
            
        headers = {
            "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://economic-intelligence-platform.com",
        }
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        payload = {
            "model": model_name,
            "messages": messages,
            "temperature": 0.3
        }
        
        async with httpx.AsyncClient(timeout=settings.LLM_REQUEST_TIMEOUT) as client:
            response = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json=payload
            )
            
            if response.status_code != 200:
                raise httpx.HTTPStatusError(
                    f"OpenRouter returned status {response.status_code}: {response.text}",
                    request=response.request,
                    response=response
                )
                
            data = response.json()
            choices = data.get("choices", [])
            if not choices:
                raise ValueError("OpenRouter returned empty choices.")
                
            return choices[0]["message"]["content"]
