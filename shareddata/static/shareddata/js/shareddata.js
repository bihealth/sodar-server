let updateDataSetStatus = function (statusUrl, dataSetUuids) {
  $.ajax({
    url: statusUrl,
    method: 'GET',
  }).done(function (data) {
    for (let u of dataSetUuids) {
      let s = data['data_sets'][u]
      let row = $('#sodar-sd-table').find(`[data-set-uuid='${u}']`)
      let dateCell = row.find('.sodar-sd-list-td-date')
      let statusCell = row.find('.sodar-sd-list-td-status')
      let dd = row.find('.sodar-sd-set-dropdown button')
      if (s.valid_status !== statusCell.text()) {
        let c = 'sodar-sd-list-td-status '
        if (s.valid_status === 'FAILED') {
          c += 'bg-danger text-white'
          dd.removeAttr('disabled')
        } else if (s.valid_status === 'CREATED') {
          c += 'bg-secondary text-white'
          dd.removeAttr('disabled')
        } else if (s.valid_status === 'VALIDATED') {
          c += 'bg-success text-white'
          dd.removeAttr('disabled')
        } else if (s.valid_status === 'VALIDATING') {
          c += 'bg-warning'
          dd.attr('disabled', 'disabled')
        }
        statusCell.text(s.valid_status).removeClass().addClass(c)
        if (['FAILED', 'VALIDATED'].includes(s.valid_status)) {
          if (s.date_validate !== '') {
            dateCell.text(s.date_validate).removeClass('text-muted')
          } else {
            dateCell.text('N/A').addClass('text-muted')
          }
        }
      }
    }
  })
}

$(document).ready(function () {
  let listTable = $('#sodar-sd-table')
  let statusUrl = listTable.attr('data-status-url')
  let dataSetUuids = []
  $('.sodar-sd-list-row').each(function () {
    dataSetUuids.push($(this).attr('data-set-uuid'))
  })

  updateDataSetStatus(statusUrl, dataSetUuids)
  let statusInterval = parseInt(listTable.attr(
    'data-status-interval')) * 1000
  // Poll and update data sets
  if (statusInterval) {
    setInterval(function () {
      updateDataSetStatus(statusUrl, dataSetUuids)
    }, statusInterval)
  }
})
