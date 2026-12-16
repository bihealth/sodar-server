"""Tests for Ajax API views in the samplesheets app"""

import fastobo
import json
import os
import uuid

from altamisa.constants import table_headers as th
from copy import deepcopy
from importlib import import_module
from typing import Any, Optional

from irods.path import iRODSPath

from django.conf import settings
from django.http import HttpResponse
from django.test import override_settings
from django.urls import reverse

# Projectroles dependency
from projectroles.models import SODAR_CONSTANTS
from projectroles.plugins import PluginAPI

# Irodsbackend dependency
from irodsbackend.api import IrodsAPI

# Ontologyaccess dependency
from ontologyaccess.io import OBOFormatOntologyIO
from ontologyaccess.models import DEFAULT_TERM_URL
from ontologyaccess.tests.test_io import OBO_PATH, OBO_NAME

# Sodarcache dependency
from sodarcache.models import JSONCacheItem

# Timeline dependency
from timeline.models import TimelineEvent

import samplesheets.constants as sc
from samplesheets.models import (
    Study,
    Assay,
    Protocol,
    Process,
    GenericMaterial,
    ISATab,
    IRODS_REQUEST_STATUS_ACTIVE,
    IRODS_REQUEST_ACTION_DELETE,
    ITEM_TYPE_SAMPLE,
)
from samplesheets.rendering import (
    SampleSheetTableBuilder,
    STUDY_TABLE_CACHE_ITEM,
)
from samplesheets.sheet_config import SheetConfigAPI
from samplesheets.tests.test_io import SHEET_DIR
from samplesheets.tests.test_models import (
    IrodsAccessTicketMixin,
    IrodsDataRequestMixin,
    SampleSheetModelMixin,
)
from samplesheets.tests.test_sheet_config import (
    SheetConfigMixin,
    CONFIG_STUDY_UUID,
)
from samplesheets.tests.test_views import (
    SamplesheetsViewTestBase,
    SHEET_DIR_SPECIAL,
    SHEET_PATH,
    SHEET_PATH_SMALL2,
    app_settings,
    EDIT_NEW_VALUE_STR,
    CONFIG_DATA_DEFAULT,
    SHEET_PATH_SMALL2_ALT,
)
from samplesheets.utils import get_node_obj, get_ext_link_labels
from samplesheets.views import SheetImportMixin
from samplesheets.views_ajax import (
    ACTIVE_REQ_ALERT,
    ASSAY_TYPE_NO_NAME_MSG,
    ASSAY_TYPE_REF_UNSET_MSG,
    ASSAY_TYPE_REF_UNKNOWN_MSG,
    RENDER_HEIGHT_HEADERS,
    RENDER_HEIGHT_ROW,
    RENDER_HEIGHT_SCROLLBAR,
    STUDY_PLUGIN_NOT_FOUND_MSG,
    ROW_LINK_DISPLAY_COMMENT,
    DATE_INVALID_MSG,
    FILE_DUPE_MSG,
    FILE_INVALID_MSG,
    STUDY_EDIT_ID_DUPE_MSG,
    ID_EMPTY_MSG,
)


conf_api = SheetConfigAPI()
plugin_api = PluginAPI()
site = import_module(settings.SITE_PACKAGE)
irods_backend = IrodsAPI()
table_builder = SampleSheetTableBuilder()


# SODAR constants
PROJECT_TYPE_PROJECT = SODAR_CONSTANTS['PROJECT_TYPE_PROJECT']

# Local constants
APP_NAME = 'samplesheets'
EDIT_DIR = os.path.dirname(__file__) + '/edit/'
STUDY_INSERT_PATH = EDIT_DIR + 'i_small_study_insert.json'
ASSAY_INSERT_PATH = EDIT_DIR + 'i_small_assay_insert.json'
ASSAY_INSERT_SPLIT_PATH = EDIT_DIR + 'i_small_assay_insert_split.json'
ASSAY_INSERT_POOL_MATERIAL_PATH = iRODSPath(
    EDIT_DIR, 'i_small_assay_insert_pool_material.json'
)
ASSAY_INSERT_POOL_PROCESS_PATH = iRODSPath(
    EDIT_DIR, 'i_small_assay_insert_pool_process.json'
)
ASSAY_MEASURE_TYPE = {
    'accession': 'http://purl.obolibrary.org/obo/OBI_0002118',
    'name': 'exome sequencing assay',
    'ontology_name': 'OBI',
}
ASSAY_TECH_TYPE = {
    'accession': 'http://purl.obolibrary.org/obo/OBI_0000626',
    'name': 'nucleotide sequencing',
    'ontology_name': 'OBI',
}
ASSAY_MEASURE_TYPE2 = {
    'accession': 'http://purl.obolibrary.org/obo/OBI_0000615',
    'name': 'protein expression profiling',
    'ontology_name': 'OBI',
}
ASSAY_TECH_TYPE2 = {
    'accession': 'http://purl.obolibrary.org/obo/OBI_0000470',
    'name': 'mass spectrometry',
    'ontology_name': 'OBI',
}
STUDY_DELETE_PATH = EDIT_DIR + 'i_small_study_delete.json'
ASSAY_DELETE_PATH = EDIT_DIR + 'i_small_assay_delete.json'
EDIT_SOURCE_NAME = '0818'
EDIT_SOURCE_UUID = '11111111-1111-1111-1111-000000000000'
EDIT_STUDY_PROC_UUID = '11111111-1111-1111-1111-000000000001'
EDIT_SAMPLE_NAME = '0818-N1'
EDIT_SAMPLE_UUID = '11111111-1111-1111-5555-000000000000'
EMPTY_ONTOLOGY_VAL = {
    'unit': None,
    'value': {'name': None, 'accession': None, 'ontology_name': None},
}
SHEET_PATH_INSERTED = SHEET_DIR_SPECIAL + 'i_small_insert.zip'
SHEET_PATH_GERMLINE = os.path.join(SHEET_DIR, 'bih_germline.zip')
TEST_FILE_NAME = 'test1'
IRODS_TICKET_STR = 'ooChaa1t'
VERSION_DESC = 'description'
PLUGIN_NAME_GERMLINE = 'samplesheets_study_germline'
PLUGIN_TITLE_GERMLINE = 'Sample Sheets Germline Study Plugin'
PLUGIN_NAME_PEP_MS = 'samplesheets_assay_pep_ms'
PLUGIN_TITLE_PEP_MS = (
    'Sample Sheets Protein Expression Profiling / Mass Spectrometry Assay '
    'Plugin'
)
COMMENT_KEY = 'Test Comment'
COMMENT_KEY2 = 'Test Comment 2'
POST_KW = {'content_type': 'application/json'}

# Update config data version for current SODAR version
CONFIG_DATA_DEFAULT['version'] = site.__version__


class AltProjectMixin:
    """Helpers for alternative project setup for multi-project testing"""

    def setup_alt_project(self):
        """Set up alternative project with similar sample sheets"""
        self.project2 = self.make_project(
            'TestProject2', PROJECT_TYPE_PROJECT, self.category
        )
        self.make_assignment(self.project2, self.user_owner, self.role_owner)
        self.inv2 = self.import_isa_from_file(SHEET_PATH, self.project2)
        self.study2 = self.inv2.studies.first()
        self.assay2 = self.study2.assays.first()


class RowEditMixin:
    """Helpers for row insert/deletion"""

    def insert_row(
        self, path: Optional[str] = None, data: Optional[dict] = None
    ) -> HttpResponse:
        """
        Insert row into database, based on file path or dictionary.

        :param path: String
        :param data: Dict
        :return: HttpResponse
        """
        if not path and not data:
            raise ValueError('Either path or data required')
        if path and data:
            raise ValueError('Provide either path or data')
        post_data = {'new_row': {}}
        if path:
            with open(path) as fp:
                post_data['new_row'] = json.load(fp)
        else:
            post_data['new_row'] = data
        with self.login(self.user):
            return self.client.post(
                reverse(
                    'samplesheets:ajax_edit_row_insert',
                    kwargs={'project': self.project.sodar_uuid},
                ),
                json.dumps(post_data),
                **POST_KW,
            )

    def delete_row(
        self, path: Optional[str] = None, data: Optional[dict] = None
    ) -> HttpResponse:
        """
        Delete row from database, based on file path or dictionary.

        :param path: String
        :param data: Dict
        :return: HttpResponse
        """
        if not path and not data:
            raise ValueError('Either path or data required')
        if path and data:
            raise ValueError('Provide either path or data')
        post_data = {'del_row': {}}
        if path:
            with open(path) as fp:
                post_data['del_row'] = json.load(fp)
        else:
            post_data['del_row'] = data
        with self.login(self.user):
            return self.client.post(
                reverse(
                    'samplesheets:ajax_edit_row_delete',
                    kwargs={'project': self.project.sodar_uuid},
                ),
                json.dumps(post_data),
                **POST_KW,
            )

    def update_assay_row_uuids(self, update_sample: bool = True):
        """
        Update UUIDs for freshly added assay row, set self.row_uuids and
        self.row_names.
        """
        self.assay.refresh_from_db()
        # Update UUIDs in assay
        self.row_uuids = [
            '22222222-2222-2222-2222-00000000000' + str(i) for i in range(1, 8)
        ]
        self.row_names = []
        n_uuid = EDIT_SAMPLE_UUID
        u_name = GenericMaterial.objects.get(
            study=self.study, name=EDIT_SAMPLE_NAME
        ).unique_name

        for i in range(len(self.row_uuids) + 1):
            if i > 0 or update_sample:
                obj = get_node_obj(study=self.study, unique_name=u_name)
                obj.sodar_uuid = n_uuid
                obj.save()
            if i < len(self.row_uuids):
                for a in self.assay.arcs:
                    if a[0] == u_name:
                        u_name = a[1]
                        self.row_names.append(a[1])
                        break
                n_uuid = self.row_uuids[i]


class TestSheetContextAjaxView(IrodsDataRequestMixin, SamplesheetsViewTestBase):
    """Tests for SheetContextAjaxView"""

    # TODO: Test with realistic ISA-Tab examples using BIH configs (see #434)

    def _import_investigation(self, path: str = SHEET_PATH):
        """Set up investigation by importing from path"""
        self.inv = self.import_isa_from_file(path, self.project)
        # NOTE: This assumes one study and assay
        self.study = self.inv.studies.first()
        self.assay = self.study.assays.first()
        self.study_uuid = str(self.study.sodar_uuid)
        self.assay_uuid = str(self.assay.sodar_uuid)
        self.assay_path = self.irods_backend.get_path(self.assay)

    def setUp(self):
        super().setUp()
        self.maxDiff = None
        self.irods_backend = plugin_api.get_backend_api('omics_irods')
        self.url = reverse(
            'samplesheets:ajax_context',
            kwargs={'project': self.project.sodar_uuid},
        )

    def test_get(self):
        """Test SheetContextAjaxView GET"""
        self._import_investigation()
        with self.login(self.user):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

        rd = json.loads(response.data)
        rd.pop('csrf_token')  # HACK
        # Strip nested data tested in further test cases
        rd.pop('investigation', None)
        rd.pop('studies', None)
        rd.pop('perms', None)
        rd.pop('sheet_stats', None)
        exp = {
            'configuration': self.inv.get_configuration(),
            'inv_file_name': self.inv.file_name.split('/')[-1],
            'irods_status': False,
            'irods_path': None,
            'irods_backend_enabled': True if self.irods_backend else False,
            'parser_version': self.inv.parser_version,
            'parser_warnings': (True if self.inv.parser_warnings else False),
            'irods_webdav_enabled': settings.IRODS_WEBDAV_ENABLED,
            'irods_webdav_url': settings.IRODS_WEBDAV_URL,
            'mango_enable': settings.MANGO_ENABLE,
            'mango_url': irods_backend.get_mango_url(self.user),
            'external_link_labels': get_ext_link_labels(),
            'ontology_url_template': settings.SHEETS_ONTOLOGY_URL_TEMPLATE,
            'ontology_url_skip': settings.SHEETS_ONTOLOGY_URL_SKIP,
            'min_col_width': settings.SHEETS_MIN_COLUMN_WIDTH,
            'max_col_width': settings.SHEETS_MAX_COLUMN_WIDTH,
            'allow_editing': app_settings.get_default(
                APP_NAME, 'allow_editing'
            ),
            'sheet_sync_enabled': app_settings.get_default(
                APP_NAME, 'sheet_sync_enable'
            ),
            'site_read_only': False,
            'alerts': [],
            'project_uuid': str(self.project.sodar_uuid),
            'user_uuid': str(self.user.sodar_uuid),
        }
        self.assertEqual(rd, exp)

    def test_get_investigation(self):
        """Test GET for investigation return data"""
        self._import_investigation()
        with self.login(self.user):
            response = self.client.get(self.url)
        exp = {
            'identifier': self.inv.identifier,
            'title': self.inv.title,
            'description': None,
            'public_release_date': '',
            'submission_date': '',
            'comments': None,
            'ontology_source_refs': self.inv.ontology_source_refs,
            'sodar_uuid': str(self.inv.sodar_uuid),
        }
        self.assertEqual(json.loads(response.data)['investigation'], exp)

    def test_get_studies(self):
        """Test GET for study return data"""
        self._import_investigation()
        with self.login(self.user):
            response = self.client.get(self.url)
        exp = {
            self.study_uuid: {
                'display_name': self.study.get_name(),
                'file_name': 's_small.txt',
                'identifier': 's_small',
                'title': 'Small Germline Study',
                'description': '',
                'public_release_date': '',
                'submission_date': '',
                'comments': {
                    'Study Funding Agency': '',
                    'Study Grant Number': '',
                },
                'irods_path': self.irods_backend.get_path(self.study),
                'table_url': response.wsgi_request.build_absolute_uri(
                    reverse(
                        'samplesheets:ajax_study_tables',
                        kwargs={'study': self.study_uuid},
                    )
                ),
                'plugin_name': None,
                'plugin_title': None,
                'assays': {
                    self.assay_uuid: {
                        'name': self.assay.get_name(),
                        'display_name': self.assay.get_display_name(),
                        'file_name': 'a_small.txt',
                        'measurement_type': ASSAY_MEASURE_TYPE,
                        'technology_type': ASSAY_TECH_TYPE,
                        'technology_platform': '',
                        'comments': None,
                        'irods_path': self.irods_backend.get_path(self.assay),
                        'plugin_name': None,
                        'plugin_title': None,
                        'display_row_links': False,  # No links w/o plugin
                    }
                },
            }
        }
        self.assertEqual(json.loads(response.data)['studies'], exp)

    def test_get_perms(self):
        """Test GET for permission return data"""
        self._import_investigation()
        with self.login(self.user):
            response = self.client.get(self.url)
        exp = {
            'edit_sheet': True,
            'manage_sheet': True,
            'create_colls': True,
            'export_sheet': True,
            'delete_sheet': True,
            'view_versions': True,
            'update_cache': True,
            'view_tickets': True,
            'view_files': True,
            'is_superuser': True,
        }
        self.assertEqual(json.loads(response.data)['perms'], exp)

    def test_get_sheet_stats(self):
        """Test GET for sheet statistics return data"""
        self._import_investigation()
        with self.login(self.user):
            response = self.client.get(self.url)
        exp = {
            'study_count': Study.objects.filter(investigation=self.inv).count(),
            'assay_count': Assay.objects.filter(
                study__investigation=self.inv
            ).count(),
            'protocol_count': Protocol.objects.filter(
                study__investigation=self.inv
            ).count(),
            'process_count': Process.objects.filter(
                protocol__study__investigation=self.inv
            ).count(),
            'source_count': self.inv.get_material_count('SOURCE'),
            'material_count': self.inv.get_material_count('MATERIAL'),
            'sample_count': self.inv.get_material_count('SAMPLE'),
            'data_count': self.inv.get_material_count('DATA'),
        }
        self.assertEqual(json.loads(response.data)['sheet_stats'], exp)

    def test_get_study_plugin(self):
        """Test GET with study plugin"""
        self._import_investigation(SHEET_PATH_GERMLINE)
        with self.login(self.user):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        rd = json.loads(response.data)
        expected = {
            'display_name': self.study.get_name(),
            'file_name': 's_Template_Test.txt',
            'identifier': 'Template_Test',
            'title': 'Investigation Title',
            'description': '',
            'public_release_date': '',
            'submission_date': '',
            'comments': {
                'Study Funding Agency': '',
                'Study Grant Number': '',
            },
            'irods_path': self.irods_backend.get_path(self.study),
            'table_url': response.wsgi_request.build_absolute_uri(
                reverse(
                    'samplesheets:ajax_study_tables',
                    kwargs={'study': self.study_uuid},
                )
            ),
            'plugin_name': PLUGIN_NAME_GERMLINE,
            'plugin_title': PLUGIN_TITLE_GERMLINE,
        }
        rd['studies'][self.study_uuid].pop('assays')  # We only care about study
        self.assertEqual(rd['studies'][self.study_uuid], expected)

    def test_get_assay_plugin(self):
        """Test GET with assay plugin"""
        self._import_investigation(SHEET_PATH_SMALL2)
        with self.login(self.user):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        rd = json.loads(response.data)
        expected = {
            'name': self.assay.get_name(),
            'display_name': self.assay.get_display_name(),
            'file_name': 'a_small2.txt',
            'measurement_type': ASSAY_MEASURE_TYPE2,
            'technology_type': ASSAY_TECH_TYPE2,
            'technology_platform': 'LC-MS/MS',
            'comments': None,
            'irods_path': self.assay_path,
            'plugin_name': PLUGIN_NAME_PEP_MS,
            'plugin_title': PLUGIN_TITLE_PEP_MS,
            'display_row_links': False,  # This plugin disables row links
        }
        self.assertEqual(
            rd['studies'][self.study_uuid]['assays'][self.assay_uuid],
            expected,
        )

    def test_get_assay_comments(self):
        """Test GET with assay comments"""
        self._import_investigation()
        comments = {
            'SODAR Assay Plugin': 'samplesheets_assay_generic_raw',
            'SODAR Assay Row Link Display': False,
        }
        self.assay.comments = comments
        self.assay.save()
        with self.login(self.user):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        rd = json.loads(response.data)
        self.assertEqual(
            rd['studies'][self.study_uuid]['assays'][self.assay_uuid][
                'comments'
            ],
            comments,
        )

    def test_get_no_sheets(self):
        """Test GET without sample sheets"""
        # No importing of investigation
        with self.login(self.user):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

        rd = json.loads(response.data)
        rd.pop('csrf_token')  # HACK
        expected = {
            'configuration': None,
            'inv_file_name': None,
            'irods_status': None,
            'irods_backend_enabled': True if self.irods_backend else False,
            'parser_version': None,
            'parser_warnings': False,
            'irods_webdav_enabled': settings.IRODS_WEBDAV_ENABLED,
            'irods_webdav_url': settings.IRODS_WEBDAV_URL,
            'mango_enable': settings.MANGO_ENABLE,
            'mango_url': irods_backend.get_mango_url(self.user),
            'external_link_labels': None,
            'min_col_width': settings.SHEETS_MIN_COLUMN_WIDTH,
            'max_col_width': settings.SHEETS_MAX_COLUMN_WIDTH,
            'allow_editing': app_settings.get_default(
                APP_NAME, 'allow_editing'
            ),
            'sheet_sync_enabled': app_settings.get_default(
                APP_NAME, 'sheet_sync_enable'
            ),
            'site_read_only': False,
            'alerts': [],
            'project_uuid': str(self.project.sodar_uuid),
            'user_uuid': str(self.user.sodar_uuid),
            'investigation': {},
            'studies': {},
            'perms': {
                'edit_sheet': True,
                'manage_sheet': True,
                'create_colls': True,
                'export_sheet': True,
                'delete_sheet': True,
                'view_versions': True,
                'update_cache': True,
                'view_tickets': True,
                'view_files': True,
                'is_superuser': True,
            },
            'sheet_stats': {},
        }
        self.assertEqual(rd, expected)

    # TODO: Test anonymous request and irods_webdav_enabled

    def test_get_irods_request_alert_owner(self):
        """Test GET with active iRODS request alert as owner"""
        self._import_investigation()
        self.inv.irods_status = True
        self.inv.save()
        self.make_irods_request(
            project=self.project,
            action=IRODS_REQUEST_ACTION_DELETE,
            path=iRODSPath(
                self.irods_backend.get_path(self.assay), 'test', 'xxx.bam'
            ),
            user=self.user,
            status=IRODS_REQUEST_STATUS_ACTIVE,
        )

        with self.login(self.user):
            response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        rd = json.loads(response.data)
        self.assertEqual(len(rd['alerts']), 1)
        self.assertEqual(
            rd['alerts'][0]['html'],
            ACTIVE_REQ_ALERT.format(
                url=reverse(
                    'samplesheets:irods_requests',
                    kwargs={'project': self.project.sodar_uuid},
                )
            ),
        )

    def test_get_irods_request_alert_contributor(self):
        """Test GET with active iRODS request alert as contributor"""
        self._import_investigation()
        self.inv.irods_status = True
        self.inv.save()
        self.make_irods_request(
            project=self.project,
            action=IRODS_REQUEST_ACTION_DELETE,
            path=iRODSPath(
                self.irods_backend.get_path(self.assay), 'test', 'xxx.bam'
            ),
            user=self.user,
            status=IRODS_REQUEST_STATUS_ACTIVE,
        )
        with self.login(self.user_contributor):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        rd = json.loads(response.data)
        self.assertEqual(len(rd['alerts']), 0)

    def test_get_inherited_owner(self):
        """Test GET as inherited owner"""
        self._import_investigation()
        # Set up category owner
        user_cat = self.make_user('user_cat')
        self.make_assignment(self.category, user_cat, self.role_owner)
        with self.login(user_cat):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        rd = json.loads(response.data)
        self.assertEqual(rd['perms']['edit_sheet'], True)

    def test_get_display_row_links_override(self):
        """Test GET with assay row link display override"""
        self._import_investigation()
        self.assay.comments[ROW_LINK_DISPLAY_COMMENT] = 'false'
        self.assay.save()
        with self.login(self.user):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        rd = json.loads(response.data)
        # Initial value was True
        self.assertFalse(
            rd['studies'][self.study_uuid]['assays'][self.assay_uuid][
                'display_row_links'
            ]
        )

    def test_get_guest(self):
        """Test GET as guest"""
        # Import sheet with assay plugin and enabled row links
        self._import_investigation(SHEET_PATH_GERMLINE)
        self.inv.irods_status = True
        self.inv.save()
        with self.login(self.user_guest):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        rd = json.loads(response.data)
        expected = {
            'edit_sheet': False,
            'manage_sheet': False,
            'create_colls': False,
            'export_sheet': True,
            'delete_sheet': False,
            'view_versions': True,
            'update_cache': False,
            'view_tickets': False,
            'view_files': True,
            'is_superuser': False,
        }
        self.assertEqual(rd['perms'], expected)
        self.assertEqual(
            rd['studies'][self.study_uuid]['assays'][self.assay_uuid][
                'display_row_links'
            ],
            True,
        )

    def test_get_viewer(self):
        """Test GET as viewer"""
        self._import_investigation(SHEET_PATH_GERMLINE)
        self.inv.irods_status = True
        self.inv.save()
        with self.login(self.user_viewer):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        rd = json.loads(response.data)
        expected = {
            'edit_sheet': False,
            'manage_sheet': False,
            'create_colls': False,
            'export_sheet': True,
            'delete_sheet': False,
            'view_versions': True,
            'update_cache': False,
            'view_tickets': False,
            'view_files': False,  # No access to files for viewer
            'is_superuser': False,
        }
        self.assertEqual(rd['perms'], expected)
        self.assertEqual(
            rd['studies'][self.study_uuid]['assays'][self.assay_uuid][
                'display_row_links'
            ],
            False,
        )

    def test_get_read_only_owner(self):
        """Test GET with site read-only mode as owner"""
        self._import_investigation()
        app_settings.set('projectroles', 'site_read_only', True)
        with self.login(self.user_owner):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        rd = json.loads(response.data)
        self.assertEqual(rd['site_read_only'], True)
        expected = {
            'edit_sheet': False,
            'manage_sheet': False,
            'create_colls': False,
            'export_sheet': True,
            'delete_sheet': False,
            'view_versions': True,
            'update_cache': False,
            'view_tickets': True,
            'view_files': True,
            'is_superuser': False,
        }
        self.assertEqual(rd['perms'], expected)

    def test_get_read_only_superuser(self):
        """Test GET with site read-only mode as superuser"""
        self._import_investigation()
        app_settings.set('projectroles', 'site_read_only', True)
        with self.login(self.user):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        rd = json.loads(response.data)
        self.assertEqual(rd['site_read_only'], True)
        expected = {
            'edit_sheet': True,
            'manage_sheet': True,
            'create_colls': True,
            'export_sheet': True,
            'delete_sheet': True,
            'view_versions': True,
            'update_cache': True,
            'view_tickets': True,
            'view_files': True,
            'is_superuser': True,
        }
        self.assertEqual(rd['perms'], expected)

    @override_settings(MANGO_ENABLE=True)
    def test_get_mango(self):
        """Test GET with ManGO enabled"""
        with self.login(self.user):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

        rd = json.loads(response.data)
        self.assertTrue(rd['mango_enable'])
        self.assertEqual(
            rd['mango_url'],
            irods_backend.get_mango_url(self.user),
        )


class TestStudyTablesAjaxView(IrodsAccessTicketMixin, SamplesheetsViewTestBase):
    """Tests for StudyTablesAjaxView"""

    # TODO: Test with realistic ISA-Tab examples using BIH configs (see #434)

    def setUp(self):
        super().setUp()
        self.inv = self.import_isa_from_file(SHEET_PATH, self.project)
        self.study = self.inv.studies.first()
        self.assay = self.study.assays.first()
        # Allow sample sheet editing in project
        app_settings.set(APP_NAME, 'allow_editing', True, project=self.project)
        # Set up helpers
        self.cache_backend = plugin_api.get_backend_api('sodar_cache')
        self.cache_name = STUDY_TABLE_CACHE_ITEM.format(
            study=self.study.sodar_uuid
        )
        self.cache_args = [APP_NAME, self.cache_name, self.project]
        self.url = reverse(
            'samplesheets:ajax_study_tables',
            kwargs={'study': self.study.sodar_uuid},
        )

    def test_get(self):
        """Test StudyTablesAjaxView GET"""
        with self.login(self.user):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        ret_data = response.data
        self.assertIn('study', ret_data)
        self.assertIn('tables', ret_data)
        self.assertNotIn('render_error', ret_data)
        self.assertNotIn('shortcuts', ret_data['tables']['study'])
        self.assertEqual(len(ret_data['tables']['assays']), 1)
        self.assertIn('uuid', ret_data['tables']['study']['table_data'][0][0])
        self.assertIn('table_heights', ret_data)
        self.assertEqual(
            ret_data['table_heights']['study'],
            RENDER_HEIGHT_HEADERS
            + len(ret_data['tables']['study']['table_data']) * RENDER_HEIGHT_ROW
            + RENDER_HEIGHT_SCROLLBAR,
        )
        a_uuid = str(self.assay.sodar_uuid)
        self.assertEqual(
            ret_data['table_heights']['assays'][a_uuid],
            RENDER_HEIGHT_HEADERS
            + len(ret_data['tables']['assays'][a_uuid]['table_data'])
            * RENDER_HEIGHT_ROW
            + RENDER_HEIGHT_SCROLLBAR,
        )
        self.assertIn('display_config', ret_data)
        self.assertNotIn('edit_context', ret_data)

    def test_get_edit(self):
        """Test GET with edit mode enabled"""
        with self.login(self.user):
            response = self.client.get(self.url, {'edit': 1})
        self.assertEqual(response.status_code, 200)
        # Assert return data correctness
        ret_data = response.data
        self.assertIn('study', ret_data)
        self.assertIn('tables', ret_data)
        self.assertNotIn('render_error', ret_data)
        self.assertNotIn('shortcuts', ret_data['tables']['study'])
        self.assertEqual(len(ret_data['tables']['assays']), 1)
        self.assertIn('uuid', ret_data['tables']['study']['table_data'][0][0])
        self.assertIn('table_heights', ret_data)
        default_height = app_settings.get(
            APP_NAME, 'sheet_table_height', user=self.user
        )
        self.assertEqual(ret_data['table_heights']['study'], default_height)
        a_uuid = str(self.assay.sodar_uuid)
        self.assertEqual(
            ret_data['table_heights']['assays'][a_uuid], default_height
        )
        self.assertIn('display_config', ret_data)
        self.assertIn('study_config', ret_data)
        self.assertIn('edit_context', ret_data)
        self.assertIn('sodar_ontologies', ret_data['edit_context'])
        self.assertIsNotNone(ret_data['edit_context']['samples'])
        self.assertIsNotNone(ret_data['edit_context']['protocols'])

    def test_get_viewer(self):
        """Test GET as viewer"""
        with self.login(self.user_viewer):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        ret_data = response.data
        # Study iRODS data should not be included
        self.assertNotIn('shortcuts', ret_data['tables']['study'])
        a_uuid = str(self.assay.sodar_uuid)
        self.assertIn('table_data', ret_data['tables']['assays'][a_uuid])
        # Assay iRODS data should not be included
        self.assertNotIn('irods_paths', ret_data['tables']['assays'][a_uuid])
        self.assertNotIn('shortcuts', ret_data['tables']['assays'][a_uuid])

    def test_get_study_cache(self):
        """Test GET for cached study table creation on retrieval"""
        self.assertIsNone(self.cache_backend.get_cache_item(*self.cache_args))
        self.assertEqual(JSONCacheItem.objects.count(), 0)
        with self.login(self.user):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(
            self.cache_backend.get_cache_item(*self.cache_args)
        )
        self.assertEqual(JSONCacheItem.objects.count(), 1)

    def test_get_study_cache_existing(self):
        """Test GET with existing cached study tables"""
        study_tables = table_builder.build_study_tables(self.study)
        cache_name = STUDY_TABLE_CACHE_ITEM.format(study=self.study.sodar_uuid)
        self.cache_backend.set_cache_item(
            APP_NAME, cache_name, study_tables, 'json', self.project
        )
        self.assertIsNotNone(
            self.cache_backend.get_cache_item(*self.cache_args)
        )
        self.assertEqual(JSONCacheItem.objects.count(), 1)
        with self.login(self.user):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(
            self.cache_backend.get_cache_item(*self.cache_args)
        )
        self.assertEqual(JSONCacheItem.objects.count(), 1)


class TestStudyLinksAjaxView(SamplesheetsViewTestBase):
    """Tests for StudyLinksAjaxView"""

    # NOTE: See test_views_ajax_taskflow for more tests

    def setUp(self):
        super().setUp()
        self.inv = self.import_isa_from_file(SHEET_PATH, self.project)
        self.study = self.inv.studies.first()
        self.assay = self.study.assays.first()

    def test_get_plugin_not_found(self):
        """Test StudyLinksAjaxView GET without plugin"""
        with self.login(self.user):
            response = self.client.get(
                reverse(
                    'samplesheets:ajax_study_links',
                    kwargs={'study': self.study.sodar_uuid},
                )
            )
        self.assertEqual(response.status_code, 404)  # No plugin for ISA-Tab
        self.assertEqual(response.data, {'error': STUDY_PLUGIN_NOT_FOUND_MSG})
        self.assertNotIn('data', response.data)


class TestSheetWarningsAjaxView(SamplesheetsViewTestBase):
    """Tests for SheetWarningsAjaxView"""

    # TODO: Test with realistic ISA-Tab examples using BIH configs (see #434)

    def setUp(self):
        super().setUp()
        self.inv = self.import_isa_from_file(SHEET_PATH, self.project)

    def test_get(self):
        """Test SheetWarningsAjaxView GET"""
        with self.login(self.user):
            response = self.client.get(
                reverse(
                    'samplesheets:ajax_warnings',
                    kwargs={'project': self.project.sodar_uuid},
                )
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['warnings'], self.inv.parser_warnings)


class TestInvestigationUpdateAjaxView(
    SampleSheetModelMixin, SamplesheetsViewTestBase
):
    """Tests for InvestigationUpdateAjaxView"""

    def _get_tl_event(self):
        """Return investigation update timeline event"""
        return TimelineEvent.objects.filter(
            project=self.project,
            app=APP_NAME,
            event_name='sheet_investigation_update',
        ).first()

    def setUp(self):
        super().setUp()
        self.inv = self.import_isa_from_file(SHEET_PATH, self.project)
        self.post_data = {
            'inv_meta': {
                'identifier': 'i_small_updated',
                'title': 'Updated Investigation',
                'description': 'Updated description',
                'file_name': 'i_small_updated.txt',
                'submission_date': '2026-10-15',
                'public_release_date': '2026-11-27',
            },
            'comments': {COMMENT_KEY: 'test value'},
        }
        self.url = reverse(
            'samplesheets:ajax_inv_update',
            kwargs={'investigation': self.inv.sodar_uuid},
        )

    def test_post(self):
        """Test InvestigationUpdateAjaxView POST"""
        self.assertEqual(self.inv.identifier, 'i_small')
        self.assertEqual(self.inv.title, 'Small Investigation')
        self.assertEqual(self.inv.description, '')
        self.assertEqual(self.inv.file_name, 'i_small/i_small.txt')
        self.assertEqual(self.inv.submission_date, None)
        self.assertEqual(self.inv.public_release_date, None)
        self.assertEqual(self.inv.comments, {})
        self.assertEqual(len(self.inv.headers), 5)
        self.assertFalse(
            any([h.startswith('Comment[') for h in self.inv.headers])
        )
        self.assertIsNone(self._get_tl_event())

        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)

        self.inv.refresh_from_db()
        p_meta = self.post_data['inv_meta']
        self.assertEqual(self.inv.identifier, p_meta['identifier'])
        self.assertEqual(self.inv.title, p_meta['title'])
        self.assertEqual(self.inv.description, p_meta['description'])
        self.assertEqual(self.inv.file_name, 'i_small/' + p_meta['file_name'])
        self.assertEqual(
            self.inv.submission_date.strftime('%Y-%m-%d'),
            p_meta['submission_date'],
        )
        self.assertEqual(
            self.inv.public_release_date.strftime('%Y-%m-%d'),
            p_meta['public_release_date'],
        )
        self.assertEqual(self.inv.comments, self.post_data['comments'])
        self.assertEqual(len(self.inv.headers), 6)
        self.assertIn(f'Comment[{COMMENT_KEY}]', self.inv.headers)

        tl_event = self._get_tl_event()
        self.assertEqual(tl_event.extra_data, self.post_data)
        self.assertEqual(tl_event.get_status().status_type, 'OK')

    def test_post_identifier_empty(self):
        """Test POST with empty identifier"""
        self.post_data['inv_meta']['identifier'] = ''
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], ID_EMPTY_MSG)
        self.inv.refresh_from_db()
        self.assertEqual(self.inv.identifier, 'i_small')
        self.assertEqual(
            self._get_tl_event().get_status().status_type, 'FAILED'
        )

    def test_post_file_name_no_path(self):
        """Test POST with original file_name not containing subpath"""
        self.inv.file_name = 'i_small.txt'
        self.inv.save()
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        self.inv.refresh_from_db()
        self.assertEqual(self.inv.file_name, 'i_small_updated.txt')

    def test_post_file_name_empty(self):
        """Test POST with empty file_name"""
        self.post_data['inv_meta']['file_name'] = ''
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], FILE_INVALID_MSG)

    def test_post_file_name_prefix_invalid(self):
        """Test POST with invalid file_name prefix"""
        self.post_data['inv_meta']['file_name'] = 's_small.txt'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], FILE_INVALID_MSG)

    def test_post_file_name_suffix_invalid(self):
        """Test POST with invalid file_name suffix"""
        self.post_data['inv_meta']['file_name'] = 'i_small.pdf'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], FILE_INVALID_MSG)

    def test_post_file_name_suffix_whitespace(self):
        """Test POST with invalid file_name suffix"""
        self.post_data['inv_meta']['file_name'] = 'i_small space.txt'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], FILE_INVALID_MSG)

    def test_post_file_name_chars_invalid(self):
        """Test POST with invalid file_name characters"""
        self.post_data['inv_meta']['file_name'] = 'i_small(not/allowed!).txt'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], FILE_INVALID_MSG)

    def test_post_submission_date_empty(self):
        """Test POST with empty submission_date"""
        self.inv.submission_date = '2026-01-15'
        self.inv.save()
        self.post_data['inv_meta']['submission_date'] = ''
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        self.inv.refresh_from_db()
        self.assertEqual(self.inv.submission_date, None)

    def test_post_submission_date_invalid(self):
        """Test POST with invalid submission_date"""
        self.post_data['inv_meta']['submission_date'] = 'NOT-A-VALID-DATE'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data['detail'],
            DATE_INVALID_MSG.format(field='submission_date'),
        )

    def test_post_public_release_date_empty(self):
        """Test POST with empty public_release_date"""
        self.inv.public_release_date = '2026-01-15'
        self.inv.save()
        self.post_data['inv_meta']['public_release_date'] = ''
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        self.inv.refresh_from_db()
        self.assertEqual(self.inv.public_release_date, None)

    def test_post_public_release_date_invalid(self):
        """Test POST with invalid public_release_date"""
        self.post_data['inv_meta']['public_release_date'] = 'NOT-A-VALID-DATE'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data['detail'],
            DATE_INVALID_MSG.format(field='public_release_date'),
        )

    def test_post_comments_multi(self):
        """Test POST with multiple comments"""
        self.assertEqual(len(self.inv.headers), 5)
        self.post_data['comments'][COMMENT_KEY2] = 'test value'

        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)

        self.inv.refresh_from_db()
        self.assertEqual(self.inv.comments, self.post_data['comments'])
        self.assertEqual(len(self.inv.headers), 7)
        self.assertIn(f'Comment[{COMMENT_KEY}]', self.inv.headers)
        self.assertIn(f'Comment[{COMMENT_KEY2}]', self.inv.headers)

    def test_post_comments_remove(self):
        """Test POST with removed comment"""
        self.inv.comments = {COMMENT_KEY: 'test value'}
        self.inv.headers.append(f'Comment[{COMMENT_KEY}]')
        self.inv.save()
        self.assertEqual(len(self.inv.headers), 6)
        self.post_data['comments'] = {COMMENT_KEY2: 'test value'}

        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)

        self.inv.refresh_from_db()
        self.assertEqual(self.inv.comments, {COMMENT_KEY2: 'test value'})
        self.assertEqual(len(self.inv.headers), 6)
        self.assertNotIn(f'Comment[{COMMENT_KEY}]', self.inv.headers)
        self.assertIn(f'Comment[{COMMENT_KEY2}]', self.inv.headers)

    def test_post_uuid_invalid(self):
        """Test POST with invalid investigation UUID"""
        url = reverse(
            'samplesheets:ajax_inv_update',
            kwargs={'investigation': uuid.uuid4()},
        )
        with self.login(self.user):
            response = self.client.post(
                url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 404)


class TestStudyUpdateAjaxView(SampleSheetModelMixin, SamplesheetsViewTestBase):
    """Tests for StudyUpdateAjaxView"""

    def _get_tl_event(self):
        """Return investigation update timeline event"""
        return TimelineEvent.objects.filter(
            project=self.project,
            app=APP_NAME,
            event_name='sheet_study_update',
        ).first()

    def setUp(self):
        super().setUp()
        self.inv = self.import_isa_from_file(SHEET_PATH, self.project)
        self.study = self.inv.studies.first()
        self.post_data = {
            'study_meta': {
                'identifier': 's_small_updated',
                'title': 'Updated Germline Study',
                'description': 'Updated description',
                'file_name': 's_small_updated.txt',
                'submission_date': '2026-10-15',
                'public_release_date': '2026-11-27',
            },
            'comments': {
                'Study Grant Number': '123',
                'Study Funding Agency': 'The Agency of Study Funding',
            },
        }
        self.url = reverse(
            'samplesheets:ajax_study_update',
            kwargs={'study': self.study.sodar_uuid},
        )

    def test_post(self):
        """Test StudyUpdateAjaxView POST"""
        self.assertEqual(self.study.identifier, 's_small')
        self.assertEqual(self.study.title, 'Small Germline Study')
        self.assertEqual(self.study.description, '')
        self.assertEqual(self.study.file_name, 's_small.txt')
        self.assertEqual(self.study.submission_date, None)
        self.assertEqual(self.study.public_release_date, None)
        self.assertEqual(
            self.study.comments,
            {'Study Grant Number': '', 'Study Funding Agency': ''},
        )
        self.assertEqual(len(self.study.headers), 8)
        self.assertIsNone(self._get_tl_event())

        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)

        self.study.refresh_from_db()
        p_meta = self.post_data['study_meta']
        self.assertEqual(self.study.identifier, p_meta['identifier'])
        self.assertEqual(self.study.title, p_meta['title'])
        self.assertEqual(self.study.description, p_meta['description'])
        self.assertEqual(self.study.file_name, p_meta['file_name'])
        self.assertEqual(
            self.study.submission_date.strftime('%Y-%m-%d'),
            p_meta['submission_date'],
        )
        self.assertEqual(
            self.study.public_release_date.strftime('%Y-%m-%d'),
            p_meta['public_release_date'],
        )
        self.assertEqual(self.study.comments, self.post_data['comments'])
        self.assertEqual(len(self.study.headers), 8)

        tl_event = self._get_tl_event()
        self.assertEqual(tl_event.extra_data, self.post_data)
        self.assertEqual(tl_event.get_status().status_type, 'OK')

    def test_post_identifier_empty(self):
        """Test POST with empty identifier"""
        self.post_data['study_meta']['identifier'] = ''
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], ID_EMPTY_MSG)
        self.study.refresh_from_db()
        self.assertEqual(self.study.identifier, 's_small')
        self.assertEqual(
            self._get_tl_event().get_status().status_type, 'FAILED'
        )

    def test_post_identifier_dupe(self):
        """Test POST with duplicate identifier within investigation"""
        # Create dummy study with the identifier we are trying to set
        self.make_study(
            identifier='s_small2',
            file_name='s_small2.txt',
            investigation=self.inv,
            title='Another Study',
            description='',
            comments={},
        )
        self.post_data['study_meta']['identifier'] = 's_small2'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], STUDY_EDIT_ID_DUPE_MSG)

    def test_post_file_name_dupe(self):
        """Test POST with duplicate file_name within investigation"""
        self.make_study(
            identifier='s_small2',
            file_name='s_small2.txt',
            investigation=self.inv,
            title='Another Study',
            description='',
            comments={},
        )
        self.post_data['study_meta']['file_name'] = 's_small2.txt'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], FILE_DUPE_MSG)
        self.study.refresh_from_db()
        self.assertEqual(self.study.file_name, 's_small.txt')

    def test_post_file_name_empty(self):
        """Test POST with empty file_name"""
        self.post_data['study_meta']['file_name'] = ''
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], FILE_INVALID_MSG)

    def test_post_file_name_prefix_invalid(self):
        """Test POST with invalid file_name prefix"""
        self.post_data['study_meta']['file_name'] = 'a_small.txt'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], FILE_INVALID_MSG)

    def test_post_file_name_suffix_invalid(self):
        """Test POST with invalid file_name suffix"""
        self.post_data['study_meta']['file_name'] = 's_small.pdf'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], FILE_INVALID_MSG)

    def test_post_file_name_suffix_whitespace(self):
        """Test POST with invalid file_name suffix"""
        self.post_data['study_meta']['file_name'] = 's_small space.txt'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], FILE_INVALID_MSG)

    def test_post_file_name_chars_invalid(self):
        """Test POST with invalid file_name characters"""
        self.post_data['study_meta']['file_name'] = 's_small(not/allowed!).txt'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], FILE_INVALID_MSG)

    def test_post_submission_date_empty(self):
        """Test POST with empty submission_date"""
        self.study.submission_date = '2026-01-15'
        self.study.save()
        self.post_data['study_meta']['submission_date'] = ''
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        self.study.refresh_from_db()
        self.assertEqual(self.study.submission_date, None)

    def test_post_submission_date_invalid(self):
        """Test POST with invalid submission_date"""
        self.post_data['study_meta']['submission_date'] = 'NOT-A-VALID-DATE'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data['detail'],
            DATE_INVALID_MSG.format(field='submission_date'),
        )

    def test_post_public_release_date_empty(self):
        """Test POST with empty public_release_date"""
        self.study.public_release_date = '2026-01-15'
        self.study.save()
        self.post_data['study_meta']['public_release_date'] = ''
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        self.study.refresh_from_db()
        self.assertEqual(self.study.public_release_date, None)

    def test_post_public_release_date_invalid(self):
        """Test POST with invalid public_release_date"""
        self.post_data['study_meta']['public_release_date'] = 'NOT-A-VALID-DATE'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data['detail'],
            DATE_INVALID_MSG.format(field='public_release_date'),
        )

    def test_post_comments_insert(self):
        """Test POST with inserted comment"""
        self.post_data['comments'][COMMENT_KEY] = 'test_data'
        self.assertEqual(len(self.study.headers), 8)
        self.assertNotIn(f'Comment[{COMMENT_KEY}]', self.study.headers)

        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)

        self.study.refresh_from_db()
        self.assertEqual(self.study.comments, self.post_data['comments'])
        self.assertEqual(len(self.study.headers), 9)
        self.assertIn(f'Comment[{COMMENT_KEY}]', self.study.headers)

    def test_post_comments_remove(self):
        """Test POST with removed comments"""
        self.post_data['comments'] = {COMMENT_KEY: 'test_data'}
        self.assertEqual(len(self.study.headers), 8)
        self.assertNotIn(f'Comment[{COMMENT_KEY}]', self.study.headers)

        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)

        self.study.refresh_from_db()
        self.assertEqual(self.study.comments, self.post_data['comments'])
        self.assertEqual(len(self.study.headers), 7)
        self.assertIn(f'Comment[{COMMENT_KEY}]', self.study.headers)

    def test_post_uuid_invalid(self):
        """Test POST with invalid study UUID"""
        url = reverse(
            'samplesheets:ajax_study_update',
            kwargs={'study': uuid.uuid4()},
        )
        with self.login(self.user):
            response = self.client.post(
                url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 404)


class TestAssayUpdateAjaxView(SampleSheetModelMixin, SamplesheetsViewTestBase):
    """Tests for AssayUpdateAjaxView"""

    def _get_tl_event(self):
        """Return investigation update timeline event"""
        return TimelineEvent.objects.filter(
            project=self.project,
            app=APP_NAME,
            event_name='sheet_assay_update',
        ).first()

    def setUp(self):
        super().setUp()
        self.inv = self.import_isa_from_file(SHEET_PATH, self.project)
        self.study = self.inv.studies.first()
        self.assay = self.study.assays.first()
        self.post_data = {
            'assay_meta': {
                'file_name': 'a_small_updated.txt',
                'measurement_type': deepcopy(ASSAY_MEASURE_TYPE2),
                'technology_platform': 'ACME 9000',
                'technology_type': deepcopy(ASSAY_TECH_TYPE2),
            },
            'comments': {
                COMMENT_KEY: 'test value',
                sc.ISA_META_ASSAY_DISPLAY_NAME: 'Updated Small Assay',
            },
        }
        self.url = reverse(
            'samplesheets:ajax_assay_update',
            kwargs={'assay': self.assay.sodar_uuid},
        )

    def test_post(self):
        """Test AssayUpdateAjaxView POST"""
        self.assertEqual(self.assay.file_name, 'a_small.txt')
        self.assertEqual(self.assay.measurement_type, ASSAY_MEASURE_TYPE)
        self.assertEqual(self.assay.technology_platform, '')
        self.assertEqual(self.assay.technology_type, ASSAY_TECH_TYPE)
        self.assertEqual(self.assay.comments, {})
        self.assertEqual(len(self.assay.headers), 8)
        self.assertIsNone(self._get_tl_event())

        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)

        self.assay.refresh_from_db()
        a_meta = self.post_data['assay_meta']
        self.assertEqual(self.assay.file_name, a_meta['file_name'])
        self.assertEqual(self.assay.measurement_type, ASSAY_MEASURE_TYPE2)
        self.assertEqual(
            self.assay.technology_platform, a_meta['technology_platform']
        )
        self.assertEqual(self.assay.technology_type, ASSAY_TECH_TYPE2)
        self.assertEqual(self.assay.comments, self.post_data['comments'])
        self.assertEqual(
            self.assay.get_display_name(),
            self.post_data['comments'][sc.ISA_META_ASSAY_DISPLAY_NAME],
        )
        self.assertEqual(len(self.assay.headers), 10)

        tl_event = self._get_tl_event()
        self.assertEqual(tl_event.extra_data, self.post_data)
        self.assertEqual(tl_event.get_status().status_type, 'OK')

    def test_post_file_name_dupe(self):
        """Test POST with duplicate file_name within investigation"""
        self.make_assay(
            file_name='a_small2.txt',
            study=self.study,
            tech_platform='',
            tech_type='nucleotide sequencing',
            measurement_type='environmental gene survey',
            arcs=[],
            comments={},
        )
        self.post_data['assay_meta']['file_name'] = 'a_small2.txt'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], FILE_DUPE_MSG)
        self.study.refresh_from_db()
        self.assertEqual(self.assay.file_name, 'a_small.txt')
        self.assertEqual(
            self._get_tl_event().get_status().status_type, 'FAILED'
        )

    def test_post_file_name_empty(self):
        """Test POST with empty file_name"""
        self.post_data['assay_meta']['file_name'] = ''
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], FILE_INVALID_MSG)

    def test_post_file_name_prefix_invalid(self):
        """Test POST with invalid file_name prefix"""
        self.post_data['assay_meta']['file_name'] = 's_small.txt'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], FILE_INVALID_MSG)

    def test_post_file_name_suffix_invalid(self):
        """Test POST with invalid file_name suffix"""
        self.post_data['assay_meta']['file_name'] = 'a_small.pdf'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], FILE_INVALID_MSG)

    def test_post_file_name_suffix_whitespace(self):
        """Test POST with invalid file_name suffix"""
        self.post_data['assay_meta']['file_name'] = 'a_small space.txt'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], FILE_INVALID_MSG)

    def test_post_file_name_chars_invalid(self):
        """Test POST with invalid file_name characters"""
        self.post_data['assay_meta']['file_name'] = 'a_small(not/allowed!).txt'
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], FILE_INVALID_MSG)

    def test_post_measure_type_name_only(self):
        """Test POST with only name set for measurement type"""
        self.post_data['assay_meta']['measurement_type']['accession'] = None
        self.post_data['assay_meta']['measurement_type']['ontology_name'] = None
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)

    def test_post_measure_type_no_name(self):
        """Test POST with no name for measurement type"""
        self.post_data['assay_meta']['measurement_type']['name'] = ''
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], ASSAY_TYPE_NO_NAME_MSG)

    def test_post_measure_type_no_accession(self):
        """Test POST with no accession for measurement type"""
        self.post_data['assay_meta']['measurement_type']['accession'] = None
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], ASSAY_TYPE_REF_UNSET_MSG)

    def test_post_measure_type_no_ontology(self):
        """Test POST with no ontology name for measurement type"""
        self.post_data['assay_meta']['measurement_type']['ontology_name'] = None
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], ASSAY_TYPE_REF_UNSET_MSG)

    def test_post_measure_type_unknown_ontology(self):
        """Test POST with measurement type ontology name not in refs"""
        self.post_data['assay_meta']['measurement_type']['ontology_name'] = (
            'NOT_IN_REFS'
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], ASSAY_TYPE_REF_UNKNOWN_MSG)

    def test_post_tech_type_name_only(self):
        """Test POST with only name set for technology type"""
        self.post_data['assay_meta']['technology_type']['accession'] = None
        self.post_data['assay_meta']['technology_type']['ontology_name'] = None
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)

    def test_post_tech_type_no_name(self):
        """Test POST with no name for technology type"""
        self.post_data['assay_meta']['technology_type']['name'] = ''
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], ASSAY_TYPE_NO_NAME_MSG)

    def test_post_tech_type_no_accession(self):
        """Test POST with no accession for technology type"""
        self.post_data['assay_meta']['technology_type']['accession'] = None
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], ASSAY_TYPE_REF_UNSET_MSG)

    def test_post_tech_type_no_ontology(self):
        """Test POST with no ontology name for technology type"""
        self.post_data['assay_meta']['technology_type']['ontology_name'] = None
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], ASSAY_TYPE_REF_UNSET_MSG)

    def test_post_tech_type_unknown_ontology(self):
        """Test POST with technology type ontology name not in refs"""
        self.post_data['assay_meta']['technology_type']['ontology_name'] = (
            'NOT_IN_REFS'
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], ASSAY_TYPE_REF_UNKNOWN_MSG)

    def test_post_comments_override(self):
        """Test POST with comments override"""
        comm_key = 'Another Test Comment'
        self.assay.comments = {comm_key: 'test value'}
        self.assay.save()

        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)

        self.assay.refresh_from_db()
        self.assertEqual(self.assay.comments, self.post_data['comments'])
        self.assertNotIn(comm_key, self.assay.comments)


class TestSheetCellEditAjaxView(AltProjectMixin, SamplesheetsViewTestBase):
    """Tests for SheetCellEditAjaxView"""

    @classmethod
    def _convert_ontology_value(cls, value: Any) -> dict:
        """
        Convert ontology value data sent in an edit request into a format
        expected in the database.
        NOTE: Regarding empty units, see issue #973
        """
        if isinstance(value, list) and len(value) == 1:
            value = {'value': value[0]}
        elif isinstance(value, list):
            value = {'value': value}
        if 'unit' not in value:
            value['unit'] = None
        return value

    def setUp(self):
        super().setUp()
        self.inv = self.import_isa_from_file(SHEET_PATH, self.project)
        self.study = self.inv.studies.first()
        # Set up POST data
        self.post_data = {'updated_cells': []}
        # Set up helpers
        self.cache_backend = plugin_api.get_backend_api('sodar_cache')
        self.cache_name = STUDY_TABLE_CACHE_ITEM.format(
            study=self.study.sodar_uuid
        )
        self.cache_args = [APP_NAME, self.cache_name, self.project]
        self.url = reverse(
            'samplesheets:ajax_edit_cell',
            kwargs={'project': self.project.sodar_uuid},
        )

    def test_post_material_name(self):
        """Test SheetCellEditAjaxView POST with material name"""
        obj = GenericMaterial.objects.get(study=self.study, name='0816')
        new_name = '0816aaa'
        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': 'name',
                'header_type': 'name',
                'obj_cls': 'GenericMaterial',
                'value': new_name,
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(obj.name, new_name)

    def test_post_material_name_empty(self):
        """Test POST with empty material name (should fail)"""
        obj = GenericMaterial.objects.get(study=self.study, name='0816')
        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': 'name',
                'header_type': 'name',
                'obj_cls': 'GenericMaterial',
                'value': '',
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 500)
        obj.refresh_from_db()
        self.assertEqual(obj.name, '0816')

    def test_post_performer(self):
        """Test POST with process performer"""
        obj = Process.objects.filter(study=self.study, assay=None).first()
        value = 'Alice Example <alice@example.com>'
        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': 'Performer',
                'header_type': 'performer',
                'obj_cls': 'Process',
                'value': value,
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(obj.performer, value)

    def test_post_performer_list(self):
        """Test POST with process performer and list value"""
        obj = Process.objects.filter(study=self.study, assay=None).first()
        value = [
            'Alice Example <alice@example.com>',
            'Bob Example <bob@example.com>',
        ]
        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': 'Performer',
                'header_type': 'performer',
                'obj_cls': 'Process',
                'value': value,
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(obj.performer, ';'.join(value))

    def test_post_perform_date(self):
        """Test POST with process perform date"""
        obj = Process.objects.filter(study=self.study, assay=None).first()
        value = '2020-07-07'
        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': 'Perform date',
                'header_type': 'perform_date',
                'obj_cls': 'Process',
                'value': value,
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(obj.perform_date.strftime('%Y-%m-%d'), value)

    def test_post_perform_date_empty(self):
        """Test POST with empty process perform date"""
        obj = Process.objects.filter(study=self.study, assay=None).first()
        value = ''
        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': 'Perform date',
                'header_type': 'perform_date',
                'obj_cls': 'Process',
                'value': value,
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.assertIsNone(obj.perform_date)

    def test_post_perform_date_invalid(self):
        """Test POST with invalid perform date (should fail)"""
        obj = Process.objects.filter(study=self.study, assay=None).first()
        og_date = obj.perform_date
        value = '2020-11-31'
        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': 'Perform date',
                'header_type': 'perform_date',
                'obj_cls': 'Process',
                'value': value,
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 500)  # TODO: Should be 400?
        obj.refresh_from_db()
        self.assertEqual(obj.perform_date, og_date)

    def test_post_characteristics_str(self):
        """Test POST with material characteristics string value"""
        obj = GenericMaterial.objects.get(study=self.study, name='0816')
        header_name = 'organism'
        self.assertNotEqual(
            obj.characteristics[header_name], EDIT_NEW_VALUE_STR
        )

        # TODO: Add complete set of params once they have been refactored
        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': header_name,
                'header_type': 'characteristics',
                'obj_cls': 'GenericMaterial',
                'value': EDIT_NEW_VALUE_STR,
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(
            obj.characteristics[header_name],
            {'unit': None, 'value': EDIT_NEW_VALUE_STR},
        )

    def test_post_param_values_str(self):
        """Test POST with process parameter values string value"""
        obj = Process.objects.filter(study=self.study, assay=None).first()
        header_name = 'instrument'
        self.assertNotEqual(
            obj.parameter_values[header_name], EDIT_NEW_VALUE_STR
        )

        # TODO: Add complete set of params once they have been refactored
        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': header_name,
                'header_type': 'parameter_values',
                'obj_cls': 'Process',
                'value': EDIT_NEW_VALUE_STR,
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(
            obj.parameter_values[header_name],
            {'unit': None, 'value': EDIT_NEW_VALUE_STR},
        )

    def test_post_protocol(self):
        """Test POST with process protocol reference"""
        obj = Process.objects.filter(
            study=self.study, unique_name__icontains='sample collection'
        ).first()
        new_protocol = Protocol.objects.exclude(
            sodar_uuid=obj.protocol.sodar_uuid
        ).first()
        self.assertIsNotNone(new_protocol)
        self.assertNotEqual(obj.protocol, new_protocol)

        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': 'protocol',
                'header_type': 'protocol',
                'obj_cls': 'Process',
                'value': new_protocol.name,
                'uuid_ref': str(new_protocol.sodar_uuid),
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(obj.protocol, new_protocol)

    def test_post_process_name(self):
        """Test POST with process name"""
        obj = Process.objects.filter(
            study=self.study, unique_name__icontains='sample collection'
        ).first()
        name_type = th.DATA_TRANSFORMATION_NAME
        name = 'New Process'
        self.assertNotEqual(obj.name, name)
        self.assertNotEqual(obj.name_type, name_type)

        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': name_type,
                'header_type': 'process_name',
                'obj_cls': 'Process',
                'value': name,
                'uuid_ref': str(obj.sodar_uuid),
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(obj.name, name)
        self.assertEqual(obj.name_type, name_type)

    def test_post_ontology_term(self):
        """Test POST with single ontology term"""
        obj = GenericMaterial.objects.get(study=self.study, name='0817')
        name = 'organism'
        self.assertEqual(obj.characteristics[name], EMPTY_ONTOLOGY_VAL)

        value = [
            {
                'name': 'Homo sapiens',
                'ontology_name': 'NCBITAXON',
                'accession': 'http://purl.bioontology.org/ontology/'
                'NCBITAXON/9606',
            }
        ]
        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': name,
                'header_type': 'characteristics',
                'obj_cls': 'GenericMaterial',
                'colType': 'ONTOLOGY',
                'value': value,
                'og_value': None,
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(
            obj.characteristics[name], self._convert_ontology_value(value)
        )

    def test_post_ontology_term_replace(self):
        """Test POST to replace existing ontology term"""
        obj = GenericMaterial.objects.get(study=self.study, name='0815')
        name = 'organism'
        og_value = {
            'name': 'Mus musculus',
            'ontology_name': 'NCBITAXON',
            'accession': 'http://purl.bioontology.org/ontology/NCBITAXON/10090',
        }
        value = [
            {
                'name': 'Homo sapiens',
                'ontology_name': 'NCBITAXON',
                'accession': 'http://purl.bioontology.org/ontology/'
                'NCBITAXON/9606',
            }
        ]
        self.assertEqual(
            obj.characteristics[name], {'value': og_value, 'unit': None}
        )

        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': name,
                'header_type': 'characteristics',
                'obj_cls': 'GenericMaterial',
                'colType': 'ONTOLOGY',
                'value': value,
                'og_value': [og_value],
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(
            obj.characteristics[name], self._convert_ontology_value(value)
        )

    def test_post_ontology_term_list(self):
        """Test POST with list of ontology terms"""
        obj = GenericMaterial.objects.get(study=self.study, name='0817')
        name = 'organism'
        value = [
            {
                'name': 'Homo sapiens',
                'ontology_name': 'NCBITAXON',
                'accession': 'http://purl.bioontology.org/ontology/'
                'NCBITAXON/9606',
            },
            {
                'name': 'Mus musculus',
                'ontology_name': 'NCBITAXON',
                'accession': 'http://purl.bioontology.org/ontology/'
                'NCBITAXON/10090',
            },
        ]
        self.assertEqual(obj.characteristics[name], EMPTY_ONTOLOGY_VAL)

        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': name,
                'header_type': 'characteristics',
                'obj_cls': 'GenericMaterial',
                'colType': 'ONTOLOGY',
                'value': value,
                'og_value': None,
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(
            obj.characteristics[name], self._convert_ontology_value(value)
        )

    def test_post_ontology_term_empty(self):
        """Test POST with empty ontology term value"""
        obj = GenericMaterial.objects.get(study=self.study, name='0815')
        name = 'organism'
        og_value = {
            'name': 'Mus musculus',
            'ontology_name': 'NCBITAXON',
            'accession': 'http://purl.bioontology.org/ontology/NCBITAXON/10090',
        }
        self.assertNotEqual(obj.characteristics[name], EMPTY_ONTOLOGY_VAL)

        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': name,
                'header_type': 'characteristics',
                'obj_cls': 'GenericMaterial',
                'colType': 'ONTOLOGY',
                'value': [],
                'og_value': og_value,
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(obj.characteristics[name], EMPTY_ONTOLOGY_VAL)

    def test_post_ontology_term_ref(self):
        """Test POST for ontology source ref updating when editing term value"""
        # Set up ontology
        obo_doc = fastobo.load(OBO_PATH)
        ontology = OBOFormatOntologyIO().import_obo(
            obo_doc=obo_doc, name=OBO_NAME, file=OBO_PATH
        )
        obj = GenericMaterial.objects.get(study=self.study, name='0817')
        name = 'organism'
        value = [
            {
                'name': 'Mus musculus',
                'ontology_name': 'NCBITAXON',
                'accession': 'http://purl.bioontology.org/ontology/'
                'NCBITAXON/10090',
            },
            {
                'name': 'Example term 0000002',
                'ontology_name': ontology.name,
                'accession': DEFAULT_TERM_URL.format(
                    id_space=ontology.name, local_id='0000002'
                ),
            },
        ]
        self.assertEqual(obj.characteristics[name], EMPTY_ONTOLOGY_VAL)
        self.assertEqual(len(self.inv.ontology_source_refs), 4)

        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': name,
                'header_type': 'characteristics',
                'obj_cls': 'GenericMaterial',
                'colType': 'ONTOLOGY',
                'value': value,
                'og_value': None,
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )

        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.inv.refresh_from_db()
        self.assertEqual(
            obj.characteristics[name], self._convert_ontology_value(value)
        )
        self.assertEqual(len(self.inv.ontology_source_refs), 5)
        ref = next(
            r
            for r in self.inv.ontology_source_refs
            if r['name'] == ontology.name
        )
        expected = {
            'file': ontology.file,
            'name': ontology.name,
            'version': ontology.data_version,
            'description': ontology.title,
            'comments': [],
            'headers': [
                'Term Source Name',
                'Term Source File',
                'Term Source Version',
                'Term Source Description',
            ],
        }
        self.assertEqual(ref, expected)

    def test_post_study_cache(self):
        """Test POST with cached study tables"""
        # Create cache item
        study_tables = table_builder.build_study_tables(self.study)
        cache_name = STUDY_TABLE_CACHE_ITEM.format(study=self.study.sodar_uuid)
        self.cache_backend.set_cache_item(
            APP_NAME, cache_name, study_tables, 'json', self.project
        )
        self.assertIsNotNone(
            self.cache_backend.get_cache_item(*self.cache_args)
        )
        self.assertEqual(JSONCacheItem.objects.count(), 1)

        obj = GenericMaterial.objects.get(study=self.study, name='0816')
        new_name = '0816aaa'
        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': 'name',
                'header_type': 'name',
                'obj_cls': 'GenericMaterial',
                'value': new_name,
            }
        )

        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(obj.name, new_name)

        # We should have the cache item but without data
        cache_item = self.cache_backend.get_cache_item(*self.cache_args)
        self.assertEqual(cache_item.data, {})
        self.assertEqual(JSONCacheItem.objects.count(), 1)

    def test_post_other_project_material(self):
        """Test POST with material in other project"""
        self.setup_alt_project()
        obj = GenericMaterial.objects.get(study=self.study2, name='0816')
        new_name = '0816aaa'
        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': 'name',
                'header_type': 'name',
                'obj_cls': 'GenericMaterial',
                'value': new_name,
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            response.data['detail'],
            f'Object not found: {obj.sodar_uuid} ({obj.__class__.__name__})',
        )
        obj.refresh_from_db()
        self.assertEqual(obj.name, '0816')
        self.assertIsNotNone(
            GenericMaterial.objects.filter(
                study=self.study, name='0816'
            ).first()
        )

    def test_post_other_project_process(self):
        """Test POST with process in other project"""
        self.setup_alt_project()
        obj = Process.objects.filter(study=self.study2, assay=None).first()
        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': 'Performer',
                'header_type': 'performer',
                'obj_cls': 'Process',
                'value': 'Alice Example <alice@example.com>',
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            response.data['detail'],
            f'Object not found: {obj.sodar_uuid} ({obj.__class__.__name__})',
        )

    def test_post_other_project_protocol(self):
        """Test POST with protocol in other project"""
        self.setup_alt_project()
        obj = Process.objects.filter(
            study=self.study, unique_name__icontains='sample collection'
        ).first()
        new_protocol = Protocol.objects.filter(study=self.study2).first()
        self.assertIsNotNone(new_protocol)

        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': 'protocol',
                'header_type': 'protocol',
                'obj_cls': 'Process',
                'value': new_protocol.name,
                'uuid_ref': str(new_protocol.sodar_uuid),
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.data['detail'],
            f'Exception in cell update: Protocol not found: '
            f'{new_protocol.name} ({new_protocol.sodar_uuid})',
        )


class TestSheetCellEditAjaxViewSpecial(SamplesheetsViewTestBase):
    """Tests for SheetCellEditAjaxView with special columns"""

    def setUp(self):
        super().setUp()
        self.inv = self.import_isa_from_file(SHEET_PATH_SMALL2, self.project)
        self.study = self.inv.studies.first()
        self.post_data = {'updated_cells': []}
        self.url = reverse(
            'samplesheets:ajax_edit_cell',
            kwargs={'project': self.project.sodar_uuid},
        )

    def test_post_extract_label_string(self):
        """Test SheetCellEditAjaxView POST with extract label and string value"""
        label = 'New label'
        name_type = th.LABELED_EXTRACT_NAME
        obj = GenericMaterial.objects.get(
            study=self.study, name='0815-N1-Pro1-A-114'
        )
        self.assertEqual(obj.extract_label, 'iTRAQ reagent 114')

        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': name_type,
                'header_type': 'extract_label',
                'obj_cls': 'GenericMaterial',
                'value': label,
                'uuid_ref': str(obj.sodar_uuid),
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(obj.extract_label, label)

    def test_post_comment_single(self):
        """Test POST with comment and single value"""
        name = 'Replicate'
        obj = GenericMaterial.objects.get(
            study=self.study, name='0815-N1-Pro1-A-114'
        )
        self.assertEqual(obj.comments, {name: 'A'})
        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': name,
                'header_type': 'comments',
                'obj_cls': 'GenericMaterial',
                'value': 'B',
                'uuid_ref': str(obj.sodar_uuid),
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(obj.comments, {name: 'B'})

    def test_post_comment_list(self):
        """Test POST with comment and list value"""
        name = 'Replicate'
        obj = GenericMaterial.objects.get(
            study=self.study, name='0815-N1-Pro1-A-114'
        )
        self.assertEqual(obj.comments, {name: 'A'})
        self.post_data['updated_cells'].append(
            {
                'uuid': str(obj.sodar_uuid),
                'header_name': name,
                'header_type': 'comments',
                'obj_cls': 'GenericMaterial',
                'value': ['A', 'B'],
                'uuid_ref': str(obj.sodar_uuid),
            }
        )
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(obj.comments, {name: ['A', 'B']})


class TestSheetRowInsertAjaxView(
    AltProjectMixin,
    RowEditMixin,
    SheetConfigMixin,
    SamplesheetsViewTestBase,
):
    """Tests for SheetRowInsertAjaxView"""

    def _insert_study_row(self):
        """
        Helper to insert study row and set up UUIDs before handling assay
        inserting.
        """
        self.insert_row(path=STUDY_INSERT_PATH)
        sample = GenericMaterial.objects.get(
            study=self.study, name=EDIT_SAMPLE_NAME
        )
        sample.sodar_uuid = EDIT_SAMPLE_UUID
        sample.save()

    def setUp(self):
        super().setUp()
        self.inv = self.import_isa_from_file(SHEET_PATH, self.project)
        # Set up UUIDs and default config
        self.update_uuids(self.inv, CONFIG_DATA_DEFAULT)
        app_settings.set(
            APP_NAME,
            'sheet_config',
            self.build_sheet_config(self.inv),
            project=self.project,
        )
        self.study = self.inv.studies.first()
        self.assay = self.study.assays.first()
        # Set up helpers
        self.cache_backend = plugin_api.get_backend_api('sodar_cache')
        self.cache_name = STUDY_TABLE_CACHE_ITEM.format(
            study=self.study.sodar_uuid
        )
        self.cache_args = [APP_NAME, self.cache_name, self.project]

    def test_post_study_row(self):
        """Test SheetRowInsertAjaxView POST with study row"""
        self.assertIsNone(
            GenericMaterial.objects.filter(
                study=self.study, name='0818'
            ).first()
        )
        process_pks = [
            p.pk for p in Process.objects.filter(study=self.study, assay=None)
        ]
        protocol = Protocol.objects.get(
            study=self.study, name='sample collection'
        )
        mat_count = GenericMaterial.objects.filter(
            study=self.study, assay=None
        ).count()
        proc_count = Process.objects.filter(
            study=self.study, assay=None
        ).count()

        # Insert row
        response = self.insert_row(path=STUDY_INSERT_PATH)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            GenericMaterial.objects.filter(
                study=self.study, assay=None
            ).count(),
            mat_count + 2,
        )
        self.assertEqual(
            Process.objects.filter(study=self.study, assay=None).count(),
            proc_count + 1,
        )

        source = GenericMaterial.objects.get(
            study=self.study, name='0818', item_type='SOURCE'
        )
        self.assertEqual(source.characteristics['age']['value'], '170')
        self.assertEqual(source.characteristics['age']['unit']['name'], 'day')

        process = (
            Process.objects.filter(study=self.study, assay=None)
            .exclude(pk__in=process_pks)
            .first()
        )
        self.assertIsNotNone(process)
        self.assertEqual(process.protocol, protocol)
        self.assertEqual(
            process.parameter_values['instrument']['value'], 'scalpel'
        )
        self.assertEqual(process.performer, 'John Doe')
        self.assertEqual(
            process.perform_date.strftime('%Y-%m-%d'), '2020-09-03'
        )

        sample = GenericMaterial.objects.get(
            study=self.study, name=EDIT_SAMPLE_NAME, item_type='SAMPLE'
        )
        self.assertEqual(sample.characteristics['status']['value'], '0')
        self.assertEqual(sample.factor_values['treatment']['value'], 'yes')

    def test_post_assay_row(self):
        """Test POST with assay row"""
        # Insert study row
        response = self.insert_row(path=STUDY_INSERT_PATH)
        self.assertEqual(response.status_code, 200)
        # Update sample UUID
        sample = GenericMaterial.objects.get(
            study=self.study, name=EDIT_SAMPLE_NAME
        )
        sample.sodar_uuid = EDIT_SAMPLE_UUID
        sample.save()

        mat_count = GenericMaterial.objects.filter(assay=self.assay).count()
        proc_count = Process.objects.filter(assay=self.assay).count()
        arc_count = len(self.assay.arcs)
        response = self.insert_row(path=ASSAY_INSERT_PATH)

        self.assertEqual(response.status_code, 200)
        self.assay.refresh_from_db()

        self.assertEqual(
            GenericMaterial.objects.filter(assay=self.assay).count(),
            mat_count + 4,
        )
        self.assertEqual(
            Process.objects.filter(assay=self.assay).count(),
            proc_count + 3,
        )
        self.assertEqual(
            GenericMaterial.objects.filter(
                name=EDIT_SOURCE_NAME, item_type='SOURCE'
            ).count(),
            1,
        )
        self.assertEqual(
            GenericMaterial.objects.filter(
                name=EDIT_SAMPLE_NAME, item_type='SAMPLE'
            ).count(),
            1,
        )
        self.assertEqual(len(self.assay.arcs), arc_count + 7)

        node_names = []
        for u in response.data['node_uuids']:
            obj = GenericMaterial.objects.filter(sodar_uuid=u).first()
            if not obj:
                obj = Process.objects.filter(sodar_uuid=u).first()
            self.assertIsNotNone(obj)
            node_names.append(obj.unique_name)
        for i in range(len(node_names) - 1):
            self.assertIn([node_names[i], node_names[i + 1]], self.assay.arcs)

    def test_post_assay_row_split(self):
        """Test POST with assay row and splitting"""
        self._insert_study_row()
        self.insert_row(path=ASSAY_INSERT_PATH)

        self.update_assay_row_uuids(update_sample=False)
        mat_count = GenericMaterial.objects.filter(assay=self.assay).count()
        proc_count = Process.objects.filter(assay=self.assay).count()
        arc_count = len(self.assay.arcs)
        response = self.insert_row(path=ASSAY_INSERT_SPLIT_PATH)

        self.assertEqual(response.status_code, 200)
        self.assay.refresh_from_db()
        self.assertEqual(
            GenericMaterial.objects.filter(assay=self.assay).count(),
            mat_count + 1,
        )
        self.assertEqual(
            Process.objects.filter(assay=self.assay).count(), proc_count
        )
        self.assertEqual(len(self.assay.arcs), arc_count + 1)

    def test_post_assay_row_pool_material(self):
        """Test POST with assay row and pooling by data file material"""
        self._insert_study_row()
        self.insert_row(path=ASSAY_INSERT_PATH)

        self.update_assay_row_uuids(update_sample=False)
        mat_count = GenericMaterial.objects.filter(assay=self.assay).count()
        proc_count = Process.objects.filter(assay=self.assay).count()
        arc_count = len(self.assay.arcs)
        response = self.insert_row(path=ASSAY_INSERT_POOL_MATERIAL_PATH)

        self.assertEqual(response.status_code, 200)
        self.assay.refresh_from_db()
        self.assertEqual(
            GenericMaterial.objects.filter(assay=self.assay).count(),
            mat_count + 3,
        )
        self.assertEqual(
            Process.objects.filter(assay=self.assay).count(), proc_count + 3
        )
        self.assertEqual(len(self.assay.arcs), arc_count + 7)

    def test_post_assay_row_pool_process(self):
        """Test POST with assay row and pooling by named process"""
        self._insert_study_row()
        self.insert_row(path=ASSAY_INSERT_PATH)

        self.update_assay_row_uuids(update_sample=False)
        mat_count = GenericMaterial.objects.filter(assay=self.assay).count()
        proc_count = Process.objects.filter(assay=self.assay).count()
        arc_count = len(self.assay.arcs)
        response = self.insert_row(path=ASSAY_INSERT_POOL_PROCESS_PATH)

        self.assertEqual(response.status_code, 200)
        self.assay.refresh_from_db()
        self.assertEqual(
            GenericMaterial.objects.filter(assay=self.assay).count(),
            mat_count + 4,
        )
        self.assertEqual(
            Process.objects.filter(assay=self.assay).count(), proc_count + 1
        )
        self.assertEqual(len(self.assay.arcs), arc_count + 7)

    # TODO: Test ontology ref updating

    def test_post_study_cache(self):
        """Test POST with cached study tables"""
        study_tables = table_builder.build_study_tables(self.study)
        cache_name = STUDY_TABLE_CACHE_ITEM.format(study=self.study.sodar_uuid)
        self.cache_backend.set_cache_item(
            APP_NAME, cache_name, study_tables, 'json', self.project
        )
        self.assertIsNotNone(
            self.cache_backend.get_cache_item(*self.cache_args)
        )
        self.assertEqual(JSONCacheItem.objects.count(), 1)
        response = self.insert_row(path=STUDY_INSERT_PATH)
        self.assertEqual(response.status_code, 200)
        cache_item = self.cache_backend.get_cache_item(*self.cache_args)
        self.assertEqual(cache_item.data, {})
        self.assertEqual(JSONCacheItem.objects.count(), 1)

    def test_post_other_project_study(self):
        """Test POST with study in other project"""
        self.setup_alt_project()
        with open(STUDY_INSERT_PATH) as fp:
            row = json.load(fp)
        row['study'] = str(self.study2.sodar_uuid)
        response = self.insert_row(data=row)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.data['detail'],
            f'Study not found: {self.study2.sodar_uuid}',
        )

    def test_post_other_project_assay(self):
        """Test POST with assay in other project"""
        self.setup_alt_project()
        with open(ASSAY_INSERT_PATH) as fp:
            row = json.load(fp)
        row['assay'] = str(self.assay2.sodar_uuid)
        response = self.insert_row(data=row)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.data['detail'],
            f'Assay not found: {self.assay2.sodar_uuid}',
        )

    def test_post_other_project_material(self):
        """Test POST with material in other project"""
        self.setup_alt_project()
        with open(ASSAY_INSERT_POOL_MATERIAL_PATH) as fp:
            row = json.load(fp)
        obj = GenericMaterial.objects.filter(
            study=self.study2, item_type=ITEM_TYPE_SAMPLE
        ).first()
        row['nodes'][0]['cells'][0]['uuid'] = str(obj.sodar_uuid)

        response = self.insert_row(data=row)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.data['detail'],
            f'GenericMaterial not found (UUID={obj.sodar_uuid})',
        )

    def test_post_other_project_process(self):
        """Test POST with process in other project"""
        self.setup_alt_project()
        self._insert_study_row()
        with open(ASSAY_INSERT_PATH) as fp:
            row = json.load(fp)
        obj = Process.objects.filter(study=self.study2).first()
        row['nodes'][3]['cells'][0]['uuid'] = str(obj.sodar_uuid)

        response = self.insert_row(data=row)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.data['detail'],
            f'Process not found (UUID={obj.sodar_uuid})',
        )

    def test_post_other_project_protocol(self):
        """Test POST with protocol in other project"""
        self.setup_alt_project()
        with open(STUDY_INSERT_PATH) as fp:
            row = json.load(fp)
        obj = Protocol.objects.filter(study=self.study2).first()
        row['nodes'][1]['cells'][0]['uuid_ref'] = str(obj.sodar_uuid)

        response = self.insert_row(data=row)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.data['detail'],
            f'Protocol not found (UUID={obj.sodar_uuid})',
        )


class TestSheetRowDeleteAjaxView(
    AltProjectMixin,
    RowEditMixin,
    SheetConfigMixin,
    SamplesheetsViewTestBase,
):
    """Tests for SheetRowDeleteAjaxView"""

    def setUp(self):
        super().setUp()
        # Import investigation where extra rows have been inserted
        self.inv = self.import_isa_from_file(SHEET_PATH_INSERTED, self.project)
        # Set up UUIDs and default config
        self.update_uuids(self.inv, CONFIG_DATA_DEFAULT)
        app_settings.set(
            APP_NAME,
            'sheet_config',
            self.build_sheet_config(self.inv),
            project=self.project,
        )
        self.study = self.inv.studies.first()
        self.assay = self.study.assays.first()

        # Update UUIDs in study
        source = GenericMaterial.objects.get(
            study=self.study, name=EDIT_SOURCE_NAME
        )
        source.sodar_uuid = EDIT_SOURCE_UUID
        source.save()
        proc = (
            Process.objects.filter(
                study=self.study, assay=None, protocol__name='sample collection'
            )
            .order_by('-pk')
            .first()
        )
        proc.sodar_uuid = EDIT_STUDY_PROC_UUID
        proc.save()
        # Update UUIDs in assay
        self.update_assay_row_uuids()

        # Set up helpers
        self.cache_backend = plugin_api.get_backend_api('sodar_cache')
        self.cache_name = STUDY_TABLE_CACHE_ITEM.format(
            study=self.study.sodar_uuid
        )
        self.cache_args = [APP_NAME, self.cache_name, self.project]

    def test_post_assay_row(self):
        """Test SheetRowDeleteAjaxView POST with assay row"""
        response = self.delete_row(path=ASSAY_DELETE_PATH)
        self.assertEqual(response.status_code, 200)
        self.assay.refresh_from_db()
        self.assertIsNotNone(
            GenericMaterial.objects.filter(
                study=self.study, name=EDIT_SAMPLE_NAME
            ).first()
        )
        for u in self.row_uuids:
            self.assertIsNone(get_node_obj(study=self.study, sodar_uuid=u))
        target_nodes = [a[1] for a in self.assay.arcs]
        for n in self.row_names:
            self.assertNotIn(n, target_nodes)

    def test_post_study_row(self):
        """Test POST with study row"""
        # First delete the assay row
        response = self.delete_row(path=ASSAY_DELETE_PATH)
        self.assertEqual(response.status_code, 200)
        # Delete the study row
        response = self.delete_row(path=STUDY_DELETE_PATH)

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(
            GenericMaterial.objects.filter(
                study=self.study, name=EDIT_SAMPLE_NAME
            ).first()
        )
        self.assertIsNone(
            Process.objects.filter(
                study=self.study, sodar_uuid=EDIT_STUDY_PROC_UUID
            ).first()
        )
        self.assertIsNone(
            GenericMaterial.objects.filter(
                study=self.study, name=EDIT_SOURCE_NAME
            ).first()
        )

    def test_post_study_row_in_use(self):
        """Test POST with study row containing sample used in asssay (should fail)"""
        response = self.delete_row(path=STUDY_DELETE_PATH)
        self.assertEqual(response.status_code, 500)
        self.assertIsNotNone(
            GenericMaterial.objects.filter(
                study=self.study, name=EDIT_SAMPLE_NAME
            ).first()
        )
        self.assertIsNotNone(
            Process.objects.filter(
                study=self.study, sodar_uuid=EDIT_STUDY_PROC_UUID
            ).first()
        )
        self.assertIsNotNone(
            GenericMaterial.objects.filter(
                study=self.study, name=EDIT_SOURCE_NAME
            ).first()
        )

    # TODO: Test deletion with splitting/pooling

    def test_post_assay_row_study_cache(self):
        """Test POST with assay row and cached study tables"""
        study_tables = table_builder.build_study_tables(self.study)
        cache_name = STUDY_TABLE_CACHE_ITEM.format(study=self.study.sodar_uuid)
        self.cache_backend.set_cache_item(
            APP_NAME, cache_name, study_tables, 'json', self.project
        )
        self.assertIsNotNone(
            self.cache_backend.get_cache_item(*self.cache_args)
        )
        self.assertEqual(JSONCacheItem.objects.count(), 1)
        response = self.delete_row(path=ASSAY_DELETE_PATH)
        self.assertEqual(response.status_code, 200)
        cache_item = self.cache_backend.get_cache_item(*self.cache_args)
        self.assertEqual(cache_item.data, {})
        self.assertEqual(JSONCacheItem.objects.count(), 1)

    def test_post_other_project_study(self):
        """Test POST with study in other project"""
        self.setup_alt_project()
        with open(ASSAY_DELETE_PATH) as fp:
            row = json.load(fp)
        row['study'] = str(self.study2.sodar_uuid)
        response = self.delete_row(data=row)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.data['detail'],
            f'Study not found: {self.study2.sodar_uuid}',
        )

    def test_post_other_project_assay(self):
        """Test POST with assay in other project"""
        self.setup_alt_project()
        with open(ASSAY_DELETE_PATH) as fp:
            row = json.load(fp)
        row['assay'] = str(self.assay2.sodar_uuid)
        response = self.delete_row(data=row)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.data['detail'],
            f'Assay not found: {self.assay2.sodar_uuid}',
        )

    def test_post_other_project_material(self):
        """Test POST with material in other project"""
        self.setup_alt_project()
        with open(ASSAY_DELETE_PATH) as fp:
            row = json.load(fp)
        obj = GenericMaterial.objects.filter(study=self.study2).first()
        row['nodes'][0]['uuid'] = str(obj.sodar_uuid)
        response = self.delete_row(data=row)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.data['detail'],
            f'GenericMaterial not found (UUID={obj.sodar_uuid})',
        )

    def test_post_other_project_process(self):
        """Test POST with process in other project"""
        self.setup_alt_project()
        with open(ASSAY_DELETE_PATH) as fp:
            row = json.load(fp)
        obj = Process.objects.filter(study=self.study2).first()
        row['nodes'][1]['uuid'] = str(obj.sodar_uuid)
        response = self.delete_row(data=row)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.data['detail'],
            f'Process not found (UUID={obj.sodar_uuid})',
        )


class TestSheetVersionSaveAjaxView(SamplesheetsViewTestBase):
    """Tests for SheetVersionSaveAjaxView"""

    def setUp(self):
        super().setUp()
        self.inv = self.import_isa_from_file(SHEET_PATH, self.project)
        self.study = self.inv.studies.first()

    def test_post(self):
        """Test POST"""
        self.assertEqual(ISATab.objects.count(), 1)
        with self.login(self.user):
            response = self.client.post(
                reverse(
                    'samplesheets:ajax_version_save',
                    kwargs={'project': self.project.sodar_uuid},
                ),
                json.dumps({'save': True, 'description': VERSION_DESC}),
                **POST_KW,
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ISATab.objects.count(), 2)
        isa_ver = ISATab.objects.order_by('-pk').first()
        self.assertEqual(isa_ver.description, VERSION_DESC)
        # Assert export-only SODAR metadata is saved
        inv_data = isa_ver.data['investigation']['tsv']
        self.assertIn(f'Comment[{sc.ISA_META_PROJECT_UUID}]', inv_data)
        self.assertIn(f'Comment[{sc.ISA_META_STUDY_UUID}]', inv_data)
        self.assertIn(f'Comment[{sc.ISA_META_ASSAY_UUID}]', inv_data)


class TestSheetEditFinishAjaxView(SamplesheetsViewTestBase):
    """Tests for SheetEditFinishAjaxView"""

    def _assert_cache_obj_count(self, count: int):
        """Assert count of cache objects for the project"""
        self.assertEqual(
            self.cache_model.objects.filter(project=self.project).count(), count
        )

    def setUp(self):
        super().setUp()
        self.inv = self.import_isa_from_file(SHEET_PATH, self.project)
        self.study = self.inv.studies.first()
        self.url = reverse(
            'samplesheets:ajax_edit_finish',
            kwargs={'project': self.project.sodar_uuid},
        )
        self.post_data = {
            'data_updated': True,
            'update_cache': False,
            'version_saved': False,
        }
        self.cache_backend = plugin_api.get_backend_api('sodar_cache')
        self.cache_model = self.cache_backend.get_model()

    def test_post(self):
        """Test POST with updates=True"""
        self.assertEqual(ISATab.objects.count(), 1)
        with self.login(self.user):
            response = self.client.post(
                self.url,
                json.dumps(self.post_data),
                **POST_KW,
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ISATab.objects.count(), 2)
        # Assert export-only SODAR metadata is saved
        isa_ver = ISATab.objects.order_by('-pk').first()
        inv_data = isa_ver.data['investigation']['tsv']
        self.assertIn(f'Comment[{sc.ISA_META_PROJECT_UUID}]', inv_data)
        self.assertIn(f'Comment[{sc.ISA_META_STUDY_UUID}]', inv_data)
        self.assertIn(f'Comment[{sc.ISA_META_ASSAY_UUID}]', inv_data)

    def test_post_version_saved(self):
        """Test POST with version_saved=True"""
        self.post_data['version_saved'] = True
        self.assertEqual(ISATab.objects.count(), 1)
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ISATab.objects.count(), 1)  # No new version

    def test_post_data_updated_false(self):
        """Test POST with data_updated=False"""
        self.post_data['data_updated'] = False
        self.assertEqual(ISATab.objects.count(), 1)
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ISATab.objects.count(), 1)

    @override_settings(SHEETS_ENABLE_CACHE=True)
    def test_post_update_cache(self):
        """Test POST with update_cache=True"""
        self._assert_cache_obj_count(0)
        self.post_data['update_cache'] = True
        self.assertEqual(ISATab.objects.count(), 1)
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ISATab.objects.count(), 2)
        self._assert_cache_obj_count(1)  # Cache object should be created

    @override_settings(SHEETS_ENABLE_CACHE=True)
    def test_post_update_cache_false(self):
        """Test POST with update_cache=False"""
        self.assertEqual(self.post_data['update_cache'], False)
        self.assertEqual(ISATab.objects.count(), 1)
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ISATab.objects.count(), 2)
        self._assert_cache_obj_count(0)  # No cache object

    def test_post_update_cache_disabled(self):
        """Test POST with update_cache=True and server cache updates disabled"""
        self.post_data['update_cache'] = True
        self.assertEqual(ISATab.objects.count(), 1)
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ISATab.objects.count(), 2)
        self._assert_cache_obj_count(0)  # No cache object


class TestSheetEditConfigUpdateAjaxView(
    AltProjectMixin, SheetConfigMixin, SamplesheetsViewTestBase
):
    """Tests for SheetEditConfigUpdateAjaxView"""

    # TODO: Test with assay updates (needs a better test ISA-Tab)
    # TODO: Test with process name

    def setUp(self):
        super().setUp()
        # Set up category owner
        self.user_cat = self.make_user('user_cat')
        self.make_assignment(self.category, self.user_cat, self.role_owner)
        # Import investigation
        self.inv = self.import_isa_from_file(SHEET_PATH, self.project)

        # Set up UUIDs and default config
        self.update_uuids(self.inv, CONFIG_DATA_DEFAULT)
        app_settings.set(
            APP_NAME,
            'sheet_config',
            self.build_sheet_config(self.inv),
            project=self.project,
        )
        self.study = self.inv.studies.first()
        self.assay = self.study.assays.first()

        self.post_data = {
            'fields': [
                {
                    'action': 'update',
                    'study': CONFIG_STUDY_UUID,
                    'assay': None,
                    'node_idx': 0,
                    'field_idx': 2,
                    'config': {
                        'name': 'age',
                        'type': 'characteristics',
                        'editable': True,
                        'format': 'integer',
                        'range': [None, None],
                        'regex': '',
                        'default': '',
                        'unit': ['day'],
                        'unit_default': 'day',
                    },
                }
            ]
        }
        self.cache_backend = plugin_api.get_backend_api('sodar_cache')
        self.cache_name = STUDY_TABLE_CACHE_ITEM.format(
            study=self.study.sodar_uuid
        )
        self.cache_args = [APP_NAME, self.cache_name, self.project]

        self.url = reverse(
            'samplesheets:ajax_config_update',
            kwargs={'project': self.project.sodar_uuid},
        )

    def test_post_study_column(self):
        """Test SheetEditConfigUpdateAjaxView POST with study column"""
        sheet_config = app_settings.get(
            APP_NAME, 'sheet_config', project=self.project
        )
        self.assertEqual(sheet_config, CONFIG_DATA_DEFAULT)
        self.assertEqual(
            TimelineEvent.objects.filter(
                project=self.project,
                app=APP_NAME,
                event_name='field_update',
            ).count(),
            0,
        )

        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)

        sheet_config = app_settings.get(
            APP_NAME, 'sheet_config', project=self.project
        )
        expected = {
            'name': 'age',
            'type': 'characteristics',
            'editable': True,
            'format': 'integer',
            'regex': '',
            'default': '',
            'unit': ['day'],
            'unit_default': 'day',
        }
        self.assertEqual(
            sheet_config['studies'][CONFIG_STUDY_UUID]['nodes'][0]['fields'][2],
            expected,
        )
        self.assertEqual(
            TimelineEvent.objects.filter(
                project=self.project,
                app=APP_NAME,
                event_name='field_update',
            ).count(),
            1,
        )

    def test_post_inherited_owner(self):
        """Test POST as inherited owner"""
        with self.login(self.user_cat):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)

    def test_post_study_cache(self):
        """Test POST with study column and cached study tables"""
        study_tables = table_builder.build_study_tables(self.study)
        cache_name = STUDY_TABLE_CACHE_ITEM.format(study=self.study.sodar_uuid)
        self.cache_backend.set_cache_item(
            APP_NAME, cache_name, study_tables, 'json', self.project
        )
        self.assertIsNotNone(
            self.cache_backend.get_cache_item(*self.cache_args)
        )
        self.assertEqual(JSONCacheItem.objects.count(), 1)

        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 200)

        cache_item = self.cache_backend.get_cache_item(*self.cache_args)
        self.assertEqual(cache_item.data, {})
        self.assertEqual(JSONCacheItem.objects.count(), 1)

    def test_post_other_project_study(self):
        """Test POST with study in other project"""
        self.setup_alt_project()
        self.post_data['fields'][0]['study'] = str(self.study2.sodar_uuid)
        with self.login(self.user):
            response = self.client.post(
                self.url, json.dumps(self.post_data), **POST_KW
            )
        self.assertEqual(response.status_code, 500)


class TestStudyDisplayConfigUpdateAjaxView(
    SheetConfigMixin, SamplesheetsViewTestBase
):
    """Tests for StudyDisplayConfigUpdateAjaxView"""

    def setUp(self):
        super().setUp()
        self.inv = self.import_isa_from_file(SHEET_PATH, self.project)
        self.study = self.inv.studies.first()
        self.s_uuid = str(self.inv.studies.first().sodar_uuid)
        self.a_uuid = str(self.inv.studies.first().assays.first().sodar_uuid)

        # Build sheet config and default display config
        inv_tables = table_builder.build_inv_tables(self.inv)
        self.sheet_config = self.build_sheet_config(self.inv)
        self.display_config = conf_api.build_display_config(
            inv_tables, self.sheet_config
        )
        app_settings.set(
            APP_NAME,
            'display_config_default',
            project=self.project,
            value=self.display_config,
        )
        app_settings.set(
            APP_NAME,
            'display_config',
            project=self.project,
            user=self.user,
            value=self.display_config,
        )
        self.study_config = self.display_config['studies'][self.s_uuid]
        self.url = reverse(
            'samplesheets:ajax_display_update',
            kwargs={'study': self.study.sodar_uuid},
        )

    def test_post(self):
        """Test StudyDisplayConfigUpdateAjaxView POST"""
        self.assertEqual(
            self.study_config['nodes'][0]['fields'][2]['visible'], True
        )
        self.study_config['nodes'][0]['fields'][2]['visible'] = False

        with self.login(self.user):
            response = self.client.post(
                self.url,
                json.dumps(
                    {'study_config': self.study_config, 'set_default': False}
                ),
                **POST_KW,
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['detail'], 'ok')
        updated_config = app_settings.get(
            APP_NAME, 'display_config', project=self.project, user=self.user
        )
        self.assertEqual(
            updated_config['studies'][self.s_uuid]['nodes'][0]['fields'][2][
                'visible'
            ],
            False,
        )

    def test_post_default(self):
        """Test POST with default configuration"""
        self.assertEqual(
            self.study_config['nodes'][0]['fields'][2]['visible'], True
        )
        self.study_config['nodes'][0]['fields'][2]['visible'] = False

        with self.login(self.user):
            response = self.client.post(
                self.url,
                json.dumps(
                    {'study_config': self.study_config, 'set_default': True}
                ),
                **POST_KW,
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['detail'], 'ok')
        updated_config = app_settings.get(
            APP_NAME, 'display_config', project=self.project, user=self.user
        )
        default_config = app_settings.get(
            APP_NAME, 'display_config_default', project=self.project
        )
        self.assertEqual(
            updated_config['studies'][self.s_uuid]['nodes'][0]['fields'][2][
                'visible'
            ],
            False,
        )
        self.assertEqual(updated_config, default_config)

    def test_post_no_change(self):
        """Test POST with no updates"""
        with self.login(self.user):
            response = self.client.post(
                self.url,
                json.dumps(
                    {'study_config': self.study_config, 'set_default': False}
                ),
                **POST_KW,
            )
        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(response.data['detail'], 'ok')
        updated_config = app_settings.get(
            APP_NAME, 'display_config', project=self.project, user=self.user
        )
        self.assertEqual(updated_config, self.display_config)


class TestPluginSearchResultsAjaxView(SamplesheetsViewTestBase):
    """Tests for PluginSearchResultsAjaxView view with sample sheet input"""

    def _get_rows(self, response) -> list[list[dict]]:
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIsNone(data['error'])
        self.assertEqual(data['results'][0]['category'], 'materials')
        return data['results'][0]['rows']

    def setUp(self):
        super().setUp()
        # Import investigation
        self.inv = self.import_isa_from_file(SHEET_PATH, self.project)
        self.study = self.inv.studies.first()
        self.source = self.study.materials.filter(item_type='SOURCE').first()
        self.sample = (
            self.study.materials.filter(item_type='SAMPLE')
            .exclude(name='')
            .first()
        )
        self.url = reverse('projectroles:ajax_search')

    def test_search_source(self):
        """Test simple search with source"""
        with self.login(self.user):
            response = self.client.post(
                self.url,
                {
                    'plugin': APP_NAME,
                    'terms': f'["{self.source.name}"]',
                    'keywords': '{}',
                },
            )
        rows = self._get_rows(response)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0]['value'], self.source.name)

    def test_search_source_type_source(self):
        """Test simple search with source and source type"""
        with self.login(self.user):
            response = self.client.post(
                self.url,
                {
                    'plugin': APP_NAME,
                    'terms': f'["{self.source.name}"]',
                    'keywords': '{"type": "source"}',
                },
            )
        rows = self._get_rows(response)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0]['value'], self.source.name)

    def test_search_source_type_sample(self):
        """Test simple search with source and sample type (should fail)"""
        with self.login(self.user):
            response = self.client.post(
                self.url,
                {
                    'plugin': APP_NAME,
                    'terms': f'["{self.source.name}"]',
                    'keywords': '{"type": "sample"}',
                },
            )
        rows = self._get_rows(response)
        self.assertEqual(len(rows), 0)

    def test_search_sample(self):
        """Test simple search with sample"""
        with self.login(self.user):
            response = self.client.post(
                self.url,
                {
                    'plugin': APP_NAME,
                    'terms': f'["{self.sample.name}"]',
                    'keywords': '{}',
                },
            )
        rows = self._get_rows(response)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0]['value'], self.sample.name)

    def test_search_sample_type_sample(self):
        """Test simple search with sample and sample type"""
        with self.login(self.user):
            response = self.client.post(
                self.url,
                {
                    'plugin': APP_NAME,
                    'terms': f'["{self.sample.name}"]',
                    'keywords': '{"type": "sample"}',
                },
            )
        rows = self._get_rows(response)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0]['value'], self.sample.name)

    def test_search_sample_type_source(self):
        """Test simple search with sample and source type (should fail)"""
        with self.login(self.user):
            response = self.client.post(
                self.url,
                {
                    'plugin': APP_NAME,
                    'terms': f'["{self.sample.name}"]',
                    'keywords': '{"type": "source"}',
                },
            )
        rows = self._get_rows(response)
        self.assertEqual(len(rows), 0)

    def test_search_multi(self):
        """Test simple search with multiple terms"""
        with self.login(self.user):
            response = self.client.post(
                self.url,
                {
                    'plugin': APP_NAME,
                    'terms': f'["{self.source.name}", "{self.sample.name}"]',
                    'keywords': '{}',
                },
            )
        rows = self._get_rows(response)
        self.assertEqual(len(rows), 2)


class TestSheetVersionCompareAjaxView(
    SheetImportMixin, SamplesheetsViewTestBase
):
    """Tests for SheetVersionCompareAjaxView"""

    def setUp(self):
        super().setUp()
        self.import_isa_from_file(SHEET_PATH_SMALL2, self.project)
        with open(SHEET_PATH_SMALL2_ALT, 'rb') as file, self.login(self.user):
            values = {'file_upload': file}
            self.client.post(
                reverse(
                    'samplesheets:import',
                    kwargs={'project': self.project.sodar_uuid},
                ),
                values,
            )
        self.isa1 = ISATab.objects.first()
        self.isa2 = ISATab.objects.last()
        self.isa2.data['studies']['s_small2.txt'] = self.isa2.data[
            'studies'
        ].pop('s_small2_alt.txt')
        self.isa2.data['assays']['a_small2.txt'] = self.isa2.data['assays'].pop(
            'a_small2_alt.txt'
        )
        self.isa2.save()
        self.url = reverse(
            'samplesheets:ajax_version_compare',
            kwargs={'project': self.project.sodar_uuid},
        )

    def test_get(self):
        """Test SheetVersionCompareAjaxView GET returning diff data"""
        expected = {
            'studies': {
                's_small2.txt': [
                    [
                        line.split('\t')
                        for line in self.isa1.data['studies']['s_small2.txt'][
                            'tsv'
                        ].split('\n')
                    ],
                    [
                        line.split('\t')
                        for line in self.isa2.data['studies']['s_small2.txt'][
                            'tsv'
                        ].split('\n')
                    ],
                ]
            },
            'assays': {
                'a_small2.txt': [
                    [
                        line.split('\t')
                        for line in self.isa1.data['assays']['a_small2.txt'][
                            'tsv'
                        ].split('\n')
                    ],
                    [
                        line.split('\t')
                        for line in self.isa2.data['assays']['a_small2.txt'][
                            'tsv'
                        ].split('\n')
                    ],
                ]
            },
        }

        with self.login(self.user):
            response = self.client.get(
                '{}?source={}&target={}'.format(
                    self.url,
                    str(self.isa1.sodar_uuid),
                    str(self.isa2.sodar_uuid),
                )
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), expected)

    def test_get_no_sheets(self):
        """Test GET with no sheets"""
        expected = {'detail': 'Sample sheet version(s) not found.'}
        with self.login(self.user):
            response = self.client.get(
                '{}?source={}&target={}'.format(
                    self.url,
                    str(self.isa1.sodar_uuid),
                    'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
                )
            )
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), expected)

    def test_get_studies_file(self):
        """Test GET returning diff data for studies file"""
        expected = [
            [
                line.split('\t')
                for line in self.isa1.data['studies']['s_small2.txt'][
                    'tsv'
                ].split('\n')
            ],
            [
                line.split('\t')
                for line in self.isa2.data['studies']['s_small2.txt'][
                    'tsv'
                ].split('\n')
            ],
        ]

        with self.login(self.user):
            response = self.client.get(
                '{}?source={}&target={}&filename={}&category={}'.format(
                    self.url,
                    str(self.isa1.sodar_uuid),
                    str(self.isa2.sodar_uuid),
                    's_small2.txt',
                    'studies',
                )
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), expected)

    def test_get_assays_file(self):
        """Test GET returning diff data for assays file"""
        expected = [
            [
                line.split('\t')
                for line in self.isa1.data['assays']['a_small2.txt'][
                    'tsv'
                ].split('\n')
            ],
            [
                line.split('\t')
                for line in self.isa2.data['assays']['a_small2.txt'][
                    'tsv'
                ].split('\n')
            ],
        ]

        with self.login(self.user):
            response = self.client.get(
                '{}?source={}&target={}&filename={}&category={}'.format(
                    self.url,
                    str(self.isa1.sodar_uuid),
                    str(self.isa2.sodar_uuid),
                    'a_small2.txt',
                    'assays',
                )
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), expected)
