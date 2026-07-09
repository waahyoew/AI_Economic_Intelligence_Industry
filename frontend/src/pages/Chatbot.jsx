import React, { useState, useEffect, useRef, useCallback } from 'react';
import { chatbotApi } from '../api/chatbotApi';
import { Send, Bot, User, Trash2, Loader2 } from 'lucide-react';

/** localStorage key untuk persistensi riwayat chat */
const STORAGE_KEY = 'economic_chat_history';

/** Pesan sambutan awal dari asisten */
const WELCOME_MESSAGE = {
  role: 'assistant',
  content: 'Halo! Saya adalah AI Economic Intelligence assistant. Apa yang ingin Anda ketahui tentang dampak ekonomi terhadap industri di Indonesia?',
};

/**
 * Muat riwayat chat dari localStorage.
 * Jika tidak ada atau parsing gagal, kembalikan pesan sambutan awal.
 *
 * @returns {Array<{role: string, content: string}>}
 */
function loadHistory() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [WELCOME_MESSAGE];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed) || parsed.length === 0) return [WELCOME_MESSAGE];
    return parsed;
  } catch {
    return [WELCOME_MESSAGE];
  }
}

/**
 * Simpan riwayat chat ke localStorage.
 * Batasi simpan maksimal 100 pesan terakhir agar tidak membloat storage.
 *
 * @param {Array<{role: string, content: string}>} history
 */
function saveHistory(history) {
  try {
    const trimmed = history.slice(-100);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(trimmed));
  } catch {
    // localStorage penuh atau tidak tersedia — abaikan dengan silent
  }
}

/**
 * Tampilkan teks multiline dengan merender setiap baris sebagai elemen terpisah.
 * Ini memastikan output LLM yang menggunakan \n untuk paragraf tampil dengan benar.
 *
 * @param {string} text
 * @returns {JSX.Element}
 */
function FormattedText({ text }) {
  const lines = text.split('\n');
  return (
    <>
      {lines.map((line, i) => (
        <React.Fragment key={i}>
          {line}
          {i < lines.length - 1 && <br />}
        </React.Fragment>
      ))}
    </>
  );
}

/**
 * Halaman Chatbot — AI Economic Intelligence Assistant.
 *
 * Fitur:
 * - Riwayat chat persisten via localStorage (tidak hilang saat ganti tab).
 * - Auto-scroll ke pesan terbaru setiap ada pesan baru.
 * - Input dan tombol kirim dinonaktifkan penuh saat AI sedang menjawab.
 * - Tombol hapus riwayat untuk reset percakapan.
 */
const Chatbot = () => {
  const [messages, setMessages] = useState(loadHistory);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const bottomRef = useRef(null);
  const inputRef = useRef(null);

  // Simpan riwayat ke localStorage setiap kali messages berubah
  useEffect(() => {
    saveHistory(messages);
  }, [messages]);

  // Auto-scroll ke bawah setiap kali ada pesan baru atau loading berubah
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  // Fokuskan input setelah AI selesai menjawab
  useEffect(() => {
    if (!isLoading) {
      inputRef.current?.focus();
    }
  }, [isLoading]);

  const handleSend = useCallback(async (e) => {
    e.preventDefault();
    const trimmedInput = input.trim();
    if (!trimmedInput || isLoading) return;

    const userMessage = { role: 'user', content: trimmedInput };
    setInput('');
    setMessages(prev => [...prev, userMessage]);
    setIsLoading(true);

    try {
      const res = await chatbotApi.askQuestion({ question: trimmedInput });

      // Backend returns: { status, data: { answer } }
      const answer = res?.data?.data?.answer ?? res?.data?.answer;
      if (!answer) throw new Error('Respons dari server kosong atau tidak valid.');

      setMessages(prev => [...prev, { role: 'assistant', content: answer }]);
    } catch (error) {
      const errorMsg =
        error?.response?.data?.detail ||
        error?.message ||
        'Maaf, terjadi kesalahan saat memproses pertanyaan Anda.';
      setMessages(prev => [...prev, { role: 'assistant', content: `⚠️ ${errorMsg}` }]);
    } finally {
      setIsLoading(false);
    }
  }, [input, isLoading]);

  const handleClearHistory = useCallback(() => {
    setMessages([WELCOME_MESSAGE]);
    localStorage.removeItem(STORAGE_KEY);
    inputRef.current?.focus();
  }, []);

  const handleKeyDown = useCallback((e) => {
    // Enter kirim, Shift+Enter baris baru
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend(e);
    }
  }, [handleSend]);

  return (
    <div className="h-[calc(100vh-8rem)] flex flex-col bg-card rounded-xl shadow-md border border-border overflow-hidden">
      
      {/* Header */}
      <div className="p-4 border-b border-border bg-gray-900/50 flex items-center gap-3">
        <div className="w-10 h-10 bg-primary/20 text-primary rounded-full flex items-center justify-center shadow-[0_0_10px_rgba(59,130,246,0.2)]">
          <Bot size={24} />
        </div>
        <div className="flex-1">
          <h2 className="font-bold text-white tracking-tight">Economic Analyst Assistant</h2>
          <p className="text-xs text-gray-400 font-mono">
            Powered by RAG &amp; Gemini AI
            {isLoading && (
              <span className="ml-2 text-primary animate-pulse">● sedang menjawab...</span>
            )}
          </p>
        </div>
        <button
          onClick={handleClearHistory}
          disabled={isLoading}
          title="Hapus riwayat percakapan"
          className="p-2 rounded-lg text-gray-500 hover:text-red-400 hover:bg-red-400/10 transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
        >
          <Trash2 size={16} />
        </button>
      </div>

      {/* Message List */}
      <div className="flex-1 overflow-y-auto p-4 space-y-6 scroll-smooth">
        {messages.map((msg, i) => (
          <div
            key={i}
            className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            {msg.role === 'assistant' && (
              <div className="w-8 h-8 rounded-full bg-primary/20 flex items-center justify-center text-primary flex-shrink-0 mt-1">
                <Bot size={16} />
              </div>
            )}
            <div
              className={`max-w-[75%] rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-sm border ${
                msg.role === 'user'
                  ? 'bg-primary text-white rounded-tr-none border-primary/60'
                  : 'bg-gray-800 text-gray-200 rounded-tl-none border-gray-700'
              }`}
            >
              <FormattedText text={msg.content} />
            </div>
            {msg.role === 'user' && (
              <div className="w-8 h-8 rounded-full bg-gray-700 flex items-center justify-center text-gray-300 flex-shrink-0 mt-1">
                <User size={16} />
              </div>
            )}
          </div>
        ))}

        {/* Loading bubble — AI sedang mengetik */}
        {isLoading && (
          <div className="flex gap-3 justify-start">
            <div className="w-8 h-8 rounded-full bg-primary/20 flex items-center justify-center text-primary flex-shrink-0">
              <Bot size={16} />
            </div>
            <div className="bg-gray-800 border border-gray-700 rounded-2xl rounded-tl-none px-4 py-3 text-sm flex items-center gap-1.5">
              <div className="w-2 h-2 bg-blue-400 rounded-full animate-bounce" />
              <div className="w-2 h-2 bg-blue-400 rounded-full animate-bounce" style={{ animationDelay: '0.18s' }} />
              <div className="w-2 h-2 bg-blue-400 rounded-full animate-bounce" style={{ animationDelay: '0.36s' }} />
              <span className="ml-2 text-gray-500 text-xs">Sedang menganalisis...</span>
            </div>
          </div>
        )}

        {/* Anchor untuk auto-scroll */}
        <div ref={bottomRef} />
      </div>

      {/* Input Area */}
      <div className="p-4 border-t border-border bg-gray-900/50">
        {isLoading && (
          <p className="text-xs text-center text-gray-500 mb-2 animate-pulse">
            Harap tunggu — AI sedang membuat jawaban...
          </p>
        )}
        <form onSubmit={handleSend} className="flex gap-2 items-center">
          <input
            ref={inputRef}
            type="text"
            className={`flex-1 bg-gray-800 border text-white rounded-full px-5 py-2.5 outline-none placeholder-gray-500 transition-all duration-200 ${
              isLoading
                ? 'border-gray-700 opacity-50 cursor-not-allowed'
                : 'border-gray-700 focus:ring-2 focus:ring-primary focus:border-primary'
            }`}
            placeholder={isLoading ? 'Menunggu respons AI...' : 'Tanyakan dampak kebijakan moneter terhadap industri...'}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={isLoading}
            autoComplete="off"
          />
          <button
            type="submit"
            disabled={isLoading || !input.trim()}
            aria-label="Kirim pesan"
            className="w-11 h-11 rounded-full bg-primary text-white flex items-center justify-center hover:bg-blue-600 disabled:opacity-40 disabled:cursor-not-allowed transition-all duration-200 shadow-lg flex-shrink-0"
          >
            {isLoading
              ? <Loader2 size={18} className="animate-spin" />
              : <Send size={18} className="ml-0.5" />
            }
          </button>
        </form>
      </div>
    </div>
  );
};

export default Chatbot;
