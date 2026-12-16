<script setup lang="ts">
import { BDropdown, BDropdownItem } from 'bootstrap-vue-next'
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
      title="iRODS Links"
      :teleport-to="teleportTarget"
      :disabled="!getEnabledState()">
    <template #button-content>
      <i class="iconify" data-icon="mdi:database"></i>
    </template>
    <BDropdownItem
        v-for="extraLink in extraLinks"
        :key="extraLink.id"
        :class="'sodar-ss-irods-item ' + extraLink.class"
        :title="extraLink.title"
        :href="extraLink.url"
        :disabled="!extraLink.enabled">
      <i class="iconify" :data-icon="extraLink.icon"></i>
      {{ extraLink.title }}
    </BDropdownItem>
    <BDropdownItem
        v-if="showFileList && irodsBackendEnabled && irodsWebdavUrl"
        class="sodar-ss-irods-item sodar-ss-irods-list-item"
        @click="props.irodsDirModalRef.show(props.irodsPath)">
      <i class="iconify" data-icon="mdi:folder-open-outline"></i> Open File List
    </BDropdownItem>
    <BDropdownItem
        class="sodar-ss-irods-item sodar-ss-irods-copy-item
               sodar-irods-copy-path-item"
        @click="copy(irodsPath, IRODS_PATH_COPY_MSG)">
      <i class="iconify" data-icon="mdi:console-line"></i>
      Copy iRODS Path
    </BDropdownItem>
    <BDropdownItem
        class="sodar-ss-irods-item sodar-ss-irods-copy-item
               sodar-irods-copy-dav-item"
        @click="copy(props.irodsWebdavUrl + props.irodsPath,
                     WEBDAV_URL_COPY_MSG)">
      <i class="iconify" data-icon="mdi:clipboard-text-multiple"></i>
      Copy WebDAV URL
    </BDropdownItem>
    <BDropdownItem
        class="sodar-ss-irods-item sodar-irods-dav-item"
        :href="irodsWebdavUrl + irodsPath">
        <i class="iconify" data-icon="mdi:open-in-new"></i> Browse Files in WebDAV
    </BDropdownItem>
    <BDropdownItem
        v-if="props.mangoEnable && props.mangoUrl"
        class="sodar-ss-irods-item sodar-irods-mango-item"
        :href="mangoUrl + irodsPath">
        <i class="iconify" data-icon="mdi:open-in-app"></i> Open in ManGO
    </BDropdownItem>
  </BDropdown>
</template>

<style scoped>
</style>
