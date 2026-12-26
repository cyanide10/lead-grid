package too.good.crm.features.deals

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
import too.good.crm.data.repository.DealRepository

/**
 * ViewModel for Deals Screen
 * Manages deal pipeline and stages
 */
class DealsViewModel : ViewModel() {
    private val repository = DealRepository()
    
    private val _uiState = MutableStateFlow(DealsUiState())
    val uiState: StateFlow<DealsUiState> = _uiState.asStateFlow()
    
    private var loading: Job? = null
    
    // What is in the list now. Refreshing repeats it.
    private var currentCall: suspend () -> NetworkResult<DealsListResponse> = { repository.getDeals(pageSize = 50) }
    
    /**
     * Show the deals that a call gives. [state] is the state while it loads.
     */
    private fun load(state: DealsUiState, call: suspend () -> NetworkResult<DealsListResponse>) {
        currentCall = call
        _uiState.value = state
        
        // An older request must not replace the result of this one
        loading?.cancel()
        loading = viewModelScope.launch {
            val result = call()
            val loaded = _uiState.value.copy(isLoading = false, isRefreshing = false)
            _uiState.value = result.fold(
                onSuccess = { loaded.copy(deals = it.results, totalCount = it.count, error = null) },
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
        loadDeals()
        loadPipelines()
    }
    
    /**
     * Load all deals
     */
    fun loadDeals() = load(loadingState()) { repository.getDeals(pageSize = 50) }
    
    /**
     * Load pipelines
     */
    fun loadPipelines() {
        viewModelScope.launch {
            // Without them, only the filter by stage is missing
            val result = repository.getPipelines()
            if (result is NetworkResult.Success) {
                _uiState.value = _uiState.value.copy(pipelines = result.data)
                result.data.firstOrNull { it.isDefault }?.let { loadPipelineStages(it.id) }
            }
        }
    }
    
    /**
     * Load pipeline stages
     */
    fun loadPipelineStages(pipelineId: Int) {
        viewModelScope.launch {
            val result = repository.getPipelineStages(pipelineId)
            if (result is NetworkResult.Success) {
                _uiState.value = _uiState.value.copy(stages = result.data)
            }
        }
    }
    
    /**
     * Filter deals by stage
     */
    fun filterByStage(stage: String?) = load(loadingState().copy(selectedStage = stage)) {
        val stageId = _uiState.value.stages.find { it.name.equals(stage, ignoreCase = true) }?.id
        repository.getDeals(stage = stageId, pageSize = 50)
    }
    
    /**
     * Filter deals by status
     */
    fun filterByStatus(status: String?) = load(loadingState().copy(selectedStatus = status)) {
        repository.getDeals(status = status, pageSize = 50)
    }
    
    /**
     * Search deals
     */
    fun searchDeals(query: String) {
        if (query.isBlank()) {
            loadDeals()
        } else {
            load(loadingState().copy(searchQuery = query)) { repository.searchDeals(query) }
        }
    }
    
    /**
     * Create new deal
     */
    fun createDeal(deal: CreateDealRequest, onSuccess: () -> Unit) =
        change(onSuccess, isCreating = true) { repository.createDeal(deal) }
    
    /**
     * Win deal
     */
    fun winDeal(dealId: Int, onSuccess: () -> Unit) = change(onSuccess) { repository.winDeal(dealId) }
    
    /**
     * Lose deal
     */
    fun loseDeal(dealId: Int, lossReason: String?, onSuccess: () -> Unit) =
        change(onSuccess) { repository.loseDeal(dealId, lossReason) }
    
    /**
     * Move deal to different stage
     */
    fun moveDealStage(dealId: Int, stageId: Int, onSuccess: () -> Unit) =
        change(onSuccess) { repository.moveDealStage(dealId, stageId) }
    
    /**
     * Update deal
     */
    fun updateDeal(dealId: Int, deal: CreateDealRequest, onSuccess: () -> Unit) =
        change(onSuccess, isCreating = true) { repository.updateDeal(dealId, deal) }
    
    /**
     * Delete deal
     */
    fun deleteDeal(dealId: Int, onSuccess: () -> Unit) = change(onSuccess) { repository.deleteDeal(dealId) }
    
    /**
     * Clear error message
     */
    fun clearError() {
        _uiState.value = _uiState.value.copy(error = null)
    }
    
    /**
     * Refresh deals
     */
    fun refresh() {
        load(_uiState.value.copy(isRefreshing = true), currentCall)
    }
}

/**
 * UI State for Deals Screen
 */
data class DealsUiState(
    val deals: List<DealListItem> = emptyList(),
    val pipelines: List<Pipeline> = emptyList(),
    val stages: List<PipelineStage> = emptyList(),
    val totalCount: Int = 0,
    val isLoading: Boolean = false,
    val isRefreshing: Boolean = false,
    val isCreating: Boolean = false,
    val error: String? = null,
    val searchQuery: String = "",
    val selectedStage: String? = null,
    val selectedStatus: String? = null,
    val selectedPriority: String? = null
)

