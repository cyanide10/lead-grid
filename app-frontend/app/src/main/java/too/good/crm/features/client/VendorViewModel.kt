package too.good.crm.features.client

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
import too.good.crm.data.repository.VendorRepository

/**
 * ViewModel for My Vendors Screen
 * Manages vendor relationships and partnerships
 */
class VendorViewModel : ViewModel() {
    private val repository = VendorRepository()
    
    private val _uiState = MutableStateFlow(VendorUiState())
    val uiState: StateFlow<VendorUiState> = _uiState.asStateFlow()
    
    private var loading: Job? = null
    
    // What is in the list now. Refreshing repeats it.
    private var currentCall: suspend () -> NetworkResult<VendorListResponse> = { repository.getVendors(pageSize = 50) }
    
    /**
     * Show the vendors that a call gives. [state] is the state while it loads.
     */
    private fun load(state: VendorUiState, call: suspend () -> NetworkResult<VendorListResponse>) {
        currentCall = call
        _uiState.value = state
        
        // An older request must not replace the result of this one
        loading?.cancel()
        loading = viewModelScope.launch {
            val result = call()
            val loaded = _uiState.value.copy(isLoading = false, isRefreshing = false)
            _uiState.value = result.fold(
                onSuccess = { loaded.copy(vendors = it.results, totalCount = it.count, error = null) },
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
        loadVendors()
        loadStats()
    }
    
    /**
     * Load all vendors
     */
    fun loadVendors() = load(loadingState()) { repository.getVendors(pageSize = 50) }
    
    /**
     * Load vendor statistics
     */
    fun loadStats() {
        viewModelScope.launch {
            // Without them, the screen counts the vendors in the list
            val result = repository.getVendorStats()
            if (result is NetworkResult.Success) {
                _uiState.value = _uiState.value.copy(stats = result.data)
            }
        }
    }
    
    /**
     * Filter vendors by status
     */
    fun filterByStatus(status: String?) = load(loadingState().copy(selectedStatus = status)) {
        repository.getVendors(status = status, pageSize = 50)
    }
    
    /**
     * Filter vendors by type
     */
    fun filterByType(vendorType: String?) = load(loadingState().copy(selectedType = vendorType)) {
        repository.getVendors(vendorType = vendorType, pageSize = 50)
    }
    
    /**
     * Search vendors
     */
    fun searchVendors(query: String) {
        if (query.isBlank()) {
            loadVendors()
        } else {
            load(loadingState().copy(searchQuery = query)) { repository.searchVendors(query) }
        }
    }
    
    /**
     * Get single vendor
     */
    fun getVendor(id: Int, onSuccess: (Vendor) -> Unit) {
        viewModelScope.launch {
            repository.getVendor(id).fold(
                onSuccess = onSuccess,
                onFailure = { _uiState.value = _uiState.value.copy(error = it) }
            )
        }
    }
    
    /**
     * Create new vendor
     */
    fun createVendor(vendor: CreateVendorRequest, onSuccess: () -> Unit) =
        change(onSuccess, isCreating = true) { repository.createVendor(vendor) }
    
    /**
     * Update vendor
     */
    fun updateVendor(id: Int, vendor: CreateVendorRequest, onSuccess: () -> Unit) =
        change(onSuccess) { repository.updateVendor(id, vendor) }
    
    /**
     * Delete vendor
     */
    fun deleteVendor(id: Int, onSuccess: () -> Unit) = change(onSuccess) { repository.deleteVendor(id) }
    
    /**
     * Clear error message
     */
    fun clearError() {
        _uiState.value = _uiState.value.copy(error = null)
    }
    
    /**
     * Refresh vendors
     */
    fun refresh() {
        load(_uiState.value.copy(isRefreshing = true), currentCall)
        loadStats()
    }
}

/**
 * UI State for My Vendors Screen
 */
data class VendorUiState(
    val vendors: List<Vendor> = emptyList(),
    val stats: VendorStats? = null,
    val totalCount: Int = 0,
    val isLoading: Boolean = false,
    val isRefreshing: Boolean = false,
    val isCreating: Boolean = false,
    val error: String? = null,
    val searchQuery: String = "",
    val selectedStatus: String? = null,
    val selectedType: String? = null
)
