package too.good.crm.features.client

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import too.good.crm.data.NetworkResult
import too.good.crm.data.fold
import too.good.crm.data.model.OrderStats
import too.good.crm.data.model.VendorStats
import too.good.crm.data.repository.OrderRepository
import too.good.crm.data.repository.VendorRepository

/**
 * Client Dashboard ViewModel
 * Manages state and data for the client dashboard
 */
class ClientDashboardViewModel : ViewModel() {
    
    private val vendorRepository = VendorRepository()
    private val orderRepository = OrderRepository()
    
    private val _uiState = MutableStateFlow(ClientDashboardUiState())
    val uiState: StateFlow<ClientDashboardUiState> = _uiState.asStateFlow()
    
    /**
     * Load all dashboard data
     */
    fun loadDashboardData(refresh: Boolean = false) {
        if (_uiState.value.isLoading && !refresh) return
        
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, error = null)
            
            val vendorStats = vendorRepository.getVendorStats()
            val orderStats = orderRepository.getOrderStats()
            
            _uiState.value = if (vendorStats is NetworkResult.Success && orderStats is NetworkResult.Success) {
                ClientDashboardUiState(vendorStats.data, orderStats.data)
            } else {
                val errors = listOf(vendorStats, orderStats).mapNotNull { result ->
                    result.fold(onSuccess = { null }, onFailure = { it })
                }
                _uiState.value.copy(isLoading = false, error = errors.first())
            }
        }
    }
    
    /**
     * Refresh dashboard data
     */
    fun refresh() {
        loadDashboardData(refresh = true)
    }
    
    /**
     * Clear error state
     */
    fun clearError() {
        _uiState.value = _uiState.value.copy(error = null)
    }
}

/**
 * UI State for Client Dashboard
 */
data class ClientDashboardUiState(
    val vendorStats: VendorStats? = null,
    val orderStats: OrderStats? = null,
    val isLoading: Boolean = false,
    val error: String? = null
) {
    /**
     * Check if data is available
     */
    val hasData: Boolean
        get() = vendorStats != null && orderStats != null
    
    /**
     * Check if dashboard is empty (no vendors and no orders)
     */
    val isEmpty: Boolean
        get() = vendorStats?.totalVendors == 0 && orderStats?.total == 0
}
