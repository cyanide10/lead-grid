package too.good.crm.data.repository

import android.content.Context
import android.content.SharedPreferences
import too.good.crm.data.api.ApiClient
import too.good.crm.data.api.SelectRoleRequest
import too.good.crm.data.apiResult
import too.good.crm.data.model.User
import too.good.crm.data.model.UserProfile

class ProfileRepository(private val context: Context) {
    private val apiService get() = ApiClient.roleSelectionApiService
    private val prefs: SharedPreferences =
        context.getSharedPreferences("crm_prefs", Context.MODE_PRIVATE)

    companion object {
        private const val TAG = "ProfileRepository"
        private const val KEY_ACTIVE_PROFILE_ID = "active_profile_id"
    }

    /**
     * Get all profiles that the current user can switch to
     */
    suspend fun getAvailableProfiles(): Result<List<UserProfile>> = apiResult(TAG, "get profiles") {
        apiService.getAvailableRoles().profiles.filter(::isUsable)
    }
    
    /**
     * The same, from the user object. Can be used as a fallback.
     */
    suspend fun getProfilesFromUser(): Result<List<UserProfile>> {
        return AuthRepository(context).refreshUser().map { it.profiles.orEmpty().filter(::isUsable) }
    }

    /**
     * Employee profiles need an organization: a vendor assigns it
     */
    private fun isUsable(profile: UserProfile) =
        profile.profileType != "employee" || profile.organization != null

    /**
     * Switch to a different profile/role
     */
    suspend fun switchProfile(profileId: Int): Result<User> = apiResult(TAG, "switch profile") {
        apiService.selectRole(SelectRoleRequest(profileId)).user.also {
            saveActiveProfileId(profileId)
        }
    }

    /**
     * Get current active profile
     */
    suspend fun getCurrentProfile(): Result<UserProfile> = apiResult(TAG, "get current profile") {
        apiService.getCurrentRole().profile.also { saveActiveProfileId(it.id) }
    }

    /**
     * Get saved active profile ID from preferences
     */
    fun getSavedActiveProfileId(): Int? {
        return prefs.getInt(KEY_ACTIVE_PROFILE_ID, -1).takeIf { it != -1 }
    }

    /**
     * Save active profile ID to preferences
     */
    private fun saveActiveProfileId(profileId: Int) {
        prefs.edit().putInt(KEY_ACTIVE_PROFILE_ID, profileId).apply()
    }
}
