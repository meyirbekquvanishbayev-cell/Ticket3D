'use strict';
// One renderer is reused between events. Only render on changes or during the tour.
let sharedRenderer;
class Hall {
  constructor(host, event, seats, config, onSeat) {
    const T = THREE;
    this.host = host;
    this.event = event;
    this.seats = seats;
    this.config = config;
    this.sport = event.type === 'sport';
    this.show = event.type === 'concert';
    this.width = Math.max(13, config.cols * 1.04 + 2.4);
    this.depth = seats.at(-1).z + 1.8;
    this.target = new T.Vector3(0, this.sport ? 0 : 3, this.sport ? -5 : 0);
    this.cam = new T.PerspectiveCamera(50, 1, 0.05, 220);
    this.scene = new T.Scene();
    this.aim = [];
    for (const x of [-1, 1]) {
      for (const y of [-1, 1]) {
        this.aim.push(
          this.sport ? new T.Vector3(x * 9.8, 0, -5 + 5.35 * y) : new T.Vector3(x * 5.55, 3 + 2.57 * y, 0),
        );
      }
    }
    this.yaw = this.pitch = 0;
    this.lit = true;
    this.zoom = false;
    this.seated = false;
    if (sharedRenderer === undefined) {
      const canvas = document.createElement('canvas');
      try {
        const opts = { antialias: true, alpha: false, preserveDrawingBuffer: true };
        const context = canvas.getContext('webgl2', opts) || canvas.getContext('webgl', opts);
        sharedRenderer = context ? new T.WebGLRenderer({ canvas, context, ...opts }) : null;
      } catch {
        sharedRenderer = null;
      }
    }
    this.gl = sharedRenderer;
    this.canvas = this.gl?.domElement || document.createElement('canvas');
    host.replaceChildren(this.canvas);
    if (this.gl) this.build();
    this.loadArt();
    this.resize = new ResizeObserver(() => this.draw());
    this.resize.observe(host);
    let down = null;
    this.canvas.onpointerdown = (ev) => {
      this.stop();
      down = { x: ev.clientX, y: ev.clientY, a: this.yaw, b: this.pitch };
      this.canvas.setPointerCapture(ev.pointerId);
    };
    this.canvas.onpointermove = (ev) => {
      if (!down || !this.gl) return;
      this.yaw = down.a - (ev.clientX - down.x) * 0.006;
      this.pitch = Math.max(-0.57, Math.min(0.55, down.b + (ev.clientY - down.y) * 0.005));
      this.draw();
    };
    if (!this.gl) {
      this.canvas.style.touchAction = 'auto';
      this.host.style.cursor = 'default';
    }
    this.canvas.onpointercancel = () => (down = null);
    this.canvas.onpointerup = (ev) => {
      const clicked = down && Math.hypot(ev.clientX - down.x, ev.clientY - down.y) < 6;
      down = null;
      if (!clicked || this.seated) return;
      const r = host.getBoundingClientRect(),
        x = ev.clientX - r.x,
        y = ev.clientY - r.y;
      let best = 18,
        pick;
      for (const s of this.seats) {
        const v = this.project(s.x, s.y + 0.83, s.z, r.width, r.height);
        const d = Math.hypot(x - v.x, y - v.y);
        if (d < best) {
          pick = s;
          best = d;
        }
      }
      if (pick) onSeat(pick.name);
    };
  }
  loadArt() {
    if (this.sport) return;
    const img = new Image();
    img.onload = () => {
      if (this.dead) return;
      const art = document.createElement('canvas'),
        ctx = art.getContext('2d');
      art.width = 960;
      art.height = 400;
      const tile = this.event.tile,
        w = img.width / 3,
        h = img.height / 6;
      if (!this.event.id) ctx.drawImage(img, 0, 0, 960, 400);
      else ctx.drawImage(img, (tile % 3) * w + 3, Math.floor(tile / 3) * h + 4, w - 6, h - 8, 0, 0, 960, 400);
      this.art = art;
      if (this.gl) {
        const map = new THREE.CanvasTexture(art);
        map.colorSpace = THREE.SRGBColorSpace;
        this.screen.material.map = map;
        this.screen.material.color.set(0xffffff);
        this.screen.material.needsUpdate = true;
      }
      this.draw();
    };
    img.src = this.event.id ? POSTERS : SPACE;
  }
  build() {
    const T = THREE,
      sc = this.scene,
      field = this.sport,
      stage = this.show,
      W = this.width,
      D = this.depth;
    sc.background = new T.Color(field ? 0x182d4d : 0x111321);
    this.sides = new T.Group();
    sc.add(this.sides);
    this.light = new T.HemisphereLight(0xe3edff, 0xa78eac, 1.78);
    sc.add(this.light);
    const sun = new T.DirectionalLight(0xfff4e1, 1.6);
    sun.position.set(-6, 10, 5);
    sc.add(sun);
    const lamp = new T.PointLight(stage ? 0xdc57ff : 0xffc288, stage ? 50 : 30, 30);
    lamp.position.set(0, 4, 1);
    sc.add(lamp);
    const cube = new T.BoxGeometry(),
      mats = new Map();
    const material = (color, unlit = false) => {
      let key = color + '-' + unlit;
      if (!mats.has(key))
        mats.set(key, unlit ? new T.MeshBasicMaterial({ color }) : new T.MeshLambertMaterial({ color }));
      return mats.get(key);
    };
    function box(w, h, d, x, y, z, c, glow = false, group = sc) {
      const o = new T.Mesh(cube, material(c, glow));
      o.scale.set(w, h, d);
      o.position.set(x, y, z);
      group.add(o);
      return o;
    }
    const wall = field ? 0x364456 : stage ? 0x191a31 : 0x291c2e;
    const glow = stage ? 0x70b6ff : field ? 0xaadfff : 0xffb55c;
    box(W, 0.15, D, 0, -0.13, D / 2, wall);
    for (let r = 0; r < this.config.rows; r++) {
      const s = this.seats[r * this.config.cols],
        h = s.y + 0.2;
      box(W, h, this.config.gap, 0, h / 2 - 0.2, s.z, wall);
      for (const sign of [-1, 1])
        box(0.48, 0.05, 0.11, sign * (this.config.cols * 0.52 + 0.47), s.y + 0.03, s.z, glow, true);
    }
    if (field) {
      for (let j = 0; j < 12; j++) box(1.5, 0.1, 10, -8.25 + j * 1.5, -0.05, -5, j % 2 ? 0x298649 : 0x359956);
      for (let x of [-9, 0, 9]) box(0.055, 0.02, 10, x, 0.02, -5, 0xffffff, true);
      for (let z of [-10, 0]) box(18, 0.02, 0.055, 0, 0.02, z, 0xffffff, true);
      const ring = new T.Mesh(new T.RingGeometry(1.2, 1.27, 64), material(0xffffff, true));
      ring.rotation.x = -Math.PI / 2;
      ring.position.set(0, 0.03, -5);
      sc.add(ring);
      for (const sign of [-1, 1]) {
        for (const z of [-10.8, 1.25]) {
          box(0.15, 6, 0.15, sign * 10, 3, z, 0x778699);
          box(1.5, 0.5, 0.35, sign * 10, 6, z, 0xfefeff, true);
        }
        for (const z of [-6.2, -3.8]) box(0.08, 1, 0.08, sign * 9, 0.5, z, 0xffffff, true);
        box(0.08, 0.08, 2.45, sign * 9, 1, -5, 0xffffff, true);
        for (let i = 0; i < 12; i++) box(0.022, 1, 0.022, sign * 9.5, 0.5, -6.15 + i * 0.21, 0xc5dafa);
        box(0.045, 0.02, 5, sign * 6, 0.025, -5, 0xffffff, true);
        for (const z of [-7.5, -2.5]) box(3, 0.02, 0.045, sign * 7.5, 0.025, z, 0xffffff, true);
        for (let r = 0; r < 6; r++)
          box(0.65, 0.36 * (r + 1), 11, sign * (11 + r * 0.65), r * 0.18, -5, r % 2 ? 0x335387 : 0x1e3356);
      }
      for (let j = 0; j < 8; j++) {
        box(24, 0.34 * (j + 1), 0.65, 0, 0.17 * j, -11.4 - j * 0.65, j % 2 ? 0x336098 : 0x1c3963);
      }
      box(23, 0.14, 0.14, 0, 2.9, -16, 0x86baf7, true);
      const crowd = new T.InstancedMesh(cube, material(0xffffff), 320);
      for (let j = 0; j < 320; j++) {
        const r = Math.floor(j / 40);
        crowd.setMatrixAt(
          j,
          new T.Matrix4()
            .makeScale(0.4, 0.4, 0.34)
            .setPosition((j % 40) * 0.58 - 11.25, 0.36 + r * 0.34, -11.5 - r * 0.65),
        );
        crowd.setColorAt(
          j,
          new T.Color(
            [0x4381d7, 0xcbdaf7, 0x3456a8, 0x28498e, 0xce556f, 0x283357, 0x5398ab][(j * j + 3 * j + r) % 7],
          ),
        );
      }
      sc.add(crowd);
    } else {
      box(W, 7, 0.15, 0, 3.45, -0.85, wall);
      box(11.6, 0.45, 2.65, 0, 0.17, 0.58, 0x1c1b28);
      box(10.8, 0.045, 0.06, 0, 0.43, 1.92, glow, true);
      box(10.4, 4.55, 0.25, 0, 3, -0.19, 0x090a0e);
      this.screen = box(10, 4.16, 0.05, 0, 3, 0, 0x41436e, true);
      for (const side of [-1, 1]) {
        const x = (side * W) / 2;
        box(0.18, 7, D + 1, x, 3.5, D / 2 - 0.4, wall, false, this.sides);
        for (let z = 1; z < D; z += 1.7) {
          box(0.21, 4, 1.3, x - side * 0.13, 3, z, stage ? 0x282742 : 0x48263a, false, this.sides);
          box(0.08, 0.07, 1.25, x - side * 0.26, 4.95, z, glow, true, this.sides);
        }
        for (let i = 0; i < 6; i++) {
          if (!stage) box(0.18, 5, 0.25, side * (5.12 + i * 0.16), 3, 0.04, i % 2 ? 0x841733 : 0x57162e);
          else {
            box(0.72, 0.54, 0.62, side * 5.5, 0.82 + i * 0.58, 0.34, 0x121427);
            const speaker = new T.Mesh(new T.CylinderGeometry(0.18, 0.18, 0.06, 18), material(0x49506a));
            speaker.rotation.x = Math.PI / 2;
            speaker.position.set(side * 5.5, 0.82 + i * 0.58, 0.67);
            sc.add(speaker);
          }
        }
      }
      box(11, 0.15, 0.26, 0, 5.4, 0, stage ? 0x525371 : 0x650f2d);
      if (stage) {
        this.beams = [];
        for (let x = -4; x <= 4; x += 2) {
          const col = x % 4 ? 0x6ddcff : 0xee57fa;
          box(0.33, 0.19, 0.24, x, 5.2, 0.7, col, true);
          const beam = new T.Mesh(
            new T.ConeGeometry(0.84, 4.8, 20, 1, true),
            new T.MeshBasicMaterial({
              color: col,
              opacity: 0.16,
              transparent: true,
              depthWrite: false,
              side: T.DoubleSide,
            }),
          );
          beam.position.set(x * 0.88, 2.87, 1.1);
          beam.rotation.z = x * 0.055;
          sc.add(beam);
          this.beams.push(beam);
        }
        for (let i = 0; i < 29; i++)
          box(0.2, 0.08, 0.1, i * 0.37 - 5.2, 0.55, 1.51, i % 2 ? 0xff59ed : 0x5dcaff, true);
      }
    }
    // Instancing keeps the number of draw calls low on mobile GPUs.
    this.chairs = [];
    for (const [w, h, d, dx, y, z, arm] of [
      [0.8, 0.25, 0.76, 0, 0.51, 0],
      [0.81, 0.84, 0.19, 0, 0.84, 0.34],
      [0.72, 0.6, 0.1, 0, 0.9, 0.22],
      [0.1, 0.35, 0.66, -0.44, 0.61, 0, true],
      [0.1, 0.35, 0.66, 0.44, 0.61, 0, true],
      [0.16, 0.5, 0.16, 0, 0.23, 0, true],
    ]) {
      const m = new T.InstancedMesh(cube, material(0xffffff), this.seats.length);
      this.seats.forEach((s, i) => {
        m.setMatrixAt(i, new T.Matrix4().makeScale(w, h, d).setPosition(s.x + dx, s.y + y, s.z + z));
        m.setColorAt(i, new T.Color(arm ? 0x202333 : 0x547ba2));
      });
      sc.add(m);
      if (!arm) this.chairs.push(m);
    }
  }
  update(seats, chosen, focus) {
    this.seats = seats;
    this.selected = chosen;
    this.focus = focus;
    this.seated = !!focus;
    if (this.gl)
      this.chairs.forEach((mesh) => {
        this.seats.forEach((s, i) =>
          mesh.setColorAt(
            i,
            new THREE.Color(
              chosen.includes(s)
                ? 0x41efca
                : s.busy
                  ? 0x444958
                  : s.vip
                    ? 0xd3984d
                    : this.sport
                      ? 0x327ad2
                      : this.show
                        ? 0x6850af
                        : 0xa51d40,
            ),
          ),
        );
        mesh.instanceColor.needsUpdate = true;
      });
    this.command('center');
  }
  command(cmd) {
    if (cmd === 'orbit') {
      if (this.frame) {
        this.stop();
        return;
      }
      if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
        this.yaw += 0.42;
        this.draw();
        return;
      }
      let prev = performance.now();
      const animate = (now) => {
        if (this.dead) return;
        this.yaw += Math.min(60, now - prev) * 0.00042;
        prev = now;
        this.beams?.forEach((b, i) => (b.rotation.z = 0.22 * Math.sin(now * 0.001 + i)));
        this.draw();
        this.frame = requestAnimationFrame(animate);
      };
      this.frame = requestAnimationFrame(animate);
    } else if (cmd === 'light') this.lit = !this.lit;
    else if (cmd === 'zoom') this.zoom = !this.zoom;
    else {
      this.stop();
      this.yaw = this.pitch = 0;
      this.zoom = false;
      if (cmd === 'overview') this.seated = false;
      if (cmd === 'pov') this.seated = !!this.focus;
    }
    this.draw();
  }
  stop() {
    cancelAnimationFrame(this.frame);
    this.frame = 0;
  }
  position(w, h) {
    const T = THREE,
      c = this.cam,
      f = this.focus;
    c.aspect = w / h;
    let points = this.aim;
    if (this.seated && f) {
      c.position.set(f.x, f.y + (this.sport ? 1.53 : 1.28), f.z);
      c.lookAt(this.target);
    } else {
      const radius = Math.max(16, this.depth * 1.07, this.width * 1.2) + (this.sport ? 6 : 0),
        center = this.sport ? 1 : this.depth * 0.44;
      c.position.set(
        radius * Math.sin(this.yaw),
        radius * (0.72 + this.pitch),
        center + radius * Math.cos(this.yaw),
      );
      c.lookAt(0, 1, center);
      points = this.aim.concat(
        [
          this.seats[0],
          this.seats[this.config.cols - 1],
          this.seats.at(-1),
          this.seats.at(-this.config.cols),
        ].map((s) => new T.Vector3(s.x, s.y + 1, s.z)),
      );
    }
    // Fit every projected corner, including seats near the sides, in the visible area.
    c.updateMatrixWorld(true);
    let tangent = 0.22;
    for (const point of points) {
      const v = point.clone().applyMatrix4(c.matrixWorldInverse);
      tangent = Math.max(tangent, Math.abs(v.x) / c.aspect / -v.z, Math.abs(v.y) / -v.z);
    }
    c.fov = (2 * Math.atan(tangent * 1.095 * (this.zoom ? 0.67 : 1)) * 180) / Math.PI;
    if (this.seated) {
      c.rotateY(this.yaw);
      c.rotateX(this.pitch);
    }
    c.updateProjectionMatrix();
    c.updateMatrixWorld(true);
  }
  project(x, y, z, w, h) {
    const p = new THREE.Vector3(x, y, z).project(this.cam);
    return { x: ((1 + p.x) * w) / 2, y: ((1 - p.y) * h) / 2 };
  }
  draw() {
    if (this.dead) return;
    const w = this.host.clientWidth,
      h = this.host.clientHeight;
    if (!w || !h) return;
    this.position(w, h);
    const ratio = Math.min(1.6, window.devicePixelRatio);
    if (this.gl) {
      this.sides.visible = this.seated;
      this.light.intensity = this.lit ? 1.92 : 0.35;
      if (this.gl.getPixelRatio() !== ratio) this.gl.setPixelRatio(ratio);
      if (this.canvas.width !== Math.floor(w * ratio) || this.canvas.height !== Math.floor(h * ratio))
        this.gl.setSize(w, h, false);
      this.gl.render(this.scene, this.cam);
    } else this.flat(w, h, ratio);
  }
  flat(w, h, ratio) {
    const ctx = this.canvas.getContext('2d');
    this.canvas.width = w * ratio;
    this.canvas.height = h * ratio;
    ctx.scale(ratio, ratio);
    const P = (...args) => this.project(...args, w, h);
    const bg = ctx.createLinearGradient(0, 0, 0, h);
    bg.addColorStop(0, this.sport ? '#326295' : '#281831');
    bg.addColorStop(1, '#10141d');
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, w, h);
    function poly(pts, color, stroke = '#ffffff88') {
      ctx.fillStyle = color;
      ctx.strokeStyle = stroke;
      ctx.beginPath();
      pts.forEach(({ x, y }) => ctx.lineTo(x, y));
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }
    if (this.sport) {
      for (let j = -9; j < 9; j++)
        poly(
          [P(j, 0, 0), P(j + 1, 0, 0), P(j + 1, 0, -10), P(j, 0, -10)],
          j % 2 ? '#318a48' : '#369b55',
          '#ffffff08',
        );
      const line = (x1, z1, x2, z2) =>
        poly([P(x1, 0, z1), P(x1, 0, z2), P(x2, 0, z2), P(x2, 0, z1)], 'transparent', '#fff');
      line(-9, 0, 9, -10);
      line(0, 0, 0, -10);
      line(-9, -2.6, -6, -7.4);
      line(6, -2.6, 9, -7.4);
      poly(
        Array.from({ length: 40 }, (_, i) =>
          P(1.2 * Math.cos((i * Math.PI) / 20), 0, -5 + 1.2 * Math.sin((i * Math.PI) / 20)),
        ),
        'transparent',
      );
    } else {
      const p = [P(-5, 5.12, 0), P(5, 5.12, 0), P(5, 0.88, 0), P(-5, 0.88, 0)];
      poly(p, '#495a90');
      if (this.art) {
        for (let i = 0; i < 80; i++) {
          const x = -5 + i / 8,
            a = P(x, 5.12, 0),
            b = P(x + 0.125, 5.12, 0),
            c = P(x, 0.88, 0);
          ctx.save();
          ctx.transform((b.x - a.x) / 12, (b.y - a.y) / 12, (c.x - a.x) / 400, (c.y - a.y) / 400, a.x, a.y);
          ctx.drawImage(this.art, 12 * i, 0, 12, 400, 0, 0, 13, 400);
          ctx.restore();
        }
      }
      poly(
        [P(-5.6, 0.4, 0), P(5.6, 0.4, 0), P(5.6, 0.4, 1.8), P(-5.6, 0.4, 1.8)],
        '#2c2c39',
        this.show ? '#ff56db' : '#e99967',
      );
    }
    for (const s of this.seats) {
      if (this.seated && s.r >= this.focus.r) break;
      const a = P(s.x - 0.4, s.y + 1.1, s.z),
        b = P(s.x + 0.4, s.y + 1.1, s.z),
        c = P(s.x + 0.4, s.y + 0.44, s.z),
        d = P(s.x - 0.4, s.y + 0.44, s.z);
      poly(
        [a, b, c, d],
        this.selected?.includes(s)
          ? '#54f6cb'
          : s.busy
            ? '#353b44'
            : s.vip
              ? '#b5793a'
              : this.show
                ? '#604499'
                : this.sport
                  ? '#2565a8'
                  : '#9c2a47',
        '#141520',
      );
    }
    if (!this.lit) {
      ctx.fillStyle = '#08091c66';
      ctx.fillRect(0, 0, w, h);
    }
  }
  snapshot(s) {
    const state = {
      focus: this.focus,
      seated: this.seated,
      zoom: this.zoom,
      yaw: this.yaw,
      pitch: this.pitch,
    };
    Object.assign(this, { focus: s, seated: true, zoom: false, yaw: 0, pitch: 0 });
    this.draw();
    const src = this.canvas.toDataURL('image/jpeg', 0.9);
    Object.assign(this, state);
    this.draw();
    return src;
  }
  destroy() {
    this.stop();
    this.dead = true;
    this.resize.disconnect();
    const resources = new Set();
    this.scene.traverse((o) => {
      if (o.isInstancedMesh) o.dispose();
      if (o.geometry) resources.add(o.geometry);
      if (o.material) resources.add(o.material);
    });
    resources.forEach((r) => {
      r.map?.dispose();
      r.dispose();
    });
    this.canvas.onpointerdown =
      this.canvas.onpointermove =
      this.canvas.onpointerup =
      this.canvas.onpointercancel =
        null;
    this.canvas.remove();
  }
}
