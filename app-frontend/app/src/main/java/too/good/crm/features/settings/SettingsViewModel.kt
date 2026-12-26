package too.good.crm.features.settings

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import too.good.crm.data.model.User
import too.good.crm.data.repository.UserRepository

/**
 * ViewModel for Settings Screen
 * Manages user profile data and password changes
 */
class SettingsViewModel : ViewModel() {
    
    private val userRepository = UserRepository()
    
    private val _uiState = MutableStateFlow<SettingsUiState>(SettingsUiState.Loading)
    val uiState: StateFlow<SettingsUiState> = _uiState.asStateFlow()
    
    private val _passwordChangeState = MutableStateFlow<PasswordChangeState>(PasswordChangeState.Idle)
    val passwordChangeState: StateFlow<PasswordChangeState> = _passwordChangeState.asStateFlow()
    
    init {
        loadUserProfile()
    }
    
    /**
     * Load user profile from API
     */
    fun loadUserProfile() {
        viewModelScope.launch {
            _uiState.value = SettingsUiState.Loading
            _uiState.value = userRepository.getCurrentUser().fold(
                onSuccess = { SettingsUiState.Success(it) },
                onFailure = { SettingsUiState.Error(it.message ?: "Failed to load profile") }
            )
        }
    }
    
    /**
     * Change user password
     */
    fun changePassword(currentPassword: String, newPassword: String, confirmPassword: String) {
        val problem = when {
            currentPassword.isEmpty() -> "Current password is required"
            newPassword.isEmpty() -> "New password is required"
            newPassword.length < 6 -> "Password must be at least 6 characters"
            newPassword != confirmPassword -> "Passwords don't match"
            currentPassword == newPassword -> "New password must be different from current password"
            else -> null
        }
        if (problem != null) {
            _passwordChangeState.value = PasswordChangeState.Error(problem)
            return
        }
        
        viewModelScope.launch {
            _passwordChangeState.value = PasswordChangeState.Loading
            _passwordChangeState.value = userRepository.changePassword(currentPassword, newPassword).fold(
                onSuccess = { PasswordChangeState.Success(it) },
                onFailure = { PasswordChangeState.Error(it.message ?: "Failed to change password") }
            )
        }
    }
    
    /**
     * Reset password change state
     */
    fun resetPasswordChangeState() {
        _passwordChangeState.value = PasswordChangeState.Idle
    }
    
    /**
     * Retry loading user profile
     */
    fun retry() {
        loadUserProfile()
    }
}

/**
 * UI State for Settings Screen
 */
sealed class SettingsUiState {
    object Loading : SettingsUiState()
    data class Success(val user: User) : SettingsUiState()
    data class Error(val message: String) : SettingsUiState()
}

/**
 * State for password change operation
 */
sealed class PasswordChangeState {
    object Idle : PasswordChangeState()
    object Loading : PasswordChangeState()
    data class Success(val message: String) : PasswordChangeState()
    data class Error(val message: String) : PasswordChangeState()
}

