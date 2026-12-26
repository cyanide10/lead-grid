package too.good.crm.data.repository

import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import retrofit2.HttpException
import too.good.crm.data.NetworkResult
import too.good.crm.data.api.ApiClient
import too.good.crm.data.safeApiCall
import too.good.crm.data.model.DashboardStats
import too.good.crm.data.model.SalesFunnelResponse
import too.good.crm.data.model.RevenueByPeriodResponse
import too.good.crm.data.model.EmployeePerformanceResponse
import too.good.crm.data.model.TopPerformersResponse
import too.good.crm.data.model.QuickStats

/**
 * Dashboard Statistics Repository
 * Handles analytics and dashboard data operations
 */
class DashboardStatsRepository {
    private val apiService get() = ApiClient.analyticsApiService

    /**
     * Get the numbers for the dashboard
     * 
     * They don't come from analytics/dashboard-stats/, because that needs the permission
     * for analytics, which not everyone with a dashboard has.
     */
    suspend fun getDashboardStats(): NetworkResult<DashboardStats> = safeApiCall {
        coroutineScope {
            val customers = async { countCustomers() }
            val leads = async { ApiClient.leadApiService.getLeads(pageSize = 1).count }
            val deals = ApiClient.dealApiService.getDealStats()
            DashboardStats(
                totalLeads = leads.await(),
                totalDeals = deals.totalDeals,
                totalCustomers = customers.await(),
                totalRevenue = deals.wonValue,
                activeDealsValue = deals.openValue,
                wonDealsCount = deals.won,
                lostDealsCount = deals.lost,
                conversionRate = if (deals.totalDeals > 0) deals.won * 100.0 / deals.totalDeals else 0.0
            )
        }
    }
    
    /**
     * Employees without the permission for customers see 0
     */
    private suspend fun countCustomers(): Int = try {
        ApiClient.customerApiService.getCustomers(pageSize = 1).count
    } catch (e: HttpException) {
        0
    }
    
    /**
     * Get sales funnel data
     */
    suspend fun getSalesFunnel(
        startDate: String? = null,
        endDate: String? = null
    ): NetworkResult<SalesFunnelResponse> = safeApiCall {
        apiService.getSalesFunnel(startDate, endDate)
    }
    
    /**
     * Get revenue by period
     */
    suspend fun getRevenueByPeriod(
        period: String = "month",
        startDate: String? = null,
        endDate: String? = null
    ): NetworkResult<RevenueByPeriodResponse> = safeApiCall {
        apiService.getRevenueByPeriod(period, startDate, endDate)
    }
    
    /**
     * Get employee performance
     */
    suspend fun getEmployeePerformance(
        startDate: String? = null,
        endDate: String? = null,
        employeeId: Int? = null
    ): NetworkResult<EmployeePerformanceResponse> = safeApiCall {
        apiService.getEmployeePerformance(startDate, endDate, employeeId)
    }
    
    /**
     * Get top performers
     */
    suspend fun getTopPerformers(
        metric: String = "revenue",
        limit: Int = 10,
        startDate: String? = null,
        endDate: String? = null
    ): NetworkResult<TopPerformersResponse> = safeApiCall {
        apiService.getTopPerformers(metric, limit, startDate, endDate)
    }
    
    /**
     * Get quick stats for current user
     */
    suspend fun getQuickStats(): NetworkResult<QuickStats> = safeApiCall {
        apiService.getQuickStats()
    }
}
