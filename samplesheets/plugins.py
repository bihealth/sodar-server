"""App plugin and sub-app plugin points for the samplesheets app"""

import logging
import os
import re
import time

from copy import deepcopy
from math import modf
from typing import Any, Optional, Union
from urllib.parse import urlparse
from uuid import UUID

from irods.column import Criterion
from irods.exception import CollectionDoesNotExist, NetworkException
from irods.models import TicketQuery
from irods.path import iRODSPath
from irods.session import iRODSSession

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import QuerySet
from django.http import HttpRequest
from django.template.defaultfilters import filesizeformat
from django.urls import reverse

from djangoplugins.point import PluginPoint

# Projectroles dependency
from projectroles.app_settings import AppSettingAPI
from projectroles.models import (
    Project,
    SODAR_CONSTANTS,
    ROLE_RANKING,
    CAT_DELIMITER,
)
from projectroles.plugins import (
    ProjectAppPluginPoint,
    ProjectModifyPluginMixin,
    PluginAppSettingDef,
    PluginObjectLink,
    PluginSearchResult,
    PluginSearchResultColumn,
    PluginSearchResultCell,
    PluginCategoryStatistic,
    PluginAPI,
)
from projectroles.utils import build_secret

# Irodsbackend dependency
from irodsbackend.api import IrodsAPI

from samplesheets.constants import ISA_META_ASSAY_PLUGIN
from samplesheets.models import (
    Investigation,
    Study,
    Assay,
    GenericMaterial,
    ISATab,
    IrodsAccessTicket,
    IrodsDataRequest,
    GENERIC_MATERIAL_TYPES,
    ITEM_TYPE_SAMPLE,
)
from samplesheets.rendering import SampleSheetTableBuilder
from samplesheets.urls import urlpatterns
from samplesheets.utils import (
    get_isa_field_name,
    get_sheets_url,
)
from samplesheets.views import (
    IrodsCollsCreateViewMixin,
    RESULTS_COLL,
    MISC_FILES_COLL,
    TRACK_HUBS_COLL,
    RESULTS_COLL_ID,
    MISC_FILES_COLL_ID,
    APP_NAME,
)

app_settings = AppSettingAPI()
logger = logging.getLogger(__name__)
plugin_api = PluginAPI()
table_builder = SampleSheetTableBuilder()
irods_backend = IrodsAPI()
User = get_user_model()


# SODAR constants
PROJECT_TYPE_PROJECT = SODAR_CONSTANTS['PROJECT_TYPE_PROJECT']
PROJECT_ACTION_CREATE = SODAR_CONSTANTS['PROJECT_ACTION_CREATE']
PROJECT_ACTION_UPDATE = SODAR_CONSTANTS['PROJECT_ACTION_UPDATE']
PROJECT_ROLE_OWNER = SODAR_CONSTANTS['PROJECT_ROLE_OWNER']
PROJECT_ROLE_DELEGATE = SODAR_CONSTANTS['PROJECT_ROLE_DELEGATE']
PROJECT_ROLE_CONTRIBUTOR = SODAR_CONSTANTS['PROJECT_ROLE_CONTRIBUTOR']
PROJECT_ROLE_GUEST = SODAR_CONSTANTS['PROJECT_ROLE_GUEST']
PROJECT_ROLE_VIEWER = SODAR_CONSTANTS['PROJECT_ROLE_VIEWER']
APP_SETTING_SCOPE_PROJECT = SODAR_CONSTANTS['APP_SETTING_SCOPE_PROJECT']
APP_SETTING_SCOPE_USER = SODAR_CONSTANTS['APP_SETTING_SCOPE_USER']
APP_SETTING_SCOPE_PROJECT_USER = SODAR_CONSTANTS[
    'APP_SETTING_SCOPE_PROJECT_USER'
]
APP_SETTING_TYPE_BOOLEAN = SODAR_CONSTANTS['APP_SETTING_TYPE_BOOLEAN']
APP_SETTING_TYPE_INTEGER = SODAR_CONSTANTS['APP_SETTING_TYPE_INTEGER']
APP_SETTING_TYPE_JSON = SODAR_CONSTANTS['APP_SETTING_TYPE_JSON']
APP_SETTING_TYPE_STRING = SODAR_CONSTANTS['APP_SETTING_TYPE_STRING']

# Local constants
IGV_DEFAULT_GENOME = 'b37_1kg'
SHEETS_APP_SETTINGS = [
    PluginAppSettingDef(
        name='allow_editing',
        scope=APP_SETTING_SCOPE_PROJECT,
        type=APP_SETTING_TYPE_BOOLEAN,
        default=True,
        label='Allow sample sheet editing',
        description='Allow editing of project sample sheets by authorized '
        'users',
        user_modifiable=True,
    ),
    PluginAppSettingDef(
        name='display_config',
        scope=APP_SETTING_SCOPE_PROJECT_USER,
        type=APP_SETTING_TYPE_JSON,
        label='Sample sheet display configuration',
        description='User specific JSON configuration for column display in '
        'project sample sheets',
    ),
    PluginAppSettingDef(
        name='display_config_default',
        scope=APP_SETTING_SCOPE_PROJECT,
        type=APP_SETTING_TYPE_JSON,
        label='Default sample sheet display configuration',
        description='Default JSON configuration for column display in project '
        'sample sheets',
        user_modifiable=False,
    ),
    PluginAppSettingDef(
        name='sheet_config',
        scope=APP_SETTING_SCOPE_PROJECT,
        type=APP_SETTING_TYPE_JSON,
        label='Sample sheet editing configuration',
        description='JSON configuration for sample sheet editing',
        user_modifiable=False,
    ),
    PluginAppSettingDef(
        name='sheet_table_height',
        scope=APP_SETTING_SCOPE_USER,
        type=APP_SETTING_TYPE_INTEGER,
        options=[250, 400, 600, 800],
        default=400,
        label='Sample sheet table height',
        description='Maximum display height for study and assay tables in '
        'pixels',
        user_modifiable=True,
    ),
    PluginAppSettingDef(
        name='public_access_ticket',
        scope=APP_SETTING_SCOPE_PROJECT,
        type=APP_SETTING_TYPE_STRING,
        default='',
        label='iRODS public access ticket',
        description='iRODS ticket for read-only anonymous sample data access, '
        'used with projects allowing public guest access',
        user_modifiable=False,
    ),
    PluginAppSettingDef(
        name='igv_genome',
        scope=APP_SETTING_SCOPE_PROJECT,
        type=APP_SETTING_TYPE_STRING,
        default=IGV_DEFAULT_GENOME,
        label='IGV session genome',
        description='Genome used in generating IGV session files for the '
        'project. The name needs to be in a format accepted by IGV. Affects '
        'cancer and germline projects.',
        user_modifiable=True,
    ),
    PluginAppSettingDef(
        name='igv_omit_bam',
        scope=APP_SETTING_SCOPE_PROJECT,
        type=APP_SETTING_TYPE_STRING,
        default=', '.join(settings.SHEETS_IGV_OMIT_BAM),
        label='BAM and CRAM paths to omit from IGV sessions',
        description='Comma-separated list of Unix shell-style wildcard '
        'patterns for omitting BAM/CRAM file iRODS paths from IGV sessions and '
        'study shortcuts. Overrides site-wide setting, affects cancer and '
        'germline studies. Update sheet cache after updating this value.',
        user_modifiable=True,
    ),
    PluginAppSettingDef(
        name='igv_omit_vcf',
        scope=APP_SETTING_SCOPE_PROJECT,
        type=APP_SETTING_TYPE_STRING,
        default=', '.join(settings.SHEETS_IGV_OMIT_VCF),
        label='VCF paths to omit from IGV sessions',
        description='Comma-separated list of Unix shell-style wildcard '
        'patterns for omitting VCF file iRODS paths from IGV sessions and '
        'study shortcuts. Overrides site-wide setting, affects cancer and '
        'germline studies. Update sheet cache after updating this value.',
        user_modifiable=True,
    ),
    PluginAppSettingDef(
        name='template_output_dir_display',
        scope=APP_SETTING_SCOPE_USER,
        type=APP_SETTING_TYPE_BOOLEAN,
        default=False,
        label='Display template output directory field',
        description='Display output directory field for sample sheet '
        'templates.',
        user_modifiable=True,
    ),
    PluginAppSettingDef(
        name='notify_alert_irods_request',
        scope=APP_SETTING_SCOPE_USER,
        type=APP_SETTING_TYPE_BOOLEAN,
        default=True,
        label='Receive alerts for iRODS data requests',
        description='Receive UI alerts for iRODS data request accepting and '
        'rejecting.',
        user_modifiable=True,
    ),
    PluginAppSettingDef(
        name='notify_email_irods_request',
        scope=APP_SETTING_SCOPE_USER,
        type=APP_SETTING_TYPE_BOOLEAN,
        default=True,
        label='Receive email for iRODS data requests',
        description='Receive email notifications for iRODS data request '
        'accepting and rejecting.',
        user_modifiable=True,
    ),
    PluginAppSettingDef(
        name='irods_ticket_hosts',
        scope=APP_SETTING_SCOPE_PROJECT,
        type=APP_SETTING_TYPE_STRING,
        default=', '.join(settings.SHEETS_IRODS_TICKET_HOSTS),
        label='Allowed hosts for iRODS access tickets',
        description='Default allowed hosts for iRODS access tickets as a '
        'comma-separated list.',
        user_modifiable=True,
    ),
]
# Add remote sample sheet sync settings only if sync is enabled
if settings.SHEETS_SYNC_ENABLE:
    SHEETS_APP_SETTINGS += [
        PluginAppSettingDef(
            name='sheet_sync_enable',
            scope=APP_SETTING_SCOPE_PROJECT,
            type=APP_SETTING_TYPE_BOOLEAN,
            default=False,
            label='Enable sheet synchronization',
            description='Enable sheet synchronization from a source project',
            user_modifiable=True,
        ),
        PluginAppSettingDef(
            name='sheet_sync_url',
            scope=APP_SETTING_SCOPE_PROJECT,
            type=APP_SETTING_TYPE_STRING,
            default='',
            label='URL for sheet synchronization',
            description='REST API URL for sheet synchronization',
            user_modifiable=True,
        ),
        PluginAppSettingDef(
            name='sheet_sync_token',
            scope=APP_SETTING_SCOPE_PROJECT,
            type=APP_SETTING_TYPE_STRING,
            default='',
            label='Token for sheet synchronization',
            description='Access token for sheet synchronization in the source '
            'project',
            user_modifiable=True,
        ),
    ]

SHEETS_INFO_SETTINGS = [
    'SHEETS_ALLOW_CRITICAL',
    'SHEETS_API_FILE_EXISTS_RESTRICT',
    'SHEETS_ENABLE_CACHE',
    'SHEETS_ENABLE_STUDY_TABLE_CACHE',
    'SHEETS_EXTERNAL_LINK_PATH',
    'SHEETS_IRODS_LIMIT',
    'SHEETS_IRODS_REQUEST_PAGINATION',
    'SHEETS_IRODS_TICKET_HOSTS',
    'SHEETS_IRODS_TICKET_PAGINATION',
    'SHEETS_MAX_COLUMN_WIDTH',
    'SHEETS_MIN_COLUMN_WIDTH',
    'SHEETS_ONTOLOGY_URL_SKIP',
    'SHEETS_ONTOLOGY_URL_TEMPLATE',
    'SHEETS_PARSER_WARNING_SAVE_LIMIT',
    'SHEETS_SYNC_ENABLE',
    'SHEETS_SYNC_INTERVAL',
    'SHEETS_VERSION_PAGINATION',
    'SHEETS_IGV_OMIT_BAM',
    'SHEETS_IGV_OMIT_VCF',
]

MATERIAL_SEARCH_TYPES = ['source', 'sample']
SKIP_MSG_NO_INV = 'No investigation for project'
SKIP_MSG_NO_COLLS = 'Investigation collections not created in iRODS'
SYNC_URL_RE = (
    r'/samplesheets/sync/[a-f0-9]{8}-?[a-f0-9]{4}-?4[a-f0-9]{3}-?[89ab][a-f0-9]'
    r'{3}-?[a-f0-9]{12}'
)
SHEET_COL_VIEW = (
    '<a href="{url}" title="View project sample sheets">'
    '<i class="iconify text-primary" data-icon="mdi:flask"></i></a>'
)
SHEET_COL_IMPORT = (
    '<a href="{url}" title="Import sample sheet into project">'
    '<i class="iconify text-primary" data-icon="mdi:plus-thick"></i></a>'
)
SHEET_COL_NO_SHEETS = (
    '<i class="iconify text-muted" data-icon="mdi:flask" '
    'title="No sample sheets in project"></i>'
)
FILE_COL_BROWSE = (
    '<a href="{url}" target="_blank" '
    'title="View project sample files in iRODS">'
    '<i class="iconify text-primary" data-icon="mdi:folder-open"></i></a>'
)
FILE_COL_UNAVAILABLE = (
    '<i class="iconify text-muted" '
    'data-icon="mdi:folder-open" title="{title}"></i>'
)
FILE_COL_TITLE_NO_FILES = 'No project sample files in iRODS'
FILE_COL_TITLE_NO_DAV = 'iRODS WebDAV unavailable'
IRODS_STATS_CACHE_PREFIX = 'irods/stats/project/'
IRODS_STATS_CACHE_NAME = IRODS_STATS_CACHE_PREFIX + '{uuid}'
ASSAY_SHORTCUT_CACHE_NAME = 'irods/shortcuts/assay/{uuid}'
EMPTY_IRODS_STATS = {'file_count': 0, 'total_size': 0}
TICKET_MODE_READ = 'read'


# Samplesheets project app plugin ----------------------------------------------


class ProjectAppPlugin(
    IrodsCollsCreateViewMixin,
    ProjectModifyPluginMixin,
    ProjectAppPluginPoint,
):
    """Plugin for registering app with Projectroles"""

    #: Name (slug-safe, used in URLs)
    name = 'samplesheets'

    #: Title (used in templates)
    title = 'Sample Sheets'

    #: App URLs (will be included in settings by djangoplugins)
    urls = urlpatterns

    #: App setting definitions
    app_settings = SHEETS_APP_SETTINGS

    #: Iconify icon
    icon = 'mdi:flask'

    #: Entry point URL ID (must take project sodar_uuid as "project" argument)
    entry_point_url_id = 'samplesheets:project_sheets'

    #: Description string
    description = (
        'Study design metadata with access to assay data files in iRODS'
    )

    #: Required permission for accessing the app
    app_permission = 'samplesheets.view_sheet'

    #: Enable or disable general search from project title bar
    search_enable = True

    #: List of search object types for the app
    search_types = ['source', 'sample', 'file']

    #: Search results styling
    search_css = 'samplesheets/css/search.css'

    #: App card template for the project details page
    details_template = 'samplesheets/_details_card.html'

    #: App card title for the project details page
    details_title = 'Sample Sheets Overview'

    #: Position in plugin ordering
    plugin_ordering = 10

    #: Project list columns
    project_list_columns = {
        'sheets': {
            'title': 'Sheets',
            'width': 70,
            'description': None,
            'active': True,
            'ordering': 30,
            'align': 'center',
        },
        'files': {
            'title': 'Files',
            'width': 70,
            'description': None,
            'active': True,
            'ordering': 20,
            'align': 'center',
        },
    }

    #: Names of plugin specific Django settings to display in siteinfo
    info_settings = SHEETS_INFO_SETTINGS

    @classmethod
    def _get_search_materials(
        cls,
        search_terms: list[str],
        user: User,
        projects: QuerySet[Project],
        **kwargs: str,
    ) -> list[dict]:
        """Return materials for search results"""
        ret = []
        if 'type' in kwargs:
            item_types = [kwargs['type'].upper()]
        else:
            item_types = ['SOURCE', 'SAMPLE']
        materials = GenericMaterial.objects.find(
            search_terms, projects, kwargs, item_types=item_types
        )

        for m in materials:
            if not user.has_perm('samplesheets.view_sheet', m.get_project()):
                continue
            project = m.get_project()
            study_val = ''
            study_url = ''
            assays = []
            assay_val = ''

            project_link = (
                '<a href="{}" title="{}" data-toggle="tooltip" '
                'data-placement="top">{}</a>'.format(
                    reverse(
                        'projectroles:detail',
                        kwargs={'project': project.sodar_uuid},
                    ),
                    project.description if project.description else '',
                    project.title,
                )
            )
            if m.study:
                study_val = m.study.get_name()
                study_url = m.study.get_url()
            if m.item_type == 'SAMPLE':
                assays = m.get_sample_assays()
            elif m.assay:
                assays = [m.assay]
            if assays:
                assay_val = '<br/>\n'.join(
                    '<div class="sodar-overflow-container">'
                    f'<a href="{assay.get_url()}">'
                    f'{assay.get_display_name()}'
                    '</a></div>'
                    for assay in assays
                )
            url = f'{study_url}?filter={m.name}'
            ret.append(
                [
                    PluginSearchResultCell(value=m.name, value_url=url),  # Name
                    PluginSearchResultCell(
                        value=GENERIC_MATERIAL_TYPES[m.item_type],
                    ),  # Type
                    PluginSearchResultCell(
                        value=project_link,
                    ),  # Project
                    PluginSearchResultCell(
                        value=study_val, value_url=study_url
                    ),  # Study
                    PluginSearchResultCell(value=assay_val),  # Assays
                ]
            )
        return ret

    @classmethod
    def _get_search_files(
        cls,
        search_terms: list[str],
        user: User,
        projects: QuerySet[Project],
        irods_backend: Any,
    ) -> list[dict]:
        """Return iRODS files for search results"""
        ret = []
        try:
            with irods_backend.get_session() as irods:
                obj_list = irods_backend.get_objects(
                    irods=irods,
                    path=irods_backend.get_projects_path(),
                    name_like=search_terms,
                    limit=settings.SHEETS_IRODS_LIMIT,
                )
        # Skip rest if no data objects were found or iRODS is unreachable
        except (FileNotFoundError, NetworkException):
            return ret

        projects = {
            str(p.sodar_uuid): p
            for p in projects.filter(type=PROJECT_TYPE_PROJECT)
            if user.has_perm('samplesheets.view_sheet', p)
        }
        studies = {
            str(s.sodar_uuid): s
            for s in Study.objects.filter(
                investigation__project__in=projects.values()
            )
        }
        assays = {
            str(a.sodar_uuid): a
            for a in Assay.objects.filter(study__in=studies.values())
        }

        for o in obj_list:
            project_uuid = irods_backend.get_uuid_from_path(
                o['path'], obj_type='project'
            )
            sample_subpath = f'/{project_uuid}/{settings.IRODS_SAMPLE_COLL}/'
            if sample_subpath not in o['path']:
                continue  # Skip files not in sample data repository

            try:
                project = projects[project_uuid]
                _ = studies[
                    irods_backend.get_uuid_from_path(
                        o['path'], obj_type='study'
                    )
                ]
                assay = assays[
                    irods_backend.get_uuid_from_path(
                        o['path'], obj_type='assay'
                    )
                ]
            except KeyError:
                continue  # Skip file if the project/etc is not found

            item_webdav_url = irods_backend.get_webdav_url(project, user)
            if item_webdav_url:
                item_webdav_url += o['path']
            project_link = (
                '<a href="{}" title="{}" data-toggle="tooltip" '
                'data-placement="top">{}</a>'.format(
                    reverse(
                        'projectroles:detail',
                        kwargs={'project': project.sodar_uuid},
                    ),
                    project.description if project.description else '',
                    project.title,
                )
            )
            if assay:
                assay_value = (
                    '<div class="sodar-overflow-container">'
                    f'<a href="{assay.get_url()}">'
                    f'{assay.get_display_name()}'
                    '</a>'
                    '</div>'
                )
            else:
                assay_value = ''
            ret.append(
                [
                    PluginSearchResultCell(
                        value=o['name'],
                        value_url=item_webdav_url,
                    ),  # Name
                    PluginSearchResultCell(
                        value=project_link,
                    ),  # Project
                    PluginSearchResultCell(
                        value=assay_value,
                    ),  # Assay
                ]
            )
            if len(ret) == settings.SHEETS_IRODS_LIMIT:
                break

        if ret:
            ret.sort(key=lambda x: x[0].value.lower())
        return ret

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
        obj = self.get_object(eval(model_str), uuid)
        if not obj:
            return None
        if obj.__class__ == IrodsAccessTicket:
            return PluginObjectLink(
                url=reverse(
                    'samplesheets:irods_tickets',
                    kwargs={'project': obj.get_project().sodar_uuid},
                ),
                name=obj.get_display_name(),
            )
        if obj.__class__ in [Investigation, Study, Assay]:
            return PluginObjectLink(
                url=obj.get_url(),
                name=(
                    obj.title
                    if obj.__class__ == Investigation
                    else obj.get_display_name()
                ),
            )
        url_kwargs = {'project': obj.project.sodar_uuid}
        if obj.__class__ == ISATab:
            return PluginObjectLink(
                url=reverse('samplesheets:versions', kwargs=url_kwargs),
                name=obj.get_full_name(),
            )
        if obj.__class__ == IrodsDataRequest:
            return PluginObjectLink(
                url=reverse('samplesheets:irods_requests', kwargs=url_kwargs),
                name=obj.get_display_name(),
            )

    def search(
        self,
        search_terms: list[str],
        user: User,
        projects: QuerySet[Project],
        **kwargs: str,
    ) -> list[PluginSearchResult]:
        """
        Return app items based on one or more search terms, user, optional type
        and optional keywords.

        :param search_terms: Search terms to be joined with the OR operator
                             (list of strings)
        :param user: User object for user initiating the search
        :param projects: QuerySet of projects where the terms are searched
        :param kwargs: Search options as key/value pairs (optional)
        :return: List of PluginSearchResult objects
        """
        search_type = kwargs.get('type')
        irods_backend = plugin_api.get_backend_api('omics_irods')
        ret = []
        # Materials
        if search_type is None or search_type in MATERIAL_SEARCH_TYPES:
            r = PluginSearchResult(
                category='materials',
                title='Sources and Samples',
                search_types=['source', 'sample'],
                columns=[
                    PluginSearchResultColumn(
                        title='Name',
                        highlight=True,
                        overflow=True,
                    ),
                    PluginSearchResultColumn(
                        title='Type',
                        column_class='text-nowrap',
                    ),
                    PluginSearchResultColumn(
                        title='Project',
                        value_html=True,
                        overflow=True,
                    ),
                    PluginSearchResultColumn(
                        title='Study',
                        overflow=True,
                    ),
                    PluginSearchResultColumn(
                        title='Assay(s)',
                        value_html=True,
                    ),
                ],
                rows=self._get_search_materials(
                    search_terms, user, projects, **kwargs
                ),
                table_class='sodar-ss-search-table-materials',
            )
            ret.append(r)
        # iRODS files
        if irods_backend and (search_type is None or search_type == 'file'):
            r = PluginSearchResult(
                category='files',
                title='Sample Files in iRODS',
                search_types=['file'],
                columns=[
                    PluginSearchResultColumn(
                        title='Name',
                        highlight=True,
                        overflow=True,
                    ),
                    PluginSearchResultColumn(
                        title='Project',
                        overflow=True,
                    ),
                    PluginSearchResultColumn(
                        title='Assay',
                        value_html=True,
                    ),
                ],
                rows=self._get_search_files(
                    search_terms, user, projects, irods_backend
                ),
                table_class='sodar-ss-search-table-files',
                result_limit=settings.SHEETS_IRODS_LIMIT,
            )
            ret.append(r)
        return ret

    def get_project_list_value(
        self, column_id: str, project: Project, user: User
    ) -> Union[str, int, None]:
        """
        Return a value for the optional additional project list column specific
        to a project.

        :param column_id: ID of the column (string)
        :param project: Project object
        :param user: User object (current user)
        :return: String (may contain HTML), integer or None
        """
        investigation = Investigation.objects.filter(
            project=project, active=True
        ).first()

        if column_id == 'sheets':
            if investigation:
                return SHEET_COL_VIEW.format(url=get_sheets_url(project))
            elif user.has_perm('samplesheets.edit_sheet', project) and (
                not settings.SHEETS_SYNC_ENABLE
                or not app_settings.get(APP_NAME, 'sheet_sync_enable', project)
            ):
                url = reverse(
                    'samplesheets:import',
                    kwargs={'project': project.sodar_uuid},
                )
                return SHEET_COL_IMPORT.format(url=url)
            return SHEET_COL_NO_SHEETS

        elif column_id == 'files':
            # Omit for viewer role or below
            role_as = project.get_role(user)
            if not user.is_superuser and (
                not role_as
                or role_as.role.rank >= ROLE_RANKING[PROJECT_ROLE_VIEWER]
            ):
                return ''
            irods_backend = plugin_api.get_backend_api('omics_irods')
            if (
                irods_backend
                and investigation
                and investigation.irods_status
                and settings.IRODS_WEBDAV_ENABLED
            ):
                url = settings.IRODS_WEBDAV_URL + irods_backend.get_sample_path(
                    project
                )
                return FILE_COL_BROWSE.format(url=url)
            if settings.IRODS_WEBDAV_ENABLED:
                title = FILE_COL_TITLE_NO_FILES
            else:
                title = FILE_COL_TITLE_NO_DAV
            return FILE_COL_UNAVAILABLE.format(title=title)
        return ''

    def validate_form_app_settings(
        self,
        app_settings: dict,
        project: Optional[Project] = None,
        user: Optional[User] = None,
    ) -> Optional[dict]:
        """
        Validate app settings form data and return a dict of errors.

        :param app_settings: Dict of app settings
        :param project: Project object or None
        :param user: User object
        :return: dict in format of {setting_name: 'Error string'}
        """
        ret = {}
        # Ensure all sheet sync settings are set if sync is enabled
        if project and app_settings.get('sheet_sync_enable') is not None:
            enable = app_settings['sheet_sync_enable']
            msg = 'must be set if sheet sync is enabled'
            if enable and not app_settings['sheet_sync_token']:
                ret['sheet_sync_token'] = 'Token ' + msg
            if enable and not app_settings['sheet_sync_url']:
                ret['sheet_sync_url'] = 'URL ' + msg
        # Validate sync URL
        if project and app_settings.get('sheet_sync_url'):
            try:
                urlparse(app_settings['sheet_sync_url'])
            except Exception:
                ret['sheet_sync_url'] = 'Invalid URL'
            if 'sheet_sync_url' not in ret and not re.findall(
                SYNC_URL_RE, app_settings['sheet_sync_url']
            ):
                ret['sheet_sync_url'] = (
                    'URL does not point to a sheet sync endpoint'
                )
        return ret

    # Project Modify API Implementation ----------------------------------------

    @classmethod
    def _update_public_access(
        cls, project: Project, taskflow: Any, irods_backend: Any
    ):
        """
        Update project public access.

        :param project: Project object
        :param taskflow: Taskflowbackend API object
        :param irods_backend: Irodsbackend API object
        :raise: Exception if DEBUG==True and a taskflow error is encountered
        """
        sample_path = irods_backend.get_sample_path(project)
        ticket_str = app_settings.get(
            APP_NAME, 'public_access_ticket', project=project
        )
        if (
            not ticket_str
            and project.public_access
            and settings.PROJECTROLES_ALLOW_ANONYMOUS
        ):
            ticket_str = build_secret(16)

        flow_data = {
            'access': project.get_public_access_name() == PROJECT_ROLE_GUEST,
            'path': sample_path,
            'ticket_str': ticket_str,
        }
        try:
            taskflow.submit(
                project=project,
                user=None,
                flow_name='public_access_update',
                flow_data=flow_data,
            )
        except Exception as ex:
            logger.error(f'Public status update taskflow failed: {ex}')
            if settings.DEBUG:
                raise ex

        # Update ticket in project app settings
        if (
            project.get_public_access_name() == PROJECT_ROLE_GUEST
            and settings.PROJECTROLES_ALLOW_ANONYMOUS
        ):
            s_val = ticket_str
        else:
            s_val = ''
        app_settings.set(
            APP_NAME, 'public_access_ticket', s_val, project=project
        )

    @classmethod
    def _update_irods_tickets(cls, project: Project, irods_backend: Any):
        """
        Update iRODS access tickets set to the projects to match the SODAR
        database. Done for tickets other than those set for project public
        access.

        :param project: Project object
        :param irods_backend: Irodsbackend API object
        :raise: Exception if DEBUG==True and an iRODS error is encountered
        """
        db_tickets = IrodsAccessTicket.objects.filter(
            study__investigation__project=project
        ).order_by('path')
        sample_path = irods_backend.get_sample_path(project)
        # Get project tickets from iRODS
        irods_tickets = []
        with irods_backend.get_session() as irods:
            c_args = ['like', TicketQuery.Collection.name, f'{sample_path}/%']
            try:
                # Collection and data object tickets must be queried separately
                res = irods.query(
                    TicketQuery.Ticket, TicketQuery.Collection
                ).filter(Criterion(*c_args))
                for r in res:
                    irods_tickets.append(r[TicketQuery.Ticket.string])
                c_args[1] = TicketQuery.DataObject.coll
                res = irods.query(
                    TicketQuery.Ticket, TicketQuery.DataObject
                ).filter(Criterion(*c_args))
                for r in res:
                    irods_tickets.append(r[TicketQuery.Ticket.string])
            except Exception as ex:
                logger.error(f'Exception in querying iRODS tickets: {ex}')
                if settings.DEBUG:
                    raise ex

        # Issue tickets missing from iRODS
        for dt in db_tickets:
            t_kw = {
                'irods': irods,
                'ticket_str': dt.ticket,
                'date_expires': dt.date_expires,
                'allowed_hosts': dt.allowed_hosts,
            }
            try:
                if dt.ticket not in irods_tickets:
                    irods_backend.issue_ticket(
                        mode=TICKET_MODE_READ, path=dt.path, **t_kw
                    )
                    log_mode = 'Issued'
                else:
                    irods_backend.update_ticket(**t_kw)
                    log_mode = 'Updated'
                logger.debug(
                    f'{log_mode} ticket "{dt.ticket}" for path {dt.path}'
                )
            except Exception as ex:
                ex_mode = (
                    'issuing' if dt.ticket not in irods_tickets else 'updating'
                )
                logger.error(
                    f'Exception in {ex_mode} iRODS ticket "{dt.ticket}" '
                    f'({dt.sodar_uuid}): {ex}'
                )
                if settings.DEBUG:
                    raise ex

        # Delete tickets missing from SODAR
        d_tickets = [t.ticket for t in db_tickets]
        for it in irods_tickets:
            if it not in d_tickets:
                try:
                    irods_backend.delete_ticket(irods, it)
                    logger.debug(f'Deleted ticket "{it}"')
                except Exception as ex:
                    logger.error(
                        f'Exception in deleting iRODS ticket "{it}": {ex}'
                    )
                    if settings.DEBUG:
                        raise ex

    def perform_project_modify(
        self,
        project: Project,
        action: str,
        project_settings: dict,
        old_data: Optional[dict] = None,
        old_settings: Optional[dict] = None,
        request: Optional[HttpRequest] = None,
    ):
        """
        Perform additional actions to finalize project creation or update.

        :param project: Current project object (Project)
        :param action: Action to perform (CREATE or UPDATE)
        :param project_settings: Project app settings (dict)
        :param old_data: Old project data in case of an update (dict or None)
        :param old_settings: Old app settings in case of update (dict or None)
        :param request: Request object or None
        """
        taskflow = plugin_api.get_backend_api('taskflow')
        irods_backend = plugin_api.get_backend_api('omics_irods')

        # Check for conditions and skip if not met
        def _skip(msg):
            logger.debug(f'Skipping: {msg}')

        if not taskflow or not irods_backend:
            return _skip(
                'Backends not enabled: taskflow={}; omics_irods={}'.format(
                    taskflow is not None,
                    irods_backend is not None,
                )
            )
        if action == PROJECT_ACTION_CREATE:
            return _skip('Project newly created, no Investigation available')

        if project.get_public_access_name() == old_data.get('public_access'):
            return _skip('Public access unchanged')
        investigation = Investigation.objects.filter(
            project=project, active=True
        ).first()
        if not investigation:
            return _skip(SKIP_MSG_NO_INV)
        if not investigation.irods_status:
            return _skip(SKIP_MSG_NO_COLLS)

        # Submit flow
        logger.info(
            f'Setting project public access status for '
            f'{project.get_log_title()} to: {project.get_public_access_name()}'
        )
        self._update_public_access(project, taskflow, irods_backend)
        logger.info('Public access status updated')

    # NOTE: No reverting from API needed as this always gets called last

    def perform_project_sync(self, project: Project):
        """
        Synchronize existing projects to ensure related data exists when the
        syncmodifyapi management comment is called. Should mostly be used in
        development when the development databases have been e.g. modified or
        recreated.

        :param project: Current project object (Project)
        """
        taskflow = plugin_api.get_backend_api('taskflow')
        irods_backend = plugin_api.get_backend_api('omics_irods')

        # Set up investigation collections
        investigation = Investigation.objects.filter(
            project=project, active=True
        ).first()
        if not investigation:
            logger.debug(f'Skipping: {SKIP_MSG_NO_INV}')
            return
        if investigation.irods_status:
            logger.info('Syncing iRODS sample data collections..')
            self.create_colls(investigation, sync=True)

        # Sync public guest access
        if not investigation.irods_status:
            logger.debug(f'Skipping: {SKIP_MSG_NO_COLLS}')
            return
        logger.info('Syncing public access in iRODS..')
        self._update_public_access(project, taskflow, irods_backend)
        # Update tickets
        logger.info('Syncing iRODS access tickets..')
        self._update_irods_tickets(project, irods_backend)

    @classmethod
    def update_irods_stats_cache(
        cls,
        project: Project,
        irods_backend: Any,
        cache_backend: Any,
        irods: iRODSSession,
        user: Optional[User] = None,
    ):
        """
        Update project iRODS stats cache in the database.

        Creates a sodarcache item with the name of
        "irods/stats/project/{Project.sodar_uuid}".

        :param project: Project object
        :param irods_backend: IrodsAPI object
        :param cache_backend: SODARCacheAPI object
        :param irods: IRODSSession object
        :param user: User triggering the update (User or None)
        :return: JSONCacheItem object
        """
        path = irods_backend.get_sample_path(project)
        try:
            irods.collections.get(path)
            data = irods_backend.get_stats(irods, path)
        except CollectionDoesNotExist:
            data = EMPTY_IRODS_STATS
        except Exception as ex:
            logger.error(
                f'Exception in update_irods_stats_cache() for project '
                f'{project.get_log_title()}: {ex}'
            )
            data = EMPTY_IRODS_STATS
        return cache_backend.set_cache_item(
            app_name=APP_NAME,
            name=IRODS_STATS_CACHE_NAME.format(uuid=project.sodar_uuid),
            data=data,
            project=project,
            user=user,
        )

    # TODO: Make this into a common helper?
    @classmethod
    def _get_coll_status(
        cls, path: str, irods_backend: Any, irods: iRODSSession
    ) -> bool:
        """
        Return collection status: True if collection exists and contains data
        objects, otherwise False.

        :param path: Full iRODS collection path (string)
        :param irods_backend: IrodsAPI object
        :param irods: IRODSSession object
        :return: bool
        """
        coll_exists = irods.collections.exists(path)
        if not coll_exists:
            logger.debug(f'Collection does not exist: {path}')
            return False
        try:
            sc_stats = irods_backend.get_stats(irods, path)
            ret = sc_stats.get('file_count', 0) > 0
            logger.debug(f'Data objects found: {ret}')
            return sc_stats.get('file_count', 0) > 0
        except Exception as ex:
            logger.error(f'Exception in _get_coll_status(): {ex}')
            return False

    @classmethod
    def update_assay_shortcut_cache(
        cls,
        assay: Assay,
        irods_backend: Any,
        cache_backend: Any,
        irods: iRODSSession,
        user: Optional[User] = None,
    ):
        """
        Update assay shortcut cache in the database.

        Creates a sodarcache item with the name of
        "irods/shortcuts/assay/{Assay.sodar_uuid}".

        :param assay: Assay object
        :param irods_backend: IrodsAPI object
        :param cache_backend: SODARCacheAPI object
        :param irods: IRODSSession object
        :param user: User triggering the update (User or None)
        :return: JSONCacheItem object
        """
        logger.debug(
            f'Updating assay shortcut cache for assay '
            f'"{assay.get_display_name()}" ({assay.sodar_uuid})..'
        )
        assay_path = irods_backend.get_path(assay)
        assay_plugin = assay.get_plugin()
        s_args = [irods_backend, irods]
        # Default assay shortcuts
        cache_data = {
            'shortcuts': {
                'results_reports': cls._get_coll_status(
                    iRODSPath(assay_path, RESULTS_COLL), *s_args
                ),
                'misc_files': cls._get_coll_status(
                    iRODSPath(assay_path, MISC_FILES_COLL), *s_args
                ),
            }
        }
        # Plugin assay shortcuts
        if assay_plugin:
            logger.debug(f'Using assay plugin "{assay_plugin.name}"')
            plugin_shortcuts = assay_plugin.get_shortcuts(assay) or []
            if not plugin_shortcuts:
                logger.debug('No shortcuts returned by plugin')
            for sc in plugin_shortcuts:
                cache_data['shortcuts'][sc['id']] = cls._get_coll_status(
                    sc['path'], *s_args
                )
        else:
            logger.debug('Assay plugin not found')
        cache_data['shortcuts']['track_hubs'] = [
            c.path
            for c in irods_backend.get_child_colls(
                irods, iRODSPath(assay_path, TRACK_HUBS_COLL)
            )
            if cls._get_coll_status(c.path, *s_args)
        ]
        cache_backend.set_cache_item(
            app_name='samplesheets',
            name=ASSAY_SHORTCUT_CACHE_NAME.format(uuid=assay.sodar_uuid),
            data=cache_data,
            project=assay.get_project(),
            user=user,
        )
        logger.debug('Shortcut cache update done')

    def update_cache(
        self,
        name: Optional[str] = None,
        project: Optional[Project] = None,
        user: Optional[User] = None,
    ):
        """
        Update cached data for this app, limitable to item ID and/or project.

        :param name: Item name to limit update to (string, optional)
        :param project: Project object to limit update to (optional)
        :param user: User object to denote user triggering the update (optional)
        :raise: Exception if required backends (sodar_cache and omics_irods)
                are not found.
        """
        # NOTE: This will not sync cached study render tables, they are created
        #       synchronously upon access if not up-to-date. To sync the cache
        #       for all study tables, use the syncstudytables command.
        cache_backend = plugin_api.get_backend_api('sodar_cache')
        irods_backend = plugin_api.get_backend_api('omics_irods')
        if not cache_backend or not irods_backend:
            backends = {
                'cache_backend': cache_backend,
                'irods_backend': irods_backend,
            }
            raise Exception(
                'Required backend(s) not found: {}'.format(
                    ', '.join([b for b in backends.keys() if not backends[b]])
                )
            )

        # Study sub-app plugins
        for study_plugin in SampleSheetStudyPluginPoint.get_plugins():
            study_plugin.update_cache(name, project, user)

        # Set up for iRODS stats and assay shortcuts
        projects = (
            [project]
            if project
            else Project.objects.filter(type=PROJECT_TYPE_PROJECT)
        )
        assays = Assay.objects.filter(
            study__investigation__project__in=projects,
            study__investigation__irods_status=True,
        )

        with irods_backend.get_session() as irods:
            # iRODS stats
            logger.debug('Updating iRODS stats cache..')
            for project in projects:
                self.update_irods_stats_cache(
                    project, irods_backend, cache_backend, irods, user
                )
            logger.debug('iRODS stats cache update done')
            # Assay shortcuts
            logger.debug('Updating assay shortcut cache..')
            for assay in assays:
                self.update_assay_shortcut_cache(
                    assay, irods_backend, cache_backend, irods, user
                )
            logger.debug('Assay shortcut cache update done')

        # Assay sub-app plugins
        logger.debug('Updating assay plugin cache..')
        for assay_plugin in SampleSheetAssayPluginPoint.get_plugins():
            assay_plugin.update_cache(name, project, user)
        logger.debug('Assay plugin cache update done')
        logger.debug('Cache update done')

    def get_category_stats(
        self, category: Project
    ) -> list[PluginCategoryStatistic]:
        """
        Return app statistics for the given category. Expected to return
        cumulative statistics for all projects under the category and its
        possible subcategories.

        :param category: Project object of CATEGORY type
        :return: List of PluginCategoryStatistic objects
        """
        cache_backend = plugin_api.get_backend_api('sodar_cache')
        irods_backend = plugin_api.get_backend_api('omics_irods')
        ret = []

        # Sample count
        title_k = 'study__investigation__project__full_title__startswith'
        query_kw = {
            'item_type': ITEM_TYPE_SAMPLE,
            title_k: category.full_title + CAT_DELIMITER,
        }
        ret.append(
            PluginCategoryStatistic(
                plugin=self,
                title='Samples',
                value=GenericMaterial.objects.filter(**query_kw).count(),
                description='Samples in studies under this category',
                icon='mdi:flask',
            )
        )

        # iRODS stats
        if not cache_backend or not irods_backend:  # Skip if not enabled
            return ret
        projects = Project.objects.filter(
            type=PROJECT_TYPE_PROJECT,
            full_title__startswith=category.full_title + CAT_DELIMITER,
        )
        cache_model = cache_backend.get_model()
        all_stats = cache_model.objects.filter(
            name__startswith=IRODS_STATS_CACHE_PREFIX
        )
        file_count = 0
        total_size = 0
        found_projects = []
        for s in all_stats:
            if s.project in projects:
                file_count += s.data.get('file_count', 0)
                total_size += s.data.get('total_size', 0)
                found_projects.append(s.project)
        # Create missing stats and add to total count
        missing_projects = [p for p in projects if p not in found_projects]
        if missing_projects:
            with irods_backend.get_session() as irods:
                for project in missing_projects:
                    s = self.update_irods_stats_cache(
                        project, irods_backend, cache_backend, irods
                    )
                    file_count += s.data.get('file_count', 0)
                    total_size += s.data.get('total_size', 0)
        ret.append(
            PluginCategoryStatistic(
                plugin=self,
                title='Files',
                value=file_count,
                description='Number of files stored in iRODS under this '
                'category',
                icon='mdi:file-multiple',
            )
        )
        size_s = filesizeformat(total_size).split('\xa0')
        size_f = float(size_s[0])
        f, _ = modf(size_f)
        size_display = int(size_f) if f == 0 else size_f
        ret.append(
            PluginCategoryStatistic(
                plugin=self,
                title='Data',
                value=size_display,
                unit=size_s[1],
                description='Total size of files stored in iRODS under this '
                'category',
                icon='mdi:database',
            )
        )
        return ret


# Samplesheets study sub-app plugin --------------------------------------------


class SampleSheetStudyPluginPoint(PluginPoint):
    """Plugin point for registering study-level samplesheet sub-apps"""

    #: Name (used in code and as unique idenfitier)
    # TODO: Implement this in your study plugin
    # TODO: Recommended in form of samplesheets_study_configname
    # name = 'samplesheets_study_'

    #: Title (used in templates)
    # TODO: Implement this in your study plugin
    # title = 'Sample Sheets X Study App'

    #: Configuration name (used to identify plugin by study)
    # TODO: Implement this in your study plugin
    config_name = ''

    #: Description string
    # TODO: Implement this in your study plugin
    description = 'TODO: Write a description for your study plugin'

    #: Required permission for accessing the plugin
    # TODO: Implement this in your study plugin (can be None)
    # TODO: TBD: Do we need this?
    permission = None

    # Helpers ------------------------------------------------------------------

    @classmethod
    def get_study_objects(cls, study: Study, irods_backend: Any) -> list[dict]:
        """
        Return study objects, log query debug information.

        :param study: Study object
        :param irods_backend: IrodsAPI or None
        :return: list of dicts
        """
        ret = []
        try:
            logger.debug('Querying for study objects in iRODS..')
            with irods_backend.get_session() as irods:
                ret = irods_backend.get_objects(
                    irods, irods_backend.get_path(study)
                )
            obj_len = len(ret)
            logger.debug(
                'Query returned {} data object{}'.format(
                    obj_len, 's' if obj_len != 1 else ''
                )
            )
        except FileNotFoundError:
            logger.debug('No data objects found')
        except Exception as ex:
            logger.error(f'Error querying for study objects: {ex}')
        return ret

    # Plutin API ---------------------------------------------------------------

    def get_shortcut_column(
        self, study: Study, study_tables: dict
    ) -> Optional[dict]:
        """
        Return structure containing links for an extra study table links column.

        :param study: Study object
        :param study_tables: Rendered study tables (dict)
        :return: Dict or None if not found
        """
        # TODO: Implement this in your study plugin
        return None

    def get_shortcut_links(
        self, study: Study, study_tables: dict, **kwargs
    ) -> Optional[dict]:
        """
        Return links for shortcut modal.

        :param study: Study object
        :param study_tables: Rendered study tables (dict)
        :return: Dict or None if not found
        """
        return None

    def update_cache(
        self,
        name: Optional[str] = None,
        project: Optional[Project] = None,
        user: Optional[User] = None,
    ):
        """
        Update cached data for this app, limitable to item ID and/or project.

        :param name: Item name to limit update to (string, optional)
        :param project: Project object to limit update to (optional)
        :param user: User object to denote user triggering the update (optional)
        """
        # TODO: Implement this in your app plugin
        return None


def get_study_plugin(plugin_name: str) -> Optional[SampleSheetStudyPluginPoint]:
    """
    Return active study plugin.

    :param plugin_name: Plugin name (string)
    :return: SampleSheetStudyPlugin object or None if not found
    """
    try:
        return SampleSheetStudyPluginPoint.get_plugin(plugin_name)
    except SampleSheetStudyPluginPoint.DoesNotExist:
        return None


# Samplesheets assay sub-app plugin --------------------------------------------


class SampleSheetAssayPluginPoint(PluginPoint):
    """Plugin point for registering assay-level samplesheet sub-apps"""

    #: Name (used in code and as unique idenfitier)
    # TODO: Implement this in your assay plugin
    # TODO: Recommended in form of samplesheets_assay_name
    # name = 'samplesheets_assay_'

    #: Title
    # TODO: Implement this in your assay plugin
    # title = 'Sample Sheets X Assay App'

    #: App name for dynamic reference to app in e.g. caching
    # TODO: Rename plugin.name to APP_NAME?
    # TODO: Implement this in your assay plugin
    app_name = None

    #: Identifying assay fields (used to identify plugin by assay)
    # TODO: Implement this in your assay plugin, example below
    assay_fields = [{'measurement_type': 'x', 'technology_type': 'y'}]

    #: Description string
    # TODO: Implement this in your assay plugin
    description = 'TODO: Write a description for your assay plugin'

    #: Template for assay addition (Study object as "study" in context)
    # TODO: Rename this in your assay plugin (can be None)
    assay_template = 'samplesheets_assay_name/_assay.html'

    #: Required permission for accessing the plugin
    # TODO: Implement this in your assay plugin (can be None)
    # TODO: TBD: Do we need this?
    permission = None

    #: Toggle displaying of row-based iRODS links in the assay table
    # TODO: Implement this in your assay plugin
    display_row_links = True

    #: Irodsbackend IrodsAPI object
    irods_backend = None

    #: iRDOS path for the assay for which the plugin is initialized
    assay_path = None

    def __init__(self):
        super().__init__()
        self.irods_backend = plugin_api.get_backend_api('omics_irods')

    def get_assay_path(self, assay: Assay) -> Optional[str]:
        """
        Return the iRODS path for the given assay.

        :param assay: Assay object
        :return: String with full iRODS path or None
        """
        if not self.assay_path:
            self.assay_path = (
                self.irods_backend.get_path(assay)
                if self.irods_backend and assay
                else None
            )
        return self.assay_path

    def get_row_path(
        self, row: list[dict], table: dict, assay: Assay, assay_path: str
    ) -> Optional[str]:
        """
        Return iRODS path for an assay row in a sample sheet. If None,
        display default path.

        :param row: List of dicts (a row returned by SampleSheetTableBuilder)
        :param table: Full table with headers (dict returned by
                      SampleSheetTableBuilder)
        :param assay: Assay object
        :param assay_path: Root path for assay
        :return: String with full iRODS path or None
        """
        # TODO: Implement this in your assay plugin if display_row_links=True
        return None

    def update_row(
        self, row: list[dict], table: dict, assay: Assay, index: int
    ) -> list[dict]:
        """
        Update render table row with e.g. links. Return the modified row.

        :param row: Original row (list of dicts)
        :param table: Full table (list of lists)
        :param assay: Assay object
        :param index: Row index (int)
        :return: List of dicts
        """
        # TODO: Implement this in your assay plugin
        raise NotImplementedError('Implement update_row() in your assay plugin')

    def get_shortcuts(self, assay: Assay) -> Optional[list]:
        """
        Return assay iRODS shortcuts.

        :param assay: Assay object
        :return: List or None
        """
        # TODO: Implement this in your app plugin
        return None

    def update_cache(
        self,
        name: Optional[str] = None,
        project: Optional[str] = None,
        user: Optional[User] = None,
    ):
        """
        Update cached data for this app, limitable to item ID and/or project.

        :param name: Item name to limit update to (string, optional)
        :param project: Project object to limit update to (optional)
        :param user: User object to denote user triggering the update (optional)
        """
        # TODO: Implement this in your app plugin
        return None

    # Common cache update utilities --------------------------------------

    def update_cache_rows(
        self,
        app_name: str,
        name: Optional[str] = None,
        project: Optional[Project] = None,
        user: Optional[User] = None,
    ):
        """
        Update cache for row-based iRODS links using get_row_path().

        :param app_name: Application name (string)
        :param name: Item name to limit update to (string, optional)
        :param project: Project object to limit update to (optional)
        :param user: User object to denote user triggering the update (optional)
        """
        if name and (
            name.split('/')[0] != 'irods' or name.split('/')[1] != 'rows'
        ):
            return
        try:
            cache_backend = plugin_api.get_backend_api('sodar_cache')
        except Exception:
            return
        if not cache_backend or not self.irods_backend:
            return

        projects = (
            [project]
            if project
            else Project.objects.filter(type=PROJECT_TYPE_PROJECT)
        )
        all_assays = Assay.objects.filter(
            study__investigation__project__in=projects,
            study__investigation__irods_status=True,
        )
        config_assays = []

        # Filter assays by measurement and technology type, or plugin override
        for assay in all_assays:
            search_fields = {
                'measurement_type': get_isa_field_name(assay.measurement_type),
                'technology_type': get_isa_field_name(assay.technology_type),
            }
            if (
                assay.comments.get(ISA_META_ASSAY_PLUGIN) == self.name
                or search_fields in self.assay_fields
            ):
                config_assays.append(assay)

        # Iterate through studies so we don't have to rebuild too many tables
        studies = list(set([a.study for a in config_assays]))

        # Get assay paths
        for study in studies:
            study_tables = table_builder.get_study_tables(study)
            for assay in [a for a in study.assays.all() if a in config_assays]:
                assay_table = study_tables['assays'][str(assay.sodar_uuid)]
                assay_path = self.irods_backend.get_path(assay)
                row_paths = []
                item_name = f'irods/rows/{assay.sodar_uuid}'

                for row in assay_table['table_data']:
                    path = self.get_row_path(
                        row, assay_table, assay, assay_path
                    )
                    if path and path not in row_paths:
                        row_paths.append(self.irods_backend.sanitize_path(path))

                # Build cache for paths
                cache_data = {'paths': {}}
                with self.irods_backend.get_session() as irods:
                    for path in row_paths:
                        try:
                            cache_data['paths'][path] = (
                                self.irods_backend.get_stats(irods, path)
                            )
                        except Exception:
                            cache_data['paths'][path] = None
                cache_backend.set_cache_item(
                    name=item_name,
                    app_name=app_name,
                    user=user,
                    data=cache_data,
                    project=assay.get_project(),
                )


def get_assay_plugin(plugin_name: str) -> Optional[SampleSheetAssayPluginPoint]:
    """
    Return active assay plugin.

    :param plugin_name: Plugin name (string)
    :return: SampleSheetAssayPlugin object or None if not found
    """
    try:
        return SampleSheetAssayPluginPoint.get_plugin(plugin_name)
    except SampleSheetAssayPluginPoint.DoesNotExist:
        return None


def get_irods_content(
    inv: Investigation, study: Study, irods_backend: Any, ret_data: dict
) -> dict:
    """
    Return iRODS content for a study.

    :param inv: Investigation objet
    :param study: Study object
    :param irods_backend: irodsbackend API object
    :param ret_data: Return data to be modified (dict)
    :return: Dict
    """
    cache_backend = plugin_api.get_backend_api('sodar_cache')
    ret_data = deepcopy(ret_data)
    if not (inv.irods_status and irods_backend):
        return ret_data
    logger.debug('Retrieving iRODS content..')
    time_start = time.time()

    # Get study content if plugin is found
    study_plugin = study.get_plugin()
    if study_plugin:
        logger.debug(
            f'Retrieving study shortcuts for study '
            f'"{study.get_name()}" (plugin={study_plugin.name})..'
        )
        shortcuts = study_plugin.get_shortcut_column(study, ret_data['tables'])
        ret_data['tables']['study']['shortcuts'] = shortcuts
    else:
        logger.debug('Study plugin not found')

    # Get assay content if corresponding assay plugin exists
    for a_uuid, a_data in ret_data['tables']['assays'].items():
        assay = Assay.objects.filter(sodar_uuid=a_uuid).first()
        assay_path = irods_backend.get_path(assay)
        a_data['irods_paths'] = []
        # Default shortcuts
        a_data['shortcuts'] = [
            {
                'id': RESULTS_COLL_ID,
                'label': 'Results and Reports',
                'path': iRODSPath(assay_path, RESULTS_COLL),
                'assay_plugin': False,
            },
            {
                'id': MISC_FILES_COLL_ID,
                'label': 'Misc Files',
                'path': iRODSPath(assay_path, MISC_FILES_COLL),
                'assay_plugin': False,
            },
        ]

        assay_plugin = assay.get_plugin()
        if assay_plugin:
            logger.debug(
                f'Retrieving assay shortcuts for assay '
                f'"{assay.get_display_name()}" (plugin={assay_plugin.name})..'
            )
            cache_name = f'irods/rows/{a_uuid}'
            cache_item = cache_backend.get_cache_item(
                name=cache_name,
                app_name=assay_plugin.app_name,
                project=assay.get_project(),
            )
            logger.debug(f'Cache item {cache_name}: {cache_item is not None}')

            for idx, row in enumerate(a_data['table_data']):
                # Update assay links column
                path = assay_plugin.get_row_path(row, a_data, assay, assay_path)
                if path:
                    path = irods_backend.sanitize_path(path)
                enabled = True
                # Set initial state to disabled by cached value
                if (
                    cache_item
                    and path in cache_item.data['paths']
                    and (
                        not cache_item.data['paths'][path]
                        or cache_item.data['paths'][path].get('file_count', 0)
                        == 0
                    )
                ):
                    enabled = False
                a_data['irods_paths'].append({'path': path, 'enabled': enabled})
                # Update row links
                assay_plugin.update_row(row, a_data, assay, idx)

            # Add visual notification to all shortcuts coming from assay plugin
            assay_shortcuts = assay_plugin.get_shortcuts(assay) or []
            for a in assay_shortcuts:
                a['icon'] = 'mdi:puzzle'
                a['title'] = 'Defined in assay plugin'
                a['assay_plugin'] = True
            # Add extra table if available
            a_data['shortcuts'].extend(assay_shortcuts)
        else:
            logger.debug('Assay plugin not found')

        # Check assay shortcut cache and set initial enabled value
        cache_item = cache_backend.get_cache_item(
            name=f'irods/shortcuts/assay/{a_uuid}',
            app_name=APP_NAME,
            project=assay.get_project(),
        )

        # Add track hub shortcuts
        logger.debug('Setting up track hub shortcuts..')
        track_hubs = (
            cache_item and cache_item.data['shortcuts'].get('track_hubs')
        ) or []
        for i, track_hub in enumerate(track_hubs):
            tickets = IrodsAccessTicket.active_objects.filter(
                path=track_hub
            ) or IrodsAccessTicket.objects.filter(path=track_hub)
            ticket = tickets and tickets.first()
            a_data['shortcuts'].append(
                {
                    'id': 'track_hub_%d' % i,
                    'label': os.path.basename(track_hub),
                    'icon': 'mdi:road',
                    'title': 'Track Hub',
                    'assay_plugin': False,
                    'path': track_hub,
                    'extra_links': (
                        [
                            {
                                'url': ticket.get_webdav_link(),
                                'icon': 'mdi:ticket',
                                'id': 'ticket_access_%d' % i,
                                'class': 'sodar-irods-ticket-access-%d-btn' % i,
                                'title': ' iRODS Access Ticket',
                                'enabled': ticket.is_active(),
                            }
                        ]
                        if ticket
                        else []
                    ),
                }
            )
        for i in range(len(a_data['shortcuts'])):
            if cache_item:
                a_data['shortcuts'][i]['enabled'] = cache_item.data[
                    'shortcuts'
                ].get(a_data['shortcuts'][i]['id'])
            else:
                a_data['shortcuts'][i]['enabled'] = True
    logger.debug(
        'iRODS content retrieved ({:.1f}s)'.format(time.time() - time_start)
    )
    return ret_data
