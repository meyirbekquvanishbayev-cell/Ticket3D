'use strict';
let account = null,
  csrf = '',
  clockOffset = 0,
  otpDemo = false,
  payMode = '',
  redeem = false,
  working = false,
  refreshing = false;
const serverNow = () => Date.now() + clockOffset;
async function api(url, method = 'GET', body) {
  const r = await fetch('/api/v1/' + url, {
    method,
    credentials: 'same-origin',
    cache: 'no-store',
    headers: { 'X-CSRFToken': csrf, 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (r.status === 204) return null;
  const data = await r.json().catch(() => null);
  if (!r.ok) {
    const err = new Error(
      data?.detail ||
        (r.status === 403
          ? t('Hisobingizga qayta kiring', 'Войдите снова')
          : t('Amal bajarilmadi. Qayta urinib ko‘ring.', 'Не удалось. Попробуйте ещё раз.')),
    );
    err.status = r.status;
    throw err;
  }
  return data;
}
const safeText = (s) => esc(String(s ?? '').replace(/[\r\n]+/g, ' '));
function loadEvents(data) {
  catalogue.length = 0;
  for (const item of data.events) {
    const slots = item.slots,
      m = item.meta || {},
      pk = item.pk,
      id = item.id;
    const prices = Object.values(slots).flatMap((s) => s.places.filter((p) => !p[3]).map((p) => p[2] / 100));
    if (!prices.length) continue;
    const e = {
      id,
      pk,
      slots,
      type: item.type,
      name: safeText(item.name),
      place: safeText(item.place),
      story: safeText(item.description),
      about: safeText(m.about || item.description),
      uz: safeText(m.uz || venues[item.type].uz),
      ru: safeText(m.ru || venues[item.type].ru),
      tile: Math.min(17, Math.max(0, parseInt(m.tile) || 0)),
      min: Number(m.min) || 120,
      price: prices.reduce((a, b) => Math.min(a, b), Infinity),
    };
    catalogue[id] = e;
  }
  recent = recent.filter((id) => catalogue[id]);
}
function setAccount(user) {
  account = user;
  nick = user?.name || user?.phone?.slice(-2) || '';
  favorites = new Set(catalogue.filter((e) => user?.favorites.includes(e.pk)).map((e) => e.pk));
  $('admin').hidden = !user?.staff;
}
async function loadState() {
  const state = await api('state/');
  csrf = state.csrf;
  otpDemo = state.otp_demo;
  payMode = state.payment_mode;
  clockOffset = Date.parse(state.now) - Date.now();
  setAccount(state.user);
}
function orderFrom(o) {
  return {
    id: String(o.id),
    event: o.event,
    title: safeText(o.title),
    venue: safeText(o.venue),
    min: o.minutes,
    session: o.session_id,
    names: o.items.map((item) => safeText(item.name)),
    tickets: o.items.map((i) => i.ticket).filter(Boolean),
    until: Date.parse(o.expires_at),
    total: o.amount / 100,
    slot: o.slot,
    sandbox: o.sandbox,
    discount: o.bonus_used,
    method: o.method === 'demo' ? t('Sinov', 'Тест') : safeText(o.method),
    status: o.status === 'held' ? 'hold' : o.status,
  };
}
async function loadOrders() {
  const list = account ? await api('orders/') : [];
  orders = list.filter((o) => ['held', 'paid'].includes(o.status)).map(orderFrom);
}
async function start() {
  if (location.protocol === 'file:') {
    $('app').innerHTML =
      '<div class="empty"><h2>Arena Plus</h2><p>PyCharm’da run.py faylini ishga tushiring.</p><a class="btn primary" href="http://127.0.0.1:8081/">Mahalliy saytni ochish</a></div>';
    return;
  }
  try {
    loadEvents(await api('schedule/'));
    await loadState();
    await loadOrders();
    route();
    tick();
    setInterval(tick, 1000);
    setInterval(sync, 5000);
    document.addEventListener('visibilitychange', () => {
      if (!document.hidden) sync();
    });
    window.addEventListener('hashchange', route);
  } catch (e) {
    console.error(e);
    $('app').innerHTML =
      `<div class="empty"><h2>Serverga ulanib bo‘lmadi</h2><p>${esc(e.message)}</p><a class="btn" href="/">Qayta urinish</a></div>`;
  }
}
async function refreshMap() {
  if (page !== 'event' || !current) return;
  const target = current.slots[slot];
  const list = await api('sessions/' + target.id + '/seats/');
  if (page !== 'event' || current?.slots[slot] !== target) return;
  const byId = new Map(list.map((o) => [o.seat_id, o]));
  let changed = false;
  for (const p of target.places) {
    const info = byId.get(p[0]);
    const busy = info?.status === 'free' ? 0 : 1;
    if (p[3] !== busy || (info && p[2] !== info.price)) {
      changed = true;
      p[3] = busy;
      if (info) p[2] = info.price;
    }
  }
  if (changed) {
    const before = chosen.length;
    mapRefresh();
    resetFinder();
    renderSeats();
    if (chosen.length < before)
      toast(t('Bir joy band bo‘ldi. Qolganlarini tekshiring.', 'Место занято. Проверьте выбор.'));
  }
}
async function sync() {
  if (refreshing || working || document.hidden) return;
  refreshing = true;
  try {
    if (page === 'event') await refreshMap();
    if (account && (page === 'wallet' || live())) {
      const prior = live(),
        snapshot = JSON.stringify(orders);
      await loadOrders();
      if (snapshot !== JSON.stringify(orders)) {
        await loadState();
        resume();
        if (page === 'wallet') wallet();
        const paid = orders.find((o) => o.id === prior?.id && o.status === 'paid');
        if (paid) {
          dismissModal();
          showTicket(paid);
        } else if (!live() && popup === 'checkout') dismissModal();
      }
    }
    $('alert').textContent = '';
  } catch (e) {
    if (e.status === 404) {
      location.reload();
      return;
    }
    $('alert').textContent = t('Ma’lumot yangilanmadi. Ulanishni tekshiring.', 'Не удалось обновить данные.');
  } finally {
    refreshing = false;
  }
}
async function act(fn) {
  if (working) return;
  working = true;
  try {
    await fn();
  } catch (e) {
    if (e.status === 409) {
      try {
        await loadOrders();
        await refreshMap();
        resume();
        if (page === 'event') bill();
      } catch {}
    }
    toast(e.message);
  } finally {
    working = false;
  }
}
function signin(next) {
  modal(
    t('Kirish / Ro‘yxatdan o‘tish', 'Вход / Регистрация'),
    `<form id="loginForm" class="stack">
    <p>${otpDemo ? t('Sinov rejimida SMS yuborilmaydi. Kod shu oynada chiqadi.', 'Тестовый код появится здесь. SMS не отправляется.') : t('Tasdiqlash kodi telefoningizga yuboriladi.', 'Код будет отправлен по SMS.')}</p>
    <label>${t('Telefon raqamingiz', 'Телефон')}<input id="phone" type="tel" required pattern="[+]998[0-9]{9}" autocomplete="tel" value="+998"></label>
    <label>${t('Ismingiz (ixtiyoriy)', 'Имя (необязательно)')}<input id="displayName" maxlength="32" autocomplete="given-name"></label>
    <button class="btn primary">${t('Kod olish', 'Получить код')}</button></form>`,
  );
  $('loginForm').onsubmit = (ev) => {
    ev.preventDefault();
    act(async () => {
      const phone = $('phone').value,
        name = $('displayName').value;
      const res = await api('auth/otp/', 'POST', { phone });
      modal(
        t('Kodni tasdiqlash', 'Подтверждение'),
        `<p>${esc(phone)} · 5 ${t('daqiqa', 'минут')}</p>
      ${res.demo_code ? `<p class="accent">${t('Sinov kodi', 'Тестовый код')} <strong id="demoCode">${esc(res.demo_code)}</strong></p>` : ''}
      <form id="codeForm" class="stack"><label>${t('6 xonali kod', 'Код из 6 цифр')}<input id="code" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" required autocomplete="one-time-code"></label>
      <button class="btn primary">${t('Kirish', 'Войти')}</button></form>
      ${action('profile', t('Raqamni o‘zgartirish', 'Изменить номер'), 'ArrowLeft', 'flat block')}`,
      );
      $('code').focus();
      $('codeForm').onsubmit = (evt) => {
        evt.preventDefault();
        act(async () => {
          const r = await api('auth/login/', 'POST', { phone, name, code: $('code').value });
          csrf = r.csrf;
          setAccount(r.user);
          await loadOrders();
          dismissModal();
          chromeUI();
          if (page === 'event') {
            book(current, slot, true);
            await refreshMap();
          } else if (page === 'wallet') wallet();
          else listing();
          if (next) await next();
          else toast(t('Hisobingizga kirdingiz', 'Вы вошли'));
        });
      };
    });
  };
}
function profile() {
  if (!account) return signin();
  modal(
    t('Shaxsiy kabinet', 'Профиль'),
    `<p>${esc(account.phone || account.role)}</p>
    <h3 class="accent">${money(account.balance)} ${t('bonus', 'бонусов')}</h3>
    <p>${t('Xaridning 1% bonus bo‘ladi. Keyingi xaridda 20% gacha ishlating.', 'Возвращаем 1%. Оплатите до 20% следующей покупки бонусами.')}</p>
    <form id="rename" class="stack"><label>${t('Ism', 'Имя')}<input maxlength="32" id="name" value="${esc(account.name)}"></label><button class="btn tinted">${t('Saqlash', 'Сохранить')}</button></form>
    ${action('wallet', t('Chiptalarim', 'Билеты'), 'Ticket', 'block')}
    ${account.staff ? '<a class="btn block" href="/admin/">Django Admin</a>' : ''}
    ${action('signout', t('Chiqish', 'Выйти'), 'LogOut', 'flat block')}`,
  );
  $('rename').onsubmit = (ev) => {
    ev.preventDefault();
    act(async () => {
      setAccount(await api('auth/me/', 'PATCH', { name: $('name').value }));
      chromeUI();
      dismissModal();
    });
  };
}
async function saveFavorite(id) {
  const e = catalogue[+id];
  if (!account) return signin(() => saveFavorite(id));
  const result = await api('favorites/' + e.pk + '/', favorites.has(e.pk) ? 'DELETE' : 'PUT');
  if (result.saved) favorites.add(e.pk);
  else favorites.delete(e.pk);
  chromeUI();
  if (page === 'saved') listing();
  else document.querySelectorAll(`[data-do="fav:${id}"]`).forEach((el) => (el.outerHTML = favorite(e)));
  toast(
    result.saved ? t('Sevimlilarga qo‘shildi', 'В избранном') : t('Sevimlilardan olib tashlandi', 'Убрано'),
  );
}
async function hold() {
  if (!account)
    return signin(() => {
      if (live()) return checkout();
      if (chosen.length)
        toast(t('Joylarni tekshirib, bronni tasdiqlang', 'Проверьте места и подтвердите бронь'));
    });
  if (live()) return checkout();
  if (
    !chosen.length ||
    chosen.length > 6 ||
    (cap !== '' &&
      sum(chosen) - (redeem ? Math.min(account.balance, Math.floor(sum(chosen) / 5)) : 0) > num(cap))
  )
    return;
  const target = current.slots[slot],
    ids = chosen.map((s) => s.dbid);
  const data = await api('orders/', 'POST', {
    session_id: target.id,
    seat_ids: ids,
    expected_total: Math.round(sum(chosen) * 100),
    use_bonus: redeem,
  });
  const h = orderFrom(data);
  for (const p of target.places) if (ids.includes(p[0])) p[3] = 1;
  orders.unshift(h);
  chosen = [];
  focused = pinned = null;
  redeem = false;
  resume();
  if (page === 'event') {
    resetFinder();
    mapRefresh();
    renderSeats();
  }
  await checkout();
}
async function cancelHold() {
  const h = live();
  if (!h) return;
  await api('orders/' + h.id + '/', 'POST', {});
  dismissModal();
  await loadOrders();
  resume();
  await refreshMap();
  if (page === 'wallet') wallet();
  if (page === 'event') bill();
  toast(t('Bron bekor qilindi', 'Бронь отменена'));
}
function ticket(o) {
  return `<div class="pass"><div class="line between"><strong>ARENA PLUS ${o.sandbox ? '· DEMO' : ''}</strong>${icon('Ticket', 25)}</div>
   <h2>${o.title}</h2><p>${o.venue} · ${stamp(o.slot)}</p>
   <div class="perforation"></div><div class="line between"><b>${o.names.join(', ')}</b><b>${money(o.total)}</b></div>
   <small>№ ${o.id} · ${o.method || t('Bron', 'Бронь')} · ${t('Seans', 'Сеанс')} № ${o.session}${o.sandbox ? ' · ' + t('Kirish uchun yaroqsiz', 'Не для входа') : ''}</small>
   ${o.discount ? `<small>${t('Bonus ishlatildi', 'Использовано бонусов')} · ${money(o.discount)}</small>` : ''}</div>`;
}
async function checkout() {
  const h = live();
  if (!h) return;
  const opts = await api('orders/' + h.id + '/payment-options/');
  if (!opts.eligible || live()?.id !== h.id) {
    toast(t('Bron faol emas', 'Бронь неактивна'));
    return;
  }
  popup = 'checkout';
  const providers = opts.providers
    .filter((p) => p.url)
    .map(
      (p) =>
        `<a class="btn primary block" href="${esc(p.url)}">${p.name === 'payme' ? 'Payme' : 'Click'} · ${money(h.total)}</a>`,
    )
    .join('');
  modal(
    t('Bronni tasdiqlash', 'Подтвердите бронь'),
    `<div class="timer line">${icon('Timer')} ${t('Qolgan vaqt', 'Осталось')}<b class="countdown">${countdown(h.until)}</b></div>${ticket(h)}
  ${opts.demo ? `<p>${t('Sinov rejimi. Pul yechilmaydi.', 'Тестовый режим. Деньги не списываются.')}</p>${action('pay', t('Sinov chiptasini olish', 'Получить тестовый билет'), 'TicketCheck', 'primary block')}` : providers || `<p>${t('To‘lov xizmati sozlanmagan.', 'Способ оплаты не подключён.')}</p>`}
  ${action('cancel', t('Bronni bekor qilish', 'Отменить бронь'), 'Trash2', 'flat block danger')}`,
  );
}
async function complete() {
  const h = live();
  if (!h || payMode !== 'demo') return;
  await api('orders/' + h.id + '/demo-pay/', 'POST', {});
  await loadOrders();
  await loadState();
  dismissModal();
  chromeUI();
  if (page === 'event') bill();
  if (page === 'wallet') wallet();
  const paid = orders.find((o) => o.id === h.id && o.status === 'paid');
  if (paid) showTicket(paid);
}
function showTicket(o) {
  if (!o) return;
  const links = o.tickets
    .map(
      (id, i) =>
        `<div class="qrLine"><img width="120" height="120" src="/api/v1/tickets/${id}/qr/" alt="QR ${o.names[i]}"><div><b>${o.names[i]} · № ${id}</b><a class="btn tinted block" href="/api/v1/tickets/${id}/pdf/" download>${icon('Download')} PDF</a></div></div>`,
    )
    .join('');
  modal(
    o.sandbox ? t('Sinov chiptasi', 'Тестовый билет') : t('Elektron chipta', 'Билет'),
    ticket(o) +
      links +
      `<div class="line duo">${action('print', t('Chop etish', 'Печать'), 'Printer')}${action('ics:' + o.id, t('Taqvim', 'Календарь'), 'CalendarPlus')}</div>
    ${action('wallet', t('Chiptalarim', 'Билеты'), 'Ticket', 'primary block')}`,
  );
}
async function admin() {
  if (!account?.staff) return;
  const d = await api('manage/stats/');
  const dates = Array.from({ length: 7 }, (_, i) => dayKey(i - 6));
  const series = dates.map((dk) => d.daily[dk] || 0);
  modal(
    t('Tashkilotchi', 'Организатор'),
    `<div class="line between"><p>${d.sold} ${t('ta chipta', 'билетов')}</p><b class="accent">${money((d.revenue - d.demo_revenue) / 100)}</b></div>
    <p>Demo · ${money(d.demo_revenue / 100)} · ${t('Faol bron', 'Брони')} ${d.active_holds}</p>
    <div class="line stats">${dates.map((dk, i) => `<div>${series[i]}<i style="height:${Math.max(2, (series[i] / Math.max(1, ...series)) * 45)}px"></i>${dk.slice(-2)}</div>`).join('')}</div>
    <a href="/admin/" class="btn tinted block">Django Admin</a>
    <form id="scan" class="stack"><h3>${t('Kirish nazorati', 'Контроль входа')}</h3>
    <input type="number" min="1" id="sess" required placeholder="Seans ID">
    <input id="token" required placeholder="QR kod qiymati"><button class="btn primary">${t('Tekshirish', 'Проверить')}</button></form>
    ${
      account.role === 'administrator'
        ? `<form id="builder" class="stack"><h3>${t('Zal konstruktori', 'Конструктор зала')}</h3>
      <select id="hallType">${options(
        Object.entries(venues).map(([k, v]) => [k, v.place]),
        current?.type || 'cinema',
      )}</select>
      <div class="fields"><label>${t('Qatorlar', 'Ряды')}<input type="number" id="rows" min="2" max="12" required></label><label>${t('Joylar', 'Места')}<input id="cols" type="number" min="4" max="16" required></label></div>
      <label>${t('Qator oralig‘i', 'Шаг рядов')} (m)<input id="gap" type="number" min="1" max="2" step="0.05" required></label><small>${t('Shu zaldagi kelgusi seanslar yangilanadi.', 'Обновляет будущие сеансы зала.')}</small><button class="btn tinted">${t('Zalni saqlash', 'Сохранить зал')}</button></form>`
        : ''
    }`,
  );
  $('scan').onsubmit = (ev) => {
    ev.preventDefault();
    act(async () => {
      await api('tickets/scan/', 'POST', { session_id: $('sess').value, token: $('token').value });
      $('token').value = '';
      toast(t('Kirish tasdiqlandi', 'Вход разрешён'));
    });
  };
  if ($('builder')) {
    function populate() {
      const e = catalogue.find((e) => e?.type === $('hallType').value);
      const g = e ? layout(e, shows(e)[0]) : { rows: 8, cols: 10, gap: 1.25 };
      for (const k of ['rows', 'cols', 'gap']) $(k).value = g[k];
    }
    populate();
    $('hallType').onchange = populate;
    $('builder').onsubmit = (ev) => {
      ev.preventDefault();
      act(async () => {
        await api('manage/resize/', 'POST', {
          type: $('hallType').value,
          rows: $('rows').value,
          cols: $('cols').value,
          gap: $('gap').value,
        });
        location.reload();
      });
    };
  }
}
