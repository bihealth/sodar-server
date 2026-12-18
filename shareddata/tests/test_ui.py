"""UI tests for the shareddata app"""

from django.urls import reverse
from django.utils import timezone

from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.common.by import By

# Projectroles dependency
from projectroles.plugins import PluginAPI
from projectroles.tests.base import SiteUITestBase

import shareddata.constants as dc
from shareddata.tests.test_models import (
    DataSetCategoryMixin,
    SharedDataSetMixin,
    DATA_TITLE,
    DATA_DESC,
)


plugin_api = PluginAPI()


# Local constant
CREATE_BTN_ID = 'sodar-sd-set-btn-create'
ROW_CLASS = 'sodar-sd-list-row'
EMPTY_TD_CLASS = 'sodar-sd-list-td-empty'
MANAGE_TD_CLASS = 'sodar-sd-list-td-manage'
DATE_TD_CLASS = 'sodar-sd-list-td-date'
STATUS_TD_CLASS = 'sodar-sd-list-td-status'
# INFO_ICON_CLASS = 'sodar-sd-list-icon-info'
INFO_TEXT = 'Status info goes here'
EDIT_DROPDOWN_CLASS = 'sodar-sd-set-dropdown'


class ShareddataUITestBase(
    DataSetCategoryMixin, SharedDataSetMixin, SiteUITestBase
):
    """Base class for shareddata UI testing"""

    def setUp(self):
        super().setUp()
        self.init_data_set_categories()
        self.manage_user = self.make_user('manage_user')
        # Create data set
        self.data_set = self.make_data_set(
            title=DATA_TITLE,
            category=dc.DATA_CAT_MISC,
            user=self.superuser,
            manage_user=self.manage_user,
            description=DATA_DESC,
        )


class TestSharedDataSetListView(ShareddataUITestBase):
    """Tests for SharedDataSetListView"""

    def _get_edit_dd_btn(self):
        """Return edit dropdown button (assuming there is only one)"""
        return self.selenium.find_element(
            By.CLASS_NAME, EDIT_DROPDOWN_CLASS
        ).find_element(By.TAG_NAME, 'button')

    def setUp(self):
        super().setUp()
        self.url = reverse('shareddata:list')

    def test_render_superuser(self):
        """Test SharedDataSetListView rendering as superuser"""
        self.login_and_redirect(self.superuser, self.url)
        self.assertIsNotNone(self.selenium.find_element(By.ID, CREATE_BTN_ID))
        rows = self.selenium.find_elements(By.CLASS_NAME, ROW_CLASS)
        self.assertEqual(len(rows), 1)
        cols = rows[0].find_elements(By.TAG_NAME, 'td')
        self.assertEqual(len(cols), 7)
        with self.assertRaises(NoSuchElementException):
            self.selenium.find_element(By.ID, EMPTY_TD_CLASS)

    def test_render_regular_user(self):
        """Test rendering as regular user"""
        self.login_and_redirect(self.regular_user, self.url)
        with self.assertRaises(NoSuchElementException):
            self.selenium.find_element(By.ID, CREATE_BTN_ID)
        rows = self.selenium.find_elements(By.CLASS_NAME, ROW_CLASS)
        self.assertEqual(len(rows), 1)
        cols = rows[0].find_elements(By.TAG_NAME, 'td')
        self.assertEqual(len(cols), 7)
        with self.assertRaises(NoSuchElementException):
            self.selenium.find_element(By.CLASS_NAME, EDIT_DROPDOWN_CLASS)

    def test_render_manage_user(self):
        """Test rendering as manage user"""
        self.login_and_redirect(self.manage_user, self.url)
        with self.assertRaises(NoSuchElementException):
            self.selenium.find_element(By.ID, CREATE_BTN_ID)
        rows = self.selenium.find_elements(By.CLASS_NAME, ROW_CLASS)
        self.assertEqual(len(rows), 1)
        cols = rows[0].find_elements(By.TAG_NAME, 'td')
        self.assertEqual(len(cols), 7)
        self.assertIsNotNone(
            self.selenium.find_element(By.CLASS_NAME, EDIT_DROPDOWN_CLASS)
        )

    def test_render_empty(self):
        """Test rendering with no available sets"""
        self.data_set.delete()
        self.login_and_redirect(self.superuser, self.url)
        self.assertIsNotNone(self.selenium.find_element(By.ID, EMPTY_TD_CLASS))

    def test_manage_user(self):
        """Test manage_user rendering"""
        self.login_and_redirect(self.superuser, self.url)
        self.assertIsNotNone(self.selenium.find_element(By.ID, CREATE_BTN_ID))
        cell = self.selenium.find_element(By.CLASS_NAME, MANAGE_TD_CLASS)
        self.assertNotIn('text-muted', cell.get_attribute('class'))
        self.assertEqual(
            cell.find_element(By.TAG_NAME, 'a').text, self.manage_user.username
        )

    def test_manage_user_unset(self):
        """Test manage_user rendering with no user"""
        self.data_set.manage_user = None
        self.data_set.save()
        self.login_and_redirect(self.superuser, self.url)
        self.assertIsNotNone(self.selenium.find_element(By.ID, CREATE_BTN_ID))
        cell = self.selenium.find_element(By.CLASS_NAME, MANAGE_TD_CLASS)
        self.assertIn('text-muted', cell.get_attribute('class'))
        self.assertEqual(cell.text, 'N/A')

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
        # with self.assertRaises(NoSuchElementException):
        #     self.selenium.find_element(By.ID, INFO_ICON_CLASS)
        self.assertIsNone(self._get_edit_dd_btn().get_attribute('disabled'))

    def test_status_failed(self):
        """Test status rendering for failed status"""
        self.data_set.valid_status = dc.DATA_STATUS_FAILED
        self.data_set.save()
        self.login_and_redirect(self.superuser, self.url)
        col = self.selenium.find_element(By.CLASS_NAME, STATUS_TD_CLASS)
        self.assertEqual(col.text, dc.DATA_STATUS_FAILED)
        self.assertIn('bg-danger text-white', col.get_attribute('class'))
        self.assertIsNone(self._get_edit_dd_btn().get_attribute('disabled'))

    def test_status_ok(self):
        """Test status rendering for ok status"""
        self.data_set.valid_status = dc.DATA_STATUS_VALIDATED
        self.data_set.save()
        self.login_and_redirect(self.superuser, self.url)
        col = self.selenium.find_element(By.CLASS_NAME, STATUS_TD_CLASS)
        self.assertEqual(col.text, dc.DATA_STATUS_VALIDATED)
        self.assertIn('bg-success text-white', col.get_attribute('class'))
        self.assertIsNone(self._get_edit_dd_btn().get_attribute('disabled'))

    def test_status_validating(self):
        """Test status rendering for validating status"""
        self.data_set.valid_status = dc.DATA_STATUS_VALIDATING
        self.data_set.save()
        self.login_and_redirect(self.superuser, self.url)
        col = self.selenium.find_element(By.CLASS_NAME, STATUS_TD_CLASS)
        self.assertEqual(col.text, dc.DATA_STATUS_VALIDATING)
        self.assertIn('bg-warning', col.get_attribute('class'))
        # Edit dropdown should be disabled while validating
        self.assertIsNotNone(self._get_edit_dd_btn().get_attribute('disabled'))

    def test_info(self):
        """Test status info rendering"""
        self.data_set.valid_status = dc.DATA_STATUS_VALIDATED
        # self.data_set.valid_info = INFO_TEXT
        self.data_set.save()
        self.login_and_redirect(self.superuser, self.url)
        # icon = self.selenium.find_element(By.CLASS_NAME, INFO_ICON_CLASS)
        # self.assertEqual(icon.get_attribute('data-original-title'), INFO_TEXT)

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

    def test_irods_dropdown(self):
        """Test iRODS dropdown rendering"""
        irods_backend = PluginAPI.get_backend_api('omics_irods')
        set_path = irods_backend.get_path(self.data_set)
        self.login_and_redirect(self.superuser, self.url)
        elem = self.selenium.find_element(By.CLASS_NAME, 'sodar-irods-dropdown')
        self.assertEqual(
            elem.find_element(
                By.CLASS_NAME, 'sodar-irods-path-item'
            ).get_attribute('data-clipboard-text'),
            set_path,
        )


class TestSharedDataSetDetailView(ShareddataUITestBase):
    """Tests for SharedDataSetDetailView"""

    def setUp(self):
        super().setUp()
        self.url = reverse(
            'shareddata:detail',
            kwargs={'shareddataset': self.data_set.sodar_uuid},
        )

    def test_irods_dropdown(self):
        """Test iRODS dropdown rendering"""
        irods_backend = PluginAPI.get_backend_api('omics_irods')
        set_path = irods_backend.get_path(self.data_set)
        self.login_and_redirect(self.superuser, self.url)
        elem = self.selenium.find_element(By.CLASS_NAME, 'sodar-irods-dropdown')
        self.assertEqual(
            elem.find_element(
                By.CLASS_NAME, 'sodar-irods-path-item'
            ).get_attribute('data-clipboard-text'),
            set_path,
        )
