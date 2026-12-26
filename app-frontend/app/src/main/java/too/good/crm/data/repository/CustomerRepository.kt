package too.good.crm.data.repository

import retrofit2.HttpException
import too.good.crm.data.api.ApiClient
import too.good.crm.data.api.serverMessage
import too.good.crm.data.api.userMessage
import too.good.crm.data.apiResult
import too.good.crm.data.model.CreateCustomerRequest
import too.good.crm.data.model.Customer
import too.good.crm.data.model.PaginatedResponse

/**
 * Repository for Customer data operations
 * 
 * Backend Reference: shared-backend/crmApp/viewsets/customer.py
 */
class CustomerRepository {
    private val apiService get() = ApiClient.customerApiService

    companion object {
        private const val TAG = "CustomerRepository"
        private val sharedInstance by lazy { CustomerRepository() }

        /**
         * Get singleton instance of CustomerRepository
         */
        fun getInstance(): CustomerRepository = sharedInstance
    }

    /**
     * Get one page of the customers, with optional filters
     * 
     * @param status Filter by customer status (active, inactive, prospect, vip)
     * @param customerType Filter by customer type (individual, business)
     * @param search Search query (searches name, email, phone)
     * @param page Page number (1-based)
     * @param pageSize Number of items per page (25 by default, at most 100)
     * @param ordering Sort field (e.g., "name", "-created_at" for descending)
     */
    suspend fun getCustomersPaginated(
        status: String? = null,
        customerType: String? = null,
        assignedTo: Int? = null,
        organization: Int? = null,
        search: String? = null,
        page: Int? = null,
        pageSize: Int? = null,
        ordering: String? = null
    ): Result<PaginatedResponse<Customer>> = request("fetch customers") {
        apiService.getCustomers(
            status = status,
            customerType = customerType,
            assignedTo = assignedTo,
            organization = organization,
            search = search,
            page = page,
            pageSize = pageSize,
            ordering = ordering
        )
    }
    
    /**
     * The same as getCustomersPaginated, without the number of customers and pages
     */
    suspend fun getCustomers(
        status: String? = null,
        customerType: String? = null,
        assignedTo: Int? = null,
        organization: Int? = null,
        search: String? = null,
        page: Int? = null,
        pageSize: Int? = null,
        ordering: String? = null
    ): Result<List<Customer>> = getCustomersPaginated(
        status, customerType, assignedTo, organization, search, page, pageSize, ordering
    ).map { it.results }
    
    /**
     * Get customer statistics
     */
    suspend fun getCustomerStats(): Result<Map<String, Any>> = request("fetch customer stats") {
        apiService.getCustomerStats()
    }
    
    /**
     * Get single customer by ID
     */
    suspend fun getCustomer(id: Int): Result<Customer> = request("fetch customer") {
        apiService.getCustomer(id)
    }

    /**
     * Create new customer
     */
    suspend fun createCustomer(request: CreateCustomerRequest): Result<Customer> = request("create customer") {
        apiService.createCustomer(request)
    }

    /**
     * Update customer with PUT method (full update - all fields required)
     */
    suspend fun updateCustomer(id: Int, request: CreateCustomerRequest): Result<Customer> = request("update customer") {
        apiService.updateCustomer(id, request)
    }
    
    /**
     * Update customer with PATCH method (partial update - fields that are null stay unchanged)
     */
    suspend fun patchCustomer(id: Int, request: CreateCustomerRequest): Result<Customer> = request("update customer") {
        apiService.patchCustomer(id, request)
    }

    /**
     * Delete customer
     */
    suspend fun deleteCustomer(id: Int): Result<Unit> = request("delete customer") {
        apiService.deleteCustomer(id)
    }

    private suspend fun <T> request(action: String, apiCall: suspend () -> T): Result<T> =
        apiResult(TAG, action, { describeError(it, action) }, apiCall)

    /**
     * Get what to tell the user about an error: the server's reason if it gave one
     */
    private fun describeError(error: Exception, action: String): String {
        if (error !is HttpException) return error.userMessage("Failed to $action. Please try again.")
        error.serverMessage()?.let { return it }
        return when (error.code()) {
            400 -> "Invalid data. Please check all fields and try again."
            401 -> "Unauthorized. Please login again."
            403 -> "Permission denied. You don't have permission to $action."
            404 -> "Customer not found."
            429 -> "Too many requests. Please try again later."
            500 -> "Server error. Please try again later."
            502 -> "Bad gateway. The server is temporarily unavailable."
            503 -> "Service unavailable. Please try again later."
            else -> "Failed to $action. Error code: ${error.code()}"
        }
    }
}
