.. _app_samplesheets_edit_mode:

Edit Mode
^^^^^^^^^

To begin editing the sample sheets in your project , open the
:guilabel:`Sheet Operations` dropdown and select :guilabel:`Edit Sheets`. This
will reload the current study and open it in edit mode, which differs somewhat
from the default browsing UI.

.. figure:: _static/app_samplesheets/sheet_ui_edit.png
    :align: center
    :scale: 45%

    Sample Sheets UI in edit mode

Differences in edit mode compared to browsing mode:

- Navigation tabs and dropdown are hidden.
- The app header displays the edit mode status badge and possible additional
  badges.
- The :guilabel:`Sheet Operations` dropdown is replaced by the
  :guilabel:`Editing Operations` dropdown.
- Study and assay headers contain the :guilabel:`Edit Study` and
  :guilabel:`Edit Assay` buttons to open modals for
  :ref:`study and assay property editing <app_samplesheets_edit_props_study>`.
- An :guilabel:`Insert Row` button is added to the table header of each study
  and assay table.
- Column headers contain buttons for configuring editing options for that
  specific column.
- Column cells are grayed out if editing the column is currently disabled.
- iRODS columns are hidden and replaced by a row edit column.
- Hyperlinks for e.g. ontology terms are not rendered in table cells.

.. figure:: _static/app_samplesheets/edit_mode_header.png
    :align: center
    :scale: 80%

    Editing status badge and editing dropdown

.. note::

    Currently, SODAR allows editing a single study at a time. When in edit mode,
    study navigation is hidden. To switch to editing a different study in a
    multi-study project, you need to first click on :guilabel:`Finish Editing`
    in the :guilabel:`Editing Operations` dropdown, then navigate to the
    desired study.
