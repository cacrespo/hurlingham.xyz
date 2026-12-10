from django.contrib import admin
from django.db.models import Q, Sum
from django.utils import timezone

from .models import Business, BusinessClickMetric, Category, CommunityGroup, PharmacyDuty, Tag, Zone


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


class BusinessClickMetricInline(admin.TabularInline):
    model = BusinessClickMetric
    extra = 0
    can_delete = False
    readonly_fields = ("month", "channel", "clicks", "updated_at")
    ordering = ("-month", "-clicks")


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "entity_type",
        "category",
        "zone",
        "clicks_this_month",
        "verification_status",
        "verified_at",
        "is_featured",
        "is_active",
    )
    list_filter = (
        "entity_type",
        "verification_status",
        "locked_from_staging",
        "is_featured",
        "is_verified",
        "is_active",
        "has_delivery",
        "category",
        "zone",
    )
    search_fields = ("name", "address", "description", "instagram", "tags__name")
    prepopulated_fields = {"slug": ("name",)}
    filter_horizontal = ("tags",)
    list_editable = ("is_featured", "is_active")
    inlines = [BusinessClickMetricInline]
    actions = ["recalculate_locality_from_coords", "unlock_from_staging"]

    def save_model(self, request, obj, form, change):
        # Proteger ediciones manuales en Admin contra sobrescritura del sync automático
        if change and "locked_from_staging" not in form.changed_data:
            obj.locked_from_staging = True
        super().save_model(request, obj, form, change)

    @admin.action(description="Permitir actualización automática desde data/staging (quitar bloqueo)")
    def unlock_from_staging(self, request, queryset):
        updated = queryset.update(locked_from_staging=False)
        self.message_user(request, f"Se desbloquearon {updated} fichas para el próximo sync automático.")

    @admin.action(description="Recalcular localidad (Hurlingham / Tesei / Morris) según coordenadas")
    def recalculate_locality_from_coords(self, request, queryset):
        from apps.core.geo import resolve_locality_slug

        zones = {z.slug: z for z in Zone.objects.all()}
        updated = 0
        for obj in queryset:
            if obj.latitude is None or obj.longitude is None:
                continue
            slug = resolve_locality_slug(obj.latitude, obj.longitude)
            if slug and slug in zones and obj.zone_id != zones[slug].id:
                obj.zone = zones[slug]
                obj.save(update_fields=["zone"])
                updated += 1
        self.message_user(request, f"Se actualizaron {updated} localidades según polígonos oficiales.")

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        month_start = timezone.localdate().replace(day=1)
        return qs.annotate(
            _clicks_this_month=Sum(
                "click_metrics__clicks",
                filter=Q(click_metrics__month=month_start),
            )
        )

    @admin.display(description="Clics este mes", ordering="_clicks_this_month")
    def clicks_this_month(self, obj):
        return obj._clicks_this_month or 0


@admin.register(BusinessClickMetric)
class BusinessClickMetricAdmin(admin.ModelAdmin):
    list_display = ("month", "business", "channel", "clicks", "updated_at")
    list_filter = ("month", "channel", "business__zone", "business__category")
    search_fields = ("business__name",)
    readonly_fields = ("updated_at",)
    ordering = ("-month", "-clicks")


@admin.register(CommunityGroup)
class CommunityGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "group_type", "zone", "meeting_place", "meeting_schedule", "is_free", "is_active", "is_featured")
    list_filter = ("group_type", "is_free", "is_active", "is_featured", "zone")
    search_fields = ("name", "description", "meeting_place", "contact_name", "tags__name")
    prepopulated_fields = {"slug": ("name",)}
    filter_horizontal = ("tags",)
    list_editable = ("is_active", "is_featured")


@admin.register(PharmacyDuty)
class PharmacyDutyAdmin(admin.ModelAdmin):
    list_display = ("duty_date", "display_name", "zone", "business", "synced_at")
    list_filter = ("duty_date", "zone")
    search_fields = ("raw_name", "raw_address", "business__name")
    autocomplete_fields = ()
