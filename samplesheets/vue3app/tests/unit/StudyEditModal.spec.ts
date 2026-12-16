import { nextTick } from 'vue'
import { beforeEach, describe, expect, test, vi } from 'vitest'
import { config, mount, type VueWrapper } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import { createBootstrap } from 'bootstrap-vue-next/plugins/createBootstrap'

import StudyEditModal from '@/components/modals/StudyEditModal.vue'
import { useAppStore } from '@/stores/appStore.ts'
import { useEditStore } from '@/stores/editStore.ts'
import {
  type InvStudyEditRequestMetadata,
  type SodarContext,
  type SodarContextComments,
  type SodarContextStudy
} from '@/types.ts'
import {
  AJAX_RES_OK,
  FORM_CLASS_INVALID,
  SODAR_ISA_STUDY_PLUGIN,
  STUDY_UPDATE_FAIL_PREFIX,
  STUDY_UPDATE_OK_MSG,
  URL_STUDY_UPDATE_PREFIX,
  VARIANT_DANGER,
  VARIANT_SUCCESS,
} from '@/constants.ts'

import { sodarContext } from '../data/sodarContext.ts'
import { STUDY_UUID, TMP_UUID } from '../testConstants.ts'
import { copy } from '../testUtils.ts'

// Test Data -------------------------------------------------------------------

let fetchDetail: string
let fetchStatus: number
const url = URL_STUDY_UPDATE_PREFIX + STUDY_UUID

const defaultMetadata: InvStudyEditRequestMetadata = {
  description: '',
  file_name: 's_small.txt',
  identifier: 's_small',
  public_release_date: '',
  submission_date: '2026-10-15',
  title: 'Small Germline Study',
}
const grantNumComm = 'Study Grant Number'
const studyFundComm = 'Study Funding Agency'
const defaultComments: SodarContextComments = {
  [grantNumComm]: '',
  [studyFundComm]: ''
}

const metaDescUp = 'Updated description'
const metaFileUp = 's_small_update.txt'
const metaIdUp = 'updated_id'
const metaPubDateUp = '2026-02-02'
const metaSubDateUp = '2026-01-01'
const metaTitleUp = 'Updated Title'
const pluginName = 'samplesheets_study_germline'

const metaIdSel = '#sodar-ss-study-input-meta-id'
const metaTitleSel = '#sodar-ss-study-input-meta-title'
const metaFileSel = '#sodar-ss-study-input-meta-file'
const metaDescSel = '#sodar-ss-study-input-meta-desc'
const metaSubDateSel = '#sodar-ss-study-input-meta-sub-date'
const metaPubDateSel = '#sodar-ss-study-input-meta-pub-date'
const commInputSel = '.sodar-ss-isa-comment-input'
const commInsKeySel = '.sodar-ss-isa-comment-insert-key'
const commInsValSel = '.sodar-ss-isa-comment-insert-value'
const commInsBtnSel = '.sodar-ss-isa-comment-insert-btn'
const commDelBtnSel = '.sodar-ss-isa-comment-delete-btn'
const updateBtnSel = '#sodar-ss-study-edit-btn-update'


// Global Setup ----------------------------------------------------------------

config.global.plugins = [createBootstrap()]
const mockNotifyCb = vi.fn()

// Tests -----------------------------------------------------------------------

describe('StudyEditModal.vue', () => {
  async function showModal (): Promise<VueWrapper> {
    // Mock fetch with current return data
    global.fetch = vi.fn(() => Promise.resolve({
      json: () => Promise.resolve(
        { detail: fetchDetail }), status: fetchStatus} as Response)
    )
    // Mount and return
    const wrapper = mount(StudyEditModal)
    wrapper.vm.show(STUDY_UUID)
    await nextTick() // Must wait for all reactive vals to update
    return wrapper
  }

  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
    const appStore = useAppStore()
    appStore.notifyCb = mockNotifyCb
    appStore.sodarContext = copy(sodarContext) as SodarContext
    fetchDetail = AJAX_RES_OK
    fetchStatus = 200
  })

  test('render component', async () => {
    const appStore = useAppStore()
    const sc = appStore.sodarContext!.studies[STUDY_UUID]!
    const wrapper = await showModal()
    expect(wrapper.find('#sodar-ss-study-edit-content').exists()).toBe(true)
    expect(wrapper.find('#sodar-ss-study-edit-table').exists()).toBe(true)
    expect(wrapper.find(metaIdSel).attributes().value).toBe(sc.identifier)
    expect(wrapper.find(metaTitleSel).attributes().value).toBe(sc.title)
    expect(wrapper.find(metaFileSel).attributes().value).toBe(sc.file_name)
    expect(wrapper.find(metaDescSel).attributes().value).toBe(sc.description)
    expect(wrapper.find(
      metaSubDateSel).attributes().value).toBe(sc.submission_date)
    expect(wrapper.find(
      metaPubDateSel).attributes().value).toBe(sc.public_release_date)
    expect(wrapper.find(updateBtnSel).attributes().disabled).not.toBeDefined()
  })

  test('update study metadata', async () => {
    const appStore = useAppStore()
    const editStore = useEditStore()
    const sc = appStore.sodarContext!.studies[STUDY_UUID]!
    expect(editStore.editDataUpdated).toBe(false)

    const wrapper = await showModal()
    expect(fetch).not.toHaveBeenCalled()
    await wrapper.find(metaIdSel).setValue(metaIdUp)
    await wrapper.find(metaTitleSel).setValue(metaTitleUp)
    await wrapper.find(metaFileSel).setValue(metaFileUp)
    await wrapper.find(metaDescSel).setValue(metaDescUp)
    await wrapper.find(metaSubDateSel).setValue(metaSubDateUp)
    await wrapper.find(metaPubDateSel).setValue(metaPubDateUp)
    await wrapper.find('#sodar-ss-study-edit-btn-update').trigger('click')

    const expMeta = {
      description: metaDescUp,
      file_name: metaFileUp,
      identifier: metaIdUp,
      public_release_date: metaPubDateUp,
      submission_date: metaSubDateUp,
      title: metaTitleUp,
    }
    expect(fetch).toHaveBeenCalledWith(
      url, expect.objectContaining({
        body: JSON.stringify({
            study_meta: expMeta,
            comments: defaultComments })}))
    expect(mockNotifyCb).toHaveBeenCalledWith(
      STUDY_UPDATE_OK_MSG, VARIANT_SUCCESS)

    expect(sc.identifier).toBe(metaIdUp)
    expect(sc.title).toBe(metaTitleUp)
    expect(sc.file_name).toBe(metaFileUp)
    expect(sc.description).toBe(metaDescUp)
    expect(sc.submission_date).toBe(metaSubDateUp)
    expect(sc.public_release_date).toBe(metaPubDateUp)
    expect(editStore.editDataUpdated).toBe(true)
  })

  test('update study comments', async () => {
    const appStore = useAppStore()
    const editStore = useEditStore()
    const sc = appStore.sodarContext!.studies[STUDY_UUID]!
    expect(editStore.editDataUpdated).toBe(false)
    expect(editStore.updateCache).toBe(false)

    const wrapper = await showModal()
    const commFields = wrapper.findAll(commInputSel)
    await commFields![0]!.setValue('123')
    await commFields![1]!.setValue('Agency')
    await wrapper.find('#sodar-ss-study-edit-btn-update').trigger('click')

    const expComments = {
      [grantNumComm]: '123',
      [studyFundComm]: 'Agency'
    }
    expect(fetch).toHaveBeenCalledWith(
      url, expect.objectContaining({
        body: JSON.stringify({
            study_meta: defaultMetadata,
            comments: expComments })}))
    expect(mockNotifyCb).toHaveBeenCalledWith(
      STUDY_UPDATE_OK_MSG, VARIANT_SUCCESS)

    expect(sc.comments![grantNumComm]).toBe('123')
    expect(sc.comments![studyFundComm]).toBe('Agency')
    expect(editStore.editDataUpdated).toBe(true)
    expect(editStore.updateCache).toBe(false) // Should be unchanged
  })

  test('update study comments with plugin name inserted', async () => {
    const editStore = useEditStore()
    expect(editStore.updateCache).toBe(false)

    const wrapper = await showModal()
    await wrapper.find(commInsKeySel).setValue(SODAR_ISA_STUDY_PLUGIN)
    await wrapper.find(commInsValSel).setValue(pluginName)
    await wrapper.find(commInsBtnSel).trigger('click')
    await wrapper.find('#sodar-ss-study-edit-btn-update').trigger('click')

    expect(fetch).toHaveBeenCalled()
    expect(mockNotifyCb).toHaveBeenCalledWith(
      STUDY_UPDATE_OK_MSG, VARIANT_SUCCESS)
    expect(editStore.updateCache).toBe(true) // Should be updated
  })

  test('update study comments with plugin name deleted', async () => {
    const appStore = useAppStore()
    const editStore = useEditStore()
    const sc = appStore.sodarContext!.studies[STUDY_UUID]!
    sc.comments![SODAR_ISA_STUDY_PLUGIN] = pluginName
    expect(editStore.updateCache).toBe(false)

    const wrapper = await showModal()
    await wrapper.findAll(commDelBtnSel)![2]!.trigger('click')
    await wrapper.find('#sodar-ss-study-edit-btn-update').trigger('click')

    expect(fetch).toHaveBeenCalled()
    expect(mockNotifyCb).toHaveBeenCalledWith(
      STUDY_UPDATE_OK_MSG, VARIANT_SUCCESS)
    expect(editStore.updateCache).toBe(true) // Should be updated
  })

  test('update study comments with plugin name changed', async () => {
    const appStore = useAppStore()
    const editStore = useEditStore()
    const sc = appStore.sodarContext!.studies[STUDY_UUID]!
    sc.comments![SODAR_ISA_STUDY_PLUGIN] = pluginName
    expect(editStore.updateCache).toBe(false)

    const wrapper = await showModal()
    await wrapper.findAll(commInputSel)![2]!.setValue('updated_plugin_name')
    await wrapper.find('#sodar-ss-study-edit-btn-update').trigger('click')

    expect(fetch).toHaveBeenCalled()
    expect(mockNotifyCb).toHaveBeenCalledWith(
      STUDY_UPDATE_OK_MSG, VARIANT_SUCCESS)
    expect(editStore.updateCache).toBe(true) // Should be updated
  })

  test('update study comments with plugin name unchanged', async () => {
    const appStore = useAppStore()
    const editStore = useEditStore()
    const sc = appStore.sodarContext!.studies[STUDY_UUID]!
    sc.comments![SODAR_ISA_STUDY_PLUGIN] = pluginName
    expect(editStore.updateCache).toBe(false)

    const wrapper = await showModal()
    await wrapper.find('#sodar-ss-study-edit-btn-update').trigger('click')

    expect(fetch).toHaveBeenCalled()
    expect(mockNotifyCb).toHaveBeenCalledWith(
      STUDY_UPDATE_OK_MSG, VARIANT_SUCCESS)
    expect(editStore.updateCache).toBe(false) // Should be unchanged
  })

  test('handle failed update', async () => {
    // Suppress logging as error message is expected
    vi.spyOn(console, 'error').mockImplementation(() => undefined)

    const appStore = useAppStore()
    const editStore = useEditStore()
    const sc = appStore.sodarContext!.studies[STUDY_UUID]!
    const og = sodarContext.studies[STUDY_UUID]! // Original unaltered data
    fetchDetail = 'Error'
    fetchStatus = 400

    const wrapper = await showModal()
    await wrapper.find(metaIdSel).setValue(metaIdUp)
    await wrapper.find(metaTitleSel).setValue(metaTitleUp)
    await wrapper.find(metaFileSel).setValue(metaFileUp)
    await wrapper.find(metaDescSel).setValue(metaDescUp)
    await wrapper.find('#sodar-ss-study-edit-btn-update').trigger('click')

    expect(fetch).toHaveBeenCalled()
    expect(mockNotifyCb).toHaveBeenCalledWith(
      STUDY_UPDATE_FAIL_PREFIX + 'Error', VARIANT_DANGER)

    // Original values should be retained
    expect(sc.identifier).toBe(og.identifier)
    expect(sc.title).toBe(og.title)
    expect(sc.file_name).toBe(og.file_name)
    expect(sc.description).toBe(og.description)
    expect(sc.submission_date).toBe(og.submission_date)
    expect(sc.public_release_date).toBe(og.public_release_date)
    expect(editStore.editDataUpdated).toBe(false)
  })

  test('cancel study property update', async () => {
    const appStore = useAppStore()
    const editStore = useEditStore()
    const sc = appStore.sodarContext!.studies[STUDY_UUID]!
    const og = sodarContext.studies[STUDY_UUID]!

    const wrapper = await showModal()
    await wrapper.find(metaIdSel).setValue(metaIdUp)
    await wrapper.find(metaTitleSel).setValue(metaTitleUp)
    await wrapper.find(metaFileSel).setValue(metaFileUp)
    await wrapper.find(metaDescSel).setValue(metaDescUp)
    await wrapper.find(metaSubDateSel).setValue(metaSubDateUp)
    await wrapper.find(metaPubDateSel).setValue(metaPubDateUp)
    await wrapper.find('#sodar-ss-study-edit-btn-cancel').trigger('click')

    expect(fetch).not.toHaveBeenCalled()
    expect(sc.identifier).toBe(og.identifier)
    expect(sc.title).toBe(og.title)
    expect(sc.file_name).toBe(og.file_name)
    expect(sc.description).toBe(og.description)
    expect(sc.submission_date).toBe(og.submission_date)
    expect(sc.public_release_date).toBe(og.public_release_date)
    expect(editStore.editDataUpdated).toBe(false)
  })

  test('input valid identifier', async () => {
    const wrapper = await showModal()
    const input = wrapper.find(metaIdSel)
    await input.setValue('new_identifier')
    expect(input.classes()).not.toContain(FORM_CLASS_INVALID)
    expect(wrapper.find(updateBtnSel).attributes().disabled).not.toBeDefined()
  })

  test('input empty identifier', async () => {
    const wrapper = await showModal()
    const input = wrapper.find(metaIdSel)
    await input.setValue('')
    expect(wrapper.find(updateBtnSel).attributes().disabled).toBeDefined()
  })

  test('input duplicate identifier', async () => {
    const appStore = useAppStore()
    const study = copy(
      appStore.sodarContext!.studies[STUDY_UUID]!) as SodarContextStudy
    study.identifier = metaIdUp
    appStore.sodarContext!.studies[TMP_UUID] = study

    const wrapper = await showModal()
    const input = wrapper.find(metaIdSel)
    await input.setValue(metaIdUp)
    expect(input.classes()).toContain(FORM_CLASS_INVALID)
    expect(wrapper.find(updateBtnSel).attributes().disabled).toBeDefined()
  })

  test('input valid file name', async () => {
    const wrapper = await showModal()
    const input = wrapper.find(metaFileSel)
    await input.setValue('s_new_name.txt')
    expect(input.classes()).not.toContain(FORM_CLASS_INVALID)
    expect(wrapper.find(updateBtnSel).attributes().disabled).not.toBeDefined()
  })

  test('input file name with invalid prefix', async () => {
    const wrapper = await showModal()
    const input = wrapper.find(metaFileSel)
    await input.setValue('a_new_name.txt') // Not starting with "s_"
    expect(input.classes()).toContain(FORM_CLASS_INVALID)
    expect(wrapper.find(updateBtnSel).attributes().disabled).toBeDefined()
  })

  test('input file name with invalid suffix', async () => {
    const wrapper = await showModal()
    const input = wrapper.find(metaFileSel)
    await input.setValue('s_new_name.tsv') // Not ending with ".txt"
    expect(input.classes()).toContain(FORM_CLASS_INVALID)
    expect(wrapper.find(updateBtnSel).attributes().disabled).toBeDefined()
  })

  test('input empty file name', async () => {
    const wrapper = await showModal()
    const input = wrapper.find(metaFileSel)
    await input.setValue('')
    expect(wrapper.find(updateBtnSel).attributes().disabled).toBeDefined()
  })

  test('input file name with whitespace', async () => {
    const wrapper = await showModal()
    const input = wrapper.find(metaFileSel)
    await input.setValue('s_new name.txt')
    expect(input.classes()).toContain(FORM_CLASS_INVALID)
    expect(wrapper.find(updateBtnSel).attributes().disabled).toBeDefined()
  })

  test('input file name with disallowed characters', async () => {
    const wrapper = await showModal()
    const input = wrapper.find(metaFileSel)
    await input.setValue('s_(new)_name.txt')
    expect(input.classes()).toContain(FORM_CLASS_INVALID)
    expect(wrapper.find(updateBtnSel).attributes().disabled).toBeDefined()
  })

  test('input valid submission date', async () => {
    const wrapper = await showModal()
    const input = wrapper.find(metaSubDateSel)
    await input.setValue('1900-01-01')
    expect(input.classes()).not.toContain(FORM_CLASS_INVALID)
    expect(wrapper.find(updateBtnSel).attributes().disabled).not.toBeDefined()
  })

  test('input empty submission date', async () => {
    const wrapper = await showModal()
    const input = wrapper.find(metaSubDateSel)
    await input.setValue('')
    expect(input.classes()).not.toContain(FORM_CLASS_INVALID)
    expect(wrapper.find(updateBtnSel).attributes().disabled).not.toBeDefined()
  })

  test('input invalid submission date', async () => {
    const wrapper = await showModal()
    const input = wrapper.find(metaSubDateSel)
    await input.setValue('123-5-99')
    expect(input.classes()).toContain(FORM_CLASS_INVALID)
    expect(wrapper.find(updateBtnSel).attributes().disabled).toBeDefined()
  })

  test('input valid public release date', async () => {
    const wrapper = await showModal()
    const input = wrapper.find(metaPubDateSel)
    await input.setValue('1900-01-01')
    expect(input.classes()).not.toContain(FORM_CLASS_INVALID)
    expect(wrapper.find(updateBtnSel).attributes().disabled).not.toBeDefined()
  })

  test('input empty public release date', async () => {
    const wrapper = await showModal()
    const input = wrapper.find(metaPubDateSel)
    await input.setValue('')
    expect(input.classes()).not.toContain(FORM_CLASS_INVALID)
    expect(wrapper.find(updateBtnSel).attributes().disabled).not.toBeDefined()
  })

  test('input invalid public release date', async () => {
    const wrapper = await showModal()
    const input = wrapper.find(metaPubDateSel)
    await input.setValue('123-5-99')
    expect(input.classes()).toContain(FORM_CLASS_INVALID)
    expect(wrapper.find(updateBtnSel).attributes().disabled).toBeDefined()
  })

  test('input duplicate file name', async () => {
    const appStore = useAppStore()
    const study = copy(
      appStore.sodarContext!.studies[STUDY_UUID]!) as SodarContextStudy
    study.file_name = metaFileUp
    appStore.sodarContext!.studies[TMP_UUID] = study

    const wrapper = await showModal()
    const input = wrapper.find(metaFileSel)
    await input.setValue(metaFileUp)
    expect(input.classes()).toContain(FORM_CLASS_INVALID)
    expect(wrapper.find(updateBtnSel).attributes().disabled).toBeDefined()
  })
})
