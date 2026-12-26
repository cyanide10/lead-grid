package too.good.crm.data.api

import retrofit2.Response
import retrofit2.http.*
import too.good.crm.data.model.*

/**
 * Video API Service for 8x8 Video (Jitsi) Integration
 * Handles all video calling API endpoints
 */
interface VideoApiService {
    
    /**
     * Initiate a video call to another user
     * POST /api/jitsi-calls/initiate_call/
     */
    @POST("jitsi-calls/initiate_call/")
    suspend fun initiateCall(
        @Body request: InitiateCallRequest
    ): InitiateCallResponse
    
    /**
     * Initiate a call by email
     * POST /api/jitsi-calls/initiate_call_by_email/
     */
    @POST("jitsi-calls/initiate_call_by_email/")
    suspend fun initiateCallByEmail(
        @Body request: InitiateCallByEmailRequest
    ): InitiateCallResponse
    
    /**
     * Answer, reject or end a call
     * POST /api/jitsi-calls/{id}/update_status/
     */
    @POST("jitsi-calls/{id}/update_status/")
    suspend fun updateCallStatus(
        @Path("id") callId: Int,
        @Body request: UpdateCallStatusRequest
    ): UpdateCallStatusResponse
    
    /**
     * Get the current user's active or pending call
     * GET /api/jitsi-calls/my_active_call/
     * 
     * Without a call the answer is empty, which Retrofit only accepts for a Response.
     */
    @GET("jitsi-calls/my_active_call/")
    suspend fun getMyActiveCall(): Response<VideoCallSession>
    
    /**
     * Get all active calls
     * GET /api/jitsi-calls/active_calls/
     */
    @GET("jitsi-calls/active_calls/")
    suspend fun getActiveCalls(): List<VideoCallSession>
    
    /**
     * Send heartbeat to mark user as online
     * POST /api/user-presence/heartbeat/
     */
    @POST("user-presence/heartbeat/")
    suspend fun sendHeartbeat(): SendHeartbeatResponse
    
    /**
     * Get list of online users available for calls
     * GET /api/user-presence/online_users/
     */
    @GET("user-presence/online_users/")
    suspend fun getOnlineUsers(): List<OnlineUser>
    
    /**
     * Update user's presence status
     * POST /api/user-presence/update_my_status/
     */
    @POST("user-presence/update_my_status/")
    suspend fun updatePresenceStatus(
        @Body request: Map<String, String>
    ): UpdatePresenceResponse
}
