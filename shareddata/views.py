"""Views for the shareddata app"""

from django.contrib import messages
from django.urls import reverse
from django.views.generic import CreateView, DetailView, ListView, UpdateView

# Projectroles dependency
from projectroles.views import CurrentUserFormMixin, LoggedInPermissionMixin

from shareddata.forms import SharedDataSetForm
from shareddata.models import SharedDataSet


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
