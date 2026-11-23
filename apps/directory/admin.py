from django.contrib import admin

from .models import Business, Category, CommunityGroup, Tag, Zone


@admin.register(Zone)
class ZoneAdmin(admin.ModelAdmin):
    list_display = ("name", "locality", "center_lat", "center_lng")
    list_filter = ("locality",)
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "icon", "badge_color", "order")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = ("name", "entity_type", "category", "zone", "whatsapp", "has_delivery", "is_featured", "is_verified", "is_active")
    list_filter = ("entity_type", "is_featured", "is_verified", "is_active", "has_delivery", "category", "zone")
    search_fields = ("name", "address", "description", "instagram", "tags__name")
    prepopulated_fields = {"slug": ("name",)}
    filter_horizontal = ("tags",)
    list_editable = ("is_featured", "is_active")


@admin.register(CommunityGroup)
class CommunityGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "group_type", "zone", "meeting_place", "meeting_schedule", "is_free", "is_active", "is_featured")
    list_filter = ("group_type", "is_free", "is_active", "is_featured", "zone")
    search_fields = ("name", "description", "meeting_place", "contact_name", "tags__name")
    prepopulated_fields = {"slug": ("name",)}
    filter_horizontal = ("tags",)
    list_editable = ("is_active", "is_featured")
