package too.good.crm.data.repository

import android.util.Log
import com.google.gson.Gson
import com.google.gson.JsonObject
import com.google.gson.JsonParseException
import com.google.gson.JsonParser
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOn
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import too.good.crm.data.NetworkResult
import too.good.crm.data.api.*
import too.good.crm.data.safeApiCall
import java.util.UUID
import java.util.concurrent.TimeUnit

/**
 * Gemini AI Repository
 * Handles all AI Assistant operations including streaming chat
 */
class GeminiRepository {
    private val apiService get() = ApiClient.geminiApiService
    
    companion object {
        private const val TAG = "GeminiRepository"
        
        // Not the client of ApiClient: its log would wait for the end of the stream, and
        // an answer can take longer to begin
        private val streamingClient by lazy {
            OkHttpClient.Builder()
                .connectTimeout(30, TimeUnit.SECONDS)
                .readTimeout(60, TimeUnit.SECONDS)
                .writeTimeout(30, TimeUnit.SECONDS)
                .build()
        }
    }
    
    /**
     * Check if Gemini service is available
     */
    suspend fun checkStatus(): NetworkResult<GeminiStatusResponse> = safeApiCall {
        apiService.checkStatus()
    }
    
    /**
     * Stream chat responses from Gemini AI
     * Uses Server-Sent Events (SSE) to receive streaming responses
     * 
     * @param message User message
     * @param conversationId Optional conversation ID (will be generated if not provided)
     * @param history Optional previous messages, without this one
     * @return Flow of streaming events. The last one is Completed or Error.
     */
    fun streamChat(
        message: String,
        conversationId: String? = null,
        history: List<GeminiMessage>? = null
    ): Flow<GeminiStreamEvent> = flow {
        try {
            val body = GeminiChatRequest(message, conversationId ?: UUID.randomUUID().toString(), history)
            val request = Request.Builder()
                .url("${ApiClient.getBaseUrl()}gemini/chat/")
                .post(Gson().toJson(body).toRequestBody("application/json".toMediaType()))
                .apply { ApiClient.getAuthToken()?.let { header("Authorization", "Token $it") } }
                .build()
            
            streamingClient.newCall(request).execute().use { response ->
                if (!response.isSuccessful) {
                    val reason = parseServerMessage(response.body?.string().orEmpty())
                    emit(GeminiStreamEvent.Error(reason ?: "Request failed: ${response.code}"))
                    return@flow
                }
                
                response.body?.charStream()?.buffered()?.lineSequence()?.forEach { line ->
                    val event = parseEvent(line) ?: return@forEach
                    emit(event)
                    if (event is GeminiStreamEvent.Completed || event is GeminiStreamEvent.Error) return@flow
                }
                emit(GeminiStreamEvent.Error("The connection ended before the answer was complete."))
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            Log.e(TAG, "Error in stream chat", e)
            emit(GeminiStreamEvent.Error(e.userMessage()))
        }
    }.flowOn(Dispatchers.IO)
    
    /**
     * Read a line of the stream: "data: {...}". Others, such as empty ones, give null.
     */
    private fun parseEvent(line: String): GeminiStreamEvent? {
        if (!line.startsWith("data: ")) return null
        val json = try {
            JsonParser.parseString(line.removePrefix("data: ")) as? JsonObject
        } catch (e: JsonParseException) {
            Log.e(TAG, "Unreadable event in the stream", e)
            null
        } ?: return null
        
        fun text(name: String) = json[name]?.takeIf { it.isJsonPrimitive }?.asString.orEmpty()
        
        return when (val type = text("type")) {
            "connected" -> GeminiStreamEvent.Connected(text("conversation_id"))
            "message" -> GeminiStreamEvent.Message(text("content"))
            "completed" -> GeminiStreamEvent.Completed(text("conversation_id"))
            "error" -> GeminiStreamEvent.Error(text("error").ifEmpty { "Unknown error" })
            else -> {
                Log.w(TAG, "Unknown SSE event type: $type")
                null
            }
        }
    }
    
    /**
     * Get conversation history
     */
    suspend fun getConversation(conversationId: String): NetworkResult<GeminiConversationResponse> = safeApiCall {
        apiService.getConversation(conversationId)
    }
    
    /**
     * Clear conversation history
     */
    suspend fun clearConversation(conversationId: String): NetworkResult<Unit> = safeApiCall {
        apiService.clearConversation(conversationId)
    }
}
