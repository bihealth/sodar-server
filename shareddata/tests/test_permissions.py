"""Tests for UI view permissions in the shareddata app"""

from django.test import override_settings
from django.urls import reverse

# Projectroles dependency
from projectroles.tests.base import SiteAppPermissionTestBase

import shareddata.constants as dc
from shareddata.tests.test_models import (
    SharedDataSetMixin,
    DATA_TITLE,
    DATA_DESC,
)


class TestSharedDataListView(SiteAppPermissionTestBase):
    """Tests for SharedDataListView permissions"""

    def setUp(self):
        super().setUp()
        self.url = reverse('shareddata:list')

    def test_get(self):
        """Test SharedDataListView GET"""
        self.assert_response(self.url, [self.superuser, self.regular_user], 200)
        self.assert_response(self.url, self.anonymous, 302)

    @override_settings(PROJECTROLES_ALLOW_ANONYMOUS=True)
    def test_get_anon(self):
        """Test GET with anonymous access"""
        self.assert_response(self.url, [self.superuser, self.regular_user], 200)
        self.assert_response(self.url, self.anonymous, 302)


class TestSharedDataDetailView(SharedDataSetMixin, SiteAppPermissionTestBase):
    """Tests for SharedDataDetailView permissions"""

    def setUp(self):
        super().setUp()
        # Create data set
        self.data_set = self.make_data_set(
            title=DATA_TITLE,
            category=dc.DATA_CAT_MISC,
            user=self.superuser,
            description=DATA_DESC,
        )
        self.url = reverse(
            'shareddata:detail',
            kwargs={'shareddataset': self.data_set.sodar_uuid},
        )

    def test_get(self):
        """Test SharedDataDetailView GET"""
        self.assert_response(self.url, [self.superuser, self.regular_user], 200)
        self.assert_response(self.url, self.anonymous, 302)

    @override_settings(PROJECTROLES_ALLOW_ANONYMOUS=True)
    def test_get_anon(self):
        """Test GET with anonymous access"""
        self.assert_response(self.url, [self.superuser, self.regular_user], 200)
        self.assert_response(self.url, self.anonymous, 302)


# TODO: Add SharedDataCreateView tests
