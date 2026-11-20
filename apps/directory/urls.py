from django.urls import path

from . import views

app_name = "directory"

urlpatterns = [
    path("", views.directory_list, name="list"),
    path("api/geojson/", views.business_geojson_api, name="geojson_api"),
    path("<slug:slug>/", views.business_detail, name="detail"),
]
