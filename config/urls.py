from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from apps.core.sitemaps import SITEMAPS
from apps.core.views import robots_txt_view
from apps.directory.views import business_outbound_view, pharmacy_duty_view
from apps.map_hub.views import landmark_detail_view

urlpatterns = [
    path("admin/", admin.site.urls),
    path("sitemap.xml", sitemap, {"sitemaps": SITEMAPS}, name="django.contrib.sitemaps.views.sitemap"),
    path("robots.txt", robots_txt_view, name="robots_txt"),
    path("ir/<slug:slug>/<str:channel>/", business_outbound_view, name="business_outbound"),
    path("farmacias-de-turno/", pharmacy_duty_view, name="pharmacy_duty"),
    path("lugares/<slug:slug>/", landmark_detail_view, name="landmark_detail"),
    path("", include("apps.core.urls")),
    path("mapa/", include("apps.map_hub.urls")),
    path("guia/", include("apps.directory.urls")),
    path("noticias/", include("apps.news.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
