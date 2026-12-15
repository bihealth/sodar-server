"""Tests for Ajax AP views in the shareddata app"""

import zoneinfo

from django.conf import settings
from django.urls import reverse
from django.utils import timezone

from test_plus.test import TestCase

import shareddata.constants as dc
from shareddata.tests.test_models import (
    DataSetCategoryMixin,
    SharedDataSetMixin,
    DATA_TITLE,
)


# Local constants
DATA_TITLE2 = DATA_TITLE + ' 2'


class TestSharedDataSetStatusAjaxView(
    DataSetCategoryMixin, SharedDataSetMixin, TestCase
):
    """Tests for SharedDataSetStatusAjaxView"""

    def setUp(self):
        # Create user
        self.superuser = self.make_user('superuser')
        self.superuser.is_superuser = True
        self.superuser.save()
        # Init data set categories
        self.init_data_set_categories()
        self.url = reverse('shareddata:ajax_status')

    def test_get(self):
        """Test SharedDataSetStatusAjaxView GET"""
        data_set = self.make_data_set(
            title=DATA_TITLE,
            category=dc.DATA_CAT_MISC,
            user=self.superuser,
            description='',
        )
        data_set2 = self.make_data_set(
            title=DATA_TITLE2,
            category=dc.DATA_CAT_MISC,
            user=self.superuser,
            description='',
            valid_status=dc.DATA_STATUS_VALIDATED,
            valid_info='Test info',
            date_validate=timezone.now(),
        )

        with self.login(self.superuser):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        exp = {
            str(data_set.sodar_uuid): {
                'valid_status': dc.DATA_STATUS_CREATED,
                'valid_info': '',
                'date_validate': '',
            },
            str(data_set2.sodar_uuid): {
                'valid_status': dc.DATA_STATUS_VALIDATED,
                'valid_info': 'Test info',
                'date_validate': data_set2.date_validate.astimezone(
                    zoneinfo.ZoneInfo(settings.TIME_ZONE)
                ).strftime('%Y-%m-%d %H:%M'),
            },
        }
        self.assertEqual(response.data['data_sets'], exp)

    def test_get_empty(self):
        """Test GET with no data sets"""
        with self.login(self.superuser):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {'data_sets': {}})
