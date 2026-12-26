package too.good.crm.features.employees

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import too.good.crm.data.model.Employee
import too.good.crm.data.model.UpdateEmployeeRequest
import too.good.crm.data.repository.EmployeeRepository

/**
 * ViewModel for Employee Management
 */
class EmployeeViewModel : ViewModel() {

    data class EmployeeUiState(
        val employees: List<Employee> = emptyList(),
        val selectedEmployee: Employee? = null,
        val departments: List<String> = emptyList(),
        val isLoading: Boolean = false,
        val error: String? = null,
        val successMessage: String? = null
    )

    private val _uiState = MutableStateFlow(EmployeeUiState())
    val uiState: StateFlow<EmployeeUiState> = _uiState.asStateFlow()

    private val repository = EmployeeRepository()

    /**
     * Make a call, showing that it loads and what goes wrong
     *
     * @param onSuccess Gives the state with the result
     */
    private suspend fun <T> load(
        call: suspend () -> Result<T>,
        onSuccess: EmployeeUiState.(T) -> EmployeeUiState
    ): Result<T> {
        _uiState.value = _uiState.value.copy(isLoading = true, error = null)
        val result = call()
        val state = _uiState.value.copy(isLoading = false)
        _uiState.value = result.fold(
            onSuccess = { state.onSuccess(it) },
            onFailure = { state.copy(error = it.message) }
        )
        return result
    }

    /**
     * Load all employees
     */
    fun loadEmployees(
        organizationId: Int? = null,
        status: String? = null,
        department: String? = null,
        search: String? = null
    ) {
        viewModelScope.launch {
            load({ repository.getEmployees(organizationId, status, department, search) }) { copy(employees = it) }
        }
    }

    /**
     * Load single employee by ID
     */
    fun loadEmployee(id: Int) {
        viewModelScope.launch {
            load({ repository.getEmployee(id) }) { copy(selectedEmployee = it) }
        }
    }

    /**
     * Load departments
     */
    fun loadDepartments() {
        viewModelScope.launch {
            // Without them, only the filter is missing
            repository.getDepartments().onSuccess { _uiState.value = _uiState.value.copy(departments = it) }
        }
    }

    /**
     * Invite new employee
     */
    fun inviteEmployee(
        email: String,
        firstName: String,
        lastName: String,
        phone: String? = null,
        department: String? = null,
        jobTitle: String? = null,
        roleId: Int? = null,
        onSuccess: (String?) -> Unit = {},
        onError: (String) -> Unit = {}
    ) {
        viewModelScope.launch {
            load({ repository.inviteEmployee(email, firstName, lastName, phone, department, jobTitle, roleId) }) {
                copy(successMessage = it.message)
            }
                .onSuccess { onSuccess(it.temporaryPassword) }
                .onFailure { onError(it.message ?: "Failed to invite employee") }
        }
    }

    /**
     * Update employee
     */
    fun updateEmployee(
        id: Int,
        firstName: String? = null,
        lastName: String? = null,
        email: String? = null,
        phone: String? = null,
        department: String? = null,
        jobTitle: String? = null,
        role: Int? = null,
        employmentType: String? = null,
        status: String? = null,
        hireDate: String? = null,
        emergencyContact: String? = null,
        address: String? = null,
        city: String? = null,
        state: String? = null,
        zipCode: String? = null,
        country: String? = null,
        onSuccess: () -> Unit = {},
        onError: (String) -> Unit = {}
    ) {
        viewModelScope.launch {
            val request = UpdateEmployeeRequest(
                firstName = firstName,
                lastName = lastName,
                email = email,
                phone = phone,
                department = department,
                jobTitle = jobTitle,
                role = role,
                employmentType = employmentType,
                status = status,
                hireDate = hireDate,
                emergencyContact = emergencyContact,
                address = address,
                city = city,
                state = state,
                zipCode = zipCode,
                country = country
            )
            load({ repository.updateEmployee(id, request) }) {
                copy(selectedEmployee = it, successMessage = "Employee updated successfully")
            }
                .onSuccess { onSuccess() }
                .onFailure { onError(it.message ?: "Failed to update employee") }
        }
    }

    /**
     * Delete employee
     */
    fun deleteEmployee(
        id: Int,
        onSuccess: () -> Unit = {},
        onError: (String) -> Unit = {}
    ) {
        viewModelScope.launch {
            load({ repository.deleteEmployee(id) }) { copy(successMessage = "Employee deleted successfully") }
                .onSuccess { onSuccess() }
                .onFailure { onError(it.message ?: "Failed to delete employee") }
        }
    }

    /**
     * Clear error/success messages
     */
    fun clearMessages() {
        _uiState.value = _uiState.value.copy(error = null, successMessage = null)
    }
}
