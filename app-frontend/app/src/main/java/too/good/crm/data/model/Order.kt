package too.good.crm.data.model

import com.google.gson.annotations.JsonAdapter
import com.google.gson.annotations.SerializedName
import too.good.crm.data.api.IdAdapter

/**
 * Order Model
 * Represents an order in the system
 * Backend: /api/orders/
 */
data class Order(
    @SerializedName("id") val id: Int,
    @SerializedName("order_number") val orderNumber: String,
    @SerializedName("title") val title: String,
    @SerializedName("description") val description: String? = null,
    @SerializedName("order_type") val orderType: String, // See OrderType
    @SerializedName("status") val status: String, // See OrderStatus
    @SerializedName("order_date") val orderDate: String,
    @SerializedName("expected_delivery") val expectedDelivery: String? = null,
    @SerializedName("actual_delivery") val actualDelivery: String? = null,
    @SerializedName("total_amount") val totalAmount: String,
    @SerializedName("notes") val notes: String? = null,
    
    // Foreign keys
    @SerializedName("vendor") @JsonAdapter(IdAdapter::class) val vendorId: Int? = null,
    @SerializedName("vendor_name") val vendorName: String? = null,
    @SerializedName("customer") @JsonAdapter(IdAdapter::class) val customerId: Int? = null,
    @SerializedName("customer_name") val customerName: String? = null,
    @SerializedName("assigned_to") @JsonAdapter(IdAdapter::class) val assignedToId: Int? = null,
    @SerializedName("assigned_to_name") val assignedToName: String? = null,
    @SerializedName("organization") val organizationId: Int? = null, // Not in lists
    
    // Timestamps
    @SerializedName("created_at") val createdAt: String,
    @SerializedName("updated_at") val updatedAt: String,
    
    // Additional fields
    @SerializedName("created_by") @JsonAdapter(IdAdapter::class) val createdById: Int? = null,
    @SerializedName("created_by_name") val createdByName: String? = null,
    
    // Items (not in lists)
    @SerializedName("items") val items: List<OrderItem>? = null
)

/**
 * Order Item Model
 * Represents items within an order
 */
data class OrderItem(
    @SerializedName("id") val id: Int,
    @SerializedName("product_name") val productName: String,
    @SerializedName("description") val description: String? = null,
    @SerializedName("quantity") val quantity: Int,
    @SerializedName("unit_price") val unitPrice: String,
    @SerializedName("total_price") val totalPrice: String,
    @SerializedName("created_at") val createdAt: String,
    @SerializedName("updated_at") val updatedAt: String
)

/**
 * Order Statistics
 * Backend: /api/orders/stats/
 */
data class OrderStats(
    @SerializedName("total") val total: Int,
    @SerializedName("total_revenue") val totalRevenue: Double,
    @SerializedName("by_status") val byStatus: OrderStatusBreakdown,
    @SerializedName("by_type") val byType: OrderTypeBreakdown
)

/**
 * Number of orders per status
 */
data class OrderStatusBreakdown(
    @SerializedName("draft") val draft: Int,
    @SerializedName("pending") val pending: Int,
    @SerializedName("approved") val approved: Int,
    @SerializedName("in_progress") val inProgress: Int,
    @SerializedName("completed") val completed: Int,
    @SerializedName("cancelled") val cancelled: Int
)

/**
 * Number of orders per type
 */
data class OrderTypeBreakdown(
    @SerializedName("purchase") val purchase: Int,
    @SerializedName("service") val service: Int,
    @SerializedName("subscription") val subscription: Int,
    @SerializedName("maintenance") val maintenance: Int
)

/**
 * Paginated Order Response
 * Backend returns paginated results
 */
data class OrderListResponse(
    @SerializedName("count") val count: Int,
    @SerializedName("next") val next: String? = null,
    @SerializedName("previous") val previous: String? = null,
    @SerializedName("results") val results: List<Order>
)

/**
 * Create Order Request
 * Used when creating a new order
 */
data class CreateOrderRequest(
    @SerializedName("title") val title: String,
    @SerializedName("description") val description: String? = null,
    @SerializedName("order_type") val orderType: String,
    @SerializedName("order_date") val orderDate: String,
    @SerializedName("expected_delivery") val expectedDelivery: String? = null,
    @SerializedName("vendor") val vendorId: Int? = null,
    @SerializedName("customer") val customerId: Int? = null,
    @SerializedName("assigned_to") val assignedToId: Int? = null,
    @SerializedName("notes") val notes: String? = null,
    @SerializedName("items") val items: List<CreateOrderItemRequest>? = null
)

/**
 * Create Order Item Request
 */
data class CreateOrderItemRequest(
    @SerializedName("product_name") val productName: String,
    @SerializedName("description") val description: String? = null,
    @SerializedName("quantity") val quantity: Int,
    @SerializedName("unit_price") val unitPrice: String
)

/**
 * Update Order Request
 * Used when updating an existing order
 */
data class UpdateOrderRequest(
    @SerializedName("title") val title: String? = null,
    @SerializedName("description") val description: String? = null,
    @SerializedName("status") val status: String? = null,
    @SerializedName("order_date") val orderDate: String? = null,
    @SerializedName("expected_delivery") val expectedDelivery: String? = null,
    @SerializedName("notes") val notes: String? = null
)

/**
 * Order Status Enum
 * For type-safe status handling
 */
enum class OrderStatus(val value: String, val displayName: String) {
    DRAFT("draft", "Draft"),
    PENDING("pending", "Pending"),
    APPROVED("approved", "Approved"),
    IN_PROGRESS("in_progress", "In Progress"),
    COMPLETED("completed", "Completed"),
    CANCELLED("cancelled", "Cancelled");
    
    companion object {
        fun fromValue(value: String): OrderStatus? {
            return values().find { it.value == value }
        }
    }
}

/**
 * Order Type Enum
 */
enum class OrderType(val value: String, val displayName: String) {
    PURCHASE("purchase", "Purchase"),
    SERVICE("service", "Service"),
    SUBSCRIPTION("subscription", "Subscription"),
    MAINTENANCE("maintenance", "Maintenance");
    
    companion object {
        fun fromValue(value: String): OrderType? {
            return values().find { it.value == value }
        }
    }
}
