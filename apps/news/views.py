from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from apps.directory.models import Zone

from .models import ActivityEvent, NewsArticle


def news_list(request):
    """List of published news with locality filter."""
    zone_slug = request.GET.get("zona")
    articles = NewsArticle.objects.filter(is_published=True).select_related("zone")

    if zone_slug:
        articles = articles.filter(Q(zone__slug=zone_slug) | Q(zone__locality=zone_slug))

    zones = Zone.objects.all().order_by("id")

    context = {
        "articles": articles,
        "zones": zones,
        "selected_zone": zone_slug,
    }
    return render(request, "news/list.html", context)


def article_detail(request, slug):
    """Full detail of a single news article."""
    article = get_object_or_404(NewsArticle, slug=slug, is_published=True)
    recent = NewsArticle.objects.filter(is_published=True).exclude(id=article.id)[:4]

    context = {
        "article": article,
        "recent": recent,
    }
    return render(request, "news/detail.html", context)


def agenda_list(request):
    """Calendar/agenda of upcoming activities and events in Hurlingham."""
    today = timezone.now().date()
    filter_type = request.GET.get("tipo", "todos")  # todos, gratis, finde

    events = ActivityEvent.objects.filter(is_published=True, date_start__gte=today).order_by("date_start")

    if filter_type == "gratis":
        events = events.filter(price_type="gratis")

    context = {
        "events": events,
        "selected_filter": filter_type,
    }
    return render(request, "news/agenda.html", context)
