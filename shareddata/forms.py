"""Forms for the shareddata app"""

from django import forms

# Projectroles dependency
from projectroles.forms import (
    SODARMartorWidget,
    SODARUserChoiceField,
    EMPTY_CHOICE_LABEL,
)
from projectroles.plugins import PluginAPI

from shareddata.models import DataSetCategory, SharedDataSet


plugin_api = PluginAPI()


# Local constants
APP_NAME = 'shareddata'


class SharedDataSetForm(forms.ModelForm):
    """Form for shared data set creation and updating"""

    #: Current user from request
    current_user = None

    #: Default manage_user field
    manage_user = SODARUserChoiceField(
        label='Managing user',
        help_text='User with upload and modification access to the data set '
        '(optional)',
        required=False,
    )

    class Meta:
        model = SharedDataSet
        fields = ['title', 'category', 'user', 'manage_user', 'description']

    def __init__(self, current_user=None, *args, **kwargs):
        """Override for form initialization"""
        super().__init__(*args, **kwargs)
        self.current_user = current_user

        # Set up form
        self.fields['category'].widget = forms.Select()
        self.fields['category'].widget.choices = [
            (None, EMPTY_CHOICE_LABEL)
        ] + [(c.pk, c.name) for c in DataSetCategory.objects.order_by('name')]
        self.fields['user'].widget = forms.HiddenInput()
        self.fields['description'].widget = SODARMartorWidget()

        # Create/update override
        if not self.instance.pk:
            self.initial['user'] = self.current_user
        else:  # Update
            self.fields['manage_user'].widget = forms.HiddenInput()
            if self.instance.manage_user:
                self.initial['manage_user'] = (
                    self.instance.manage_user.sodar_uuid
                )
            else:
                self.initial['manage_user'] = None
            self.initial['manage_user'] = self.instance.manage_user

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
            'category': obj.category.name,
        }
        submit_ok = True
        ex = None

        if create:
            if obj.manage_user:
                flow_data['manage_user'] = obj.manage_user.username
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
            tl_extra = {'title': obj.title, 'category': obj.category.name}
            if create:
                tl_extra['manage_user'] = (
                    str(obj.manage_user.sodar_uuid) if obj.manage_user else None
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
