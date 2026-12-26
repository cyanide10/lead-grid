package too.good.crm.data.api

import retrofit2.http.*
import too.good.crm.data.model.*

interface IssueApiService {

    // Customer endpoints
    @GET("client/issues/")
    suspend fun getCustomerIssues(
        @Query("status") status: String? = null,
        @Query("priority") priority: String? = null
    ): IssuesListResponse

    @POST("client/issues/raise/")
    suspend fun createIssue(
        @Body request: CreateIssueRequest
    ): IssueResponse

    @GET("client/issues/{issueId}/")
    suspend fun getIssueDetails(
        @Path("issueId") issueId: Int
    ): Issue

    @POST("client/issues/{issueId}/comment/")
    suspend fun addComment(
        @Path("issueId") issueId: Int,
        @Body request: AddCommentRequest
    ): IssueResponse

    // Vendor/Employee endpoints
    @GET("issues/")
    suspend fun getAllIssues(
        @Query("status") status: String? = null,
        @Query("priority") priority: String? = null,
        @Query("is_client_issue") isClientIssue: Boolean? = null,
        @Query("customer") customer: Int? = null
    ): IssuesListResponse

    @GET("issues/{issueId}/")
    suspend fun getIssue(
        @Path("issueId") issueId: Int
    ): Issue

    @PATCH("issues/{issueId}/")
    suspend fun updateIssueStatus(
        @Path("issueId") issueId: Int,
        @Body request: UpdateIssueStatusRequest
    ): Issue

    @PATCH("issues/{issueId}/")
    suspend fun updateIssuePriority(
        @Path("issueId") issueId: Int,
        @Body request: UpdateIssuePriorityRequest
    ): Issue

    @PATCH("issues/{issueId}/")
    suspend fun assignIssue(
        @Path("issueId") issueId: Int,
        @Body request: AssignIssueRequest
    ): Issue

    @POST("issues/resolve/{issueId}/")
    suspend fun resolveIssue(
        @Path("issueId") issueId: Int,
        @Body request: ResolveIssueRequest
    ): IssueResponse

    @POST("issues/{issueId}/sync_to_linear/")
    suspend fun syncToLinear(
        @Path("issueId") issueId: Int
    ): IssueResponse

    @DELETE("issues/{issueId}/")
    suspend fun deleteIssue(
        @Path("issueId") issueId: Int
    )
}

