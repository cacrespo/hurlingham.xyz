from django.shortcuts import render

from apps.directory.models import Business, Category
from apps.map_hub.models import Landmark, MapMessage
from apps.news.models import ActivityEvent, NewsArticle


def home_view(request):
    """Main landing page of hurlingham.xyz."""
    featured_businesses = Business.objects.filter(is_active=True, is_featured=True)[:6]
    categories = Category.objects.all()[:8]
    latest_news = NewsArticle.objects.filter(is_published=True).order_by("-published_at")[:3]
    upcoming_events = ActivityEvent.objects.filter(is_published=True).order_by("date_start")[:4]
    
    # Stats for counter
    total_businesses = Business.objects.filter(is_active=True).count()
    total_messages = MapMessage.objects.filter(is_approved=True).count()
    landmarks_count = Landmark.objects.count()

    context = {
        "featured_businesses": featured_businesses,
        "categories": categories,
        "latest_news": latest_news,
        "upcoming_events": upcoming_events,
        "stats": {
            "businesses": total_businesses,
            "messages": total_messages,
            "landmarks": landmarks_count,
        },
    }
    return render(request, "core/home.html", context)
