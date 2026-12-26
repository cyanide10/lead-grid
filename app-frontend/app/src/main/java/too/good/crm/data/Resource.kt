package too.good.crm.data

import android.util.Log
import kotlinx.coroutines.CancellationException
import retrofit2.HttpException
import too.good.crm.data.api.userMessage
import java.io.IOException

/**
 * A generic wrapper class around data request states
 * Following Android best practices for API response handling
 * 
 * Based on Google's Architecture recommendations:
 * https://developer.android.com/topic/architecture/data-layer
 */
sealed class Resource<T>(
    val data: T? = null,
    val message: String? = null
) {
    /**
     * Success state with data
     */
    class Success<T>(data: T) : Resource<T>(data)
    
    /**
     * Error state with message and optional partial data
     */
    class Error<T>(message: String, data: T? = null) : Resource<T>(data, message)
    
    /**
     * Loading state with optional cached data
     */
    class Loading<T>(data: T? = null) : Resource<T>(data)
}

/**
 * Network response wrapper
 * Used for more detailed error handling
 */
sealed class NetworkResult<T> {
    data class Success<T>(val data: T) : NetworkResult<T>()
    data class Error<T>(val message: String, val code: Int? = null) : NetworkResult<T>()
    data class Exception<T>(val exception: Throwable) : NetworkResult<T>()
}

/**
 * Handle both outcomes of a call. A failure comes as the text to show to the user:
 * [fallback] is for exceptions that have no text.
 */
inline fun <T, R> NetworkResult<T>.fold(
    onSuccess: (T) -> R,
    onFailure: (String) -> R,
    fallback: String = "Unknown error occurred"
): R = when (this) {
    is NetworkResult.Success -> onSuccess(data)
    is NetworkResult.Error -> onFailure(message)
    is NetworkResult.Exception -> onFailure(exception.message ?: fallback)
}

/**
 * Extension function to convert NetworkResult to Resource
 */
fun <T> NetworkResult<T>.toResource(): Resource<T> =
    fold(onSuccess = { Resource.Success(it) }, onFailure = { Resource.Error(it) })

/**
 * Function for safe API calls with automatic error handling
 * 
 * Usage:
 * ```
 * val result = safeApiCall {
 *     apiService.getCustomers()
 * }
 * ```
 */
suspend fun <T> safeApiCall(apiCall: suspend () -> T): NetworkResult<T> {
    return try {
        NetworkResult.Success(apiCall())
    } catch (e: CancellationException) {
        throw e
    } catch (e: HttpException) {
        // HTTP errors (4xx, 5xx)
        NetworkResult.Error(e.userMessage(), e.code())
    } catch (e: IOException) {
        NetworkResult.Error(e.userMessage())
    } catch (e: Exception) {
        NetworkResult.Exception(e)
    }
}

/**
 * The same for repositories that use Kotlin's Result. The message of the exception in a
 * failed Result is the text to show to the user.
 * 
 * @param tag Tag for the log
 * @param action What the call does, as in "fetch customers"
 * @param describe Gives the text for the user
 */
suspend fun <T> apiResult(
    tag: String,
    action: String,
    describe: (Exception) -> String = { it.userMessage("Failed to $action") },
    apiCall: suspend () -> T
): Result<T> {
    return try {
        Result.success(apiCall())
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        Log.e(tag, "Failed to $action", e)
        Result.failure(Exception(describe(e), e))
    }
}
