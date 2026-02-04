# GDPR Personal Data Manager

A Django-based admin interface for securely managing personal data with GDPR-friendly features.

## Features
- GDPR consent tracking & audit fields
- Dashboard with statistics & charts
- Manage multiple phones/emails per person
- CSV export with contact lists
- Soft delete (right to be forgotten)

## Quick Start
1. `pip install -r requirements.txt`
2. `python manage.py migrate`
3. `python manage.py createsuperuser`
4. `python manage.py runserver`

Access at `http://localhost:8000/admin/`

## PythonAnywhere Deployment
1. Set `DEBUG=False` and add your domain to `ALLOWED_HOSTS`
2. Upload code and configure WSGI
3. Run migrations and collectstatic

**Note**: This is a demo. Review for compliance before production use.