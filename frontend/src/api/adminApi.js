import axiosClient from './axiosClient';

export const adminApi = {
  triggerPipeline: () => {
    return axiosClient.post('/admin/trigger-pipeline');
  },
  
  updateSchedule: (frequency) => {
    return axiosClient.post('/admin/schedule', { frequency });
  },
  
  runAnalysis: () => {
    return axiosClient.post('/admin/run-analysis');
  },
  
  resetAnalysis: () => {
    return axiosClient.post('/admin/reset-analysis');
  },
  
  purgeDatabase: () => {
    return axiosClient.delete('/admin/purge-database');
  },
  
  getStatus: () => {
    return axiosClient.get('/admin/status');
  },

  resetStatus: () => {
    return axiosClient.post('/admin/status/reset');
  },
  
  cancelTask: () => {
    return axiosClient.post('/admin/cancel');
  }
};
