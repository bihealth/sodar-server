"""Models for the shareddata app"""

import uuid

from django.db import models

import shareddata.constants as dc


class SharedDataSet(models.Model):
    """Non-project specific data set shared for users"""

    #: Data set title
    title = models.CharField(
        max_length=128,
        unique=False,
        help_text='Data set title, must be unique together with category',
    )

    #: Data set category
    category = models.CharField(
        blank=False,
        max_length=128,
        unique=False,
        help_text='Data set category, must be unique together with title',
    )

    #: Data set description (optional)
    description = models.TextField(
        unique=False,
        blank=True,
        help_text='Data set description (optional)',
    )

    #: Data set validation status
    valid_status = models.CharField(
        max_length=64,
        null=False,
        blank=False,
        default=dc.DATA_STATUS_NOT_VALIDATED,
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
        blank=True, help_text='DateTime of last data set validation'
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
        return f'{self.category} / {self.title} ({self.sodar_uuid})'

    def __repr__(self):
        values = [
            self.title,
            self.category,
            self.description,
            self.valid_status,
            self.valid_info,
            self.date_validate,
            self.date_modified,
            self.sodar_uuid,
        ]
        return 'SharedDataSet({})'.format(', '.join(repr(v) for v in values))
