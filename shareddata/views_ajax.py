"""Ajax API views for the shareddata app"""

import zoneinfo

from django.conf import settings

from rest_framework.response import Response

# Projectroles dependency
from projectroles.views_ajax import SODARBasePermissionAjaxView

from shareddata.models import SharedDataSet


class SharedDataSetStatusAjaxView(SODARBasePermissionAjaxView):
    """View to get shared data set statuses"""

    http_method_names = ['get']
    permission_required = 'shareddata.view_list'

    def get(self, request, *args, **kwargs):
        data_sets = SharedDataSet.objects.order_by('pk')
        ret = {}
        for s in data_sets:
            ret[str(s.sodar_uuid)] = {
                'valid_status': s.valid_status,
                'valid_info': s.valid_info,
                'date_validate': s.date_validate.astimezone(
                    zoneinfo.ZoneInfo(settings.TIME_ZONE)
                ).strftime('%Y-%m-%d %H:%M')
                if s.date_validate
                else '',
            }
        return Response({'data_sets': ret}, status=200)
