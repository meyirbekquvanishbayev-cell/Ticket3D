'use strict';
document.documentElement.style.setProperty('--img-space', 'url(' + SPACE + ')');
document.documentElement.style.setProperty('--img-posters', 'url(' + POSTERS + ')');
const $ = (id) => document.getElementById(id);
const esc = (v) =>
  String(v)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
const icon = (n, size = 18) =>
  `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[n]}</svg>`;
let persistent = true;
function read(k, def) {
  try {
    return JSON.parse(localStorage.getItem(k)) ?? def;
  } catch {
    persistent = false;
    return def;
  }
}
function write(k, v) {
  try {
    localStorage.setItem(k, JSON.stringify(v));
  } catch {
    persistent = false;
    storageNote();
  }
}
const pref = 'arena-v3-',
  get = (k, d) => read(pref + k, d),
  put = (k, v) => write(pref + k, v);
let lang = get('lang', 'uz'),
  nick = '',
  orders = [],
  favorites = new Set(),
  recent = get('recent', []);
let page,
  current,
  slot,
  seats = [],
  chosen = [],
  focused,
  pinned,
  scene,
  slide = 0,
  lastScroll = 0;
let count = 2,
  style = 'best',
  cap = '',
  alternative = -1,
  notice = '',
  timer,
  popup = '',
  filter = { type: 'all', day: '', period: '', limit: '', sort: '', party: '', totalCap: '' };
const t = (uz, ru) => (lang === 'ru' ? ru : uz);
const money = (n) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ' ') + t(' so‘m', ' сум');
const num = (v) => Number(String(v).replace(/[\s\u00a0]/g, '')) || 0;
const venue = (e) => ({
    ...venues[e.type],
    place: e === current && e.slots[slot] ? safeText(e.slots[slot].venue) : e.place,
  }),
  genre = (e) => e[lang],
  dateOf = (iso) => iso.slice(0, 10),
  timeOf = (iso) => iso.slice(11);
const countdown = (until) => {
  const sec = Math.max(0, Math.ceil((until - serverNow()) / 1000));
  return pad(Math.floor(sec / 60)) + ':' + pad(sec % 60);
};
const layout = (e, s = slot) => e.slots[s].layout;
const live = () =>
  orders.find((o) => o.status === 'hold' && o.until > serverNow() && startAt(o.slot) > serverNow());
function day(d, short = false) {
  const months = t(
    'yan fev mar apr may iyn iyl avg sen okt noy dek',
    'янв фев мар апр май июн июл авг сен окт ноя дек',
  ).split(' ');
  const [y, m, n] = dateOf(d).split('-').map(Number);
  return !short && dateOf(d) === dayKey()
    ? t('Bugun', 'Сегодня')
    : !short && dateOf(d) === dayKey(1)
      ? t('Ertaga', 'Завтра')
      : n + ' ' + months[m - 1];
}
const when = (s) => day(s) + ' · ' + timeOf(s);
const stamp = (s) => day(s, true) + ' ' + s.slice(0, 4) + ' · ' + timeOf(s);
const duration = (e) =>
  Math.floor(e.min / 60) + t(' soat', ' ч') + (e.min % 60 ? ' ' + (e.min % 60) + t(' daq', ' мин') : '');
const img = (e) =>
  `<span aria-hidden="true" class="poster" style="--cx:${e.tile % 3};--cy:${Math.floor(e.tile / 3)}"></span>`;
const action = (act, title, ico, cls = '', attr = '') =>
  `<button class="btn ${cls}" data-do="${act}" ${attr}>${ico ? icon(ico) : ''}${title}</button>`;
const round = (act, ico, label, cls = '', attr = '') =>
  `<button data-do="${act}" aria-label="${label}" title="${label}" class="circle ${cls}" ${attr}>${icon(ico, 20)}</button>`;
const options = (items, val) =>
  items
    .map(
      ([v, label]) => `<option value="${v}" ${String(v) === String(val) ? 'selected' : ''}>${label}</option>`,
    )
    .join('');
function favorite(e) {
  const on = favorites.has(e.pk);
  return round(
    'fav:' + e.id,
    'Heart',
    on ? t('Sevimlilardan olib tashlash', 'Убрать из избранного') : t('Sevimlilarga qo‘shish', 'В избранное'),
    'fav glass ' + (on ? 'saved' : ''),
    `aria-pressed="${on}"`,
  );
}
function toast(message) {
  clearTimeout(timer);
  const box = $('modal').open ? $('modalToast') : $('toast');
  box.textContent = message;
  box.hidden = false;
  timer = setTimeout(() => (box.hidden = true), 3200);
}
function dismissModal() {
  if ($('modal').open) $('modal').close();
  popup = '';
  $('toast').hidden = true;
}
function modal(title, html, wide = false) {
  $('toast').hidden = true;
  $('modal').classList.toggle('wide', wide);
  $('dialogBody').innerHTML =
    `<div class="line between"><h2 id="dialogTitle">${title}</h2>${round('close', 'X', t('Yopish', 'Закрыть'))}</div><div id="modalToast" role="status" hidden></div>${html}`;
  $('modal').setAttribute('aria-labelledby', 'dialogTitle');
  if (!$('modal').open) $('modal').showModal();
  $('modal').scrollTop = 0;
}
function storageNote() {
  $('alert').innerHTML = persistent
    ? ''
    : `<p class="warning">${t('Saqlash ishlamayapti. O‘zgarishlar sahifa yopilguncha saqlanadi.', 'Хранилище недоступно. Изменения действуют до закрытия страницы.')}</p>`;
}
function chromeUI() {
  document.documentElement.lang = lang;
  $('lang').textContent = lang === 'ru' ? 'UZ' : 'RU';
  $('lang').title = t('Русский', 'O‘zbekcha');
  $('profile').innerHTML = nick ? esc([...nick][0].toUpperCase()) : icon('UserRound', 20);
  $('profile').title = nick || t('Kirish / Ro‘yxatdan o‘tish', 'Вход / Регистрация');
  $('magnifier').innerHTML = icon('Search', 18);
  $('query').placeholder = t('Tadbir qidirish', 'Поиск событий');
  $('query').setAttribute('aria-label', $('query').placeholder);
  $('nav').innerHTML = [
    ['home', 'LayoutGrid', t('Afisha', 'Афиша')],
    ['saved', 'Heart', t('Sevimlilar', 'Избранное')],
    ['wallet', 'Ticket', t('Chiptalarim', 'Билеты')],
  ]
    .map(
      ([id, ic, label]) =>
        `<a href="#${id}" class="${page === id || (id === 'home' && page === 'event') ? 'active' : ''}">${icon(ic)}${label}${id === 'saved' && favorites.size ? `<small>${favorites.size}</small>` : ''}</a>`,
    )
    .join('');
  $('disclaimer').textContent =
    (payMode === 'demo' || payMode === 'sandbox' ? 'DEMO · ' : '') +
    t('Vaqt Toshkent bo‘yicha', 'Время Ташкента');
  $('admin').innerHTML = icon('Settings2', 16) + t('Tashkilotchi', 'Организатор');
  storageNote();
  resume();
}
function resume() {
  const h = live();
  $('resume').innerHTML =
    h && page !== 'wallet'
      ? `<button class="held line between" data-do="checkout">${icon('Timer')}<span>${h.title} · ${h.names.join(', ')}</span><b class="countdown">${countdown(h.until)}</b> ${icon('ChevronRight')}</button>`
      : '';
}
function runSearch(text) {
  return text
    .toLowerCase()
    .replace(/[ʻʼ’‘'\x60]/g, '')
    .trim();
}
function availableGroup(e, s) {
  const candidates = seatMap(e, s, layout(e, s), orders);
  return groups(candidates, +filter.party, 'cheap', filter.totalCap || Infinity).find(
    (g) => !filter.limit || g.every((x) => x.price <= filter.limit),
  );
}
function matching(e) {
  const sessions = shows(e).filter(
    (s) =>
      (!filter.day || dateOf(s) === filter.day) &&
      (!filter.period || (filter.period === 'early' ? timeOf(s) < '18:00' : timeOf(s) >= '18:00')),
  );
  if (!filter.party) return sessions;
  const first = sessions.find((s) => availableGroup(e, s));
  return first ? [first] : [];
}
function hero() {
  if (![0, 1, 2].every((id) => catalogue[id] && shows(catalogue[id]).length)) {
    $('hero').hidden = true;
    return;
  }
  const e = catalogue[slide],
    s = shows(e)[0];
  $('hero').innerHTML = `<div class="heroArt ${slide ? 'secondaryArt' : 'space'}">${slide ? img(e) : ''}</div>
    <div class="heroBody">
      <div class="feature">${icon(['Clapperboard', 'Goal', 'Music'][slide], 16)} ${[t('Hafta premyerasi', 'Премьера недели'), t('Hafta o‘yini', 'Матч недели'), t('Jonli sahna', 'На сцене')][slide]}</div>
      <h1>${e.name}</h1>
      <div class="infoLine">${genre(e)}<i></i>${duration(e)}<i></i>${venue(e).place}</div>
      <div class="line heroCta"><a class="btn primary" href="#event/${e.id}/${s}">${icon('Ticket', 21)}${t('Joy tanlash', 'Выбрать места')}</a>${favorite(e)}${action('tour:' + e.id, t('3D zal', '3D-зал'), 'Box', 'glass')}</div>
    </div>
    <div class="pager"><div class="dots">${[0, 1, 2].map((n) => `<button data-do="slide:${n}" class="${n === slide ? 'on' : ''}" aria-label="${catalogue[n].name}"></button>`).join('')}</div>
    ${round('slide:' + ((slide + 2) % 3), 'ChevronLeft', t('Oldingi', 'Назад'), 'glass')}${round('slide:' + ((slide + 1) % 3), 'ChevronRight', t('Keyingi', 'Далее'), 'glass')}</div>`;
}
function home() {
  $('app').innerHTML = `<section id="hero" class="hero" hidden></section><section id="listing">
  <div class="line between sectionTitle"><h2>${page === 'saved' ? t('Sevimlilar', 'Избранное') : t('Tadbirlar', 'События')} <small id="total"></small></h2>
  <div class="line controls"><label class="btn selectLabel">${icon('CalendarDays', 17)}<span id="dayLabel"></span>${icon('ChevronDown', 15)}<select id="day" aria-label="${t('Sana', 'Дата')}">${options([['', t('Barcha sanalar', 'Все даты')], ...Array.from({ length: 14 }, (_, i) => [dayKey(i), day(dayKey(i)) + ' · ' + t('Ya Du Se Cho Pa Ju Sha', 'Вс Пн Вт Ср Чт Пт Сб').split(' ')[new Date(dayKey(i)).getUTCDay()]])], filter.day)}</select></label>
  ${action('filters', t('Filtrlar', 'Фильтры'), 'SlidersHorizontal', '', 'id="filters"')}</div></div>
  <div id="categories"></div><div id="filterNote"></div><div class="cards" id="cards"></div><div id="recent"></div></section>`;
  $('day').onchange = (e) => {
    filter.day = e.target.value;
    listing();
  };
  listing();
}
function card(e, s, group = null) {
  return `<article class="card">
    <a href="#event/${e.id}/${s}" class="cardLink">
    <div class="art">${img(e)}<span class="tag">${icon(venue(e).icon, 14)}${venue(e)[lang]}</span></div>
    <div class="cardBody"><small>${icon('CalendarDays', 15)}${when(s)}</small><h3>${e.name}</h3>
    <div class="line place">${icon('MapPin', 15)}${venue(e).place}</div>
    <div class="line between price"><b>${
      group
        ? group.length + t(' kishi · ', ' чел. · ') + money(sum(group))
        : t('', 'от ') + money(e.price) + t('dan', '')
    }</b>${icon('ArrowUpRight')}</div></div>
    </a>${favorite(e)}</article>`;
}
function listing() {
  const query = runSearch($('query').value);
  const applied = filter.period || filter.sort || filter.limit || filter.party;
  $('hero').hidden = page !== 'home' || !!query || !!applied || !!filter.day || filter.type !== 'all';
  if (!$('hero').hidden) hero();
  $('dayLabel').textContent = filter.day ? day(filter.day) : t('Barcha sanalar', 'Все даты');
  $('categories').innerHTML = [
    ['all', 'LayoutGrid', t('Barchasi', 'Все')],
    ...Object.entries(venues).map(([id, v]) => [id, v.icon, v[lang]]),
  ]
    .map(([id, ic, n]) =>
      action(
        'category:' + id,
        n,
        ic,
        id === filter.type ? 'chip active' : 'chip',
        `aria-pressed="${filter.type === id}"`,
      ),
    )
    .join('');
  let list = [...catalogue.slice(1), catalogue[0]]
    .filter(Boolean)
    .filter(
      (e) =>
        (page !== 'saved' || favorites.has(e.pk)) &&
        (filter.type === 'all' || e.type === filter.type) &&
        runSearch([e.name, e.uz, e.ru, venue(e)[lang], venue(e).place].join(' ')).includes(query) &&
        (!filter.limit || e.price <= filter.limit) &&
        matching(e).length,
    );
  const plans = new Map(
    list.map((e) => {
      const iso = matching(e)[0],
        group = filter.party ? availableGroup(e, iso) : null;
      return [e, { iso, group, price: group ? sum(group) : e.price }];
    }),
  );
  const by = {
    asc: (a, b) => plans.get(a).price - plans.get(b).price,
    desc: (a, b) => plans.get(b).price - plans.get(a).price,
    date: (a, b) => plans.get(a).iso.localeCompare(plans.get(b).iso),
  };
  if (by[filter.sort]) list.sort(by[filter.sort]);
  $('total').textContent = list.length;
  $('filters').classList.toggle('accent', !!applied);
  $('filterNote').innerHTML =
    applied || filter.day || query
      ? `<div class="line between notes"><span>${[filter.party && filter.party + t(' ta yonma-yon joy', ' места рядом'), filter.totalCap && t('Jami ', 'Всего до ') + money(filter.totalCap) + t('gacha', ''), filter.limit && t('Chipta ', 'Билет до ') + money(filter.limit) + t('gacha', ''), filter.period && (filter.period === 'early' ? t('18:00 gacha', 'До 18:00') : t('18:00 dan', 'С 18:00')), filter.sort && { asc: t('Avval arzon', 'Сначала дешевле'), desc: t('Avval qimmat', 'Сначала дороже'), date: t('Eng yaqin', 'По дате') }[filter.sort]].filter(Boolean).join(' · ') || t('Qidiruv natijalari', 'Результаты')}</span>${action('reset', t('Tozalash', 'Сбросить'), 'X', 'flat')}</div>`
      : '';
  $('cards').innerHTML =
    list.map((e) => card(e, plans.get(e).iso, plans.get(e).group)).join('') ||
    `<div class="empty">${icon('Search', 32)}<h3>${page === 'saved' && !favorites.size ? t('Yoqtirgan tadbiringizda yurakchani bosing', 'Нажмите на сердце у события') : t('Mos tadbir topilmadi', 'Событий не найдено')}</h3>${page === 'saved' && !favorites.size ? `<a class="btn" href="#home">${t('Afisha', 'Афиша')}</a>` : action('reset', t('Filtrlarni tozalash', 'Сбросить фильтры'))}</div>`;
  $('recent').innerHTML =
    !$('hero').hidden && recent.length
      ? `<h2>${t('Oxirgi ko‘rilganlar', 'Недавно просмотренные')}</h2><div class="cards">${recent
          .filter((id) => catalogue[id] && shows(catalogue[id]).length)
          .map((id) => card(catalogue[id], shows(catalogue[id])[0]))
          .join('')}</div>`
      : '';
}
function filters() {
  modal(
    t('Filtrlar', 'Фильтры'),
    `<form id="filterForm" class="stack">
  <label>${t('Bir chipta uchun eng yuqori narx', 'Цена одного билета до')}<input type="number" min="1" step="1" max="999999999" id="maxPrice" placeholder="${t('Cheklanmagan', 'Без ограничений')}" value="${filter.limit}"></label>
  <div class="fields"><label>${t('Yonma-yon joylar', 'Места рядом')}<select id="party">${options([['', t('Farqi yo‘q', 'Не важно')], ...[2, 3, 4, 5, 6].map((n) => [n, n + t(' kishi', ' чел.')])], filter.party)}</select></label>
  <label>${t('Jami budjet', 'Общий бюджет')}<input id="groupPrice" type="number" min="1" step="1" max="999999999" value="${filter.totalCap}" ${filter.party ? '' : 'disabled'} placeholder="${t('Cheklanmagan', 'Без лимита')}"></label></div>
  <label>${t('Boshlanish vaqti', 'Время начала')}<select id="period">${options(
    [
      ['', t('Istalgan vaqt', 'Любое время')],
      ['early', t('18:00 gacha', 'До 18:00')],
      ['late', t('18:00 dan boshlab', 'С 18:00')],
    ],
    filter.period,
  )}</select></label>
  <label>${t('Saralash', 'Порядок')}<select id="sort">${options(
    [
      ['', t('Tavsiya etilgan', 'Рекомендуемые')],
      ['date', t('Eng yaqin sana', 'По дате')],
      ['asc', t('Avval arzon', 'Сначала дешевле')],
      ['desc', t('Avval qimmat', 'Сначала дороже')],
    ],
    filter.sort,
  )}</select></label>
  <button class="btn primary">${t('Natijalarni ko‘rish', 'Показать')}</button></form>`,
  );
  $('party').onchange = () => {
    $('groupPrice').disabled = !$('party').value;
  };
  $('filterForm').onsubmit = (e) => {
    e.preventDefault();
    Object.assign(filter, {
      party: $('party').value,
      totalCap: ($('party').value && num($('groupPrice').value)) || '',
      limit: num($('maxPrice').value) || '',
      period: $('period').value,
      sort: $('sort').value,
    });
    dismissModal();
    listing();
  };
}

const seatBy = (name) => seats.find((s) => s.name === name);
function mapRefresh() {
  seats = seatMap(current, slot, layout(current), orders);
  chosen = chosen.map((s) => seatBy(s.name)).filter((s) => s && !s.busy);
  focused = seatBy(focused?.name) || chosen[0];
  if (focused?.busy) focused = chosen[0];
  pinned = seatBy(pinned?.name);
  if (pinned?.busy) pinned = null;
}
function book(e, iso, keep = false, plan = false) {
  const sessions = shows(e);
  current = e;
  slot = sessions.includes(iso) ? iso : sessions[0];
  if (!keep) {
    chosen = [];
    pinned = focused = null;
    alternative = -1;
    notice = '';
  }
  mapRefresh();
  if (plan && !filter.party) {
    count = 2;
    style = 'best';
    cap = '';
  }
  if (plan && filter.party) {
    count = Number(filter.party);
    cap = String(filter.totalCap || '');
    style = 'cheap';
    const best = availableGroup(e, slot);
    if (best) {
      chosen = best.map((s) => seatBy(s.name));
      focused = chosen[Math.floor((count - 1) / 2)];
    }
  }
  recent = [e.id, ...recent.filter((id) => e.id !== id)].slice(0, 4);
  put('recent', recent);
  if (iso !== slot) history.replaceState(null, '', '#event/' + e.id + '/' + slot);
  const dates = [...new Set(sessions.map(dateOf))];
  const cat = venue(e);
  $('app').innerHTML =
    `<a class="back" href="#${get('from', 'home') === 'saved' ? 'saved' : 'home'}">${icon('ArrowLeft', 17)}${t('Orqaga', 'Назад')}</a>
  <div class="eventHead">
    <div class="thumb">${img(e)}</div>
    <div class="eventInfo"><small>${cat[lang]} · ${duration(e)} · ${cat.place}</small>
      <h1>${e.name}</h1><p>${t(e.story, e.about)}</p></div>
    <div class="line">${favorite(e)}${round('share', 'Share2', t('Ulashish', 'Поделиться'))}${round('calendar', 'CalendarPlus', t('Taqvimga qo‘shish', 'В календарь'))}</div>
  </div>
  <div class="line dates"><label class="btn selectLabel">${icon('CalendarDays')}${day(slot)} · ${day(slot, true) === day(slot) ? slot.slice(0, 4) : day(slot, true)}${icon('ChevronDown', 15)}<select id="date" aria-label="${t('Sana', 'Дата')}">${options(
    dates.map((d) => [
      d,
      day(d, true) +
        ' · ' +
        t(
          'Yakshanba Dushanba Seshanba Chorshanba Payshanba Juma Shanba',
          'Воскресенье Понедельник Вторник Среда Четверг Пятница Суббота',
        ).split(' ')[new Date(d).getUTCDay()],
    ]),
    dateOf(slot),
  )}</select></label>
  ${sessions
    .filter((s) => dateOf(s) === dateOf(slot))
    .map(
      (s) =>
        `<button class="btn time ${slot === s ? 'picked' : ''}" data-do="time" data-value="${s}">${timeOf(s)}</button>`,
    )
    .join('')}
  </div>
  <div class="shortcuts line">
    ${action('jump:finder', t('Yonma-yon joylar', 'Места рядом'), 'Users', 'flat')}
    ${action('jump:preview', t('3D ko‘rinish', 'Обзор 3D'), 'Box', 'flat')}
    ${action('jump:bill', t('Buyurtma', 'Заказ'), 'Ticket', 'flat')}
  </div>
  <div class="booking">
    <section class="panel mapPanel"><div class="line between"><h2>${t('Joy tanlash', 'Выбор мест')}</h2><small id="available"></small></div>
      <div class="legend"><span>${t('Bo‘sh', 'Свободно')}</span><span class="gold">VIP</span><span class="mint">${t('Tanlangan', 'Выбрано')}</span><span class="dim">${t('Band', 'Занято')}</span></div>
      <div class="mapScroll"><div id="map"></div></div>
      <div class="line between"><small>${money(Math.min(...seats.map((s) => s.price)))} – ${money(Math.max(...seats.map((s) => s.price)))}</small>${action('clear', t('Tozalash', 'Очистить'), 'X', 'flat', 'id="clear"')}</div>
    </section>
    <div class="panel finder">
      <h2>${icon('Users', 21)}${t('Yonma-yon joylar', 'Места рядом')}</h2>
      <div class="line between"><span>${t('Odam soni', 'Человек')}</span><div class="stepper">${round('less', 'Minus', t('Kamaytirish', 'Уменьшить'))}<b id="count">${count}</b>${round('more', 'Plus', t('Ko‘paytirish', 'Увеличить'))}</div></div>
      <div class="fields"><label>${t('Tanlov', 'Приоритет')}<select id="style">${options(
        [
          ['best', t('Yaxshi ko‘rinish', 'Обзор')],
          ['cheap', t('Eng arzon', 'Дешевле')],
          ['edge', t('Yo‘lak cheti', 'У прохода')],
          ['vip', 'VIP'],
        ],
        style,
      )}</select></label>
      <label>${t('Jami budjet, so‘m', 'Бюджет, сум')}<input id="budget" type="text" inputmode="numeric" maxlength="11" placeholder="${t('Cheklanmagan', 'Без лимита')}" value="${cap}"></label></div>
      <div class="line findRow">${action('find', t('Joylarni topish', 'Подобрать'), 'Sparkles', 'tinted', 'id="find"')}${round('another', 'RefreshCw', t('Boshqa variant', 'Другой вариант'), '', 'id="another" hidden')}</div>
      <div id="hint" role="status"></div>
    </div>
    <section class="panel preview" id="preview">
      <div class="line between"><h2>${icon('Box', 22)}${t('3D ko‘rinish', 'Обзор 3D')}</h2>${round('full', 'Maximize', t('Kattalashtirish', 'Развернуть'), '', 'id="full"')}</div>
      <div class="viewWrap"><div id="view"></div><div id="viewLabel"></div>
        <div class="viewButtons">${round('light', 'Sun', t('Yorug‘lik', 'Свет'))}${round('zoom', 'ZoomIn', t('Yaqinlashtirish', 'Приблизить'))}${round('orbit', 'Orbit', '360°')}${round('center', 'RotateCcw', t('Kamerani tiklash', 'Сброс камеры'))}</div></div>
      <div class="line between modes">${action('overview', t('Umumiy', 'Общий вид'), 'Box', '', 'id="overview"')}${action('pov', t('Joydan ko‘rish', 'С места'), 'Eye', '', 'id="pov"')}<select id="focus" aria-label="${t('O‘rindiq', 'Кресло')}"></select></div>
      <div id="quality"></div><div id="compare"></div>
    </section>
    <aside class="panel bill"><div id="order"></div></aside>
  </div>`;
  $('date').onchange = (ev) => {
    const date = ev.target.value;
    changeSlot(
      sessions.includes(date + 'T' + timeOf(slot))
        ? date + 'T' + timeOf(slot)
        : sessions.find((s) => dateOf(s) === date),
    );
  };
  setCountBounds();
  $('budget').oninput = (ev) => {
    cap = ev.target.value.replace(/\D/g, '').slice(0, 9);
    ev.target.value = cap;
    resetFinder();
    bill();
  };
  $('style').onchange = (ev) => {
    style = ev.target.value;
    resetFinder();
  };
  $('focus').onchange = (ev) => {
    focused = seatBy(ev.target.value);
    renderSeats();
  };
  if (scene) scene.destroy();
  scene = new Hall($('view'), e, seats, layout(e), chooseSeat);
  if (!scene.gl) {
    const label = t('2D ko‘rinish', 'Обзор 2D');
    document.querySelector('#preview h2').innerHTML = icon('Monitor', 22) + label;
    document.querySelector('[data-do="jump:preview"]').innerHTML = icon('Monitor') + label;
  }
  renderSeats();
}
function changeSlot(s) {
  if (s === slot) return;
  history.replaceState(null, '', '#event/' + current.id + '/' + s);
  book(current, s);
  toast(t('Seans o‘zgardi. Joylarni qayta tanlang.', 'Сеанс изменён. Выберите места заново.'));
}
function setCountBounds() {
  document.querySelector('[data-do="more"]').disabled = count >= 6;
  document.querySelector('[data-do="less"]').disabled = count <= 1;
}
function resetFinder() {
  alternative = -1;
  notice = '';
  $('another').hidden = true;
  $('hint').textContent = '';
}
function chooseSeat(name) {
  const s = seatBy(name);
  if (!s || s.busy) return;
  if (chosen.includes(s)) {
    chosen = chosen.filter((x) => x !== s);
    if (s === focused) focused = chosen.at(-1);
  } else {
    if (chosen.length >= 6) {
      toast(t('Bir buyurtmada 6 tagacha joy tanlang.', 'До 6 мест в заказе.'));
      return;
    }
    chosen.push(s);
    focused = s;
  }
  resetFinder();
  renderSeats();
  $('map').querySelector(`[data-do="seat:${s.name}"]`)?.focus({ preventScroll: true });
}
async function suggest(next) {
  const target = current.slots[slot],
    n = count,
    oldCap = cap,
    oldStyle = style;
  const q = new URLSearchParams({ count, style, offset: next ? alternative + 1 : 0 });
  if (cap !== '') q.set('budget', String(num(cap) * 100));
  const result = await api('sessions/' + target.id + '/suggest/?' + q);
  if (current?.slots[slot] !== target || count !== n || cap !== oldCap || style !== oldStyle) return;
  if (!result.group) {
    resetFinder();
    const least = result.minimum / 100;
    notice = least
      ? t('Bu tanlovga kamida ', 'Для выбора нужно от ') +
        money(least) +
        t(' kerak. Yetishmaydi — ', '. Не хватает ') +
        money(least - num(cap)) +
        '.'
      : t(
          'Bunday bo‘sh joylar yo‘q. Boshqa seans yoki kamroq odam tanlang.',
          'Попробуйте другой сеанс или уменьшите число мест.',
        );
    $('hint').textContent = notice;
    return;
  }
  const suggestion = result.group.seat_ids.map((id) => seats.find((s) => s.dbid === id));
  if (suggestion.some((s) => !s || s.busy) || Math.round(sum(suggestion) * 100) !== result.group.amount) {
    await refreshMap();
    toast(t('Xarita yangilandi. Yana urinib ko‘ring.', 'Схема обновлена. Повторите поиск.'));
    return;
  }
  alternative = result.offset;
  chosen = suggestion;
  focused = chosen[Math.floor((count - 1) / 2)];
  notice = `${alternative + 1}/${result.count} · ${chosen.map((s) => s.name).join(', ')} · ${money(sum(chosen))}`;
  $('another').hidden = result.count < 2;
  $('hint').textContent = notice;
  renderSeats();
}
function renderSeats() {
  const { rows, cols } = layout(current);
  $('available').textContent = seats.filter((s) => !s.busy).length + t(' ta bo‘sh', ' свободно');
  $('clear').disabled = !chosen.length;
  $('map').style.setProperty('--cols', cols);
  $('map').innerHTML =
    `<div class="screen">${venue(current).label[+(lang === 'ru')]}</div>` +
    Array.from(
      { length: rows },
      (_, r) =>
        `<div class="row"><span>${letter(r)}</span>${seats
          .slice(r * cols, (r + 1) * cols)
          .map(
            (s) =>
              `<button class="seat ${s.vip ? 'vip' : ''} ${chosen.includes(s) ? 'selected' : ''}" aria-label="${s.name} ${s.busy ? t('Band', 'Занято') : money(s.price)}" aria-pressed="${chosen.includes(s)}" title="${s.name} · ${s.busy ? t('Band', 'Занято') : money(s.price)}" data-do="seat:${s.name}" ${s.busy ? 'disabled' : ''}>${s.busy ? '×' : s.c + 1}</button>`,
          )
          .join('')}<span>${letter(r)}</span></div>`,
    ).join('');
  $('focus').innerHTML = options(
    chosen.map((s) => [s.name, s.name]),
    focused?.name,
  );
  $('focus').hidden = chosen.length < 2;
  $('pov').disabled = !focused;
  scene.update(seats, chosen, focused);
  viewUI();
  bill();
}
function viewUI() {
  const s = focused,
    pov = scene.seated;
  $('overview').classList.toggle('picked', !pov);
  $('pov').classList.toggle('picked', pov);
  document.querySelector('[data-do="orbit"]').hidden = !scene.gl;
  $('viewLabel').textContent =
    (scene.gl ? '' : '2D · ') + (pov && s ? s.name : t('Umumiy ko‘rinish', 'Общий вид'));
  $('quality').innerHTML = s
    ? `<div class="line between"><b>${s.name} · ${s.vip ? 'VIP' : t('Oddiy', 'Стандарт')} · ${money(s.price)}</b><strong class="accent">≈ ${s.score}/100</strong></div>
    <small>${t('Markazgacha', 'До центра')} ${s.distance.toFixed(1)} m · ${Math.round(s.angle)}° · ${t('Maket bo‘yicha taxminiy baho', 'Оценка по макету')}</small>`
    : `<small>${t('Joydan ko‘rish uchun xaritadan o‘rindiq tanlang.', 'Выберите место на схеме, чтобы увидеть обзор.')}</small>`;
  $('compare').innerHTML =
    s || pinned
      ? `<div class="line">${action('pin', pinned ? pinned.name + ' ×' : t('Taqqoslashga saqlash', 'Сохранить для сравнения'), 'Bookmark', '', !s && !pinned ? 'disabled' : '')}${pinned ? action('compare', t('Solishtirish', 'Сравнить'), 'ArrowLeftRight', 'tinted', !s || s === pinned ? 'disabled' : '') : ''}</div>${pinned && (!s || s === pinned) ? `<small>${t('Ikkinchi o‘rindiqni tanlang.', 'Выберите второе место.')}</small>` : ''}`
      : '';
}
function compare() {
  if (!pinned || !focused || pinned === focused) return;
  modal(
    t('Ikki joydan ko‘rinish', 'Сравнение мест'),
    `<p>${current.name} · ${stamp(slot)}</p><div class="compareGrid">${[pinned, focused].map((s) => `<div><h3>${s.name} · ${money(s.price)}</h3><img src="${scene.snapshot(s)}" alt="${s.name}"><p>≈ ${s.score}/100 · ${s.distance.toFixed(1)} m · ${Math.round(s.angle)}°</p>${action('only:' + s.name, t('Faqat ', 'Только ') + s.name, 'Check', 'tinted')}</div>`).join('')}</div><p>${t('Baho markazdan og‘ish va qatorga qarab hisoblanadi. Bitta joyni tanlasangiz, qolganlari bekor qilinadi.', 'Оценка зависит от угла обзора и ряда. Выбор одного места заменит остальные.')}</p>`,
    true,
  );
}
function bill() {
  const gross = sum(chosen),
    total = gross - (redeem && account ? Math.min(account.balance, Math.floor(gross / 5)) : 0),
    diff = cap === '' ? null : num(cap) - total,
    h = live();
  $('order').innerHTML = `<h2>${t('Buyurtma', 'Заказ')}</h2>
    <p>${stamp(slot)} · ${chosen.length}/6 ${t('joy', 'мест')}</p>
    <div class="line pickedSeats">${chosen.map((s) => action('seat:' + s.name, s.name + ' ×', '', 'picked')).join('') || `<small>${t('Xaritadan yoki avtomatik tanlang', 'Выберите на схеме или автоматически')}</small>`}</div>
    ${account?.balance && gross ? `<label class="useBonus"><input id="useBonus" type="checkbox" ${redeem ? 'checked' : ''}> ${t('Bonus ishlatish', 'Использовать бонусы')} · ${money(Math.min(account.balance, Math.floor(gross / 5)))}</label>` : ''}
    <div class="line between subtotal">${t('Jami', 'Итого')}<strong>${money(total)}</strong></div>
    ${chosen.length > 1 ? `<small>${t('Bir kishiga o‘rtacha', 'В среднем на человека')} · ${money(Math.round(total / chosen.length))}</small>` : ''}
    ${diff !== null ? `<p class="${diff < 0 ? 'warning' : 'accent'}">${diff < 0 ? t('Budjetdan ortiq', 'Сверх бюджета') : t('Budjet qoldig‘i', 'Остаток')} · ${money(Math.abs(diff))}</p>` : ''}
    ${action(h ? 'checkout' : 'hold', h ? t('Bronni ko‘rish', 'Открыть бронь') : t('10 daqiqaga band qilish', 'Бронь на 10 минут'), h ? 'Timer' : 'Ticket', 'primary block', !h && (!chosen.length || diff < 0) ? 'disabled' : '')}
    <div class="line duo">${action('share', t('Ulashish', 'Поделиться'), 'Share2')}${action('calendar', t('Taqvim', 'Календарь'), 'CalendarPlus')}</div>
    <small>${t('Joylar serverdan har 5 soniyada yangilanadi.', 'Данные обновляются каждые 5 секунд.')}</small>`;
}

document.addEventListener('change', (ev) => {
  if (ev.target.id === 'useBonus') {
    redeem = ev.target.checked;
    bill();
  }
});
function download(text, mime, name) {
  const a = document.createElement('a'),
    url = URL.createObjectURL(new Blob([text], { type: mime }));
  a.href = url;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 20000);
}
function share() {
  const link = /^https?:$/.test(location.protocol) ? location.href : '';
  const text = [
    current.name + ' · ' + t('Taklif', 'Приглашение'),
    venue(current).place,
    stamp(slot) + ' (UTC+5)',
    chosen.length
      ? chosen.map((s) => s.name).join(', ') + ' · ' + money(sum(chosen))
      : t('', 'От ') + money(current.price) + t('dan', ''),
    link,
  ]
    .filter(Boolean)
    .join('\n');
  modal(
    t('Do‘stlarga yuborish', 'Приглашение'),
    `<p>${t('Rejani ulashing. Bu xabar chipta o‘rnini bosmaydi.', 'Поделитесь планом. Сообщение не даёт права входа.')}</p><textarea id="invite" readonly rows="5">${esc(text)}</textarea><div class="line duo">${action('copy', t('Nusxa olish', 'Копировать'), 'Copy', 'tinted')}${navigator.share ? action('send', t('Yuborish', 'Отправить'), 'Send', 'primary') : ''}</div>`,
  );
}
async function copyInvite() {
  try {
    await navigator.clipboard.writeText($('invite').value);
  } catch {
    $('invite').select();
    if (!document.execCommand('copy')) {
      toast(t('Matnni nusxalang.', 'Скопируйте текст.'));
      return;
    }
  }
  toast(t('Nusxa olindi', 'Скопировано'));
}
function calendar(o) {
  const e = o ? { id: o.event, name: o.title, place: o.venue, min: o.min } : current,
    time = o ? o.slot : slot,
    start = startAt(time);
  const utc = (ms) => new Date(ms).toISOString().replace(/[-:]/g, '').replace(/\..+$/, 'Z');
  const label = `Arena Plus - ${e.name}`;
  const file = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//Arena Plus//Demo 3//UZ',
    'BEGIN:VEVENT',
    'UID:' + e.id + '-' + utc(start) + '@arena.local',
    'DTSTAMP:' + utc(serverNow()),
    'DTSTART:' + utc(start),
    'DTEND:' + utc(start + e.min * 60000),
    'SUMMARY:' + label,
    'LOCATION:' + venue(e).place,
    'BEGIN:VALARM',
    'TRIGGER:-PT1H',
    'ACTION:DISPLAY',
    'DESCRIPTION:' + label,
    'END:VALARM',
    'END:VEVENT',
    'END:VCALENDAR',
    '',
  ].join('\r\n');
  download(file, 'text/calendar;charset=utf-8', 'arena-' + e.id + '.ics');
  toast(
    t('ICS faylini taqvimda oching. Eslatma 1 soat oldin.', 'Откройте ICS в календаре. Напоминание за час.'),
  );
}
function tick() {
  const before = orders.length;
  orders = orders.filter(
    (o) => o.status === 'paid' || (o.until > serverNow() && startAt(o.slot) > serverNow()),
  );
  if (before !== orders.length) {
    if (popup === 'checkout') dismissModal();
    resume();
    if (page === 'wallet') wallet();
    if (page === 'event') {
      bill();
      sync();
    }
    toast(t('Bron muddati tugadi. Joylar bo‘shatildi.', 'Срок брони истёк. Места освобождены.'));
  }
  if (live())
    document.querySelectorAll('.countdown').forEach((el) => (el.textContent = countdown(live().until)));
}
function wallet() {
  const paid = orders.filter((o) => o.status === 'paid');
  $('app').innerHTML =
    `<div class="sectionTitle"><h2>${t('Chiptalarim', 'Мои билеты')}</h2><p>${account ? t('Hisobingizdagi elektron chiptalar.', 'Ваши электронные билеты.') : t('Chiptalarni ko‘rish uchun hisobga kiring.', 'Войдите, чтобы открыть билеты.')}</p></div>
  ${!account ? action('profile', t('Kirish', 'Войти'), 'UserRound', 'tinted') : ''}
  ${live() ? `<div class="panel holdItem" >${ticket(live())}${action('checkout', t('Bronni ochish', 'Открыть бронь') + ' · <b class="countdown">' + countdown(live().until) + '</b>', 'Timer', 'primary')}</div>` : ''}
  <div class="wallet">${paid.map((o) => `<button class="openPass" data-do="ticket:${o.id}">${ticket(o)}</button>`).join('') || (!live() ? `<div class="empty">${icon('Ticket', 36)}<h3>${t('Hozircha chiptalar yo‘q', 'Билетов пока нет')}</h3><a class="btn primary" href="#home">${t('Tadbir tanlash', 'Выбрать событие')}</a></div>` : '')}</div>`;
}
function exitFull() {
  document.body.classList.remove('expanded');
  $('preview')?.classList.remove('expanded');
  if ($('full')) $('full').innerHTML = icon('Maximize');
}
function route() {
  dismissModal();
  exitFull();
  if (scene) {
    scene.destroy();
    scene = null;
  }
  const [where, id, s] = location.hash.slice(1).split('/');
  const prior = page;
  if (prior === 'home' || prior === 'saved') {
    lastScroll = scrollY;
    put('from', prior);
  }
  page =
    where === 'event' && /^\d+$/.test(id) && catalogue[+id] && shows(catalogue[+id]).length
      ? 'event'
      : ['saved', 'wallet'].includes(where)
        ? where
        : 'home';
  if (page !== 'event' && !(prior === 'event' && page === get('from', 'home')) && prior !== undefined) {
    filter = { type: 'all', day: '', period: '', limit: '', sort: '', party: '', totalCap: '' };
    $('query').value = '';
  }
  current = null;
  chromeUI();
  if (page === 'event') {
    book(catalogue[+id], s, false, true);
    if (getTour === +id) {
      getTour = null;
      fullView();
      if (scene.gl) scene.command('orbit');
      return;
    }
  } else if (page === 'wallet') wallet();
  else home();
  window.scrollTo(0, prior === 'event' && page === get('from', 'home') ? lastScroll : 0);
}
let getTour = null;
function fullView() {
  if ($('preview').classList.contains('expanded')) {
    exitFull();
    scene.command('center');
    $('preview').scrollIntoView({ block: 'center' });
    return;
  }
  $('preview').classList.add('expanded');
  document.body.classList.add('expanded');
  $('full').innerHTML = icon('Minimize');
}
function resetFilter() {
  filter = { type: 'all', day: '', period: '', limit: '', sort: '', party: '', totalCap: '' };
  $('query').value = '';
  $('day').value = '';
  listing();
}
document.addEventListener('click', (ev) => {
  const btn = ev.target.closest('[data-do]');
  if (!btn) {
    const link = ev.target.closest('a');
    if (link && link.hash === location.hash && ['home', 'saved'].includes(page)) {
      resetFilter();
      window.scrollTo(0, 0);
    }
    if (ev.target === $('modal')) dismissModal();
    return;
  }
  const [cmd, id] = btn.dataset.do.split(':');
  switch (cmd) {
    case 'close':
      dismissModal();
      break;
    case 'slide':
      slide = +id;
      hero();
      break;
    case 'tour':
      getTour = +id;
      location.hash = 'event/' + id;
      break;
    case 'profile':
      profile();
      break;
    case 'admin':
      act(admin);
      break;
    case 'signout':
      act(async () => {
        await api('auth/signout/', 'POST', {});
        location.reload();
      });
      break;
    case 'lang':
      lang = lang === 'uz' ? 'ru' : 'uz';
      put('lang', lang);
      chromeUI();
      if (page === 'event') {
        exitFull();
        book(current, slot, true);
      } else if (page === 'wallet') wallet();
      else home();
      break;
    case 'category':
      filter.type = id;
      listing();
      break;
    case 'filters':
      filters();
      break;
    case 'reset':
      resetFilter();
      break;
    case 'fav':
      act(() => saveFavorite(id));
      break;
    case 'time':
      changeSlot(btn.dataset.value);
      break;
    case 'jump':
      document.querySelector('.' + id).scrollIntoView({
        block: 'center',
        behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
      });
      break;
    case 'seat':
      chooseSeat(id);
      break;
    case 'less':
    case 'more':
      count = Math.min(6, Math.max(1, count + (cmd === 'more' ? 1 : -1)));
      $('count').textContent = count;
      setCountBounds();
      resetFinder();
      break;
    case 'find':
    case 'another':
      act(() => suggest(cmd === 'another'));
      break;
    case 'clear':
      chosen = [];
      focused = null;
      resetFinder();
      renderSeats();
      break;
    case 'pov':
    case 'overview':
    case 'orbit':
    case 'light':
    case 'zoom':
    case 'center':
      scene.command(cmd);
      viewUI();
      break;
    case 'full':
      fullView();
      break;
    case 'pin':
      pinned = pinned ? null : focused;
      viewUI();
      break;
    case 'compare':
      compare();
      break;
    case 'only':
      focused = seatBy(id);
      pinned = null;
      chosen = [focused];
      dismissModal();
      resetFinder();
      renderSeats();
      break;
    case 'share':
      share();
      break;
    case 'send':
      navigator.share({ text: $('invite').value }).catch((err) => {
        if (err.name !== 'AbortError') copyInvite();
      });
      break;
    case 'copy':
      copyInvite();
      break;
    case 'calendar':
      calendar();
      break;
    case 'ics':
      calendar(orders.find((o) => o.id === id));
      break;
    case 'hold':
      act(hold);
      break;
    case 'checkout':
      act(checkout);
      break;
    case 'pay':
      act(complete);
      break;
    case 'cancel':
      act(cancelHold);
      break;
    case 'wallet':
      dismissModal();
      location.hash = 'wallet';
      break;
    case 'ticket':
      showTicket(orders.find((o) => o.id === id));
      break;
    case 'print':
      window.print();
      break;
  }
});
$('query').oninput = (ev) => {
  if (page !== 'home' && page !== 'saved') {
    const q = ev.target.value;
    history.pushState(null, '', '#home');
    route();
    $('query').value = q;
  }
  listing();
  window.scrollTo(0, 0);
};
$('modal').oncancel = () => {
  popup = '';
};
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && !$('modal').open) exitFull();
});
if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
start();
