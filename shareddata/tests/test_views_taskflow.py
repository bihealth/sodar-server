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


# Local constants
DATA_TITLE_UPDATE = 'Updated data set'
DATA_DESC_UPDATE = 'Updated description'


class TestSharedDataSetCreateView(TaskflowViewTestBase):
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


class TestSharedDataSetUpdateView(SharedDataSetMixin, TaskflowViewTestBase):
    """Tests for SharedDataSetUpdateView with Taskflow and iRODS"""

    def _assert_tl_count(self, count: int):
        """Assert timeline event count"""
        self.assertEqual(
            TimelineEvent.objects.filter(event_name='data_set_update').count(),
            count,
        )

    def setUp(self):
        super().setUp()
        self.user_upload = self.make_user('user_upload')

        # Create data set with taskflow
        create_data = {
            'title': DATA_TITLE,
            'category': dc.DATA_CAT_MISC,
            'user': self.user.pk,
            'user_upload': self.user_upload.sodar_uuid,
            'description': DATA_DESC,
        }
        with self.login(self.user):
            self.client.post(reverse('shareddata:create'), create_data)
        self.data_set = SharedDataSet.objects.first()

        self.url = reverse(
            'shareddata:update',
            kwargs={'shareddataset': self.data_set.sodar_uuid},
        )
        self.redirect_url = reverse('shareddata:list')
        self.post_data = {
            'title': DATA_TITLE_UPDATE,
            'category': dc.DATA_CAT_CRAM_REF,
            'user': self.user.pk,
            'user_upload': self.user_upload.sodar_uuid,
            'description': DATA_DESC_UPDATE,
        }
        self.set_path = self.irods_backend.get_path(self.data_set)

    def test_post(self):
        """Test SharedDataSetUpdateView POST"""
        self.assertEqual(SharedDataSet.objects.count(), 1)
        set_coll = self.irods.collections.get(self.set_path)
        self.assertEqual(set_coll.metadata.get_one('title').value, DATA_TITLE)
        self.assertEqual(
            set_coll.metadata.get_one('category').value, dc.DATA_CAT_MISC
        )

        with self.login(self.user):
            response = self.client.post(self.url, self.post_data)
            self.assertRedirects(response, self.redirect_url)

        self.assertEqual(SharedDataSet.objects.count(), 1)
        self.data_set.refresh_from_db()
        self.assertEqual(self.data_set.title, DATA_TITLE_UPDATE)
        self.assertEqual(self.data_set.category, dc.DATA_CAT_CRAM_REF)
        self.assertEqual(self.data_set.user, self.user)
        self.assertEqual(self.data_set.user_upload, self.user_upload)
        self.assertEqual(self.data_set.description, DATA_DESC_UPDATE)

        set_coll = self.irods.collections.get(self.set_path)
        self.assertEqual(
            set_coll.metadata.get_one('title').value, DATA_TITLE_UPDATE
        )
        self.assertEqual(
            set_coll.metadata.get_one('category').value, dc.DATA_CAT_CRAM_REF
        )

    def test_post_timeline(self):
        """Test POST for timeline event creation"""
        self._assert_tl_count(0)

        with self.login(self.user):
            response = self.client.post(self.url, self.post_data)
            self.assertRedirects(response, self.redirect_url)

        self._assert_tl_count(1)
        tl_event = TimelineEvent.objects.filter(
            event_name='data_set_update'
        ).first()
        self.assertEqual(tl_event.user, self.user)
        self.assertEqual(tl_event.get_status().status_type, 'OK')
        exp = {'title': DATA_TITLE_UPDATE, 'category': dc.DATA_CAT_CRAM_REF}
        self.assertEqual(tl_event.extra_data, exp)


# TODO: Add SharedDataSetDeleteView tests
