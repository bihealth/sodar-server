"""Forms for the shareddata app"""

from django import forms

# Projectroles dependency
from projectroles.forms import (
    SODARMartorWidget,
    SODARUserChoiceField,
    EMPTY_CHOICE_LABEL,
)
# from projectroles.plugins import PluginAPI

import shareddata.constants as dc
from shareddata.models import SharedDataSet


class SharedDataSetForm(forms.ModelForm):
    """Form for shared data set creation and updating"""

    #: Current user from request
    current_user = None

    #: Default user_upload field
    user_upload = SODARUserChoiceField(
        label='Upload user',
        help_text='User with upload access to data set collection (optional)',
        required=False,
    )

    class Meta:
        model = SharedDataSet
        fields = ['title', 'category', 'user_upload', 'description']

    def __init__(self, current_user=None, *args, **kwargs):
        """Override for form initialization"""
        super().__init__(*args, **kwargs)
        self.current_user = current_user

        # Set up form
        self.fields['category'].widget = forms.Select()
        self.fields['category'].widget.choices = [
            (None, EMPTY_CHOICE_LABEL)
        ] + [(c, c) for c in dc.DATA_CATEGORIES]
        self.fields['description'].widget = SODARMartorWidget()

        # Update overrides
        if self.instance.pk:
            self.fields['user_upload'].widget = forms.HiddenInput()

    def save(self, *args, **kwargs):
        """Override of form saving function"""
        obj = super().save(commit=False)
        # Creation
        if not self.instance.pk:
            obj.user = self.current_user
            # TODO: Call creation taskflow synchronously here
        obj.save()
        return obj
