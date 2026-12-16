"""URL patterns for the shareddata app"""

from django.urls import path

from shareddata import views, views_ajax

app_name = 'shareddata'

# UI views
urls_ui = [
    path(
        route='list',
        view=views.SharedDataSetListView.as_view(),
        name='list',
    ),
    path(
        route='detail/<uuid:shareddataset>',
        view=views.SharedDataSetDetailView.as_view(),
        name='detail',
    ),
    path(
        route='create',
        view=views.SharedDataSetCreateView.as_view(),
        name='create',
    ),
    path(
        route='create/<uuid:shareddataset>',
        view=views.SharedDataSetUpdateView.as_view(),
        name='update',
    ),
    path(
        route='delete/<uuid:shareddataset>',
        view=views.SharedDataSetDeleteView.as_view(),
        name='delete',
    ),
    path(
        route='validate/<uuid:shareddataset>',
        view=views.SharedDataSetValidateView.as_view(),
        name='validate',
    ),
]

# Ajax views
urls_ajax = [
    path(
        route='ajax/status',
        view=views_ajax.SharedDataSetStatusAjaxView.as_view(),
        name='ajax_status',
    ),
]

urlpatterns = urls_ui + urls_ajax
