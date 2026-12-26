package too.good.crm.data.api

import android.content.Context
import android.util.Log
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import too.good.crm.BuildConfig
import too.good.crm.data.BackendUrlManager
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.TimeUnit

/**
 * Retrofit API Client for CRM Backend
 * Supports runtime URL configuration via BackendUrlManager
 * 
 * Change backend URL at runtime without rebuilding:
 * Use BackendUrlManager.setBackendUrl(context, "http://YOUR_IP:8000/api/")
 * Then call ApiClient.rebuildRetrofit() to apply changes.
 * 
 * Get a service anew for each call instead of keeping it: after a change of the URL, the
 * old one still uses the old URL.
 */
object ApiClient {
    private const val TAG = "ApiClient"

    private var appContext: Context? = null
    private var retrofitInstance: Retrofit? = null
    private var currentBaseUrl: String? = null
    private var authToken: String? = null
    
    // The services of retrofitInstance
    private val services = ConcurrentHashMap<Class<*>, Any>()

    /**
     * Initialize ApiClient with app context (call once in MainActivity)
     */
    fun initialize(context: Context) {
        appContext = context.applicationContext
        rebuildRetrofit()
    }

    /**
     * Get current BASE_URL (runtime or BuildConfig default)
     */
    fun getBaseUrl(): String {
        return appContext?.let { BackendUrlManager.getBackendUrl(it) } 
            ?: BuildConfig.BACKEND_URL
    }

    /**
     * Rebuild Retrofit instance when URL changes
     */
    @Synchronized
    fun rebuildRetrofit() {
        val newBaseUrl = getBaseUrl()
        if (currentBaseUrl != newBaseUrl) {
            retrofitInstance = createRetrofit(newBaseUrl)
            currentBaseUrl = newBaseUrl
            services.clear()
            Log.d(TAG, "Retrofit rebuilt with URL: $newBaseUrl")
        }
    }

    /**
     * Create Retrofit instance with given base URL
     */
    private fun createRetrofit(baseUrl: String): Retrofit {
        return Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(okHttpClient)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
    }

    /**
     * Set the authentication token for API requests. An empty one means signed out.
     */
    fun setAuthToken(token: String) {
        authToken = token.ifBlank { null }
    }
    
    /**
     * Get the current authentication token
     */
    fun getAuthToken(): String? {
        return authToken
    }

    // In release builds nothing is logged, in debug builds everything but passwords and tokens
    private val headersLogging = loggingInterceptor(HttpLoggingInterceptor.Level.HEADERS)
    private val bodyLogging = loggingInterceptor(HttpLoggingInterceptor.Level.BODY)
    
    private fun loggingInterceptor(level: HttpLoggingInterceptor.Level) = HttpLoggingInterceptor().apply {
        this.level = if (BuildConfig.DEBUG) level else HttpLoggingInterceptor.Level.NONE
        redactHeader("Authorization")
    }
    
    private val logging = Interceptor { chain ->
        val logger = if (hasSecrets(chain.request())) headersLogging else bodyLogging
        logger.intercept(chain)
    }
    
    /**
     * Is there a password or a token in the request or its answer?
     */
    private fun hasSecrets(request: Request): Boolean {
        val path = request.url.encodedPath
        return isPublic(request) || path.endsWith("/auth/change-password/") || path.endsWith("/employees/invite/") ||
            "/telegram/" in path
    }
    
    /**
     * Login and registration. They would fail with a token that is no longer valid.
     */
    private fun isPublic(request: Request): Boolean {
        val path = request.url.encodedPath
        return request.method == "POST" && (path.endsWith("/auth/login/") || path.endsWith("/api/users/"))
    }
    
    private val authentication = Interceptor { chain ->
        val request = chain.request()
        val token = authToken
        if (isPublic(request) || token == null) {
            chain.proceed(request)
        } else {
            chain.proceed(request.newBuilder().header("Authorization", "Token $token").build())
        }
    }

    private val okHttpClient by lazy {
        OkHttpClient.Builder()
            .addInterceptor(logging)
            .addInterceptor(authentication)
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(15, TimeUnit.SECONDS)
            .writeTimeout(15, TimeUnit.SECONDS)
            .retryOnConnectionFailure(true)
            .build()
    }

    /**
     * Get the service for an API interface, for the current URL
     */
    @Synchronized
    private fun <T : Any> service(api: Class<T>): T {
        rebuildRetrofit()
        val service = services.getOrPut(api) { retrofitInstance!!.create(api) }
        return api.cast(service)!!
    }

    val issueApiService get() = service(IssueApiService::class.java)
    val authApiService get() = service(AuthApiService::class.java)
    val customerApiService get() = service(CustomerApiService::class.java)
    val roleSelectionApiService get() = service(RoleSelectionApiService::class.java)
    val userContextApiService get() = service(UserContextApiService::class.java)
    val analyticsApiService get() = service(AnalyticsApiService::class.java)
    val employeeApiService get() = service(EmployeeApiService::class.java)
    val leadApiService get() = service(LeadApiService::class.java)
    val dealApiService get() = service(DealApiService::class.java)
    val messageApiService get() = service(MessageApiService::class.java)
    val activityApiService get() = service(ActivityApiService::class.java)
    val videoApiService get() = service(VideoApiService::class.java)
    val telegramApiService get() = service(TelegramApiService::class.java)
    val organizationApiService get() = service(OrganizationApiService::class.java)
    val vendorApiService get() = service(VendorApiService::class.java)
    val orderApiService get() = service(OrderApiService::class.java)
    val geminiApiService get() = service(GeminiApiService::class.java)
}
