package too.good.crm.features.issues.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.*
import kotlinx.coroutines.launch
import too.good.crm.data.model.Issue
import too.good.crm.data.model.IssueResponse
import too.good.crm.data.repository.IssueRepository
import too.good.crm.data.ActiveMode
import too.good.crm.data.UserSession

sealed class IssueUiState {
    object Loading : IssueUiState()
    data class Success(val issues: List<Issue>) : IssueUiState()
    data class Error(val message: String) : IssueUiState()
}

sealed class IssueDetailUiState {
    object Loading : IssueDetailUiState()
    data class Success(val issue: Issue) : IssueDetailUiState()
    data class Error(val message: String) : IssueDetailUiState()
}

class IssueViewModel : ViewModel() {
    private val repository = IssueRepository()
    private var loading: Job? = null

    private val _uiState = MutableStateFlow<IssueUiState>(IssueUiState.Loading)
    val uiState: StateFlow<IssueUiState> = _uiState.asStateFlow()

    private val _detailUiState = MutableStateFlow<IssueDetailUiState>(IssueDetailUiState.Loading)
    val detailUiState: StateFlow<IssueDetailUiState> = _detailUiState.asStateFlow()

    private val _statusFilter = MutableStateFlow<String?>(null)
    val statusFilter: StateFlow<String?> = _statusFilter.asStateFlow()

    private val _priorityFilter = MutableStateFlow<String?>(null)
    val priorityFilter: StateFlow<String?> = _priorityFilter.asStateFlow()

    private val _isLoading = MutableStateFlow(false)
    val isLoading: StateFlow<Boolean> = _isLoading.asStateFlow()

    private val _createIssueSuccess = MutableStateFlow<IssueResponse?>(null)
    val createIssueSuccess: StateFlow<IssueResponse?> = _createIssueSuccess.asStateFlow()

    private val _errorMessage = MutableStateFlow<String?>(null)
    val errorMessage: StateFlow<String?> = _errorMessage.asStateFlow()

    fun isCustomer(): Boolean {
        return UserSession.activeMode == ActiveMode.CLIENT
    }

    fun isVendorOrEmployee(): Boolean {
        return UserSession.activeMode == ActiveMode.VENDOR
    }

    // Customer functions
    fun createIssue(
        organizationId: Int,
        title: String,
        description: String,
        priority: String,
        category: String,
        vendorId: Int? = null,
        orderId: Int? = null
    ) {
        change(
            call = {
                repository.createIssue(organizationId, title, description, priority, category, vendorId, orderId)
            },
            onSuccess = { _createIssueSuccess.value = it }
        )
    }

    /**
     * Make a call that changes something. An error goes to errorMessage.
     */
    private fun <T> change(call: suspend () -> Result<T>, onSuccess: (T) -> Unit) {
        viewModelScope.launch {
            _isLoading.value = true
            _errorMessage.value = null
            call().onSuccess(onSuccess).onFailure { _errorMessage.value = it.message }
            _isLoading.value = false
        }
    }

    fun syncToLinear(issueId: Int, onComplete: (Boolean, String?) -> Unit) {
        viewModelScope.launch {
            repository.syncToLinear(issueId)
                .onSuccess { response ->
                    // Reload issue details to get updated sync status
                    loadIssueDetails(issueId)
                    onComplete(true, response.linearUrl)
                }
                .onFailure { onComplete(false, it.message) }
        }
    }

    fun deleteIssue(issueId: Int, onComplete: (Boolean, String?) -> Unit) {
        viewModelScope.launch {
            val result = repository.deleteIssue(issueId)
            onComplete(result.isSuccess, result.exceptionOrNull()?.message)
        }
    }

    fun loadIssueDetails(issueId: Int) {
        viewModelScope.launch {
            _detailUiState.value = IssueDetailUiState.Loading
            val issue = if (isCustomer()) repository.getIssueDetails(issueId) else repository.getIssue(issueId)
            _detailUiState.value = issue.fold(
                onSuccess = { IssueDetailUiState.Success(it) },
                onFailure = { IssueDetailUiState.Error(it.message ?: "Failed to load issue") }
            )
        }
    }

    fun addComment(issueId: Int, comment: String) =
        change({ repository.addComment(issueId, comment) }) { loadIssueDetails(issueId) }

    /**
     * Load the issues with the current filters
     */
    private fun loadIssues(call: suspend () -> Result<List<Issue>>) {
        // An older request must not replace the result of this one
        loading?.cancel()
        loading = viewModelScope.launch {
            _uiState.value = IssueUiState.Loading
            _uiState.value = call().fold(
                onSuccess = { IssueUiState.Success(it) },
                onFailure = { IssueUiState.Error(it.message ?: "Failed to load issues") }
            )
        }
    }

    // Customer functions
    fun loadCustomerIssues() = loadIssues {
        repository.getOwnIssues(_statusFilter.value, _priorityFilter.value)
    }

    // Vendor/Employee functions
    fun loadAllIssues() = loadIssues {
        // Only show client-raised issues
        repository.getAllIssues(_statusFilter.value, _priorityFilter.value, isClientIssue = true)
    }

    fun setStatusFilter(status: String?) {
        _statusFilter.value = status
        loadAllIssues()
    }

    fun setPriorityFilter(priority: String?) {
        _priorityFilter.value = priority
        loadAllIssues()
    }

    fun updateIssueStatus(issueId: Int, status: String) =
        change({ repository.updateIssueStatus(issueId, status) }) { loadIssueDetails(issueId) }

    fun updateIssuePriority(issueId: Int, priority: String) =
        change({ repository.updateIssuePriority(issueId, priority) }) { loadIssueDetails(issueId) }

    fun assignIssue(issueId: Int, assignedToId: Int) =
        change({ repository.assignIssue(issueId, assignedToId) }) { loadIssueDetails(issueId) }

    fun resolveIssue(issueId: Int, resolutionNotes: String) =
        change({ repository.resolveIssue(issueId, resolutionNotes) }) { loadIssueDetails(issueId) }

    fun clearError() {
        _errorMessage.value = null
    }

    fun clearCreateSuccess() {
        _createIssueSuccess.value = null
    }
}

