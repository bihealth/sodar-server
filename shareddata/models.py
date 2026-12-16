"""Models for the shareddata app"""

import uuid

from typing import Optional

from django.conf import settings
from django.db import models

from martor.models import MartorField

import shareddata.constants as dc


# Access Django user model
AUTH_USER_MODEL = getattr(settings, 'AUTH_USER_MODEL', 'auth.User')


class DataSetCategory(models.Model):
    """Category for data sets"""

    #: Category name
    name = models.CharField(
        max_length=128,
        unique=True,
        help_text='Unique category name',
    )

    #: Data set description (optional)
    description = models.TextField(
        blank=True,
        help_text='Category description (optional)',
    )

    #: Built-in category
    builtin = models.BooleanField(default=False, help_text='Built-in category')

    #: DateTime of last category modification
    date_modified = models.DateTimeField(
        auto_now=True, help_text='DateTime of last category modification'
    )

    #: Category SODAR UUID
    sodar_uuid = models.UUIDField(
        default=uuid.uuid4, unique=True, help_text='Category SODAR UUID'
    )

    def __str__(self):
        return self.name

    def __repr__(self):
        values = [self.name, self.builtin, self.description]
        return 'DataSetCategory({})'.format(', '.join(repr(v) for v in values))


class SharedDataSet(models.Model):
    """Non-project specific data set shared for users"""

    #: Data set title
    title = models.CharField(
        max_length=128,
        unique=False,
        help_text='Data set title, must be unique together with category',
    )

    #: Data set category
    category = models.ForeignKey(
        DataSetCategory,
        related_name='shared_data_sets',
        null=False,
        unique=False,
        help_text='Data set category, must be unique together with title',
        on_delete=models.CASCADE,
    )

    #: Data set description (optional)
    description = MartorField(
        blank=True,
        help_text='Data set description (optional)',
    )

    #: User who created the data set
    user = models.ForeignKey(
        AUTH_USER_MODEL,
        related_name='shared_data_sets',
        help_text='User who created the data set',
        on_delete=models.CASCADE,
    )

    #: User with upload and modification access to the data set
    manage_user = models.ForeignKey(
        AUTH_USER_MODEL,
        null=True,
        related_name='shared_data_sets_upload',
        help_text='User with upload and modification access to the data set '
        '(optional)',
        on_delete=models.CASCADE,
    )

    #: Data set validation status
    valid_status = models.CharField(
        max_length=64,
        null=False,
        blank=False,
        default=dc.DATA_STATUS_CREATED,
        help_text='Data set validation status',
    )

    #: Data set validation information
    valid_info = models.TextField(
        blank=True,
        default='',
        help_text='Data set validation information',
    )

    #: DateTime of last data set validation
    date_validate = models.DateTimeField(
        blank=True, null=True, help_text='DateTime of last data set validation'
    )

    #: DateTime of last data set modification
    date_modified = models.DateTimeField(
        auto_now=True, help_text='DateTime of last data set modification'
    )

    #: Data set SODAR UUID
    sodar_uuid = models.UUIDField(
        default=uuid.uuid4, unique=True, help_text='Data set SODAR UUID'
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['category', 'title'],
                name='unique_category_title',
            ),
        ]
        ordering = ['category', 'title']

    def __str__(self):
        return f'{self.category}: {self.title}'

    def __repr__(self):
        values = [
            self.title,
            self.category,
            self.description,
            self.user,
            self.manage_user,
            self.valid_status,
            self.valid_info,
            self.date_validate,
            self.date_modified,
            self.sodar_uuid,
        ]
        return 'SharedDataSet({})'.format(', '.join(repr(v) for v in values))

    def set_status(self, valid_status: str, valid_info: Optional[str] = None):
        """
        Set validation status and optional status info for the data set.

        :param valid_status: Status type corresponding to app constants (string)
        :param valid_info: Status description
        """
        self.valid_status = valid_status
        self.valid_info = valid_info or ''
        self.save()
