"""Tests for UI views in the shareddata app"""

from django.forms import HiddenInput
from django.urls import reverse

from test_plus.test import TestCase

# Projectroles dependency
from projectroles.forms import SODARUserAutocompleteWidget, EMPTY_CHOICE_LABEL

import shareddata.constants as dc
from shareddata.models import DataSetCategory
from shareddata.tests.test_models import (
    DataSetCategoryMixin,
    SharedDataSetMixin,
    DATA_TITLE,
    DATA_DESC,
)


class ShareddataViewTestBase(
    DataSetCategoryMixin, SharedDataSetMixin, TestCase
):
    """Base class for shareddata view testing"""

    def setUp(self):
        # Create users
        self.superuser = self.make_user('superuser')
        self.superuser.is_superuser = True
        self.superuser.save()
        self.user_regular = self.make_user('user_regular')
        # Init data set categories
        self.init_data_set_categories()
        # Create data set
        self.data_set = self.make_data_set(
            title=DATA_TITLE,
            category=dc.DATA_CAT_MISC,
            user=self.superuser,
            description=DATA_DESC,
        )


class TestSharedDataSetListView(ShareddataViewTestBase):
    """Tests for SharedDataSetListView"""

    def setUp(self):
        super().setUp()
        self.url = reverse('shareddata:list')

    def test_get(self):
        """Test SharedDataSetListView GET"""
        with self.login(self.superuser):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(response.context['object_list'])
        self.assertEqual(response.context['object_list'][0], self.data_set)


class TestSharedDataSetDetailView(ShareddataViewTestBase):
    """Tests for SharedDataSetDetailView"""

    def setUp(self):
        super().setUp()
        self.url = reverse(
            'shareddata:detail',
            kwargs={'shareddataset': self.data_set.sodar_uuid},
        )

    def test_get(self):
        """Test SharedDataSetDetailView GET"""
        with self.login(self.superuser):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['object'], self.data_set)


class TestSharedDataSetCreateView(ShareddataViewTestBase):
    """Tests for SharedDataSetCreateView"""

    def setUp(self):
        super().setUp()
        self.url = reverse('shareddata:create')

    def test_get(self):
        """Test SharedDataSetCreateView GET"""
        with self.login(self.superuser):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

        form = response.context['form']
        self.assertIsNotNone(form.fields['title'])
        self.assertIsNotNone(form.fields['category'])
        self.assertIsNotNone(form.fields['manage_user'])
        self.assertIsNotNone(form.fields['description'])

        choices = [(None, EMPTY_CHOICE_LABEL)]
        choices += [
            (c.pk, c.name) for c in DataSetCategory.objects.order_by('name')
        ]
        self.assertEqual(form.fields['category'].widget.choices, choices)
        self.assertIsInstance(form.fields['user'].widget, HiddenInput)
        self.assertIsInstance(
            form.fields['manage_user'].widget, SODARUserAutocompleteWidget
        )

    # For POST tests, see test_views_taskflow


class TestSharedDataSetUpdateView(ShareddataViewTestBase):
    """Tests for SharedDataSetUpdateView"""

    def setUp(self):
        super().setUp()
        self.url = reverse(
            'shareddata:update',
            kwargs={'shareddataset': self.data_set.sodar_uuid},
        )

    def test_get(self):
        """Test SharedDataSetUpdateView GET"""
        with self.login(self.superuser):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        form = response.context['form']
        # Upload user widget is hidden on update
        self.assertIsInstance(form.fields['manage_user'].widget, HiddenInput)

    # For POST tests, see test_views_taskflow


class TestSharedDataSetDeleteView(ShareddataViewTestBase):
    """Tests for SharedDataSetDeleteView"""

    def setUp(self):
        super().setUp()
        self.url = reverse(
            'shareddata:delete',
            kwargs={'shareddataset': self.data_set.sodar_uuid},
        )

    def test_get(self):
        """Test SharedDataSetDeleteView GET"""
        with self.login(self.superuser):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    # For POST tests, see test_views_taskflow
