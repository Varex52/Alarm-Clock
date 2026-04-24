document.addEventListener('DOMContentLoaded', () => {

  const toggleSwitch = document.querySelector('#auto-toggle');
  const statusLabel  = document.querySelector('.auto-status');
  const setupBlock   = document.getElementById('auto-setup');
  const dayButtons   = document.querySelectorAll('.day');
  const rangesWrap   = document.getElementById('date-ranges-container');
  const addBtn       = document.getElementById('add-date-range');
  const saveBtn      = document.getElementById('save-auto-settings');


  const setSetupEnabled = on => setupBlock.style.opacity = on ? '1' : '0.5';
  const ukToISO   = uk => { const [d,m,y] = uk.split('/'); return `${y}-${m}-${d}`; };
  const isoToUK   = iso => { const [y,m,d] = iso.split('-'); return `${d}/${m}/${y}`; };
  const todayISO  = () => new Date().toISOString().split('T')[0];


  function handleToggle() {
    const enabled = toggleSwitch.checked;
    statusLabel.textContent = enabled ? 'Automatic alarms on' : 'Turn automatic alarms on';
    setSetupEnabled(enabled);
  }
  toggleSwitch.addEventListener('change', handleToggle);
  handleToggle();


  dayButtons.forEach(btn => btn.addEventListener('click', () => {
    btn.classList.toggle('selected');
  }));


  function buildStaticRange(startIso, endIso) {
    const div = document.createElement('div');
    div.className = 'date-range-item';
    div.innerHTML = `
      <p class="preferences-text">${isoToUK(startIso)} - ${isoToUK(endIso)}</p>
      <div class="range-buttons">
        <button class="range-btn" type="button"><img src="/static/img/edit.png" alt="Edit"></button>
        <button class="range-btn" type="button"><img src="/static/img/delete.png" alt="Delete"></button>
      </div>`;
    div.querySelectorAll('.range-btn')[0].addEventListener('click', () => editRange(div));
    div.querySelectorAll('.range-btn')[1].addEventListener('click', () => div.remove());
    return div;
  }

  function buildEditableRange(startIso = todayISO(), endIso = todayISO()) {
    const div = document.createElement('div');
    div.className = 'date-range-item editing';
    div.innerHTML = `
      <input type="date" class="date-input start" value="${startIso}">
      <span class="dash">-</span>
      <input type="date" class="date-input end" value="${endIso}">
      <div class="range-buttons">
        <button class="range-btn confirm" type="button"><img src="/static/img/confirm.png" alt="Confirm"></button>
        <button class="range-btn cancel" type="button"><img src="/static/img/cancel.png" alt="Cancel"></button>
      </div>`;

    div.querySelector('.confirm').addEventListener('click', () => {
      const s = div.querySelector('.start').value;
      const e = div.querySelector('.end').value;
      if (!s || !e || s > e) { alert('Invalid date range'); return; }
      div.replaceWith(buildStaticRange(s, e));
    });
    div.querySelector('.cancel').addEventListener('click', () => div.remove());
    return div;
  }


  function addDateRange() {
    rangesWrap.appendChild(buildEditableRange());
  }

  function editRange(itemDiv) {
    const [sUK, eUK] = itemDiv.querySelector('p').textContent.split(' - ');
    const editable = buildEditableRange(ukToISO(sUK), ukToISO(eUK));
    itemDiv.replaceWith(editable);
  }

  async function saveAutoAlarmSettings() {
    const payload = {
      active            : toggleSwitch.checked,
      alert_before_event: document.getElementById('alert-before').value,
      snooze_length     : document.getElementById('snooze-length').value,
      buzzer_frequency  : Number(document.getElementById('buzzer-frequency').value),
      days              : Array.from(document.querySelectorAll('.day.selected')).map(b => b.dataset.day),
      excluded_ranges   : Array.from(document.querySelectorAll('.date-range-item:not(.editing)')).map(div => {
        const [sUK, eUK] = div.querySelector('p').textContent.split(' - ');
        return {start: ukToISO(sUK), end: ukToISO(eUK)};
      })
    };

    try {
      const res = await fetch('/api/auto-alarms', {
        method : 'POST',
        headers: {'Content-Type':'application/json'},
        body   : JSON.stringify(payload)
      });
      const json = await res.json();
      alert(json.success ? 'Preferences saved' : 'Save failed');
    } catch (err) {
      console.error(err);
      alert('Network error while saving');
    }
  }


  addBtn.addEventListener('click', addDateRange);
  saveBtn.addEventListener('click', saveAutoAlarmSettings);

  window.addDateRange = addDateRange;
  window.saveAutoAlarmSettings = saveAutoAlarmSettings;
});


