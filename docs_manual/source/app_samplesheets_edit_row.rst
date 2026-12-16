.. _app_samplesheets_edit_row:

Row Editing
^^^^^^^^^^^

The editor allows you to insert rows into study and assay tables, as well as
delete existing rows.


Row Insertion
=============

To start inserting a new row into a table, click the :guilabel:`Insert Row`
button on the table card header.

.. figure:: _static/app_samplesheets/edit_row_insert_button.png
    :align: center
    :scale: 75%

    Insert row button

A new empty row will be inserted into the bottom of the table. You are expected
to fill out nodes from left to right. The next node to the right will become
available for editing once the previous one has been named.

.. figure:: _static/app_samplesheets/edit_row_new.png
    :align: center
    :scale: 75%

    New unsaved row

Names of all nodes must be filled out before the row can be saved into the
database. Exceptions for this include unnamed processes, which will be
autofilled, as well as *File* type materials which can remain unnamed.
Characteristics, factor values and other metadata fields can be filled or left
empty at this point. Their values can be edited freely just like any other cell
after saving the row.

.. hint::

    The easiest way to fill up new nodes is to set default name suffixes for
    nodes which enable autofilling nodes. For more, see the
    :ref:`app_samplesheets_edit_config` section.

If you enter the name of an existing node in the same column for splitting or
booling, other cells of the node are autofilled match the existing "copies" of
the same node.

Once all the mandatory fields have been filled, the save button on the pinned
right hand side column becomes available. Clicking the button validates the
sample sheet and saves the row into the database. Alternatively, you can cancel
inserting the row using the cancel button.

.. figure:: _static/app_samplesheets/edit_row_save.png
    :align: center
    :scale: 75%

    Row insertion cancel and save buttons

.. warning::

    Unlike regular cell edits which are saved instantly, newly inserted rows
    are **not** saved until the save button is clicked!

Some functionality is disabled while editing of an unsaved row is in process.
Saving the row or cancelling the operation will re-enable those features.

Inserting rows into asasy tables has one major difference to study tables: as
samples and preceeding nodes are expected to already be in the study table, you
first need to select an existing sample in the sample name column. This will
fill the cells up to sample, after which you can continue editing the remaining
nodes in the assay table. Saving and cancelling work similarly in both types of
tables.

.. figure:: _static/app_samplesheets/edit_row_assay.png
    :align: center
    :scale: 75%

    Sample selection when inserting an assay row

.. note::

    In the current implementation, you can insert one row into any table at a
    time. Multi-row insertion may be added in a future SODAR release.

.. attention::

    After inserting a row, you are unable to change a specific node to another
    existing one: changing the node name will simply rename the node. Switching
    between existing nodes for a row may be implemented in a further SODAR
    release. For now, you need to delete the row and insert a new one in case of
    e.g. accidentally selecting the wrong existing node.


Row Deletion
============

A row can be deleted from a table by clicking the delete button on the pinned
right hand side column. The UI will request confirmation before deleting the
row.

.. figure:: _static/app_samplesheets/edit_row_delete.png
    :align: center
    :scale: 75%

    Row deletion buttons

.. warning::

    Deletion can currently **not** be undone without restoring a saved backup
    version of the entire sheets!

Study rows can only be deleted if the sample listed on a row is not included in
any of the study's assays. Deletion buttons for these rows are inactive in the
UI. If you wish to delete a study row, make sure to first delete rows containing
the corresponding sample from all assays.

In the current implementation, deleting all rows of a study or assay table is
not permitted. At least one row must remain in the table to ensure sample sheet
validity.
