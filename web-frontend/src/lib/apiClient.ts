/**
 * API Client
 * Axios with the user's token, automatic renewal of expired tokens, and one form for all errors.
 */
import axios, { type AxiosError, type AxiosRequestConfig, type AxiosResponse } from 'axios';
import { API_CONFIG } from '@/config/api.config';
import { session } from './session';

/**
 * What all requests are rejected with. To show it to the user, use getErrorMessage
 * from utils/errorHandling.
 */
export interface APIError {
  message: string;
  /** HTTP status, or 0 if there was no answer. */
  status: number;
  /** Messages by field. `non_field_errors` and `detail` are about the whole request. */
  errors?: Record<string, string[]>;
}

const apiClient = axios.create({
  baseURL: API_CONFIG.BASE_URL,
  timeout: API_CONFIG.TIMEOUT,
  headers: API_CONFIG.HEADERS,
});

apiClient.interceptors.request.use((config) => {
  const authorization = session.getAuthorization();
  if (authorization) {
    config.headers.Authorization = authorization;
  }
  return config;
});

apiClient.interceptors.response.use(undefined, async (error: AxiosError) => {
  const request = error.config as (AxiosRequestConfig & { _retry?: boolean }) | undefined;

  if (import.meta.env.DEV) {
    console.error(`API error: ${request?.method?.toUpperCase()} ${request?.url}`, error.response?.status, error.response?.data);
  }

  if (error.response?.status === 401 && request && !request._retry) {
    if (await refreshAccessToken()) {
      return apiClient({ ...request, _retry: true } as AxiosRequestConfig);
    }
    session.end();
    if (window.location.pathname !== '/login') {
      window.location.href = '/login';
    }
  }

  return Promise.reject(toAPIError(error));
});

let refreshing: Promise<boolean> | null = null;

/** Renew the access token. Requests that fail at the same time share one renewal. */
function refreshAccessToken(): Promise<boolean> {
  refreshing ??= (async () => {
    const refresh = session.getRefreshToken();
    if (!refresh) return false;
    try {
      const { data } = await axios.post(`${API_CONFIG.BASE_URL}${API_CONFIG.ENDPOINTS.AUTH.REFRESH}`, { refresh });
      if (!data.access) return false;
      session.setAccessToken(data.access);
      return true;
    } catch (error) {
      console.error('Token refresh failed:', error);
      return false;
    }
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

/**
 * The server puts its messages in `detail`, `error` or `message`, and those about
 * fields in `details`, `errors` or directly in the answer.
 */
function toAPIError(error: AxiosError): APIError {
  const body = error.response?.data;
  const data = (body && typeof body === 'object' ? body : {}) as Record<string, any>;

  const isFieldList = (value: unknown) => Array.isArray(value) || typeof value === 'string';
  let errors: Record<string, string[]> = {};
  const details = data.errors ?? data.details;
  if (details && typeof details === 'object' && !Array.isArray(details)) {
    errors = { ...details };
  } else if (details) {
    errors = { detail: [details].flat().map(String) };
  } else {
    for (const [field, messages] of Object.entries(data)) {
      if (!['detail', 'error', 'message'].includes(field) && Array.isArray(messages)) {
        errors[field] = messages;
      }
    }
  }
  if (typeof data.detail === 'string') {
    errors.detail = [data.detail];
  }
  for (const [field, messages] of Object.entries(errors)) {
    if (isFieldList(messages)) errors[field] = [messages].flat().map(String);
  }

  const message = [data.detail, data.error, data.message].find((text) => text && typeof text === 'string');
  return {
    message: message || error.message || 'An error occurred',
    status: error.response?.status ?? 0,
    errors,
  };
}

/**
 * fetch() from the API with the user's token, for answers that are read while they arrive.
 * An expired token is renewed. Other errors are left to the caller, as with fetch().
 */
export async function fetchWithAuth(url: string, init: RequestInit = {}): Promise<Response> {
  const send = () => {
    const headers = new Headers(init.headers);
    headers.set('Authorization', session.getAuthorization() ?? '');
    return fetch(`${API_CONFIG.BASE_URL}${url}`, { ...init, headers });
  };

  const response = await send();
  return response.status === 401 && (await refreshAccessToken()) ? send() : response;
}

/**
 * API Client Methods
 */
export const api = {
  get: <T = any>(url: string, config?: AxiosRequestConfig): Promise<T> =>
    apiClient.get<T>(url, config).then((response) => response.data),

  post: <T = any>(url: string, data?: any, config?: AxiosRequestConfig): Promise<T> =>
    apiClient.post<T>(url, data, config).then((response) => response.data),

  put: <T = any>(url: string, data?: any, config?: AxiosRequestConfig): Promise<T> =>
    apiClient.put<T>(url, data, config).then((response) => response.data),

  patch: <T = any>(url: string, data?: any, config?: AxiosRequestConfig): Promise<T> =>
    apiClient.patch<T>(url, data, config).then((response) => response.data),

  delete: <T = any>(url: string, config?: AxiosRequestConfig): Promise<T> =>
    apiClient.delete<T>(url, config).then((response) => response.data),

  /** Request with the full response, for its headers or status. */
  request: <T = any>(config: AxiosRequestConfig): Promise<AxiosResponse<T>> => apiClient.request<T>(config),
};

export default api;
