(() => {
  const el = id => document.getElementById(id);
  const dialog = el('friend-dialog'), feed = el('chat-feed'), log = el('chat-log');
  const form = el('chat-form'), note = el('chat-note'), older = el('older');
  const input = form.elements.body, submit = form.querySelector('button');
  let current;
  el('copy-code').onclick = async event => {
    const code = el('my-code').textContent;
    try {
      await navigator.clipboard.writeText(code);
      event.target.textContent = '已複製';
    } catch { window.prompt('請複製好友代碼', code); }
  };
  const badges = document.querySelectorAll('[data-presence]');
  const rowsByPerson = new Map(Array.from(document.querySelectorAll('[data-person]'),
    btn => [Number(btn.dataset.person), btn.closest('.contact-row')]));
  let revision = 0;
  function reorder(order) {
    let next = document.querySelector('.contact-row');
    for (const id of order) {
      const row = rowsByPerson.get(id);
      if (!row || !next) continue;
      if (row !== next) next.before(row);
      next = row.nextElementSibling;
    }
  }
  async function presence() {
    if (document.hidden || !badges.length) return;
    try {
      const request = ++revision;
      const response = await fetch(dialog.dataset.status);
      if (!response.ok || response.redirected) throw Error();
      const {online, order} = await response.json();
      if (request !== revision) return;
      if (order) reorder(order);
      badges.forEach(b => {
        const active = online.includes(Number(b.dataset.presence));
        b.className = active ? 'available' : 'away';
        b.textContent = active ? '線上' : '離線';
      });
    } catch { badges.forEach(b => { b.className = ''; b.textContent = '狀態未知'; }); }
  }
  setInterval(presence, 10000);
  document.addEventListener('visibilitychange', presence);
  dialog.addEventListener('close', presence);

  function bubble(m) {
    const row = document.createElement('div'), text = document.createElement('span');
    row.style.textAlign = m.mine ? 'right' : 'left';
    text.className = 'd-inline-block rounded px-3 py-2 ' + (m.mine ? 'bg-primary text-white' : 'bg-white text-dark');
    text.style.cssText = 'white-space:pre-wrap;overflow-wrap:anywhere;max-width:85%;text-align:left';
    text.textContent = m.body;
    const time = document.createElement('small');
    time.className = 'd-block text-muted mb-2';
    time.textContent = new Date(m.time).toLocaleString('zh-TW', {dateStyle:'short', timeStyle:'short'});
    row.append(text, time);
    return row;
  }
  async function refresh(chat, previous=false) {
    if (!chat || chat.loading || document.hidden) return;
    chat.loading = true;
    try {
      const cursor = previous ? '?before=' + chat.first : chat.last ? '?after=' + chat.last : '';
      const res = await fetch(chat.url + cursor);
      if (current !== chat) return;
      if (res.redirected || [403,404].includes(res.status)) {
        log.replaceChildren();
        dialog.close();
        alert('登入或好友關係已變更，請重新整理。');
        return;
      }
      if (!res.ok) throw Error();
      const data = await res.json();
      if (current !== chat) return;
      const rows = data.messages.filter(m => !chat.ids.has(m.id));
      const height = feed.scrollHeight;
      const atEnd = height - feed.scrollTop - feed.clientHeight < 50;
      if (previous || !chat.first) older.hidden = !data.more;
      if (rows.length) {
        if (previous || !chat.first) chat.first = rows[0].id;
        rows.forEach(m => chat.ids.add(m.id));
        if (previous) {
          log.prepend(...rows.map(bubble));
          feed.scrollTop += feed.scrollHeight - height;
        } else {
          chat.last = rows[rows.length - 1].id;
          log.append(...rows.map(bubble));
          if (atEnd || chat.scroll) feed.scrollTop = feed.scrollHeight;
          chat.scroll = false;
        }
      }
      if (!previous) {
        const incoming = rows.filter(m => !m.mine).pop();
        if (incoming) chat.unseen = incoming.id;
        if (chat.unseen && !document.hidden && current === chat &&
            feed.scrollHeight - feed.scrollTop - feed.clientHeight < 50) {
          const data = new FormData(form);
          data.delete('body');
          data.set('seen', chat.unseen);
          const ack = await fetch(chat.url, {method:'POST', body:data});
          if (ack.ok && !ack.redirected && (await ack.json()).seen) {
            chat.unseen = null;
            document.dispatchEvent(new CustomEvent('chat-read', {detail:chat.person}));
          }
          if (current !== chat) return;
        }
      }
      note.textContent = chat.error || (chat.first ? '' : '還沒有訊息，打聲招呼吧！');
    } catch { if (current === chat) note.textContent = '讀取失敗，稍後自動重試。'; }
    finally { chat.loading = false; }
  }
  document.querySelectorAll('[data-chat]').forEach(btn => btn.onclick = () => {
    current = {person:btn.dataset.person, url:btn.dataset.chat, ids:new Set(), scroll:true};
    el('chat-name').textContent = btn.dataset.name;
    note.textContent = '載入中…';
    older.hidden = true;
    submit.disabled = false;
    dialog.showModal();
    input.focus();
    refresh(current);
  });
  const requested = new URLSearchParams(location.search).get('chat');
  if (requested) Array.from(document.querySelectorAll('[data-person]'))
    .find(btn => btn.dataset.person === requested)?.click();
  el('close-chat').onclick = () => dialog.close();
  dialog.onclose = () => { current = null; log.replaceChildren(); form.reset(); };
  older.onclick = () => refresh(current, true);
  setInterval(() => refresh(current), 5000);
  form.onsubmit = async event => {
    event.preventDefault();
    const chat = current, body = input.value;
    if (!chat || submit.disabled || !body.trim()) return;
    submit.disabled = true;
    try {
      const res = await fetch(chat.url, {method:'POST', body:new FormData(form)});
      if (current !== chat) return;
      if (res.status !== 201) throw Error();
      if (input.value === body) input.value = '';
      chat.error = '';
      chat.scroll = true;
      revision++;
      reorder([Number(chat.person)]);
      refresh(chat);
    } catch {
      if (current === chat) note.textContent = chat.error = '傳送未確認，請先查看對話再重試。';
    } finally { if (current === chat) submit.disabled = false; }
  };
})();
