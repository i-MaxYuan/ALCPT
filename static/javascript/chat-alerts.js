(() => {
  const toast = document.getElementById('chat-toast');
  const count = document.getElementById('chat-count');
  const base = toast.href;
  let pending = [], busy = false, timer;
  function display() {
    document.dispatchEvent(new CustomEvent('chat-pending', {detail: pending.map(a => a.sender)}));
    if (count) {
      count.hidden = !pending.length;
      count.textContent = pending.length;
    }
    document.querySelectorAll('.contact-row [data-person]').forEach(btn => {
      btn.querySelector('[data-new]').hidden = !pending.some(a => a.sender === Number(btn.dataset.person));
    });
    if (!pending.some(a => a.sender === Number(toast.dataset.sender))) toast.hidden = true;
  }
  async function poll() {
    if (document.hidden || busy) return;
    busy = true;
    try {
      const res = await fetch(toast.dataset.feed);
      if (!res.ok || res.redirected) return;
      const {alerts} = await res.json();
      const fresh = alerts.find(a => !pending.some(p => p.sender === a.sender));
      pending = alerts;
      display();
      if (!fresh || document.querySelector('dialog[open]')) return;
      const key = 'chat-notice-' + fresh.sender;
      if (sessionStorage.getItem(key) === String(fresh.id)) return;
      sessionStorage.setItem(key, fresh.id);
      toast.dataset.sender = fresh.sender;
      toast.href = base + '?chat=' + fresh.sender;
      toast.textContent = document.documentElement.lang.startsWith('en')
        ? fresh.name + ' sent a message · View chat'
        : fresh.name + ' 傳來新訊息 · 查看對話';
      toast.hidden = false;
      clearTimeout(timer);
      timer = setTimeout(() => { toast.hidden = true; }, 8500);
    } catch { /* Retry on the next poll. */ }
    finally { busy = false; }
  }
  document.addEventListener('chat-read', e => {
    pending = pending.filter(a => a.sender !== Number(e.detail));
    display();
  });
  document.addEventListener('visibilitychange', poll);
  setInterval(poll, 15000);
  poll();
})();
