package too.good.crm.data.model

import com.google.gson.annotations.SerializedName

// Login Request/Response
data class LoginRequest(
    @SerializedName("username")
    val username: String,
    @SerializedName("password")
    val password: String
)

data class LoginResponse(
    @SerializedName("token")
    val token: String,
    @SerializedName("user")
    val user: User,
    @SerializedName("access")
    val accessToken: String? = null,
    @SerializedName("refresh")
    val refreshToken: String? = null
)

// Register Request/Response
data class RegisterRequest(
    @SerializedName("username")
    val username: String,
    @SerializedName("email")
    val email: String,
    @SerializedName("password")
    val password: String,
    @SerializedName("password_confirm")
    val passwordConfirm: String,  // Required by backend
    @SerializedName("first_name")
    val firstName: String,
    @SerializedName("last_name")
    val lastName: String,
    @SerializedName("phone")
    val phone: String? = null  // Backend uses 'phone' not 'phone_number'
)

data class RegisterResponse(
    @SerializedName("token")
    val token: String,
    @SerializedName("user")
    val user: User,
    @SerializedName("message")
    val message: String? = null
)

// Logout Response
data class LogoutResponse(
    @SerializedName("message")
    val message: String
)

// Change Password Request
data class ChangePasswordRequest(
    @SerializedName("old_password")
    val oldPassword: String,
    @SerializedName("new_password")
    val newPassword: String,
    @SerializedName("new_password_confirm") val newPasswordConfirm: String
)

// Generic Message Response
data class MessageResponse(
    @SerializedName("message")
    val message: String,
    @SerializedName("status")
    val status: String? = null
)

// User Model
data class User(
    @SerializedName("id")
    val id: Int,
    @SerializedName("username")
    val username: String,
    @SerializedName("email")
    val email: String,
    @SerializedName("first_name")
    val firstName: String,
    @SerializedName("last_name")
    val lastName: String,
    @SerializedName("phone")
    val phone: String? = null,
    @SerializedName("title")
    val title: String? = null,
    @SerializedName("department")
    val department: String? = null,
    @SerializedName("bio")
    val bio: String? = null,
    @SerializedName("location")
    val location: String? = null,
    @SerializedName("timezone")
    val timezone: String? = null,
    @SerializedName("language")
    val language: String? = null,
    @SerializedName("profile_image")
    val profileImage: String? = null,
    @SerializedName("is_active")
    val isActive: Boolean = true,
    @SerializedName("profiles")
    val profiles: List<UserProfile>? = null
) {
    /**
     * The profile in use
     */
    val primaryProfile: UserProfile?
        get() = profiles?.primary()
}

// Organization Model (full version)
data class Organization(
    @SerializedName("id")
    val id: Int,
    @SerializedName("name")
    val name: String,
    @SerializedName("code")
    val code: String? = null,
    @SerializedName("industry")
    val industry: String? = null,
    @SerializedName("website")
    val website: String? = null,
    @SerializedName("email")
    val email: String? = null,
    @SerializedName("phone")
    val phone: String? = null,
    @SerializedName("address")
    val address: String? = null,
    @SerializedName("city")
    val city: String? = null,
    @SerializedName("state")
    val state: String? = null,
    @SerializedName("zip_code")
    val zipCode: String? = null,
    @SerializedName("country")
    val country: String? = null,
    @SerializedName("status")
    val status: String? = null,
    @SerializedName("created_at")
    val createdAt: String? = null,
    @SerializedName("updated_at")
    val updatedAt: String? = null
)

// Paginated Organization List Response
data class OrganizationListResponse(
    @SerializedName("count")
    val count: Int,
    @SerializedName("next")
    val next: String?,
    @SerializedName("previous")
    val previous: String?,
    @SerializedName("results")
    val results: List<Organization>
)

// Simple version for dropdowns (type alias)
typealias OrganizationSimple = Organization

// Role Model (for employee profiles)
data class ProfileRole(
    @SerializedName("id")
    val id: Int,
    @SerializedName("name")
    val name: String
)

// User Profile Model
data class UserProfile(
    @SerializedName("id")
    val id: Int,
    @SerializedName("profile_type")
    val profileType: String, // "customer", "employee", "vendor"
    @SerializedName("organization")
    val organization: Organization? = null, // Independent customers have none
    @SerializedName("organization_name")
    val organizationName: String? = null,
    @SerializedName("roles")
    val roles: List<ProfileRole>? = null,
    @SerializedName("is_primary")
    val isPrimary: Boolean = false,
    @SerializedName("profile_type_display")
    val profileTypeDisplay: String? = null
) {
    val organizationId: Int?
        get() = organization?.id
}

/**
 * The profile in use, or the first one if none is marked
 */
fun List<UserProfile>.primary(): UserProfile? = find { it.isPrimary } ?: firstOrNull()
