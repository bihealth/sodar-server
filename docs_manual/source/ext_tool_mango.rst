.. _ext_tool_mango:

ManGO iRODS Web Frontend
^^^^^^^^^^^^^^^^^^^^^^^^

`ManGO <https://rdm-docs.icts.kuleuven.be/mango/index.html>`__ is a system for
accessing iRODS developed at KU Leuven. In the following, we will
use the term "ManGO" to refer specifically to one of its components, the `ManGO
Portal <https://rdm-docs.icts.kuleuven.be/mango/clients/mango_portal.html>`__,
which is a web interface for browsing, downloading, and uploading files to
iRODS. SODAR supports an optional integration with the ManGO Portal: if enabled,
users will be able to browse and download data objects from iRODS, as well as
upload files and folders to landing zones.

SODAR administrators can enable the ManGO integration by following the instructions
in the :ref:`SODAR Settings <admin_settings_sodar_mango>` page.

.. note::
    Certain ManGO features and settings, e.g. maximum upload file size,
    may differ depending on the instance and are controlled by server
    administrators.


Accessing ManGO
===============

Users can access ManGO in three places:

1. From the :ref:`Project Overview <ui_project_overview>`, in the Sample Sheets
   Overview table;

2. From the :ref:`Sample Sheets <app_samplesheets_browse>` app, in study and
   assay headers, assay shortcuts and assay table rows;

3. From the :ref:`Landing Zones <app_landingzones_browse>` app, in the "Files"
   column of the zones table.

In all cases, there will be a dropdown menu with entries for accessing iRODS
files or paths. One of these entries, if available in the context of that
dropdown, will be "Open in ManGO". Clicking that link will open the ManGO Portal
in a new browser tab.

.. figure:: _static/ext_tool_mango/mango_login.png
    :align: center

    ManGO login page

Initially, you will be asked to log in. Enter the same username and password
that you use for SODAR, then press :kbd:`Enter` or click :guilabel:`Log In`.

.. figure:: _static/ext_tool_mango/mango_assay_view.png
    :align: center

    ManGO view of a typical SODAR assay collection

After logging in, you will be redirected to the iRODS collection or landing zone
that you have opened.


Browsing and Downloading Files
==============================

In ManGO, you can navigate through iRODS collections by clicking on
subcollection and data object names. You can use the breadcrumb element at the
top of the page to quickly go back to one of the parent collections.

When you navigate to a collection, you will be able to see the collection
content, as well as permissions and metadata. When you navigate to a data
object, you will see the basic properties of that file (such as owner and date
of last modification), and you will be able to inspect the file's metadata using
`Tika <https://tika.apache.org/>`__, an automated metadata extractor.

Data objects can be downloaded by clicking the |btn_download_mango| download
button. Downloading entire collections is not supported.

You can get a persistent URL to a data object or collection. This link will
still work even if the data object or collection is moved to a different path.
To create a persistent URL, browse to the data object or collection that you
want to reference, and click on the |btn_purl_mango| chain button.


Uploading to Landing Zones
==========================

If you open a landing zone in ManGO, additional buttons to upload files will
be available. Navigate to the desired collection, then use one of the buttons
described below.

.. figure:: _static/ext_tool_mango/mango_landing_zone_view.png
    :align: center

    ManGO view for a landing zone collection

:guilabel:`Add collection`
    After pressing this button, you will be prompted to enter the name of the
    collection that will be created.
:guilabel:`Upload folder...`
    This button opens a modal for uploading a folder from your computer to the
    landing zone at the specified collection.
:guilabel:`Upload files...`
    With this button, you'll be able to upload one or more files from your
    computer by drag&drop or by selecting them one by one.

.. note::
    When uploading files, keep in mind that existing data objects with the same
    name will be overwritten. Moreover, there is a maximum size for uploads
    (determined by server administrators): files exceeding this size will be
    rejected. Do not close your browser ManGO tab during uploads, or the content
    may be lost or corrupted.


Advanced Usage
==============

This page is only meant to cover the basics, but you
are welcome to check the official `ManGO Documentation
<https://rdm-docs.icts.kuleuven.be/mango/clients/mango_portal.html>`__ to learn
more about the portal. Note that some of the features may be disabled or appear
different in the SODAR instance. These are discussed in the next section.


SODAR-Specific Functionality
============================

The ManGO instance integrated with SODAR was specially configured to be
compatible with our iRODS setup. This section lists the main changes from
standard ManGO.

Metadata Schemas
    The ManGO platform allows users and administrators to define custom metadata
    schemas, which are then embedded in the iRODS collections and data objects. In
    SODAR, all metadata are handled through the sample sheets, therefore ManGO's
    default metadata features are disabled.

Partial Downloads
    Our ManGO instance adds support for `HTTP range requests
    <https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Range_requests>`__,
    allowing you to specify only a range of bytes from a file to download. This
    could be useful to retrieve only a subset of a very large file.

Internal Changes
    Most of the other configuration is internal and not readily
    noticeable from a user's point of view. See the `full changelog
    <https://github.com/bihealth/mango-sodar/blob/deploy/Changelog-SODAR.md>`__ for
    all the SODAR-specific changes.


Troubleshooting
===============

Resource not Found
    If you see a message such as "Resource not found or you do not have the
    permission to access it", you have probably browsed to an iRODS collection
    you don't have access to. This should never happen if you open a collection
    by clicking on a link directly from SODAR. It could happen, however, if you
    accidentally navigate to a parent collections within ManGO.

    .. image:: _static/ext_tool_mango/mango_no_access_alert.png

    In SODAR, we create a fixed hierarchy of iRODS collections that reflect the
    organization into projects, studies, and assays. We grant you access only
    to the collections that contain data relevant to you, not to all the parent
    collections. Thus, seeing this message is expected and normal. Other times,
    the same problem manifests itself as an empty collection, when in fact the
    collection may contain other collections to which you don't have access. If this
    happens, go back to SODAR and open the collection or landing zone from the iRODS
    dropdown menu.


.. |btn_download_mango| image:: _static/ext_tool_mango/btn_download_mango.png
.. |btn_purl_mango| image:: _static/ext_tool_mango/btn_purl_mango.png
