import React, { useEffect, useState } from 'react';
import { recommendationApi } from '../api/recommendationApi';
import { Building2, TrendingDown, TrendingUp, Lightbulb, Activity } from 'lucide-react';

/** Konfigurasi tampilan badge berdasarkan label sentimen. */
const SENTIMENT_CONFIG = {
  positive: {
    label: 'Positive',
    bg: 'bg-green-500/10',
    border: 'border-green-500/40',
    text: 'text-green-400',
    dot: 'bg-green-400',
  },
  negative: {
    label: 'Negative',
    bg: 'bg-red-500/10',
    border: 'border-red-500/40',
    text: 'text-red-400',
    dot: 'bg-red-400',
  },
  neutral: {
    label: 'Neutral',
    bg: 'bg-yellow-500/10',
    border: 'border-yellow-500/40',
    text: 'text-yellow-400',
    dot: 'bg-yellow-400',
  },
};

const Recommendation = () => {
  const [industries, setIndustries] = useState([]);
  const [selectedIndustry, setSelectedIndustry] = useState('');
  const [insights, setInsights] = useState(null);
  const [industrySentiment, setIndustrySentiment] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const fetchIndustries = async () => {
      try {
        const res = await recommendationApi.getAllIndustries();
        setIndustries(res.data.data || []);
        if (res.data.data?.length > 0) {
          setSelectedIndustry(res.data.data[0]);
        }
      } catch (error) {
        console.error("Failed to fetch industries", error);
      }
    };
    fetchIndustries();
  }, []);

  useEffect(() => {
    if (!selectedIndustry) return;
    const fetchInsights = async () => {
      try {
        setLoading(true);
        setIndustrySentiment(null);

        // Paralel: fetch insights + sentiment sekaligus
        const [insightsRes, sentimentRes] = await Promise.all([
          recommendationApi.getIndustryInsights(selectedIndustry),
          recommendationApi.getIndustrySentiment(selectedIndustry),
        ]);

        setInsights(insightsRes.data.data);
        setIndustrySentiment(sentimentRes.data.data);
      } catch (error) {
        console.error("Failed to fetch insights", error);
      } finally {
        setLoading(false);
      }
    };
    fetchInsights();
  }, [selectedIndustry]);

  // Konfigurasi badge sesuai sentimen yang diterima dari backend
  const sentimentCfg = industrySentiment
    ? (SENTIMENT_CONFIG[industrySentiment.sentiment] || SENTIMENT_CONFIG.neutral)
    : null;

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-start">
        <div className="space-y-2">
          <h2 className="text-2xl font-bold text-white tracking-tight">Industry Recommendations</h2>
          <p className="text-gray-400">Strategic insights based on economic impact</p>

          {/* Industry Sentiment Badge */}
          {loading && (
            <div className="flex items-center gap-2 text-xs text-gray-500 animate-pulse">
              <Activity size={13} /> Menghitung sentimen industri...
            </div>
          )}
          {!loading && sentimentCfg && industrySentiment && (
            <div className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-full border text-xs font-semibold tracking-wide ${sentimentCfg.bg} ${sentimentCfg.border} ${sentimentCfg.text}`}>
              <span className={`w-1.5 h-1.5 rounded-full ${sentimentCfg.dot} shadow-sm`}></span>
              Sentiment Industrial: {sentimentCfg.label} ({industrySentiment.score.toFixed(2)})
              {industrySentiment.sample_size > 0 && (
                <span className="opacity-60 font-normal">· {industrySentiment.sample_size} data</span>
              )}
            </div>
          )}
          {!loading && industrySentiment?.sample_size === 0 && (
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full border text-xs text-gray-500 bg-gray-800/50 border-gray-700">
              <span className="w-1.5 h-1.5 rounded-full bg-gray-500"></span>
              Sentiment Industrial: Belum ada data analisis
            </div>
          )}
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <Building2 size={20} className="text-gray-500" />
          <select 
            className="block w-48 pl-3 pr-10 py-2 text-sm bg-gray-800 border border-gray-700 text-white rounded-lg focus:outline-none focus:ring-primary focus:border-primary"
            value={selectedIndustry}
            onChange={(e) => setSelectedIndustry(e.target.value)}
          >
            {industries.map(ind => (
              <option key={ind} value={ind}>{ind}</option>
            ))}
          </select>
        </div>
      </div>

      {loading ? (
        <div className="py-12 text-center text-gray-500">Loading industry insights...</div>
      ) : insights ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="card border-t-4 border-t-red-500 bg-gradient-to-b from-red-500/5 to-card">
            <div className="flex items-center gap-2 mb-4">
              <TrendingDown size={20} className="text-red-500" />
              <h3 className="font-bold text-lg text-white">Risks</h3>
            </div>
            <ul className="space-y-3">
              {insights.risks?.map((risk, i) => (
                <li key={i} className="text-sm text-gray-300 bg-red-500/10 border border-red-500/20 p-4 rounded-lg leading-relaxed">{risk}</li>
              ))}
            </ul>
          </div>
          
          <div className="card border-t-4 border-t-green-500 bg-gradient-to-b from-green-500/5 to-card">
            <div className="flex items-center gap-2 mb-4">
              <TrendingUp size={20} className="text-green-500" />
              <h3 className="font-bold text-lg text-white">Opportunities</h3>
            </div>
            <ul className="space-y-3">
              {insights.opportunities?.map((opp, i) => (
                <li key={i} className="text-sm text-gray-300 bg-green-500/10 border border-green-500/20 p-4 rounded-lg leading-relaxed">{opp}</li>
              ))}
            </ul>
          </div>

          <div className="card border-t-4 border-t-blue-500 bg-gradient-to-b from-blue-500/5 to-card">
            <div className="flex items-center gap-2 mb-4">
              <Lightbulb size={20} className="text-blue-500" />
              <h3 className="font-bold text-lg text-white">Strategic Actions</h3>
            </div>
            <ul className="space-y-3">
              {insights.recommendations?.map((rec, i) => (
                <li key={i} className="text-sm text-gray-300 bg-blue-500/10 border border-blue-500/20 p-4 rounded-lg leading-relaxed">{rec}</li>
              ))}
            </ul>
          </div>
        </div>
      ) : (
        <div className="card py-12 text-center text-gray-500 border-dashed border-border">Select an industry to view insights.</div>
      )}
    </div>
  );
};

export default Recommendation;
