from django.urls import path

from . import views

app_name = "directory"

urlpatterns = [
    path("", views.directory_list, name="list"),
    path("api/geojson/", views.business_geojson_api, name="geojson_api"),
    path("api/clic/<slug:slug>/<str:channel>/", views.business_click_ping_view, name="click_ping"),
    path("rubro/<slug:category_slug>/", views.directory_landing_view, name="landing_category"),
    path("rubro/<slug:category_slug>/<slug:zone_slug>/", views.directory_landing_view, name="landing"),
    path("<slug:slug>/", views.business_detail, name="detail"),
]
