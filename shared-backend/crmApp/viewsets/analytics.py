"""
Analytics ViewSet
Provides analytics and reporting endpoints for dashboard statistics
"""

from datetime import timedelta

from django.db.models import Avg, Count, Q, Sum
from django.db.models.functions import TruncDay, TruncMonth, TruncQuarter, TruncWeek, TruncYear
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from crmApp.models import Activity, Customer, Deal, Employee, Lead, PipelineStage
from crmApp.serializers import ActivitySerializer
from crmApp.utils.queries import customers_in
from crmApp.viewsets.mixins import PermissionCheckMixin

PERIODS = {
    'day': TruncDay,
    'week': TruncWeek,
    'month': TruncMonth,
    'quarter': TruncQuarter,
    'year': TruncYear,
}

# What the top performers can be sorted by
METRICS = {
    'revenue': 'total_revenue',
    'deals': 'won_deals',
    'leads': 'converted_leads',
    'conversion': 'conversion_rate',
}

WON = Q(is_won=True)
LOST = Q(is_lost=True)


class AnalyticsParametersSerializer(serializers.Serializer):
    """The query parameters. By default, start_date and end_date are the last 30 days."""
    start_date = serializers.DateTimeField(default=lambda: timezone.now() - timedelta(days=30))
    end_date = serializers.DateTimeField(default=timezone.now)
    period = serializers.ChoiceField(choices=list(PERIODS), default='month')
    metric = serializers.ChoiceField(choices=list(METRICS), default='revenue')
    limit = serializers.IntegerField(min_value=1, default=10)
    employee_id = serializers.IntegerField(required=False)


def _percentage(part, total):
    return round(part / total * 100, 2) if total else 0


class AnalyticsViewSet(PermissionCheckMixin, viewsets.ViewSet):
    """
    Statistics about the user's organization, for vendors and for
    employees with the permission analytics:read.
    """
    permission_classes = [IsAuthenticated]
    
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.organization = self.get_organization_from_request(request)
        self.check_permission(request, 'analytics', 'read', self.organization)
        
        parameters = AnalyticsParametersSerializer(data=request.query_params)
        parameters.is_valid(raise_exception=True)
        self.parameters = parameters.validated_data
        self.dates = (self.parameters['start_date'], self.parameters['end_date'])
    
    @action(detail=False, methods=['get'], url_path='dashboard-stats')
    def dashboard_stats(self, request):
        """
        Get comprehensive dashboard statistics. The dates only limit the recent activities.
        GET /api/analytics/dashboard-stats/
        """
        totals = self._get_totals()
        activities = Activity.objects.filter(
            organization=self.organization,
            created_at__range=self.dates
        ).order_by('-created_at')[:10]
        return Response({
            'total_leads': totals['leads'],
            'total_deals': totals['deals'],
            'total_customers': totals['customers'],
            'total_revenue': totals['revenue'],
            'active_deals_value': totals['active_deals_value'],
            'won_deals_count': totals['won_deals'],
            'lost_deals_count': totals['lost_deals'],
            'conversion_rate': _percentage(totals['won_deals'], totals['deals']),
            'recent_activities': ActivitySerializer(activities, many=True).data
        })
    
    @action(detail=False, methods=['get'])
    def dashboard(self, request):
        """
        The same as dashboard-stats, under the name that the web app has
        GET /api/analytics/dashboard/
        """
        return self.dashboard_stats(request)
    
    @action(detail=False, methods=['get'])
    def quick_stats(self, request):
        """
        Get the totals of the organization
        GET /api/analytics/quick_stats/
        """
        totals = self._get_totals()
        return Response({
            'total_customers': totals['customers'],
            'total_leads': totals['leads'],
            'total_deals': totals['deals'],
            'active_deals': totals['active_deals'],
            'won_deals': totals['won_deals'],
            'total_revenue': totals['revenue']
        })
    
    def _get_totals(self):
        deals = Deal.objects.filter(organization=self.organization).aggregate(
            deals=Count('pk'),
            won_deals=Count('pk', filter=WON),
            lost_deals=Count('pk', filter=LOST),
            active_deals=Count('pk', filter=~WON & ~LOST),
            active_deals_value=Sum('value', filter=~WON & ~LOST),
            revenue=Sum('value', filter=WON)
        )
        return {
            **deals,
            'active_deals_value': float(deals['active_deals_value'] or 0),
            'revenue': float(deals['revenue'] or 0),
            'customers': Customer.objects.filter(customers_in([self.organization.id])).count(),
            'leads': Lead.objects.filter(organization=self.organization).count(),
        }
    
    @action(detail=False, methods=['get'])
    def sales_funnel(self, request):
        """
        Get the deals created between the dates that are in each pipeline stage now
        GET /api/analytics/sales_funnel/
        """
        created = Q(deals__created_at__range=self.dates)
        stages = PipelineStage.objects.filter(
            pipeline__organization=self.organization,
            pipeline__is_active=True
        ).annotate(
            count=Count('deals', filter=created),
            value=Sum('deals__value', filter=created)
        ).order_by('pipeline', 'order')
        return Response({'funnel_data': [
            {'stage': stage.name, 'count': stage.count, 'value': float(stage.value or 0)}
            for stage in stages
        ]})
    
    @action(detail=False, methods=['get'])
    def revenue_by_period(self, request):
        """
        Get the revenue of each period (day, week, month, quarter or year), from the deals won between the dates
        GET /api/analytics/revenue_by_period/?period=month
        """
        start_date, end_date = self.dates
        periods = Deal.objects.filter(
            WON,
            organization=self.organization,
            actual_close_date__range=(start_date.date(), end_date.date())
        ).annotate(
            period=PERIODS[self.parameters['period']]('actual_close_date')
        ).values('period').annotate(
            revenue=Sum('value'),
            deals_count=Count('id'),
            average_deal_value=Avg('value')
        ).order_by('period')
        return Response({'revenue_data': [{
            'period': period['period'].isoformat(),
            'revenue': float(period['revenue'] or 0),
            'deals_count': period['deals_count'],
            'average_deal_value': float(period['average_deal_value'] or 0)
        } for period in periods]})
    
    @action(detail=False, methods=['get'])
    def employee_performance(self, request):
        """
        Get what employees did with the leads and deals created between the dates
        GET /api/analytics/employee_performance/?employee_id=1
        """
        return Response({'employee_performance': self._get_performance(self.parameters.get('employee_id'))})
    
    @action(detail=False, methods=['get'])
    def top_performers(self, request):
        """
        Get the employees who did best, by revenue, deals, leads or conversion
        GET /api/analytics/top_performers/?metric=revenue&limit=10
        """
        metric = METRICS[self.parameters['metric']]
        performance = sorted(self._get_performance(), key=lambda employee: employee[metric], reverse=True)
        return Response({'top_performers': [{
            'employee_id': employee['employee_id'],
            'employee_name': employee['employee_name'],
            'metric_value': float(employee[metric]),
            'total_revenue': employee['total_revenue'],
            'won_deals': employee['won_deals'],
            'converted_leads': employee['converted_leads']
        } for employee in performance[:self.parameters['limit']]]})
    
    def _get_performance(self, employee_id=None):
        employees = Employee.objects.filter(organization=self.organization).select_related('user')
        if employee_id:
            employees = employees.filter(id=employee_id)
        
        leads = self._sum_by_employee(
            Lead,
            total=Count('pk'),
            converted=Count('pk', filter=Q(is_converted=True))
        )
        deals = self._sum_by_employee(
            Deal,
            total=Count('pk'),
            won=Count('pk', filter=WON),
            revenue=Sum('value', filter=WON)
        )
        performance = []
        for employee in employees:
            own_leads = leads.get(employee.id, {})
            own_deals = deals.get(employee.id, {})
            performance.append({
                'employee_id': employee.id,
                'employee_name': employee.full_name or employee.email,
                'total_leads': own_leads.get('total', 0),
                'converted_leads': own_leads.get('converted', 0),
                'total_deals': own_deals.get('total', 0),
                'won_deals': own_deals.get('won', 0),
                'total_revenue': float(own_deals.get('revenue') or 0),
                'conversion_rate': _percentage(own_deals.get('won', 0), own_deals.get('total', 0))
            })
        return performance
    
    def _sum_by_employee(self, model, **sums):
        """Calculate the sums over the records created between the dates, for each employee they are assigned to."""
        records = model.objects.filter(organization=self.organization, created_at__range=self.dates)
        return {
            row['assigned_to']: row
            for row in records.order_by().values('assigned_to').annotate(**sums)
        }
