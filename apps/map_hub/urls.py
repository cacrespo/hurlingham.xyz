from django.urls import path

from . import views

app_name = "map_hub"

urlpatterns = [
    path("", views.map_view, name="view"),
    path("api/data/", views.map_data_api, name="data_api"),
    path("api/post-message/", views.post_message_api, name="post_message_api"),
]
