package too.good.crm.data.repository

import android.content.Context
import android.content.SharedPreferences
import retrofit2.HttpException
import too.good.crm.data.api.ApiClient
import too.good.crm.data.api.serverMessage
import too.good.crm.data.api.userMessage
import too.good.crm.data.apiResult
import too.good.crm.data.model.*
import too.good.crm.data.rbac.PermissionManager
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException

class AuthRepository(context: Context) {

    private val apiService get() = ApiClient.authApiService
    private val prefs: SharedPreferences =
        context.getSharedPreferences("crm_prefs", Context.MODE_PRIVATE)

    companion object {
        private const val TAG = "AuthRepository"
        private const val KEY_AUTH_TOKEN = "auth_token"
        private const val KEY_USER_ID = "user_id"
        private const val KEY_USERNAME = "username"
        private const val KEY_EMAIL = "email"
        private const val KEY_FIRST_NAME = "first_name"
        private const val KEY_LAST_NAME = "last_name"
    }

    suspend fun login(username: String, password: String): Result<LoginResponse> =
        apiResult(TAG, "log in", ::describeLoginError) {
            apiService.login(LoginRequest(username, password)).also {
                startSession(it.token, it.user)
            }
        }

    suspend fun register(
        username: String,
        email: String,
        password: String,
        passwordConfirm: String,
        firstName: String,
        lastName: String,
        phoneNumber: String? = null
    ): Result<RegisterResponse> = apiResult(TAG, "register") {
        val request = RegisterRequest(username, email, password, passwordConfirm, firstName, lastName, phoneNumber)
        apiService.register(request).also {
            startSession(it.token, it.user)
        }
    }

    /**
     * Log out here, even if the server can't be reached
     */
    suspend fun logout(): Result<LogoutResponse> {
        val result = apiResult(TAG, "log out") { apiService.logout() }
        clearAuthData()
        return Result.success(result.getOrDefault(LogoutResponse("Logged out locally")))
    }

    /**
     * Get the user from the server, and keep it
     */
    suspend fun refreshUser(): Result<User> = apiResult(TAG, "get user") {
        apiService.getCurrentUser().also { saveUserInfo(it) }
    }

    fun isLoggedIn(): Boolean {
        return getAuthToken() != null
    }

    fun getAuthToken(): String? {
        return prefs.getString(KEY_AUTH_TOKEN, null)
    }

    fun getUserId(): Int {
        return prefs.getInt(KEY_USER_ID, -1)
    }

    fun getUsername(): String? {
        return prefs.getString(KEY_USERNAME, null)
    }

    private fun startSession(token: String, user: User) {
        prefs.edit().putString(KEY_AUTH_TOKEN, token).apply()
        ApiClient.setAuthToken(token)
        saveUserInfo(user)
    }

    private fun saveUserInfo(user: User) {
        prefs.edit().apply {
            putInt(KEY_USER_ID, user.id)
            putString(KEY_USERNAME, user.username)
            putString(KEY_EMAIL, user.email)
            putString(KEY_FIRST_NAME, user.firstName)
            putString(KEY_LAST_NAME, user.lastName)
            apply()
        }
    }

    private fun clearAuthData() {
        prefs.edit().clear().apply()
        ApiClient.setAuthToken("")
        PermissionManager.clear()
    }

    fun initializeSession() {
        // Load token from preferences and set it in ApiClient
        getAuthToken()?.let { token ->
            ApiClient.setAuthToken(token)
        }
    }

    private fun describeLoginError(error: Exception): String {
        val address = ApiClient.getBaseUrl()
        return when (error) {
            is HttpException -> when (error.code()) {
                400, 401 -> error.serverMessage() ?: "Invalid username or password"
                403 -> "Access denied"
                404 -> "Server endpoint not found"
                in 500..599 -> "Server error. Please try again later"
                else -> error.userMessage()
            }
            is ConnectException, is UnknownHostException ->
                "Cannot connect to the server at $address\n\n" +
                "Please check:\n" +
                "• The address is correct\n" +
                "• The server is running\n" +
                "• Internet/WiFi connection is active"
            is SocketTimeoutException ->
                "The server at $address didn't answer in time.\n\n" +
                "Please check that the address is correct and the server is running, then try again."
            else -> error.userMessage("Login failed")
        }
    }
}
