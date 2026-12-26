package too.good.crm.data.repository

import too.good.crm.data.api.ApiClient
import too.good.crm.data.apiResult
import too.good.crm.data.model.UserProfile

/**
 * Repository for fetching user permissions from backend
 * Matches web frontend logic: web-frontend/src/contexts/PermissionContext.tsx
 * 
 * - Vendors/Owners: Get wildcard permission ['*:*'] (no API call needed)
 * - Employees: Fetch permissions from /api/user-context/permissions/
 */
class PermissionRepository {
    
    companion object {
        private const val TAG = "PermissionRepository"
        private val sharedInstance by lazy { PermissionRepository() }
        
        fun getInstance(): PermissionRepository = sharedInstance
    }
    
    /**
     * Get current active profile
     */
    suspend fun getCurrentProfile(): Result<UserProfile> = apiResult(TAG, "get current profile") {
        ApiClient.roleSelectionApiService.getCurrentRole().profile
    }
    
    /**
     * Get user permissions for a specific organization
     * 
     * @return List of permissions in DOT notation: ["customer.read", "customer.create"]
     */
    suspend fun getUserPermissions(organizationId: Int): Result<List<String>> = apiResult(TAG, "get permissions") {
        ApiClient.userContextApiService.getPermissions(organizationId).permissions
    }
    
    /**
     * Get the current profile and what it may do
     */
    suspend fun refreshPermissions(): Result<Pair<UserProfile, List<String>>> {
        return getCurrentProfile().map { profile ->
            val organizationId = profile.organizationId
            profile to when {
                profile.profileType == "vendor" -> listOf("*:*")
                profile.profileType == "employee" && organizationId != null ->
                    getUserPermissions(organizationId).getOrDefault(emptyList())
                else -> emptyList()
            }
        }
    }
}
