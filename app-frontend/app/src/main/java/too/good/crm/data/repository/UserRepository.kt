package too.good.crm.data.repository

import too.good.crm.data.api.ApiClient
import too.good.crm.data.apiResult
import too.good.crm.data.model.ChangePasswordRequest
import too.good.crm.data.model.User

/**
 * Repository for User-related API operations
 * Handles profile management and password changes
 */
class UserRepository {
    private val apiService get() = ApiClient.authApiService
    
    companion object {
        private const val TAG = "UserRepository"
    }
    
    /**
     * Get current user profile
     * GET /api/users/me/
     */
    suspend fun getCurrentUser(): Result<User> = apiResult(TAG, "fetch user") {
        apiService.getCurrentUser()
    }
    
    /**
     * Update user profile: fields that are null stay unchanged
     * PATCH /api/users/update_profile/
     */
    suspend fun updateProfile(
        firstName: String? = null,
        lastName: String? = null,
        phone: String? = null,
        title: String? = null,
        department: String? = null,
        bio: String? = null,
        location: String? = null,
        timezone: String? = null,
        language: String? = null
    ): Result<User> {
        val updates = buildMap<String, Any> {
            firstName?.let { put("first_name", it) }
            lastName?.let { put("last_name", it) }
            phone?.let { put("phone", it) }
            title?.let { put("title", it) }
            department?.let { put("department", it) }
            bio?.let { put("bio", it) }
            location?.let { put("location", it) }
            timezone?.let { put("timezone", it) }
            language?.let { put("language", it) }
        }
        if (updates.isEmpty()) return Result.failure(Exception("No fields to update"))
        return apiResult(TAG, "update profile") { apiService.updateProfile(updates) }
    }
    
    /**
     * Change user password
     * POST /api/auth/change-password/
     */
    suspend fun changePassword(
        oldPassword: String,
        newPassword: String
    ): Result<String> = apiResult(TAG, "change password") {
        apiService.changePassword(
            ChangePasswordRequest(oldPassword, newPassword, newPasswordConfirm = newPassword)
        ).message
    }
}
