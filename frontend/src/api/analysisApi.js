import axiosClient from './axiosClient';

export const analysisApi = {
  getStats: () => axiosClient.get('/analysis/stats/sentiment'),
  getTopicDistribution: () => axiosClient.get('/analysis/stats/topics'),
  getRecentAnalyses: (params) => axiosClient.get('/analysis', { params }),
};
