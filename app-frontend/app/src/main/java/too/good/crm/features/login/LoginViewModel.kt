package too.good.crm.features.login

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import too.good.crm.data.repository.AuthRepository
import too.good.crm.data.rbac.PermissionInitializer
import too.good.crm.data.UserSession
import too.good.crm.data.api.NetworkUtils

sealed class LoginUiState {
    object Idle : LoginUiState()
    object Loading : LoginUiState()
    data class Success(val message: String) : LoginUiState()
    data class Error(val message: String) : LoginUiState()
}

class LoginViewModel(
    private val authRepository: AuthRepository,
    private val context: Context
) : ViewModel() {

    private val _uiState = MutableStateFlow<LoginUiState>(LoginUiState.Idle)
    val uiState: StateFlow<LoginUiState> = _uiState.asStateFlow()

    private val _username = MutableStateFlow("")
    val username: StateFlow<String> = _username.asStateFlow()

    private val _password = MutableStateFlow("")
    val password: StateFlow<String> = _password.asStateFlow()

    fun onUsernameChange(value: String) {
        _username.value = value
    }

    fun onPasswordChange(value: String) {
        _password.value = value
    }

    fun login(onSuccess: () -> Unit) {
        if (_username.value.isBlank() || _password.value.isBlank()) {
            _uiState.value = LoginUiState.Error("Please enter username and password")
            return
        }

        // Check network connectivity first
        if (!NetworkUtils.isNetworkAvailable(context)) {
            _uiState.value = LoginUiState.Error(
                "No internet connection.\n\n" +
                "Please check:\n" +
                "• WiFi or mobile data is enabled\n" +
                "• Device is connected to network\n" +
                "• Network has internet access"
            )
            return
        }

        viewModelScope.launch {
            _uiState.value = LoginUiState.Loading

            val result = authRepository.login(_username.value, _password.value)

            result.fold(
                onSuccess = { loginResponse ->
                    loginResponse.user.primaryProfile?.let { profile ->
                        UserSession.start(loginResponse.user, profile)
                        PermissionInitializer.initialize(fallback = profile)
                    }
                    _uiState.value = LoginUiState.Success("Login successful")
                    onSuccess()
                },
                onFailure = { error ->
                    android.util.Log.e("LoginViewModel", "Login failed: ${error.message}")
                    _uiState.value = LoginUiState.Error(error.message ?: "Login failed")
                }
            )
        }
    }

    fun clearError() {
        if (_uiState.value is LoginUiState.Error) {
            _uiState.value = LoginUiState.Idle
        }
    }
}
