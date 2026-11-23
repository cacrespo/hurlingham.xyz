from django.contrib import admin

from .models import ActivityEvent, NewsArticle


@admin.register(NewsArticle)
class NewsArticleAdmin(admin.ModelAdmin):
    list_display = ("title", "zone", "source_name", "published_at", "is_published", "is_crawled", "is_event")
    list_filter = ("is_published", "is_crawled", "is_event", "zone", "published_at")
    search_fields = ("title", "summary", "content", "source_name", "tags__name")
    filter_horizontal = ("tags",)
    list_editable = ("is_published",)
    actions = ["publish_articles", "unpublish_articles"]

    @admin.action(description="Publicar artículos seleccionados")
    def publish_articles(self, request, queryset):
        queryset.update(is_published=True)

    @admin.action(description="Despublicar / Mover a borrador")
    def unpublish_articles(self, request, queryset):
        queryset.update(is_published=False)


@admin.register(ActivityEvent)
class ActivityEventAdmin(admin.ModelAdmin):
    list_display = ("title", "date_start", "time_str", "location_name", "price_type", "is_published")
    list_filter = ("date_start", "price_type", "is_published", "zone")
    search_fields = ("title", "location_name", "description", "organizer", "tags__name")
    filter_horizontal = ("tags",)
    list_editable = ("is_published",)
