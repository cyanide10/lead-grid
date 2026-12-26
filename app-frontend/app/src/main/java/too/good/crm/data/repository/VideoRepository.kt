package too.good.crm.data.repository

import retrofit2.HttpException
import too.good.crm.data.Resource
import too.good.crm.data.api.ApiClient
import too.good.crm.data.model.*
import too.good.crm.data.safeApiCall
import too.good.crm.data.toResource

/**
 * Video Repository
 * Handles all video calling operations with proper error handling
 */
class VideoRepository {
    private val apiService get() = ApiClient.videoApiService
    
    /**
     * Initiate a video call to another user
     */
    suspend fun initiateCall(
        recipientId: Int,
        callType: CallType = CallType.VIDEO
    ): Resource<VideoCallSession> = safeApiCall {
        apiService.initiateCall(InitiateCallRequest(recipientId, callType)).callSession
    }.toResource()
    
    /**
     * Initiate a call by email address
     */
    suspend fun initiateCallByEmail(
        email: String,
        callType: CallType = CallType.VIDEO
    ): Resource<VideoCallSession> = safeApiCall {
        apiService.initiateCallByEmail(InitiateCallByEmailRequest(email, callType.name.lowercase())).callSession
    }.toResource()
    
    /**
     * Answer an incoming call
     */
    suspend fun answerCall(callId: Int): Resource<VideoCallSession> = updateCall(callId, "answer")
    
    /**
     * Reject an incoming call
     */
    suspend fun rejectCall(callId: Int): Resource<VideoCallSession> = updateCall(callId, "reject")
    
    /**
     * End an active call
     */
    suspend fun endCall(callId: Int): Resource<VideoCallSession> = updateCall(callId, "end")
    
    private suspend fun updateCall(callId: Int, action: String): Resource<VideoCallSession> = safeApiCall {
        apiService.updateCallStatus(callId, UpdateCallStatusRequest(action)).callSession
    }.toResource()
    
    /**
     * Get the current user's active or pending call: null if there is none
     */
    suspend fun getMyActiveCall(): Resource<VideoCallSession?> = safeApiCall {
        val response = apiService.getMyActiveCall()
        if (!response.isSuccessful && response.code() != 404) throw HttpException(response)
        response.body()
    }.toResource()
    
    /**
     * Get all active calls
     */
    suspend fun getActiveCalls(): Resource<List<VideoCallSession>> = safeApiCall {
        apiService.getActiveCalls()
    }.toResource()
    
    /**
     * Send heartbeat to mark user as online
     */
    suspend fun sendHeartbeat(): Resource<SendHeartbeatResponse> = safeApiCall {
        apiService.sendHeartbeat()
    }.toResource()
    
    /**
     * Get list of online users available for calls
     */
    suspend fun getOnlineUsers(): Resource<List<OnlineUser>> = safeApiCall {
        apiService.getOnlineUsers()
    }.toResource()
    
    /**
     * Update user's presence status
     */
    suspend fun updatePresenceStatus(
        status: PresenceStatus,
        statusMessage: String = ""
    ): Resource<UserPresence> = safeApiCall {
        apiService.updatePresenceStatus(
            mapOf(
                "status" to status.name.lowercase(),
                "status_message" to statusMessage
            )
        ).presence
    }.toResource()
}
