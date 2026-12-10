from django.contrib import admin
from django.utils import timezone
from django.utils.text import slugify

from apps.directory.models import Business, Category, CommunityGroup, Tag
from apps.news.models import ActivityEvent, NewsArticle

from .models import CommunitySubmission, DataSyncState


@admin.register(CommunitySubmission)
class CommunitySubmissionAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "submission_type",
        "applicant_name",
        "zone",
        "source_name",
        "status",
        "created_at",
    )
    list_filter = ("submission_type", "status", "zone", "created_at")
    search_fields = ("title", "applicant_name", "applicant_contact", "description", "source_name", "source_url", "tags_text")
    readonly_fields = ("created_at", "processed_at")
    actions = ["approve_and_publish", "mark_as_dismissed"]

    @admin.action(description="✅ Aprobar y Publicar en el sitio")
    def approve_and_publish(self, request, queryset):
        count = 0
        for sub in queryset:
            # 1. Procesar tags
            tag_objs = []
            if sub.tags_text:
                raw_tags = [t.strip() for t in sub.tags_text.split(",") if t.strip()]
                for t in raw_tags:
                    tag_obj, _ = Tag.objects.get_or_create(
                        slug=slugify(t),
                        defaults={"name": t.capitalize()}
                    )
                    tag_objs.append(tag_obj)

            # 2. Publicar según tipo
            if sub.submission_type in ("comercio", "emprendimiento", "profesional"):
                cat = None
                if sub.category_text:
                    cat, _ = Category.objects.get_or_create(
                        name=sub.category_text.capitalize(),
                        defaults={"icon": "store", "badge_color": "emerald"}
                    )

                biz, _ = Business.objects.get_or_create(
                    name=sub.title,
                    defaults={
                        "entity_type": sub.submission_type,
                        "category": cat,
                        "zone": sub.zone,
                        "address": sub.address or "Hurlingham",
                        "whatsapp": sub.whatsapp,
                        "instagram": sub.instagram,
                        "website_url": sub.website_url,
                        "description": sub.description,
                        "hours_text": sub.schedule_or_date,
                        "locked_from_staging": True,
                        "is_active": True,
                    }
                )
                if tag_objs:
                    biz.tags.add(*tag_objs)

            elif sub.submission_type == "grupo":
                group, _ = CommunityGroup.objects.get_or_create(
                    name=sub.title,
                    defaults={
                        "zone": sub.zone,
                        "meeting_place": sub.address or "A coordinar",
                        "meeting_schedule": sub.schedule_or_date or "A coordinar",
                        "description": sub.description,
                        "contact_name": sub.applicant_name,
                        "whatsapp": sub.whatsapp,
                        "instagram": sub.instagram,
                        "link_url": sub.website_url,
                        "is_active": True,
                    }
                )
                if tag_objs:
                    group.tags.add(*tag_objs)

            elif sub.submission_type == "evento":
                event_date = sub.event_date or timezone.now().date()
                event, _ = ActivityEvent.objects.get_or_create(
                    title=sub.title,
                    date_start=event_date,
                    defaults={
                        "time_str": sub.schedule_or_date,
                        "location_name": sub.address or "Hurlingham",
                        "address": sub.address,
                        "zone": sub.zone,
                        "price_detail": sub.price_info or "Libre y gratuito",
                        "description": sub.description,
                        "organizer": sub.applicant_name,
                        "link_url": sub.source_url or sub.website_url,
                        "is_published": True,
                    }
                )
                if tag_objs:
                    event.tags.add(*tag_objs)

            elif sub.submission_type == "noticia":
                source_display = sub.source_name.strip() if sub.source_name else f"Aporte vecinal ({sub.applicant_name})"
                article, _ = NewsArticle.objects.get_or_create(
                    title=sub.title,
                    defaults={
                        "summary": sub.description[:200] if len(sub.description) > 200 else sub.description,
                        "content": sub.description,
                        "source_name": source_display,
                        "source_url": sub.source_url or sub.website_url,
                        "zone": sub.zone,
                        "is_published": True,
                    }
                )
                if tag_objs:
                    article.tags.add(*tag_objs)

            sub.status = "aprobado"
            sub.processed_at = timezone.now()
            sub.save()
            count += 1

        if request:
            self.message_user(request, f"Se aprobaron y publicaron {count} propuesta(s) con éxito.")

    @admin.action(description="❌ Descartar propuestas seleccionadas")
    def mark_as_dismissed(self, request, queryset):
        queryset.update(status="descartado", processed_at=timezone.now())
        if request:
            self.message_user(request, "Las propuestas seleccionadas fueron marcadas como descartadas.")


@admin.register(DataSyncState)
class DataSyncStateAdmin(admin.ModelAdmin):
    list_display = ("key", "content_hash", "synced_at", "summary")
    readonly_fields = ("key", "content_hash", "synced_at", "summary")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
