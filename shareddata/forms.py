"""Forms for the shareddata app"""

from django import forms

# Projectroles dependency
from projectroles.forms import (
    SODARMartorWidget,
    SODARUserChoiceField,
    EMPTY_CHOICE_LABEL,
)
from projectroles.plugins import PluginAPI

import shareddata.constants as dc
from shareddata.models import SharedDataSet


plugin_api = PluginAPI()


# Local constants
APP_NAME = 'shareddata'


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
        fields = ['title', 'category', 'user', 'user_upload', 'description']

    def __init__(self, current_user=None, *args, **kwargs):
        """Override for form initialization"""
        super().__init__(*args, **kwargs)
        self.current_user = current_user

        # Set up form
        self.fields['category'].widget = forms.Select()
        self.fields['category'].widget.choices = [
            (None, EMPTY_CHOICE_LABEL)
        ] + [(c, c) for c in dc.DATA_CATEGORIES]
        self.fields['user'].widget = forms.HiddenInput()
        self.fields['description'].widget = SODARMartorWidget()

        # Create/update override
        if not self.instance.pk:
            self.initial['user'] = self.current_user
        else:  # Update
            self.fields['user_upload'].widget = forms.HiddenInput()
            if self.instance.user_upload:
                self.initial['user_upload'] = (
                    self.instance.user_upload.sodar_uuid
                )
            else:
                self.initial['user_upload'] = None
            self.initial['user_upload'] = self.instance.user_upload

    def save(self, *args, **kwargs):
        """Override of form saving function"""
        # TODO: Handle unavailable irods/taskflow backends gracefully
        irods_backend = plugin_api.get_backend_api('omics_irods')
        taskflow = plugin_api.get_backend_api('taskflow')
        timeline = plugin_api.get_backend_api('timeline_backend')

        create = not self.instance.pk
        action = 'create' if create else 'update'
        obj = super().save(*args, **kwargs)  # Do full save to get UUID
        flow_data = {
            'data_set_uuid': str(obj.sodar_uuid),
            'title': obj.title,
            'category': obj.category,
        }
        submit_ok = True
        ex = None

        if create:
            if obj.user_upload:
                flow_data['user_upload'] = obj.user_upload.username
            try:
                taskflow.submit(
                    project=None,
                    user=self.current_user,
                    flow_name='data_set_create',
                    flow_data=flow_data,
                    async_mode=False,
                )
            except taskflow.FlowSubmitException as ex:
                obj.delete()
                raise ex
        else:  # Update
            try:
                taskflow.submit(
                    project=None,
                    user=self.current_user,
                    flow_name='data_set_update',
                    flow_data=flow_data,
                    async_mode=False,
                )
            except taskflow.FlowSubmitException as ex:
                ex = ex
                submit_ok = False

        if timeline:
            tl_desc = action + ' data set {data_set}'
            tl_extra = {'title': obj.title, 'category': obj.category}
            if create:
                tl_extra['user_upload'] = (
                    str(obj.user_upload.sodar_uuid) if obj.user_upload else None
                )
                tl_extra['irods_path'] = irods_backend.get_path(obj)
            tl_event = timeline.add_event(
                project=None,
                app_name=APP_NAME,
                user=self.current_user,
                event_name='data_set_' + action,
                description=tl_desc,
                status_type=timeline.TL_STATUS_OK
                if submit_ok
                else timeline.TL_STATUS_FAILED,
                status_desc=None if submit_ok else str(ex),
                extra_data=tl_extra,
            )
            tl_event.add_object(obj=obj, label='data_set', name=obj.title)

        if ex:  # Failure in submit
            raise ex
        obj.save()
        return obj
