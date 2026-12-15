"""
Base test classes and mixins for the taskflowbackend and other apps testing
against it.

- TaskflowViewTestBase: Use for view tests of UI and Ajax views
- TaskflowViewAPIBTestase: Use for view tests of REST API views
- TaskflowPermissionTestBase: Use for permission tests of UI and Ajax views
- TaskflowAPIPermissionTestBase: Use for permission tests of REST API views

Test category is automatically created for each test. Project creation has to be
done manually using make_project_taskflow() and make_assignment_taskflow().
"""

import hashlib
import logging

from typing import Any, Optional, Union

from irods.collection import iRODSCollection
from irods.data_object import iRODSDataObject
from irods.exception import CollectionDoesNotExist, CAT_NO_ROWS_FOUND
from irods.keywords import REG_CHKSUM_KW
from irods.models import TicketQuery, Group
from irods.path import iRODSPath
from irods.test.helpers import make_object

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test import LiveServerTestCase, RequestFactory
from django.urls import reverse

from rest_framework.test import APILiveServerTestCase
from test_plus import TestCase, APITestCase

# Projectroles dependency
from projectroles.app_settings import AppSettingAPI
from projectroles.models import (
    Project,
    Role,
    RoleAssignment,
    SODARUser,
    SODAR_CONSTANTS,
)
from projectroles.plugins import PluginAPI
from projectroles.tests.base import (
    PermissionTestMixin,
    SODARAPIPermissionTestMixin,
    SODARAPIViewTestMixin,
    LiveUserMixin,
    SeleniumSetupMixin,
    UITestMixin,
)
from projectroles.tests.test_models import (
    ProjectMixin,
    RoleMixin,
    RoleAssignmentMixin,
)
from projectroles.views import ProjectModifyMixin, RoleAssignmentModifyMixin
from projectroles.views_api import (
    PROJECTROLES_API_MEDIA_TYPE,
    PROJECTROLES_API_DEFAULT_VERSION,
)

from taskflowbackend.constants import IRODS_HASH_SCHEME_MD5
from taskflowbackend.lock_api import ProjectLockAPI


app_settings = AppSettingAPI()
lock_api = ProjectLockAPI()
logger = logging.getLogger(__name__)
plugin_api = PluginAPI()
req_factory = RequestFactory()


# SODAR constants
PROJECT_ROLE_OWNER = SODAR_CONSTANTS['PROJECT_ROLE_OWNER']
PROJECT_ROLE_DELEGATE = SODAR_CONSTANTS['PROJECT_ROLE_DELEGATE']
PROJECT_ROLE_CONTRIBUTOR = SODAR_CONSTANTS['PROJECT_ROLE_CONTRIBUTOR']
PROJECT_ROLE_GUEST = SODAR_CONSTANTS['PROJECT_ROLE_GUEST']
PROJECT_TYPE_CATEGORY = SODAR_CONSTANTS['PROJECT_TYPE_CATEGORY']
PROJECT_TYPE_PROJECT = SODAR_CONSTANTS['PROJECT_TYPE_PROJECT']
APP_SETTING_SCOPE_PROJECT = SODAR_CONSTANTS['APP_SETTING_SCOPE_PROJECT']

# Local constants
IRODS_GROUP_PUBLIC = 'public'
IRODS_RODS_USER_TYPE = 'rodsuser'
TICKET_STR = 'ei8iomuDoazeiD2z'
TEST_MODE_ERR_MSG = (
    'TASKFLOW_TEST_MODE not True, testing with SODAR Taskflow disabled'
)
DEFAULT_PERMANENT_USERS = ['client_user', 'rods', 'rodsadmin', 'public']


class ProjectLockMixin:
    """Taskflow project locking helpers for tests"""

    #: Project lock coordinator
    coordinator = None

    def lock_project(self, project: Project):
        self.coordinator = lock_api.get_coordinator()
        lock_id = str(project.sodar_uuid)
        lock = self.coordinator.get_lock(lock_id)
        lock_api.acquire(lock)


class TaskflowTestMixin(
    ProjectMixin, RoleMixin, ProjectLockMixin, RoleAssignmentMixin
):
    """Setup/teardown methods and helpers for taskflow tests"""

    #: iRODS backend object
    irods_backend = None
    #: iRODS session object
    irods = None

    def make_irods_object(
        self,
        coll: iRODSCollection,
        obj_name: str,
        content: Optional[str] = None,
        content_length: int = 1024,
        checksum: bool = True,
    ) -> iRODSDataObject:
        """
        Create and put a data object into iRODS.

        :param coll: iRODSCollection object
        :param obj_name: String
        :param content: Content data (optional)
        :param content_length: Random content length (if content not specified)
        :param checksum: Calculate checksum if True (bool)
        :return: iRODSDataObject object
        """
        if not content:
            content = ''.join('x' for _ in range(content_length))
        obj_path = iRODSPath(coll.path, obj_name)
        obj_kwargs = {REG_CHKSUM_KW: ''} if checksum else {}
        return make_object(self.irods, obj_path, content, **obj_kwargs)

    def make_checksum_object(
        self,
        obj: iRODSDataObject,
        scheme: str = IRODS_HASH_SCHEME_MD5,
        content: Optional[str] = None,
    ) -> iRODSDataObject:
        """
        Create and put a checksum object for an existing object in iRODS.

        :param obj: iRODSDataObject
        :param scheme: Hash scheme (string, default="MD5")
        :param content: Force content if set (string or None)
        :return: iRODSDataObject
        """
        chk_path = obj.path + '.' + scheme.lower()
        chk_content = content or self.get_checksum(obj, scheme)
        return make_object(self.irods, chk_path, chk_content)

    @classmethod
    def get_checksum(
        cls, obj: iRODSDataObject, scheme: str = IRODS_HASH_SCHEME_MD5
    ) -> str:
        """
        Return the checksum for an iRODS object.

        :param obj: iRODSDataObject
        :param scheme: Hash scheme (string, default="MD5")
        :return: String
        """
        with obj.open() as obj_fp:
            method = getattr(hashlib, scheme.lower())
            return method(obj_fp.read()).hexdigest()

    def set_icat_checksum(
        self, obj: iRODSDataObject, checksum: str
    ) -> iRODSDataObject:
        """
        Update object checksum in the iCAT database into the desired value.
        Useful for e.g. testing invalid checksums.

        :param obj: iRODSDataObject
        :param checksum: String
        :return: Updated iRODSDataObject
        """
        sql = (
            f"UPDATE r_data_main SET data_checksum = '{checksum}' WHERE "
            f'data_id = {obj.id}'
        )
        query = self.irods_backend.get_query(self.irods, sql)
        try:
            query.execute()
        except CAT_NO_ROWS_FOUND:
            pass
        finally:
            query.remove()
        obj = self.irods.data_objects.get(obj.path)
        self.assertEqual(obj.checksum, checksum)
        return obj

    def assert_irods_access(
        self,
        user_name: str,
        target: Union[iRODSCollection, iRODSDataObject, str],
        expected: Optional[str],
    ):
        """
        Assert access for a specific user for a target object or collection.

        :param user_name: String
        :param target: iRODSCollection, DataObject or iRODS path as string
        :param expected: Expected access (string or None)
        """
        if isinstance(target, str):
            try:
                target = self.irods.collections.get(target)
            except CollectionDoesNotExist:
                target = self.irods.data_objects.get(target)
        access_list = self.irods.acls.get(target=target)
        access = next(
            (x for x in access_list if x.user_name == user_name), None
        )
        if access:
            access = access.access_name
        self.assertEqual(access, expected)

    def assert_group_member(
        self,
        project: Project,
        user: SODARUser,
        status: bool = True,
        status_owner: Optional[bool] = None,
    ):
        """
        Assert user membership in iRODS project user group and, optionally,
        owner group. Requires irods_backend and irods_session to be present in
        the implementing object members.

        :param project: Project object
        :param user: SODARUser object
        :param status: Expected user group membership status (boolean)
        :param status_owner: Expected owner group membership status (optional,
                             boolean)
        """
        user_group = self.irods.groups.get(
            self.irods_backend.get_group_name(project)
        )
        self.assertEqual(user_group.hasmember(user.username), status)
        if status_owner is not None:
            owner_group = self.irods.groups.get(
                self.irods_backend.get_group_name(project, owner=True)
            )
            self.assertEqual(owner_group.hasmember(user.username), status_owner)

    def assert_irods_coll(
        self, target: Any, sub_path: Optional[str] = None, expected: bool = True
    ):
        """
        Assert the existence of iRODS collection by object or path. Requires
        irods_backend and irods to be present in the class.

        :param target: Object supported by irodsbackend or full path as string
        :param sub_path: Subpath below object path (string, optional)
        :param expected: Expected state of existence (boolean)
        """
        if isinstance(target, str):
            path = target
        else:
            path = self.irods_backend.get_path(target)
        if sub_path:
            path += '/' + sub_path
        self.assertEqual(self.irods.collections.exists(path), expected)

    def assert_irods_obj(self, path: str, expected: bool = True):
        """
        Assert the existence of an iRODS data object. Requires irods to be
        present in the class.

        :param path: Full iRODS path to data object (string)
        :param expected: Expected state of existence (boolean)
        """
        self.assertEqual(self.irods.data_objects.exists(path), expected)

    @classmethod
    def clear_irods_test_data(cls):
        """
        Cleanup all data from an iRODS test server. Only allowed in test mode.
        Should never be used on a dev/production server!

        :return: Boolean
        :raise: ImproperlyConfigured if TASKFLOW_TEST_MODE is not set True
        :raise: Exception if iRODS cleanup fails
        """
        if not getattr(settings, 'TASKFLOW_TEST_MODE', False):
            raise ImproperlyConfigured(
                'TASKFLOW_TEST_MODE not True, cleanup command not allowed'
            )
        irods_backend = plugin_api.get_backend_api('omics_irods')
        permanent_users = getattr(
            settings, 'TASKFLOW_TEST_PERMANENT_USERS', DEFAULT_PERMANENT_USERS
        )
        # TODO: Remove stuff from user home collections

        with irods_backend.get_session() as irods:
            # Remove SODAR project and root collections
            rm_kwargs = {'recurse': True, 'force': True}
            if settings.IRODS_ROOT_PATH:
                sodar_root = '/{}/{}'.format(
                    settings.IRODS_ZONE,
                    settings.IRODS_ROOT_PATH.split('/')[0],
                )
                if irods.collections.exists(sodar_root):
                    irods.collections.remove(sodar_root, **rm_kwargs)
                    logger.debug(f'Removed root collection: {sodar_root}')
            else:
                projects_root = irods_backend.get_projects_path()
                if irods.collections.exists(projects_root):
                    irods.collections.remove(projects_root, **rm_kwargs)
                    logger.debug(f'Removed projects root: {projects_root}')
                shared_root = irods_backend.get_shared_data_path()
                if irods.collections.exists(shared_root):
                    irods.collections.remove(shared_root, **rm_kwargs)
                    logger.debug(f'Removed shared data root: {shared_root}')

            # Remove created user groups and users
            for g in irods.query(Group).all():
                if g[Group.name] not in permanent_users:
                    irods.users.remove(user_name=g[Group.name])
                    logger.debug(f'Removed user: {g[Group.name]}')

            # Remove all tickets
            ticket_query = irods.query(TicketQuery.Ticket).all()
            for ticket in ticket_query:
                ticket_str = ticket[TicketQuery.Ticket.string]
                irods_backend.delete_ticket(irods, ticket_str)
                logger.debug(f'Removed ticket: {ticket_str}')

            # Remove data objects and unneeded collections from trash
            trash_path = irods_backend.get_trash_path()
            trash_coll = irods.collections.get(trash_path)
            # NOTE: We can't delete the home trash collection
            trash_home_path = iRODSPath(trash_path, 'home')
            for coll in irods_backend.get_colls_recursively(trash_coll):
                if irods.collections.exists(
                    coll.path
                ) and not coll.path.startswith(trash_home_path):
                    irods.collections.remove(
                        coll.path, recurse=True, force=True
                    )
            obj_paths = [
                o['path']
                for o in irods_backend.get_objs_recursively(
                    irods, trash_coll, include_checksum=True
                )
            ]
            for path in obj_paths:
                irods.data_objects.unlink(path, force=True)

    def setUp(self):
        # Ensure TASKFLOW_TEST_MODE is True to avoid data loss
        if not settings.TASKFLOW_TEST_MODE:
            raise ImproperlyConfigured(TEST_MODE_ERR_MSG)
        self.taskflow = plugin_api.get_backend_api('taskflow', force=True)
        self.irods_backend = plugin_api.get_backend_api('omics_irods')
        self.irods = self.irods_backend.get_session_obj()
        # Init roles
        self.init_roles()
        # Init users
        self.user_owner_cat = self.make_user('user_owner_cat')
        self.user = self.make_user('superuser')
        self.user.is_staff = True
        self.user.is_superuser = True
        self.user.save()
        # Create category locally
        self.category = self.make_project(
            'TestCategory', PROJECT_TYPE_CATEGORY, None
        )
        self.owner_as_cat = self.make_assignment(
            self.category, self.user_owner_cat, self.role_owner
        )

    def tearDown(self):
        self.clear_irods_test_data()
        self.irods.cleanup()


class TaskflowPermissionTestMixin(
    SODARAPIPermissionTestMixin, TaskflowTestMixin
):
    """Setup method mixin for permission tests"""

    def setUp(self):
        super().setUp()
        # Init users
        # Superuser
        self.superuser = self.user
        # Get knox token for self.user
        self.knox_token = self.get_token(self.superuser)
        # No user
        self.anonymous = None
        # Users with role assignments
        # NOTE: user_owner_cat created in super()
        self.user_delegate_cat = self.make_user('user_delegate_cat')
        self.user_contributor_cat = self.make_user('user_contributor_cat')
        self.user_guest_cat = self.make_user('user_guest_cat')
        self.user_viewer_cat = self.make_user('user_viewer_cat')
        self.user_finder_cat = self.make_user('user_finder_cat')
        self.user_owner = self.make_user('user_owner')
        self.user_delegate = self.make_user('user_delegate')
        self.user_contributor = self.make_user('user_contributor')
        self.user_guest = self.make_user('user_guest')
        self.user_viewer = self.make_user('user_viewer')
        # User without role assignments
        self.user_no_roles = self.make_user('user_no_roles')

        # Make Category users locally
        # NOTE: owner_as_cat created in super()
        self.delegate_as_cat = self.make_assignment(
            self.category, self.user_delegate_cat, self.role_delegate
        )
        self.contributor_as_cat = self.make_assignment(
            self.category, self.user_contributor_cat, self.role_contributor
        )
        self.guest_as_cat = self.make_assignment(
            self.category, self.user_guest_cat, self.role_guest
        )
        self.viewer_as_cat = self.make_assignment(
            self.category, self.user_viewer_cat, self.role_viewer
        )
        self.finder_as_cat = self.make_assignment(
            self.category, self.user_finder_cat, self.role_finder
        )
        # Make project and roles with Taskflow
        self.project, self.owner_as = self.make_project_taskflow(
            title='TestProject',
            type=PROJECT_TYPE_PROJECT,
            parent=self.category,
            owner=self.user_owner,
        )
        self.delegate_as = self.make_assignment_taskflow(
            self.project, self.user_delegate, self.role_delegate
        )
        self.contributor_as = self.make_assignment_taskflow(
            self.project, self.user_contributor, self.role_contributor
        )
        self.guest_as = self.make_assignment_taskflow(
            self.project, self.user_guest, self.role_guest
        )
        self.viewer_as = self.make_assignment(
            self.project, self.user_viewer, self.role_viewer
        )

        # Permission test user group helpers
        # NOTE: Copied from SODAR Core
        # TODO: Replace with separate mixin (see bihealth/sodar-core#1600)
        self.all_users = [
            self.superuser,
            self.user_owner_cat,
            self.user_delegate_cat,
            self.user_contributor_cat,
            self.user_guest_cat,
            self.user_finder_cat,
            self.user_owner,
            self.user_delegate,
            self.user_contributor,
            self.user_guest,
            self.user_no_roles,
            self.anonymous,
        ]  # All users
        # All authenticated users
        self.auth_users = self.all_users[:-1]
        # All users except for superuser
        self.non_superusers = self.all_users[1:]
        # All authenticated non-superusers
        self.auth_non_superusers = self.non_superusers[:-1]
        # No roles user and anonymous user
        self.no_role_users = [self.user_no_roles, self.anonymous]


class TaskflowProjectTestMixin(ProjectModifyMixin, RoleAssignmentModifyMixin):
    """Helpers for UI/Ajax view project management with Taskflow"""

    def make_project_taskflow(
        self,
        title: str,
        type: str,
        parent: Optional[Project],
        owner: SODARUser,
        description: str = '',
        public_access: Optional[Role] = None,
    ) -> tuple[Project, RoleAssignment]:
        """
        Make Project with taskflow. Calls the project_create flow to initialize
        project in iRODS. Timeline event creation, app alerts and email sending
        are also triggered.

        :param title: Project title (string)
        :param type: Project type (string, PROJECT_TYPE_PROJECT or
                     PROJECT_TYPE_CATEGORY)
        :param parent: Parent category (Project or None)
        :param owner: Owner user (SODARUser)
        :param description: Project description (string, optional)
        :param public_access: Public access level (Role, optional)
        :return: Project, RoleAssignment
        """
        # Mock request
        r_kw = {'project': parent.sodar_uuid} if parent else {}
        request = req_factory.post(reverse('projectroles:create', kwargs=r_kw))
        request.user = self.user  # TODO: Replace with owner
        # Set up data and call modify_project() which does taskflow update
        post_data = {
            'title': title,
            'type': type,
            'parent': parent,
            'owner': owner,
            'description': description,
            'public_access': public_access,
        }
        post_data.update(
            app_settings.get_defaults(APP_SETTING_SCOPE_PROJECT)
        )  # Add default settings
        project = self.modify_project(post_data, request)
        project_path = self.irods_backend.get_path(project)
        self.assertEqual(self.irods.collections.exists(project_path), True)
        owner_as = project.get_owner()
        return project, owner_as

    def make_assignment_taskflow(
        self, project: Project, user: SODARUser, role: Role
    ) -> RoleAssignment:
        """
        Make RoleAssignment with taskflow. Calls the role_update_irods_batch
        flow to set up user role in iRODS. Timeline event creation, app alerts
        and email sending are also triggered.

        :param project: Project object
        :param user: User object for role assignment
        :param role: Role object for role assignment
        :return: RoleAssignment
        """
        url = reverse(
            'projectroles:role_create', kwargs={'project': project.sodar_uuid}
        )
        request = req_factory.post(url)
        request.user = self.user  # TODO: Replace with owner
        post_data = {'project': project, 'user': user, 'role': role}
        role_as = self.modify_assignment(post_data, project, request)
        return role_as


class TaskflowAPIProjectTestMixin:
    """Helpers for API view project management with Taskflow"""

    def make_project_taskflow(
        self,
        title: str,
        type: str,
        parent: Optional[Project],
        owner: SODARUser,
        description: str = '',
        readme: str = '',
    ):
        """Make Project with taskflow for API view tests"""
        post_data = {
            'title': title,
            'type': type,
            'parent': parent.sodar_uuid if parent else None,
            'owner': owner.sodar_uuid,
            'description': description,
            'readme': readme,
            'public_access': '',
        }
        response = self.request_knox(
            reverse('projectroles:api_project_create'),
            method='POST',
            data=post_data,
            media_type=PROJECTROLES_API_MEDIA_TYPE,
            version=PROJECTROLES_API_DEFAULT_VERSION,
        )
        # Assert response and object status
        self.assertEqual(response.status_code, 201, msg=response.content)
        project = Project.objects.get(title=title)
        return project, project.get_owner()

    def make_assignment_taskflow(
        self, project: Project, user: SODARUser, role: Role
    ) -> RoleAssignment:
        """Make RoleAssignment with taskflow for API view tests"""
        url = reverse(
            'projectroles:api_role_create',
            kwargs={'project': project.sodar_uuid},
        )
        request_data = {'role': role.name, 'user': str(user.sodar_uuid)}
        response = self.request_knox(
            url,
            method='POST',
            data=request_data,
            media_type=PROJECTROLES_API_MEDIA_TYPE,
            version=PROJECTROLES_API_DEFAULT_VERSION,
        )
        self.assertEqual(response.status_code, 201, msg=response.content)
        return RoleAssignment.objects.get(project=project, user=user, role=role)


class TaskflowViewTestBase(
    TaskflowTestMixin,
    TaskflowProjectTestMixin,
    TestCase,
):
    """Base class for testing UI views with taskflow"""


class TaskflowAPIViewTestBase(
    SODARAPIViewTestMixin,
    TaskflowTestMixin,
    TaskflowAPIProjectTestMixin,
    APILiveServerTestCase,
    TestCase,
):
    """Base class for testing API views with taskflow"""

    def setUp(self):
        super().setUp()
        # Get knox token for self.user
        self.knox_token = self.get_token(self.user)


class TaskflowPermissionTestBase(
    TaskflowProjectTestMixin,
    TaskflowPermissionTestMixin,
    PermissionTestMixin,
    TestCase,
):
    """Base class for testing UI and Ajax view permissions with taskflow"""


class TaskflowAPIPermissionTestBase(
    TaskflowAPIProjectTestMixin, TaskflowPermissionTestMixin, APITestCase
):
    """Base class for testing API view permissions with taskflow"""

    # TODO: Get this from SODAR Core
    def set_site_read_only(self, value: bool = True):
        """
        Helper to set site read only mode to the desired value.

        :param value: Boolean
        """
        app_settings.set('projectroles', 'site_read_only', value)

    def setUp(self):
        super().setUp()
        self.knox_token = self.get_token(self.superuser)


class TaskflowUITestBase(
    TaskflowTestMixin,
    TaskflowProjectTestMixin,
    SeleniumSetupMixin,
    LiveUserMixin,
    UITestMixin,
    LiveServerTestCase,
):
    """Base class for UI testing with taskflow"""

    def setUp(self):
        # Ensure TASKFLOW_TEST_MODE is True to avoid data loss
        if not settings.TASKFLOW_TEST_MODE:
            raise ImproperlyConfigured(TEST_MODE_ERR_MSG)
        self.taskflow = plugin_api.get_backend_api('taskflow', force=True)
        self.irods_backend = plugin_api.get_backend_api('omics_irods')
        self.irods = self.irods_backend.get_session_obj()
        # Set up Selenium
        self.set_up_selenium()
        # Init roles
        self.init_roles()
        # Init users
        self.superuser = self.make_user('superuser', True)
        self.user = self.superuser  # HACK for TaskflowProjectTestMixin
        self.user_owner_cat = self.make_user('user_owner_cat')
        self.user_owner = self.make_user('user_owner')

        # Init category and project
        self.category = self.make_project(
            title='TestCategory', type=PROJECT_TYPE_CATEGORY, parent=None
        )
        self.make_assignment(
            self.category, self.user_owner_cat, self.role_owner
        )
        self.project, self.owner_as = self.make_project_taskflow(
            title='TestProject',
            type=PROJECT_TYPE_PROJECT,
            parent=self.category,
            owner=self.user_owner,
        )
        # NOTE: Add other role assignments and users as needed

    def tearDown(self):
        # Shut down Selenium
        self.selenium.quit()
        super().tearDown()
