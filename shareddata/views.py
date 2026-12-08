"""Views for the shareddata app"""

from django.views.generic import TemplateView

# Projectroles dependency
from projectroles.views import LoggedInPermissionMixin


# TODO: Change into ListView once model is added
class SharedDataListView(LoggedInPermissionMixin, TemplateView):
    """Data set view"""

    # model = SharedDataSet
    """
    paginate_by = getattr(
        settings, 'SHAREDDATA_PAGINATION', DEFAULT_PAGINATION
    )
    """
    permission_required = 'shareddata.view_list'
    template_name = 'shareddata/list.html'

    """
    def get_queryset(self):
        return SharedDataSet.objects.all().order_by('-pk')
    """
