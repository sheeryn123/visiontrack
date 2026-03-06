import { create } from 'zustand';
import { camerasAPI } from '../api/cameras';

export const useCameraStore = create((set, get) => ({
  cameras: [],
  selectedCamera: null,
  loading: false,
  error: null,
  total: 0,
  page: 1,
  pageSize: 50,

  fetchCameras: async (page = 1, pageSize = 50) => {
    set({ loading: true, error: null });
    try {
      const data = await camerasAPI.list(page, pageSize);
      set({
        cameras: data.cameras || data,
        total: data.total || 0,
        page: data.page || page,
        pageSize: data.page_size || pageSize,
        loading: false,
      });
    } catch (error) {
      set({
        loading: false,
        error: error.response?.data?.detail || 'Failed to fetch cameras',
      });
    }
  },

  fetchCamera: async (id) => {
    set({ loading: true, error: null });
    try {
      const camera = await camerasAPI.get(id);
      set({ selectedCamera: camera, loading: false });
      return camera;
    } catch (error) {
      set({
        loading: false,
        error: error.response?.data?.detail || 'Failed to fetch camera',
      });
      throw error;
    }
  },

  createCamera: async (data) => {
    set({ loading: true, error: null });
    try {
      const camera = await camerasAPI.create(data);
      set((state) => ({
        cameras: [...state.cameras, camera],
        loading: false,
      }));
      return camera;
    } catch (error) {
      set({
        loading: false,
        error: error.response?.data?.detail || 'Failed to create camera',
      });
      throw error;
    }
  },

  updateCamera: async (id, data) => {
    set({ loading: true, error: null });
    try {
      const updated = await camerasAPI.update(id, data);
      set((state) => ({
        cameras: state.cameras.map((c) => (c.id === id ? updated : c)),
        selectedCamera: state.selectedCamera?.id === id ? updated : state.selectedCamera,
        loading: false,
      }));
      return updated;
    } catch (error) {
      set({
        loading: false,
        error: error.response?.data?.detail || 'Failed to update camera',
      });
      throw error;
    }
  },

  deleteCamera: async (id) => {
    set({ loading: true, error: null });
    try {
      await camerasAPI.delete(id);
      set((state) => ({
        cameras: state.cameras.filter((c) => c.id !== id),
        selectedCamera: state.selectedCamera?.id === id ? null : state.selectedCamera,
        loading: false,
      }));
    } catch (error) {
      set({
        loading: false,
        error: error.response?.data?.detail || 'Failed to delete camera',
      });
      throw error;
    }
  },

  setSelectedCamera: (camera) => set({ selectedCamera: camera }),
  clearError: () => set({ error: null }),
}));
