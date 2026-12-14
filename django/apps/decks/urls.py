"""
Deck/card URLs. Versioning (`/api/v1/`) is applied once in `core/urls.py`,
in this module's `include()` — the same pattern as the `API_PREFIX` used by
the FastAPI microservices.
"""

from django.urls import path

from . import views

urlpatterns = [
    path("categories/", views.CategoryListCreateView.as_view(), name="category-list"),
    path(
        "categories/<str:category_id>/",
        views.CategoryDetailView.as_view(),
        name="category-detail",
    ),
    path("decks/", views.DeckListCreateView.as_view(), name="deck-list"),
    path(
        "decks/<str:deck_id>/statistics/",
        views.DeckStatisticsView.as_view(),
        name="deck-statistics",
    ),
    path(
        "decks/<str:deck_id>/export/",
        views.DeckExportView.as_view(),
        name="deck-export",
    ),
    path(
        "decks/export/<str:export_id>/status/",
        views.DeckExportStatusView.as_view(),
        name="deck-export-status",
    ),
    path("decks/<str:deck_id>/", views.DeckDetailView.as_view(), name="deck-detail"),
    path("cards/", views.CardListCreateView.as_view(), name="card-list"),
    path("cards/count/", views.CardCountView.as_view(), name="card-count"),
    path("cards/<str:card_id>/", views.CardDetailView.as_view(), name="card-detail"),
    path(
        "cards/<str:card_id>/review/",
        views.CardReviewView.as_view(),
        name="card-review",
    ),
    path("reviews/", views.CardReviewListView.as_view(), name="review-list"),
]
