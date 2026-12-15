"""Tests for models in the shareddata app"""

from datetime import datetime
from typing import Optional

from django.contrib.auth import get_user_model
from django.db.utils import IntegrityError
from django.forms.models import model_to_dict
from django.utils import timezone

from test_plus.test import TestCase

import shareddata.constants as dc
from shareddata.models import DataSetCategory, SharedDataSet


User = get_user_model()


# Local constants
DATA_TITLE = 'Test data set'
DATA_DESC = 'Test data set description'
DATA_VALID_INFO = 'Validation ok'


class DataSetCategoryMixin:
    """Helpers for DataSetCategory testing"""

    def init_data_set_categories(self):
        """Initialize built-in data set categories"""
        self.data_cat_cram = DataSetCategory.objects.get_or_create(
            name=dc.DATA_CAT_CRAM_REF, builtin=True
        )[0]
        self.data_cat_misc = DataSetCategory.objects.get_or_create(
            name=dc.DATA_CAT_MISC, builtin=True
        )[0]


class SharedDataSetMixin:
    """Helpers for SharedDataSet model testing"""

    @classmethod
    def make_data_set(
        cls,
        title: str,
        category: str,
        user: User,
        manage_user: Optional[User] = None,
        description: str = '',
        valid_status: str = dc.DATA_STATUS_CREATED,
        valid_info: str = '',
        date_validate: Optional[datetime] = None,
    ) -> SharedDataSet:
        """Create SharedDataSet object"""
        cat_obj = DataSetCategory.objects.get(name=category)
        return SharedDataSet.objects.create(
            title=title,
            category=cat_obj,
            user=user,
            manage_user=manage_user,
            description=description,
            valid_status=valid_status,
            valid_info=valid_info,
            date_validate=date_validate,
        )


class TestSharedDataSet(DataSetCategoryMixin, SharedDataSetMixin, TestCase):
    """Tests for the SharedDataSet model"""

    def setUp(self):
        self.init_data_set_categories()
        self.user = self.make_user('user')
        self.manage_user = self.make_user('manage_user')
        self.init_data = {
            'title': DATA_TITLE,
            'category': dc.DATA_CAT_MISC,
            'user': self.user,
            'manage_user': self.manage_user,
            'description': DATA_DESC,
        }

    def test_init(self):
        """Test SharedDataSet initialization"""
        obj = self.make_data_set(**self.init_data)
        exp = {
            'id': obj.pk,
            'title': DATA_TITLE,
            'category': self.data_cat_misc.pk,
            'user': self.user.pk,
            'manage_user': self.manage_user.pk,
            'description': DATA_DESC,
            'valid_status': dc.DATA_STATUS_CREATED,
            'valid_info': '',
            'date_validate': None,
            'sodar_uuid': obj.sodar_uuid,
        }
        self.assertEqual(model_to_dict(obj), exp)

    def test_init_valid_state(self):
        """Test init with validation state"""
        valid_date = timezone.now()
        obj = self.make_data_set(
            valid_status=dc.DATA_STATUS_VALIDATED,
            valid_info=DATA_VALID_INFO,
            date_validate=valid_date,
            **self.init_data,
        )
        self.assertEqual(obj.valid_status, dc.DATA_STATUS_VALIDATED)
        self.assertEqual(obj.valid_info, DATA_VALID_INFO)
        self.assertEqual(obj.date_validate, valid_date)

    def test_init_no_manage_user(self):
        """Test init with no manage_user"""
        self.init_data['manage_user'] = None
        obj = self.make_data_set(**self.init_data)
        self.assertEqual(obj.manage_user, None)

    def test_unique_constraint_differ(self):
        """Test unique category/title constraint with differing values"""
        self.make_data_set(**self.init_data)
        self.init_data['title'] = 'Second data set'
        obj = self.make_data_set(**self.init_data)
        self.assertIsInstance(obj, SharedDataSet)

    def test_unique_constraint_identical(self):
        """Test unique category/title constraint with identical values"""
        self.make_data_set(**self.init_data)
        with self.assertRaises(IntegrityError):
            self.make_data_set(**self.init_data)

    def test_str(self):
        """Test __str__()"""
        obj = self.make_data_set(**self.init_data)
        self.assertEqual(str(obj), f'{obj.category}: {obj.title}')

    def test_repr(self):
        """Test __repr__()"""
        obj = self.make_data_set(**self.init_data)
        vals = [
            f"'{obj.title}'",
            repr(obj.category),
            f"'{obj.description}'",
            repr(obj.user),
            repr(obj.manage_user),
            f"'{obj.valid_status}'",
            f"'{obj.valid_info}'",
            obj.date_validate,
            repr(obj.date_modified),
            repr(obj.sodar_uuid),
        ]
        exp = 'SharedDataSet({})'.format(', '.join(str(v) for v in vals))
        self.assertEqual(repr(obj), exp)

    def test_set_status(self):
        """Test set_status()"""
        obj = self.make_data_set(**self.init_data)
        self.assertEqual(obj.valid_status, dc.DATA_STATUS_CREATED)
        self.assertEqual(obj.valid_info, '')
        obj.set_status(dc.DATA_STATUS_VALIDATED, 'OK')
        self.assertEqual(obj.valid_status, dc.DATA_STATUS_VALIDATED)
        self.assertEqual(obj.valid_info, 'OK')

    def test_set_status_no_info(self):
        """Test set_status() without valid_info"""
        self.init_data['valid_info'] = 'Test'
        obj = self.make_data_set(**self.init_data)
        obj.set_status(dc.DATA_STATUS_VALIDATED)
        self.assertEqual(obj.valid_status, dc.DATA_STATUS_VALIDATED)
        self.assertEqual(obj.valid_info, '')  # Should be cleared
