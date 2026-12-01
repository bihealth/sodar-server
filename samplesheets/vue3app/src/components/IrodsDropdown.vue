<script setup lang="ts">
import { BDropdown, BDropdownItemButton } from 'bootstrap-vue-next'
import { useClipboard } from '@vueuse/core'
import {
  IRODS_PATH_COPY_MSG,
  VARIANT_INFO,
  WEBDAV_URL_COPY_MSG
} from '@/constants.ts'

// External Data ---------------------------------------------------------------

const props = defineProps([
  'enabled',
  'extraLinks',
  'irodsBackendEnabled',
  'irodsDirModalRef',
  'irodsWebdavUrl',
  'mangoEnable',
  'mangoUrl',
  'irodsPath',
  'irodsStatus',
  'notifyCb',
  'showFileList',
  'teleportTarget',
])
const clipboard = useClipboard()

// Helpers ---------------------------------------------------------------------

// Copy content into clipboard and display notification with message
function copy (content: string, msg: string) {
  clipboard.copy(content)
  if (props.notifyCb) props.notifyCb(msg, VARIANT_INFO)
}

function getEnabledState (): boolean {
  return props.irodsStatus && props.enabled !== false
}
</script>

<template>
  <BDropdown
      class="text-nowrap sodar-ss-irods-links d-inline"
      :teleport-to="teleportTarget"
      size="sm">
    <template #button-content>
      <i class="iconify" data-icon="mdi:database"></i> iRODS
    </template>
    <BDropdownItemButton
        v-for="extraLink in extraLinks"
        :key="extraLink.id"
        :class="'sodar-list-item sodar-ss-irods-item ' + extraLink.class"
        :title="extraLink.title"
        :disabled="!(getEnabledState() && extraLink.enabled)">
      <a
          :class="'dropdown-item p-0' + (getEnabledState() && extraLink.enabled ? '' : ' disabled')"
          :href="extraLink.url">
        {{ extraLink.title }}
      </a>
    </BDropdownItemButton>
    <BDropdownItemButton
        v-if="showFileList && irodsBackendEnabled && irodsWebdavUrl"
        class="sodar-list-item sodar-ss-irods-item sodar-ss-irods-list-item"
        @click="props.irodsDirModalRef.show(props.irodsPath)"
        :disabled="!getEnabledState()">
      <i class="iconify" data-icon="mdi:folder-open-outline"></i> List files
    </BDropdownItemButton>
    <BDropdownItemButton
        class="sodar-list-item sodar-ss-irods-item sodar-ss-irods-copy-item
               sodar-irods-copy-path-item"
        @click="copy(irodsPath, IRODS_PATH_COPY_MSG)"
        :disabled="!getEnabledState()">
      <i class="iconify" data-icon="mdi:console-line"></i> Copy iRODS path into clipboard
    </BDropdownItemButton>
    <BDropdownItemButton
        class="sodar-list-item sodar-ss-irods-item sodar-ss-irods-copy-item
               sodar-irods-copy-dav-item"
        @click="copy(props.irodsWebdavUrl + props.irodsPath,
                     WEBDAV_URL_COPY_MSG)"
        :disabled="!getEnabledState()">
      <i class="iconify" data-icon="mdi:clipboard-text-multiple"></i> Copy WebDAV URL into clipboard
    </BDropdownItemButton>
    <BDropdownItemButton
        class="sodar-list-item sodar-ss-irods-item sodar-irods-dav-item"
        :disabled="!getEnabledState()">
      <a
          :class="'dropdown-item p-0' + (getEnabledState() ? '' : ' disabled')"
          :href="irodsWebdavUrl + irodsPath">
        <i class="iconify" data-icon="mdi:open-in-new"></i> Browse Files in WebDAV
      </a>
    </BDropdownItemButton>
    <BDropdownItemButton
        class="sodar-list-item sodar-ss-irods-item sodar-irods-mango-item"
        :disabled="!(getEnabledState() && props.mangoEnable && props.mangoUrl)">
      <a
          :class="'dropdown-item p-0' + (getEnabledState() && props.mangoEnable && props.mangoUrl ? '' : ' disabled')"
          :href="mangoUrl + irodsPath">
        <i class="iconify" data-icon="mdi:open-in-app"></i> Open in ManGO
      </a>
    </BDropdownItemButton>
  </BDropdown>
</template>

<style scoped>
</style>
