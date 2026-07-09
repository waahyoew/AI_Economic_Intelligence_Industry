import axiosClient from './axiosClient';

export const articleApi = {
  getRecentArticles: (params) => axiosClient.get('/news', { params }),
  getArticleById: (id) => axiosClient.get(`/news/${id}`),
  searchArticles: (params) => axiosClient.get('/news/search', { params }),
};
