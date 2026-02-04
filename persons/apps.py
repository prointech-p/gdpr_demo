from django.apps import AppConfig


class PersonsConfig(AppConfig):
    name = 'persons'


class PersonsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'persons'
    
    def ready(self):
        # Import admin module to ensure customizations are loaded
        from . import admin
