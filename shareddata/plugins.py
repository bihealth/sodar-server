"""Plugins for the shareddata app"""

# Projectroles dependency
from projectroles.plugins import SiteAppPluginPoint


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
