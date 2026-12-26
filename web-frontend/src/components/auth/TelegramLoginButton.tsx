import { useEffect, useRef, useState } from 'react';
import { Box, Text, VStack } from '@chakra-ui/react';
import { toaster } from '../ui/toaster';
import { authService, type TelegramWidgetUser } from '@/services/auth.service';
import { useAuth } from '@/hooks';

interface TelegramLoginButtonProps {
  botUsername?: string;
  buttonSize?: 'small' | 'medium' | 'large';
  cornerRadius?: number;
  requestAccess?: 'write' | 'read';
  onAuthSuccess?: () => void;
  onAuthError?: (error: string) => void;
}

/**
 * Telegram Login Widget Component
 * 
 * Integrates Telegram Login Widget for seamless authentication.
 * Based on: https://core.telegram.org/widgets/login
 * 
 * Features:
 * - One-click authentication via Telegram
 * - Links Telegram account to CRM user
 * - Syncs roles and permissions between web and bot
 */
export const TelegramLoginButton = ({
  botUsername = 'LeadGrid_bot',  // Your bot username
  buttonSize = 'large',
  cornerRadius = 10,
  requestAccess = 'write',
  onAuthSuccess,
  onAuthError,
}: TelegramLoginButtonProps) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [requiresLink, setRequiresLink] = useState(false);
  const [telegramUserData, setTelegramUserData] = useState<TelegramWidgetUser | null>(null);
  const { login: authLogin } = useAuth();

  useEffect(() => {
    // Define callback function that Telegram widget will call
    (window as any).onTelegramAuth = async (user: TelegramWidgetUser) => {
      setIsLoading(true);

      try {
        const crmUser = await authService.loginWithTelegram(user);

        if (crmUser) {
          toaster.create({
            title: 'Success!',
            description: `Welcome back, ${crmUser.full_name}!`,
            type: 'success',
            duration: 3000,
          });

          if (onAuthSuccess) {
            onAuthSuccess();
          } else {
            // Trigger page reload to update auth state
            window.location.reload();
          }
        } else {
          // User needs to link their Telegram to existing CRM account
          setTelegramUserData(user);
          setRequiresLink(true);
          
          toaster.create({
            title: 'Link Your Account',
            description: 'Please enter your CRM credentials to link your Telegram account.',
            type: 'info',
            duration: 5000,
          });
        }
      } catch (error: any) {
        console.error('❌ Telegram authentication error:', error);
        
        const errorMessage = error.message || 'Failed to authenticate with Telegram';
        
        toaster.create({
          title: 'Authentication Error',
          description: errorMessage,
          type: 'error',
          duration: 5000,
        });

        if (onAuthError) {
          onAuthError(errorMessage);
        }
      } finally {
        setIsLoading(false);
      }
    };

    // Load Telegram widget script
    if (containerRef.current && !containerRef.current.querySelector('script')) {
      const script = document.createElement('script');
      script.src = 'https://telegram.org/js/telegram-widget.js?22';
      script.async = true;
      script.setAttribute('data-telegram-login', botUsername);
      script.setAttribute('data-size', buttonSize);
      script.setAttribute('data-radius', cornerRadius.toString());
      script.setAttribute('data-request-access', requestAccess);
      script.setAttribute('data-onauth', 'onTelegramAuth(user)');

      containerRef.current.appendChild(script);
    }

    // Cleanup
    return () => {
      delete (window as any).onTelegramAuth;
    };
  }, [botUsername, buttonSize, cornerRadius, requestAccess, onAuthSuccess, onAuthError, authLogin]);

  if (requiresLink && telegramUserData) {
    return (
      <Box>
        <VStack gap={3} align="stretch">
          <Text fontSize="sm" color="gray.600" textAlign="center">
            Telegram account detected: @{telegramUserData.username || telegramUserData.first_name}
          </Text>
          <Text fontSize="xs" color="gray.500" textAlign="center">
            Please log in with your CRM credentials below to link your Telegram account.
          </Text>
        </VStack>
      </Box>
    );
  }

  return (
    <Box>
      <VStack gap={3}>
        <Box
          ref={containerRef}
          display="flex"
          justifyContent="center"
          alignItems="center"
          opacity={isLoading ? 0.5 : 1}
          pointerEvents={isLoading ? 'none' : 'auto'}
          transition="opacity 0.2s"
        />
        <Text fontSize="xs" color="gray.500" textAlign="center" maxW="280px">
          Login securely with your Telegram account. Your data is protected and never shared.
        </Text>
      </VStack>
    </Box>
  );
};

export default TelegramLoginButton;

