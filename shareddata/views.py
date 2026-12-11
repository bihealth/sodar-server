"""Views for the shareddata app"""

from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

# Projectroles dependency
from projectroles.plugins import PluginAPI
from projectroles.views import CurrentUserFormMixin, LoggedInPermissionMixin

from shareddata.forms import SharedDataSetForm
from shareddata.models import SharedDataSet


plugin_api = PluginAPI()


# Local constants
APP_NAME = 'shareddata'


class SharedDataSetListView(LoggedInPermissionMixin, ListView):
    """Shared data set list view"""

    model = SharedDataSet
    paginate_by = 15
    permission_required = 'shareddata.view_list'
    template_name = 'shareddata/list.html'

    def get_queryset(self):
        return SharedDataSet.objects.all().order_by('title')


class SharedDataSetDetailView(LoggedInPermissionMixin, DetailView):
    """Shared data set detail view"""

    model = SharedDataSet
    permission_required = 'shareddata.view_detail'
    slug_field = 'sodar_uuid'
    slug_url_kwarg = 'shareddataset'
    template_name = 'shareddata/detail.html'


class SharedDataSetCreateView(
    LoggedInPermissionMixin,
    CurrentUserFormMixin,
    CreateView,
):
    """Shared data set creation view"""

    form_class = SharedDataSetForm
    model = SharedDataSet
    permission_required = 'shareddata.create'
    template_name = 'shareddata/form.html'

    def get_success_url(self):
        messages.success(self.request, 'Data set created.')
        return reverse('shareddata:list')


class SharedDataSetUpdateView(
    LoggedInPermissionMixin,
    CurrentUserFormMixin,
    UpdateView,
):
    """Shared data set update view"""

    form_class = SharedDataSetForm
    model = SharedDataSet
    permission_required = 'shareddata.update'
    slug_field = 'sodar_uuid'
    slug_url_kwarg = 'shareddataset'
    template_name = 'shareddata/form.html'

    def get_success_url(self):
        messages.success(self.request, 'Data set updated.')
        return reverse('shareddata:list')


class SharedDataSetDeleteView(LoggedInPermissionMixin, DeleteView):
    """Shared data set deletion view"""

    model = SharedDataSet
    permission_required = 'shareddata.delete'
    slug_field = 'sodar_uuid'
    slug_url_kwarg = 'shareddataset'

    def post(self, request, *args, **kwargs):
        # TODO: Handle unavailable irods backend gracefully
        irods_backend = plugin_api.get_backend_api('omics_irods')
        timeline = plugin_api.get_backend_api('timeline_backend')
        obj = self.get_object()
        set_path = irods_backend.get_path(obj)

        with irods_backend.get_session() as irods:
            irods.collections.remove(set_path, force=True, recursive=True)
        obj.delete()

        if timeline:
            tl_event = timeline.add_event(
                project=None,
                app_name=APP_NAME,
                user=request.user,
                event_name='data_set_delete',
                description='delete data set {data_set}',
                status_type=timeline.TL_STATUS_OK,
            )
            tl_event.add_object(obj=obj, label='data_set', name=obj.title)

        messages.success(self.request, 'Data set deleted.')
        return redirect(reverse('shareddata:list'))
