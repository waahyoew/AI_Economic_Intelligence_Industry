import React, { useEffect, useState } from 'react';
import { analysisApi } from '../api/analysisApi';

const Analysis = () => {
  const [analyses, setAnalyses] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchAnalyses = async () => {
      try {
        setLoading(true);
        const res = await analysisApi.getRecentAnalyses({ limit: 10 });
        setAnalyses(res.data.data || []);
      } catch (error) {
        console.error("Failed to fetch analyses", error);
      } finally {
        setLoading(false);
      }
    };
    fetchAnalyses();
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-white tracking-tight">NLP Analysis</h2>
        <p className="text-gray-400 mt-1">Topic classification and sentiment analysis results</p>
      </div>

      <div className="card">
        {loading ? (
          <div className="py-12 text-center text-gray-500">Loading analysis data...</div>
        ) : (
          <div className="space-y-6">
            {analyses.map((analysis) => (
              <div key={analysis.id} className="border border-border rounded-xl p-6 bg-gray-900/30 hover:border-gray-600 transition-colors">
                <div className="flex justify-between items-start mb-4">
                  <div>
                    <h3 className="font-bold text-lg text-white">Analysis #{analysis.id}</h3>
                    <p className="text-sm text-gray-400">Topic: <span className="font-medium text-primary uppercase tracking-widest text-xs ml-1">{analysis.topic}</span></p>
                  </div>
                  <span className={`badge ${analysis.sentiment === 'positive' ? 'badge-positive' : analysis.sentiment === 'negative' ? 'badge-negative' : 'badge-neutral'}`}>
                    {analysis.sentiment ? analysis.sentiment.toUpperCase() : 'NEUTRAL'} ({analysis.sentiment_score?.toFixed(2)})
                  </span>
                </div>
                
                <div className="mb-4">
                  <h4 className="text-xs font-bold text-gray-500 uppercase tracking-widest mb-2">Summary</h4>
                  <p className="text-sm text-gray-300 bg-card p-4 rounded-lg border border-border leading-relaxed">{analysis.summary}</p>
                </div>

                <div>
                  <h4 className="text-xs font-bold text-gray-500 uppercase tracking-widest mb-2">Keywords</h4>
                  <div className="flex flex-wrap gap-2">
                    {analysis.keywords && analysis.keywords.length > 0 ? analysis.keywords.map((kw, i) => (
                      <span key={i} className="px-2.5 py-1 bg-blue-500/10 text-primary text-xs rounded-md border border-blue-500/20 font-mono tracking-tight">{kw}</span>
                    )) : <span className="text-sm text-gray-500">No keywords</span>}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default Analysis;
