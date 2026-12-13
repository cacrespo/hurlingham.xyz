from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home_view, name="home"),
    path("buscar/", views.search_view, name="search"),
    path("suerte/", views.lucky_view, name="lucky"),
    path("sumar/", views.submission_view, name="submit"),
    path("contacto/whatsapp/", views.contact_whatsapp_view, name="contact_whatsapp"),
    path("api/buscar/sugerencias/", views.search_suggestions_api, name="suggestions_api"),
]
