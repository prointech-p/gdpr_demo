from django.contrib import admin, messages
from django.db.models import Count, Q, Min, Max, Sum
from django.db.models.functions import Trunc
from django.db.models import DateTimeField
from django.utils.html import format_html
from django.urls import path
from django.shortcuts import render, redirect
from django.http import HttpResponse
import csv
import io
from datetime import datetime, timedelta

from .models import (
    Person, PhoneNumber, Email, PersonDashboard
)


# Admin branding settings (ENGLISH VERSION)
admin.site.site_header = "GDPR Personal Data Manager"  # Header at the top
admin.site.site_title = "GDPR Data Portal"             # Browser tab title  
admin.site.index_title = "Data Management Dashboard"   # Title on admin main page

# ==================== INLINE MODELS ====================

class PhoneNumberInline(admin.TabularInline):
    """Inline editing for phone numbers"""
    model = PhoneNumber
    extra = 1
    fields = ('number', 'phone_type', 'is_primary', 'notes')
    ordering = ('-is_primary', 'phone_type')
    
    def get_formset(self, request, obj=None, **kwargs):
        formset = super().get_formset(request, obj, **kwargs)
        # Custom CSS for better display
        formset.form.base_fields['is_primary'].label = 'Primary phone'
        return formset


class EmailInline(admin.TabularInline):
    """Inline editing for email addresses"""
    model = Email
    extra = 1
    fields = ('email_address', 'email_type', 'is_primary', 'notes')
    ordering = ('-is_primary', 'email_type')
    
    def get_formset(self, request, obj=None, **kwargs):
        formset = super().get_formset(request, obj, **kwargs)
        formset.form.base_fields['is_primary'].label = 'Primary email'
        return formset


# ==================== CUSTOM FILTERS ====================

class ConsentStatusFilter(admin.SimpleListFilter):
    """Filter persons by GDPR consent status"""
    title = 'GDPR Consent Status'
    parameter_name = 'consent_status'
    
    def lookups(self, request, model_admin):
        return [
            ('with_consent', 'With valid consent'),
            ('without_consent', 'Without consent'),
            ('expired_consent', 'Consent > 1 year old'),
        ]
    
    def queryset(self, request, queryset):
        if self.value() == 'with_consent':
            return queryset.filter(consent_given=True)
        elif self.value() == 'without_consent':
            return queryset.filter(consent_given=False)
        elif self.value() == 'expired_consent':
            one_year_ago = datetime.now().date() - timedelta(days=365)
            return queryset.filter(
                consent_given=True,
                consent_date__lt=one_year_ago
            )
        return queryset


class AgeRangeFilter(admin.SimpleListFilter):
    """Filter persons by age range"""
    title = 'Age Range'
    parameter_name = 'age_range'
    
    def lookups(self, request, model_admin):
        return [
            ('child', 'Under 18'),
            ('adult', '18-65'),
            ('senior', '65+'),
        ]
    
    def queryset(self, request, queryset):
        today = datetime.now().date()
        
        if self.value() == 'child':
            # Born after date that would make them 18 today
            min_date = today.replace(year=today.year - 18)
            return queryset.filter(date_of_birth__gt=min_date)
        elif self.value() == 'adult':
            # Between 18 and 65 years old
            max_date = today.replace(year=today.year - 18)
            min_date = today.replace(year=today.year - 65)
            return queryset.filter(
                date_of_birth__lte=max_date,
                date_of_birth__gt=min_date
            )
        elif self.value() == 'senior':
            # Born before date that would make them 65 today
            max_date = today.replace(year=today.year - 65)
            return queryset.filter(date_of_birth__lte=max_date)
        return queryset


# ==================== CUSTOM ACTIONS ====================


# ==================== MAIN ADMIN CONFIG ====================

@admin.register(Person)
class PersonAdmin(admin.ModelAdmin):
    """Main admin configuration for Person model"""
    
    # ===== DISPLAY CONFIGURATION =====
    list_display = (
        'get_full_name',
        'date_of_birth',
        'age_display',
        'personal_id',
        'consent_status',
        # 'contact_info_summary',
        'phones_summary',      
        'emails_summary',      
        'created_at_display',
    )
    
    list_display_links = ('get_full_name',)
    
    # ===== FILTERS AND SEARCH =====
    list_filter = (
        ConsentStatusFilter,
        AgeRangeFilter,
        'created_at',
        'is_deleted',
    )
    
    search_fields = (
        'first_name',
        'last_name',
        'personal_id',
        'phone_numbers__number',
        'emails__email_address',
    )
    
    # ===== FORM CONFIGURATION =====
    inlines = [PhoneNumberInline, EmailInline]
    
    fieldsets = (
        ('Personal Information', {
            'fields': (
                'first_name',
                'last_name',
                'date_of_birth',
                'personal_id',
            ),
            'classes': ('wide',),
        }),
        ('GDPR Compliance', {
            'fields': (
                'consent_given',
                'consent_date',
                'data_processing_purpose',
            ),
            'classes': ('collapse',),
            'description': 'GDPR-related information and consent management',
        }),
        ('System Information', {
            'fields': (
                'is_deleted',
                'created_at',
                'updated_at',
            ),
            'classes': ('collapse',),
        }),
        ('Additional Information', {
            'fields': ('notes',),
            'classes': ('wide',),
        }),
    )
    
    readonly_fields = ('created_at', 'updated_at')
    
    # ===== ACTIONS =====
    actions = ['export_to_csv', 'mark_with_consent']
    
    # ===== CUSTOM METHODS =====
    
    def get_full_name(self, obj):
        return f"{obj.last_name}, {obj.first_name}"
    get_full_name.short_description = 'Full Name'
    get_full_name.admin_order_field = 'last_name'
    
    def age_display(self, obj):
        return f"{obj.age} years"
    age_display.short_description = 'Age'
    age_display.admin_order_field = 'date_of_birth'
    
    def consent_status(self, obj):
        """Display GDPR consent status with color coding"""
        if obj.consent_given and obj.consent_date:
            days_ago = (datetime.now().date() - obj.consent_date).days
            color = 'green' if days_ago < 365 else 'orange'
            return format_html(
                '<span style="color: {};">✓ Consent ({} days ago)</span>',
                color,
                days_ago
            )
        elif obj.consent_given:
            # Consent given but no date recorded
            color = 'orange'
            return format_html(
                '<span style="color: orange;">⚠ Consent (no date)</span>',
                color
            )
        else:
            # No consent given
            color = 'red'
            return format_html(
                '<span style="color: {};">✗ No consent</span>',
                color
            )
    consent_status.short_description = 'GDPR Consent'
    
    def contact_info_summary(self, obj):
        phones = obj.phone_numbers.count()
        emails = obj.emails.count()
        
        phone_text = f"{phones} phone{'s' if phones != 1 else ''}"
        email_text = f"{emails} email{'s' if emails != 1 else ''}"
        
        return format_html(
            '<span title="Contact information summary">📱 {} | ✉ {}</span>',
            phone_text,
            email_text
        )
    contact_info_summary.short_description = 'Contact Info'
    
    def created_at_display(self, obj):
        return obj.created_at.strftime('%Y-%m-%d')
    created_at_display.short_description = 'Created'
    created_at_display.admin_order_field = 'created_at'

    # ===== NEW METHODS FOR CONTACT DISPLAY =====

    def phones_summary(self, obj):
        """Returns a string with all phone numbers separated by commas"""
        phones = list(obj.phone_numbers.all().values_list('number', flat=True))
        
        if not phones:
            return format_html('<span style="color: #999;">—</span>')
        
        # Format with icon
        phones_str = ', '.join(phones)
        truncated_str = phones_str if len(phones) <= 2 else f'{phones[0]}, ... (+{len(phones)-1})'
        
        return format_html(
            '<span title="{}">📱 {}</span>',
            phones_str,
            truncated_str
        )
    phones_summary.short_description = 'Phone Numbers'
    phones_summary.admin_order_field = 'phone_numbers__number'
    
    def emails_summary(self, obj):
        """Returns a string with all email addresses separated by commas"""
        emails = list(obj.emails.all().values_list('email_address', flat=True))
        
        if not emails:
            return format_html('<span style="color: #999;">—</span>')
        
        # Форматируем с иконкой
        emails_str = ', '.join(emails)
        truncated_str = emails_str if len(emails) <= 2 else f'{emails[0]}, ... (+{len(emails)-1})'
        
        return format_html(
            '<span title="{}">✉ {}</span>',
            emails_str,
            truncated_str
        )
    emails_summary.short_description = 'Email Addresses'
    emails_summary.admin_order_field = 'emails__email_address'

    def export_to_csv(self, request, queryset):
        """Custom admin action to export selected records to CSV with separate columns"""
        from django.http import HttpResponse
        import csv
        from datetime import datetime
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="persons_export_%s.csv"' % datetime.now().strftime('%Y%m%d_%H%M%S')
        
        writer = csv.writer(response, delimiter=';')
        
        # Headers with separate columns for phones and emails
        headers = [
            'ID',
            'First Name',
            'Last Name',
            'Date of Birth',
            'Age',
            'Personal ID',
            'Consent Given',
            'Consent Date',
            'Phone Numbers',    
            'Email Addresses',  
            'Created At',
            'Notes'
        ]
        writer.writerow(headers)
        
        for person in queryset:
            # Get all phones and emails
            phones = list(person.phone_numbers.all().values_list('number', flat=True))
            emails = list(person.emails.all().values_list('email_address', flat=True))
            
            # Format as strings with "|" separator for CSV
            phones_str = ' | '.join(phones) if phones else ''
            emails_str = ' | '.join(emails) if emails else ''
            
            row = [
                person.id,
                person.first_name,
                person.last_name,
                person.date_of_birth.strftime('%Y-%m-%d'),
                person.age,
                person.personal_id,
                'YES' if person.consent_given else 'NO',
                person.consent_date.strftime('%Y-%m-%d') if person.consent_date else '',
                phones_str,     # Phones in separate column
                emails_str,     # Emails in separate column
                person.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                person.notes[:100] + '...' if len(person.notes) > 100 else person.notes
            ]
            writer.writerow(row)
        
        return response
    
    export_to_csv.short_description = "Export selected to CSV (with separate contact columns)"

    def mark_with_consent(self, request, queryset):
        """Mark selected persons as having given GDPR consent"""
        from datetime import datetime
        
        updated = queryset.update(
            consent_given=True,
            consent_date=datetime.now().date()
        )
        
        from django.contrib import messages
        messages.success(
            request,
            f"Successfully marked {updated} person(s) as having given GDPR consent."
        )
    
    mark_with_consent.short_description = "Mark as having GDPR consent"
    
    # ===== OVERRIDE DEFAULT QUERYSET =====
    def get_queryset(self, request):
        """Exclude soft-deleted records by default"""
        qs = super().get_queryset(request)
        if request.GET.get('all') == '1':
            return qs  # Show all including deleted
        return qs.filter(is_deleted=False)
    
    # ===== CUSTOM CHANGE LIST VIEW =====
    def changelist_view(self, request, extra_context=None):
        # Add statistics to context
        extra_context = extra_context or {}
        
        # Basic counts
        total = Person.objects.count()
        with_consent = Person.objects.filter(consent_given=True).count()
        deleted = Person.objects.filter(is_deleted=True).count()
        
        # Age statistics
        from django.db.models import Min, Max
        age_stats = Person.objects.aggregate(
            youngest=Min('date_of_birth'),
            oldest=Max('date_of_birth'),
        )
        
        extra_context.update({
            'total_persons': total,
            'with_consent': with_consent,
            'deleted_persons': deleted,
            'consent_percentage': round((with_consent / total * 100), 1) if total > 0 else 0,
            'age_stats': age_stats,
        })
        
        return super().changelist_view(request, extra_context)


# ==================== REGISTER ALL MODELS ====================

# Person is already registered with decorator
admin.site.register(PhoneNumber)
admin.site.register(Email)

# ==================== CUSTOM ADMIN SITE (OPTIONAL) ====================

class GDPRAdminSite(admin.AdminSite):
    """Custom admin site with GDPR focus"""
    site_header = "GDPR-Compliant Personal Data Management"
    site_title = "GDPR Data Admin"
    index_title = "Personal Data Management Dashboard"
    
    def get_app_list(self, request):
        """
        Reorder apps to highlight GDPR compliance features
        """
        app_list = super().get_app_list(request)
        
        # Find and modify the Persons app
        for app in app_list:
            if app['app_label'] == 'persons':
                app['name'] = '📊 Personal Data (GDPR)'
                # Reorder models
                models_order = ['Person', 'PhoneNumber', 'Email']
                app['models'].sort(key=lambda x: models_order.index(x['object_name']))
        
        return app_list


# ==================== CUSTOM VIEWS FOR STATISTICS ====================

def gdpr_compliance_report(request):
    """Custom admin view for GDPR compliance report"""
    
    from django.db.models import Count, Q
    from datetime import datetime, timedelta
    
    # Calculate statistics
    today = datetime.now().date()
    one_year_ago = today - timedelta(days=365)
    
    stats = {
        'total_persons': Person.objects.count(),
        'with_valid_consent': Person.objects.filter(
            consent_given=True,
            consent_date__gte=one_year_ago
        ).count(),
        'with_expired_consent': Person.objects.filter(
            consent_given=True,
            consent_date__lt=one_year_ago
        ).count(),
        'without_consent': Person.objects.filter(consent_given=False).count(),
        'soft_deleted': Person.objects.filter(is_deleted=True).count(),
    }
    
    # Age distribution
    age_distribution = {
        'under_18': Person.objects.filter(
            date_of_birth__gt=today.replace(year=today.year - 18)
        ).count(),
        '18_65': Person.objects.filter(
            date_of_birth__lte=today.replace(year=today.year - 18),
            date_of_birth__gt=today.replace(year=today.year - 65)
        ).count(),
        'over_65': Person.objects.filter(
            date_of_birth__lte=today.replace(year=today.year - 65)
        ).count(),
    }
    
    # Latest activities
    recent_activities = Person.objects.order_by('-updated_at')[:10]
    
    context = {
        **stats,
        'age_distribution': age_distribution,
        'recent_activities': recent_activities,
        'report_date': today,
        'title': 'GDPR Compliance Report',
    }
    
    return render(request, 'admin/gdpr_report.html', context)


# ==================== URL CONFIGURATION FOR CUSTOM VIEWS ====================

def get_admin_urls(self):
    """Add custom URLs to admin - CORRECTED VERSION"""
    from django.urls import path
    
    # Call parent's get_urls() correctly
    urls = super(PersonAdmin, self).get_urls()
    
    custom_urls = [
        path(
            'gdpr-report/',
            self.admin_site.admin_view(gdpr_compliance_report),
            name='gdpr_compliance_report'
        ),
    ]
    return custom_urls + urls

# Assign the corrected method to the class
PersonAdmin.get_urls = get_admin_urls


@admin.register(PersonDashboard)
class PersonDashboardAdmin(admin.ModelAdmin):
    """
    Custom admin dashboard showing GDPR statistics and charts.
    This is the main landing page for the admin.
    """
    change_list_template = 'admin/persons/dashboard.html'
    date_hierarchy = 'created_at'  # Adds date navigation at the top
    
    # Remove standard actions to make it look like a dashboard
    actions = None
    
    # User cannot add records through the dashboard
    def has_add_permission(self, request):
        """Nobody can add records via dashboard"""
        return False
    
    def has_change_permission(self, request, obj=None):
        """Allow all staff users to view (but not change) the dashboard"""
        return request.user.is_staff
    
    def has_delete_permission(self, request, obj=None):
        """Nobody can delete via dashboard"""
        return False
    
    def has_view_permission(self, request, obj=None):
        """Allow all staff users to view the dashboard"""
        return request.user.is_staff
    
    def changelist_view(self, request, extra_context=None):
        """
        Override the main list view to add statistics to the context.
        """
        # Call parent method for basic setup
        response = super().changelist_view(request, extra_context=extra_context)
        
        try:
            # Get the queryset filtered by selected date (if any)
            qs = response.context_data['cl'].queryset
        except (AttributeError, KeyError):
            return response
        
        # --- Calculate statistics ---
        today = datetime.now()
        one_year_ago = today - timedelta(days=365)
        
        stats = {
            'total': qs.filter(is_deleted=False).count(),
            'with_valid_consent': qs.filter(
                consent_given=True,
                consent_date__gte=one_year_ago,
                is_deleted=False
            ).count(),
            'with_expired_consent': qs.filter(
                consent_given=True,
                consent_date__lt=one_year_ago,
                is_deleted=False
            ).count(),
            'without_consent': qs.filter(consent_given=False, is_deleted=False).count(),
            'soft_deleted': qs.filter(is_deleted=True).count(),
        }
        
        # --- Age distribution data for the table ---
        age_data = [
            {'range': 'Under 18', 'count': qs.filter(
                date_of_birth__gt=today.replace(year=today.year - 18),
                is_deleted=False
            ).count()},
            {'range': '18 - 65', 'count': qs.filter(
                date_of_birth__lte=today.replace(year=today.year - 18),
                date_of_birth__gt=today.replace(year=today.year - 65),
                is_deleted=False
            ).count()},
            {'range': 'Over 65', 'count': qs.filter(
                date_of_birth__lte=today.replace(year=today.year - 65),
                is_deleted=False
            ).count()},
        ]
        
        # --- Data for the timeline chart ---
        # Check if there's data to avoid errors when the database is empty
        chart_data = []
        if qs.exists():
            period = self._get_time_period(request, 'created_at')
            summary_over_time = qs.annotate(
                period=Trunc('created_at', period, output_field=DateTimeField()),
            ).values('period').annotate(total=Count('id')).order_by('period')
            
            if summary_over_time:
                totals = [x['total'] for x in summary_over_time]
                low, high = min(totals), max(totals)
                
                for x in summary_over_time:
                    # Calculate bar height percentage for CSS
                    pct = ((x['total'] or 0) - low) / (high - low) * 100 if high > low else 0
                    chart_data.append({
                        'period': x['period'],
                        'total': x['total'] or 0,
                        'pct': pct,
                    })
        
        # --- Add all data to template context ---
        response.context_data.update({
            'stats': stats,
            'age_data': age_data,
            'chart_data': chart_data,
            'chart_period': period if chart_data else 'month',
            'title': 'GDPR Data Management Dashboard',
            'report_date': today,
        })
        
        return response
    
    def _get_time_period(self, request, date_hierarchy):
        """
        Helper function to determine the time period for the chart
        based on the user's date filter.
        """
        if date_hierarchy + '__day' in request.GET:
            return 'hour'
        if date_hierarchy + '__month' in request.GET:
            return 'day'
        if date_hierarchy + '__year' in request.GET:
            return 'week'
        # Default to monthly grouping
        return 'month'