from django.urls import path
from rest_framework.routers import DefaultRouter
from .views import (
    GenreViewSet,
    ContentPieceViewSet,
    NewsletterSubscriberViewSet,
    ContactMessageView,
    SeriesViewSet,
    HotPickViewSet,
    health_check,
    performance_check,
)

router = DefaultRouter()
router.register("genres", GenreViewSet, basename="genre")
router.register("content-pieces", ContentPieceViewSet, basename="content-piece")
router.register("newsletter", NewsletterSubscriberViewSet, basename="newsletter")
router.register("series", SeriesViewSet, basename="series")
router.register("hot-picks", HotPickViewSet, basename="hot-pick")

urlpatterns = router.urls + [
    path("contact/", ContactMessageView.as_view(), name="contact-message"),
    path("health/", health_check, name="health-check"),
    path("performance-check/", performance_check),
]
