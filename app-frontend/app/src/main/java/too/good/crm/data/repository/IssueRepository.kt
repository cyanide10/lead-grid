package too.good.crm.data.repository

import too.good.crm.data.api.ApiClient
import too.good.crm.data.apiResult
import too.good.crm.data.model.*

class IssueRepository {
    private val apiService get() = ApiClient.issueApiService
    
    companion object {
        private const val TAG = "IssueRepository"
    }

    // Customer functions
    suspend fun createIssue(
        organizationId: Int,
        title: String,
        description: String,
        priority: String,
        category: String,
        vendorId: Int? = null,
        orderId: Int? = null
    ): Result<IssueResponse> = apiResult(TAG, "create issue") {
        apiService.createIssue(
            CreateIssueRequest(
                organizationId = organizationId,
                title = title,
                description = description,
                priority = priority,
                category = category,
                vendorId = vendorId,
                orderId = orderId
            )
        )
    }

    suspend fun getIssueDetails(issueId: Int): Result<Issue> = apiResult(TAG, "load issue") {
        apiService.getIssueDetails(issueId)
    }

    suspend fun addComment(issueId: Int, comment: String): Result<IssueResponse> = apiResult(TAG, "add comment") {
        apiService.addComment(issueId, AddCommentRequest(comment))
    }

    /**
     * Get the issues that the signed-in customer raised
     */
    suspend fun getOwnIssues(
        status: String? = null,
        priority: String? = null
    ): Result<List<Issue>> = apiResult(TAG, "load issues") {
        apiService.getCustomerIssues(status, priority).results
    }

    // Vendor/Employee functions
    suspend fun getAllIssues(
        status: String? = null,
        priority: String? = null,
        isClientIssue: Boolean? = null
    ): Result<List<Issue>> = apiResult(TAG, "load issues") {
        apiService.getAllIssues(status, priority, isClientIssue).results
    }
    
    /**
     * Get issues for a specific customer
     */
    suspend fun getCustomerIssues(customerId: Int): Result<List<Issue>> = apiResult(TAG, "get customer issues") {
        apiService.getAllIssues(customer = customerId).results
    }

    suspend fun getIssue(issueId: Int): Result<Issue> = apiResult(TAG, "get issue") {
        apiService.getIssue(issueId)
    }

    suspend fun updateIssueStatus(issueId: Int, status: String): Result<Issue> = apiResult(TAG, "update status") {
        apiService.updateIssueStatus(issueId, UpdateIssueStatusRequest(status))
    }

    suspend fun updateIssuePriority(issueId: Int, priority: String): Result<Issue> = apiResult(TAG, "update priority") {
        apiService.updateIssuePriority(issueId, UpdateIssuePriorityRequest(priority))
    }

    suspend fun assignIssue(issueId: Int, assignedToId: Int): Result<Issue> = apiResult(TAG, "assign issue") {
        apiService.assignIssue(issueId, AssignIssueRequest(assignedToId))
    }

    suspend fun resolveIssue(issueId: Int, resolutionNotes: String): Result<Issue> = apiResult(TAG, "resolve issue") {
        apiService.resolveIssue(issueId, ResolveIssueRequest(resolutionNotes)).issue!!
    }

    suspend fun syncToLinear(issueId: Int): Result<IssueResponse> = apiResult(TAG, "sync to Linear") {
        apiService.syncToLinear(issueId)
    }

    suspend fun deleteIssue(issueId: Int): Result<Unit> = apiResult(TAG, "delete issue") {
        apiService.deleteIssue(issueId)
    }
}
