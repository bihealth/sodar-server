# Taskflowbackend dependency
from taskflowbackend.constants import (
    IRODS_ACCESS_DELETE_OBJ,
    IRODS_ACCESS_READ_OBJ,
)
from taskflowbackend.flows.base_flow import BaseLinearFlow
from taskflowbackend.tasks import irods_tasks

import shareddata.constants as dc
import shareddata.tasks_taskflow as sc_tasks
from shareddata.models import SharedDataSet


class Flow(BaseLinearFlow):
    """Flow for validating a shared data set collection in iRODS"""

    def validate(self) -> bool:
        self.require_lock = False  # Project lock not required for this flow
        self.required_fields = ['data_set_uuid']
        self.supported_modes = ['sync', 'async']
        return super().validate()

    def build(self, force_fail: bool = False):
        data_set = SharedDataSet.objects.get(
            sodar_uuid=self.flow_data['data_set_uuid']
        )
        manage_user = None
        if data_set.manage_user:
            manage_user = data_set.manage_user.username

        data_set_path = self.irods_backend.get_path(data_set)
        chk_suffix = self.irods_backend.get_checksum_file_suffix()
        objs_all = self.irods_backend.get_objects(
            self.irods, data_set_path, include_checksum=True
        )
        obj_paths = [o['path'] for o in objs_all]
        objs_no_chk = [
            p for p in obj_paths if not p.lower().endswith(chk_suffix)
        ]
        objs_chk = [p for p in obj_paths if p.lower().endswith(chk_suffix)]
        obj_count = len(objs_no_chk)

        self.add_task(
            sc_tasks.RevertSharedDataSetFailTask(
                name='Set data set status to FAILED on revert',
                inject={
                    'data_set': data_set,
                    'info_prefix': 'Failed to validate data set files',
                },
            )
        )
        if manage_user:
            self.add_task(
                irods_tasks.SetAccessTask(
                    name=f'Set user "{manage_user}" read_object access '
                    f'for data set collection {data_set_path}',
                    irods=self.irods,
                    inject={
                        'access_name': IRODS_ACCESS_READ_OBJ,
                        'path': data_set_path,
                        'user_name': manage_user,
                        'irods_backend': self.irods_backend,
                    },
                )
            )
        self.add_task(
            sc_tasks.SetSharedDataSetStatusTask(
                name='Set data set status to VALIDATING (check)',
                inject={
                    'data_set': data_set,
                    'status': dc.DATA_STATUS_VALIDATING,
                    'status_info': 'Checking for availability of expected '
                    'files',
                },
            )
        )
        self.add_task(
            irods_tasks.BatchCheckFileExistTask(
                name='Batch check file and checksum file existence for zone '
                'data objects',
                irods=self.irods,
                inject={
                    'file_paths': objs_no_chk,
                    'chk_paths': objs_chk,
                    'root_path': data_set_path,
                    'chk_suffix': chk_suffix,
                },
            )
        )
        self.add_task(
            sc_tasks.SetSharedDataSetStatusTask(
                name='Set data set status to VALIDATING (calculate)',
                inject={
                    'data_set': data_set,
                    'status': dc.DATA_STATUS_VALIDATING,
                    'status_info': 'Calculating missing checksums in iRODS',
                },
            )
        )
        self.add_task(
            irods_tasks.BatchCalculateChecksumTask(
                name='Batch calculate missing checksums in iRODS',
                irods=self.irods,
                inject={
                    'landing_zone': None,
                    'file_paths': objs_no_chk,
                    'force': False,
                },
            )
        )
        self.add_task(
            sc_tasks.SetSharedDataSetStatusTask(
                name='Set data set status to VALIDATING (compare)',
                inject={
                    'data_set': data_set,
                    'status': dc.DATA_STATUS_VALIDATING,
                    'status_info': 'Validating file checksums',
                },
            )
        )
        self.add_task(
            irods_tasks.BatchValidateChecksumsTask(
                name='Batch validate checksums of data objects',
                irods=self.irods,
                inject={
                    'landing_zone': None,
                    'file_paths': objs_no_chk,
                    'root_path': data_set_path,
                    'irods_backend': self.irods_backend,
                },
            )
        )
        if manage_user:
            self.add_task(
                irods_tasks.SetAccessTask(
                    name=f'Set user "{manage_user}" delete_object access '
                    f'for data set collection {data_set_path}',
                    irods=self.irods,
                    inject={
                        'access_name': IRODS_ACCESS_DELETE_OBJ,
                        'path': data_set_path,
                        'user_name': manage_user,
                        'irods_backend': self.irods_backend,
                    },
                )
            )
        self.add_task(
            sc_tasks.SetSharedDataSetStatusTask(
                name='Set data set status to VALIDATED',
                inject={
                    'data_set': data_set,
                    'status': dc.DATA_STATUS_VALIDATED,
                    'status_info': 'Successfully validated {} file{}'.format(
                        obj_count, 's' if obj_count != 1 else ''
                    ),
                },
                force_fail=force_fail,
            )
        )
