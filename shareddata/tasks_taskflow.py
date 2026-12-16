"""Taskflow tasks for the shareddata app"""

from django.utils import timezone

# Taskflowbackend dependency
from taskflowbackend.tasks.sodar_tasks import SODARBaseTask

import shareddata.constants as dc
from shareddata.models import SharedDataSet


# TODO: Add user alerts and email (timeboxed out of initial implementation)
class SetSharedDataSetStatusTask(SODARBaseTask):
    """Set LandingZone SharedDataSet"""

    def execute(
        self,
        data_set: SharedDataSet,
        status: str,
        status_info: str,
        *args,
        **kwargs,
    ):
        data_set.set_status(status, status_info)
        if status == dc.DATA_STATUS_VALIDATED:
            data_set.date_validate = timezone.now()
        else:
            data_set.date_validate = None
        data_set.save()  # TODO: We save twice now, not optimal, refactor
        self.data_modified = True
        super().execute(*args, **kwargs)

    def revert(
        self,
        data_set: SharedDataSet,
        status: str,
        status_info: str,
        *args,
        **kwargs,
    ):
        pass  # Disabled, call ReverSharedDataSetStatusTask to revert


class RevertSharedDataSetFailTask(SODARBaseTask):
    """Set SharedDataSet status in case of failure"""

    def execute(
        self,
        data_set: SharedDataSet,
        info_prefix: str,
        *args,
        **kwargs,
    ):
        super().execute(*args, **kwargs)

    def revert(
        self,
        data_set: SharedDataSet,
        info_prefix: str,
        *args,
        **kwargs,
    ):
        status_info = info_prefix
        for k, v in kwargs['flow_failures'].items():
            status_info += ': '
            status_info += str(v.exception) if v.exception else 'unknown error'
        data_set.set_status(dc.DATA_STATUS_FAILED, status_info)
