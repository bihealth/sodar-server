.. _app_shareddata_browse:

Shared Data Set Browsing
^^^^^^^^^^^^^^^^^^^^^^^^

This section details browsing of data sets in the Shared Data app.


Data Set List
=============

To browse shared data sets uploaded on the site, open the user dropdown and
click on :guilabel:`Shared Data`. You will be presented with a list of data
sets.

.. figure:: _static/app_shareddata/data_set_list.png
    :align: center
    :scale: 50%

    Data set list

For each data set, you can see the following elements:

Title
    Title of the data set. This also serves as a link to the details of this
    data set.
Category
    Category of the data set. Currently there are built-in categories present.
    Dynamic management of categories may be implemented in the future.
Validated
    The timestamp of the last validation of the uploaded data.
Status
    The validation status of the files in the data set.
Files
    iRODS dropdown with links to the files in iRODS, WebDAV and ManGO. Similar
    to the dropdowns in Sample Sheets and Landing Zones applications. From here
    you can access the data set files for reading.
Editing Dropdown
    For superusers and assignment managing users, an editing dropdown is present
    with the options to validate, update or delete a data set.

The following status types are available for each data set:

``CREATED``
    The data set has been created but not yet validated.
``VALIDATING``
    Validation of the files is currently in progress.
``VALIDATED``
    The files have been successfully validated.
``FAILED``
    Validation of the files has failed. For more information, see the details
    view.


Data Set Details
================

Clicking on the data set title in the list takes you to the data set details
view.

.. figure:: _static/app_shareddata/data_set_detail.png
    :align: center
    :scale: 60%

    Data set details

In addition to the information found in the list, you can see the
following information:

Managing User
    The user who's been given write and modify access to the data set.
Status Info
    Detailed information on the validation status.
Modified
    The last modification date of the data set.
SODAR UUID
    Identifier of the data set in SODAR.
Description
    Description of the data set with Markdown support.

