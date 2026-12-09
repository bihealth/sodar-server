"""URL patterns for the shareddata app"""

from django.urls import path

from shareddata import views

app_name = 'shareddata'

# UI views
urls_ui = [
    path(
        route='list',
        view=views.SharedDataListView.as_view(),
        name='list',
    ),
    path(
        route='detail/<uuid:shareddataset>',
        view=views.SharedDataDetailView.as_view(),
        name='detail',
    ),
    path(
        route='create',
        view=views.SharedDataCreateView.as_view(),
        name='create',
    ),
]

urlpatterns = urls_ui
