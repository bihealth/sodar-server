"""Tests for UI view permissions in the shareddata app"""

from django.test import override_settings
from django.urls import reverse

# Projectroles dependency
from projectroles.tests.base import SiteAppPermissionTestBase

import shareddata.constants as dc
from shareddata.tests.test_models import (
    DataSetCategoryMixin,
    SharedDataSetMixin,
    DATA_TITLE,
    DATA_DESC,
)


class ShareddataPermissionTestBase(
    DataSetCategoryMixin, SharedDataSetMixin, SiteAppPermissionTestBase
):
    """Base class for shareddata permission tests"""

    def setUp(self):
        super().setUp()
        self.init_data_set_categories()
        self.manage_user = self.make_user('manage_user')


class TestSharedDataSetListView(ShareddataPermissionTestBase):
    """Tests for SharedDataSetListView permissions"""

    def setUp(self):
        super().setUp()
        self.url = reverse('shareddata:list')

    def test_get(self):
        """Test SharedDataSetListView GET"""
        self.assert_response(self.url, [self.superuser, self.regular_user], 200)
        self.assert_response(self.url, self.anonymous, 302)

    @override_settings(PROJECTROLES_ALLOW_ANONYMOUS=True)
    def test_get_anon(self):
        """Test GET with anonymous access"""
        self.assert_response(self.url, [self.superuser, self.regular_user], 200)
        self.assert_response(self.url, self.anonymous, 302)


class TestSharedDataSetDetailView(ShareddataPermissionTestBase):
    """Tests for SharedDataSetDetailView permissions"""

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
        """Test SharedDataSetDetailView GET"""
        self.assert_response(self.url, [self.superuser, self.regular_user], 200)
        self.assert_response(self.url, self.anonymous, 302)

    @override_settings(PROJECTROLES_ALLOW_ANONYMOUS=True)
    def test_get_anon(self):
        """Test GET with anonymous access"""
        self.assert_response(self.url, [self.superuser, self.regular_user], 200)
        self.assert_response(self.url, self.anonymous, 302)


class TestSharedDataSetCreateView(ShareddataPermissionTestBase):
    """Tests for SharedDataSetCreateView permissions"""

    def setUp(self):
        super().setUp()
        self.url = reverse('shareddata:create')

    def test_get(self):
        """Test SharedDataSetCreateView GET"""
        self.assert_response(self.url, [self.superuser], 200)
        self.assert_response(self.url, [self.regular_user, self.anonymous], 302)

    @override_settings(PROJECTROLES_ALLOW_ANONYMOUS=True)
    def test_get_anon(self):
        """Test GET with anonymous access"""
        self.assert_response(self.url, self.anonymous, 302)


class TestSharedDataSetUpdateView(ShareddataPermissionTestBase):
    """Tests for SharedDataSetUpdateView permissions"""

    def setUp(self):
        super().setUp()
        self.data_set = self.make_data_set(
            title=DATA_TITLE,
            category=dc.DATA_CAT_MISC,
            user=self.superuser,
            manage_user=self.manage_user,
            description=DATA_DESC,
        )
        self.url = reverse(
            'shareddata:update',
            kwargs={'shareddataset': self.data_set.sodar_uuid},
        )

    def test_get(self):
        """Test SharedDataSetUpdateView GET"""
        self.assert_response(self.url, [self.superuser, self.manage_user], 200)
        self.assert_response(self.url, [self.regular_user, self.anonymous], 302)

    @override_settings(PROJECTROLES_ALLOW_ANONYMOUS=True)
    def test_get_anon(self):
        """Test GET with anonymous access"""
        self.assert_response(self.url, self.anonymous, 302)


class TestSharedDataSetDeleteView(ShareddataPermissionTestBase):
    """Tests for SharedDataSetDeleteView permissions"""

    def setUp(self):
        super().setUp()
        # Create data set
        self.data_set = self.make_data_set(
            title=DATA_TITLE,
            category=dc.DATA_CAT_MISC,
            user=self.superuser,
            manage_user=self.manage_user,
            description=DATA_DESC,
        )
        self.url = reverse(
            'shareddata:delete',
            kwargs={'shareddataset': self.data_set.sodar_uuid},
        )

    def test_get(self):
        """Test SharedDataSetDeleteView GET"""
        self.assert_response(self.url, [self.superuser, self.manage_user], 200)
        self.assert_response(self.url, [self.regular_user, self.anonymous], 302)

    @override_settings(PROJECTROLES_ALLOW_ANONYMOUS=True)
    def test_get_anon(self):
        """Test GET with anonymous access"""
        self.assert_response(self.url, self.anonymous, 302)


# NOTE: For SharedDataSetValidateView tests, see test_permissions_taskflow
