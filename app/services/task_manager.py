"""
task_manager.py — Global singleton untuk melacak status background tasks.
"""

import asyncio
from typing import Optional, Dict
from app.core.logger import get_logger

logger = get_logger(__name__)

class TaskManager:
    def __init__(self):
        self.current_task: Optional[asyncio.Task] = None
        self.task_name: Optional[str] = None
        self.status: str = "idle" # idle, running, completed, failed, cancelled
        self.message: str = ""

    def start_task(self, coro, name: str):
        """Memulai task baru jika tidak ada yang sedang berjalan."""
        if self.current_task and not self.current_task.done():
            raise Exception("Ada proses lain yang sedang berjalan")
        
        self.task_name = name
        self.status = "running"
        self.message = f"Proses {name} sedang berjalan"
        logger.info(f"Task started: {name}")
        
        async def wrapped_coro():
            try:
                await coro
                self.status = "completed"
                self.message = f"Proses {name} berhasil diselesaikan"
                logger.info(f"Task completed: {name}")
            except asyncio.CancelledError:
                self.status = "cancelled"
                self.message = f"Proses {name} dibatalkan oleh pengguna"
                logger.warning(f"Task cancelled: {name}")
                raise # Ensure the cancellation propagates inside asyncio
            except Exception as e:
                self.status = "failed"
                self.message = f"Proses {name} gagal: {str(e)}"
                logger.error(f"Task failed: {name} - {e}")
                
        self.current_task = asyncio.create_task(wrapped_coro())

    def cancel_task(self) -> bool:
        """Membatalkan task yang sedang berjalan."""
        if self.current_task and not self.current_task.done():
            logger.info(f"Cancelling task: {self.task_name}")
            self.current_task.cancel()
            self.status = "cancelling"
            self.message = f"Membatalkan proses {self.task_name}..."
            return True
        return False

    def get_status(self) -> Dict:
        """Mendapatkan status saat ini."""
        is_running = self.current_task is not None and not self.current_task.done()
        
        # Jika task selesai tanpa diketahui wrapped_coro (misal di-kill), pastikan sinkronisasi
        if not is_running and self.status in ["running", "cancelling"]:
            if self.current_task and self.current_task.cancelled():
                self.status = "cancelled"
                self.message = f"Proses {self.task_name} dibatalkan"
            else:
                # Should be updated by wrapped_coro, this is just a fallback
                self.status = "completed"
                
        return {
            "is_running": is_running,
            "task_name": self.task_name,
            "status": self.status,
            "message": self.message
        }

    def reset_status(self):
        """Mereset status ke idle (dipanggil setelah UI menerima status sukses/gagal)."""
        if self.current_task and not self.current_task.done():
            return # Tidak bisa reset jika masih jalan
        
        self.current_task = None
        self.task_name = None
        self.status = "idle"
        self.message = ""

# Global instance
task_manager = TaskManager()
