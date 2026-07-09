import axiosClient from './axiosClient';

export const recommendationApi = {
  getIndustryInsights: (industryName) => axiosClient.get(`/recommendations/industry/${industryName}`),
  getAllIndustries: () => axiosClient.get('/recommendations/industries'),
  getIndustrySentiment: (industryName) => axiosClient.get(`/recommendations/industry/${industryName}/sentiment`),
};
