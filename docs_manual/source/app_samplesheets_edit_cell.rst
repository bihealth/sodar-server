.. _app_samplesheets_edit_cell:

Cell Editing
^^^^^^^^^^^^

To start editing the value of a cell, you can either double-click it with the
mouse of press enter if you are navigating the table using a keyboard.

Changes to cells are saved immediately when committing the change with the enter
key or clicking outside of the cell. If the value is not valid for the column
configuration, the UI will inform you and allow correcting the value. You can
verify that changes have been saved by the :guilabel:`Changes Saved` text in the
edit mode status badge in the navigation UI.

It is possible for the user to toggle study table columns visible in assay
tables. In case of an edit to a cell which appears in multiple tables, the value
will automatically update in all tables.

The type of editing presented depends on the type of the column. Different
editing modes are detailed below.


.. _app_samplesheets_edit_cell_basic:

Basic String or Numeric Input
=============================

Editing a cell with a basic string, integer or numeric value allows you to enter
the value simply by typing in a standard spreadsheet fashion.

.. figure:: _static/app_samplesheets/edit_cell_string.png
    :align: center
    :scale: 75%

    String cell editing

Special syntax is available for basic string and/or numeric values:

Value as List
    You can enter a list of values by separating single values with the
    semicolon character (``;``). This works for both string and numeric columns.
Hyperlinks
    You can render the value as a hyperlink the following syntax:
    ``Link text <https://your.url>``. This is only allowed for string columns.

There are also special cases for string input and specific columns:

Node Names
    Node names are restricted to basic string editing with no list values or
    hyperlinks supported. Note that editing the name cell of an existing node
    will rename the existing node. Changing the row to contain a different
    existing node in case of splitting/pooling is not currently supported by the
    editor. If iRODS collections have been created, SODAR will check for
    existing files under the name of the material. If fles exist, the UI will
    alert the user and prompt for confirmation, in order to avoid generating
    orphaned files.
Contacts
    Contact cells act as string cells with the following expected syntax:
    ``Contact Name <contact@example.com>``. The email can be omitted. Multiple
    contacts can be provided using the semicolon character as a delimter. For
    example: ``Contact1 <c1.example.com>;Contact1 <c2.example.com>``.
Dates
    Date cells also provide standard string editing but enforce the ISO 8601
    ``YYYY-MM-DD`` syntax.


Numeric Input with Units
========================

Numeric columns associated with one or more units open up a popup editor, where
the unit can be selected along with the value itself. The default unit is
automatically selected.

.. figure:: _static/app_samplesheets/edit_cell_unit.png
    :align: center
    :scale: 75%

    Unit cell editing


Option Selection
================

Certain columns may be configured to have the value selectable from a number of
acceptable options. For these you will see a standard dropdown for selecting the
correct value.

.. figure:: _static/app_samplesheets/edit_cell_select.png
    :align: center
    :scale: 75%

    Selection cell editing


Ontology Term
=============

Editing an ontology term cell opens up a modal which enables you to search for
ontology terms and select one or more of them. The modal consists of ontology
search elements at the top and currently selected ontology term(s) on the
bottom.

One or more ontologies allowed for the column can be searched by keywords in the
top section. Search results appear in the selection box below. If multiple
ontologies are allowed for the column, you can restrict your search to a single
ontology as well as sort results grouped by ontology instead of ordering by
name.

If only one term is allowed for the column, any existing selection will be
overwritten. Otherwise the new selection will be appended to the list. Selected
ontology term entries can be sorted, edited or removed using the buttons on the
right of each ontology term.

Manual term entry is also possible by simply typing to the text boxes at the
bottom of the current entries and clicking the :guilabel:`Insert Ontology Term`
button.

Changes to the cell's ontology terms will be saved upon clicking the
:guilabel:`Update` button on the bottom right of the modal. You can also cancel
any changes by clicking the :guilabel:`Cancel` button.

The top right corner of the modal displays controls for copying and pasting
ontology terms between cells.

.. figure:: _static/app_samplesheets/edit_cell_ontology.png
    :align: center
    :scale: 50%

    Ontology term editing


External Links
==============

Columns named *External Links* are a special case. The values are rendered as
badges, while editing is done with a standard string input expecting the
following syntax: ``id_type:id;id_type:id``

.. figure:: _static/app_samplesheets/edit_cell_external.png
    :align: center
    :scale: 75%

    External links cell editing

If configured on the server side for a specific key, the badges will link out to
the ID on the appropriate external web service. This has to be configured by an
administrator in a JSON file accessed via a path set in the
``SHEETS_EXTERNAL_LINK_PATH`` variable. For more information, see
:ref:`admin_settings`.
