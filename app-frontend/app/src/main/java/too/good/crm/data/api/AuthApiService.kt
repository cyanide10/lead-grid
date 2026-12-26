package too.good.crm.data.api

import retrofit2.http.*
import too.good.crm.data.model.*

interface AuthApiService {

    @POST("auth/login/")
    suspend fun login(
        @Body request: LoginRequest
    ): LoginResponse

    @POST("users/")
    suspend fun register(
        @Body request: RegisterRequest
    ): RegisterResponse

    @POST("auth/logout/")
    suspend fun logout(): LogoutResponse

    @GET("users/me/")
    suspend fun getCurrentUser(): User

    @POST("auth/change-password/")
    suspend fun changePassword(
        @Body request: ChangePasswordRequest
    ): MessageResponse
    
    @PATCH("users/update_profile/")
    suspend fun updateProfile(
        @Body updates: Map<String, @JvmSuppressWildcards Any>
    ): User
}

