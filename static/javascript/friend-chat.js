(() => {
  const el = id => document.getElementById(id);
  const dialog = el('friend-dialog'), feed = el('chat-feed'), log = el('chat-log');
  const form = el('chat-form'), note = el('chat-note'), older = el('older');
  const input = form.elements.body, submit = form.querySelector('button');
  let current;
  const launch = el('quick-chat'), people = el('quick-people'), back = el('chat-back');
  const title = el('chat-name'), heading = title.textContent;
  const english = document.documentElement.lang.startsWith('en');
  const onlineLabel = english ? 'Online' : '上線中';
  const offlineLabel = english ? 'Offline' : '離線';
  const drafts = new Map();
  let unread = new Set(), rosterVersion = 0;
  if (el('copy-code')) el('copy-code').onclick = async event => {
    const code = el('my-code').textContent;
    try {
      await navigator.clipboard.writeText(code);
      event.target.textContent = english ? 'Copied' : '已複製';
    } catch { window.prompt(english ? 'Copy friend code' : '請複製好友代碼', code); }
  };
  const badges = document.querySelectorAll('[data-presence]');
  const rowsByPerson = new Map(Array.from(document.querySelectorAll('[data-person]'),
    btn => [Number(btn.dataset.person), btn.closest('.contact-row')]));
  const filter = el('filter-friends'), onlineOnly = el('online-only');
  function filterFriends() {
    if (!filter) return;
    const query = filter.value.trim().toLowerCase();
    let visible = 0, online = 0;
    for (const row of rowsByPerson.values()) {
      const active = row.querySelector('[data-presence]').classList.contains('available');
      if (active) online++;
      const name = row.querySelector('[data-person]').dataset.name.toLowerCase();
      row.hidden = (onlineOnly.checked && !active) || !name.includes(query);
      if (!row.hidden) visible++;
    }
    el('friend-total').textContent = onlineLabel + ' ' + online + ' / ' + rowsByPerson.size;
    el('no-friends-match').hidden = visible > 0;
  }
  filter?.addEventListener('input', filterFriends);
  onlineOnly?.addEventListener('change', filterFriends);
  filterFriends();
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
    if (document.hidden) return;
    if (dialog.open && !current) loadContacts();
    if (!badges.length) return;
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
        b.textContent = active ? onlineLabel : offlineLabel;
      });
    } catch {
      badges.forEach(b => {
        b.className = '';
        b.textContent = english ? 'Status unknown' : '狀態未知';
      });
    }
    filterFriends();
  }
  setInterval(presence, 10000);
  document.addEventListener('visibilitychange', presence);
  dialog.addEventListener('close', presence);

  function avatar(src) {
    const img = document.createElement('img');
    img.className = 'chat-avatar';
    img.alt = '';
    img.loading = 'lazy';
    img.addEventListener('error', () => { img.src = dialog.dataset.defaultAvatar; }, {once:true});
    img.src = src || dialog.dataset.defaultAvatar;
    return img;
  }

  function groupIcon() {
    const icon = document.createElement('i');
    icon.className = 'fas fa-users mx-2';
    icon.setAttribute('aria-hidden', 'true');
    return icon;
  }
  function bubble(m) {
    const row = document.createElement('div'), text = document.createElement('span');
    row.style.textAlign = m.mine ? 'right' : 'left';
    text.className = 'd-inline-block rounded px-3 py-2 ' + (m.mine ? 'bg-primary text-white' : 'bg-white text-dark');
    text.style.cssText = 'white-space:pre-wrap;overflow-wrap:anywhere;max-width:85%;text-align:left';
    text.textContent = m.body;
    const time = document.createElement('small');
    time.className = 'd-block text-muted mb-2';
    time.textContent = new Date(m.time).toLocaleString(english ? 'en-US' : 'zh-TW', {timeZone:'Asia/Taipei', dateStyle:'short', timeStyle:'short'});
    if (m.mine) {
      row.append(text, time);
    } else {
      const content = document.createElement('div');
      if (current.group) {
        const sender = document.createElement('small');
        sender.className = 'd-block font-weight-bold mb-1';
        sender.textContent = m.sender;
        content.append(sender);
      }
      content.append(text, time);
      row.className = 'incoming-message';
      row.append(current.group ? groupIcon() : avatar(current.avatar), content);
    }
    return row;
  }
  async function refresh(chat, previous=false) {
    if (!dialog.open || !chat || chat.loading || document.hidden) return;
    chat.loading = true;
    try {
      const cursor = previous ? '?before=' + chat.first : chat.last ? '?after=' + chat.last : '';
      const res = await fetch(chat.url + cursor);
      if (!dialog.open || current !== chat) return;
      if (res.redirected || [403,404].includes(res.status)) {
        log.replaceChildren();
        dialog.close();
        alert((english ? 'Session or friendship changed. Please reload.' : '登入或好友關係已變更，請重新整理。'));
        return;
      }
      if (!res.ok) throw Error();
      const data = await res.json();
      if (!dialog.open || current !== chat) return;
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
      if (!previous && !chat.group) {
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
          if (!dialog.open || current !== chat) return;
        }
      }
      note.textContent = chat.error || (chat.first ? '' : (english ? 'No messages yet. Say hello!' : '還沒有訊息，打聲招呼吧！'));
    } catch { if (current === chat) note.textContent = (english ? 'Could not load messages. Retrying…' : '讀取失敗，稍後自動重試。'); }
    finally { chat.loading = false; }
  }
  function resetThread() {
    if (current) drafts.set(current.person, input.value);
    current = null;
    log.replaceChildren();
    form.reset();
    note.textContent = '';
  }
  function showPanel(thread) {
    el('quick-roster').hidden = thread;
    el('quick-thread').hidden = back.hidden = !thread;
    if (!dialog.open) dialog.show();
    launch.setAttribute('aria-expanded', 'true');
    if (el('chat-toast')) el('chat-toast').hidden = true;
  }
  function openThread(btn) {
    resetThread();
    showPanel(true);
    const photo = btn.querySelector('img')?.src || dialog.dataset.defaultAvatar;
    const group = btn.dataset.room;
    current = {group, avatar:photo, person:group ? 'room-' + group : btn.dataset.person, url:btn.dataset.chat, ids:new Set(), scroll:true};
    title.replaceChildren(group ? groupIcon() : avatar(photo), btn.dataset.name);
    note.textContent = (english ? 'Loading…' : '載入中…');
    older.hidden = true;
    submit.disabled = false;
    input.value = drafts.get(current.person) || '';
    input.focus();
    refresh(current);
  }
  function updateUnread() {
    const count = el('quick-unread');
    count.hidden = !unread.size;
    count.textContent = unread.size;
    people.querySelectorAll('button[data-person]').forEach(btn => {
      btn.querySelector('b').hidden = !unread.has(Number(btn.dataset.person));
    });
  }
  document.addEventListener('chat-pending', event => {
    unread = new Set(event.detail);
    updateUnread();
  });
  async function loadContacts() {
    const version = ++rosterVersion;
    try {
      const response = await fetch(dialog.dataset.status + '?contacts=1');
      if (!response.ok || response.redirected) throw Error();
      const {contacts, online, groups = []} = await response.json();
      if (version !== rosterVersion || current || !dialog.open) return;
      const focused = document.activeElement?.dataset.person;
      const buttons = contacts.map(person => {
        const btn = document.createElement('button');
        btn.type = 'button';
        const name = document.createElement('span'), status = document.createElement('small');
        const marker = document.createElement('b');
        marker.textContent = english ? 'New' : '未讀';
        name.textContent = person.name + ' #' + person.id;
        Object.assign(btn.dataset, {person:person.id, name:name.textContent, chat:person.url});
        const active = online.includes(person.id);
        btn.classList.toggle('online', active);
        status.textContent = active ? onlineLabel : offlineLabel;
        btn.append(avatar(person.avatar), name, marker, status);
        btn.onclick = () => openThread(btn);
        return btn;
      });
      const rooms = groups.map(group => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'quick-group';
        Object.assign(btn.dataset, {room:group.id, name:group.name, chat:group.url});
        const name = document.createElement('span'), kind = document.createElement('small');
        name.textContent = group.name;
        kind.textContent = group.classroom ? (english ? 'Class' : '班群') : (english ? 'Group' : '群聊');
        btn.append(groupIcon(), name, kind);
        btn.onclick = () => openThread(btn);
        return btn;
      });
      people.replaceChildren(...rooms, ...buttons);
      if (!rooms.length && !buttons.length) people.textContent = english ? 'Add a friend to start chatting.' : '尚無好友，先新增好友開始聊天。';
      updateUnread();
      if (focused) buttons.find(btn => btn.dataset.person === focused)?.focus({preventScroll:true});
    } catch {
      if (version === rosterVersion && !current) people.textContent = english ? 'Unable to load friends. Retrying…' : '無法載入好友，稍後自動重試。';
    }
  }
  function showRoster() {
    resetThread();
    showPanel(false);
    title.textContent = heading;
    people.textContent = english ? 'Loading…' : '載入中…';
    loadContacts();
    el('close-chat').focus();
  }
  launch.onclick = () => dialog.open ? dialog.close() : showRoster();
  back.onclick = showRoster;
  document.addEventListener('keydown', event => {
    if (dialog.open && event.key === 'Escape') dialog.close();
  });
  document.querySelectorAll('[data-copy-room]').forEach(btn => {
    btn.onclick = async () => {
      try {
        await navigator.clipboard.writeText(btn.dataset.copyRoom);
        btn.textContent = english ? 'Copied' : '已複製';
      } catch { window.prompt(english ? 'Copy class code' : '複製班群代碼', btn.dataset.copyRoom); }
    };
  });
  const groupId = new URLSearchParams(location.search).get('group');
  if (groupId) {
    const target = Array.from(document.querySelectorAll('[data-room]')).find(b => b.dataset.room === groupId);
    if (target) openThread(target);
  }
  document.querySelectorAll('[data-chat]').forEach(btn => btn.onclick = () => openThread(btn));
  const requested = new URLSearchParams(location.search).get('chat');
  if (requested) Array.from(document.querySelectorAll('[data-person]'))
    .find(btn => btn.dataset.person === requested)?.click();
  el('close-chat').onclick = () => dialog.close();
  dialog.onclose = () => {
    if (dialog.open) return;
    rosterVersion++;
    resetThread();
    launch.setAttribute('aria-expanded', 'false');
    launch.focus({preventScroll:true});
  };
  older.onclick = () => refresh(current, true);
  setInterval(() => refresh(current), 5000);
  form.onsubmit = async event => {
    event.preventDefault();
    const chat = current, body = input.value;
    if (!chat || submit.disabled || !body.trim()) return;
    submit.disabled = true;
    try {
      const res = await fetch(chat.url, {method:'POST', body:new FormData(form)});
      if (!dialog.open || current !== chat) return;
      if (res.status !== 201) throw Error();
      if (input.value === body) input.value = '';
      chat.error = '';
      chat.scroll = true;
      revision++;
      if (!chat.group) reorder([Number(chat.person)]);
      refresh(chat);
    } catch {
      if (current === chat) note.textContent = chat.error = (english ? 'Check this conversation before sending again.' : '傳送未確認，請先查看對話再重試。');
    } finally { if (current === chat) submit.disabled = false; }
  };
})();
