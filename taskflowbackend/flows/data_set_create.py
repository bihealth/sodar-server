# Shareddata dependency
from shareddata.models import SharedDataSet

from taskflowbackend.constants import (
    IRODS_ACCESS_READ_OBJ,
    IRODS_ACCESS_DELETE_OBJ,
    IRODS_GROUP_PUBLIC,
    IRODS_USER_TYPE_RODS,
)
from taskflowbackend.flows.base_flow import BaseLinearFlow
from taskflowbackend.tasks import irods_tasks


class Flow(BaseLinearFlow):
    """Flow for creating a shared data set collection in iRODS"""

    def validate(self) -> bool:
        self.require_lock = False  # Project lock not required for this flow
        # TODO: Replace data_set_uuid with data set iRODS path?
        self.required_fields = ['data_set_uuid', 'title', 'category']
        self.supported_modes = ['sync']
        return super().validate()

    def build(self, force_fail: bool = False):
        data_set = SharedDataSet.objects.get(
            sodar_uuid=self.flow_data['data_set_uuid']
        )
        root_path = self.irods_backend.get_shared_data_path()
        data_set_path = self.irods_backend.get_path(data_set)
        user_upload = self.flow_data.get('user_upload')

        self.add_task(
            irods_tasks.CreateCollectionTask(
                name='Create shared data root collection',
                irods=self.irods,
                inject={'path': root_path},
            )
        )
        self.add_task(
            irods_tasks.CreateCollectionTask(
                name=f'Create data set collection {data_set_path}',
                irods=self.irods,
                inject={'path': data_set_path},
            )
        )
        self.add_task(
            irods_tasks.SetCollectionMetadataTask(
                name='Add title metadata to data set collection',
                irods=self.irods,
                inject={
                    'path': data_set_path,
                    'name': 'title',
                    'value': self.flow_data['title'],
                },
            )
        )
        self.add_task(
            irods_tasks.SetCollectionMetadataTask(
                name='Add category metadata to data set collection',
                irods=self.irods,
                inject={
                    'path': data_set_path,
                    'name': 'category',
                    'value': self.flow_data['category'],
                },
            )
        )
        self.add_task(
            irods_tasks.SetInheritanceTask(
                name='Set inheritance to data set collection',
                irods=self.irods,
                inject={'path': data_set_path, 'inherit': True},
            )
        )
        self.add_task(
            irods_tasks.SetAccessTask(
                name='Set public user group read access to data set collection',
                irods=self.irods,
                inject={
                    'access_name': IRODS_ACCESS_READ_OBJ,
                    'path': data_set_path,
                    'user_name': IRODS_GROUP_PUBLIC,
                    'irods_backend': self.irods_backend,
                },
            )
        )
        if user_upload:
            self.add_task(
                irods_tasks.CreateUserTask(
                    name=f'Create upload user "{user_upload}" in iRODS',
                    irods=self.irods,
                    inject={
                        'user_name': user_upload,
                        'user_type': IRODS_USER_TYPE_RODS,
                    },
                )
            )
            self.add_task(
                irods_tasks.SetAccessTask(
                    name=f'Set upload user "{user_upload}" delete_object '
                    f'access to data set collection',
                    irods=self.irods,
                    inject={
                        'access_name': IRODS_ACCESS_DELETE_OBJ,
                        'path': data_set_path,
                        'user_name': user_upload,
                        'irods_backend': self.irods_backend,
                    },
                    force_fail=force_fail,
                )
            )
