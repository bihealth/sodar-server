.. _app_samplesheets_edit:

Editing Sample Sheets
^^^^^^^^^^^^^^^^^^^^^

The Sample Sheets application allows editing the sample sheets within its UI.
Editing sample sheets is allowed for users with project contributor access or
higher. Changes are saved into the SODAR database and the edited version can be
exported as ISA-Tab TSV for use with other software. This section provides
guidance for sample sheet editing in the UI.

The priority to implement ISA-Tab editing is providing features relevant to
SODAR data management workflows. Editing for all possible features of the
standard is not guaranteed to be implemented. Missing features may be added in
future SODAR releases.

Editing features currently available:

- Selected investigation/study/assay properties (metadata fields, comments)
- Cell editing
- Row insertion and deletion

Editing features **not** implemented at this time:

- Full investigation/study/assay properties (ontology source refs, protocols
  etc.)
- Column insertion/removal
- Study and assay insertion/removal
- Support for studies and assays with zero rows

.. toctree::
   :maxdepth: 3
   :caption: Contents

   app_samplesheets_edit_mode
   app_samplesheets_edit_props
   app_samplesheets_edit_cell
   app_samplesheets_edit_row
   app_samplesheets_edit_version
   app_samplesheets_edit_finish
   app_samplesheets_edit_config
