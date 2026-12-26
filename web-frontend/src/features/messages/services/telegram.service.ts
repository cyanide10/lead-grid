/**
 * Telegram Service
 * Links the user's Telegram account to their CRM account
 */
import api from '@/lib/apiClient';

export interface TelegramLink {
  /** Code to send to the bot. */
  auth_code: string;
  /** Opens the bot and sends it the code. */
  telegram_link: string;
  bot_username?: string;
  /** Seconds. */
  expires_in?: number;
}

export interface PhoneVerification {
  phone_number: string;
  verification_code: string;
  verification_url: string;
  expires_in: number;
}

export interface PhoneVerificationStatus {
  exists: boolean;
  is_expired: boolean;
  remaining_attempts: number;
}

export const telegramService = {
  generateLink(): Promise<TelegramLink> {
    return api.get<TelegramLink>('/api/telegram/generate-link/');
  },

  /**
   * Send a verification code to a phone number (with country code)
   */
  sendVerificationCode(phoneNumber: string): Promise<PhoneVerification> {
    return api.post<PhoneVerification>('/api/telegram/send-verification-code/', { phone_number: phoneNumber });
  },

  /**
   * Link the Telegram chat to the user to whom the code was sent
   */
  async verifyPhoneCode(phoneNumber: string, code: string, telegramChatId: number): Promise<void> {
    await api.post('/api/telegram/verify-phone-code/', {
      phone_number: phoneNumber,
      verification_code: code,
      telegram_chat_id: telegramChatId,
    });
  },

  getVerificationStatus(phoneNumber: string, code: string): Promise<PhoneVerificationStatus> {
    return api.get<PhoneVerificationStatus>('/api/telegram/check-verification-code/', {
      params: { phone: phoneNumber, code },
    });
  },
};
