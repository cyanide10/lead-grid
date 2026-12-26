package too.good.crm.features.team

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import too.good.crm.data.model.Employee
import too.good.crm.data.model.InviteEmployeeResponse
import too.good.crm.data.repository.EmployeeRepository

/**
 * ViewModel for Team Screen
 * Manages employee data and operations
 */
class TeamViewModel : ViewModel() {
    
    private val employeeRepository = EmployeeRepository()
    private var loading: Job? = null
    
    private val _uiState = MutableStateFlow<TeamUiState>(TeamUiState.Loading)
    val uiState: StateFlow<TeamUiState> = _uiState.asStateFlow()
    
    private val _inviteState = MutableStateFlow<InviteEmployeeState>(InviteEmployeeState.Idle)
    val inviteState: StateFlow<InviteEmployeeState> = _inviteState.asStateFlow()
    
    private val _deleteState = MutableStateFlow<DeleteEmployeeState>(DeleteEmployeeState.Idle)
    val deleteState: StateFlow<DeleteEmployeeState> = _deleteState.asStateFlow()
    
    init {
        loadEmployees()
    }
    
    /**
     * Load all employees
     */
    fun loadEmployees(
        organizationId: Int? = null,
        status: String? = null,
        department: String? = null,
        search: String? = null,
        refresh: Boolean = false
    ) {
        // An older request must not replace the result of this one
        loading?.cancel()
        loading = viewModelScope.launch {
            val current = _uiState.value
            _uiState.value = if (refresh && current is TeamUiState.Success) {
                current.copy(isRefreshing = true)
            } else {
                TeamUiState.Loading
            }
            _uiState.value = employeeRepository.getEmployees(organizationId, status, department, search).fold(
                onSuccess = { TeamUiState.Success(it) },
                onFailure = { TeamUiState.Error(it.message ?: "Failed to load employees") }
            )
        }
    }
    
    /**
     * Invite a new employee
     */
    fun inviteEmployee(
        email: String,
        firstName: String,
        lastName: String,
        phone: String? = null,
        department: String? = null,
        jobTitle: String? = null,
        roleId: Int? = null
    ) {
        val problem = when {
            email.isEmpty() -> "Email is required"
            firstName.isEmpty() -> "First name is required"
            lastName.isEmpty() -> "Last name is required"
            !email.contains("@") || !email.contains(".") -> "Invalid email format"
            else -> null
        }
        if (problem != null) {
            _inviteState.value = InviteEmployeeState.Error(problem)
            return
        }
        
        viewModelScope.launch {
            _inviteState.value = InviteEmployeeState.Loading
            employeeRepository.inviteEmployee(email, firstName, lastName, phone, department, jobTitle, roleId)
                .onSuccess {
                    _inviteState.value = InviteEmployeeState.Success(it)
                    loadEmployees()
                }
                .onFailure {
                    _inviteState.value = InviteEmployeeState.Error(it.message ?: "Failed to invite employee")
                }
        }
    }
    
    /**
     * Delete an employee
     */
    fun deleteEmployee(id: Int, name: String) {
        viewModelScope.launch {
            _deleteState.value = DeleteEmployeeState.Loading(id)
            employeeRepository.deleteEmployee(id)
                .onSuccess {
                    _deleteState.value = DeleteEmployeeState.Success(id, name)
                    loadEmployees()
                }
                .onFailure {
                    _deleteState.value = DeleteEmployeeState.Error(id, it.message ?: "Failed to delete employee")
                }
        }
    }
    
    /**
     * Reset invite state
     */
    fun resetInviteState() {
        _inviteState.value = InviteEmployeeState.Idle
    }
    
    /**
     * Reset delete state
     */
    fun resetDeleteState() {
        _deleteState.value = DeleteEmployeeState.Idle
    }
    
    /**
     * Retry loading employees
     */
    fun retry() {
        loadEmployees()
    }
}

/**
 * UI State for Team Screen
 */
sealed class TeamUiState {
    object Loading : TeamUiState()
    data class Success(val employees: List<Employee>, val isRefreshing: Boolean = false) : TeamUiState()
    data class Error(val message: String) : TeamUiState()
}

/**
 * State for employee invitation
 */
sealed class InviteEmployeeState {
    object Idle : InviteEmployeeState()
    object Loading : InviteEmployeeState()
    data class Success(val response: InviteEmployeeResponse) : InviteEmployeeState()
    data class Error(val message: String) : InviteEmployeeState()
}

/**
 * State for employee deletion
 */
sealed class DeleteEmployeeState {
    object Idle : DeleteEmployeeState()
    data class Loading(val employeeId: Int) : DeleteEmployeeState()
    data class Success(val employeeId: Int, val employeeName: String) : DeleteEmployeeState()
    data class Error(val employeeId: Int, val message: String) : DeleteEmployeeState()
}

