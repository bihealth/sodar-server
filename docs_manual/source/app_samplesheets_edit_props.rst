.. _app_samplesheets_edit_props:

Investigation/Study/Assay Properties
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

The Sample Sheets application allows of editing certain investigation, study and
assay properties. The editing is done in forms presented in modals. The UI
validates user input and disallows setting values not acceptable by the
ISA-Tab standard.

For more information on the requirements for each field, see the
`ISA-Tab specification <https://isa-specs.readthedocs.io/en/latest/isatab.html>`_.


.. _app_samplesheets_edit_props_inv:

Investigation Properties
========================

To update investigation properties, Open the :guilabel:`Editing Operations`
dropdown and click on :guilabel:`Update Investigation`. This will open a modal
with a form to edit currently supported investigation variables.

.. attention::

    Support for missing investigation properties such as ontology source
    reference, publications and investigation contacts may be added in a later
    SODAR release.

.. figure:: _static/app_samplesheets/edit_isa_inv.png
    :align: center
    :scale: 50%

    Investigation update modal

Investigation Metadata
----------------------

The following investigation metadata fields are available for editing.

Identifier
    Preferably unique identifier for the investigation. Required field. SODAR
    does **not** check for investigation identifier uniqueness.
Title
    Optional title for the investigation.
File Name
    File name for the investigation. Required field, must be in the format of
    ``i_*.txt``, not using any special characters beyond dashes and underscores.
Description
    Optional description.
Submission Date
    Optional submission date formatted as ``YYYY-MM-DD``.
Public Release Date
    Optional public release date formatted as ``YYYY-MM-DD``.

.. warning::

    If you change any file names for investigations, studies or assays, note
    that this will affect the names of files generated when you export the
    ISA-Tab. In the case of studies and assays, this may affect future imports
    and restoring of sheet versions unless SODAR specific metadata is included.
    For more information, see :ref:`metadata_advanced_sodar_export`.

Investigation Comments
----------------------

Investigation comments can be added, edited or removed as key/value pairs.
Duplicate keys for comments are not allowed.

If present, the comment ``Created With Configuration`` is treated as
**mandatory** and can not be removed. This is because SODAR takes this comment
in consideration when selecing the study plugin for a study. For more
information, see :ref:`metadata_advanced`.


.. _app_samplesheets_edit_props_study:

Study Properties
================

To update study properties, click the :guilabel:`Update Study` button on
the right side of the study header. This will open a modal with a form to edit
currently supported study variables.

.. attention::

    Support for missing study properties such as study protocols, study design
    descriptors, study factors, publications and contacts may be added in a
    later SODAR release.

.. figure:: _static/app_samplesheets/edit_isa_study.png
    :align: center
    :scale: 50%

    Study update modal

Study Metadata
--------------

The study metadata section is identical to the investigation metadata section,
except for the following differences:

Identifier
    The identifier must be unique within the investigation.
File Name
    The file name must be given in the format of ``s_*.txt``. Study file names
    must be unique within the investigation.

Study Comments
--------------

Study comments are input similarly to investigation comments. There are no
mandatory comments enforced by SODAR.


.. _app_samplesheets_edit_props_assay:

Assay Properties
================

To update assay properties, click the :guilabel:`Update Assay` button on the
right side of the assay header. This will open a modal containing a form similar
to investigation and study property updating.

.. figure:: _static/app_samplesheets/edit_isa_assay.png
    :align: center
    :scale: 50%

    Assay update modal

Assay Metadata
--------------

The following assay metadata fields are available for editing.

File Name
    The file name must be given in the format of ``a_*.txt``. Assay file names
    must be unique within the investigation.
Technology Type
    Technology type is a mandatory field, which can either be given as plain
    text or as an ontology reference. If given as plain text, only the first
    field should be filled out. If provided as an ontology reference, both the
    *Source REF* and *Accession* fields must be filled out and the former must
    be included in the investigation ontology source reference.
Measurement Type
    The rules for inserting the measurement type are the same as for the
    technology type.
Technology Platform
    Optional technology platform given as free text.

Assay Comments
--------------

Study comments are input similarly to investigation and study comments.

The comment ``SODAR Assay Display Name`` is treated as **mandatory** and can not
be removed. This comment can be set to display a custon name for the assay. This
is done because the ISA-Tab standard does not provide a title field for assays,
instead only using the file name for assay identification.
