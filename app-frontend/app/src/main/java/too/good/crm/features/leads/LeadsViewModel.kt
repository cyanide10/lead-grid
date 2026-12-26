package too.good.crm.features.leads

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
import too.good.crm.data.repository.LeadRepository

/**
 * ViewModel for Leads Screen
 * Follows Android MVVM best practices with StateFlow
 */
class LeadsViewModel : ViewModel() {
    private val repository = LeadRepository()
    
    private val _uiState = MutableStateFlow(LeadsUiState())
    val uiState: StateFlow<LeadsUiState> = _uiState.asStateFlow()
    
    private var loading: Job? = null
    
    // What is in the list now. Refreshing repeats it.
    private var currentCall: suspend () -> NetworkResult<LeadsListResponse> = { repository.getLeads(pageSize = 50) }
    
    /**
     * Show the leads that a call gives. [state] is the state while it loads.
     */
    private fun load(state: LeadsUiState, call: suspend () -> NetworkResult<LeadsListResponse>) {
        currentCall = call
        _uiState.value = state
        
        // An older request must not replace the result of this one
        loading?.cancel()
        loading = viewModelScope.launch {
            val result = call()
            val loaded = _uiState.value.copy(isLoading = false, isRefreshing = false)
            _uiState.value = result.fold(
                onSuccess = { loaded.copy(leads = it.results, totalCount = it.count, error = null) },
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
        loadLeads()
    }
    
    /**
     * Load all leads
     */
    fun loadLeads() = load(loadingState()) { repository.getLeads(pageSize = 50) }
    
    /**
     * Filter leads by status
     */
    fun filterByStatus(status: String?) = load(loadingState().copy(selectedStatus = status)) {
        repository.getLeads(status = status, pageSize = 50)
    }
    
    /**
     * Filter leads by source
     */
    fun filterBySource(source: String?) = load(loadingState().copy(selectedSource = source)) {
        repository.getLeads(source = source, pageSize = 50)
    }
    
    /**
     * Search leads
     */
    fun searchLeads(query: String) {
        if (query.isBlank()) {
            loadLeads()
        } else {
            load(loadingState().copy(searchQuery = query)) { repository.searchLeads(query) }
        }
    }
    
    /**
     * Apply advanced filters to leads
     */
    fun applyFilters(
        statuses: Set<String> = emptySet(),
        sources: Set<String> = emptySet(),
        leadScoreMin: Int? = null,
        leadScoreMax: Int? = null,
        qualificationStatus: String? = null,
        createdAfter: String? = null,
        createdBefore: String? = null
    ) {
        val filters = FilterState(
            statuses = statuses,
            sources = sources,
            leadScoreMin = leadScoreMin,
            leadScoreMax = leadScoreMax,
            qualificationStatus = qualificationStatus,
            createdAfter = createdAfter,
            createdBefore = createdBefore
        )
        load(loadingState().copy(activeFilters = filters)) {
            // The server filters by one status and one source. The rest is done here, so
            // it only covers the newest 100.
            repository.getLeads(
                status = statuses.singleOrNull(),
                source = sources.singleOrNull(),
                qualificationStatus = qualificationStatus,
                pageSize = 100
            ).fold(
                onSuccess = { response ->
                    val leads = response.results.filter(filters::matches)
                    NetworkResult.Success(response.copy(results = leads, count = leads.size))
                },
                onFailure = { NetworkResult.Error(it) }
            )
        }
    }
    
    /**
     * Clear all filters
     */
    fun clearFilters() {
        _uiState.value = _uiState.value.copy(activeFilters = FilterState())
        loadLeads()
    }
    
    /**
     * Create new lead
     */
    fun createLead(lead: CreateLeadRequest, onSuccess: () -> Unit) =
        change(onSuccess, isCreating = true) { repository.createLead(lead) }
    
    /**
     * Convert lead to customer
     */
    fun convertLead(leadId: Int, onSuccess: () -> Unit) = change(onSuccess) { repository.convertLead(leadId) }
    
    /**
     * Delete lead
     */
    fun deleteLead(leadId: Int, onSuccess: () -> Unit) = change(onSuccess) { repository.deleteLead(leadId) }
    
    /**
     * Clear error message
     */
    fun clearError() {
        _uiState.value = _uiState.value.copy(error = null)
    }
    
    /**
     * Refresh leads
     */
    fun refresh() {
        load(_uiState.value.copy(isRefreshing = true), currentCall)
    }
}

/**
 * UI State for Leads Screen
 */
data class LeadsUiState(
    val leads: List<LeadListItem> = emptyList(),
    val totalCount: Int = 0,
    val isLoading: Boolean = false,
    val isRefreshing: Boolean = false,
    val isCreating: Boolean = false,
    val error: String? = null,
    val searchQuery: String = "",
    val selectedStatus: String? = null,
    val selectedSource: String? = null,
    val selectedPriority: String? = null,
    val activeFilters: FilterState = FilterState()
)

/**
 * Filter State for Advanced Filtering
 */
data class FilterState(
    val statuses: Set<String> = emptySet(),
    val sources: Set<String> = emptySet(),
    val leadScoreMin: Int? = null,
    val leadScoreMax: Int? = null,
    val qualificationStatus: String? = null,
    val createdAfter: String? = null,
    val createdBefore: String? = null
) {
    fun matches(lead: LeadListItem): Boolean {
        val score = lead.leadScore ?: 0
        val created = lead.createdAt.take(10) // The day, as in 2026-01-31
        return (statuses.isEmpty() || lead.status in statuses) &&
                (sources.isEmpty() || lead.source in sources) &&
                (leadScoreMin == null || score >= leadScoreMin) &&
                (leadScoreMax == null || score <= leadScoreMax) &&
                (createdAfter == null || created >= createdAfter.take(10)) &&
                (createdBefore == null || created <= createdBefore.take(10))
    }
    
    fun hasActiveFilters(): Boolean {
        return statuses.isNotEmpty() ||
                sources.isNotEmpty() ||
                leadScoreMin != null ||
                leadScoreMax != null ||
                qualificationStatus != null ||
                createdAfter != null ||
                createdBefore != null
    }
    
    fun activeFilterCount(): Int {
        var count = 0
        if (statuses.isNotEmpty()) count++
        if (sources.isNotEmpty()) count++
        if (leadScoreMin != null || leadScoreMax != null) count++
        if (qualificationStatus != null) count++
        if (createdAfter != null || createdBefore != null) count++
        return count
    }
}

