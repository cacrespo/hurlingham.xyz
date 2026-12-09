"""Sitemaps dinámicos de Hurlingham.xyz (Índice Digital de Partido de Hurlingham)."""

from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from apps.directory.models import Business, Category, Zone
from apps.map_hub.models import Landmark
from apps.news.models import NewsArticle


class StaticViewSitemap(Sitemap):
    changefreq = "daily"
    priority = 0.9

    def items(self):
        return [
            "core:home",
            "map_hub:view",
            "directory:list",
            "pharmacy_duty",
            "news:list",
            "news:agenda",
            "core:submit",
        ]

    def location(self, item):
        return reverse(item)


class CategoryZoneLandingSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        pairs = []
        categories = list(Category.objects.all())
        zones = list(Zone.objects.all())
        for cat in categories:
            if Business.objects.filter(is_active=True, category=cat).exists():
                pairs.append((cat.slug, None))
                for zone in zones:
                    if Business.objects.filter(is_active=True, category=cat, zone=zone).exists():
                        pairs.append((cat.slug, zone.slug))
        return pairs

    def location(self, item):
        cat_slug, zone_slug = item
        if zone_slug:
            return reverse("directory:landing", kwargs={"category_slug": cat_slug, "zone_slug": zone_slug})
        return reverse("directory:landing_category", kwargs={"category_slug": cat_slug})


class BusinessSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.7

    def items(self):
        return Business.objects.filter(is_active=True).order_by("id")

    def lastmod(self, obj):
        return obj.updated_at

    def location(self, obj):
        return reverse("directory:detail", kwargs={"slug": obj.slug})


class LandmarkSitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.7

    def items(self):
        return Landmark.objects.all().order_by("id")

    def location(self, obj):
        return reverse("landmark_detail", kwargs={"slug": obj.slug})


class NewsSitemap(Sitemap):
    changefreq = "daily"
    priority = 0.6

    def items(self):
        return NewsArticle.objects.filter(is_published=True).order_by("-published_at")

    def lastmod(self, obj):
        return obj.published_at

    def location(self, obj):
        return reverse("news:detail", kwargs={"slug": obj.slug})


SITEMAPS = {
    "static": StaticViewSitemap,
    "landings": CategoryZoneLandingSitemap,
    "businesses": BusinessSitemap,
    "landmarks": LandmarkSitemap,
    "news": NewsSitemap,
}
