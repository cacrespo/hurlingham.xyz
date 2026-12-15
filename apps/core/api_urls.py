from django.urls import path

from apps.core import api_v1

app_name = "api_v1"

urlpatterns = [
    path("", api_v1.api_root_view, name="root"),
    path("openapi.json", api_v1.api_openapi_view, name="openapi"),
    path("search/", api_v1.api_search_view, name="search"),
    path("businesses/", api_v1.api_businesses_list_view, name="businesses_list"),
    path("businesses/<slug:slug>/", api_v1.api_business_detail_view, name="business_detail"),
    path("farmacias-de-turno/", api_v1.api_pharmacy_duty_view, name="pharmacy_duty"),
    path("nearby/", api_v1.api_nearby_view, name="nearby"),
    path("landmarks/", api_v1.api_landmarks_view, name="landmarks"),
    path("news/", api_v1.api_news_view, name="news"),
]
