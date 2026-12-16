"""iRODS backend API for SODAR Django apps"""

import logging
import math
import random
import re
import string
import uuid

from base64 import b64decode, b64encode
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Generator, Optional, Union
from zoneinfo import ZoneInfo

from irods.api_number import api_number
from irods.collection import iRODSCollection
from irods.column import Criterion
from irods.exception import CollectionDoesNotExist, CAT_NO_ROWS_FOUND
from irods.message import TicketAdminRequest, iRODSMessage
from irods.models import Collection, DataObject, TicketQuery
from irods.path import iRODSPath
from irods.query import SpecificQuery
from irods.session import iRODSSession
from irods.ticket import Ticket

from django.conf import settings
from django.db.models import Model
from django.http import HttpRequest
from django.urls import reverse
from django.utils import timezone
from django.utils.http import urlencode
from django.utils.text import slugify

# Projectroles dependency
from projectroles.app_settings import AppSettingAPI
from projectroles.models import Project, SODARUser, SODAR_CONSTANTS


logger = logging.getLogger(__name__)


# SODAR constants
PROJECT_TYPE_PROJECT = SODAR_CONSTANTS['PROJECT_TYPE_PROJECT']

# Local constants
PROJECTS_COLL = 'projects'
ACCEPTED_PATH_TYPES = [
    'Assay',
    'LandingZone',
    'Project',
    'Investigation',
    'Study',
    'SharedDataSet',
]
NAME_LIKE_OVERHEAD = 23  # Magic number for query overhead for name filtering
NAME_LIKE_MAX_LEN = 2200  # Magic number for maximum length of name filters
ENV_INT_PARAMS = [
    'irods_encryption_key_size',
    'irods_encryption_num_hash_rounds',
    'irods_encryption_salt_size',
    'irods_port',
]
USER_GROUP_TEMPLATE = 'omics_project_{uuid}'
OWNER_GROUP_TEMPLATE = USER_GROUP_TEMPLATE + '_owner'
IRODS_SHA256_PREFIX = 'sha2:'
HASH_SCHEME_SHA256 = 'SHA256'
TRASH_COLL_NAME = 'trash'
PATH_PARENT_SUBSTRING = '/..'
ERROR_OBJ_NAME = 'No valid data object name patterns in name_like'
ERROR_PATH_PARENT = 'Use of parent not allowed in path'
ERROR_PATH_UNSET = 'Path is not set'
TICKET_MODE_READ = 'read'
TICKET_MODE_WRITE = 'write'
DATA_OBJ_RE = re.compile(r'^[\w\s._-]+$')


class IrodsAPI:
    """iRODS API to be used by Django apps"""

    class IrodsQueryException(Exception):
        """iRODS query exception"""

    def __init__(
        self, user_name: Optional[str] = None, user_pass: Optional[str] = None
    ):
        self.user_name = user_name if user_name else settings.IRODS_USER
        self.user_pass = user_pass if user_pass else settings.IRODS_PASS

    # Internal functions -------------------------------------------------------

    def _init_irods(self) -> iRODSSession:
        """
        Initialize an iRODS connection.

        :return: iRODSSession object
        """
        # Set up additional iRODS environment variables
        irods_env = dict(settings.IRODS_ENV_DEFAULT)
        if settings.IRODS_CERT_PATH:
            irods_env['irods_ssl_ca_certificate_file'] = (
                settings.IRODS_CERT_PATH
            )
        irods_env.update(dict(settings.IRODS_ENV_BACKEND))
        # HACK: Clean up environment to avoid python-irodsclient crash
        irods_env = self.format_env(irods_env)
        # logger.debug(f'iRODS environment: {irods_env}')
        try:
            irods = iRODSSession(
                host=settings.IRODS_HOST,
                port=settings.IRODS_PORT,
                user=self.user_name,
                password=self.user_pass,
                zone=settings.IRODS_ZONE,
                **irods_env,
            )
            # Ensure we have a connection
            irods.collections.exists(
                f'/{settings.IRODS_ZONE}/home/{self.user_name}'
            )
            return irods
        except Exception as ex:
            logger.error(
                f'Unable to connect to iRODS (host={settings.IRODS_HOST}, '
                f'port={settings.IRODS_PORT}): {type(ex).__name__} ({ex})'
            )
            raise ex

    @classmethod
    def _get_datetime(cls, naive_dt: datetime, api_format: bool = False) -> str:
        """
        Return a printable datetime in the system timezone from a naive
        datetime object.

        :param naive_dt: Naive datetime object
        :param api_format: Return in REST API format (bool, default=False)
        :return: String
        """
        dt = naive_dt.replace(tzinfo=ZoneInfo('GMT'))
        dt = dt.astimezone(timezone.get_default_timezone())
        if api_format:
            return dt.isoformat()
        return dt.strftime('%Y-%m-%d %H:%M')

    @classmethod
    def _get_query_alias(cls) -> str:
        """Return a random iCAT SQL query alias"""
        random_id = ''.join(
            random.SystemRandom().choice(
                string.ascii_lowercase + string.ascii_uppercase
            )
            for _ in range(16)
        )
        return f'sodar_query_{random_id}'

    @classmethod
    def _send_request(
        cls, irods: iRODSSession, api_id: str, *args
    ) -> iRODSMessage:
        """
        Temporary function for sending a raw API request using
        python-irodsclient.

        :param irods: iRODS connection object
        :param api_id: iRODS API ID
        :param *args: Arguments for the request body
        :return: iRODSMessage
        :raise: Exception if iRODS is not initialized
        """
        msg_body = TicketAdminRequest(*args)
        msg = iRODSMessage(
            'RODS_API_REQ', msg=msg_body, int_info=api_number[api_id]
        )
        with irods.pool.get_connection() as conn:
            conn.send(msg)
            response = conn.recv()
        return response

    @classmethod
    def _validate_project(cls, project: Project):
        """
        Validate the project parameter for retrieving a project iRODS path.

        :param project: Project object
        :raise: ValueError if "project" is not a valid Project object or if the
                object is of type CATEGORY
        """
        if project.__class__.__name__ != 'Project':
            raise ValueError('Argument "project" is not a Project object')
        if project.is_category():
            raise ValueError(f'Project type is not {PROJECT_TYPE_PROJECT}')

    def _get_query_obj_dict(
        self,
        row: dict,
        api_format: bool = False,
        checksum: bool = False,
    ):
        """
        Return data object from iRODS query as dictionary.
        The row is expected to include the following columns:
        DataObject.name
        DataObject.size
        DataObject.modify_time
        Collection.name
        :param row: iRODS query result row (dict)
        :param api_format: Format data for REST API (bool, default=False)
        :param checksum: Include checksum in info (bool, default=False)
        :return: Dict
        """
        path = iRODSPath(row[Collection.name], row[DataObject.name])
        ret = {
            'name': row[DataObject.name],
            'type': 'obj',
            'path': path,
            'size': row[DataObject.size],
            'modify_time': self._get_datetime(
                row[DataObject.modify_time], api_format
            ),
        }
        if checksum:
            chk = row[DataObject.checksum]
            # Convert SHA256 to hex
            if chk and settings.IRODS_HASH_SCHEME == HASH_SCHEME_SHA256:
                try:
                    chk = self.get_sha256_hex(chk)
                except Exception as ex:
                    logger.error(
                        f'Exception in converting SHA256 checksum "{chk}": {ex}'
                    )
                    chk = ''
            ret['checksum'] = chk
        return ret

    def _make_object_query(
        self,
        irods: iRODSSession,
        path: str,
        include_checksum: bool = False,
        name_like: Union[list[str], None] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        api_format: bool = False,
        checksum: bool = False,
        omit_paths: Optional[list[str]] = None,
    ) -> list[dict]:
        """
        Make iRODS query for data objects within a collection given specific
        parameters. Returns a flat list of dictionaries with data object
        details.
        :param irods: iRODSSession object
        :param path: Full path to iRODS collection (string)
        :param include_checksum: if True, include .md5/.sha256 files (bool,
                                 default=False)
        :param name_like: Filtering of file names (list of strings or None)
        :param limit: Limit retrieval to N rows (int or None)
        :param offset: Offset retrieval by N rows (int or None)
        :param api_format: Format data for REST API (bool, default=False)
        :param checksum: Include checksum in info (bool, default=False)
        :param omit_paths: Omit paths given in this list (list of strings, will
                           be modified)
        :return: List of dicts
        """
        ret = []
        chk_filter = (
            ''
            if include_checksum
            else "AND data_name NOT LIKE '%.md5' AND data_name NOT LIKE "
            "'%.sha256'"
        )
        sql = (
            'SELECT DISTINCT ON (data_id) data_name, data_size, '
            'r_data_main.modify_ts as modify_ts, coll_name{checksum}'
            'FROM r_data_main JOIN r_coll_main USING (coll_id) '
            "WHERE (coll_name = '{coll_path}' "
            "OR coll_name LIKE '{coll_path}/%') {chk_filter}".format(
                checksum=', data_checksum ' if checksum else ' ',
                coll_path=path,
                chk_filter=chk_filter,
            )
        )
        if name_like:
            sql += ' AND ('
            for i, n in enumerate(name_like):
                if i > 0:
                    sql += ' OR '
                # NOTE: name_like is validated in caller
                # NOTE: Using LOWER() performs better than ILIKE
                sql += f"LOWER(data_name) LIKE '%{n.lower()}%'"
            sql += ')'
        if limit:
            sql += f' LIMIT {limit}'
        if offset:
            sql += f' OFFSET {offset}'

        # logger.debug(f'Object query = "{sql}"')
        columns = [
            DataObject.name,
            DataObject.size,
            DataObject.modify_time,
            Collection.name,
        ]
        if checksum:
            columns.append(DataObject.checksum)
        query = self.get_query(irods, sql, columns)

        try:
            results = query.get_results()
            for row in results:
                d = self._get_query_obj_dict(row, api_format, checksum)
                ret.append(d)
                if omit_paths is not None and d['path'] not in omit_paths:
                    omit_paths.append(d['path'])
        except CAT_NO_ROWS_FOUND:
            pass
        except Exception as ex:
            logger.error(
                f'iRODS exception in _make_object_query(): '
                f'{ex.__class__.__name__}'
            )
        finally:
            query.remove()
        return ret

    # Helpers ------------------------------------------------------------------

    @classmethod
    def format_env(cls, env: dict) -> dict:
        """
        Format an iRODS environment dict to ensure values are in a format
        accepted by iRODS.

        :param env: iRODS environment (dict)
        :return: dict
        """
        for k in env.keys():
            if k in ENV_INT_PARAMS:
                env[k] = int(env[k])
        return env

    @classmethod
    def sanitize_path(cls, path: Union[str, iRODSPath]) -> str:
        """
        Validate and sanitize iRODS path.

        :param path: Full or partial iRODS path to collection or data object
                     (string or iRODSPath)
        :raise: ValueError if iRODS path is invalid or unacceptable
        :return: Sanitized iRODS path (string)
        """
        if not path:
            raise ValueError(ERROR_PATH_UNSET)
        if path[0] != '/':
            path = '/' + path
        if PATH_PARENT_SUBSTRING in path:
            raise ValueError(ERROR_PATH_PARENT)
        if path[-1] == '/':
            path = path[:-1]
        return path

    @classmethod
    def get_sub_path(
        cls, obj: Any, landing_zone: bool = False, include_parent: bool = True
    ) -> str:
        """
        Get the collection path for a study or assay under the sample data
        collection.

        :param obj: Study or Assay object
        :param landing_zone: Return landing zone notation if True (bool)
        :param include_parent: Include assay parent collection if True (bool)
        :return: String
        :raise: TypeError if obj type is not correct
        :raise: NotImplementedError if get_display_name() is not found in obj
        """
        ret = ''
        obj_class = obj.__class__.__name__
        if obj_class not in ['Assay', 'Study']:
            raise TypeError('Object of type "{}" not supported')
        if landing_zone and not hasattr(obj, 'get_display_name'):
            raise NotImplementedError(
                'Function get_display_name() not implemented'
            )

        def _get_path(obj):
            if not landing_zone:
                return f'{obj.__class__.__name__.lower()}_{obj.sodar_uuid}'
            return slugify(obj.get_display_name()).replace('-', '_')

        # If assay, add study first
        if obj_class == 'Assay' and include_parent:
            ret += _get_path(obj.study) + '/'
        ret += _get_path(obj)
        return ret

    @classmethod
    def get_root_path(cls) -> str:
        """
        Return the SODAR root path in iRODS.

        :return: String
        """
        irods_zone = settings.IRODS_ZONE
        root_path = ''
        if settings.IRODS_ROOT_PATH:
            root_path = cls.sanitize_path(settings.IRODS_ROOT_PATH)
            if root_path.startswith('/' + irods_zone):
                raise ValueError(
                    'iRODS zone must not be included in IRODS_ROOT_PATH'
                )
        return iRODSPath(irods_zone, root_path)

    @classmethod
    def get_path(cls, obj: Model) -> str:
        """
        Return the iRODS path for for a SODAR database object.

        :param obj: Django model object
        :return: String
        :raise: TypeError if obj is not of supported type
        :raise: ValueError if project is not found
        """
        obj_class = obj.__class__.__name__
        if obj_class not in ACCEPTED_PATH_TYPES:
            raise TypeError(
                'Object of type "{}" not supported! Accepted models: {}'.format(
                    obj_class, ', '.join(ACCEPTED_PATH_TYPES)
                )
            )
        if obj_class == 'LandingZone' and obj.irods_path:
            return obj.irods_path  # Return full LandingZone path if set

        root_path = cls.get_root_path()
        if obj_class == 'SharedDataSet':
            return iRODSPath(
                root_path,
                settings.IRODS_SHARED_DATA_COLL,
                str(obj.sodar_uuid)[:2],
                str(obj.sodar_uuid),
            )

        if obj_class == 'Project':
            project = obj
        else:
            project = obj.get_project()
        if not project:
            raise ValueError('Project not found for given object')

        # Base path (project)
        path = iRODSPath(
            root_path,
            PROJECTS_COLL,
            str(project.sodar_uuid)[:2],
            str(project.sodar_uuid),
        )
        # Project
        if obj_class == 'Project':
            return path
        # Investigation (sample data root)
        elif obj_class == 'Investigation':
            path += iRODSPath(settings.IRODS_SAMPLE_COLL)
        # Study (in sample data)
        elif obj_class == 'Study':
            path += iRODSPath(settings.IRODS_SAMPLE_COLL, cls.get_sub_path(obj))
        # Assay (in sample data)
        elif obj_class == 'Assay':
            path += iRODSPath(settings.IRODS_SAMPLE_COLL, cls.get_sub_path(obj))
        # LandingZone
        elif obj_class == 'LandingZone':
            path += iRODSPath(
                settings.IRODS_LANDING_ZONE_COLL,
                obj.user.username,
                cls.get_sub_path(obj.assay, landing_zone=True),
                obj.title
                + ('_' + obj.configuration if obj.configuration else ''),
            )
        return path

    @classmethod
    def get_sample_path(cls, project: Project) -> str:
        """
        Return the iRODS path for project sample data.

        :param project: Project object
        :return: String
        :raise: ValueError if "project" is not a valid Project object or if the
                object is of type CATEGORY
        """
        cls._validate_project(project)
        return iRODSPath(cls.get_path(project), settings.IRODS_SAMPLE_COLL)

    @classmethod
    def get_zone_path(cls, project: Project) -> str:
        """
        Return the iRODS path for project landing zones.

        :param project: Project object
        :return: String
        :raise: ValueError if "project" is not a valid Project object or if the
                object is of type CATEGORY
        """
        cls._validate_project(project)
        return iRODSPath(
            cls.get_path(project), settings.IRODS_LANDING_ZONE_COLL
        )

    @classmethod
    def get_projects_path(cls) -> str:
        """Return the SODAR projects collection path"""
        return iRODSPath(cls.get_root_path(), PROJECTS_COLL)

    @classmethod
    def get_shared_data_path(cls) -> str:
        """
        Return the shared data root path in iRODS.

        :return: String
        """
        return iRODSPath(cls.get_root_path(), settings.IRODS_SHARED_DATA_COLL)

    @classmethod
    def get_trash_path(cls) -> str:
        """Return the trash path in the current zone"""
        return iRODSPath(settings.IRODS_ZONE, TRASH_COLL_NAME)

    @classmethod
    def get_uuid_from_path(
        cls, path: Union[str, iRODSPath], obj_type: str
    ) -> Optional[str]:
        """
        Return project, study or assay UUID from iRODS path or None if not
        found.

        :param path: Full iRODS path (string or iRODSPath)
        :param obj_type: Type of object ("project", "study" or "assay")
        :return: String or None
        :raise: ValueError if obj_type is not accepted
        """
        path_regex = {
            'project': cls.get_root_path()
            + '/projects/[a-zA-Z0-9]{2}/(.+?)(?:/|$)',
            'study': '/study_(.+?)(?:/|$)',
            'assay': '/assay_(.+?)(?:/|$)',
        }
        obj_type = obj_type.lower()
        if obj_type not in path_regex.keys():
            raise ValueError(f'Invalid argument for obj_type "{obj_type}"')
        s = re.search(path_regex[obj_type], cls.sanitize_path(path))
        if s:
            return s.group(1)

    @classmethod
    def get_group_name(cls, project: Project, owner: bool = False) -> str:
        """
        Return iRODS user group name for project.

        :param project: Project object or project UUID
        :param owner: Return owner and delegate group name if True (bool)
        :return: String
        """
        if isinstance(project, (uuid.UUID, str)):
            project_uuid = project
        else:
            cls._validate_project(project)
            project_uuid = project.sodar_uuid
        if owner:
            return OWNER_GROUP_TEMPLATE.format(uuid=project_uuid)
        return USER_GROUP_TEMPLATE.format(uuid=project_uuid)

    # TODO: Add tests
    @classmethod
    def get_url(
        cls,
        view: str,
        project: Optional[Project] = None,
        path: Union[str, iRODSPath] = '',
        colls: bool = False,
        method: str = 'GET',
        absolute: bool = False,
        request: HttpRequest = None,
    ) -> str:
        """
        Get the list or stats URL for an iRODS path.

        :param view: View of the URL ("stats" or "list")
        :param path: Full iRODS path (string or iRODSPath)
        :param project: Project object or None
        :param colls: Include collections in list (boolean, default=False)
        :param method: Method for the function (string)
        :param absolute: Whether or not an absolute URI is required (boolean)
        :param request: Request object (required for building an absolute URI)
        :return: String
        :raise: ValueError if the view or method param is invalid
        """
        if view not in ['list', 'stats']:
            raise ValueError(f'Invalid type "{view}" for view')
        if method not in ['GET', 'POST']:
            raise ValueError(f'Invalid method "{method}"')

        url_kwargs = {'project': str(project.sodar_uuid)} if project else None
        rev_url = reverse(f'irodsbackend:{view}', kwargs=url_kwargs)

        if method == 'GET':
            query_string = {'path': cls.sanitize_path(path)}
            if view == 'list':
                query_string['colls'] = int(colls)
            rev_url += '?' + urlencode(query_string)
        if absolute and request:
            return request.build_absolute_uri(rev_url)
        return rev_url

    @classmethod
    def get_webdav_url(
        cls, project: Optional[Project] = None, user: Optional[SODARUser] = None
    ) -> Optional[str]:
        """
        Return the WebDAV URL for accessing iRODS data, either under a specific
        project or in a site-wide context. If the project has public guest
        access with anonymous users enabled, return read-only ticket access URL.
        If WebDAV is not enabled, return None.

        :param project: Project object (if None, site-wide context is assumed)
        :param user: User object for user requesting the URL
        :return: String or None
        :raise: ValueError if path is invalid
        """
        if not settings.IRODS_WEBDAV_ENABLED:
            return None
        if not project:
            return settings.IRODS_WEBDAV_URL.rstrip('/')
        if user and user.is_authenticated:
            return settings.IRODS_WEBDAV_URL.rstrip('/')
        # TODO: Update for viewer role
        if (
            (not user or user.is_anonymous)
            and settings.PROJECTROLES_ALLOW_ANONYMOUS
            and project
            and project.public_access
        ):
            app_settings = AppSettingAPI()
            ticket = app_settings.get(
                'samplesheets', 'public_access_ticket', project=project
            )
            if not ticket:
                return None
            return settings.IRODS_WEBDAV_URL_ANON_TMPL.format(
                user=settings.IRODS_WEBDAV_USER_ANON, ticket=ticket, path=''
            )

    @classmethod
    def get_mango_url(cls, user: Optional[SODARUser] = None) -> Optional[str]:
        """
        Return the ManGO URL for accessing sample data under a specific project.
        Public guest access with anonymous users is currently not supported, but
        planned for the future.

        :param project: Project object (currently ignored)
        :param user: User object for user requesting the URL
        :return: String or None
        """
        if not settings.MANGO_ENABLE:
            return None
        if user and user.is_authenticated:
            return settings.MANGO_URL.rstrip('/')
        # TODO: Enable public guest access with iRODS tickets
        return None

    @classmethod
    def get_checksum_file_suffix(cls) -> str:
        """
        Return checksum file suffix according to site settings.

        :return: String (".md5" or ".sha256")
        """
        # NOTE: Invalid setting is already caught by Django checks
        return '.' + settings.IRODS_HASH_SCHEME.lower()

    @classmethod
    def get_sha256_base64(cls, hex_str: str, prefix: bool = True) -> str:
        """
        Convert SHA256 checksum from hex into base64 as stored in iRODS.

        :param hex_str: String containing SHA256 checksum as hex
        :param prefix: Include "sha2:" prefix in return data if True (bool)
        :return: String containing base64 encoded checksum
        """
        ret = b64encode(bytes.fromhex(hex_str)).decode()
        return (IRODS_SHA256_PREFIX + ret) if prefix else ret

    @classmethod
    def get_sha256_hex(cls, base64_str: str) -> str:
        """
        Convert SHA256 checksum base64 from into hex. Strips "sha2:" prefix if
        present.

        :param base64_str: String containing SHA256 checksum as hex
        :return: String, containing checksum as lowercase hex
        """
        if base64_str.startswith(IRODS_SHA256_PREFIX):
            base64_str = base64_str.split(IRODS_SHA256_PREFIX)[1]
        return b64decode(base64_str).hex()

    # iRODS Operations ---------------------------------------------------------

    @contextmanager
    def get_session(self) -> Generator[iRODSSession, Any, None]:
        """
        Return the iRODS session object for direct API access as a generator.
        Use with the "with" keyword to ensure connection cleanup.

        :return: iRODSSession object wrapped as a generator
        """
        irods = self._init_irods()
        try:
            yield irods
        finally:
            irods.cleanup()

    def get_session_obj(self) -> iRODSSession:
        """
        Return the iRODS session object for direct API access.
        NOTE: Connection needs to be manually closed with cleanup()! If
        possible, use get_session() instead.

        :return: iRODSSession object
        """
        return self._init_irods()

    @classmethod
    def get_info(cls, irods: iRODSSession) -> dict:
        """
        Return iRODS server info.

        :param irods: iRODSSession object
        :return: Dict
        :raise: NetworkException if iRODS is unreachable
        :raise: CAT_INVALID_AUTHENTICATION if iRODS authentication is invalid
        :raise: irods_backend.IrodsQueryException for iRODS query errors
        """
        return {
            'server_ok': True,
            'server_status': 'Available',
            'server_host': irods.host,
            'server_port': irods.port,
            'server_zone': irods.zone,
            'server_version': cls.get_version(irods),
        }

    @classmethod
    def get_version(cls, irods: iRODSSession) -> str:
        """
        Return the version of the iRODS server SODAR is connected to.

        :param irods: iRODSSession object
        :return: String
        """
        return '.'.join(str(x) for x in irods.server_version)

    def get_stats(
        self,
        irods: iRODSSession,
        path: Union[str, iRODSPath],
        include_checksum: bool = False,
        include_colls: bool = False,
    ) -> dict:
        """
        Return file count, total file size and optional subcollection count
        within an iRODS path.

        :param irods: iRODSSession object
        :param path: Full path to iRODS collection (string or iRODSPath)
        :param include_checksum: if True, include .md5/.sha256 files (bool,
                                 default=False)
        :param include_colls: Include subcollection count (bool, default=False)
        :return: Dict
        """
        try:
            coll = irods.collections.get(self.sanitize_path(path))
        except CollectionDoesNotExist:
            raise FileNotFoundError('iRODS collection not found')

        ret = {}
        chk_exclude = (
            "AND data_name NOT LIKE '%.md5' AND data_name NOT LIKE '%.sha256' "
        )
        sql = (
            'SELECT COUNT(data_id) as file_count, '
            'SUM(data_size) as total_size '
            'FROM (SELECT data_id, data_size FROM r_data_main '
            'JOIN r_coll_main USING (coll_id) '
            "WHERE (coll_name = '{coll_path}' "
            "OR coll_name LIKE '{coll_path}/%') {chk_exclude}"
            'GROUP BY data_id, data_size) AS sub_query'.format(
                coll_path=coll.path,
                chk_exclude=chk_exclude if not include_checksum else '',
            )
        )
        # logger.debug(f'Object stats query = "{sql}"')
        query = self.get_query(irods, sql)

        try:
            result = next(query.get_results())
            ret['file_count'] = int(result[0]) if result[0] else 0
            ret['total_size'] = int(result[1]) if result[1] else 0
        except CAT_NO_ROWS_FOUND:
            pass
        except Exception as ex:
            logger.error(
                f'iRODS exception in get_stats(): '
                f'{ex.__class__.__name__}; SQL = "{sql}"'
            )
            raise ex
        finally:
            query.remove()

        if include_colls:
            try:
                ret['coll_count'] = len(self.get_colls_recursively(coll))
            except Exception as ex:
                logger.error(
                    f'Exception in get_stats() for collection count: {ex}'
                )
                raise ex
        return ret

    @classmethod
    def get_colls_recursively(
        cls, coll: iRODSCollection
    ) -> list[iRODSCollection]:
        """
        Return all subcollections for a coll efficiently (without multiple
        queries).

        :param coll: Collection object
        :return: List of Collection objects
        """
        query = coll.manager.sess.query(Collection).filter(
            Criterion('like', Collection.parent_name, coll.path + '%')
        )
        return [iRODSCollection(coll.manager, row) for row in query]

    def get_objs_recursively(
        self,
        irods: iRODSSession,
        coll: iRODSCollection,
        include_checksum: bool = False,
        name_like: Union[list[str], str, None] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        api_format: bool = False,
        checksum: bool = False,
    ) -> list[dict]:
        """
        Return objects below a coll recursively. Replacement for the
        non-scalable walk() function in the API. Also gets around the query
        length limitation in iRODS.

        :param irods: iRODSSession object
        :param coll: iRODSCollection object
        :param include_checksum: if True, include .md5/.sha256 files (bool,
                                 default=False)
        :param name_like: Filtering of file names (string, list of strings or
                          None)
        :param limit: Limit retrieval to N rows (int or None)
        :param offset: Offset retrieval by N rows (int or None)
        :param api_format: Format data for REST API (bool, default=False)
        :param checksum: Include checksum in info (bool, default=False)
        :return: List of dicts
        :raise: ValueError with invalid characters in input
        """
        ret = []
        path_lookup = []
        if name_like:
            if not isinstance(name_like, list):
                name_like = [name_like]
            # Reject query with invalid chars in data object name pattern
            name_like = [n for n in name_like if re.fullmatch(DATA_OBJ_RE, n)]
            if not name_like:  # No valid patterns left
                raise ValueError(f'{ERROR_OBJ_NAME}: {name_like}')
            # Escape underscores for query
            name_like = [n.replace('_', '\\_').lower() for n in name_like]

        # HACK: Long queries cause a crash with iRODS so we have to split them
        q_args = [
            irods,
            coll.path,
            include_checksum,
            name_like,
            int(limit) if limit else None,  # Force limit and offset into int
            int(offset) if offset else None,
            api_format,
            checksum,
            path_lookup,
        ]
        if name_like and len(name_like) > 1:
            f_len = sum([len(x) + NAME_LIKE_OVERHEAD for x in name_like])
            q_count = math.ceil(f_len / NAME_LIKE_MAX_LEN)
            q_len = math.ceil(len(name_like) / q_count)
            q_idx = 0
            for i in range(q_count):
                q_args[3] = name_like[q_idx : q_idx + q_len]
                ret += self._make_object_query(*q_args)
                q_idx = q_idx + q_len
        else:  # Single query
            ret += self._make_object_query(*q_args)
        return sorted(ret, key=lambda x: x['path'].lower())

    def get_objects(
        self,
        irods: iRODSSession,
        path: Union[str, iRODSPath],
        include_checksum: bool = False,
        include_colls: bool = False,
        name_like: Union[list[str], str, None] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        api_format: bool = False,
        checksum: bool = False,
    ) -> list[dict]:
        """
        Return a flat iRODS object list recursively under a given path.

        :param irods: iRODSSession object
        :param path: Full path to iRODS collection (string or iRODSPath)
        :param include_checksum: Include .md5/.sha256 files (bool)
        :param include_colls: Include collections (bool)
        :param name_like: Filtering of file names (string or list of strings)
        :param limit: Limit retrieval to N rows (int or None)
        :param offset: Offset retrieval by N rows (int or None)
        :param api_format: Format data for REST API (bool, default=False)
        :param checksum: Include checksum in info (bool, default=False)
        :return: List of dicts
        :raise: FileNotFoundError if collection is not found
        """
        try:
            coll = irods.collections.get(self.sanitize_path(path))
        except CollectionDoesNotExist:
            raise FileNotFoundError('iRODS collection not found')

        ret = self.get_objs_recursively(
            irods,
            coll,
            include_checksum=include_checksum,
            name_like=name_like,
            limit=limit if not include_colls else None,  # See #2159
            offset=offset if not include_colls else None,
            api_format=api_format,
            checksum=checksum,
        )

        # Add collections if enabled
        # TODO: Combine into a single query? (see #1883)
        if include_colls:
            colls = self.get_colls_recursively(coll)
            for c in colls:
                ret.append({'name': c.name, 'type': 'coll', 'path': c.path})
            ret = sorted(ret, key=lambda x: x['path'].lower())
            if offset:  # See #2159
                ret = ret[offset:]
            if limit:
                ret = ret[:limit]
        return ret

    @classmethod
    def get_child_colls(
        cls, irods: iRODSSession, path: Union[str, iRODSPath]
    ) -> list[iRODSCollection]:
        """
        Return child collections for a collection by path. Does not return
        children recursively.

        :param irods: iRODSSession object
        :param path: Full path to iRODS collection (string or iRODSPath)
        :return: List of iRODSCollection objects
        """
        try:
            coll = irods.collections.get(cls.sanitize_path(path))
            return coll.subcollections
        except CollectionDoesNotExist:
            return []

    def get_query(
        self,
        irods: iRODSSession,
        sql: str,
        columns: Optional[list] = None,
        register: bool = True,
    ) -> SpecificQuery:
        """
        Return a SpecificQuery object with a standard query alias. If
        registered, should be removed with remove() after use.

        :param irods: iRODSSession object
        :param sql: SQL (string)
        :param columns: List of columns to return (optional)
        :param register: Register query before returning (bool, default=True)
        :return: SpecificQuery
        """
        query = SpecificQuery(irods, sql, self._get_query_alias(), columns)
        if register:
            query.register()
        return query

    def issue_ticket(
        self,
        irods: iRODSSession,
        mode: str,
        path: Union[str, iRODSPath],
        ticket_str: Optional[str] = None,
        date_expires: Optional[datetime] = None,
        allowed_hosts: Union[list, str, None] = None,
    ) -> Ticket:
        """
        Issue ticket for a specific iRODS collection or data object.

        :param irods: iRODSSession object
        :param mode: "read" or "write"
        :param path: iRODS path for creating the ticket (string or iRODSPath)
        :param ticket_str: String to use as the ticket
        :param date_expires: Expiry date (DateTime object, optional)
        :param allowed_hosts: Restrict access to given hosts (string or list,
                              optional)
        :return: irods client Ticket object
        """
        if isinstance(allowed_hosts, str):
            allowed_hosts = allowed_hosts.split(',')
        mode = mode.lower()
        if mode not in [TICKET_MODE_READ, TICKET_MODE_WRITE]:
            raise ValueError(
                f'Invalid ticket mode "{mode}" (accepted: {TICKET_MODE_READ}, '
                f'{TICKET_MODE_WRITE})'
            )
        ticket = Ticket(irods, ticket=ticket_str)
        ticket.issue(mode, self.sanitize_path(path))
        # Remove default file writing limitation
        if mode == TICKET_MODE_WRITE:
            self._send_request(
                irods,
                'TICKET_ADMIN_AN',
                'mod',
                ticket._ticket,
                'write-file',
                '0',
            )
        # Set expiration
        if date_expires:
            exp_str = date_expires.strftime('%Y-%m-%d.%H:%M:%S')
            self._send_request(
                irods,
                'TICKET_ADMIN_AN',
                'mod',
                ticket._ticket,
                'expire',
                exp_str,
            )
        if allowed_hosts:
            for host in allowed_hosts:
                self._send_request(
                    irods,
                    'TICKET_ADMIN_AN',
                    'mod',
                    ticket._ticket,
                    'add',
                    'host',
                    host,
                )
        return ticket

    def update_ticket(
        self,
        irods: iRODSSession,
        ticket_str: str,
        date_expires: Optional[datetime] = None,
        allowed_hosts: Union[list, str, None] = None,
    ):
        """
        Update ticket in iRODS. Allows updating the expiry date and allowed
        hosts.

        :param irods: iRODSSession object
        :param ticket_str: String to identify the ticket
        :param date_expires: Expiry date (DateTime object, optional)
        :param allowed_hosts: Restrict access to given hosts (string or list,
                              optional)
        """
        if not allowed_hosts:
            allowed_hosts = []
        elif isinstance(allowed_hosts, str):
            allowed_hosts = allowed_hosts.split(',')
        if date_expires:
            exp_str = date_expires.strftime('%Y-%m-%d.%H:%M:%S')
        else:
            exp_str = ''
        # Update expiry
        self._send_request(
            irods, 'TICKET_ADMIN_AN', 'mod', ticket_str, 'expire', exp_str
        )
        # Update hosts
        ticket_query = irods.query(TicketQuery.Ticket).filter(
            TicketQuery.Ticket.string == ticket_str
        )
        ticket_res = list(ticket_query)[0]
        # Query for current list of hosts
        host_query = irods.query(TicketQuery.AllowedHosts).filter(
            TicketQuery.AllowedHosts.ticket_id
            == ticket_res[TicketQuery.Ticket.id]
        )
        host_res = list(host_query)
        if host_res:
            host_res = [h[TicketQuery.AllowedHosts.host] for h in host_res]
        # If host in iRODS is not in arg, remove
        for host in host_res:
            if host not in allowed_hosts:
                self._send_request(
                    irods,
                    'TICKET_ADMIN_AN',
                    'mod',
                    ticket_str,
                    'remove',
                    'host',
                    host,
                )
        # If host in arg is not in the iRODS, add
        for host in allowed_hosts:
            if host not in host_res:
                self._send_request(
                    irods,
                    'TICKET_ADMIN_AN',
                    'mod',
                    ticket_str,
                    'add',
                    'host',
                    host,
                )

    def get_ticket(
        self, irods: iRODSSession, ticket_str: str
    ) -> Optional[Ticket]:
        """
        Get ticket from iRODS.

        :param irods: iRODSSession object
        :param ticket_str: String
        :return: Ticket object or None
        """
        ticket_query = irods.query(TicketQuery.Ticket).filter(
            TicketQuery.Ticket.string == ticket_str
        )
        ticket_res = list(ticket_query)
        if len(ticket_res) == 1:
            return Ticket(ticket_res[0])
        return None

    def delete_ticket(self, irods: iRODSSession, ticket_str: str):
        """
        Delete ticket.

        :param irods: iRODSSession object
        :param ticket_str: String
        """
        try:
            self._send_request(irods, 'TICKET_ADMIN_AN', 'delete', ticket_str)
        except Exception:
            raise Exception(f'Failed to delete iRODS ticket {ticket_str}')
