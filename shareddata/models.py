"""Models for the shareddata app"""

import uuid

from django.db import models


# Local constants
DATA_CAT_CRAM_REF = 'CRAM Reference'
DATA_CAT_MISC = 'Miscellaneous'
DATA_STATUS_NOT_VALIDATED = 'NOT VALIDATED'
DATA_STATUS_FAILED = 'FAILED'
DATA_STATUS_OK = 'OK'


class SharedDataSet(models.Model):
    """Non-project specific data set shared for users"""

    #: Data set title
    title = models.CharField(
        max_length=128, unique=True, help_text='Data set title'
    )

    #: Data set category
    category = models.CharField(
        blank=False,
        max_length=128,
        unique=False,
        help_text='Data set category',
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
        default=DATA_STATUS_NOT_VALIDATED,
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
