import { create } from 'zustand';
import { authAPI } from '../api/auth';

const loadStoredAuth = () => {
  try {
    const accessToken = localStorage.getItem('vt_access_token');
    const refreshToken = localStorage.getItem('vt_refresh_token');
    const userStr = localStorage.getItem('vt_user');
    const user = userStr ? JSON.parse(userStr) : null;
    return {
      accessToken,
      refreshToken,
      user,
      isAuthenticated: !!accessToken,
    };
  } catch {
    return { accessToken: null, refreshToken: null, user: null, isAuthenticated: false };
  }
};

export const useAuthStore = create((set, get) => ({
  ...loadStoredAuth(),
  loading: false,
  error: null,

  setTokens: (accessToken, refreshToken) => {
    localStorage.setItem('vt_access_token', accessToken);
    if (refreshToken) localStorage.setItem('vt_refresh_token', refreshToken);
    set({ accessToken, refreshToken: refreshToken || get().refreshToken, isAuthenticated: true });
  },

  login: async (email, password) => {
    set({ loading: true, error: null });
    try {
      const data = await authAPI.login(email, password);
      localStorage.setItem('vt_access_token', data.access_token);
      localStorage.setItem('vt_refresh_token', data.refresh_token);
      set({
        accessToken: data.access_token,
        refreshToken: data.refresh_token,
        isAuthenticated: true,
        loading: false,
      });
      // Fetch user profile
      try {
        const user = await authAPI.getProfile();
        localStorage.setItem('vt_user', JSON.stringify(user));
        set({ user });
      } catch {
        // Profile fetch is non-blocking
      }
      return data;
    } catch (error) {
      const message = error.response?.data?.detail || 'Login failed';
      set({ loading: false, error: message });
      throw error;
    }
  },

  register: async (data) => {
    set({ loading: true, error: null });
    try {
      const result = await authAPI.register(data);
      set({ loading: false });
      return result;
    } catch (error) {
      const message = error.response?.data?.detail || 'Registration failed';
      set({ loading: false, error: message });
      throw error;
    }
  },

  logout: () => {
    localStorage.removeItem('vt_access_token');
    localStorage.removeItem('vt_refresh_token');
    localStorage.removeItem('vt_user');
    set({
      accessToken: null,
      refreshToken: null,
      user: null,
      isAuthenticated: false,
      error: null,
    });
  },

  fetchProfile: async () => {
    try {
      const user = await authAPI.getProfile();
      localStorage.setItem('vt_user', JSON.stringify(user));
      set({ user });
    } catch (error) {
      if (error.response?.status === 401) {
        get().logout();
      }
    }
  },

  clearError: () => set({ error: null }),
}));
