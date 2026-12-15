"""View tests in the shareddata app with taskflow"""

from typing import Optional

from django.contrib.messages import get_messages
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
    DataSetCategoryMixin,
    DATA_TITLE,
    DATA_DESC,
)
from shareddata.views import VALIDATE_SUBMIT_OK_MSG


# Local constants
DATA_TITLE_UPDATE = 'Updated data set'
DATA_DESC_UPDATE = 'Updated description'
OBJ_NAME = 'test_file.txt'


class ShareddataTaskflowViewTestBase(
    DataSetCategoryMixin, TaskflowViewTestBase
):
    """Base class for SharedDataSet testing with taskflow"""

    #: Timeline event name for assertions
    tl_event_name = ''

    def _assert_tl_count(self, count: int):
        """Assert timeline event count"""
        self.assertEqual(
            TimelineEvent.objects.filter(event_name=self.tl_event_name).count(),
            count,
        )

    def _make_data_set_taskflow(self, data_override: Optional[dict] = None):
        post_data = {
            'title': DATA_TITLE,
            'category': self.data_cat_misc.pk,
            'user': self.user.pk,
            'manage_user': self.manage_user.sodar_uuid,
            'description': DATA_DESC,
        }
        if data_override:
            post_data.update(data_override)
        with self.login(self.user):
            self.client.post(reverse('shareddata:create'), post_data)
        return SharedDataSet.objects.order_by('-pk').first()

    def setUp(self):
        super().setUp()
        self.init_data_set_categories()
        self.manage_user = self.make_user('manage_user')
        self.shared_path = self.irods_backend.get_shared_data_path()
        self.redirect_url = reverse('shareddata:list')


class TestSharedDataSetCreateView(ShareddataTaskflowViewTestBase):
    """Tests for SharedDataSetCreateView with Taskflow and iRODS"""

    def setUp(self):
        super().setUp()
        self.tl_event_name = 'data_set_create'
        self.url = reverse('shareddata:create')
        self.post_data = {
            'title': DATA_TITLE,
            'category': self.data_cat_misc.pk,
            'user': self.user.pk,  # NOTE: pk for hidden input
            'manage_user': self.manage_user.sodar_uuid,
            'description': DATA_DESC,
        }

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
        self.assertEqual(obj.category, self.data_cat_misc)
        self.assertEqual(obj.user, self.user)
        self.assertEqual(obj.manage_user, self.manage_user)

        set_path = self.irods_backend.get_path(obj)
        self.assertEqual(self.irods.collections.exists(set_path), True)
        set_coll = self.irods.collections.get(set_path)
        self.assertEqual(set_coll.inheritance, True)
        self.assertEqual(set_coll.metadata.get_one('title').value, obj.title)
        self.assertEqual(
            set_coll.metadata.get_one('category').value, obj.category.name
        )
        self.assert_irods_access(
            self.manage_user.username, set_coll, IRODS_ACCESS_DELETE_OBJ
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
            'category': obj.category.name,
            'manage_user': str(self.manage_user.sodar_uuid),
            'irods_path': set_path,
        }
        self.assertEqual(tl_event.extra_data, exp)

    def test_post_no_manage_user(self):
        """Test POST without manage_user"""
        self.post_data['manage_user'] = ''
        self.assertEqual(SharedDataSet.objects.count(), 0)
        self.assertEqual(self.irods.collections.exists(self.shared_path), False)

        with self.login(self.user):
            response = self.client.post(self.url, self.post_data)
            self.assertRedirects(response, self.redirect_url)

        self.assertEqual(SharedDataSet.objects.count(), 1)
        obj = SharedDataSet.objects.first()
        self.assertEqual(obj.manage_user, None)

        set_path = self.irods_backend.get_path(obj)
        self.assertEqual(self.irods.collections.exists(set_path), True)
        set_coll = self.irods.collections.get(set_path)
        self.assert_irods_access(self.manage_user.username, set_coll, None)
        self.assert_irods_access(
            IRODS_GROUP_PUBLIC, set_coll, IRODS_ACCESS_READ_OBJ
        )


class TestSharedDataSetUpdateView(ShareddataTaskflowViewTestBase):
    """Tests for SharedDataSetUpdateView with Taskflow and iRODS"""

    def setUp(self):
        super().setUp()
        self.tl_event_name = 'data_set_update'
        self.data_set = self._make_data_set_taskflow()
        self.url = reverse(
            'shareddata:update',
            kwargs={'shareddataset': self.data_set.sodar_uuid},
        )
        self.post_data = {
            'title': DATA_TITLE_UPDATE,
            'category': self.data_cat_cram.pk,
            'user': self.user.pk,
            'manage_user': self.manage_user.sodar_uuid,
            'description': DATA_DESC_UPDATE,
        }
        self.set_path = self.irods_backend.get_path(self.data_set)

    def test_post(self):
        """Test SharedDataSetUpdateView POST"""
        self.assertEqual(SharedDataSet.objects.count(), 1)
        set_coll = self.irods.collections.get(self.set_path)
        self.assertEqual(set_coll.metadata.get_one('title').value, DATA_TITLE)
        self.assertEqual(
            set_coll.metadata.get_one('category').value, self.data_cat_misc.name
        )

        with self.login(self.user):
            response = self.client.post(self.url, self.post_data)
            self.assertRedirects(response, self.redirect_url)

        self.assertEqual(SharedDataSet.objects.count(), 1)
        self.data_set.refresh_from_db()
        self.assertEqual(self.data_set.title, DATA_TITLE_UPDATE)
        self.assertEqual(self.data_set.category, self.data_cat_cram)
        self.assertEqual(self.data_set.user, self.user)
        self.assertEqual(self.data_set.manage_user, self.manage_user)
        self.assertEqual(self.data_set.description, DATA_DESC_UPDATE)

        set_coll = self.irods.collections.get(self.set_path)
        self.assertEqual(
            set_coll.metadata.get_one('title').value, DATA_TITLE_UPDATE
        )
        self.assertEqual(
            set_coll.metadata.get_one('category').value, self.data_cat_cram.name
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
        exp = {'title': DATA_TITLE_UPDATE, 'category': self.data_cat_cram.name}
        self.assertEqual(tl_event.extra_data, exp)


class TestSharedDataSetDeleteView(ShareddataTaskflowViewTestBase):
    """Tests for SharedDataSetDeleteView with Taskflow and iRODS"""

    def setUp(self):
        super().setUp()
        self.tl_event_name = 'data_set_delete'
        self.data_set = self._make_data_set_taskflow()
        self.url = reverse(
            'shareddata:delete',
            kwargs={'shareddataset': self.data_set.sodar_uuid},
        )
        self.set_path = self.irods_backend.get_path(self.data_set)

    def test_post(self):
        """Test SharedDataSetDeleteView POST"""
        self.assertEqual(SharedDataSet.objects.count(), 1)
        self.assertEqual(self.irods.collections.exists(self.set_path), True)
        self._assert_tl_count(0)

        with self.login(self.user):
            response = self.client.post(self.url)
            self.assertRedirects(response, self.redirect_url)

        self.assertEqual(SharedDataSet.objects.count(), 0)
        self.assertEqual(self.irods.collections.exists(self.set_path), False)
        self.assertEqual(self.irods.collections.exists(self.shared_path), True)
        self._assert_tl_count(1)


class TestSharedDataSetValidateView(ShareddataTaskflowViewTestBase):
    """Tests for SharedDataSetValidateView with Taskflow and iRODS"""

    def setUp(self):
        super().setUp()
        self.tl_event_name = 'data_set_validate'
        self.data_set = self._make_data_set_taskflow()
        self.url = reverse(
            'shareddata:validate',
            kwargs={'shareddataset': self.data_set.sodar_uuid},
        )
        self.set_path = self.irods_backend.get_path(self.data_set)
        self.set_coll = self.irods.collections.get(self.set_path)

    def test_get(self):
        """Test SharedDataSetValidateView GET"""
        self.assertEqual(self.data_set.valid_status, dc.DATA_STATUS_CREATED)
        self.assertIsNone(self.data_set.date_validate)
        obj = self.make_irods_object(self.set_coll, OBJ_NAME)
        self.make_checksum_object(obj)
        self._assert_tl_count(0)

        with self.login(self.user):
            response = self.client.get(self.url)
            self.assertRedirects(response, self.redirect_url)
        self.assertEqual(
            str(list(get_messages(response.wsgi_request))[0]),
            VALIDATE_SUBMIT_OK_MSG,
        )

        self.data_set.refresh_from_db()
        self.assertEqual(self.data_set.valid_status, dc.DATA_STATUS_VALIDATED)
        self.assertIsNotNone(self.data_set.date_validate)
        self._assert_tl_count(1)
        self.assertEqual(
            TimelineEvent.objects.get(event_name=self.tl_event_name)
            .get_status()
            .status_type,
            'OK',
        )

    def test_get_no_checksum_irods(self):
        """Test GET with no checksum in iRODS"""
        obj = self.make_irods_object(self.set_coll, OBJ_NAME, checksum=False)
        self.make_checksum_object(obj)
        self.assertIsNone(obj.replicas[0].checksum)

        with self.login(self.user):
            response = self.client.get(self.url)
            self.assertRedirects(response, self.redirect_url)
        self.assertEqual(
            str(list(get_messages(response.wsgi_request))[0]),
            VALIDATE_SUBMIT_OK_MSG,
        )

        self.data_set.refresh_from_db()
        self.assertEqual(self.data_set.valid_status, dc.DATA_STATUS_VALIDATED)
        obj = self.irods.data_objects.get(obj.path)
        self.assertIsNotNone(obj.replicas[0].checksum)

    def test_get_no_checksum_file(self):
        """Test GET without checksum file in iRODS"""
        self.make_irods_object(self.set_coll, OBJ_NAME)
        # No checksum file

        with self.login(self.user):
            response = self.client.get(self.url)
            self.assertRedirects(response, self.redirect_url)
        self.assertNotEqual(
            str(list(get_messages(response.wsgi_request))[0]),
            VALIDATE_SUBMIT_OK_MSG,
        )

        self.data_set.refresh_from_db()
        self.assertEqual(self.data_set.valid_status, dc.DATA_STATUS_FAILED)
        self.assertIsNone(self.data_set.date_validate)
        self._assert_tl_count(1)
        self.assertEqual(
            TimelineEvent.objects.get(event_name=self.tl_event_name)
            .get_status()
            .status_type,
            'FAILED',
        )
