"""Template tags for the shareddata app"""

from django import template

import shareddata.constants as dc
from shareddata.models import SharedDataSet


register = template.Library()


# Local constants
STATUS_CLASSES = {
    dc.DATA_STATUS_FAILED: 'bg-danger text-white',
    dc.DATA_STATUS_CREATED: 'bg-secondary text-white',
    dc.DATA_STATUS_VALIDATED: 'bg-success text-white',
    dc.DATA_STATUS_VALIDATING: 'bg-warning',
}


@register.simple_tag
def get_data_set_status_class(data_set: SharedDataSet) -> str:
    """
    Return class for data set status cell.

    :param data_set: SharedDataSet object
    :return: string
    """
    return STATUS_CLASSES.get(data_set.valid_status, '')
