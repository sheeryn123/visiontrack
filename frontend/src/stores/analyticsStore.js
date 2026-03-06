import { create } from 'zustand';
import { analyticsAPI } from '../api/analytics';

export const useAnalyticsStore = create((set, get) => ({
  dashboard: null,
  counting: null,
  speeds: [],
  heatmapData: null,
  timeSeries: null,
  distribution: [],
  anomalies: [],
  loading: false,
  error: null,

  fetchDashboard: async (cameraId, period = '24h') => {
    set({ loading: true, error: null });
    try {
      const data = await analyticsAPI.getDashboard(cameraId, period);
      set({ dashboard: data, loading: false });
      return data;
    } catch (error) {
      set({
        loading: false,
        error: error.response?.data?.detail || 'Failed to fetch dashboard data',
      });
    }
  },

  fetchCounting: async (cameraId) => {
    try {
      const data = await analyticsAPI.getCounting(cameraId);
      set({ counting: data });
      return data;
    } catch (error) {
      console.error('Failed to fetch counting data:', error);
    }
  },

  fetchSpeeds: async (cameraId) => {
    try {
      const data = await analyticsAPI.getSpeed(cameraId);
      set({ speeds: data });
      return data;
    } catch (error) {
      console.error('Failed to fetch speed data:', error);
    }
  },

  fetchHeatmap: async (cameraId) => {
    try {
      const data = await analyticsAPI.getHeatmap(cameraId);
      set({ heatmapData: data });
      return data;
    } catch (error) {
      console.error('Failed to fetch heatmap data:', error);
    }
  },

  fetchTimeSeries: async (cameraId, metric, aggregation = '1h') => {
    try {
      const data = await analyticsAPI.getTimeSeries(cameraId, metric, aggregation);
      set({ timeSeries: data });
      return data;
    } catch (error) {
      console.error('Failed to fetch time series:', error);
    }
  },

  fetchDistribution: async (cameraId, startTime, endTime) => {
    try {
      const data = await analyticsAPI.getObjectDistribution(cameraId, startTime, endTime);
      set({ distribution: data });
      return data;
    } catch (error) {
      console.error('Failed to fetch distribution:', error);
    }
  },

  fetchAnomalies: async (cameraId, limit = 50) => {
    try {
      const data = await analyticsAPI.getAnomalies(cameraId, limit);
      set({ anomalies: data });
      return data;
    } catch (error) {
      console.error('Failed to fetch anomalies:', error);
    }
  },

  clearAnalytics: () => set({
    dashboard: null,
    counting: null,
    speeds: [],
    heatmapData: null,
    timeSeries: null,
    distribution: [],
    anomalies: [],
    error: null,
  }),

  clearError: () => set({ error: null }),
}));
