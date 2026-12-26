package too.good.crm.features.activities

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import too.good.crm.data.NetworkResult
import too.good.crm.data.fold
import too.good.crm.data.model.*
import too.good.crm.data.repository.ActivityRepository

/**
 * ViewModel for Activities Screen
 * Tracks calls, meetings, emails, and other activities
 */
class ActivitiesViewModel : ViewModel() {
    private val repository = ActivityRepository()
    
    private val _uiState = MutableStateFlow(ActivitiesUiState())
    val uiState: StateFlow<ActivitiesUiState> = _uiState.asStateFlow()
    
    private var loading: Job? = null
    
    // What is in the list now. Refreshing repeats it.
    private var currentCall: suspend () -> NetworkResult<ActivitiesListResponse> = { repository.getActivities(pageSize = 50) }
    
    /**
     * Show the activities that a call gives. [state] is the state while it loads.
     */
    private fun load(state: ActivitiesUiState, call: suspend () -> NetworkResult<ActivitiesListResponse>) {
        currentCall = call
        _uiState.value = state
        
        // An older request must not replace the result of this one
        loading?.cancel()
        loading = viewModelScope.launch {
            val result = call()
            val loaded = _uiState.value.copy(isLoading = false, isRefreshing = false)
            _uiState.value = result.fold(
                onSuccess = { loaded.copy(activities = it.results, totalCount = it.count, error = null) },
                onFailure = { loaded.copy(error = it) }
            )
        }
    }
    
    private fun loadingState() = _uiState.value.copy(isLoading = true, error = null)
    
    /**
     * Make a call that changes something, and load the list again after it
     */
    private fun <T> change(
        onSuccess: () -> Unit,
        isCreating: Boolean = false,
        call: suspend () -> NetworkResult<T>
    ) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isCreating = isCreating, error = null)
            val result = call()
            _uiState.value = _uiState.value.copy(isCreating = false)
            result.fold(
                onSuccess = {
                    refresh()
                    onSuccess()
                },
                onFailure = { _uiState.value = _uiState.value.copy(error = it) }
            )
        }
    }
    
    init {
        loadActivities()
    }
    
    /**
     * Load all activities
     */
    fun loadActivities() = load(loadingState()) { repository.getActivities(pageSize = 50) }
    
    /**
     * Load upcoming activities
     */
    fun loadUpcoming() = loadList { repository.getUpcomingActivities() }
    
    /**
     * Load overdue activities
     */
    fun loadOverdue() = loadList { repository.getOverdueActivities() }
    
    private fun loadList(call: suspend () -> NetworkResult<List<ActivityListItem>>) = load(loadingState()) {
        call().fold(
            onSuccess = { NetworkResult.Success(ActivitiesListResponse(it.size, null, null, it)) },
            onFailure = { NetworkResult.Error(it) }
        )
    }
    
    /**
     * Filter activities by type
     */
    fun filterByType(activityType: String?) = load(loadingState().copy(selectedType = activityType)) {
        repository.getActivities(activityType = activityType, pageSize = 50)
    }
    
    /**
     * Create new activity
     */
    fun createActivity(activity: CreateActivityRequest, onSuccess: () -> Unit) =
        change(onSuccess, isCreating = true) { repository.createActivity(activity) }
    
    /**
     * Complete activity
     */
    fun completeActivity(activityId: Int, onSuccess: () -> Unit) =
        change(onSuccess) { repository.completeActivity(activityId) }
    
    /**
     * Cancel activity
     */
    fun cancelActivity(activityId: Int, onSuccess: () -> Unit) =
        change(onSuccess) { repository.cancelActivity(activityId) }
    
    /**
     * Delete activity
     */
    fun deleteActivity(activityId: Int, onSuccess: () -> Unit) =
        change(onSuccess) { repository.deleteActivity(activityId) }
    
    /**
     * Search activities
     */
    fun searchActivities(query: String) {
        if (query.isBlank()) {
            loadActivities()
        } else {
            load(loadingState().copy(searchQuery = query)) { repository.searchActivities(query) }
        }
    }
    
    /**
     * Clear error message
     */
    fun clearError() {
        _uiState.value = _uiState.value.copy(error = null)
    }
    
    /**
     * Refresh activities
     */
    fun refresh() {
        load(_uiState.value.copy(isRefreshing = true), currentCall)
    }
}

/**
 * UI State for Activities Screen
 */
data class ActivitiesUiState(
    val activities: List<ActivityListItem> = emptyList(),
    val totalCount: Int = 0,
    val isLoading: Boolean = false,
    val isRefreshing: Boolean = false,
    val isCreating: Boolean = false,
    val error: String? = null,
    val searchQuery: String = "",
    val selectedType: String? = null,
    val selectedStatus: String? = null
)

