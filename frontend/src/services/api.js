// frontend/src/services/api.js
import axios from "axios";

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:5000/api";

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    const message =
      err?.response?.data?.message ||
      err?.message ||
      "Unable to reach the server. Please check your connection.";
    const wrapped = new Error(message);
    wrapped.status = err?.response?.status;
    wrapped.code = err?.response?.data?.error;
    return Promise.reject(wrapped);
  }
);

export default api;
