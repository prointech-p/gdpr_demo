from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.utils import timezone
import re

class Person(models.Model):
    """Main model for storing personal information with GDPR considerations"""
    
    # Basic personal information
    first_name = models.CharField('First name', max_length=100)
    last_name = models.CharField('Last name', max_length=100)
    
    # Date of birth - we store only this instead of full birth date
    # to minimize personal data (GDPR principle of data minimization)
    date_of_birth = models.DateField('Date of birth')
    
    # Identification data
    personal_id = models.CharField(
        'Personal ID number', 
        max_length=50, 
        unique=True,
        help_text='Passport number, national ID, etc.'
    )
    
    # GDPR-specific fields
    consent_given = models.BooleanField('Consent obtained', default=False)
    consent_date = models.DateField('Consent date', null=True, blank=True)
    data_processing_purpose = models.TextField(
        'Purpose of data processing',
        default='Contact management and communication',
        help_text='Explicit purpose as required by GDPR Article 6'
    )
    
    # Audit and tracking fields
    created_at = models.DateTimeField('Created at', auto_now_add=True)
    updated_at = models.DateTimeField('Updated at', auto_now=True)
    
    # Soft delete implementation for "right to be forgotten"
    is_deleted = models.BooleanField('Is deleted', default=False)
    deleted_at = models.DateTimeField('Deleted at', null=True, blank=True)
    
    # Additional notes
    notes = models.TextField('Additional notes', blank=True)
    
    class Meta:
        ordering = ['last_name', 'first_name']
        verbose_name = 'Person'
        verbose_name_plural = 'Persons'
    
    def __str__(self):
        return f"{self.last_name}, {self.first_name}"
    
    def delete(self, using=None, keep_parents=False):
        """Soft delete implementation - marks record as deleted instead of removing"""
        self.is_deleted = True
        self.deleted_at = timezone.now()
        self.save()
    
    @property
    def age(self):
        """Calculate age from date of birth"""
        today = timezone.now().date()
        return today.year - self.date_of_birth.year - (
            (today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day)
        )


class PhoneNumber(models.Model):
    """Phone numbers associated with a person (one-to-many relationship)"""
    
    PHONE_TYPES = [
        ('MOBILE', 'Mobile'),
        ('HOME', 'Home'),
        ('WORK', 'Work'),
        ('OTHER', 'Other'),
    ]
    
    person = models.ForeignKey(
        Person, 
        on_delete=models.CASCADE,
        related_name='phone_numbers'
    )
    number = models.CharField('Phone number', max_length=20)
    phone_type = models.CharField(
        'Phone type',
        max_length=10,
        choices=PHONE_TYPES,
        default='MOBILE'
    )
    is_primary = models.BooleanField('Is primary', default=False)
    notes = models.CharField('Notes', max_length=100, blank=True)
    
    class Meta:
        ordering = ['-is_primary', 'phone_type']
        verbose_name = 'Phone number'
        verbose_name_plural = 'Phone numbers'
    
    def __str__(self):
        return f"{self.number} ({self.phone_type})"
    
    def clean(self):
        """Basic phone number validation"""
        # Remove all non-digit characters except +
        cleaned_number = re.sub(r'[^\d+]', '', self.number)
        if not cleaned_number:
            raise ValidationError('Phone number cannot be empty')
        
        # Simple validation for demonstration
        if len(cleaned_number) < 10:
            raise ValidationError('Phone number seems too short')
        
        self.number = cleaned_number


class Email(models.Model):
    """Email addresses associated with a person (one-to-many relationship)"""
    
    EMAIL_TYPES = [
        ('PERSONAL', 'Personal'),
        ('WORK', 'Work'),
        ('OTHER', 'Other'),
    ]
    
    person = models.ForeignKey(
        Person, 
        on_delete=models.CASCADE,
        related_name='emails'
    )
    email_address = models.EmailField('Email address', max_length=254)
    email_type = models.CharField(
        'Email type',
        max_length=10,
        choices=EMAIL_TYPES,
        default='PERSONAL'
    )
    is_primary = models.BooleanField('Is primary', default=False)
    notes = models.CharField('Notes', max_length=100, blank=True)
    
    class Meta:
        ordering = ['-is_primary', 'email_type']
        verbose_name = 'Email address'
        verbose_name_plural = 'Email addresses'
    
    def __str__(self):
        return f"{self.email_address} ({self.email_type})"


class PersonDashboard(Person): 
    class Meta:
        proxy = True # This is a proxy model
        verbose_name = 'Dashboard'
        verbose_name_plural = 'Dashboard'