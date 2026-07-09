import React, { useEffect, useState } from 'react';
import { articleApi } from '../api/articleApi';
import { Search, Filter } from 'lucide-react';

const News = () => {
  const [news, setNews] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');

  const fetchNews = async (query = '') => {
    try {
      setLoading(true);
      setError(null);
      const res = query 
        ? await articleApi.searchArticles({ query })
        : await articleApi.getRecentArticles({ limit: 20 });
      setNews(res.data.data || []);
    } catch (error) {
      console.error("Failed to fetch news", error);
      setError("Gagal memuat berita. Pastikan backend sudah berjalan.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchNews();
  }, []);

  const handleSearch = (e) => {
    e.preventDefault();
    fetchNews(searchQuery);
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-end">
        <div>
          <h2 className="text-2xl font-bold text-white tracking-tight">Economic News</h2>
          <p className="text-gray-400 mt-1">Latest news from various Indonesian sources</p>
        </div>
      </div>

      <div className="card">
        <form onSubmit={handleSearch} className="flex gap-4 mb-6">
          <div className="relative flex-1">
            <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
              <Search size={18} className="text-gray-500" />
            </div>
            <input
              type="text"
              className="block w-full pl-10 pr-3 py-2 bg-gray-900 border border-border rounded-lg text-white placeholder-gray-500 focus:ring-primary focus:border-primary sm:text-sm"
              placeholder="Search news by keyword..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>
          <button type="submit" className="btn-primary">Search</button>
          <button type="button" className="p-2 border border-border rounded-lg text-gray-400 hover:text-white hover:bg-gray-800 transition-colors">
            <Filter size={20} />
          </button>
        </form>

        {loading ? (
          <div className="py-12 text-center text-gray-500">Loading articles...</div>
        ) : error ? (
          <div className="py-12 text-center text-negative">{error}</div>
        ) : news.length === 0 ? (
          <div className="py-12 text-center text-gray-500">Belum ada berita. Tekan tombol scrape untuk mengambil berita terbaru.</div>
        ) : (
          <div className="overflow-x-auto rounded-lg border border-border">
            <table className="min-w-full divide-y divide-border">
              <thead className="bg-gray-900/50">
                <tr>
                  <th scope="col" className="px-6 py-3 text-left text-xs font-bold text-gray-400 uppercase tracking-widest">Title</th>
                  <th scope="col" className="px-6 py-3 text-left text-xs font-bold text-gray-400 uppercase tracking-widest">Source</th>
                  <th scope="col" className="px-6 py-3 text-left text-xs font-bold text-gray-400 uppercase tracking-widest">Date</th>
                  <th scope="col" className="px-6 py-3 text-left text-xs font-bold text-gray-400 uppercase tracking-widest">Status</th>
                </tr>
              </thead>
              <tbody className="bg-card divide-y divide-border">
                {news.map((item) => (
                  <tr key={item.id} className="hover:bg-gray-800/50 transition-colors">
                    <td className="px-6 py-4">
                      <a href={item.url} target="_blank" rel="noreferrer" className="text-sm font-medium text-gray-300 hover:text-primary transition-colors">
                        {item.title}
                      </a>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500 font-mono">{item.source}</td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500 font-mono">{new Date(item.published_date).toLocaleDateString()}</td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      {item.is_processed ? (
                        <span className="badge badge-positive">PROCESSED</span>
                      ) : (
                        <span className="badge badge-neutral border-gray-600 text-gray-400">PENDING</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

export default News;
