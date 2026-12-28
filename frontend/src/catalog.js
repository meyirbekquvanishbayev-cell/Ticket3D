'use strict';
// The last dimension is the tile number in assets/afisha.webp.
const catalogue = [];
const venues = {
  cinema: {
    uz: 'Kino',
    ru: 'Кино',
    place: 'Panorama Cinema',
    icon: 'Clapperboard',
    label: ['Ekran', 'Экран'],
  },
  sport: { uz: 'Futbol', ru: 'Футбол', place: 'Toshkent Arena', icon: 'Goal', label: ['Maydon', 'Поле'] },
  concert: { uz: 'Konsert', ru: 'Концерт', place: 'Humo Stage', icon: 'Music', label: ['Sahna', 'Сцена'] },
};
const pad = (n) => String(n).padStart(2, '0');
const dayKey = (n = 0) => new Date(serverNow() + 18000000 + n * 86400000).toISOString().slice(0, 10);
const startAt = (iso) => Date.parse(iso + ':00+05:00');
function shows(e) {
  return Object.keys(e.slots)
    .filter((x) => startAt(x) > serverNow())
    .sort();
}
const letter = (r) => String.fromCharCode(65 + r);
const sum = (seats) => seats.reduce((n, s) => n + s.price, 0);
const average = (group) => Math.round(group.reduce((n, s) => n + s.score, 0) / group.length);
function seatMap(e, slot, layout, reservations) {
  const { rows, cols, gap } = layout,
    field = e.type === 'sport';
  const inventory = e.slots[slot].places;
  return Array.from({ length: rows * cols }, (_, i) => {
    const r = Math.floor(i / cols),
      c = i % cols,
      name = letter(r) + (c + 1);
    const x = (c - (cols - 1) / 2) * 1.04,
      y = r * (field ? 0.62 * gap : 0.23) + (field ? 3.45 : 0),
      z = (field ? 8.5 : 5.3) + gap * r;
    const distance = Math.hypot(x, z + (field ? 5 : 0), y + (field ? 1.53 : 1.28) - (field ? 0 : 3));
    const angle = (Math.atan2(Math.abs(x), z + (field ? 5 : 0)) * 180) / Math.PI;
    const score = Math.round(
      Math.max(32, 100 - angle * 0.84 - 29 * Math.abs(r / (rows - 1) - (field ? 0.68 : 0.56))),
    );
    const vip = r >= rows - Math.max(1, Math.round(rows / 4));
    const [dbid, code, tiyin, occupied] = inventory[i] || [];
    return {
      r,
      c,
      x,
      y,
      z,
      score,
      distance,
      angle,
      name,
      price: tiyin / 100,
      vip,
      dbid,
      busy: !!occupied || code !== name,
    };
  });
}
// Never cross a row or include occupied places. Each row is one continuous block.
function groups(seats, count, style, limit) {
  const result = [],
    last = seats.at(-1).c;
  for (let i = 0; i <= seats.length - count; i++) {
    const g = seats.slice(i, i + count);
    if (g[0].r !== g.at(-1).r || g.some((s) => s.busy) || sum(g) > limit) continue;
    if (style === 'vip' && !g[0].vip) continue;
    if (style === 'edge' && g[0].c !== 0 && g.at(-1).c !== last) continue;
    result.push(g);
  }
  return result.sort(
    (a, b) => (style === 'cheap' ? sum(a) - sum(b) : 0) || average(b) - average(a) || sum(a) - sum(b),
  );
}
