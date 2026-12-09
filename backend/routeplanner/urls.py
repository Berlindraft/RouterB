from django.urls import path

from . import views

urlpatterns = [
    path("", views.about, name="about"),
    path("health/", views.health, name="health"),
    path("api/routes/", views.create_route, name="route"),
    path("api/routes/<uuid:map_id>/map.svg", views.route_map, name="route-map"),
]
