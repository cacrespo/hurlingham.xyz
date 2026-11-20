from django.contrib import admin

from .models import Business, Category, Zone


@admin.register(Zone)
class ZoneAdmin(admin.ModelAdmin):
    list_display = ("name", "locality", "center_lat", "center_lng")
    list_filter = ("locality",)
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "icon", "badge_color", "order")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "zone", "whatsapp", "has_delivery", "is_featured", "is_verified", "is_active")
    list_filter = ("is_featured", "is_verified", "is_active", "has_delivery", "category", "zone")
    search_fields = ("name", "address", "description", "instagram")
    prepopulated_fields = {"slug": ("name",)}
    list_editable = ("is_featured", "is_active")
