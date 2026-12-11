# Shareddata dependency
from shareddata.models import SharedDataSet

from taskflowbackend.flows.base_flow import BaseLinearFlow
from taskflowbackend.tasks import irods_tasks


class Flow(BaseLinearFlow):
    """Flow for updating a shared data set collection in iRODS"""

    def validate(self) -> bool:
        self.require_lock = False  # Project lock not required for this flow
        self.required_fields = ['data_set_uuid', 'title', 'category']
        self.supported_modes = ['sync']
        return super().validate()

    def build(self, force_fail: bool = False):
        data_set = SharedDataSet.objects.get(
            sodar_uuid=self.flow_data['data_set_uuid']
        )
        data_set_path = self.irods_backend.get_path(data_set)

        self.add_task(
            irods_tasks.SetCollectionMetadataTask(
                name='Update title metadata in data set collection',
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
                name='Update category metadata in data set collection',
                irods=self.irods,
                inject={
                    'path': data_set_path,
                    'name': 'category',
                    'value': self.flow_data['category'],
                },
                force_fail=force_fail,
            )
        )
