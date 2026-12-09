"""Tests for UI views in the shareddata app"""

from django.urls import reverse

from test_plus.test import TestCase

import shareddata.constants as dc
from shareddata.tests.test_models import (
    SharedDataSetMixin,
    DATA_TITLE,
    DATA_DESC,
)


class ShareddataViewTestBase(SharedDataSetMixin, TestCase):
    """Base class for shareddata view testing"""

    def setUp(self):
        # Create users
        self.superuser = self.make_user('superuser')
        self.superuser.is_superuser = True
        self.superuser.save()
        self.user_regular = self.make_user('user_regular')
        # Create data set
        self.data_set = self.make_data_set(
            title=DATA_TITLE,
            category=dc.DATA_CAT_MISC,
            user=self.superuser,
            description=DATA_DESC,
        )


class TestSharedDataListView(ShareddataViewTestBase):
    """Tests for SharedDataListView"""

    def setUp(self):
        super().setUp()
        self.url = reverse('shareddata:list')

    def test_get(self):
        """Test SharedDataListView GET"""
        with self.login(self.superuser):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(response.context['object_list'])
        self.assertEqual(response.context['object_list'][0], self.data_set)


class TestSharedDataDetailView(ShareddataViewTestBase):
    """Tests for SharedDataDetailView"""

    def setUp(self):
        super().setUp()
        self.url = reverse(
            'shareddata:detail',
            kwargs={'shareddataset': self.data_set.sodar_uuid},
        )

    def test_get(self):
        """Test SharedDataDetailView GET"""
        with self.login(self.superuser):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['object'], self.data_set)


# TODO: Add SharedDataCreateView tests
