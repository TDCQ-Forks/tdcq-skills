// Reusable Q-version 2D Vector Cartoon Characters & Comic Effects (0 AI images!)
(function () {
  const INK = '#161925';
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const lerp = (a, b, p) => a + (b - a) * p;
  const easeOut = (p) => 1 - Math.pow(1 - clamp(p), 3);
  const easeInOut = (p) => {
    p = clamp(p);
    return p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
  };
  const prog = (t, t0, t1) => easeOut((t - t0) / Math.max(0.001, t1 - t0));
  const lin = (t, t0, t1) => clamp((t - t0) / Math.max(0.001, t1 - t0));

  function shake(t, t0, dur, amp = 14) {
    if (t < t0 || t > t0 + dur) return { x: 0, y: 0 };
    const k = 1 - (t - t0) / dur;
    const x = Math.sin((t - t0) * 68) * amp * k;
    const y = Math.cos((t - t0) * 53) * amp * 0.7 * k;
    return { x, y };
  }

  // 镜头：推近、平移、震屏都用它。把 (cx, cy) 放到画面中间，并自动限位、微放大，
  // 保证 content 里铺满 1920×1080 的背景始终盖住整个画面，不露边。
  function camera(content, opts = {}) {
    const { zoom = 1, cx = 960, cy = 540, sh = { x: 0, y: 0 } } = opts;
    const k = Math.max(1, zoom) * (1 + Math.max(Math.abs(sh.x) / 960, Math.abs(sh.y) / 540));
    const tx = clamp(960 - cx * k + sh.x, 1920 - 1920 * k, 0);
    const ty = clamp(540 - cy * k + sh.y, 1080 - 1080 * k, 0);
    return `<g transform="translate(${tx.toFixed(2)},${ty.toFixed(2)}) scale(${k.toFixed(5)})">${content}</g>`;
  }

  function svgDefs() {
    return `
      <defs>
        <linearGradient id="nightSky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#090D24"/>
          <stop offset="52%" stop-color="#191F47"/>
          <stop offset="100%" stop-color="#35255B"/>
        </linearGradient>
        <linearGradient id="coldSky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#141C2B"/>
          <stop offset="100%" stop-color="#2D3A4F"/>
        </linearGradient>
        <linearGradient id="plazaFloor" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#2B2E4A"/>
          <stop offset="100%" stop-color="#17192D"/>
        </linearGradient>
        <radialGradient id="spotWarm" cx="50%" cy="45%" r="55%">
          <stop offset="0%" stop-color="#FFD166" stop-opacity="0.42"/>
          <stop offset="65%" stop-color="#FF7B54" stop-opacity="0.10"/>
          <stop offset="100%" stop-color="#FF7B54" stop-opacity="0"/>
        </radialGradient>
        <radialGradient id="goldAura" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stop-color="#FFE066" stop-opacity="0.88"/>
          <stop offset="55%" stop-color="#FF9F1C" stop-opacity="0.32"/>
          <stop offset="100%" stop-color="#FF9F1C" stop-opacity="0"/>
        </radialGradient>
        <linearGradient id="hornGlow" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#9BF6FF"/>
          <stop offset="100%" stop-color="#2563EB"/>
        </linearGradient>
        <linearGradient id="redPackGrad" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#FF3B3B"/>
          <stop offset="100%" stop-color="#B91C1C"/>
        </linearGradient>
        <linearGradient id="wechatGreen" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#22C55E"/>
          <stop offset="100%" stop-color="#15803D"/>
        </linearGradient>
        <filter id="neonBlue" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="7" result="b"/>
          <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
        </filter>
        <filter id="softGlow" x="-40%" y="-40%" width="180%" height="180%">
          <feGaussianBlur stdDeviation="10" result="b"/>
          <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
        </filter>
        <filter id="dropShadow" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="8" stdDeviation="8" flood-color="#000000" flood-opacity="0.45"/>
        </filter>
      </defs>
    `;
  }

  // City skyline + Oriental Pearl silhouette + countdown tower + festive fairy trees
  function drawNightPlazaBG(t, opts = {}) {
    const cold = opts.cold || false;
    const clockText = opts.clockText || '23:59';
    const sky = cold ? 'url(#coldSky)' : 'url(#nightSky)';
    const twinkle = (i) => 0.45 + 0.55 * Math.sin(t * 4.5 + i * 1.7);

    // Subtle stars
    let stars = '';
    for (let i = 0; i < 24; i++) {
      const sx = ((i * 197 + 43) % 1860) + 30;
      const sy = ((i * 89 + 25) % 340) + 20;
      const r = (i % 3) + 1.5;
      stars += `<circle cx="${sx}" cy="${sy}" r="${r}" fill="#FFF9DB" opacity="${(twinkle(i) * 0.7).toFixed(2)}"/>`;
    }

    // Fairy light garland
    let lights = '';
    const lightColors = ['#FFD166', '#FF6B9D', '#4CC9F0', '#FFE066', '#FF8FA3'];
    for (let i = 0; i < 19; i++) {
      const lx = 60 + i * 100;
      const sag = Math.sin((i / 18) * Math.PI) * 55;
      const ly = 50 + sag;
      lights += `<circle cx="${lx}" cy="${ly}" r="8" fill="${lightColors[i % lightColors.length]}" opacity="${twinkle(i + 5).toFixed(2)}" filter="url(#softGlow)"/>`;
    }

    // Skyline buildings
    const bldgs = [
      [40, 380, 140, 380], [200, 310, 130, 450], [350, 420, 160, 340],
      [540, 270, 145, 490], [740, 360, 150, 400], [1140, 340, 155, 420],
      [1320, 250, 175, 510], [1530, 320, 150, 440], [1710, 390, 180, 370]
    ];
    let bldgSVG = '';
    bldgs.forEach(([x, y, w, h], idx) => {
      bldgSVG += `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="6" fill="${cold ? '#1A2333' : '#141936'}" stroke="#2C3566" stroke-width="3"/>`;
      // Windows
      for (let wy = y + 26; wy < 680; wy += 36) {
        for (let wx = x + 18; wx < x + w - 20; wx += 28) {
          if ((wx * 7 + wy * 3 + idx) % 5 !== 0) {
            const on = (wx + wy + idx) % 3 === 0;
            bldgSVG += `<rect x="${wx}" y="${wy}" width="14" height="18" rx="2" fill="${on ? '#FFD166' : '#5E72E4'}" opacity="${cold ? 0.18 : (on ? 0.55 : 0.25)}"/>`;
          }
        }
      }
    });

    // Oriental Pearl inspired tower off-center left-mid so it never collides with center characters
    const tower = `
      <g transform="translate(-210, 0)" opacity="${cold ? 0.42 : 0.85}">
        <line x1="955" y1="120" x2="955" y2="710" stroke="#7B61FF" stroke-width="8"/>
        <polygon points="915,710 955,540 995,710" fill="none" stroke="#9D84FF" stroke-width="6"/>
        <circle cx="955" cy="245" r="24" fill="#FF6B9D" stroke="${INK}" stroke-width="4"/>
        <circle cx="955" cy="415" r="42" fill="#8B5CF6" stroke="${INK}" stroke-width="5"/>
        <circle cx="955" cy="545" r="30" fill="#4CC9F0" stroke="${INK}" stroke-width="4"/>
      </g>
    `;

    // Big countdown billboard on right building (optional hide on covers)
    const billboard = opts.hideClock ? '' : `
      <g transform="translate(1545, 330)">
        <rect x="0" y="0" width="144" height="86" rx="12" fill="#120E29" stroke="${cold ? '#64748B' : '#FF4D8D'}" stroke-width="5"/>
        <text x="72" y="30" text-anchor="middle" fill="#FF8FA3" font-size="18" font-weight="800" font-family="Microsoft YaHei, Noto Sans SC, sans-serif">跨年倒计时</text>
        <text x="72" y="68" text-anchor="middle" fill="${clockText === '00:00' ? '#FFE066' : '#4CC9F0'}" font-size="34" font-weight="900" font-family="Consolas, monospace">${clockText}</text>
      </g>
    `;

    // Plaza floor + glowing curb
    const floor = `
      <rect x="0" y="700" width="1920" height="380" fill="url(#plazaFloor)"/>
      <line x1="0" y1="700" x2="1920" y2="700" stroke="${cold ? '#475569' : '#6366F1'}" stroke-width="6"/>
      <g opacity="0.22" stroke="#94A3B8" stroke-width="3">
        <line x1="960" y1="700" x2="100" y2="1080"/>
        <line x1="960" y1="700" x2="520" y2="1080"/>
        <line x1="960" y1="700" x2="960" y2="1080"/>
        <line x1="960" y1="700" x2="1400" y2="1080"/>
        <line x1="960" y1="700" x2="1820" y2="1080"/>
        <line x1="0" y1="790" x2="1920" y2="790"/>
        <line x1="0" y1="910" x2="1920" y2="910"/>
      </g>
    `;

    return `
      <rect x="0" y="0" width="1920" height="1080" fill="${sky}"/>
      ${stars}
      <path d="M 40 50 Q 960 155 1880 50" fill="none" stroke="#475569" stroke-width="3"/>
      ${lights}
      ${bldgSVG}
      ${tower}
      ${billboard}
      ${floor}
      ${cold ? '<rect x="0" y="0" width="1920" height="1080" fill="#0F172A" opacity="0.28"/>' : ''}
    `;
  }

  function drawFirework(cx, cy, t, t0, color = '#FFD166', maxR = 140) {
    const dt = t - t0;
    if (dt < 0 || dt > 1.8) return '';
    const p = easeOut(clamp(dt / 1.1));
    const fade = dt > 1.0 ? clamp(1 - (dt - 1.0) / 0.8) : 1;
    let rays = '';
    const n = 14;
    for (let i = 0; i < n; i++) {
      const ang = (i / n) * Math.PI * 2;
      const r1 = maxR * p * 0.45;
      const r2 = maxR * p;
      const x1 = cx + Math.cos(ang) * r1;
      const y1 = cy + Math.sin(ang) * r1;
      const x2 = cx + Math.cos(ang) * r2;
      const y2 = cy + Math.sin(ang) * r2;
      rays += `<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="${color}" stroke-width="6" stroke-linecap="round"/>`;
      rays += `<circle cx="${x2.toFixed(1)}" cy="${y2.toFixed(1)}" r="6" fill="#FFFFFF"/>`;
    }
    return `<g opacity="${fade.toFixed(2)}" filter="url(#softGlow)">${rays}</g>`;
  }

  function drawSpeedlines(cx, cy, t, color = '#FFFFFF', opacity = 0.25) {
    let lines = '';
    const n = 32;
    const rot = (t * 25) % 360;
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2;
      const rIn = 340 + (i % 3) * 70;
      const rOut = 1250;
      const x1 = cx + Math.cos(a) * rIn;
      const y1 = cy + Math.sin(a) * rIn;
      const x2 = cx + Math.cos(a) * rOut;
      const y2 = cy + Math.sin(a) * rOut;
      lines += `<polygon points="${x1.toFixed(1)},${y1.toFixed(1)} ${(x2 + Math.cos(a + 0.03) * 35).toFixed(1)},${(y2 + Math.sin(a + 0.03) * 35).toFixed(1)} ${(x2 + Math.cos(a - 0.03) * 35).toFixed(1)},${(y2 + Math.sin(a - 0.03) * 35).toFixed(1)}" fill="${color}"/>`;
    }
    return `<g transform="rotate(${rot.toFixed(1)} ${cx} ${cy})" opacity="${opacity}">${lines}</g>`;
  }

  function drawSparkle(x, y, s = 26, color = '#FFE066', t = 0) {
    const pulse = 0.78 + 0.25 * Math.sin(t * 9 + x * 0.1);
    return `
      <g transform="translate(${x},${y}) scale(${(s / 30 * pulse).toFixed(2)})">
        <path d="M 0 -30 Q 4 -4 30 0 Q 4 4 0 30 Q -4 4 -30 0 Q -4 -4 0 -30 Z" fill="${color}" stroke="${INK}" stroke-width="3"/>
      </g>
    `;
  }

  function drawAngerVein(x, y, s = 1, t = 0) {
    const pulse = 1 + 0.14 * Math.sin(t * 18);
    return `
      <g transform="translate(${x},${y}) scale(${(s * pulse).toFixed(2)})" stroke="#EF4444" stroke-width="7" stroke-linecap="round" fill="none">
        <path d="M -22 -8 Q -6 -6 -6 -22"/>
        <path d="M 22 -8 Q 6 -6 6 -22"/>
        <path d="M -22 8 Q -6 6 -6 22"/>
        <path d="M 22 8 Q 6 6 6 22"/>
      </g>
    `;
  }

  function drawSweatDrop(x, y, t = 0, s = 1) {
    const dy = (t * 45) % 28;
    return `
      <g transform="translate(${x},${(y + dy).toFixed(1)}) scale(${s})">
        <path d="M 0 -22 C 12 -2 15 10 0 18 C -15 10 -12 -2 0 -22 Z" fill="#60A5FA" stroke="${INK}" stroke-width="4"/>
        <circle cx="-4" cy="4" r="3" fill="#FFFFFF"/>
      </g>
    `;
  }

  // Facial expressions helper (head centered at 0,0, radius ~62)
  function drawFace(expr, t, talking = false, hasGlasses = false, glintP = 0) {
    const mouthOpen = talking ? (0.35 + 0.65 * Math.abs(Math.sin(t * 15))) : 0;
    let eyes = '';
    let brows = '';
    let mouth = '';
    let extras = '';

    if (expr === 'smug') {
      brows = `
        <path d="M -38 -20 Q -20 -28 -8 -18" fill="none" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>
        <path d="M 8 -20 Q 24 -32 40 -22" fill="none" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>
      `;
      eyes = `
        <path d="M -35 -4 Q -22 -14 -10 -4" fill="none" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>
        <path d="M 10 -4 Q 22 -14 35 -4" fill="none" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>
        <circle cx="-22" cy="-2" r="4" fill="${INK}"/>
        <circle cx="22" cy="-2" r="4" fill="${INK}"/>
      `;
      mouth = talking
        ? `<path d="M -16 24 Q 4 ${26 + mouthOpen * 16} 24 18 Q 6 38 -16 24 Z" fill="#DC2626" stroke="${INK}" stroke-width="4"/>`
        : `<path d="M -16 24 Q 8 34 26 16" fill="none" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>`;
    } else if (expr === 'shock' || expr === 'jaw_drop') {
      const jit = Math.sin(t * 45) * 1.8;
      brows = `
        <path d="M -38 -28 Q -22 -36 -10 -24" fill="none" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>
        <path d="M 10 -24 Q 22 -36 38 -28" fill="none" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>
      `;
      eyes = `
        <circle cx="-22" cy="-4" r="15" fill="#FFFFFF" stroke="${INK}" stroke-width="5"/>
        <circle cx="22" cy="-4" r="15" fill="#FFFFFF" stroke="${INK}" stroke-width="5"/>
        <circle cx="${(-22 + jit).toFixed(1)}" cy="-4" r="4" fill="${INK}"/>
        <circle cx="${(22 - jit).toFixed(1)}" cy="-4" r="4" fill="${INK}"/>
      `;
      mouth = expr === 'jaw_drop'
        ? `<rect x="-20" y="18" width="40" height="44" rx="18" fill="#991B1B" stroke="${INK}" stroke-width="5"/>
           <rect x="-13" y="18" width="26" height="9" rx="3" fill="#FFFFFF"/>`
        : `<ellipse cx="0" cy="28" rx="14" ry="${(14 + mouthOpen * 8).toFixed(1)}" fill="#991B1B" stroke="${INK}" stroke-width="5"/>`;
    } else if (expr === 'white_eyes') {
      brows = `
        <path d="M -40 -26 L -8 -16" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>
        <path d="M 40 -26 L 8 -16" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>
      `;
      eyes = `
        <ellipse cx="-22" cy="-4" rx="16" ry="13" fill="#FFFFFF" stroke="${INK}" stroke-width="5"/>
        <ellipse cx="22" cy="-4" rx="16" ry="13" fill="#FFFFFF" stroke="${INK}" stroke-width="5"/>
      `;
      mouth = `<path d="M -22 28 Q -11 20 0 28 Q 11 36 22 28" fill="none" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>`;
      extras = `<g opacity="0.5" stroke="#64748B" stroke-width="3">
        <line x1="-46" y1="-44" x2="-46" y2="-16"/><line x1="-38" y1="-48" x2="-38" y2="-18"/>
        <line x1="38" y1="-48" x2="38" y2="-18"/><line x1="46" y1="-44" x2="46" y2="-16"/>
      </g>`;
    } else if (expr === 'angry') {
      brows = `
        <path d="M -38 -26 L -10 -14" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>
        <path d="M 38 -26 L 10 -14" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>
      `;
      eyes = `
        <ellipse cx="-22" cy="-2" rx="9" ry="7" fill="#FFFFFF" stroke="${INK}" stroke-width="4"/>
        <ellipse cx="22" cy="-2" rx="9" ry="7" fill="#FFFFFF" stroke="${INK}" stroke-width="4"/>
        <circle cx="-22" cy="-2" r="3.4" fill="${INK}"/>
        <circle cx="22" cy="-2" r="3.4" fill="${INK}"/>
      `;
      const my = (40 + mouthOpen * 8).toFixed(1);
      mouth = `<path d="M -24 ${my} Q -22 14 0 14 Q 22 14 24 ${my} Q 0 46 -24 ${my} Z" fill="#991B1B" stroke="${INK}" stroke-width="5" stroke-linejoin="round"/>
        <rect x="-14" y="16" width="28" height="7" rx="3" fill="#FFFFFF"/>`;
    } else if (expr === 'cry' || expr === 'panic') {
      brows = `
        <path d="M -38 -16 L -10 -26" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>
        <path d="M 38 -16 L 10 -26" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>
      `;
      eyes = `
        <path d="M -34 -8 L -12 -2 L -34 4" fill="none" stroke="${INK}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M 34 -8 L 12 -2 L 34 4" fill="none" stroke="${INK}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
      `;
      const tearH = 42 + 8 * Math.sin(t * 20);
      extras = `
        <path d="M -26 4 Q -32 ${tearH} -24 ${tearH + 14}" fill="none" stroke="#60A5FA" stroke-width="10" stroke-linecap="round" opacity="0.85"/>
        <path d="M 26 4 Q 32 ${tearH} 24 ${tearH + 14}" fill="none" stroke="#60A5FA" stroke-width="10" stroke-linecap="round" opacity="0.85"/>
      `;
      mouth = `<ellipse cx="0" cy="30" rx="22" ry="${(16 + mouthOpen * 10).toFixed(1)}" fill="#DC2626" stroke="${INK}" stroke-width="5"/>
               <ellipse cx="0" cy="38" rx="12" ry="7" fill="#FB7185"/>`;
    } else if (expr === 'happy') {
      brows = `
        <path d="M -36 -22 Q -22 -30 -10 -22" fill="none" stroke="${INK}" stroke-width="5" stroke-linecap="round"/>
        <path d="M 10 -22 Q 22 -30 36 -22" fill="none" stroke="${INK}" stroke-width="5" stroke-linecap="round"/>
      `;
      eyes = `
        <path d="M -34 -2 Q -22 -14 -10 -2" fill="none" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>
        <path d="M 10 -2 Q 22 -14 34 -2" fill="none" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>
      `;
      mouth = `<path d="M -20 20 Q 0 ${38 + mouthOpen * 12} 20 20 Z" fill="#EF4444" stroke="${INK}" stroke-width="5"/>`;
    } else {
      // neutral / speaking
      brows = `
        <line x1="-34" y1="-22" x2="-10" y2="-22" stroke="${INK}" stroke-width="5" stroke-linecap="round"/>
        <line x1="10" y1="-22" x2="34" y2="-22" stroke="${INK}" stroke-width="5" stroke-linecap="round"/>
      `;
      eyes = `
        <circle cx="-22" cy="-4" r="7" fill="${INK}"/>
        <circle cx="22" cy="-4" r="7" fill="${INK}"/>
        <circle cx="-24" cy="-6" r="2.5" fill="#FFFFFF"/>
        <circle cx="20" cy="-6" r="2.5" fill="#FFFFFF"/>
      `;
      mouth = talking
        ? `<ellipse cx="0" cy="24" rx="12" ry="${(4 + mouthOpen * 11).toFixed(1)}" fill="#DC2626" stroke="${INK}" stroke-width="4"/>`
        : `<path d="M -14 24 Q 0 30 14 24" fill="none" stroke="${INK}" stroke-width="5" stroke-linecap="round"/>`;
    }

    // Thick black rectangular glasses
    let glasses = '';
    if (hasGlasses) {
      const gx = lerp(-44, 44, glintP);
      const glint = glintP > 0.02 && glintP < 0.98
        ? `<polygon points="${gx - 14},-18 ${gx + 4},-18 ${gx - 8},12 ${gx - 26},12" fill="#FFFFFF" opacity="0.92"/>`
        : '';
      glasses = `
        <g>
          <rect x="-46" y="-18" width="38" height="28" rx="7" fill="${glintP > 0.1 && glintP < 0.9 ? 'rgba(255,255,255,0.55)' : 'rgba(255,255,255,0.18)'}" stroke="${INK}" stroke-width="6"/>
          <rect x="8" y="-18" width="38" height="28" rx="7" fill="${glintP > 0.1 && glintP < 0.9 ? 'rgba(255,255,255,0.55)' : 'rgba(255,255,255,0.18)'}" stroke="${INK}" stroke-width="6"/>
          <line x1="-8" y1="-5" x2="8" y2="-5" stroke="${INK}" stroke-width="6"/>
          ${glint}
        </g>
      `;
    }

    return `${extras}${brows}${eyes}${mouth}${glasses}`;
  }

  // Protagonist: 嘉豪 (spiky black hair + glasses + glowing blue devil horns + black puffer jacket)
  function drawJiahao(opts = {}) {
    const {
      x = 960, y = 760, scale = 1, flip = false,
      expr = 'smug', pose = 'stand', t = 0, talking = false,
      horns = true, glintP = 0
    } = opts;
    const bounce = pose === 'kneel_slide' ? 0 : Math.sin(t * 6.5) * 4;
    const sx = flip ? -scale : scale;

    // Legs & Torso depending on pose
    let bodySVG = '';
    if (pose === 'kneel_slide') {
      // Dramatic sliding knee-drop pose!
      bodySVG = `
        <!-- Back trailing legs -->
        <path d="M -30 80 L -115 110 L -150 92" fill="none" stroke="#1E293B" stroke-width="34" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M -30 80 L -115 110 L -150 92" fill="none" stroke="${INK}" stroke-width="44" stroke-linecap="round" stroke-linejoin="round" opacity="0.25"/>
        <!-- Front kneeling shin -->
        <path d="M 15 80 L -25 135 L -95 135" fill="none" stroke="#0F172A" stroke-width="36" stroke-linecap="round" stroke-linejoin="round"/>
        <!-- Black puffer jacket torso leaning slightly forward -->
        <g transform="rotate(14 0 20)">
          <rect x="-66" y="-42" width="132" height="140" rx="34" fill="#1F2437" stroke="${INK}" stroke-width="7"/>
          <line x1="-62" y1="0" x2="62" y2="0" stroke="#111320" stroke-width="5"/>
          <line x1="-64" y1="44" x2="64" y2="44" stroke="#111320" stroke-width="5"/>
          <line x1="0" y1="-40" x2="0" y2="96" stroke="#F59E0B" stroke-width="5"/>
          <!-- Clasped pleading arms thrust forward -->
          <path d="M 48 -6 L 118 20 L 95 45" fill="none" stroke="#1F2437" stroke-width="30" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M 48 -6 L 118 20 L 95 45" fill="none" stroke="${INK}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>
          <circle cx="116" cy="24" r="18" fill="#FDE0C6" stroke="${INK}" stroke-width="6"/>
        </g>
      `;
    } else {
      // Standing / push_glasses / hold_phone
      let rightArm = `<path d="M 56 -10 Q 92 38 76 86" fill="none" stroke="#1F2437" stroke-width="30" stroke-linecap="round"/>
                      <circle cx="76" cy="90" r="17" fill="#FDE0C6" stroke="${INK}" stroke-width="6"/>`;
      let leftArm = `<path d="M -56 -10 Q -92 38 -76 86" fill="none" stroke="#1F2437" stroke-width="30" stroke-linecap="round"/>
                     <circle cx="-76" cy="90" r="17" fill="#FDE0C6" stroke="${INK}" stroke-width="6"/>`;

      if (pose === 'push_glasses') {
        const pushLift = Math.sin(clamp((t % 3) / 1.5) * Math.PI) * 8;
        rightArm = `
          <path d="M 54 -10 Q 108 -30 56 ${(-102 - pushLift).toFixed(1)}" fill="none" stroke="#1F2437" stroke-width="28" stroke-linecap="round"/>
          <path d="M 54 -10 Q 108 -30 56 ${(-102 - pushLift).toFixed(1)}" fill="none" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>
          <circle cx="52" cy="${(-106 - pushLift).toFixed(1)}" r="16" fill="#FDE0C6" stroke="${INK}" stroke-width="6"/>
        `;
      } else if (pose === 'hold_phone') {
        rightArm = `
          <path d="M 54 -10 Q 112 -22 142 -48" fill="none" stroke="#1F2437" stroke-width="28" stroke-linecap="round"/>
          <circle cx="144" cy="-50" r="17" fill="#FDE0C6" stroke="${INK}" stroke-width="6"/>
        `;
      }

      bodySVG = `
        <!-- Legs -->
        <rect x="-42" y="96" width="32" height="92" rx="14" fill="#1E293B" stroke="${INK}" stroke-width="6"/>
        <rect x="10" y="96" width="32" height="92" rx="14" fill="#1E293B" stroke="${INK}" stroke-width="6"/>
        <ellipse cx="-26" cy="190" rx="24" ry="12" fill="#F8FAFC" stroke="${INK}" stroke-width="6"/>
        <ellipse cx="26" cy="190" rx="24" ry="12" fill="#F8FAFC" stroke="${INK}" stroke-width="6"/>
        ${leftArm}
        <!-- Black Puffer Jacket -->
        <rect x="-68" y="-36" width="136" height="148" rx="36" fill="#1F2437" stroke="${INK}" stroke-width="7"/>
        <path d="M -64 12 Q 0 22 64 12" fill="none" stroke="#0F1322" stroke-width="5"/>
        <path d="M -66 58 Q 0 68 66 58" fill="none" stroke="#0F1322" stroke-width="5"/>
        <line x1="0" y1="-32" x2="0" y2="108" stroke="#F59E0B" stroke-width="5"/>
        <!-- Collar -->
        <path d="M -36 -36 Q 0 -10 36 -36" fill="#334155" stroke="${INK}" stroke-width="6"/>
        ${rightArm}
      `;
    }

    const headY = pose === 'kneel_slide' ? -102 : -106;
    const headX = pose === 'kneel_slide' ? 24 : 0;

    // Glowing blue devil-horn headband (sharp curved devil horns!)
    const hornSVG = horns ? `
      <g filter="url(#neonBlue)">
        <path d="M -52 -42 Q 0 -74 52 -42" fill="none" stroke="#38BDF8" stroke-width="8" stroke-linecap="round"/>
        <path d="M -44 -54 Q -62 -92 -34 -118 Q -38 -86 -16 -60 Z" fill="url(#hornGlow)" stroke="#E0F2FE" stroke-width="4" stroke-linejoin="round"/>
        <path d="M 44 -54 Q 62 -92 34 -118 Q 38 -86 16 -60 Z" fill="url(#hornGlow)" stroke="#E0F2FE" stroke-width="4" stroke-linejoin="round"/>
      </g>
    ` : '';

    return `
      <g transform="translate(${x.toFixed(1)}, ${(y + bounce).toFixed(1)}) scale(${sx.toFixed(3)}, ${scale.toFixed(3)})" filter="url(#dropShadow)">
        ${bodySVG}
        <!-- Head -->
        <g transform="translate(${headX}, ${headY})">
          <!-- Ears -->
          <circle cx="-62" cy="4" r="14" fill="#FDE0C6" stroke="${INK}" stroke-width="6"/>
          <circle cx="62" cy="4" r="14" fill="#FDE0C6" stroke="${INK}" stroke-width="6"/>
          <!-- Face shape -->
          <rect x="-60" y="-60" width="120" height="122" rx="52" fill="#FDE0C6" stroke="${INK}" stroke-width="7"/>
          <!-- Spiky black hair -->
          <path d="M -62 -16 C -66 -62 -36 -82 0 -76 C 36 -82 66 -62 62 -16 L 50 -36 L 34 -22 L 16 -44 L 0 -24 L -18 -46 L -34 -24 L -50 -38 Z" fill="#181A26" stroke="${INK}" stroke-width="6" stroke-linejoin="round"/>
          <!-- Tiny chin stubble -->
          <line x1="-10" y1="54" x2="-6" y2="57" stroke="#78716C" stroke-width="3" stroke-linecap="round"/>
          <line x1="0" y1="55" x2="2" y2="58" stroke="#78716C" stroke-width="3" stroke-linecap="round"/>
          <line x1="10" y1="54" x2="7" y2="57" stroke="#78716C" stroke-width="3" stroke-linecap="round"/>
          ${hornSVG}
          ${drawFace(expr, t, talking, true, glintP)}
        </g>
      </g>
    `;
  }

  // Uncle (purple plaid scarf + dark coat + balding cute uncle)
  function drawUncle(opts = {}) {
    const {
      x = 1320, y = 760, scale = 1, flip = false,
      expr = 'neutral', pose = 'stand', t = 0, talking = false
    } = opts;
    const bounce = Math.sin(t * 5.2 + 1) * 3;
    const sx = flip ? -scale : scale;

    const redPackArm = pose === 'offer_redpack' ? `
      <g>
        <path d="M -56 0 Q -120 12 -156 -16" fill="none" stroke="#27272A" stroke-width="30" stroke-linecap="round"/>
        <circle cx="-156" cy="-16" r="18" fill="#F9D5B5" stroke="${INK}" stroke-width="6"/>
        <!-- Giant Glowing Red Envelope -->
        <g transform="translate(-192, -38) rotate(-14)">
          <circle cx="0" cy="0" r="68" fill="url(#goldAura)"/>
          <rect x="-36" y="-50" width="72" height="100" rx="10" fill="url(#redPackGrad)" stroke="#FDE047" stroke-width="5"/>
          <path d="M -36 -20 Q 0 12 36 -20" fill="none" stroke="#FDE047" stroke-width="4"/>
          <circle cx="0" cy="-4" r="16" fill="#FDE047" stroke="#B45309" stroke-width="3"/>
          <text x="0" y="3" text-anchor="middle" fill="#B91C1C" font-size="20" font-weight="900" font-family="Microsoft YaHei, sans-serif">￥</text>
        </g>
      </g>
    ` : `
      <path d="M -56 0 Q -92 44 -76 92" fill="none" stroke="#27272A" stroke-width="30" stroke-linecap="round"/>
      <circle cx="-76" cy="94" r="17" fill="#F9D5B5" stroke="${INK}" stroke-width="6"/>
    `;

    return `
      <g transform="translate(${x.toFixed(1)}, ${(y + bounce).toFixed(1)}) scale(${sx.toFixed(3)}, ${scale.toFixed(3)})" filter="url(#dropShadow)">
        <!-- Legs -->
        <rect x="-42" y="102" width="34" height="88" rx="14" fill="#18181B" stroke="${INK}" stroke-width="6"/>
        <rect x="8" y="102" width="34" height="88" rx="14" fill="#18181B" stroke="${INK}" stroke-width="6"/>
        <!-- Right Arm -->
        <path d="M 56 0 Q 92 44 76 92" fill="none" stroke="#27272A" stroke-width="30" stroke-linecap="round"/>
        <circle cx="76" cy="94" r="17" fill="#F9D5B5" stroke="${INK}" stroke-width="6"/>
        <!-- Rich Dark Coat -->
        <rect x="-72" y="-36" width="144" height="156" rx="34" fill="#27272A" stroke="${INK}" stroke-width="7"/>
        <circle cx="0" cy="24" r="6" fill="#F59E0B"/>
        <circle cx="0" cy="64" r="6" fill="#F59E0B"/>
        <!-- Signature Purple Plaid Scarf -->
        <rect x="-54" y="-44" width="108" height="36" rx="14" fill="#7E22CE" stroke="${INK}" stroke-width="6"/>
        <rect x="14" y="-22" width="34" height="88" rx="10" fill="#9333EA" stroke="${INK}" stroke-width="6"/>
        <line x1="-42" y1="-26" x2="42" y2="-26" stroke="#C084FC" stroke-width="4"/>
        <line x1="25" y1="-16" x2="25" y2="60" stroke="#C084FC" stroke-width="4"/>
        ${redPackArm}
        <!-- Head -->
        <g transform="translate(0, -108)">
          <circle cx="-62" cy="6" r="14" fill="#F9D5B5" stroke="${INK}" stroke-width="6"/>
          <circle cx="62" cy="6" r="14" fill="#F9D5B5" stroke="${INK}" stroke-width="6"/>
          <rect x="-60" y="-58" width="120" height="120" rx="52" fill="#F9D5B5" stroke="${INK}" stroke-width="7"/>
          <!-- Balding side hair + shiny scalp highlight -->
          <path d="M -62 -8 C -64 -34 -50 -48 -42 -36 C -48 -20 -48 -6 -56 2 Z" fill="#3F3F46" stroke="${INK}" stroke-width="5"/>
          <path d="M 62 -8 C 64 -34 50 -48 42 -36 C 48 -20 48 -6 56 2 Z" fill="#3F3F46" stroke="${INK}" stroke-width="5"/>
          <ellipse cx="-16" cy="-42" rx="18" ry="8" fill="#FFFFFF" opacity="0.55" transform="rotate(-15 -16 -42)"/>
          ${drawFace(expr, t, talking, false, 0)}
        </g>
      </g>
    `;
  }

  // Auntie (red fur-collar coat + chestnut bob)
  function drawAuntie(opts = {}) {
    const { x = 1520, y = 768, scale = 0.94, expr = 'shock', t = 0 } = opts;
    const bounce = Math.sin(t * 5.2 + 2) * 3;
    return `
      <g transform="translate(${x.toFixed(1)}, ${(y + bounce).toFixed(1)}) scale(${scale})" filter="url(#dropShadow)">
        <rect x="-34" y="102" width="28" height="84" rx="12" fill="#18181B" stroke="${INK}" stroke-width="6"/>
        <rect x="6" y="102" width="28" height="84" rx="12" fill="#18181B" stroke="${INK}" stroke-width="6"/>
        <!-- Red Coat -->
        <path d="M -56 -32 L 56 -32 L 72 118 L -72 118 Z" fill="#DC2626" stroke="${INK}" stroke-width="7" stroke-linejoin="round"/>
        <!-- Fluffy Fur Collar -->
        <ellipse cx="0" cy="-30" rx="58" ry="22" fill="#FDE68A" stroke="${INK}" stroke-width="6"/>
        <!-- Head -->
        <g transform="translate(0, -104)">
          <path d="M -68 24 C -74 -58 -36 -74 0 -70 C 36 -74 74 -58 68 24 Z" fill="#5C2D16" stroke="${INK}" stroke-width="6"/>
          <rect x="-54" y="-52" width="108" height="112" rx="48" fill="#FDE4CF" stroke="${INK}" stroke-width="6"/>
          <path d="M -54 -14 Q -10 -46 54 -14 C 50 -52 -50 -52 -54 -14 Z" fill="#5C2D16" stroke="${INK}" stroke-width="5"/>
          <circle cx="-54" cy="20" r="7" fill="#FFFBEB" stroke="${INK}" stroke-width="3"/>
          <circle cx="54" cy="20" r="7" fill="#FFFBEB" stroke="${INK}" stroke-width="3"/>
          ${drawFace(expr, t, false, false, 0)}
        </g>
      </g>
    `;
  }

  // Roommate character (3 variants: 'orange', 'curly', 'navy')
  // 室友 / 同事 / 路人。pose：stand clap cheer point hold_laugh hold_phone；half: true 只画上半身（特写、躲在东西后面）
  function drawRoommate(variant, opts = {}) {
    const { x = 500, y = 760, scale = 0.85, expr = 'jaw_drop', t = 0, pose = 'stand', flip = false, half = false,
      talking = false, shoeColor = '#F8FAFC' } = opts;
    const cfg = {
      orange: { coat: '#F97316', hair: '#1E1B4B', wide: 78, glasses: false, curly: false },
      curly: { coat: '#334155', hair: '#27272A', wide: 62, glasses: true, curly: true },
      navy: { coat: '#1D4ED8', hair: '#18181B', wide: 64, glasses: false, curly: false },
    }[variant];
    const w = cfg.wide;
    const skin = '#FDE0C6';
    const bounce = Math.sin(t * 7 + x) * 3;
    const hairSVG = cfg.curly
      ? `<circle cx="-40" cy="-48" r="24" fill="${cfg.hair}" stroke="${INK}" stroke-width="5"/>
         <circle cx="0" cy="-58" r="26" fill="${cfg.hair}" stroke="${INK}" stroke-width="5"/>
         <circle cx="40" cy="-48" r="24" fill="${cfg.hair}" stroke="${INK}" stroke-width="5"/>`
      : `<path d="M -58 -16 C -60 -66 60 -66 58 -16 Q 0 -38 -58 -16 Z" fill="${cfg.hair}" stroke="${INK}" stroke-width="6"/>`;

    const arm = (d) => `
      <path d="${d}" fill="none" stroke="${INK}" stroke-width="32" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="${d}" fill="none" stroke="${cfg.coat}" stroke-width="22" stroke-linecap="round" stroke-linejoin="round"/>`;
    const hand = (hx, hy) => `<circle cx="${hx.toFixed(1)}" cy="${hy.toFixed(1)}" r="13" fill="${skin}" stroke="${INK}" stroke-width="5"/>`;
    const phone = (px, py, rot) => `
      <g transform="translate(${px.toFixed(1)}, ${py.toFixed(1)}) rotate(${rot})">
        <rect x="-15" y="-24" width="30" height="48" rx="6" fill="#0F172A" stroke="${INK}" stroke-width="4"/>
        <rect x="-10" y="-18" width="20" height="34" rx="3" fill="#38BDF8"/>
      </g>`;
    const downL = `${arm(`M ${-w + 4} -2 Q ${-w - 24} 38 ${-w - 10} 78`)}${hand(-w - 10, 80)}`;
    const downR = `${arm(`M ${w - 4} -2 Q ${w + 24} 38 ${w + 10} 78`)}${hand(w + 10, 80)}`;

    let arms = downL + downR;
    if (pose === 'clap') {
      const gap = 4 + 16 * Math.abs(Math.sin(t * 16 + x));
      arms = `${arm(`M ${-w + 4} 2 Q ${-w - 24} 28 ${(-gap - 10).toFixed(1)} 8`)}${arm(`M ${w - 4} 2 Q ${w + 24} 28 ${(gap + 10).toFixed(1)} 8`)}
        ${hand(-gap - 8, 6)}${hand(gap + 8, 6)}`;
    } else if (pose === 'cheer') {
      const wv = Math.sin(t * 14 + x) * 6;
      arms = `${arm(`M ${-w + 4} -2 Q ${-w - 40} -30 ${(-w - 26 - wv).toFixed(1)} -100`)}${hand(-w - 26 - wv, -104)}
        ${arm(`M ${w - 4} -2 Q ${w + 40} -30 ${(w + 26 + wv).toFixed(1)} -100`)}${hand(w + 26 + wv, -104)}`;
    } else if (pose === 'point') {
      arms = `${downL}${arm(`M ${w - 4} -4 Q ${w + 36} -12 ${w + 72} -24`)}
        <rect x="${w + 78}" y="-30" width="28" height="12" rx="6" fill="${skin}" stroke="${INK}" stroke-width="4.5"/>${hand(w + 76, -24)}`;
    } else if (pose === 'hold_laugh') {
      arms = `${arm(`M ${-w + 6} 6 Q ${-w - 38} -34 -18 -76`)}${arm(`M ${w - 6} 6 Q ${w + 38} -34 18 -76`)}${hand(-16, -76)}${hand(16, -76)}`;
    } else if (pose === 'hold_phone') {
      arms = `${downL}${arm(`M ${w - 4} -2 Q ${w + 30} 30 42 26`)}${phone(34, 6, -6)}${hand(44, 28)}`;
    }

    const legs = half ? '' : `
      <ellipse cx="0" cy="192" rx="64" ry="12" fill="#000" opacity="0.22"/>
      <rect x="-38" y="96" width="30" height="84" rx="13" fill="#1E293B" stroke="${INK}" stroke-width="6"/>
      <rect x="8" y="96" width="30" height="84" rx="13" fill="#1E293B" stroke="${INK}" stroke-width="6"/>
      <ellipse cx="-24" cy="182" rx="24" ry="11" fill="${shoeColor}" stroke="${INK}" stroke-width="6"/>
      <ellipse cx="24" cy="182" rx="24" ry="11" fill="${shoeColor}" stroke="${INK}" stroke-width="6"/>`;
    return `
      <g transform="translate(${x.toFixed(1)}, ${y.toFixed(1)}) scale(${flip ? -scale : scale}, ${scale})" filter="url(#dropShadow)">
        ${legs}
        <g transform="translate(0, ${bounce.toFixed(1)})">
          <rect x="-${w}" y="-34" width="${w * 2}" height="145" rx="34" fill="${cfg.coat}" stroke="${INK}" stroke-width="7"/>
          <g transform="translate(0, -104)">
            <rect x="-56" y="-56" width="112" height="114" rx="48" fill="${skin}" stroke="${INK}" stroke-width="7"/>
            ${hairSVG}
            ${drawFace(expr, t, talking, cfg.glasses, 0)}
          </g>
          ${arms}
        </g>
      </g>
    `;
  }

  // Stylized Vector WeChat QR Phone close-up
  function drawQRPhone(x, y, scale = 1, rot = -6, label = '扫码转账') {
    // Deterministic crisp QR pattern
    let qrCells = '';
    const pattern = [
      '1111101011111',
      '1000100110001',
      '1010101010101',
      '1000100110001',
      '1111101011111',
      '0000001100000',
      '1011010110101',
      '0100111001010',
      '1111101010111',
      '1000100101001',
      '1010101110101',
      '1000101001010',
      '1111101101101',
    ];
    const cell = 13;
    const ox = - (13 * cell) / 2;
    const oy = -70;
    for (let r = 0; r < 13; r++) {
      for (let c = 0; c < 13; c++) {
        if (pattern[r][c] === '1') {
          qrCells += `<rect x="${(ox + c * cell).toFixed(1)}" y="${(oy + r * cell).toFixed(1)}" width="${cell - 1}" height="${cell - 1}" rx="2" fill="#14532D"/>`;
        }
      }
    }
    return `
      <g transform="translate(${x},${y}) rotate(${rot}) scale(${scale})" filter="url(#dropShadow)">
        <rect x="-145" y="-235" width="290" height="470" rx="34" fill="#111827" stroke="${INK}" stroke-width="9"/>
        <rect x="-126" y="-210" width="252" height="420" rx="22" fill="url(#wechatGreen)"/>
        <rect x="-42" y="-200" width="84" height="12" rx="6" fill="#0F172A"/>
        <text x="0" y="-146" text-anchor="middle" fill="#FFFFFF" font-size="28" font-weight="900" font-family="Microsoft YaHei, Noto Sans SC, sans-serif">微信收款</text>
        <rect x="-102" y="-120" width="204" height="256" rx="16" fill="#FFFFFF" stroke="#166534" stroke-width="4"/>
        ${qrCells}
        <text x="0" y="122" text-anchor="middle" fill="#15803D" font-size="20" font-weight="900" font-family="Microsoft YaHei, Noto Sans SC, sans-serif">扫一扫 向我付钱</text>
        <rect x="-112" y="152" width="224" height="44" rx="12" fill="#FFE066" stroke="${INK}" stroke-width="4"/>
        <text x="0" y="182" text-anchor="middle" fill="${INK}" font-size="22" font-weight="900" font-family="Microsoft YaHei, Noto Sans SC, sans-serif">${label}</text>
      </g>
    `;
  }

  // Big Douyin Hook Title (center screen, red or yellow, super thick black stroke)
  function drawHookTitle(lines, color = '#FFE066', scale = 1, yBase = 470) {
    return `
      <g transform="translate(960, ${yBase}) scale(${scale.toFixed(3)})">
        ${lines.map((line, i) => `
          <text x="0" y="${i * 124}" text-anchor="middle"
                font-family="Microsoft YaHei, Noto Sans SC, SimHei, sans-serif"
                font-size="108" font-weight="900"
                fill="${color}" stroke="#000000" stroke-width="24"
                stroke-linejoin="round" paint-order="stroke fill">${line}</text>
        `).join('')}
      </g>
    `;
  }

  // Bottom single-line Douyin narration subtitle (bold white + thick black outline, no box)
  function drawBottomSubtitle(text) {
    if (!text) return '';
    return `
      <g>
        <text x="960" y="998" text-anchor="middle"
              font-family="Microsoft YaHei, Noto Sans SC, SimHei, sans-serif"
              font-size="62" font-weight="900"
              fill="#FFFFFF" stroke="#000000" stroke-width="16"
              stroke-linejoin="round" paint-order="stroke fill">${text}</text>
      </g>
    `;
  }

  // 封面的红胶囊 + 主标题 + 副标题；标题太宽时自动缩小
  function coverTitles(ratio, cov) {
    const v = ratio === '3x4';
    const k = v ? '3x4' : '16x9';
    const W = v ? 1080 : 1920;
    const cx = W / 2;
    const width = s => [...String(s)].reduce((n, c) => n + (c.charCodeAt(0) < 256 ? 0.56 : 1), 0);
    const size = (s, max) => Math.min(max, Math.floor((W - 110) / Math.max(1, width(s))));
    const font = 'font-family="Microsoft YaHei, Noto Sans SC, SimHei, sans-serif" font-weight="900" text-anchor="middle"';
    const pill = cov['pill_' + k] || '', title = cov['title_' + k] || '', sub = cov['subtitle_' + k] || '';
    const ps = v ? 44 : 38;
    const pw = width(pill) * ps + 90;
    const y = v ? { p: 96, ph: 78, t: 295, s: 405 } : { p: 48, ph: 68, t: 232, s: 328 };
    return `
      ${pill ? `<rect x="${cx - pw / 2}" y="${y.p}" width="${pw}" height="${y.ph}" rx="${y.ph / 2}" fill="#FF3B3B" stroke="#000" stroke-width="8"/>
      <text x="${cx}" y="${y.p + y.ph / 2 + ps * 0.36}" ${font} fill="#FFFFFF" font-size="${ps}">${pill}</text>` : ''}
      <text x="${cx}" y="${y.t}" ${font} fill="#FFE066" stroke="#000" stroke-width="${v ? 22 : 24}" stroke-linejoin="round" paint-order="stroke fill" font-size="${size(title, v ? 124 : 116)}">${title}</text>
      <text x="${cx}" y="${y.s}" ${font} fill="#FFFFFF" stroke="#000" stroke-width="17" stroke-linejoin="round" paint-order="stroke fill" font-size="${size(sub, 64)}">${sub}</text>`;
  }

  // 作者水印接口：text 为空就什么都不画
  function drawWatermark(cfg, w, h) {
    const { text = '', position = 'top-left', opacity = 0.6, size = 30 } = cfg || {};
    if (!String(text).trim()) return '';
    const [v, side] = position.split('-');
    const x = side === 'right' ? w - 40 : 40;
    const y = v === 'bottom' ? h - 32 : 32 + size;
    return `<text x="${x}" y="${y}" text-anchor="${side === 'right' ? 'end' : 'start'}" opacity="${opacity}"
      font-family="Microsoft YaHei, Noto Sans SC, SimHei, sans-serif" font-size="${size}" font-weight="700"
      fill="#FFFFFF" stroke="#000000" stroke-width="5" stroke-linejoin="round" paint-order="stroke fill">${text}</text>`;
  }

  // 念到某个短语的时刻（段内秒数）。短语照 script.md 原文写；找不到时用 fallback，并在出关键帧时报出来
  function when(seg, phrase, fallback = 0) {
    const k = seg && seg.text ? seg.text.indexOf(phrase) : -1;
    if (k < 0 || !seg.char_t) {
      window.__storyWarnings = window.__storyWarnings || {};
      window.__storyWarnings[`${seg ? seg.id : '?'}：口播里找不到短语「${phrase}」`] = true;
      return fallback;
    }
    return seg.char_t[k];
  }

  window.StoryArt = {
    when, coverTitles, drawWatermark,
    INK, clamp, lerp, easeOut, easeInOut, prog, lin, shake, camera,
    svgDefs, drawNightPlazaBG, drawFirework, drawSpeedlines,
    drawSparkle, drawAngerVein, drawSweatDrop,
    drawJiahao, drawUncle, drawAuntie, drawRoommate, drawQRPhone,
    drawHookTitle, drawBottomSubtitle,
  };
})();
