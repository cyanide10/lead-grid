/**
 * Error handling utilities
 * For the errors of the API client (see APIError in lib/apiClient) and any other error.
 */
import type { APIError } from '@/lib/apiClient';

type AnyError = Partial<APIError> | Error | null | undefined;

// Titles that say nothing to the user. What went wrong is in the details, if anywhere.
const NOT_HELPFUL = /^(An error occurred|Validation Error|Bad Request|Not Found|Request failed with status code \d+)$/;

/**
 * Get the messages about single fields, for the fields of a form
 */
export const getFieldErrors = (error: unknown): Record<string, string> => {
  const errors = (error as AnyError as Partial<APIError>)?.errors ?? {};
  return Object.fromEntries(
    Object.entries(errors)
      .map(([field, messages]) => [field, [messages].flat()[0]])
      .filter(([, message]) => typeof message === 'string')
  );
};

/**
 * Get what to tell the user about an error: the server's reason if it gave one,
 * or else the fallback.
 */
export const getErrorMessage = (error: unknown, fallback = 'An unexpected error occurred. Please try again.'): string => {
  if (typeof error === 'string') return error;

  const status = getErrorStatus(error) ?? 0;
  if (status >= 400 && status < 500) {
    const [field, message] = Object.entries(getFieldErrors(error))[0] ?? [];
    if (field && message) {
      // "This field is required." needs the name of the field
      return /^This (field|value)/.test(message) && field !== 'non_field_errors'
        ? `${field.charAt(0).toUpperCase()}${field.slice(1).replace(/_/g, ' ')}: ${message}`
        : message;
    }
  }

  const message = (error as AnyError)?.message;
  return message && !NOT_HELPFUL.test(message) ? message : fallback;
};

/**
 * Get the HTTP status of an error: 0 if the server didn't answer, undefined if
 * the error isn't from the API
 */
export const getErrorStatus = (error: unknown): number | undefined => (error as Partial<APIError> | undefined)?.status;

export const isNetworkError = (error: unknown): boolean => getErrorStatus(error) === 0;

export const isAuthError = (error: unknown): boolean => [401, 403].includes(getErrorStatus(error) ?? -1);

export const isValidationError = (error: unknown): boolean => getErrorStatus(error) === 400;

export const isNotFoundError = (error: unknown): boolean => getErrorStatus(error) === 404;

export const isServerError = (error: unknown): boolean => (getErrorStatus(error) ?? 0) >= 500;
