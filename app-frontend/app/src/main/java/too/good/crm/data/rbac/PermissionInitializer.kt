package too.good.crm.data.rbac

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import too.good.crm.data.model.UserProfile
import too.good.crm.data.repository.PermissionRepository

/**
 * Loads the permissions when the app starts, the user logs in or switches the profile
 */
object PermissionInitializer {
    
    /**
     * Load the current profile and its permissions into the PermissionManager
     * 
     * @param fallback The profile to use if the server doesn't answer. Without a fallback,
     * nothing changes then.
     */
    suspend fun initialize(fallback: UserProfile? = null) {
        PermissionRepository.getInstance().refreshPermissions()
            .onSuccess { (profile, permissions) -> PermissionManager.initialize(profile, permissions) }
            .onFailure { fallback?.let { PermissionManager.initialize(it, emptyList()) } }
    }
    
    /**
     * Initialize permissions asynchronously
     * Should be called on app start if user is already logged in
     */
    fun initializeAsync() {
        CoroutineScope(Dispatchers.IO).launch { initialize() }
    }
}
