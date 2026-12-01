.. _app_samplesheets_cache:

Sheet Cache Updating
^^^^^^^^^^^^^^^^^^^^

In the Sample Sheets UI, iRODS links are activated and deactivated based on
whether files exist in collections to which the links are pointing. To reduce
the amount of iRODS queries and improve performance, information of existing
data is stored in a local SODAR cache.

For most actions such as landing zone operations, the cache is automatically
updated in the background. However, for some changes this might not occur. If
some links appear to be incorrectly enabled/disabled, you can manually update
the project cache based on current sample sheet data.

To do this, open the :guilabel:`Sheet Operations` dropdown and select
:guilabel:`Update Sheet Cache`. This will start the cache updating operation in
the background. You will receive an alert in the SODAR UI once this operation
has finished. Note that depending on the size of the sample sheets and the
number of associated files, this operation may take anything from a few seconds
to a few minutes.
