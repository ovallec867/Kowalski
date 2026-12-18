'use strict'

;(() => {
  const priorities = ['Urgente', 'Alta', 'Media', 'Baja']
  const statuses = ['Pendiente', 'En progreso', 'En espera', 'Completada', 'Cancelada']
  const repeats = ['Nunca', 'Diaria', 'Semanal', 'Mensual']

  function dialog(kind, heading, symbol, content) {
    const box = document.createElement('dialog')
    box.className = 'task-dialog ' + kind
    box.setAttribute('aria-labelledby', kind + '-heading')
    box.innerHTML = `
      <div class="te-head">
        <i>${icon(symbol)}</i>
        <h2 id="${kind}-heading">${esc(heading)}</h2>
        <button type="button" class="te-close" aria-label="Cerrar">${icon('x')}</button>
      </div>
      ${content}`
    document.body.append(box)
    box.querySelector('.te-close').onclick = () => box.close()
    box.oncancel = e => { if (box.hasAttribute('aria-busy')) e.preventDefault() }
    box.onclose = () => box.remove()
    return box
  }

  function message(box, text = '') {
    const output = box.querySelector('.te-message')
    output.textContent = text
    output.hidden = !text
  }

  // The global toast is behind a modal. Keep failures next to the active controls.
  async function commit(box, op, task, changes = {}) {
    if (box.hasAttribute('aria-busy')) return false
    message(box)
    box.setAttribute('aria-busy', 'true')
    const focus = document.activeElement
    const controls = box.querySelectorAll('button:enabled,input:enabled,select:enabled,textarea:enabled')
    controls.forEach(el => { el.disabled = true })
    try {
      if (await taskAction(op, task, changes)) return true
      const notice = document.querySelector('#toast')
      message(box, notice && !notice.hidden ? notice.textContent : 'No se guardaron los cambios.')
    } catch (error) {
      fail(error)
      message(box, error.message)
    } finally {
      controls.forEach(el => { el.disabled = false })
      box.removeAttribute('aria-busy')
      if (box.contains(focus)) focus.focus({preventScroll:true})
    }
    return false
  }

  const feedback = '<div class="te-message" role="alert" hidden></div>'
  function select(name, label, values, current) {
    return `<label>${label}<select name="${name}">${values.map(v =>
      `<option${v === current ? ' selected' : ''}>${esc(v)}</option>`).join('')}</select></label>`
  }

  function tagField(form, initial) {
    const input = form.querySelector('[name=tags]')
    const list = form.querySelector('.te-tags')
    const tags = [...initial]
    function draw() {
      list.replaceChildren()
      tags.forEach((tag, i) => {
        const chip = document.createElement('button')
        chip.type = 'button'
        chip.setAttribute('aria-label', 'Quitar etiqueta ' + tag)
        chip.innerHTML = `<span>${esc(tag)}</span>${icon('x')}`
        chip.onclick = () => {
          tags.splice(i, 1)
          draw()
          input.focus()
        }
        list.append(chip)
      })
    }
    function add() {
      if (!input.value) return true
      const next = new Set([...tags, ...input.value.split(',').map(s => s.trim()).filter(Boolean)])
      input.setCustomValidity(next.size > 50 ? 'Puedes añadir hasta 50 etiquetas.'
        : [...next].some(tag => [...tag].length > 80) ? 'Cada etiqueta admite hasta 80 caracteres.' : '')
      if (!input.reportValidity()) return false
      tags.splice(0, tags.length, ...next)
      input.value = ''
      draw()
      return true
    }
    input.oninput = () => input.setCustomValidity('')
    input.onkeydown = e => {
      if (!e.isComposing && (e.key === ',' || e.key === 'Enter')) {
        e.preventDefault()
        add()
      }
    }
    input.onchange = add
    draw()
    return () => add() ? tags : null
  }

  function subtaskField(form, initial) {
    const list = form.querySelector('.te-subs')
    const input = form.querySelector('[name=newSubtask]')
    const add = form.querySelector('.te-add')
    function numberRows() {
      for (const [i, row] of [...list.children].entries()) {
        row.querySelector('[type=checkbox]').setAttribute('aria-label', 'Completar subtarea ' + (i + 1))
        row.querySelector('[type=text]').setAttribute('aria-label', 'Subtarea ' + (i + 1))
        row.querySelector('button').setAttribute('aria-label', 'Quitar subtarea ' + (i + 1))
      }
      input.disabled = add.disabled = list.childElementCount >= 200
      form.querySelector('.te-count').textContent = list.childElementCount
        ? list.querySelectorAll(':checked').length + ' de ' + list.childElementCount : ''
    }
    function append({text, done}) {
      const row = document.createElement('div')
      row.className = 'te-sub'
      row.innerHTML = `<input type="checkbox" ${done ? 'checked' : ''}>
        <input type="text" maxlength="500" required pattern=".*\\S.*" value="${esc(text)}">
        <button type="button" title="Quitar subtarea">${icon('x')}</button>`
      row.querySelector('button').onclick = () => {
        const next = row.nextElementSibling || row.previousElementSibling
        row.remove()
        numberRows()
        const target = next?.querySelector('[type=text]') || input
        target.focus()
      }
      list.append(row)
    }
    function addPending() {
      const text = input.value.trim()
      if (text && list.childElementCount < 200) {
        append({text, done:false})
        input.value = ''
        numberRows()
        if (input.disabled) list.lastElementChild.querySelector('[type=text]').focus()
      }
    }
    add.onclick = () => { addPending(); input.focus() }
    input.onkeydown = e => {
      if (e.key === 'Enter' && !e.isComposing) {
        e.preventDefault()
        addPending()
      }
    }
    list.onchange = numberRows
    initial.forEach(append)
    numberRows()
    return () => {
      addPending()
      return Array.from(list.children, row => ({
        text: row.querySelector('[type=text]').value.trim(),
        done: row.querySelector('[type=checkbox]').checked
      }))
    }
  }

  window.openTaskEditor = function openTaskEditor(task = null, quick = false, prefill = {}) {
    const draft = {priority:'Media', status:'Pendiente', repeat:'Nunca', ...prefill, ...task}
    const value = key => esc(draft[key] ?? '')
    const projects = [...new Set(data.tasks.map(t => t.project).filter(Boolean))]
      .sort((a, b) => a.localeCompare(b, 'es'))
    const heading = task ? 'Editar tarea' : quick ? 'Tarea rápida' : 'Nueva tarea'
    const box = dialog('task-editor', heading, task ? 'pencil-line' : 'list-plus', `
      <form autocomplete="off">
        <div class="te-body">
          <label class="te-name">Título
            <input name="text" autofocus required pattern=".*\\S.*" maxlength="2000"
              value="${value('text')}" placeholder="¿Qué quieres hacer?">
          </label>
          <label class="te-more">Descripción
            <textarea name="description" rows="2" maxlength="12000" placeholder="Contexto, notas o enlaces…"></textarea>
          </label>
          <div class="te-grid">
            <label class="te-more">Inicio<input type="date" name="start" value="${value('start')}"></label>
            <label>Vencimiento<input type="date" name="due" value="${value('due')}"></label>
            <label>Hora<input type="time" name="time" value="${value('time')}"></label>
            ${select('priority', 'Prioridad', priorities, draft.priority)}
            <div class="te-more">${select('status', 'Estado', statuses, draft.status)}</div>
            <label class="te-more">Proyecto
              <input name="project" maxlength="160" list="te-projects" placeholder="Sin proyecto" value="${value('project')}">
              <datalist id="te-projects">${projects.map(p => `<option value="${esc(p)}"></option>`).join('')}</datalist>
            </label>
          </div>
          <div class="te-more te-grid">
            <label class="te-span">Recordatorio
              <input type="datetime-local" name="reminder" value="${value('reminder')}">
            </label>
            ${select('repeat', 'Repetición', repeats, draft.repeat)}
          </div>
          <div class="te-more">
            <label>Etiquetas<input name="tags" maxlength="4050" placeholder="Separa las etiquetas con comas"></label>
            <div class="te-tags"></div>
          </div>
          <div class="te-more te-checklist">
            <h3>Subtareas <small class="te-count" aria-live="polite"></small></h3>
            <div class="te-subs"></div>
            <div class="te-sub">
              <input name="newSubtask" aria-label="Nueva subtarea" maxlength="500" placeholder="Añadir una subtarea">
              <button type="button" class="te-add" aria-label="Añadir subtarea">${icon('plus')}</button>
            </div>
          </div>
        </div>
        ${feedback}
        <div class="te-actions">
          <button type="button" class="te-expand">${icon('sliders-horizontal')} Más opciones</button>
          <button type="button" class="te-cancel">Cancelar</button>
          <button type="submit" class="primary">${task ? 'Guardar cambios' : 'Crear tarea'}</button>
        </div>
      </form>`)
    const form = box.querySelector('form')
    const fields = form.elements
    fields.description.value = draft.description || ''
    const expand = form.querySelector('.te-expand')
    const readTags = tagField(form, draft.tags || [])
    const readSubs = subtaskField(form, draft.subtasks || [])
    const showFull = () => {
      box.classList.remove('te-quick')
      expand.hidden = true
      if (!task) box.querySelector('h2').textContent = 'Nueva tarea'
    }
    if (quick) box.classList.add('te-quick')
    else showFull()
    expand.onclick = () => {
      showFull()
      fields.description.focus()
    }
    form.querySelector('.te-cancel').onclick = () => box.close()
    form.oninput = () => {
      fields.due.setCustomValidity('')
      message(box)
    }
    form.addEventListener('invalid', e => {
      if (e.target.closest('.te-more')) showFull()
    }, true)
    form.onsubmit = async e => {
      e.preventDefault()
      const tags = readTags()
      if (!tags) return
      if (fields.start.value && fields.due.value && fields.start.value > fields.due.value) {
        showFull()
        fields.due.setCustomValidity('El vencimiento debe ser igual o posterior al inicio.')
        fields.due.reportValidity()
        return
      }
      const changes = {tags, subtasks:readSubs(), description:fields.description.value}
      for (const key of ['text','start','due','time','priority','status','project','reminder','repeat']) {
        changes[key] = fields.namedItem(key).value.trim()
      }
      if (await commit(box, task ? 'update' : 'create', task, changes)) box.close()
    }
    box.showModal()
  }

  function dateLabel(value) {
    if (!value) return ''
    const day = value.length === 10
    const date = new Date(day ? value + 'T12:00' : value)
    if (Number.isNaN(date.getTime())) return value
    return date.toLocaleString('es', {dateStyle:'medium', timeStyle:day ? undefined : 'short'})
  }

  function meta(label, value, symbol) {
    return value ? `<dt>${icon(symbol)}${label}</dt><dd>${esc(value)}</dd>` : ''
  }

  window.openTaskDetails = function openTaskDetails(task) {
    let subs = task.subtasks || []
    const completed = () => subs.filter(s => s.done).length
    const box = dialog('task-details', 'Detalle de tarea', 'list-checks', `
      <div class="te-body">
        <div class="te-flags">
          <span>${esc(task.status)}</span>
          <span class="te-priority te-p${priorities.indexOf(task.priority)}">${esc(task.priority)}</span>
          ${task.archived ? '<span>Archivada</span>' : ''}
        </div>
        <h3 class="te-title">${esc(task.text)}</h3>
        ${task.description ? `<p class="te-description">${esc(task.description)}</p>` : ''}
        <div class="te-tags">${(task.tags || []).map(tag => `<span>${esc(tag)}</span>`).join('')}</div>
        <dl>
          ${meta('Proyecto', task.project || 'Sin proyecto', 'folder')}
          ${meta('Inicio', dateLabel(task.start), 'calendar-days')}
          ${meta('Vencimiento', dateLabel(task.due) || 'Sin fecha', 'calendar-check')}
          ${meta('Hora', task.time, 'clock')}
          ${meta('Recordatorio', dateLabel(task.reminder), 'bell')}
          ${meta('Repetición', task.repeat, 'refresh-cw')}
        </dl>
        ${subs.length ? `<div class="te-checklist">
          <h3>Subtareas <small class="te-count" aria-live="polite">${completed()} de ${subs.length}</small></h3>
          <progress aria-label="Subtareas completadas" value="${completed()}" max="${subs.length}"></progress>
          ${subs.map((sub, index) => `<label class="te-sub">
            <input type="checkbox" data-sub-index="${index}" ${sub.done ? 'checked' : ''}>
            <span>${esc(sub.text)}</span>
          </label>`).join('')}
        </div>` : ''}
        <dl class="te-dates">
          ${meta('Creada', dateLabel(task.created), 'clock')}
          ${meta('Completada', dateLabel(task.completed), 'circle-check')}
        </dl>
      </div>
      ${feedback}
      <div class="te-options">
        <button type="button" data-op="duplicate">${icon('copy')}Duplicar</button>
        <button type="button" data-op="${task.archived ? 'restore' : 'archive'}">
          ${task.archived ? icon('rotate-ccw')+'Restaurar' : icon('archive')+'Archivar'}
        </button>
        <button type="button" data-op="delete">${icon('trash-2')}Eliminar</button>
      </div>
      <div class="te-actions">
        <button type="button" class="secondary" data-op="edit">${icon('pencil-line')}Editar</button>
        <button type="button" class="primary" data-op="toggle">
          ${task.done ? icon('rotate-ccw')+'Reabrir' : icon('check')+'Completar'}
        </button>
      </div>`)
    box.onclick = async e => {
      const op = e.target.closest('button')?.dataset.op
      if (!op) return
      if (op === 'edit') {
        box.close()
        window.openTaskEditor(task)
        return
      }
      const success = op === 'toggle'
        ? await commit(box, 'update', task, {status:task.done ? 'Pendiente' : 'Completada'})
        : await commit(box, op, task)
      if (success) box.close()
    }
    box.onchange = async e => {
      const el = e.target
      if (!el.hasAttribute('data-sub-index')) return
      const index = Number(el.dataset.subIndex)
      const subtasks = subs.map((s, i) => ({text:s.text, done:i === index ? el.checked : s.done}))
      if (await commit(box, 'update', task, {subtasks})) {
        task = data.tasks.find(t => t.id === task.id)
        if (!task) { box.close(); return }
        subs = task.subtasks
        box.querySelector('progress').value = completed()
        box.querySelector('.te-count').textContent = completed() + ' de ' + subs.length
      } else el.checked = !el.checked
      el.focus({preventScroll:true})
    }
    box.showModal()
  }
})()
