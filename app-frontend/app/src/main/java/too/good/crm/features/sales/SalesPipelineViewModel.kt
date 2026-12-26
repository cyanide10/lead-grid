package too.good.crm.features.sales

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import too.good.crm.data.NetworkResult
import too.good.crm.data.fold
import too.good.crm.data.model.CreateLeadRequest
import too.good.crm.data.model.DealListItem
import too.good.crm.data.model.DealsListResponse
import too.good.crm.data.model.LeadListItem
import too.good.crm.data.model.LeadsListResponse
import too.good.crm.data.repository.DealRepository
import too.good.crm.data.repository.LeadRepository

/**
 * ViewModel for Sales Pipeline Screen
 * 
 * Features:
 * - Manages deals and leads grouped by pipeline stage
 * - Handles moving leads between stages
 * - Tells when a lead became a customer, because it was moved to "Closed Won"
 * - Calculates pipeline statistics
 * 
 * Matches web frontend: web-frontend/src/features/deals/pages/SalesPage.tsx
 */
class SalesPipelineViewModel : ViewModel() {
    private val dealRepository = DealRepository()
    private val leadRepository = LeadRepository()
    private var loading: Job? = null
    private var searchQuery = ""
    
    private val _uiState = MutableStateFlow(SalesPipelineUiState())
    val uiState: StateFlow<SalesPipelineUiState> = _uiState.asStateFlow()
    
    /**
     * Load all data (deals, leads, pipelines)
     */
    fun loadAll() = load(_uiState.value.copy(isLoading = true, error = null))
    
    /**
     * Refresh all data
     */
    fun refresh() = load(_uiState.value.copy(isRefreshing = true, error = null))
    
    private fun load(state: SalesPipelineUiState) {
        _uiState.value = state
        loading?.cancel()
        loading = viewModelScope.launch {
            coroutineScope {
                val stages = async { loadStages() }
                val deals = async { dealRepository.getDeals(pageSize = 100) }
                val leads = async { leadRepository.getLeads(pageSize = 100) }
                show(_uiState.value.copy(stages = stages.await(), isLoading = false, isRefreshing = false))
                showDeals(deals.await())
                showLeads(leads.await())
            }
        }
    }
    
    /**
     * Get the columns with the stages of the default pipeline. Without a pipeline, the
     * server creates one when a lead is moved.
     */
    private suspend fun loadStages(): List<StageConfig> {
        val pipelines = dealRepository.getPipelines().fold(onSuccess = { it }, onFailure = { emptyList() })
        val pipeline = pipelines.firstOrNull { it.isDefault } ?: pipelines.firstOrNull()
        val stages = pipeline?.let { dealRepository.getPipelineStages(it.id) }
        return getBoardColumns(stages?.fold(onSuccess = { it }, onFailure = { emptyList() }).orEmpty())
    }
    
    private fun showDeals(result: NetworkResult<DealsListResponse>) = result.fold(
        onSuccess = { show(_uiState.value.copy(deals = it.results)) },
        onFailure = { showError(it) }
    )
    
    private fun showLeads(result: NetworkResult<LeadsListResponse>) = result.fold(
        onSuccess = { show(_uiState.value.copy(leads = it.results)) },
        onFailure = { showError(it) }
    )
    
    private fun showError(message: String) {
        _uiState.value = _uiState.value.copy(error = message)
    }
    
    /**
     * Show a state with the deals and leads that match the search in their columns, and
     * the statistics of all of them
     */
    private fun show(state: SalesPipelineUiState) {
        val won = state.deals.filter { it.isWon }
        val lostCount = state.deals.count { it.isLost }
        val closedCount = won.size + lostCount
        
        _uiState.value = state.copy(
            dealsGroupedByStage = state.deals.filter(::matchesSearch).groupBy {
                findColumn(state.stages, it.stageId, it.stageName, it.stage)?.key ?: NOT_ON_BOARD
            },
            leadsGroupedByStage = state.leads.filter(::matchesSearch).groupBy {
                findColumn(state.stages, it.stageId, it.stageName)?.key ?: NOT_ON_BOARD
            },
            pipelineValue = state.deals.sumOf { it.value.toDoubleOrNull() ?: 0.0 } +
                state.leads.sumOf { it.estimatedValue?.toDoubleOrNull() ?: 0.0 },
            openDealsCount = state.deals.size - closedCount,
            wonDealsCount = won.size,
            wonValue = won.sumOf { it.value.toDoubleOrNull() ?: 0.0 },
            winRate = if (closedCount > 0) won.size * 100 / closedCount else 0,
            totalDealsCount = state.deals.size,
            totalLeadsCount = state.leads.size
        )
    }
    
    private fun matchesSearch(deal: DealListItem) =
        listOf(deal.title, deal.customerName).any { it?.contains(searchQuery, ignoreCase = true) == true }
    
    private fun matchesSearch(lead: LeadListItem) =
        listOf(lead.name, lead.email, lead.organizationName).any { it?.contains(searchQuery, ignoreCase = true) == true }
    
    /**
     * Search deals and leads
     */
    fun search(query: String) {
        searchQuery = query.trim()
        show(_uiState.value)
    }
    
    /**
     * Move lead to different stage. The server converts it to a customer when that is
     * "Closed Won".
     */
    fun moveLeadToStage(leadId: Int, stage: StageConfig) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isMoving = true, error = null)
            val result = leadRepository.moveLeadStage(leadId, stage.id, stage.key, stage.label)
            _uiState.value = _uiState.value.copy(isMoving = false)
            result.fold(
                onSuccess = { lead ->
                    showLeads(leadRepository.getLeads(pageSize = 100))
                    if (stage.key == "closed-won") {
                        _uiState.value = _uiState.value.copy(
                            showClosedWonSuccess = true,
                            lastConvertedLeadName = lead.name
                        )
                    }
                },
                onFailure = { showError(it) }
            )
        }
    }
    
    /**
     * Dismiss the closed won success message
     */
    fun dismissClosedWonSuccess() {
        _uiState.value = _uiState.value.copy(
            showClosedWonSuccess = false,
            lastConvertedLeadName = null
        )
    }
    
    /**
     * Clear error message
     */
    fun clearError() {
        _uiState.value = _uiState.value.copy(error = null)
    }
    
    /**
     * Create new lead
     */
    fun createLead(
        organizationId: Int?,
        formData: CreateLeadFormData,
        onSuccess: () -> Unit
    ) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isCreatingLead = true, error = null)
            val result = leadRepository.createLead(
                CreateLeadRequest(
                    organization = organizationId,
                    name = formData.name,
                    organizationName = formData.company,
                    jobTitle = formData.jobTitle,
                    email = formData.email,
                    phone = formData.phone,
                    source = formData.source,
                    estimatedValue = formData.estimatedValue,
                    notes = formData.notes
                )
            )
            _uiState.value = _uiState.value.copy(isCreatingLead = false)
            result.fold(
                onSuccess = {
                    showLeads(leadRepository.getLeads(pageSize = 100))
                    onSuccess()
                },
                onFailure = { showError(it) }
            )
        }
    }
    
    companion object {
        // Lost ones, and those in a stage that no column shows
        private const val NOT_ON_BOARD = ""
    }
}

/**
 * UI State for Sales Pipeline Screen
 */
data class SalesPipelineUiState(
    val deals: List<DealListItem> = emptyList(),
    val leads: List<LeadListItem> = emptyList(),
    val stages: List<StageConfig> = emptyList(),
    val dealsGroupedByStage: Map<String, List<DealListItem>> = emptyMap(),
    val leadsGroupedByStage: Map<String, List<LeadListItem>> = emptyMap(),
    
    // Statistics
    val pipelineValue: Double = 0.0,
    val openDealsCount: Int = 0,
    val wonDealsCount: Int = 0,
    val wonValue: Double = 0.0,
    val winRate: Int = 0,
    val totalDealsCount: Int = 0,
    val totalLeadsCount: Int = 0,
    
    // UI State
    val isLoading: Boolean = false,
    val isRefreshing: Boolean = false,
    val isMoving: Boolean = false,
    val isCreatingLead: Boolean = false,
    val error: String? = null,
    
    // Conversion tracking - shows success message when lead converted to customer
    val showClosedWonSuccess: Boolean = false,
    val lastConvertedLeadName: String? = null
)
