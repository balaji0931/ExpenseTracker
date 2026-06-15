import axios from 'axios';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '/api',
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) {
    config.headers.Authorization = `Token ${token}`;
  }
  return config;
});

// ── Auth ──────────────────────────────────────────────
export const register = (username, email, password, password2) =>
  api.post('/auth/register/', { username, email, password, password2 });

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
  api.post(`/groups/${groupId}/members/`, data);

export const updateMember = (groupId, membershipId, data) =>
  api.patch(`/groups/${groupId}/members/${membershipId}/`, data);

export const getBalances = (groupId) =>
  api.get(`/groups/${groupId}/balances/`);

export const getSuggestedSettlements = (groupId) =>
  api.get(`/groups/${groupId}/settlements/suggested/`);

// ── Expenses ──────────────────────────────────────────
export const listExpenses = (groupId) =>
  api.get(`/expenses/groups/${groupId}/expenses/`);

export const createExpense = (groupId, data) =>
  api.post(`/expenses/groups/${groupId}/expenses/`, data);

export const updateExpense = (id, data) =>
  api.patch(`/expenses/${id}/`, data);

export const deleteExpense = (id) => api.delete(`/expenses/${id}/`);

// ── Settlements ───────────────────────────────────────
export const listSettlements = (groupId) =>
  api.get(`/expenses/groups/${groupId}/settlements/`);

export const createSettlement = (groupId, data) =>
  api.post(`/expenses/groups/${groupId}/settlements/`, data);

// ── Imports ───────────────────────────────────────────
export const uploadCSV = (groupId, file) => {
  const formData = new FormData();
  formData.append('file', file);
  return api.post(`/import/${groupId}/upload/`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
};

export const getImportReport = (reportId) =>
  api.get(`/import/reports/${reportId}/`);

export const approveAnomaly = (anomalyId, data) =>
  api.patch(`/import/anomalies/${anomalyId}/approve/`, data);

export default api;
