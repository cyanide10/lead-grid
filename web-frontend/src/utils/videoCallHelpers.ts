/**
 * Video Call Helpers
 * Start a call from anywhere in the app. The call window opens by itself (see VideoCallManager).
 */
import { videoService } from '@/services/video.service';
import { toaster } from '@/components/ui/toaster';
import type { VideoCallSession } from '@/types/video.types';
import { getErrorMessage } from './errorHandling';

/** Tell the user how it went. Errors are passed on, for the caller to stop what it is doing. */
const startCall = async (
  start: () => Promise<VideoCallSession>,
  description: (call: VideoCallSession) => string,
  failure: string
): Promise<void> => {
  try {
    const call = await start();
    toaster.create({ title: 'Call Initiated', description: description(call), type: 'success', duration: 3000 });
  } catch (error) {
    console.error('Failed to initiate call:', error);
    toaster.create({
      title: 'Call Failed',
      description: getErrorMessage(error, failure),
      type: 'error',
      duration: 5000,
    });
    throw error;
  }
};

export const initiateVideoCall = (recipientId: number) =>
  startCall(
    () => videoService.initiateCall(recipientId, 'video'),
    (call) => `Video call started to ${call.recipient_name || 'user'}`,
    'Failed to initiate call. Please try again.'
  );

export const initiateAudioCall = (recipientId: number) =>
  startCall(
    () => videoService.initiateCall(recipientId, 'audio'),
    (call) => `Audio call started to ${call.recipient_name || 'user'}`,
    'Failed to initiate call. Please try again.'
  );

/**
 * @param displayName - The name to show, instead of the one that the server knows
 */
export const initiateAudioCallByEmail = (email: string, displayName?: string) =>
  startCall(
    () => videoService.initiateCallByEmail(email, 'audio'),
    (call) => `Audio call started to ${displayName || call.recipient_name || 'user'}`,
    'Failed to initiate call. User may not be registered or available.'
  );
