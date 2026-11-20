from django.contrib import admin

from .models import Landmark, MapMessage


@admin.register(Landmark)
class LandmarkAdmin(admin.ModelAdmin):
    list_display = ("name", "landmark_type", "zone", "year_established", "latitude", "longitude")
    list_filter = ("landmark_type", "zone")
    search_fields = ("name", "description", "address")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(MapMessage)
class MapMessageAdmin(admin.ModelAdmin):
    list_display = ("author_name", "category", "zone", "is_approved", "created_at", "ip_address")
    list_filter = ("is_approved", "category", "zone", "created_at")
    search_fields = ("author_name", "message")
    list_editable = ("is_approved",)
    actions = ["approve_messages", "unapprove_messages"]

    @admin.action(description="Aprobar mensajes seleccionados")
    def approve_messages(self, request, queryset):
        queryset.update(is_approved=True)

    @admin.action(description="Ocultar/Desaprobar mensajes seleccionados")
    def unapprove_messages(self, request, queryset):
        queryset.update(is_approved=False)
