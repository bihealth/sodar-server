.. _app_samplesheets_edit_config:

Column Configuration
^^^^^^^^^^^^^^^^^^^^

Edit mode in the Sample Sheets app allows configuring the column editing to
restrict values to e.g. a certain format, value options, integer range, used
ontology, etc. The configuration menu for each column is accessed via the
right-aligned button on the column header.

Clicking the column configuration button opens a modal for setting configuration
variables. The modal content varies based on the column type, but all share a
few common elements:

- Configuration copy/paste elements in the top right corner
- The :guilabel:`Editable` checkbox for enabling or disabling editing for this
  column. This is disabled by default. When disabled, users are only able to
  enter data in mandatory fields such as material names or process protocols
  when inserting new rows.
- The :guilabel:`Cancel` and :guilabel:`Update` buttons for committing the
  configuration change or cancelling it.

Upon first importing or creating the sample sheets, the initial type and
configuration of a column is automatically determined by SODAR. The modal
controls for specific types of columns are detailed in the following
subsections.

.. attention::

    In the current implementation, there are limitations on changing the column
    type. Most notably, columns expecting ontology terms can not be changed to
    a basic string/numeric/selection column and vice versa. This functionality
    will be added in a future SODAR release.


String, Numeric and Selection Input
===================================

For characteristic and factor value columns with no ontology terms expected, you
are given the option to set the column values into string, integer, double or
selection. The type of column is selected under *Format*.

.. figure:: _static/app_samplesheets/edit_config_select.png
    :align: center
    :scale: 65%

    Column configuration modal with select format

Different options for these value formats are as follows:

Regex
    Accepted value as regular expression for string and numeric values.
Default Value
    Default value for the cell when inserting new rows.
Default Fill
    If set true, all empty values in the column will be filled with the default
    value on configuration update.
Range
    For numeric columns, you can set a minimum-maximum range for accepted
    values.
Options
    For selection columns, valid options to choose from are listed here.


Numeric Columns with Unit
=========================

If unit columns are included for a charasterictic of a factor value in the
ISA-Tab, the UI allows setting unit selection for the column. In addition to
valid unit selections, you can select the default unit to be applied.

.. figure:: _static/app_samplesheets/edit_config_unit.png
    :align: center
    :scale: 65%

    Column configuration with unit

.. attention::

    In the current implementation, setting units as ontology terms is not
    supported. This functionality will be added in a future SODAR release.


.. _app_samplesheets_edit_config_ontology:

Ontology Terms
==============

For columns which expect values as ontology terms, the column configuration
modal displays options for ontology setup. The ontologies up for selections are
those uploaded to the :ref:`Ontology Access <admin_ontologyaccess>` application
by SODAR administrators.

.. figure:: _static/app_samplesheets/edit_config_ontology.png
    :align: center
    :scale: 65%

    Column configuration for ontology terms

Columns with certain names are autoconfigured by SODAR to accept specific
ontologies. These can still be reconfigured manually afterwards if needed.
Automated configuration includes the following columns: *HPO Terms*,
*OMIM Disease* and *Orphanet Disease*.

The following options are available for ontology term configuration:

Allow List
    If set true, multiple ontology terms can be listed in a single column.
Default Value
    Default term(s) can be pasted here from the ontology term edit modal as
    JSON.
Allowed Ontologies
    One or more ontologies allowed for this column. They can be reordered, which
    will affect the ordering of terms when searched.


Node Names
==========

Node names (apart from source) allow the definition of *Default Suffix*, which
incerements the previous node name with a specific suffix automatically. Setting
default suffixes for nodes speeds up the inserting of new rows into tables and
is highly recommended.

.. figure:: _static/app_samplesheets/edit_config_name.png
    :align: center
    :scale: 65%

    Column configuration for node name

The source name column is a special case, where the UI only allows setting the
*Editable* value to true or false.


Process Protocols
=================

Protocol configuration enables you to set the default protocol applied to new
rows for the column. In most cases, only a single protocol is used for an entire
column. SODAR detects these types of protocol columns and automatically applies
the default protocol to new rows. Thus, in the most common case this
configuration does not have to be manually altered by the user when editing.

.. figure:: _static/app_samplesheets/edit_config_protocol.png
    :align: center
    :scale: 65%

    Column configuration for protocol

.. attention::

    Editing and adding protocols for a study is not currently supported. This
    functionality will be added in a future SODAR release.


Contacts and Dates
==================

These special column types only feature the *Editable* checkbox, with
instructions on the expected input format for cell values.
