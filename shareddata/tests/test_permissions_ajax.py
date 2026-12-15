"""Tests for Ajax API view permissions in the shareddata app"""

from django.test import override_settings
from django.urls import reverse

from shareddata.tests.test_permissions import ShareddataPermissionTestBase


class TestSharedDataSetStatusAjaxView(ShareddataPermissionTestBase):
    """Tests for SharedDataSetStatusAjaxView permissions"""

    def setUp(self):
        super().setUp()
        self.url = reverse('shareddata:ajax_status')

    def test_get(self):
        """Test SharedDataSetStatusAjaxView GET"""
        self.assert_response(self.url, [self.superuser, self.regular_user], 200)
        self.assert_response(self.url, self.anonymous, 403)

    @override_settings(PROJECTROLES_ALLOW_ANONYMOUS=True)
    def test_get_anon(self):
        """Test GET with anonymous access"""
        self.assert_response(self.url, [self.superuser, self.regular_user], 200)
        self.assert_response(self.url, self.anonymous, 403)
