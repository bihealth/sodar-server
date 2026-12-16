.. _app_samplesheets_edit_version:

Saving Backup Sheet Versions
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

As has been described before in this section, changes are saved to the sample
sheets when cells are edited and rows inserted or deleted. The application also
enables saving backup versions of the entire ISA-Tab, which can be restored or
exported later.

There are two ways to save a backup version. Upon selecting the
:guilabel:`Finish Editing` item in the :guilabel:`Editing Operations` dropdown,
the current sheet version is automatically saved as a backup version if changes
have been made since entering the edit mode.

The user can also save a backup version manually by clicking the
:guilabel:`Save Sheet Version` item in the same dropdown. This opens a modal
in which you can enter an optional description for the version for e.g.
specifying which changes were made and why.

.. figure:: _static/app_samplesheets/edit_version_modal.png
    :align: center
    :scale: 75%

    Version saving modal

For further details on browsing and managing backup sheet versions, see
:ref:`app_samplesheets_version`.
