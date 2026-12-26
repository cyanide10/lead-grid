package too.good.crm.data.repository

import too.good.crm.data.api.ApiClient
import too.good.crm.data.apiResult
import too.good.crm.data.model.Employee
import too.good.crm.data.model.InviteEmployeeRequest
import too.good.crm.data.model.InviteEmployeeResponse
import too.good.crm.data.model.UpdateEmployeeRequest

/**
 * Repository for Employee-related API operations
 * Handles employee management, invitations, and updates
 */
class EmployeeRepository {
    private val apiService get() = ApiClient.employeeApiService
    
    companion object {
        private const val TAG = "EmployeeRepository"
    }
    
    /**
     * Get all employees
     * GET /api/employees/
     */
    suspend fun getEmployees(
        organizationId: Int? = null,
        status: String? = null,
        department: String? = null,
        search: String? = null
    ): Result<List<Employee>> = apiResult(TAG, "fetch employees") {
        apiService.getEmployees(
            organization = organizationId,
            status = status,
            department = department,
            search = search
        ).results
    }
    
    /**
     * Get single employee by ID
     * GET /api/employees/{id}/
     */
    suspend fun getEmployee(id: Int): Result<Employee> = apiResult(TAG, "fetch employee") {
        apiService.getEmployee(id)
    }
    
    /**
     * Invite new employee
     * POST /api/employees/invite/
     */
    suspend fun inviteEmployee(
        email: String,
        firstName: String,
        lastName: String,
        phone: String? = null,
        department: String? = null,
        jobTitle: String? = null,
        roleId: Int? = null
    ): Result<InviteEmployeeResponse> = apiResult(TAG, "invite employee") {
        apiService.inviteEmployee(
            InviteEmployeeRequest(
                email = email,
                firstName = firstName,
                lastName = lastName,
                phone = phone,
                department = department,
                jobTitle = jobTitle,
                roleId = roleId
            )
        )
    }
    
    /**
     * Update employee: fields that are null stay unchanged
     * PATCH /api/employees/{id}/
     */
    suspend fun updateEmployee(
        id: Int,
        request: UpdateEmployeeRequest
    ): Result<Employee> = apiResult(TAG, "update employee") {
        apiService.updateEmployee(id, request)
    }
    
    /**
     * Delete employee
     * DELETE /api/employees/{id}/
     */
    suspend fun deleteEmployee(id: Int): Result<Unit> = apiResult(TAG, "delete employee") {
        apiService.deleteEmployee(id)
    }
    
    /**
     * Get list of departments
     * GET /api/employees/departments/
     */
    suspend fun getDepartments(): Result<List<String>> = apiResult(TAG, "fetch departments") {
        apiService.getDepartments()
    }
    
    /**
     * Terminate employee
     * POST /api/employees/{id}/terminate/
     */
    suspend fun terminateEmployee(
        id: Int,
        terminationDate: String? = null,
        reason: String? = null
    ): Result<Map<String, Any>> = apiResult(TAG, "terminate employee") {
        val data = mapOf("termination_date" to terminationDate, "reason" to reason)
        apiService.terminateEmployee(id, data.filterValues { it != null })
    }
}
