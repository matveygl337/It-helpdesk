const journal = document.getElementById('requests');
if (journal) {
  let edited = false;
  journal.addEventListener('change', () => { edited = true; });
  async function refresh() {
    if (edited || journal.contains(document.activeElement)) return;
    try {
      const response = await fetch('/journal' + location.search);
      if (response.status === 401) { location.href = '/login'; return; }
      if (!response.ok) throw Error('Нет связи');
      const html = await response.text();
      if (edited || journal.contains(document.activeElement)) return;
      journal.innerHTML = html;
      const counts = document.getElementById('counts').dataset;
      document.getElementById('newCount').textContent = counts.new;
      document.getElementById('workCount').textContent = counts.work;
      document.getElementById('doneCount').textContent = counts.done;
      document.getElementById('syncText').textContent = 'Обновлено: ' + new Date().toLocaleTimeString('ru-RU');
    } catch (error) {
      document.getElementById('syncText').textContent = 'Нет связи';
    }
  }
  document.getElementById('refresh').onclick = () => {
    if (edited && !confirm('Отменить несохранённые изменения?')) return;
    edited = false;
    refresh();
  };
  setInterval(refresh, 3000);
}
