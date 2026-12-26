package too.good.crm.ui.video

import android.util.Log
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import too.good.crm.data.Resource
import too.good.crm.data.model.CallStatus
import too.good.crm.data.model.CallType
import too.good.crm.data.model.VideoCallSession
import too.good.crm.data.repository.VideoRepository
import androidx.compose.runtime.State

/**
 * Global state holder for video calls
 * Singleton pattern to manage call state across the app
 */
object GlobalCallState {
    private val _currentCall = mutableStateOf<VideoCallSession?>(null)
    val currentCall: State<VideoCallSession?> = _currentCall
    
    fun setCall(call: VideoCallSession?) {
        _currentCall.value = call
    }
    
    fun clearCall() {
        _currentCall.value = null
    }
}

/**
 * Video Call Manager
 * Manages global video call state, heartbeat, and incoming call detection
 * 
 * This composable should be placed at the app level (in MainActivity)
 * to handle video calls across the entire app lifecycle.
 */
@Composable
fun VideoCallManager(
    isAuthenticated: Boolean,
    currentUserId: Int?,
    onShowToast: (String) -> Unit = {}
) {
    val videoRepository = remember { VideoRepository() }
    val coroutineScope = rememberCoroutineScope()
    
    // Observe global call state
    val currentCall by GlobalCallState.currentCall
    var lastCallId by remember { mutableStateOf<Int?>(null) }
    
    // Heartbeat - Send every 30 seconds
    LaunchedEffect(isAuthenticated) {
        if (isAuthenticated) {
            while (true) {
                try {
                    videoRepository.sendHeartbeat()
                } catch (e: Exception) {
                    Log.e("VideoCallManager", "Heartbeat error", e)
                }
                delay(30_000) // 30 seconds
            }
        }
    }
    
    // Poll for incoming calls - Check every 5 seconds
    LaunchedEffect(isAuthenticated) {
        if (isAuthenticated) {
            while (true) {
                try {
                    val result = videoRepository.getMyActiveCall()
                    if (result is Resource.Success) {
                        val call = result.data
                        
                        // Detect new incoming call
                        if (call != null && call.id != lastCallId) {
                            GlobalCallState.setCall(call)
                            lastCallId = call.id
                            
                            // Show notification for incoming calls
                            if (call.status == CallStatus.PENDING 
                                && currentUserId != null 
                                && call.recipient == currentUserId) {
                                val callerName = call.initiatorName
                                onShowToast("Incoming call from $callerName")
                            }
                        } else if (call != null && call.id == lastCallId) {
                            // Update existing call status (but don't clear if call becomes null)
                            // The call should only be cleared by:
                            // 1. User ending it manually (Jitsi CONFERENCE_TERMINATED event)
                            // 2. WebSocket "call-ended" notification
                            GlobalCallState.setCall(call)
                        }
                        // Note: Removed automatic clear when call becomes null
                        // This prevents premature closing when other party ends the call
                    }
                } catch (e: Exception) {
                    Log.e("VideoCallManager", "Error checking for calls", e)
                }
                delay(5_000) // 5 seconds
            }
        }
    }
    
    // Render video call window if there's an active call
    val callSession = currentCall // Create local variable for smart cast
    
    if (callSession != null && currentUserId != null) {
        VideoCallWindow(
            callSession = callSession,
            currentUserId = currentUserId,
            onAnswer = { callId ->
                coroutineScope.launch {
                    val result = videoRepository.answerCall(callId)
                    if (result is Resource.Success) {
                        GlobalCallState.setCall(result.data)
                        onShowToast("Call answered")
                    } else if (result is Resource.Error) {
                        onShowToast(result.message ?: "Failed to answer call")
                    }
                }
            },
            onReject = { callId ->
                coroutineScope.launch {
                    val result = videoRepository.rejectCall(callId)
                    if (result is Resource.Success) {
                        GlobalCallState.clearCall()
                        lastCallId = null
                        onShowToast("Call rejected")
                    } else if (result is Resource.Error) {
                        onShowToast(result.message ?: "Failed to reject call")
                    }
                }
            },
            onEnd = { callId ->
                coroutineScope.launch {
                    val result = videoRepository.endCall(callId)
                    if (result is Resource.Success) {
                        GlobalCallState.clearCall()
                        lastCallId = null
                        onShowToast("Call ended")
                    } else if (result is Resource.Error) {
                        onShowToast(result.message ?: "Failed to end call")
                    }
                }
            }
        )
    }
}

/**
 * Helper function to initiate a call from anywhere in the app
 */
object VideoCallHelper {
    private val videoRepository = VideoRepository()
    
    suspend fun initiateCall(recipientId: Int, callType: CallType = CallType.VIDEO): Resource<VideoCallSession> =
        videoRepository.initiateCall(recipientId, callType).also(::show)
    
    suspend fun initiateCallByEmail(email: String, callType: CallType = CallType.VIDEO): Resource<VideoCallSession> =
        videoRepository.initiateCallByEmail(email, callType).also(::show)
    
    /**
     * Update global state on success so VideoCallManager shows the UI immediately
     */
    private fun show(result: Resource<VideoCallSession>) {
        if (result is Resource.Success) {
            GlobalCallState.setCall(result.data)
        } else if (result is Resource.Error) {
            Log.e("VideoCallHelper", "Call failed: ${result.message}")
        }
    }
}
