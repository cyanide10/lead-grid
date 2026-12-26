"""
Base abstract models and mixins for the CRM application.
"""
from django.db import IntegrityError, models, transaction
from django.db.models.functions import Length
from django.utils import timezone


class TimestampedModel(models.Model):
    """
    Abstract base class that provides created_at and updated_at timestamps.
    """
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        abstract = True


class NumberedModel(TimestampedModel):
    """
    Abstract base class for records of an organization that get a number like
    ORD-2026-0001 when they are first saved.
    """
    number_field = None  # For example 'order_number'
    number_prefix = None  # For example 'ORD'
    
    class Meta:
        abstract = True
    
    def save(self, *args, **kwargs):
        """Generate the number if not provided."""
        if getattr(self, self.number_field):
            super().save(*args, **kwargs)
            return
        
        records = type(self).objects.all()
        setattr(self, self.number_field, self._get_next_number(records.filter(organization=self.organization)))
        try:
            with transaction.atomic():
                super().save(*args, **kwargs)
        except IntegrityError as e:
            if self.number_field not in str(e):
                raise
            # Numbers are unique across organizations, and another one already has this number
            setattr(self, self.number_field, self._get_next_number(records))
            super().save(*args, **kwargs)
    
    def _get_next_number(self, records):
        prefix = f'{self.number_prefix}-{timezone.now().year}-'
        last_number = records.filter(
            **{f'{self.number_field}__regex': f'^{prefix}[0-9]+$'}
        ).order_by(
            Length(self.number_field).desc(),  # 10000 comes after 9999
            f'-{self.number_field}'
        ).values_list(self.number_field, flat=True).first()
        count = int(last_number.removeprefix(prefix)) if last_number else 0
        return f'{prefix}{count + 1:04d}'


class CodeMixin(models.Model):
    """
    Abstract mixin for models that need unique codes per organization.
    """
    code = models.CharField(max_length=50, null=True, blank=True)
    
    class Meta:
        abstract = True


class AddressMixin(models.Model):
    """
    Abstract mixin for models that need address fields.
    """
    address = models.TextField(null=True, blank=True)
    city = models.CharField(max_length=100, null=True, blank=True)
    state = models.CharField(max_length=100, null=True, blank=True)
    country = models.CharField(max_length=100, null=True, blank=True)
    postal_code = models.CharField(max_length=20, null=True, blank=True)
    
    class Meta:
        abstract = True
    
    @property
    def zip_code(self):
        """Alias for postal_code for frontend compatibility"""
        return self.postal_code
    
    @zip_code.setter  
    def zip_code(self, value):
        """Setter for zip_code alias"""
        self.postal_code = value


class ContactInfoMixin(models.Model):
    """
    Abstract mixin for models that need contact information.
    """
    email = models.EmailField(max_length=255)
    phone = models.CharField(max_length=20, null=True, blank=True)
    mobile = models.CharField(max_length=20, null=True, blank=True)
    
    class Meta:
        abstract = True


class StatusMixin(models.Model):
    """
    Abstract mixin for models with active/inactive status.
    Models with more statuses have to declare the field again, not only STATUS_CHOICES.
    """
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('inactive', 'Inactive'),
    ]
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    
    class Meta:
        abstract = True
