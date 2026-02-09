import axios from 'axios';

const API_URL = import.meta.env.VITE_API_URL || '';
// Boş string = Vite proxy kullanır (/api → localhost:8000)
// Production'da: VITE_API_URL=https://aingurus-api-xxx.run.app

const api = axios.create({
  baseURL: API_URL,
  timeout: 30000, // Gemini açıklama biraz sürebilir
  headers: { 'Content-Type': 'application/json' },
});

// API fonksiyonları
export const getScenarios = () => api.get('/api/scenarios').then(r => r.data);
export const analyzeScenario = (name) => api.post(`/api/analyze/${name}`).then(r => r.data);
export const getSignals = (name, params = {}) => api.get(`/api/signals/${name}`, { params }).then(r => r.data);
export const explainScenario = (name) => api.post(`/api/explain/${name}`).then(r => r.data);
export const getComparison = (name, params = {}) => api.get(`/api/comparison/${name}`, { params }).then(r => r.data);
export const notifyTeams = (name) => api.post(`/api/notify/${name}`).then(r => r.data);
export const getStatus = () => api.get('/api/status').then(r => r.data);
export const healthCheck = () => api.get('/api/health').then(r => r.data);

export default api;
