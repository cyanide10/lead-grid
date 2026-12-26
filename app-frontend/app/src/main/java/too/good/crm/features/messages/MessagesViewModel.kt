package too.good.crm.features.messages

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import too.good.crm.data.NetworkResult
import too.good.crm.data.fold
import too.good.crm.data.model.*
import too.good.crm.data.repository.MessageRepository

/**
 * ViewModel for Messages Screen
 * Handles conversations and messaging using simplified user-to-user structure
 */
class MessagesViewModel : ViewModel() {
    private val repository = MessageRepository()
    
    private val _uiState = MutableStateFlow(MessagesUiState())
    val uiState: StateFlow<MessagesUiState> = _uiState.asStateFlow()
    
    private var pollingJob: Job? = null
    
    init {
        loadConversations()
        loadUnreadCount()
    }
    
    /**
     * Load all conversations
     */
    fun loadConversations(refresh: Boolean = false) {
        viewModelScope.launch {
            if (refresh) {
                _uiState.value = _uiState.value.copy(isRefreshing = true)
            } else {
                _uiState.value = _uiState.value.copy(isLoading = true, error = null)
            }
            
            _uiState.value = repository.getConversations().fold(
                onSuccess = { _uiState.value.copy(conversations = it, isLoading = false, isRefreshing = false, error = null) },
                onFailure = { _uiState.value.copy(isLoading = false, isRefreshing = false, error = it) }
            )
        }
    }
    
    /**
     * Load messages with a specific user
     */
    fun loadMessages(userId: Int) {
        pollingJob?.cancel()
        pollingJob = viewModelScope.launch {
            _uiState.value = _uiState.value.copy(
                isLoadingMessages = true,
                messagesError = null,
                selectedUserId = userId
            )
            
            val result = repository.getMessagesWithUser(userId)
            _uiState.value = _uiState.value.copy(isLoadingMessages = false)
            result.fold(
                onSuccess = { messages ->
                    showMessages(messages, userId)
                    pollMessages(userId)
                },
                onFailure = { _uiState.value = _uiState.value.copy(messagesError = it) }
            )
        }
    }
    
    private fun showMessages(messages: List<Message>, userId: Int) {
        val otherUser = messages.firstOrNull()?.let { if (it.sender.id == userId) it.sender else it.recipient }
        val name = otherUser?.let { listOfNotNull(it.firstName, it.lastName).joinToString(" ").trim().ifEmpty { it.email } }
        _uiState.value = _uiState.value.copy(messages = messages, selectedUserName = name)
    }
    
    /**
     * Get new messages every 5 seconds, until another chat is opened or stopPolling is called
     */
    private suspend fun pollMessages(userId: Int) {
        while (true) {
            delay(5000)
            val result = repository.getMessagesWithUser(userId)
            if (result is NetworkResult.Success) showMessages(result.data, userId)
        }
    }
    
    /**
     * Send a message to a user
     */
    fun sendMessage(recipientId: Int, content: String, onSuccess: () -> Unit = {}) {
        if (content.isBlank()) return
        
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isSending = true, messagesError = null)
            
            val result = repository.sendMessage(recipientId = recipientId, content = content)
            _uiState.value = _uiState.value.copy(isSending = false)
            result.fold(
                onSuccess = { message ->
                    val state = _uiState.value
                    // The polling may have been faster
                    if (state.selectedUserId == recipientId && state.messages.none { it.id == message.id }) {
                        showMessages(state.messages + message, recipientId)
                    }
                    
                    // Refresh conversations list to update last message
                    loadConversations(refresh = true)
                    onSuccess()
                },
                onFailure = { _uiState.value = _uiState.value.copy(messagesError = it) }
            )
        }
    }
    
    /**
     * Load available recipients
     */
    fun loadRecipients() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoadingRecipients = true)
            
            val result = repository.getRecipients()
            val state = _uiState.value.copy(isLoadingRecipients = false)
            _uiState.value = result.fold(
                onSuccess = { state.copy(recipients = it) },
                onFailure = { state.copy(error = it) }
            )
        }
    }
    
    /**
     * Load unread message count
     */
    fun loadUnreadCount() {
        viewModelScope.launch {
            // Without it, only the badge is missing
            val result = repository.getUnreadCount()
            if (result is NetworkResult.Success) {
                _uiState.value = _uiState.value.copy(unreadCount = result.data.unreadCount)
            }
        }
    }
    
    /**
     * Stop polling
     */
    fun stopPolling() {
        pollingJob?.cancel()
        pollingJob = null
    }
    
    /**
     * Clear error message
     */
    fun clearError() {
        _uiState.value = _uiState.value.copy(error = null, messagesError = null)
    }
    
    /**
     * Refresh conversations
     */
    fun refresh() {
        loadConversations(refresh = true)
        loadUnreadCount()
    }
    
    override fun onCleared() {
        super.onCleared()
        stopPolling()
    }
}

/**
 * UI State for Messages Screen
 * Simplified to match user-to-user messaging structure
 */
data class MessagesUiState(
    val conversations: List<Conversation> = emptyList(),
    val messages: List<Message> = emptyList(),
    val recipients: List<MessageUser> = emptyList(),
    val selectedUserId: Int? = null,
    val selectedUserName: String? = null,
    val unreadCount: Int = 0,
    val isLoading: Boolean = false,
    val isRefreshing: Boolean = false,
    val isLoadingMessages: Boolean = false,
    val isLoadingRecipients: Boolean = false,
    val isSending: Boolean = false,
    val error: String? = null,
    val messagesError: String? = null,
    val searchQuery: String = ""
)

