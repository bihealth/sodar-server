.. _app_shareddata_manage:

Shared Data Set Management
^^^^^^^^^^^^^^^^^^^^^^^^^^

This section details how to create and modify, upload and validate shared data
sets.


Data Set Creation
=================

To create a data set, click the :guilabel:`Create Data Set` button in the data
set list view. Currently this functionality is only available to administrators
with superuser access.

You will be redirected to a form with mandatory and optional fields for data set
creation.

.. figure:: _static/app_shareddata/data_set_create.png
    :align: center
    :scale: 55%

    Data set creation view

The following fields are present in the form:

Title
    Unique title for the data set.
Category
    Category for the data set. Currently you can choose of specific built-in
    categories. Management of custom categories may be added in the future.
Managing user
    User with management access to this data set. They have rights to
    upload and edit files in the data set, as well as update data set metadata
    in SODAR as well as delete the set. If this user is not set, superuser
    access is required to upload files or modify the data set. Note that this
    can not be altered after creation.
Description
    Optional description with Markdown support.

Once filling up mandatory fields, you can click :guilabel:`Create`. This will
create an iRODS collection for the data set.

.. important::

    At the moment, **all** authenticated users on the site will have read access
    to any data set uploaded using this application. More fine-grained access
    control may be implemented in the future.


Data Set Updating
=================

If you wish to update the metadata of a data set after creation, open the edit
dropdown in the data set list and click :guilabel:`Update Data Set`. This will
open the form and allow you to edit the title, category and description of the
data set. Superusers and managing users have access to this functionality.


Data Transfer and Validation
============================

Superusers and managing users can upload and validate data set files. Uploading
and validating files to data sets follows a simplified version of the landing
zone upload pattern:

1. Access the iRODS collection from the iRODS dropdown.
2. Upload files with the iRODS client of your choosing.
3. Provide checksum files (``.md5`` by default) for each uploaded file.
4. Validate your files after upload by clicking :guilabel:`Validate Files` in
   the edit dropdown.

The validation process is asynchronous and will be updated in the data set list
UI. After validation, you can still data set files with superuser or managing
user access. If you do so, you should re-validate your data to ensure integrity.

In the current implementation, collection structures within data sets are not
restricted. Restrictions for specific categories may be introduced in the
future.


Data Set Deletion
=================

Superusers and managing users have access to this functionality. To delete a
data set, open the edit dropdown in the data set list and click
:guilabel:`Delete Data Set`. This will delete both the files in iRODS and the
metadata in SODAR. Note that this operation can not be undone.
