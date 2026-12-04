<script setup lang="ts">
import IrodsDropdown from '@/components/IrodsDropdown.vue'
import { type IrodsDropdownRendererParams } from '@/types.ts'

// External Data ---------------------------------------------------------------

defineProps({ params: Object })

// Helpers ---------------------------------------------------------------------

function getEnabledState (params: IrodsDropdownRendererParams) {
  if (!params.value) return true
  if (!params.value.path) return false // Disable items if path=null
  return params.value.enabled
}

function getIrodsPath (params: IrodsDropdownRendererParams) {
  if (params.value) return params.value.path
  return params.assayIrodsPath
}
</script>

<template>
  <IrodsDropdown
    :enabled="getEnabledState(params as IrodsDropdownRendererParams)"
    :irods-backend-enabled="params?.irodsBackendEnabled"
    :irods-dir-modal-ref="params?.modalRef"
    :irods-path="getIrodsPath(params as IrodsDropdownRendererParams)"
    :irods-status="params?.irodsStatus"
    :irods-webdav-url="params?.irodsWebdavUrl"
    :mango-enable="params?.mangoEnable"
    :mango-url="params?.mangoUrl"
    :notify-cb="params?.notifyCb"
    :show-file-list="true"
    :teleport-target="params?.teleportTarget">
  </IrodsDropdown>
</template>

<style scoped>
</style>
