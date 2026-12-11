"""UI tests for the shareddata app"""

from django.urls import reverse
from django.utils import timezone

from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.common.by import By

# Projectroles dependency
from projectroles.tests.base import SiteUITestBase

import shareddata.constants as dc
from shareddata.tests.test_models import (
    SharedDataSetMixin,
    DATA_TITLE,
    DATA_DESC,
)


# Local constant
ROW_CLASS = 'sodar-sd-list-row'
EMPTY_TD_CLASS = 'sodar-sd-list-td-empty'
DATE_TD_CLASS = 'sodar-sd-list-td-date'
STATUS_TD_CLASS = 'sodar-sd-list-td-status'
INFO_ICON_CLASS = 'sodar-sd-list-icon-info'
INFO_TEXT = 'Status info goes here'


class ShareddataUITestBase(SharedDataSetMixin, SiteUITestBase):
    """Base class for shareddata UI testing"""

    def setUp(self):
        super().setUp()
        # Create data set
        self.data_set = self.make_data_set(
            title=DATA_TITLE,
            category=dc.DATA_CAT_MISC,
            user=self.superuser,
            description=DATA_DESC,
        )


class TestSharedDataSetListView(ShareddataUITestBase):
    """Tests for SharedDataSetListView"""

    def setUp(self):
        super().setUp()
        self.url = reverse('shareddata:list')

    def test_render_superuser(self):
        """Test SharedDataSetListView rendering as superuser"""
        self.login_and_redirect(self.superuser, self.url)
        # TODO: Assert create button once implemented
        rows = self.selenium.find_elements(By.CLASS_NAME, ROW_CLASS)
        self.assertEqual(len(rows), 1)
        cols = rows[0].find_elements(By.TAG_NAME, 'td')
        self.assertEqual(len(cols), 6)
        with self.assertRaises(NoSuchElementException):
            self.selenium.find_element(By.ID, EMPTY_TD_CLASS)

    def test_render_regular_user(self):
        """Test rendering as regular user"""
        self.login_and_redirect(self.regular_user, self.url)
        # TODO: Assert create button once implemented
        rows = self.selenium.find_elements(By.CLASS_NAME, ROW_CLASS)
        self.assertEqual(len(rows), 1)
        cols = rows[0].find_elements(By.TAG_NAME, 'td')
        self.assertEqual(len(cols), 5)

    def test_render_empty(self):
        """Test rendering with no available sets"""
        self.data_set.delete()
        self.login_and_redirect(self.superuser, self.url)
        self.assertIsNotNone(self.selenium.find_element(By.ID, EMPTY_TD_CLASS))

    def test_status_init(self):
        """Test status rendering for init status"""
        self.login_and_redirect(self.superuser, self.url)
        date_col = self.selenium.find_element(By.CLASS_NAME, DATE_TD_CLASS)
        self.assertEqual(date_col.text, 'N/A')
        self.assertIn('text-muted', date_col.get_attribute('class'))
        status_col = self.selenium.find_element(By.CLASS_NAME, STATUS_TD_CLASS)
        self.assertEqual(status_col.text, dc.DATA_STATUS_CREATED)
        self.assertIn(
            'bg-secondary text-white', status_col.get_attribute('class')
        )
        with self.assertRaises(NoSuchElementException):
            self.selenium.find_element(By.ID, INFO_ICON_CLASS)

    def test_status_failed(self):
        """Test status rendering for failed status"""
        self.data_set.valid_status = dc.DATA_STATUS_FAILED
        self.data_set.save()
        self.login_and_redirect(self.superuser, self.url)
        col = self.selenium.find_element(By.CLASS_NAME, STATUS_TD_CLASS)
        self.assertEqual(col.text, dc.DATA_STATUS_FAILED)
        self.assertIn('bg-danger text-white', col.get_attribute('class'))

    def test_status_ok(self):
        """Test status rendering for ok status"""
        self.data_set.valid_status = dc.DATA_STATUS_VALIDATED
        self.data_set.save()
        self.login_and_redirect(self.superuser, self.url)
        col = self.selenium.find_element(By.CLASS_NAME, STATUS_TD_CLASS)
        self.assertEqual(col.text, dc.DATA_STATUS_VALIDATED)
        self.assertIn('bg-success text-white', col.get_attribute('class'))

    def test_status_validating(self):
        """Test status rendering for validating status"""
        self.data_set.valid_status = dc.DATA_STATUS_VALIDATING
        self.data_set.save()
        self.login_and_redirect(self.superuser, self.url)
        col = self.selenium.find_element(By.CLASS_NAME, STATUS_TD_CLASS)
        self.assertEqual(col.text, dc.DATA_STATUS_VALIDATING)
        self.assertIn('bg-warning', col.get_attribute('class'))

    def test_info(self):
        """Test status info rendering"""
        self.data_set.valid_status = dc.DATA_STATUS_VALIDATED
        self.data_set.valid_info = INFO_TEXT
        self.data_set.save()
        self.login_and_redirect(self.superuser, self.url)
        icon = self.selenium.find_element(By.CLASS_NAME, INFO_ICON_CLASS)
        self.assertEqual(icon.get_attribute('data-original-title'), INFO_TEXT)

    def test_date_validate(self):
        """Test validation date rendering"""
        self.data_set.valid_status = dc.DATA_STATUS_VALIDATED
        self.data_set.date_validate = timezone.now()
        self.data_set.save()
        self.login_and_redirect(self.superuser, self.url)
        col = self.selenium.find_element(By.CLASS_NAME, DATE_TD_CLASS)
        self.assertEqual(
            col.text,
            self.data_set.date_validate.astimezone(
                timezone.get_default_timezone()
            ).strftime('%Y-%m-%d %H:%M'),
        )
        self.assertNotIn('text-muted', col.get_attribute('class'))
