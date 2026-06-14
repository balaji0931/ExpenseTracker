import axios from 'axios';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000/api',
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) {
    config.headers.Authorization = `Token ${token}`;
  }
  return config;
});

// ── Auth ──────────────────────────────────────────────
export const register = (username, email, password) =>
  api.post('/auth/register/', { username, email, password });

export const login = (username, password) =>
  api.post('/auth/login/', { username, password });

export const logout = () => api.post('/auth/logout/');

export const getMe = () => api.get('/auth/me/');

export const getUsers = () => api.get('/auth/users/');

// ── Groups ────────────────────────────────────────────
export const listGroups = () => api.get('/groups/');

export const createGroup = (data) => api.post('/groups/', data);

export const getGroup = (id) => api.get(`/groups/${id}/`);

export const addMember = (groupId, data) =>
  api.post(`/groups/${groupId}/add_member/`, data);

export const updateMember = (groupId, data) =>
  api.post(`/groups/${groupId}/update_member/`, data);

export const getBalances = (groupId) =>
  api.get(`/groups/${groupId}/balances/`);

export const getSuggestedSettlements = (groupId) =>
  api.get(`/groups/${groupId}/suggested_settlements/`);

// ── Expenses ──────────────────────────────────────────
export const listExpenses = (groupId) =>
  api.get('/expenses/', { params: { group: groupId } });

export const createExpense = (groupId, data) =>
  api.post('/expenses/', { ...data, group: groupId });

export const updateExpense = (id, data) =>
  api.patch(`/expenses/${id}/`, data);

export const deleteExpense = (id) => api.delete(`/expenses/${id}/`);

// ── Settlements ───────────────────────────────────────
export const listSettlements = (groupId) =>
  api.get('/settlements/', { params: { group: groupId } });

export const createSettlement = (groupId, data) =>
  api.post('/settlements/', { ...data, group: groupId });

// ── Imports ───────────────────────────────────────────
export const uploadCSV = (groupId, file) => {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('group', groupId);
  return api.post('/import/upload/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
};

export const getImportReport = (reportId) =>
  api.get(`/import/reports/${reportId}/`);

export const approveAnomaly = (anomalyId, approved) =>
  api.post(`/import/anomalies/${anomalyId}/approve/`, { approved });

export default api;
