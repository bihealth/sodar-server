"""Tests for the API in the irodsbackend app"""

from irods.path import iRODSPath

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.test import override_settings
from django.utils.text import slugify

from test_plus.test import TestCase

# Projectroles dependency
from projectroles.app_settings import AppSettingAPI
from projectroles.models import SODAR_CONSTANTS
from projectroles.tests.test_models import (
    ProjectMixin,
    RoleMixin,
    RoleAssignmentMixin,
)

# Landingzones dependency
from landingzones.tests.test_models import LandingZoneMixin

# Samplesheets dependency
from samplesheets.tests.test_io import SampleSheetIOMixin, SHEET_DIR

# Shareddata dependency
from shareddata.constants import DATA_CAT_MISC
from shareddata.tests.test_models import SharedDataSetMixin


from irodsbackend.api import (
    IrodsAPI,
    USER_GROUP_TEMPLATE,
    OWNER_GROUP_TEMPLATE,
    IRODS_SHA256_PREFIX,
    ERROR_PATH_PARENT,
    ERROR_PATH_UNSET,
)


app_settings = AppSettingAPI()


# SODAR constants
PROJECT_ROLE_OWNER = SODAR_CONSTANTS['PROJECT_ROLE_OWNER']
PROJECT_ROLE_DELEGATE = SODAR_CONSTANTS['PROJECT_ROLE_DELEGATE']
PROJECT_ROLE_CONTRIBUTOR = SODAR_CONSTANTS['PROJECT_ROLE_CONTRIBUTOR']
PROJECT_ROLE_GUEST = SODAR_CONSTANTS['PROJECT_ROLE_GUEST']
PROJECT_TYPE_CATEGORY = SODAR_CONSTANTS['PROJECT_TYPE_CATEGORY']
PROJECT_TYPE_PROJECT = SODAR_CONSTANTS['PROJECT_TYPE_PROJECT']

# Local constants
SHEET_PATH = SHEET_DIR + 'i_small.zip'
ZONE_TITLE = '20180503_172456_test_zone'
ZONE_DESC = 'description'
IRODS_ZONE = settings.IRODS_ZONE
IRODS_ROOT_PATH = 'sodar/root'
IRODS_ROOT_PATH_INVALID = 'sodar/../root'
SAMPLE_COLL = settings.IRODS_SAMPLE_COLL
LANDING_ZONE_COLL = settings.IRODS_LANDING_ZONE_COLL
IRODS_ENV = {
    'irods_encryption_key_size': 32,
    'irods_encryption_num_hash_rounds': 16,
    'irods_encryption_salt_size': 8,
}
CHECKSUM_SHA256_HEX = (
    '49abd65bbf7f7e40c7055093ed2e3fd75f2f602f2c5fcf955c213e3135eb03f7'
)
CHECKSUM_SHA256_BASE64 = 'SavWW79/fkDHBVCT7S4/118vYC8sX8+VXCE+MTXrA/c='
IRODS_TICKET_STR = 'ooChaa1t'


class TestIrodsAPI(
    SampleSheetIOMixin,
    LandingZoneMixin,
    SharedDataSetMixin,
    ProjectMixin,
    RoleMixin,
    RoleAssignmentMixin,
    TestCase,
):
    """Tests for IrodsAPI"""

    def setUp(self):
        # Init user
        self.user = self.make_user('user')
        self.user.save()
        self.user_anon = AnonymousUser()
        # Init roles
        self.init_roles()
        # Init project with owner
        self.project = self.make_project(
            'TestProject', PROJECT_TYPE_PROJECT, None
        )
        self.owner_as = self.make_assignment(
            self.project, self.user, self.role_owner
        )
        # Import investigation
        self.investigation = self.import_isa_from_file(SHEET_PATH, self.project)
        self.study = self.investigation.studies.first()
        self.assay = self.study.assays.first()
        # Create LandingZone
        self.landing_zone = self.make_landing_zone(
            title=ZONE_TITLE,
            project=self.project,
            user=self.user,
            assay=self.assay,
            description=ZONE_DESC,
            configuration=None,
            config_data={},
        )
        self.irods_backend = IrodsAPI()

    def test_format_env(self):
        """Test format_env() to ensure correct formatting"""
        env = {
            'irods_client_server_negotiation': 'off',
            'irods_client_server_policy': 'CS_NEG_REFUSE',
            'irods_default_hash_scheme': 'MD5',
            'irods_encryption_algorithm': 'AES-256-CBC',
            'irods_encryption_key_size': '32',
            'irods_encryption_num_hash_rounds': '16',
            'irods_encryption_salt_size': '8',
            'irods_authentication_scheme': 'native',
            'irods_host': 'irods.example.com',
            'irods_port': '1247',
            'irods_user_name': 'user',
            'irods_zone_name': 'sodarZone',
        }
        env = self.irods_backend.format_env(env)
        self.assertEqual(env['irods_encryption_key_size'], 32)
        self.assertEqual(env['irods_encryption_num_hash_rounds'], 16)
        self.assertEqual(env['irods_encryption_salt_size'], 8)
        self.assertEqual(env['irods_port'], 1247)

    def test_sanitize_path(self):
        """Test sanitize_path()"""
        self.assertEqual(
            self.irods_backend.sanitize_path('/sodarZone/projects'),
            '/sodarZone/projects',
        )
        self.assertEqual(
            self.irods_backend.sanitize_path('sodarZone/projects/'),
            '/sodarZone/projects',
        )
        self.assertEqual(
            self.irods_backend.sanitize_path(
                iRODSPath('sodarZone', 'projects')
            ),
            '/sodarZone/projects',
        )
        with self.assertRaises(ValueError) as ex:
            self.irods_backend.sanitize_path('')
            self.assertEqual(ex, ERROR_PATH_UNSET)
        with self.assertRaises(ValueError) as ex:
            self.irods_backend.sanitize_path('/sodarZone/projects/..')
            self.assertEqual(ex, ERROR_PATH_PARENT)
        with self.assertRaises(ValueError) as ex:
            self.irods_backend.sanitize_path('../home')
            self.assertEqual(ex, ERROR_PATH_PARENT)

    def test_get_sub_path_study(self):
        """Test get_sub_path() with study"""
        res = self.irods_backend.get_sub_path(self.study)
        self.assertEqual(res, f'study_{self.study.sodar_uuid}')

    def test_get_sub_path_assay(self):
        """Test get_sub_path() with assay"""
        res = self.irods_backend.get_sub_path(self.assay)
        self.assertEqual(
            res, f'study_{self.study.sodar_uuid}/assay_{self.assay.sodar_uuid}'
        )

    def test_get_sub_path_assay_no_parent(self):
        """Test get_sub_path() with assay and no parent"""
        res = self.irods_backend.get_sub_path(self.assay, include_parent=False)
        self.assertEqual(res, f'assay_{self.assay.sodar_uuid}')

    def test_get_sub_path_study_zone(self):
        """Test get_sub_path() with study and landing zone notation"""
        res = self.irods_backend.get_sub_path(self.study, landing_zone=True)
        self.assertEqual(res, slugify(self.study.get_name()).replace('-', '_'))

    def test_get_sub_path_assay_zone(self):
        """Test get_sub_path() with assay and landing zone notation"""
        res = self.irods_backend.get_sub_path(self.assay, landing_zone=True)
        expected = '{}/{}'.format(
            slugify(self.study.get_name()).replace('-', '_'),
            slugify(self.assay.get_display_name()).replace('-', '_'),
        )
        self.assertEqual(res, expected)

    def test_get_sub_path_assay_zone_no_parent(self):
        """Test get_sub_path() with assay, landing zone and no parent"""
        res = self.irods_backend.get_sub_path(
            self.assay, landing_zone=True, include_parent=False
        )
        self.assertEqual(
            res, slugify(self.assay.get_display_name()).replace('-', '_')
        )

    def test_get_path_project(self):
        """Test get_path() with Project object"""
        expected = '/{zone}/projects/{uuid_prefix}/{uuid}'.format(
            zone=IRODS_ZONE,
            uuid_prefix=str(self.project.sodar_uuid)[:2],
            uuid=self.project.sodar_uuid,
        )
        path = self.irods_backend.get_path(self.project)
        self.assertEqual(expected, path)

    @override_settings(IRODS_ROOT_PATH=IRODS_ROOT_PATH)
    def test_get_path_project_root(self):
        """Test get_path() with Project object and root path"""
        expected = '/{zone}/{root_path}/projects/{uuid_prefix}/{uuid}'.format(
            zone=IRODS_ZONE,
            root_path=IRODS_ROOT_PATH,
            uuid_prefix=str(self.project.sodar_uuid)[:2],
            uuid=self.project.sodar_uuid,
        )
        path = self.irods_backend.get_path(self.project)
        self.assertEqual(expected, path)

    def test_get_path_study(self):
        """Test get_path() with Study object"""
        expected = (
            '/{zone}/projects/{uuid_prefix}/{uuid}/{sample_coll}'
            '/{study}'.format(
                zone=IRODS_ZONE,
                uuid_prefix=str(self.project.sodar_uuid)[:2],
                uuid=self.project.sodar_uuid,
                sample_coll=SAMPLE_COLL,
                study=f'study_{self.study.sodar_uuid}',
            )
        )
        path = self.irods_backend.get_path(self.study)
        self.assertEqual(expected, path)

    def test_get_path_assay(self):
        """Test get_path() with Assay object"""
        expected = (
            '/{zone}/projects/{uuid_prefix}/{uuid}/{sample_coll}'
            '/{study}/{assay}'.format(
                zone=IRODS_ZONE,
                uuid_prefix=str(self.project.sodar_uuid)[:2],
                uuid=self.project.sodar_uuid,
                sample_coll=SAMPLE_COLL,
                study=f'study_{self.study.sodar_uuid}',
                assay=f'assay_{self.assay.sodar_uuid}',
            )
        )
        path = self.irods_backend.get_path(self.assay)
        self.assertEqual(expected, path)

    def test_get_path_zone(self):
        """Test get_path() with LandingZone object"""
        self.assertEqual(self.landing_zone.irods_path, '')
        expected = (
            '/{zone}/projects/{uuid_prefix}/{uuid}/{zone_dir}'
            '/{user}/{study_assay}/{zone_title}'.format(
                zone=IRODS_ZONE,
                uuid_prefix=str(self.project.sodar_uuid)[:2],
                uuid=str(self.project.sodar_uuid),
                zone_dir=LANDING_ZONE_COLL,
                user=self.user.username,
                study_assay=self.irods_backend.get_sub_path(
                    self.landing_zone.assay, landing_zone=True
                ),
                zone_title=ZONE_TITLE,
            )
        )
        path = self.irods_backend.get_path(self.landing_zone)
        self.assertEqual(expected, path)

    def test_get_path_zone_existing(self):
        """Test get_path() with LandingZone object and existing path"""
        path = '/sodarZone/preset/zone/path'
        self.landing_zone.irods_path = path
        self.assertEqual(self.irods_backend.get_path(self.landing_zone), path)

    def test_get_path_shared_data_set(self):
        """Test get_path() with SharedDataSet object"""
        data_set = self.make_data_set('Title', DATA_CAT_MISC, self.user)
        expected = '/{zone}/{shared_coll}/{uuid_prefix}/{uuid}'.format(
            zone=IRODS_ZONE,
            shared_coll=settings.IRODS_SHARED_DATA_COLL,
            uuid_prefix=str(data_set.sodar_uuid)[:2],
            uuid=str(data_set.sodar_uuid),
        )
        self.assertEqual(self.irods_backend.get_path(data_set), expected)

    def test_get_sample_path(self):
        """Test get_sample_path() with Project object"""
        expected = '/{zone}/projects/{uuid_prefix}/{uuid}/{sample_coll}'.format(
            zone=IRODS_ZONE,
            uuid_prefix=str(self.project.sodar_uuid)[:2],
            uuid=self.project.sodar_uuid,
            sample_coll=SAMPLE_COLL,
        )
        path = self.irods_backend.get_sample_path(self.project)
        self.assertEqual(expected, path)

    def test_get_sample_path_no_project(self):
        """Test get_sample_path() with wrong object type (should fail)"""
        with self.assertRaises(ValueError):
            self.irods_backend.get_sample_path(self.study)

    def test_get_root_path(self):
        """Test get_root_path() with default settings"""
        expected = '/' + IRODS_ZONE
        self.assertEqual(self.irods_backend.get_root_path(), expected)

    @override_settings(IRODS_ROOT_PATH=IRODS_ROOT_PATH)
    def test_get_root_path_with_path(self):
        """Test get_root_path() with root path setting"""
        expected = f'/{IRODS_ZONE}/{IRODS_ROOT_PATH}'
        self.assertEqual(self.irods_backend.get_root_path(), expected)

    @override_settings(IRODS_ROOT_PATH=IRODS_ROOT_PATH + '/')
    def test_get_root_path_trailing_slash(self):
        """Test get_root_path() with root path setting and trailing slash"""
        expected = f'/{IRODS_ZONE}/{IRODS_ROOT_PATH}'
        self.assertEqual(self.irods_backend.get_root_path(), expected)

    @override_settings(IRODS_ROOT_PATH=IRODS_ROOT_PATH_INVALID)
    def test_get_root_path_invalid(self):
        """Test get_root_path() with invalid root path"""
        with self.assertRaises(ValueError):
            self.irods_backend.get_root_path()

    @override_settings(IRODS_ROOT_PATH=IRODS_ROOT_PATH_INVALID)
    def test_get_root_path_with_zone(self):
        """Test get_root_path() with value containing the zone"""
        with self.assertRaises(ValueError):
            self.irods_backend.get_root_path()

    def test_get_projects_path(self):
        """Test get_projects_path() with default settings"""
        expected = f'/{IRODS_ZONE}/projects'
        self.assertEqual(self.irods_backend.get_projects_path(), expected)

    def test_get_shared_data_path(self):
        """Test get_shared_data_path()"""
        expected = f'/{IRODS_ZONE}/{settings.IRODS_SHARED_DATA_COLL}'
        self.assertEqual(self.irods_backend.get_shared_data_path(), expected)

    @override_settings(IRODS_ROOT_PATH=IRODS_ROOT_PATH)
    def test_get_projects_path_with_root_path(self):
        """Test get_projects_path() with root path setting"""
        expected = f'/{IRODS_ZONE}/{IRODS_ROOT_PATH}/projects'
        self.assertEqual(self.irods_backend.get_projects_path(), expected)

    def test_get_trash_pathg(self):
        """Test get_trash_path()"""
        self.assertEqual(
            self.irods_backend.get_trash_path(), f'/{IRODS_ZONE}/trash'
        )

    def test_get_uuid_from_path_assay(self):
        """Test get_uuid_from_path() with assay path"""
        path = self.irods_backend.get_path(self.assay)
        uuid = self.irods_backend.get_uuid_from_path(path, 'assay')
        self.assertEqual(uuid, str(self.assay.sodar_uuid))

    def test_get_uuid_from_path_project(self):
        """Test get_uuid_from_path() for project UUID with assay path"""
        path = self.irods_backend.get_path(self.assay)
        uuid = self.irods_backend.get_uuid_from_path(path, 'project')
        self.assertEqual(uuid, str(self.project.sodar_uuid))

    def test_get_uuid_from_path_wrong_type(self):
        """Test get_uuid_from_path() with invalid type (should fail)"""
        path = self.irods_backend.get_path(self.study)
        with self.assertRaises(ValueError):
            self.irods_backend.get_uuid_from_path(path, 'investigation')

    def test_get_uuid_from_path_wrong_path(self):
        """Test get_uuid_from_path() on path without uuid (should fail)"""
        path = self.irods_backend.get_path(self.project)
        uuid = self.irods_backend.get_uuid_from_path(path, 'study')
        self.assertIsNone(uuid)

    @override_settings(IRODS_ROOT_PATH=IRODS_ROOT_PATH)
    def test_get_uuid_from_path_root_path(self):
        """Test get_uuid_from_path() including root path"""
        path = self.irods_backend.get_path(self.assay)
        uuid = self.irods_backend.get_uuid_from_path(path, 'assay')
        self.assertEqual(uuid, str(self.assay.sodar_uuid))

    def test_get_group_name(self):
        """Test get_group_name() with Project object"""
        self.assertEqual(
            self.irods_backend.get_group_name(self.project),
            USER_GROUP_TEMPLATE.format(uuid=self.project.sodar_uuid),
        )

    def test_get_group_name_uuid(self):
        """Test get_group_name() with UUID object"""
        self.assertEqual(
            self.irods_backend.get_group_name(self.project.sodar_uuid),
            USER_GROUP_TEMPLATE.format(uuid=self.project.sodar_uuid),
        )

    def test_get_group_name_uuid_str(self):
        """Test get_group_name() with UUID string"""
        self.assertEqual(
            self.irods_backend.get_group_name(str(self.project.sodar_uuid)),
            USER_GROUP_TEMPLATE.format(uuid=self.project.sodar_uuid),
        )

    def test_get_group_name_owner(self):
        """Test get_group_name() with owner and delegate group"""
        self.assertEqual(
            self.irods_backend.get_group_name(self.project, owner=True),
            OWNER_GROUP_TEMPLATE.format(uuid=self.project.sodar_uuid),
        )

    def test_get_webdav_url_project_user(self):
        """Test get_webdav_url() with a project user"""
        expected = settings.IRODS_WEBDAV_URL
        self.assertEqual(
            self.irods_backend.get_webdav_url(self.project, self.user),
            expected,
        )

    @override_settings(PROJECTROLES_ALLOW_ANONYMOUS=True)
    def test_get_webdav_url_anon(self):
        """Test get_webdav_url() with anonymous user for a public project"""
        # Mock public project update
        self.project.set_public_access(self.role_guest)
        app_settings.set(
            'samplesheets',
            'public_access_ticket',
            IRODS_TICKET_STR,
            project=self.project,
        )
        expected = settings.IRODS_WEBDAV_URL_ANON_TMPL.format(
            user=settings.IRODS_WEBDAV_USER_ANON,
            ticket=IRODS_TICKET_STR,
            path='',
        )
        self.assertEqual(
            self.irods_backend.get_webdav_url(self.project, self.user_anon),
            expected,
        )

    def test_get_webdav_url_anon_not_allowed(self):
        """Test get_webdav_url() with anonymous user without anon access"""
        # Mock public project update
        self.project.set_public_access(self.role_guest)
        app_settings.set(
            'samplesheets',
            'public_access_ticket',
            IRODS_TICKET_STR,
            project=self.project,
        )
        self.assertIsNone(
            self.irods_backend.get_webdav_url(self.project, self.user_anon)
        )

    @override_settings(PROJECTROLES_ALLOW_ANONYMOUS=True)
    def test_get_webdav_url_anon_private_project(self):
        """Test get_webdav_url() with anonymous user and non-public project"""
        self.assertIsNone(
            self.irods_backend.get_webdav_url(self.project, self.user_anon)
        )

    @override_settings(IRODS_WEBDAV_ENABLED=False)
    def test_get_webdav_url_disabled(self):
        """Test get_webdav_url() with disabled WebDAV"""
        self.assertIsNone(
            self.irods_backend.get_webdav_url(self.project, self.user)
        )

    @override_settings(MANGO_ENABLE=True)
    def test_get_mango_url_project_user(self):
        """Test get_mango_url() with a project user"""
        expected = settings.MANGO_URL
        self.assertEqual(self.irods_backend.get_mango_url(self.user), expected)

    @override_settings(MANGO_ENABLE=True, PROJECTROLES_ALLOW_ANONYMOUS=True)
    def test_get_mango_url_anon(self):
        """Test get_mango_url() with anonymous user for a public project"""
        # Mock public project update
        self.project.set_public_access(self.role_guest)
        app_settings.set(
            'samplesheets',
            'public_access_ticket',
            IRODS_TICKET_STR,
            project=self.project,
        )
        self.assertIsNone(self.irods_backend.get_mango_url(self.user_anon))

    @override_settings(MANGO_ENABLE=True, PROJECTROLES_ALLOW_ANONYMOUS=True)
    def test_get_mango_url_anon_private_project(self):
        """Test get_mango_url() with anonymous user and non-public project"""
        self.assertIsNone(self.irods_backend.get_mango_url(self.user_anon))

    def test_get_mango_url_disabled(self):
        """Test get_mango_url() with disabled ManGO"""
        self.assertIsNone(self.irods_backend.get_mango_url(self.user))

    def test_get_checksum_file_suffix(self):
        """Test get_checksum_file_suffix() with default MD5 setting"""
        self.assertEqual(self.irods_backend.get_checksum_file_suffix(), '.md5')

    @override_settings(IRODS_HASH_SCHEME='SHA256')
    def test_get_checksum_file_suffix_sha256(self):
        """Test get_checksum_file_suffix() with SHA256 setting"""
        self.assertEqual(
            self.irods_backend.get_checksum_file_suffix(), '.sha256'
        )

    def test_get_sha256_base64(self):
        """Test get_sha256_base64()"""
        self.assertEqual(
            self.irods_backend.get_sha256_base64(CHECKSUM_SHA256_HEX),
            IRODS_SHA256_PREFIX + CHECKSUM_SHA256_BASE64,
        )

    def test_get_sha256_base64_no_prefix(self):
        """Test get_sha256_base64() with prefix=False"""
        self.assertEqual(
            self.irods_backend.get_sha256_base64(
                CHECKSUM_SHA256_HEX, prefix=False
            ),
            CHECKSUM_SHA256_BASE64,
        )

    def test_get_sha256_hex(self):
        """Test get_sha256hex()"""
        self.assertEqual(
            self.irods_backend.get_sha256_hex(CHECKSUM_SHA256_BASE64),
            CHECKSUM_SHA256_HEX,
        )

    def test_get_sha256_hex_prefix(self):
        """Test get_sha256_hex() with prefix"""
        self.assertEqual(
            self.irods_backend.get_sha256_hex(
                IRODS_SHA256_PREFIX + CHECKSUM_SHA256_BASE64
            ),
            CHECKSUM_SHA256_HEX,
        )
