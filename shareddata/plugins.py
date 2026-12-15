"""Plugins for the shareddata app"""

from typing import Optional, Union
from uuid import UUID

from django.urls import reverse

# Projectroles dependency
from projectroles.plugins import SiteAppPluginPoint, PluginObjectLink

from shareddata.models import SharedDataSet
from shareddata.urls import urlpatterns


class SiteAppPlugin(SiteAppPluginPoint):
    """Projectroles plugin for registering the app"""

    #: Name (slug-safe, used in URLs)
    name = 'shareddata'

    #: Title (used in templates)
    title = 'Shared Data'

    #: App URLs
    urls = urlpatterns

    #: Iconify icon
    icon = 'mdi:folder-account'

    #: Description string
    description = (
        'Non-project specific datasets shared to site users by administrators'
    )

    #: Entry point URL ID
    entry_point_url_id = 'shareddata:list'

    #: Required permission for displaying the app
    app_permission = 'shareddata.view_list'

    #: Names of plugin specific Django settings to display in siteinfo
    # info_settings = []

    def get_object_link(
        self, model_str: str, uuid: Union[str, UUID]
    ) -> Optional[PluginObjectLink]:
        """
        Return URL referring to an object used by the app, along with a name to
        be shown to the user for linking.

        :param model_str: Object class (string)
        :param uuid: sodar_uuid of the referred object
        :return: PluginObjectLink or None if not found
        """
        if model_str != 'SharedDataSet':
            raise ValueError('Invalid object type')
        obj = SharedDataSet.objects.filter(sodar_uuid=uuid).first()
        if not obj:
            return None
        return PluginObjectLink(
            url=reverse(
                'shareddata:detail', kwargs={'shareddataset': obj.sodar_uuid}
            ),
            name=obj.title,
        )
