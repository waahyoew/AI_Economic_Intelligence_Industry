import React, { useEffect, useState, useRef } from 'react';
import { articleApi } from '../api/articleApi';
import { analysisApi } from '../api/analysisApi';
import { adminApi } from '../api/adminApi';
import { Activity, TrendingUp, AlertTriangle, Users, RefreshCw, Play, Trash2, RotateCcw, Info, X } from 'lucide-react';
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip as RechartsTooltip, Legend } from 'recharts';
import toast from 'react-hot-toast';

const Dashboard = () => {
  const [stats, setStats] = useState({ totalArticles: 0, sentiment: [], topics: [] });
  const [recentNews, setRecentNews] = useState([]);
  const [loading, setLoading] = useState(true);

  // Admin states
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [frequency, setFrequency] = useState('6_hours');
  const [isProcessing, setIsProcessing] = useState(false);
  const [runningTask, setRunningTask] = useState(null);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [showInfoModal, setShowInfoModal] = useState(false);
  
  const toastIdRef = useRef(null);
  const pollingIntervalRef = useRef(null);

  const fetchData = async () => {
    try {
      setLoading(true);
      const [newsRes, sentimentRes, topicRes] = await Promise.all([
        articleApi.getRecentArticles({ limit: 5 }),
        analysisApi.getStats(),
        analysisApi.getTopicDistribution()
      ]);

      setRecentNews(newsRes.data.data || []);
      setStats({
        totalArticles: newsRes.data.total || 0,
        sentiment: sentimentRes.data.data || [],
        topics: topicRes.data.data || []
      });
    } catch (error) {
      console.error("Failed to fetch dashboard data", error);
    } finally {
      setLoading(false);
    }
  };

  const stopPolling = () => {
    if (pollingIntervalRef.current) {
      clearInterval(pollingIntervalRef.current);
      pollingIntervalRef.current = null;
    }
  };

  const startPolling = () => {
    stopPolling();
    pollingIntervalRef.current = setInterval(async () => {
      try {
        const res = await adminApi.getStatus();
        const data = res.data;
        
        if (!data.is_running && data.status !== 'idle') {
          stopPolling();
          setRunningTask(null);
          setIsProcessing(false);
          
          if (toastIdRef.current) {
            toast.dismiss(toastIdRef.current);
            toastIdRef.current = null;
          }

          if (data.status === 'completed') {
            toast.success(data.message || 'Proses berhasil diselesaikan.');
          } else if (data.status === 'cancelled') {
            toast.error(data.message || 'Proses dibatalkan.');
          } else if (data.status === 'failed') {
            toast.error(data.message || 'Proses gagal.');
          }
          
          await adminApi.resetStatus();
          fetchData();
        } else if (data.is_running) {
          setIsProcessing(true);
          setRunningTask(data.task_name);
          if (!toastIdRef.current) {
            const loadingMsg = data.task_name === "Scraping Berita" 
               ? "Memuat berita dari internet, mohon menunggu..." 
               : "Menganalisis artikel dengan AI, mohon menunggu...";
            toastIdRef.current = toast.loading(loadingMsg);
          }
        }
      } catch (err) {
        console.error("Failed to poll status", err);
      }
    }, 3000);
  };

  useEffect(() => {
    fetchData();
    
    const checkInitialStatus = async () => {
      try {
        const res = await adminApi.getStatus();
        if (res.data.is_running) {
          setIsProcessing(true);
          setRunningTask(res.data.task_name);
          const loadingMsg = res.data.task_name === "Scraping Berita" 
               ? "Memuat berita dari internet, mohon menunggu..." 
               : "Menganalisis artikel dengan AI, mohon menunggu...";
          toastIdRef.current = toast.loading(loadingMsg);
          startPolling();
        } else if (res.data.status !== 'idle') {
          startPolling();
        }
      } catch (e) {
        console.error("Initial status check failed", e);
      }
    };
    
    checkInitialStatus();
    
    return () => stopPolling();
  }, []);

  const handleUpdateNews = async () => {
    setIsProcessing(true);
    setRunningTask("Scraping Berita");
    toastIdRef.current = toast.loading("Memuat berita dari internet, mohon menunggu...");
    try {
      await adminApi.triggerPipeline();
      startPolling();
    } catch (error) {
      console.error(error);
      toast.error("Gagal menjalankan pipeline.");
      if (toastIdRef.current) toast.dismiss(toastIdRef.current);
      toastIdRef.current = null;
      setIsProcessing(false);
      setRunningTask(null);
    }
  };

  const handleRunAnalysis = async () => {
    setIsProcessing(true);
    setRunningTask("Analisis NLP");
    toastIdRef.current = toast.loading("Menganalisis artikel dengan AI, mohon menunggu...");
    try {
      await adminApi.runAnalysis();
      startPolling();
    } catch (error) {
      console.error(error);
      toast.error("Gagal menjalankan analisis.");
      if (toastIdRef.current) toast.dismiss(toastIdRef.current);
      toastIdRef.current = null;
      setIsProcessing(false);
      setRunningTask(null);
    }
  };

  const handleCancelTask = async () => {
    if (!window.confirm("Yakin ingin membatalkan proses yang sedang berjalan?")) return;
    try {
      await adminApi.cancelTask();
      toast.success("Sinyal pembatalan dikirim...");
    } catch (error) {
      console.error(error);
      toast.error("Gagal membatalkan proses.");
    }
  };

  const handleResetAnalysis = async () => {
    if (!window.confirm("Yakin ingin mereset data analisis? (Artikel akan tetap tersimpan)")) return;
    setIsProcessing(true);
    const id = toast.loading("Mereset data analisis, mohon menunggu...");
    try {
      await adminApi.resetAnalysis();
      toast.dismiss(id);
      toast.success("Data analisis berhasil direset!");
      fetchData();
    } catch (error) {
      console.error(error);
      toast.dismiss(id);
      toast.error("Gagal mereset analisis.");
    } finally {
      setIsProcessing(false);
    }
  };

  const handlePurgeDatabase = async () => {
    setIsProcessing(true);
    const id = toast.loading("Menghapus seluruh database, mohon menunggu...");
    try {
      await adminApi.purgeDatabase();
      toast.dismiss(id);
      toast.success("Seluruh data berhasil dihapus!");
      setShowDeleteModal(false);
      fetchData();
    } catch (error) {
      console.error(error);
      toast.dismiss(id);
      toast.error("Gagal menghapus database.");
    } finally {
      setIsProcessing(false);
    }
  };

  const handleFrequencyChange = async (e) => {
    const newFreq = e.target.value;
    setFrequency(newFreq);
    if (autoRefresh) {
      try {
        await adminApi.updateSchedule(newFreq);
        toast.success(`Jadwal auto-refresh diubah ke: ${newFreq.replace('_', ' ')}`);
      } catch (error) {
        console.error(error);
      }
    }
  };

  const toggleAutoRefresh = async () => {
    const nextState = !autoRefresh;
    setAutoRefresh(nextState);
    if (nextState) {
      try {
        await adminApi.updateSchedule(frequency);
        toast.success("Auto Refresh ON");
      } catch (error) {
        console.error(error);
      }
    } else {
      toast.success("Auto Refresh OFF (Note: Backend schedule may still run unless paused explicitly)");
    }
  };

  // Enterprise Data-Driven Colors mapped by Sentiment Label
  const SENTIMENT_COLORS = {
    positive: '#22C55E', // Hijau
    negative: '#EF4444', // Merah
    neutral: '#F59E0B',  // Jingga / Orange
  };

  const renderLegendText = (value, entry) => {
    const total = stats.sentiment.reduce((sum, item) => sum + item.count, 0);
    const count = entry?.payload?.count || 0;
    const percentage = total > 0 ? ((count / total) * 100).toFixed(1) : 0;
    return (
      <span className="text-gray-300 font-medium capitalize ml-1">
        {value}: {count} ({percentage}%)
      </span>
    );
  };

  if (loading) {
    return <div className="flex h-64 items-center justify-center text-gray-500">Loading dashboard...</div>;
  }

  return (
    <div className="space-y-6 relative">
      <div className="flex flex-col md:flex-row justify-between items-start md:items-end gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-2xl font-bold text-white tracking-tight">Dashboard Overview</h2>
            <button
              onClick={() => setShowInfoModal(true)}
              className="p-1 text-gray-400 hover:text-white transition-colors focus:outline-none"
              title="Panduan Fitur & Alur Kerja"
            >
              <Info size={16} />
            </button>
          </div>
          <p className="text-gray-400 mt-1">Real-time economic intelligence insights</p>
        </div>

        {/* Admin Action Buttons */}
        <div className="flex flex-wrap gap-2">
          {runningTask && (
            <button onClick={handleCancelTask} className="btn-secondary text-yellow-500 border-yellow-500/50 hover:bg-yellow-500/10">
              <X size={16} /> Batalkan Proses
            </button>
          )}
          <button onClick={handleRunAnalysis} disabled={isProcessing} className="btn-primary">
            <Play size={16} /> Run Analysis
          </button>
          <button onClick={handleResetAnalysis} disabled={isProcessing} className="btn-secondary">
            <RotateCcw size={16} /> Reset Analysis
          </button>
          <button onClick={() => setShowDeleteModal(true)} disabled={isProcessing} className="btn-danger">
            <Trash2 size={16} /> Delete Data
          </button>
        </div>
      </div>

      {/* Delete Confirmation Modal */}
      {showDeleteModal && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center z-50">
          <div className="bg-card border border-border rounded-xl p-6 max-w-md w-full shadow-2xl">
            <h3 className="text-xl font-bold text-white mb-2 flex items-center gap-2">
              <AlertTriangle className="text-negative" size={24} /> Delete All News Data?
            </h3>
            <p className="text-gray-400 mb-6 text-sm">Tindakan ini akan menghapus permanen seluruh artikel dan data analisis dari database. Aksi ini tidak dapat dibatalkan. Lanjutkan?</p>
            <div className="flex justify-end gap-3">
              <button onClick={() => setShowDeleteModal(false)} className="btn-secondary">No, Cancel</button>
              <button onClick={handlePurgeDatabase} className="btn-danger">Yes, Delete All</button>
            </div>
          </div>
        </div>
      )}

      {/* Info / Panduan Fitur Modal */}
      {showInfoModal && (
        <div className="fixed inset-0 bg-black/75 backdrop-blur-sm flex items-center justify-center z-50 p-4">
          <div className="bg-card border border-border rounded-xl max-w-2xl w-full shadow-2xl overflow-hidden flex flex-col max-h-[90vh]">
            {/* Header */}
            <div className="p-4 border-b border-border flex justify-between items-center bg-gray-900/50">
              <h3 className="text-lg font-bold text-white flex items-center gap-2">
                <Info className="text-primary" size={20} /> Panduan Alur Kerja Fitur Dasbor
              </h3>
              <button
                onClick={() => setShowInfoModal(false)}
                className="text-gray-400 hover:text-white transition-colors"
              >
                <X size={20} />
              </button>
            </div>

            {/* Scrollable Content */}
            <div className="p-6 overflow-y-auto space-y-6 text-sm text-gray-300">
              <p className="text-gray-400 leading-relaxed">
                Selamat datang di Panel Kontrol <strong>AI Economic Intelligence</strong>. Berikut adalah panduan ringkas mengenai fungsi dan alur kerja tombol-tombol manajemen data di dasbor ini:
              </p>

              <div className="space-y-4">
                {/* 1. Update News */}
                <div className="flex gap-4 p-4 rounded-lg bg-gray-900/30 border-l-4 border-blue-500">
                  <div className="text-blue-500 mt-1 shrink-0"><RefreshCw size={18} /></div>
                  <div>
                    <h4 className="font-semibold text-white mb-1">Update News (Scrap Data)</h4>
                    <p className="text-gray-400 text-xs leading-relaxed">
                      <strong>Fungsi:</strong> Mengambil berita ekonomi terbaru secara manual dari CNBC Indonesia, Kontan, OJK, dan Bank Indonesia.<br />
                      <strong>Alur Kerja:</strong> Mengunduh artikel baru, menyaring berita ganda (deduplikasi), lalu menyimpannya ke database dengan status pending sebelum dianalisis.
                    </p>
                  </div>
                </div>

                {/* 2. Auto Refresh */}
                <div className="flex gap-4 p-4 rounded-lg bg-gray-900/30 border-l-4 border-green-500">
                  <div className="text-green-500 mt-1 shrink-0"><Activity size={18} /></div>
                  <div>
                    <h4 className="font-semibold text-white mb-1">Auto Refresh (Pembaruan Otomatis)</h4>
                    <p className="text-gray-400 text-xs leading-relaxed">
                      <strong>Fungsi:</strong> Mengatur pembaruan berita berkala secara otomatis di latar belakang.<br />
                      <strong>Alur Kerja:</strong> Jika aktif (ON), sistem backend otomatis melakukan scraping terjadwal (misalnya tiap 6 jam) tanpa perlu menekan tombol manual.
                    </p>
                  </div>
                </div>

                {/* 3. Run Analysis */}
                <div className="flex gap-4 p-4 rounded-lg bg-gray-900/30 border-l-4 border-yellow-500">
                  <div className="text-yellow-500 mt-1 shrink-0"><Play size={18} /></div>
                  <div>
                    <h4 className="font-semibold text-white mb-1">Run Analysis (Analisis NLP)</h4>
                    <p className="text-gray-400 text-xs leading-relaxed">
                      <strong>Fungsi:</strong> Memulai proses AI untuk menganalisis sentimen dan dampak berita ekonomi.<br />
                      <strong>Alur Kerja:</strong> Model AI membaca artikel baru untuk menilai sentimen (Positif, Negatif, Netral) serta memetakan Peluang & Risiko pada 25+ sektor industri di Indonesia.
                    </p>
                  </div>
                </div>

                {/* 4. Reset Analysis */}
                <div className="flex gap-4 p-4 rounded-lg bg-gray-900/30 border-l-4 border-purple-500">
                  <div className="text-purple-500 mt-1 shrink-0"><RotateCcw size={18} /></div>
                  <div>
                    <h4 className="font-semibold text-white mb-1">Reset Analysis (Reset Hasil)</h4>
                    <p className="text-gray-400 text-xs leading-relaxed">
                      <strong>Fungsi:</strong> Menghapus seluruh riwayat analisis sentimen namun tetap menyimpan berita asli.<br />
                      <strong>Alur Kerja:</strong> Semua sentimen dan rekomendasi dikosongkan. Cocok jika Anda mengubah formula pembobotan kata kunci dan ingin menganalisis ulang berita yang sama dari awal.
                    </p>
                  </div>
                </div>

                {/* 5. Delete Data */}
                <div className="flex gap-4 p-4 rounded-lg bg-gray-900/30 border-l-4 border-red-500">
                  <div className="text-red-500 mt-1 shrink-0"><Trash2 size={18} /></div>
                  <div>
                    <h4 className="font-semibold text-white mb-1">Delete Data (Purge Database)</h4>
                    <p className="text-gray-400 text-xs leading-relaxed">
                      <strong>Fungsi:</strong> Mengosongkan seluruh isi database aplikasi.<br />
                      <strong>Alur Kerja:</strong> Menghapus artikel berita beserta seluruh data analisis secara permanen, mengembalikan dasbor ke kondisi kosong awal.
                    </p>
                  </div>
                </div>
              </div>
            </div>

            {/* Footer */}
            <div className="p-4 border-t border-border flex justify-end bg-gray-900/50">
              <button
                onClick={() => setShowInfoModal(false)}
                className="btn-primary px-5 py-2 text-sm"
              >
                Mengerti
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Data Collection Controls (Empty State & Populated State) */}
      <div className="card bg-gray-900/50">
        <div className="flex flex-col xl:flex-row justify-between items-center gap-4">
          <div className="flex-1 w-full">
            {stats.totalArticles === 0 ? (
              <div className="text-gray-300">
                <p className="font-semibold text-lg mb-1 text-white">No news available.</p>
                <p className="text-sm text-gray-400">Click <span className="font-semibold text-primary">Update News Now</span> or turn <span className="font-semibold text-positive">On Autorefresh</span> to collect latest economic news.</p>
              </div>
            ) : (
              <div className="flex flex-wrap items-center gap-6">
                <div>
                  <p className="text-xs text-gray-500 uppercase tracking-widest mb-1 font-semibold">Database Status</p>
                  <div className="flex items-center gap-2">
                    <span className="text-2xl font-bold text-white">{stats.totalArticles.toLocaleString()}</span>
                    <span className="text-sm text-gray-400">Articles</span>
                  </div>
                </div>
                <div className="hidden sm:block h-10 w-px bg-border"></div>
                <div>
                  <p className="text-xs text-gray-500 uppercase tracking-widest mb-1 font-semibold">Last Updated</p>
                  <p className="text-lg font-bold text-white tracking-tight">
                    {recentNews.length > 0 ? new Date(recentNews[0].created_at || new Date()).toLocaleString() : new Date().toLocaleString()}
                  </p>
                </div>
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-4 bg-card p-3 rounded-lg border border-border w-full xl:w-auto justify-between xl:justify-end">
            <div className="flex flex-col gap-1">
              <span className="text-[10px] text-gray-500 uppercase font-bold tracking-widest">Status</span>
              <div className="flex items-center gap-2">
                <div className={`w-2 h-2 rounded-full ${autoRefresh ? 'bg-positive shadow-[0_0_8px_rgba(34,197,94,0.6)]' : 'bg-gray-500'}`}></div>
                <span className={`text-sm font-semibold ${autoRefresh ? 'text-positive' : 'text-gray-500'}`}>
                  Auto Update {autoRefresh ? 'ON' : 'OFF'}
                </span>
              </div>
            </div>

            <div className="h-10 w-px bg-border mx-2 hidden sm:block"></div>

            <button onClick={handleUpdateNews} disabled={isProcessing} className="btn-primary text-sm px-3 py-1.5">
              <RefreshCw size={14} className={isProcessing ? "animate-spin" : ""} /> Update News
            </button>

            <div className="flex items-center gap-2">
              <button onClick={toggleAutoRefresh} className={`px-3 py-1.5 border rounded-lg text-sm font-medium transition-colors ${autoRefresh ? 'bg-green-500/10 border-green-500/30 text-positive hover:bg-green-500/20' : 'bg-gray-800 border-gray-700 text-gray-400 hover:bg-gray-700'}`}>
                Auto Refresh [{autoRefresh ? 'ON' : 'OFF'}]
              </button>
              <select
                value={frequency}
                onChange={handleFrequencyChange}
                className="pl-3 pr-8 py-1.5 bg-gray-800 border border-gray-700 text-white rounded-lg text-sm focus:ring-primary focus:border-primary outline-none"
              >
                <option value="daily">Daily</option>
                <option value="6_hours">6 hours</option>
                <option value="12_hours">12 hours</option>
              </select>
            </div>
          </div>
        </div>
      </div>

      {/* Stat Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        <div className="card flex items-center gap-4 bg-gradient-to-br from-card to-gray-900 border-border group hover:border-gray-600">
          <div className="p-3 bg-blue-500/10 text-primary rounded-lg border border-blue-500/20 group-hover:bg-blue-500/20 transition-colors"><Activity size={24} /></div>
          <div>
            <p className="text-xs font-semibold text-gray-500 uppercase tracking-widest">Articles Analyzed</p>
            <p className="text-2xl font-bold text-white">{stats.totalArticles.toLocaleString()}</p>
          </div>
        </div>
        <div className="card flex items-center gap-4 bg-gradient-to-br from-card to-gray-900 border-border group hover:border-gray-600">
          <div className="p-3 bg-green-500/10 text-positive rounded-lg border border-green-500/20 group-hover:bg-green-500/20 transition-colors"><TrendingUp size={24} /></div>
          <div>
            <p className="text-xs font-semibold text-gray-500 uppercase tracking-widest">Positive Sentiment</p>
            <p className="text-2xl font-bold text-white">
              {stats.sentiment.find(s => s.label === 'positive')?.count.toLocaleString() || 0}
            </p>
          </div>
        </div>
        <div className="card flex items-center gap-4 bg-gradient-to-br from-card to-gray-900 border-border group hover:border-gray-600">
          <div className="p-3 bg-red-500/10 text-negative rounded-lg border border-red-500/20 group-hover:bg-red-500/20 transition-colors"><AlertTriangle size={24} /></div>
          <div>
            <p className="text-xs font-semibold text-gray-500 uppercase tracking-widest">Risk Alerts</p>
            <p className="text-2xl font-bold text-white">
              {stats.sentiment.find(s => s.label === 'negative')?.count.toLocaleString() || 0}
            </p>
          </div>
        </div>
        <div className="card flex items-center gap-4 bg-gradient-to-br from-card to-gray-900 border-border group hover:border-gray-600">
          <div className="p-3 bg-purple-500/10 text-secondary rounded-lg border border-purple-500/20 group-hover:bg-purple-500/20 transition-colors"><Users size={24} /></div>
          <div>
            <p className="text-xs font-semibold text-gray-500 uppercase tracking-widest">Industries Tracked</p>
            <p className="text-2xl font-bold text-white">25+</p>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Sentiment Chart */}
        <div className="card flex flex-col">
          <div className="flex justify-between items-center mb-6">
            <h3 className="text-sm font-bold text-white uppercase tracking-widest">Sentiment Distribution</h3>
            <span className="text-xs text-gray-500 font-mono border border-border px-2 py-1 rounded bg-gray-800/50">LIVE DATA</span>
          </div>
          <div className="h-64 flex-1">
            {stats.sentiment.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={stats.sentiment}
                    dataKey="count"
                    nameKey="label"
                    cx="50%"
                    cy="50%"
                    innerRadius={65}
                    outerRadius={85}
                    paddingAngle={5}
                    stroke="none"
                    label={({ percent }) => `${(percent * 100).toFixed(1)}%`}
                  >
                    {stats.sentiment.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={SENTIMENT_COLORS[entry.label] || '#9CA3AF'} />
                    ))}
                  </Pie>
                  <RechartsTooltip
                    formatter={(value, name) => {
                      const total = stats.sentiment.reduce((sum, item) => sum + item.count, 0);
                      const percentage = total > 0 ? ((value / total) * 100).toFixed(1) : 0;
                      return [`${value} artikel (${percentage}%)`, name.toUpperCase()];
                    }}
                    contentStyle={{ backgroundColor: '#111827', borderColor: '#1F2937', color: '#f3f4f6', borderRadius: '0.5rem', boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.5)' }}
                    itemStyle={{ color: '#f3f4f6', fontWeight: 500 }}
                  />
                  <Legend formatter={renderLegendText} wrapperStyle={{ fontSize: '12px', color: '#9ca3af' }} />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-gray-500 border border-dashed border-border rounded-lg bg-gray-900/30">No sentiment data available</div>
            )}
          </div>
        </div>

        {/* Recent News */}
        <div className="card flex flex-col">
          <div className="flex justify-between items-center mb-6">
            <h3 className="text-sm font-bold text-white uppercase tracking-widest">Latest Ingested News</h3>
            <a href="/news" className="text-xs font-semibold text-primary hover:text-blue-400 transition-colors">VIEW LOGS &rarr;</a>
          </div>
          <div className="space-y-4 flex-1 overflow-y-auto pr-2">
            {recentNews.length > 0 ? recentNews.map((news) => (
              <div key={news.id} className="border-b border-border last:border-0 pb-4 last:pb-0 group">
                <div className="flex justify-between items-start mb-1 gap-4">
                  <h4 className="font-medium text-gray-200 line-clamp-1 group-hover:text-primary transition-colors">{news.title}</h4>
                  <span className={`badge shrink-0 ${news.sentiment === 'positive' ? 'badge-positive' : news.sentiment === 'negative' ? 'badge-negative' : 'badge-neutral'}`}>
                    {news.sentiment ? news.sentiment.toUpperCase() : 'NEUTRAL'}
                  </span>
                </div>
                <div className="flex items-center gap-3 text-xs text-gray-500 font-mono mt-2">
                  <span className="text-gray-400">{news.source}</span>
                  <span className="text-border">•</span>
                  <span>{new Date(news.published_date).toLocaleDateString()} {new Date(news.published_date).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                </div>
              </div>
            )) : (
              <div className="h-full flex items-center justify-center text-sm text-gray-500 py-4 border border-dashed border-border rounded-lg bg-gray-900/30">Awaiting data ingestion...</div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
