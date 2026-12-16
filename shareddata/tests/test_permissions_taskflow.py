"""Tests for shareddata UI view permissions with taskflow"""

from typing import Optional

from django.test import override_settings
from django.urls import reverse

# Taskflowbackend dependency
from taskflowbackend.tests.base import TaskflowPermissionTestBase

from shareddata.models import SharedDataSet
from shareddata.tests.test_models import (
    DataSetCategoryMixin,
    DATA_TITLE,
    DATA_DESC,
)


class TestSharedDataSetValidateView(
    DataSetCategoryMixin, TaskflowPermissionTestBase
):
    """Tests for SharedDataSetValidateView permissions with taskflow"""

    # TODO: Repetition with test_views_taskflow, refactor into general helper?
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
        self.regular_user = self.make_user('regular_user')
        self.manage_user = self.make_user('manage_user')
        self.data_set = self._make_data_set_taskflow()
        self.url = reverse(
            'shareddata:validate',
            kwargs={'shareddataset': self.data_set.sodar_uuid},
        )
        self.redirect_url = reverse('shareddata:list')

    def test_get(self):
        """Test SharedDataSetValidateView GET"""
        self.assert_response(
            self.url,
            [self.superuser, self.manage_user],
            302,
            redirect_user=self.redirect_url,
        )
        self.assert_response(self.url, [self.regular_user, self.anonymous], 302)

    @override_settings(PROJECTROLES_ALLOW_ANONYMOUS=True)
    def test_get_anon(self):
        """Test GET with anonymous access"""
        self.assert_response(self.url, self.anonymous, 302)
