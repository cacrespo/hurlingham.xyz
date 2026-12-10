from django.contrib import admin

from .models import Landmark, MapMessage


@admin.register(Landmark)
class LandmarkAdmin(admin.ModelAdmin):
    list_display = ("name", "landmark_type", "zone", "verification_status", "verified_at", "year_established")
    list_filter = ("landmark_type", "verification_status", "locked_from_staging", "zone")
    search_fields = ("name", "description", "address")
    prepopulated_fields = {"slug": ("name",)}
    actions = ["recalculate_locality_from_coords", "unlock_from_staging"]

    def save_model(self, request, obj, form, change):
        if change and "locked_from_staging" not in form.changed_data:
            obj.locked_from_staging = True
        super().save_model(request, obj, form, change)

    @admin.action(description="Permitir actualización automática desde data/staging (quitar bloqueo)")
    def unlock_from_staging(self, request, queryset):
        updated = queryset.update(locked_from_staging=False)
        self.message_user(request, f"Se desbloquearon {updated} hitos para el próximo sync automático.")

    @admin.action(description="Recalcular localidad (Hurlingham / Tesei / Morris) según coordenadas")
    def recalculate_locality_from_coords(self, request, queryset):
        from apps.core.geo import resolve_locality_slug
        from apps.directory.models import Zone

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
