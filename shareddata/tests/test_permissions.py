"""Tests for UI view permissions in the shareddata app"""

from django.test import override_settings
from django.urls import reverse

# Projectroles dependency
from projectroles.tests.base import SiteAppPermissionTestBase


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
