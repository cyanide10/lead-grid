package too.good.crm.features.profile

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import too.good.crm.data.UserSession
import too.good.crm.data.model.UserProfile
import too.good.crm.data.model.primary
import too.good.crm.data.repository.ProfileRepository
import too.good.crm.data.rbac.PermissionInitializer
import android.content.Context

/**
 * UI State for Profile Management
 * Following Kotlin best practices:
 * - Data class for automatic equals(), hashCode(), toString()
 * - Val for immutability (thread-safe)
 * - Descriptive property names
 */
data class ProfileUiState(
    val profiles: List<UserProfile> = emptyList(),
    val activeProfile: UserProfile? = null,
    val isLoading: Boolean = false,
    val error: String? = null,
    val isSwitching: Boolean = false
)

class ProfileViewModel(context: Context) : ViewModel() {
    private val repository = ProfileRepository(context)
    
    private val _uiState = MutableStateFlow(ProfileUiState())
    val uiState: StateFlow<ProfileUiState> = _uiState.asStateFlow()

    // Don't auto-load on init - let screens control when to load
    // This prevents unnecessary API calls if user is not logged in

    /**
     * Load all available profiles for current user
     * Filters employee profiles to only show those with an organization
     * Falls back to getting profiles from user object if role selection API fails
     */
    fun loadProfiles() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, error = null)
            
            // Try role selection API first
            val profiles = repository.getAvailableProfiles()
            profiles.recoverCatching { repository.getProfilesFromUser().getOrThrow() }
                .onSuccess {
                    _uiState.value = _uiState.value.copy(
                        profiles = it,
                        activeProfile = it.primary(),
                        isLoading = false
                    )
                }
                .onFailure {
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        error = profiles.exceptionOrNull()?.message ?: "Failed to load profiles"
                    )
                }
        }
    }

    /**
     * Switch to a different profile/role
     * 
     * The profile is shown as active at once, and the old one again if the server refuses
     * (see [ProfileUiState.error]). The session and the permissions change with it.
     * 
     * @param onSuccess Called when the new profile is in use
     */
    fun switchProfile(profileId: Int, onSuccess: () -> Unit) {
        viewModelScope.launch {
            val previousState = _uiState.value
            _uiState.value = previousState.copy(
                activeProfile = previousState.profiles.find { it.id == profileId } ?: previousState.activeProfile,
                isSwitching = true,
                error = null
            )
            
            repository.switchProfile(profileId)
                .onSuccess { user ->
                    val profiles = user.profiles.orEmpty()
                    val activeProfile = profiles.find { it.id == profileId } ?: profiles.primary()
                    if (activeProfile != null) {
                        UserSession.start(user, activeProfile)
                        PermissionInitializer.initialize(fallback = activeProfile)
                    }
                    
                    _uiState.value = _uiState.value.copy(
                        profiles = profiles,
                        activeProfile = activeProfile,
                        isSwitching = false,
                        error = null
                    )
                    onSuccess()
                }
                .onFailure { error ->
                    _uiState.value = previousState.copy(
                        isSwitching = false,
                        error = error.message ?: "Failed to switch profile"
                    )
                }
        }
    }

    /**
     * Refresh profiles
     */
    fun refreshProfiles() {
        loadProfiles()
    }

    /**
     * Get employee profiles (only those with organization)
     */
    fun getEmployeeProfiles(): List<UserProfile> {
        return _uiState.value.profiles.filter { 
            it.profileType == "employee" && it.organization != null
        }
    }

    /**
     * Get vendor profiles
     */
    fun getVendorProfiles(): List<UserProfile> {
        return _uiState.value.profiles.filter { 
            it.profileType == "vendor"
        }
    }

    /**
     * Get customer profiles
     */
    fun getCustomerProfiles(): List<UserProfile> {
        return _uiState.value.profiles.filter { 
            it.profileType == "customer"
        }
    }
}

