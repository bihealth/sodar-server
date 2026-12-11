"""View tests in the shareddata app with taskflow"""

from django.urls import reverse

# Taskflowbackend dependency
from taskflowbackend.constants import (
    IRODS_ACCESS_READ_OBJ,
    IRODS_ACCESS_DELETE_OBJ,
    IRODS_GROUP_PUBLIC,
)
from taskflowbackend.tests.base import TaskflowViewTestBase

# Timeline dependency
from timeline.models import TimelineEvent

import shareddata.constants as dc
from shareddata.models import SharedDataSet
from shareddata.tests.test_models import (
    SharedDataSetMixin,
    DATA_TITLE,
    DATA_DESC,
)


class TestSharedDataSetCreateView(SharedDataSetMixin, TaskflowViewTestBase):
    """Tests for SharedDataSetCreateView with Taskflow and iRODS"""

    def setUp(self):
        super().setUp()
        self.user_upload = self.make_user('user_upload')
        self.url = reverse('shareddata:create')
        self.redirect_url = reverse('shareddata:list')
        self.post_data = {
            'title': DATA_TITLE,
            'category': dc.DATA_CAT_MISC,
            'user': self.user.pk,  # NOTE: pk for hidden input
            'user_upload': self.user_upload.sodar_uuid,
            'description': DATA_DESC,
        }
        self.shared_path = self.irods_backend.get_shared_data_path()

    def _assert_tl_count(self, count: int):
        """Assert timeline event count"""
        self.assertEqual(
            TimelineEvent.objects.filter(event_name='data_set_create').count(),
            count,
        )

    def test_post(self):
        """Test SharedDataSetCreateView POST"""
        self.assertEqual(SharedDataSet.objects.count(), 0)
        self.assertEqual(self.irods.collections.exists(self.shared_path), False)

        with self.login(self.user):
            response = self.client.post(self.url, self.post_data)
            self.assertRedirects(response, self.redirect_url)

        self.assertEqual(SharedDataSet.objects.count(), 1)
        obj = SharedDataSet.objects.first()
        self.assertEqual(obj.title, DATA_TITLE)
        self.assertEqual(obj.category, dc.DATA_CAT_MISC)
        self.assertEqual(obj.user, self.user)
        self.assertEqual(obj.user_upload, self.user_upload)

        set_path = self.irods_backend.get_path(obj)
        self.assertEqual(self.irods.collections.exists(set_path), True)
        set_coll = self.irods.collections.get(set_path)
        self.assertEqual(set_coll.inheritance, True)
        self.assertEqual(set_coll.metadata.get_one('title').value, obj.title)
        self.assertEqual(
            set_coll.metadata.get_one('category').value, obj.category
        )
        self.assert_irods_access(
            self.user_upload.username, set_coll, IRODS_ACCESS_DELETE_OBJ
        )
        self.assert_irods_access(
            IRODS_GROUP_PUBLIC, set_coll, IRODS_ACCESS_READ_OBJ
        )

    def test_post_timeline(self):
        """Test POST for timeline event creation"""
        self._assert_tl_count(0)

        with self.login(self.user):
            response = self.client.post(self.url, self.post_data)
            self.assertRedirects(response, self.redirect_url)

        self.assertEqual(SharedDataSet.objects.count(), 1)
        obj = SharedDataSet.objects.first()
        set_path = self.irods_backend.get_path(obj)

        self._assert_tl_count(1)
        tl_event = TimelineEvent.objects.filter(
            event_name='data_set_create'
        ).first()
        self.assertEqual(tl_event.user, self.user)
        self.assertEqual(tl_event.get_status().status_type, 'OK')
        exp = {
            'title': obj.title,
            'category': obj.category,
            'user_upload': str(self.user_upload.sodar_uuid),
            'irods_path': set_path,
        }
        self.assertEqual(tl_event.extra_data, exp)

    def test_post_no_user_upload(self):
        """Test POST without user_upload"""
        self.post_data['user_upload'] = ''
        self.assertEqual(SharedDataSet.objects.count(), 0)
        self.assertEqual(self.irods.collections.exists(self.shared_path), False)

        with self.login(self.user):
            response = self.client.post(self.url, self.post_data)
            self.assertRedirects(response, self.redirect_url)

        self.assertEqual(SharedDataSet.objects.count(), 1)
        obj = SharedDataSet.objects.first()
        self.assertEqual(obj.user_upload, None)

        set_path = self.irods_backend.get_path(obj)
        self.assertEqual(self.irods.collections.exists(set_path), True)
        set_coll = self.irods.collections.get(set_path)
        self.assert_irods_access(self.user_upload.username, set_coll, None)
        self.assert_irods_access(
            IRODS_GROUP_PUBLIC, set_coll, IRODS_ACCESS_READ_OBJ
        )
