package too.good.crm.data.api

import com.google.gson.JsonElement
import com.google.gson.JsonObject
import com.google.gson.JsonParseException
import com.google.gson.JsonParser
import retrofit2.HttpException
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import javax.net.ssl.SSLException

// Titles that say nothing to the user. What went wrong is in the details, if anywhere.
private val NOT_HELPFUL = setOf("An error occurred", "Validation Error", "Bad Request", "Not Found")

/**
 * What to tell the user about a failed call: the server's reason if it gave one.
 * 
 * @param fallback For errors that have no text at all
 */
fun Throwable.userMessage(fallback: String = "Unknown error occurred"): String = when (this) {
    is HttpException -> serverMessage() ?: "HTTP ${code()}: ${message()}"
    is UnknownHostException -> "Cannot reach server. Please check your internet connection."
    is SocketTimeoutException -> "Connection timeout. Please check your network and try again."
    is ConnectException -> "Cannot connect to server. Please ensure you have internet connection."
    is SSLException -> "Secure connection error. Please check your network settings."
    is JsonParseException -> "Data format error. Please try again or contact support."
    is IOException -> "Network error. Please try again."
    else -> message ?: fallback
}

/**
 * The reason the server gave for refusing a request, or null if it gave none
 */
fun HttpException.serverMessage(): String? {
    // peek: the body can be read only once
    val body = response()?.errorBody()?.source()?.peek()?.readUtf8() ?: return null
    return parseServerMessage(body)
}

/**
 * Finds the reason in an error answer. Most have the form
 * {"error": "Title", "details": {"field": ["What is wrong"]}, "status_code": 400}
 */
internal fun parseServerMessage(body: String): String? {
    val answer = try {
        JsonParser.parseString(body)
    } catch (e: JsonParseException) {
        return null // For example an HTML page
    }
    if (answer !is JsonObject) return firstText(answer)
    
    return firstText(answer["details"])
        ?: listOf("error", "detail", "message")
            .firstNotNullOfOrNull { firstText(answer[it]) }
            ?.takeUnless { it in NOT_HELPFUL }
}

private fun firstText(json: JsonElement?): String? = when {
    json == null || json.isJsonNull -> null
    json.isJsonPrimitive -> json.asJsonPrimitive.takeIf { it.isString }?.asString?.ifBlank { null }
    json.isJsonArray -> json.asJsonArray.firstNotNullOfOrNull(::firstText)
    else -> json.asJsonObject.entrySet().firstNotNullOfOrNull { (field, value) ->
        firstText(value)?.let { withField(field, it) }
    }
}

/**
 * "This field is required." needs the name of the field
 */
private fun withField(field: String, message: String): String {
    val needsName = message.startsWith("This field") || message.startsWith("This value")
    if (!needsName || field == "non_field_errors") return message
    return "${field.replaceFirstChar(Char::uppercase).replace('_', ' ')}: $message"
}
