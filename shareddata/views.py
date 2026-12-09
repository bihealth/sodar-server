"""Views for the shareddata app"""

from django.views.generic import ListView

# Projectroles dependency
from projectroles.views import LoggedInPermissionMixin

from shareddata.models import SharedDataSet


class SharedDataListView(LoggedInPermissionMixin, ListView):
    """Shared data set list view"""

    model = SharedDataSet
    paginate_by = 15
    permission_required = 'shareddata.view_list'
    template_name = 'shareddata/list.html'

    def get_queryset(self):
        return SharedDataSet.objects.all().order_by('title')
