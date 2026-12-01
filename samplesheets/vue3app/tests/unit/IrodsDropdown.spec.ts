import { beforeEach, describe, expect, test, vi } from 'vitest'
import { config, mount, type VueWrapper } from '@vue/test-utils'
import { createBootstrap } from 'bootstrap-vue-next/plugins/createBootstrap'

import IrodsDropdown from '@/components/IrodsDropdown.vue'
import { type AssayShortcutExtraLink } from '@/types.ts'
import {
  IRODS_PATH_COPY_MSG,
  VARIANT_INFO,
  WEBDAV_URL_COPY_MSG
} from '@/constants.ts'

import { copy } from '../testUtils.ts'
import { ticketLink } from '../data/assayShortcuts.ts'
import { ASSAY_PATH } from '../testConstants.ts'
import { type IrodsDropdownProps } from '../testTypes.ts'

// Test Data -------------------------------------------------------------------

const defaultProps: IrodsDropdownProps = {
  enabled: true,
  extraLinks: [],
  irodsBackendEnabled: true,
  irodsDirModalRef: null,
  irodsWebdavUrl: 'https://davrods.local',
  mangoEnable: true,
  mangoUrl: 'https://mango.local/mango/collection/browse/',
  irodsPath: ASSAY_PATH,
  irodsStatus: true,
  showFileList: true
}
let props: IrodsDropdownProps

// Global Setup ----------------------------------------------------------------

// Set up bootstrap-vue-next plugin to enable composable use
config.global.plugins = [createBootstrap()]

// Mock clipboard (NOTE: has to be done in module root)
const mockCopy = vi.fn()
vi.mock('@vueuse/core', async () => {
  const actual = await vi.importActual('@vueuse/core')
  return { ...actual, useClipboard: () => ({ copy: mockCopy }) }
})

// Tests -----------------------------------------------------------------------

describe('IrodsDropdown.vue', () => {
  function mountComponent (): VueWrapper {
    return mount(IrodsDropdown, { props: props })
  }

  beforeEach(() => {
    vi.resetAllMocks()
    props = copy(defaultProps) as IrodsDropdownProps
  })

  test('render component with default properties', async () => {
    const wrapper = mountComponent()
    expect(wrapper.find('.sodar-ss-irods-links').exists()).toBe(true)
    const buttons = wrapper.findAll('.sodar-list-item button')
    expect(buttons.length).toBe(5)
    for (let i = 0; i < buttons.length; i++) { // All buttons should be enabled
      expect(buttons[i]?.attributes().disabled).not.toBeDefined()
    }
    expect(wrapper.find('.sodar-irods-mango-item a').attributes().href).toBe(
      props.mangoUrl + props.irodsPath)
    // Ensure variable button is present
    expect(wrapper.find('.sodar-ss-irods-list-item').exists()).toBe(true)
  })

  test('hide list button with showFileList=false', async () => {
    props.showFileList = false
    const wrapper = mountComponent()
    expect(wrapper.findAll('.sodar-list-item').length).toBe(4)
    expect(wrapper.find('.sodar-ss-irods-list-item').exists()).toBe(false)
  })

  test('hide list button with irodsBackendEnabled=false', async () => {
    props.irodsBackendEnabled = false
    const wrapper = mountComponent()
    expect(wrapper.findAll('.sodar-list-item').length).toBe(4)
    expect(wrapper.find('.sodar-ss-irods-list-item').exists()).toBe(false)
  })

  test('hide list button with empty irodsWebdavUrl', async () => {
    props.irodsWebdavUrl = ''
    const wrapper = mountComponent()
    expect(wrapper.findAll('.sodar-list-item').length).toBe(4)
    expect(wrapper.find('.sodar-ss-irods-list-item').exists()).toBe(false)
  })

  test('disable buttons with irodsStatus=false', async () => {
    props.irodsStatus = false
    const wrapper = mountComponent()
    const buttons = wrapper.findAll('.sodar-list-item button')
    expect(buttons.length).toBe(5)
    for (let i = 0; i < buttons.length; i++) {
      expect(buttons[i]?.attributes().disabled).toBeDefined()
    }
  })

  test('disable buttons with enabled=false', async () => {
    props.enabled = false
    const wrapper = mountComponent()
    const buttons = wrapper.findAll('.sodar-list-item button')
    expect(buttons.length).toBe(5)
    for (let i = 0; i < buttons.length; i++) {
      expect(buttons[i]?.attributes().disabled).toBeDefined()
    }
  })

  test('open file dir modal on button click', async () => {
    const mockModal = { show: vi.fn() }
    expect(mockModal.show).not.toHaveBeenCalled()
    props.irodsDirModalRef = mockModal
    const wrapper = mountComponent()
    await wrapper.find('.sodar-ss-irods-list-item button').trigger('click')
    expect(mockModal.show).toHaveBeenCalled()
  })

  test('display extra link', async () => {
    props.extraLinks = [ticketLink]
    const wrapper = mountComponent()
    expect(wrapper.find('.sodar-ss-irods-links').exists()).toBe(true)
    const buttons = wrapper.findAll('.sodar-list-item button')
    expect(buttons.length).toBe(6)
    for (let i = 0; i < buttons.length; i++) {
      expect(buttons[i]?.attributes().disabled).not.toBeDefined()
    }
    // Ensure extra link button is present
    expect(wrapper.find('.sodar-irods-ticket-access-1-item').exists()).toBe(true)
  })

  test('display disabled extra link', async () => {
    const link = copy(ticketLink) as AssayShortcutExtraLink
    link.enabled = false
    props.extraLinks = [link]
    const wrapper = mountComponent()
    expect(wrapper.find('.sodar-ss-irods-links').exists()).toBe(true)
    const btn = wrapper.find('.sodar-irods-ticket-access-1-item')
    expect(btn.attributes().disabled).not.toBeDefined()
  })

  test('copy iRODS path to clipboard on button click', async () => {
    props.notifyCb = vi.fn()
    expect(props.notifyCb).not.toHaveBeenCalled()
    const wrapper = mountComponent()
    await wrapper.find('.sodar-ss-irods-copy-item button').trigger('click')
    expect(mockCopy).toHaveBeenCalledWith(props.irodsPath)
    expect(props.notifyCb).toHaveBeenCalledWith(
      IRODS_PATH_COPY_MSG, VARIANT_INFO)
  })

  test('copy WebDAV URL to clipboard on button click', async () => {
    props.notifyCb = vi.fn()
    expect(props.notifyCb).not.toHaveBeenCalled()
    const wrapper = mountComponent()
    await wrapper.find('.sodar-irods-copy-dav-item button').trigger('click')
    expect(mockCopy).toHaveBeenCalledWith(
      props.irodsWebdavUrl + props.irodsPath)
    expect(props.notifyCb).toHaveBeenCalledWith(
      WEBDAV_URL_COPY_MSG, VARIANT_INFO)
  })

  test('disable ManGO button with mangoEnable=false', async () => {
    props.mangoEnable = false
    const wrapper = mountComponent()
    expect(wrapper.find('.sodar-irods-mango-item button').attributes().disabled).toBeDefined()
    expect(wrapper.find('.sodar-irods-mango-item a').classes('disabled')).toBeDefined()
  })
})

