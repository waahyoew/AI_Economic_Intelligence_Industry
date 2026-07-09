import axiosClient from './axiosClient';

export const chatbotApi = {
  askQuestion: (data) => axiosClient.post('/chatbot/ask', data),
};
