// 5 Animated Scenes for "今日副本：你在跨年夜认爹" (Route 2: 100% SVG+JS Vector Animation)
(function () {
  const A = window.StoryArt;

  function renderSeg01(t, dur, talking, seg) {
    // 0.0-2.1s: Romantic fireworks couple + RED hook title "别人跨年放烟花"
    // 2.1-4.1s: Protagonist plaza knee-slide + YELLOW hook title "你在广场认爹" + camera shake
    // 4.1-end: Vertical 3-panel split showing 3 shocked roommates + YELLOW title "今日副本：跨年夜认爹"
    if (t < 2.1) {
      const z = 1 + 0.05 * (t / 2.1);
      const pop = 0.78 + 0.22 * A.prog(t, 0, 0.25);
      return `
        <g transform="translate(960,540) scale(${z.toFixed(4)}) translate(-960,-540)">
          ${A.drawNightPlazaBG(t, { clockText: '23:59' })}
          ${A.drawFirework(380, 220, t, 0.05, '#FF6B9D', 175)}
          ${A.drawFirework(1480, 200, t, 0.35, '#FFE066', 195)}
          ${A.drawFirework(960, 180, t, 0.75, '#4CC9F0', 160)}
          <!-- Romantic couple silhouettes holding sparklers -->
          <g transform="translate(960, 740)">
            <ellipse cx="0" cy="180" rx="220" ry="26" fill="#000" opacity="0.35"/>
            <circle cx="-58" cy="-86" r="46" fill="#1E1B4B" stroke="#FF8FA3" stroke-width="4"/>
            <path d="M -112 160 L -96 -28 Q -58 -48 -18 -28 L -4 160 Z" fill="#1E1B4B" stroke="#FF8FA3" stroke-width="4"/>
            <circle cx="54" cy="-74" r="42" fill="#1E1B4B" stroke="#FFD166" stroke-width="4"/>
            <path d="M 8 160 L 18 -18 Q 54 -36 92 -18 L 108 160 Z" fill="#1E1B4B" stroke="#FFD166" stroke-width="4"/>
            <!-- Sparklers -->
            <line x1="-112" y1="20" x2="-175" y2="-45" stroke="#CBD5E1" stroke-width="5"/>
            <line x1="108" y1="20" x2="170" y2="-45" stroke="#CBD5E1" stroke-width="5"/>
            ${A.drawSparkle(-178, -48, 38, '#FFE066', t * 2)}
            ${A.drawSparkle(173, -48, 38, '#FFE066', t * 2 + 1)}
            <!-- Heart floating between them -->
            <path d="M 0 -138 C -16 -166 -54 -144 -28 -114 L 0 -86 L 28 -114 C 54 -144 16 -166 0 -138 Z" fill="#FF4D8D" stroke="#FFF" stroke-width="4" filter="url(#softGlow)"/>
          </g>
        </g>
        ${A.drawHookTitle(['别人跨年放烟花'], '#FF3B3B', pop, 520)}
      `;
    } else if (t < 4.1) {
      const lt = t - 2.1;
      const sh = A.shake(lt, 0, 0.45, 22);
      const z = 1.04 + 0.08 * (lt / 2.0);
      const pop = 0.72 + 0.28 * A.prog(lt, 0, 0.22);
      return `
        <g transform="translate(${(960 + sh.x).toFixed(1)},${(540 + sh.y).toFixed(1)}) scale(${z.toFixed(4)}) translate(-960,-540)">
          ${A.drawNightPlazaBG(t, { clockText: '00:00' })}
          ${A.drawSpeedlines(960, 560, t, '#FFE066', 0.22)}
          <ellipse cx="960" cy="640" rx="560" ry="380" fill="url(#spotWarm)"/>
          ${A.drawJiahao({ x: 820, y: 745, scale: 1.55, expr: 'cry', pose: 'kneel_slide', t, talking: true })}
          ${A.drawUncle({ x: 1380, y: 720, scale: 1.32, expr: 'shock', t })}
          ${A.drawSweatDrop(1265, 525, t, 1.4)}
        </g>
        ${A.drawHookTitle(['你在广场认爹'], '#FFE066', pop, 270)}
      `;
    } else {
      const lt = t - 4.1;
      const p1 = A.prog(lt, 0.0, 0.35);
      const p2 = A.prog(lt, 0.2, 0.55);
      const p3 = A.prog(lt, 0.4, 0.75);
      const pop = 0.8 + 0.2 * A.prog(lt, 0.15, 0.45);
      return `
        <rect x="0" y="0" width="1920" height="1080" fill="#0F172A"/>
        <!-- 3-Panel Vertical Split Wipe showing 3 Roommates -->
        <g>
          <g transform="translate(0, ${((1 - p1) * -1080).toFixed(1)})">
            <rect x="0" y="0" width="634" height="1080" fill="#1E293B"/>
            ${A.drawSpeedlines(317, 540, t, '#F97316', 0.18)}
            ${A.drawRoommate('orange', { x: 317, y: 800, scale: 2.05, expr: 'jaw_drop', t })}
            ${A.drawSweatDrop(145, 380, t, 1.5)}
          </g>
          <g transform="translate(0, ${((1 - p2) * 1080).toFixed(1)})">
            <rect x="643" y="0" width="634" height="1080" fill="#231942"/>
            ${A.drawSpeedlines(960, 540, t, '#38BDF8', 0.18)}
            ${A.drawRoommate('curly', { x: 960, y: 800, scale: 2.05, expr: 'jaw_drop', t })}
            ${A.drawSweatDrop(1135, 360, t + 0.3, 1.5)}
          </g>
          <g transform="translate(0, ${((1 - p3) * -1080).toFixed(1)})">
            <rect x="1286" y="0" width="634" height="1080" fill="#1E1B4B"/>
            ${A.drawSpeedlines(1603, 540, t, '#FFE066', 0.18)}
            ${A.drawRoommate('navy', { x: 1603, y: 800, scale: 2.05, expr: 'jaw_drop', t })}
            ${A.drawSweatDrop(1755, 390, t + 0.6, 1.5)}
          </g>
          <!-- Comic Panel Dividers -->
          <rect x="632" y="0" width="14" height="1080" fill="#000"/>
          <rect x="1275" y="0" width="14" height="1080" fill="#000"/>
        </g>
        ${A.drawHookTitle(['今日副本', '跨年夜在广场认爹'], '#FFE066', pop, 215)}
      `;
    }
  }

  function renderSeg02(t, dur, talking, seg) {
    // Setup: Night market stall, ¥15 glowing devil horns, protagonist smugly pushing glasses with lens glint!
    const z = 1 + 0.06 * A.lin(t, 0, dur);
    const tPush = A.when(seg, '推推眼镜', 6.3);
    const pushPhase = t > tPush;
    const glintP = A.lin(t, tPush + 0.35, tPush + 1.1);
    const auraP = A.prog(t, tPush + 0.9, tPush + 2.0);
    const tagSwing = Math.sin(t * 4.5) * 8;

    return `
      <g transform="translate(960,540) scale(${z.toFixed(4)}) translate(-960,-540)">
        ${A.drawNightPlazaBG(t, { clockText: '23:58' })}
        ${A.drawFirework(1580, 175, t, 1.0, '#FF6B9D', 150)}
        ${A.drawFirework(420, 210, t, 5.8, '#4CC9F0', 165)}

        <!-- Night Market Stall on Left -->
        <g transform="translate(110, 440)">
          <!-- Awning -->
          <path d="M -20 0 L 460 0 L 490 74 L -50 74 Z" fill="#FF4D8D" stroke="${A.INK}" stroke-width="6"/>
          <rect x="30" y="0" width="75" height="74" fill="#FFF1F2"/>
          <rect x="180" y="0" width="75" height="74" fill="#FFF1F2"/>
          <rect x="330" y="0" width="75" height="74" fill="#FFF1F2"/>
          <!-- Stall poles & counter -->
          <rect x="10" y="74" width="16" height="290" fill="#64748B" stroke="${A.INK}" stroke-width="4"/>
          <rect x="415" y="74" width="16" height="290" fill="#64748B" stroke="${A.INK}" stroke-width="4"/>
          <rect x="-10" y="255" width="465" height="125" rx="14" fill="#3B2F63" stroke="${A.INK}" stroke-width="6"/>
          <text x="222" y="330" text-anchor="middle" fill="#FFE066" font-size="38" font-weight="900" font-family="Microsoft YaHei, sans-serif">跨年发光头饰摊</text>
          <!-- Hanging bunny ears & horns on display -->
          <g transform="translate(110, 185)" filter="url(#neonBlue)">
            <ellipse cx="-22" cy="-24" rx="14" ry="34" fill="#FF8FA3" stroke="#FFF" stroke-width="4" transform="rotate(-12 -22 -24)"/>
            <ellipse cx="22" cy="-24" rx="14" ry="34" fill="#FF8FA3" stroke="#FFF" stroke-width="4" transform="rotate(12 22 -24)"/>
          </g>
          <!-- Swinging ¥15 Price Tag -->
          <g transform="translate(325, 115) rotate(${tagSwing.toFixed(1)})">
            <line x1="0" y1="-40" x2="0" y2="0" stroke="#FDE047" stroke-width="4"/>
            <rect x="-82" y="0" width="164" height="86" rx="14" fill="#FFE066" stroke="${A.INK}" stroke-width="6"/>
            <text x="0" y="36" text-anchor="middle" fill="#B91C1C" font-size="24" font-weight="900" font-family="Microsoft YaHei, sans-serif">特价发光角</text>
            <text x="0" y="74" text-anchor="middle" fill="#DC2626" font-size="40" font-weight="900" font-family="Arial, sans-serif">¥15</text>
          </g>
        </g>

        <!-- Background envious passersby holding roses -->
        <g opacity="0.45" transform="translate(1540, 745) scale(0.75)">
          <circle cx="0" cy="-105" r="46" fill="#1E1B4B"/>
          <rect x="-52" y="-42" width="104" height="145" rx="28" fill="#1E1B4B"/>
          <circle cx="-75" cy="-10" r="24" fill="#F43F5E"/>
        </g>

        <!-- Smug Golden Aura when pushing glasses -->
        ${auraP > 0 ? `<g opacity="${(auraP * 0.85).toFixed(2)}">
          <circle cx="1020" cy="620" r="390" fill="url(#goldAura)"/>
          ${A.drawSpeedlines(1020, 600, t, '#FFE066', 0.25)}
        </g>` : ''}

        <!-- Protagonist Center-Right -->
        ${A.drawJiahao({
          x: 1020, y: 670, scale: 1.28,
          expr: pushPhase ? 'smug' : 'happy',
          pose: pushPhase ? 'push_glasses' : 'stand',
          t, talking, horns: true, glintP
        })}

        <!-- Sparkles around protagonist when smug -->
        ${auraP > 0.1 ? `
          ${A.drawSparkle(790, 410, 42 * auraP, '#FFE066', t)}
          ${A.drawSparkle(1260, 440, 36 * auraP, '#9BF6FF', t + 0.5)}
          ${A.drawSparkle(1210, 640, 30 * auraP, '#FFE066', t + 1.1)}
        ` : ''}
      </g>
    `;
  }

  function renderSeg03(t, dur, talking, seg) {
    // Escalation: Countdown 00:00 -> Crowd surge -> Epic knee-slide with sparks -> "爸！！！" + big shake
    // 时间都挂在口播短语上，重配音后自动跟着变
    const tC = A.when(seg, '猛地一挤', 2.1);
    const tS = A.when(seg, '直接一个', 4.05);
    const tD = A.when(seg, '爸', 9.0);
    const clock = t > 0.4 ? '00:00' : '23:59';
    const crowdPushP = A.prog(t, tC - 0.3, tC + 1.5);
    const slideP = A.prog(t, tS - 0.1, tS + 1.35);
    const shoutOn = t > tD - 0.05;
    const sh1 = A.shake(t, tS + 1.25, 0.55, 22);
    const sh2 = A.shake(t, tD, 0.85, 28);
    const sx = sh1.x + sh2.x;
    const sy = sh1.y + sh2.y;
    const zoom = 1 + 0.06 * A.lin(t, tS + 1.6, tD) + 0.08 * A.prog(t, tD - 0.2, tD + 0.5);

    const jx = A.lerp(220, 880, slideP);
    const jy = 765 - Math.sin(slideP * Math.PI) * 55;

    // Friction sparks & dust trail during slide
    let trail = '';
    if (t > tS - 0.1 && t < tS + 2.0) {
      const fade = t > tS + 1.3 ? A.clamp(1 - (t - tS - 1.3) / 0.7) : 1;
      trail = `
        <g opacity="${fade.toFixed(2)}">
          <ellipse cx="${(jx - 130).toFixed(1)}" cy="865" rx="95" ry="26" fill="#E2E8F0" opacity="0.65"/>
          <ellipse cx="${(jx - 220).toFixed(1)}" cy="852" rx="60" ry="20" fill="#CBD5E1" opacity="0.45"/>
          <path d="M ${(jx - 70).toFixed(1)} 855 L ${(jx - 160).toFixed(1)} 825 L ${(jx - 115).toFixed(1)} 865 L ${(jx - 195).toFixed(1)} 885" fill="none" stroke="#F97316" stroke-width="8" stroke-linecap="round"/>
          ${A.drawSparkle(jx - 90, 830, 26, '#FFE066', t * 3)}
        </g>
      `;
    }

    // Crowd push wave arrows from left
    let pushWave = '';
    if (t > tC - 0.4 && t < tC + 2.4) {
      const op = t < tC + 1.5 ? crowdPushP : A.clamp(1 - (t - tC - 1.5) / 0.9);
      const px = A.lerp(-180, 140, crowdPushP);
      pushWave = `
        <g transform="translate(${px.toFixed(1)}, 0)" opacity="${(op * 0.9).toFixed(2)}">
          <!-- Crowd silhouette wall -->
          <circle cx="95" cy="590" r="56" fill="#1E293B" stroke="${A.INK}" stroke-width="5"/>
          <rect x="25" y="645" width="140" height="230" rx="35" fill="#1E293B" stroke="${A.INK}" stroke-width="5"/>
          <circle cx="215" cy="625" r="52" fill="#334155" stroke="${A.INK}" stroke-width="5"/>
          <rect x="150" y="675" width="130" height="210" rx="35" fill="#334155" stroke="${A.INK}" stroke-width="5"/>
          <!-- Giant comic push arrows -->
          <path d="M 160 520 L 340 520 L 315 490 M 340 520 L 315 550" fill="none" stroke="#EF4444" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M 210 610 L 395 610 L 370 580 M 395 610 L 370 640" fill="none" stroke="#F97316" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"/>
          <text x="270" y="468" text-anchor="middle" fill="#FFE066" stroke="#000" stroke-width="10" paint-order="stroke fill" font-size="44" font-weight="900" font-family="Microsoft YaHei, sans-serif">人潮推挤!</text>
        </g>
      `;
    }

    // Giant "爸！！！" comic shout burst
    const shoutPop = A.prog(t, tD - 0.05, tD + 0.3);
    const shoutBubble = shoutOn ? `
      <g transform="translate(1055, 345) scale(${(0.4 + 0.6 * shoutPop).toFixed(3)})">
        <polygon points="0,-145 48,-90 135,-125 110,-45 195,-20 120,38 165,115 72,90 25,155 -28,96 -118,132 -95,48 -185,15 -112,-35 -150,-118 -58,-85"
                 fill="#FFE066" stroke="${A.INK}" stroke-width="10" stroke-linejoin="round"/>
        <text x="6" y="34" text-anchor="middle" fill="#DC2626" stroke="#000" stroke-width="12" paint-order="stroke fill"
              font-size="112" font-weight="900" font-family="Microsoft YaHei, SimHei, sans-serif">爸!!!</text>
      </g>
    ` : '';

    return `
      <g transform="translate(${(960 + sx).toFixed(1)},${(540 + sy).toFixed(1)}) scale(${zoom.toFixed(4)}) translate(-960,-540)">
        ${A.drawNightPlazaBG(t, { clockText: clock })}
        ${A.drawFirework(320, 210, t, 0.35, '#FFE066', 180)}
        ${A.drawFirework(960, 170, t, 0.55, '#FF4D8D', 200)}
        ${A.drawFirework(1580, 210, t, 0.85, '#4CC9F0', 185)}
        ${shoutOn ? A.drawSpeedlines(960, 540, t, '#FF4D8D', 0.25) : ''}

        <!-- Distant Roommates watching in horror -->
        <g opacity="0.88">
          ${A.drawRoommate('orange', { x: 430, y: 695, scale: 0.62, expr: t > tS + 1.0 ? 'jaw_drop' : 'neutral', t })}
          ${A.drawRoommate('curly', { x: 545, y: 695, scale: 0.62, expr: t > tS + 1.0 ? 'jaw_drop' : 'neutral', t })}
          ${A.drawRoommate('navy', { x: 655, y: 695, scale: 0.62, expr: t > tS + 1.0 ? 'jaw_drop' : 'neutral', t })}
        </g>

        ${pushWave}
        ${trail}

        <!-- Uncle & Auntie on right -->
        ${A.drawAuntie({ x: 1585, y: 745, scale: 1.18, expr: t > tS + 1.1 ? 'shock' : 'happy', t })}
        ${A.drawUncle({ x: 1360, y: 745, scale: 1.28, expr: t > tS + 1.1 ? 'shock' : 'happy', t })}
        ${t > tS + 1.2 ? A.drawSweatDrop(1250, 560, t, 1.3) : ''}

        <!-- Protagonist knee-sliding right up to Uncle! -->
        ${A.drawJiahao({
          x: jx, y: jy, scale: 1.35,
          expr: t > tS - 0.2 ? 'cry' : 'panic',
          pose: t > tS - 0.2 ? 'kneel_slide' : 'stand',
          t, talking
        })}
        ${shoutBubble}
      </g>
    `;
  }

  function renderSeg04(t, dur, talking, seg) {
    // Twist:
    // before「反手」: Dead silence freeze, cold blue tint, drifting wind lines, 3 roommates' souls float out
    // after: Warm spotlight! Uncle smiles & pulls out glowing thick red envelope!
    const tW = A.when(seg, '反手', 5.6) - 0.1;
    const tR = A.when(seg, '红包', 7.2);
    if (t < tW) {
      const windX = ((t * 480) % 2300) - 200;
      const soulY = -30 - t * 32;
      const soulOp = A.clamp(t / 1.2) * 0.78;
      return `
        ${A.drawNightPlazaBG(t, { clockText: '00:00', cold: true })}
        <!-- Cold wind lines -->
        <g stroke="#94A3B8" stroke-width="5" stroke-linecap="round" opacity="0.55" fill="none">
          <path d="M ${windX.toFixed(1)} 280 Q ${(windX + 120).toFixed(1)} 260 ${(windX + 240).toFixed(1)} 285 T ${(windX + 380).toFixed(1)} 260"/>
          <path d="M ${(windX - 420).toFixed(1)} 420 Q ${(windX - 280).toFixed(1)} 400 ${(windX - 140).toFixed(1)} 425"/>
        </g>

        <!-- 3 Roommates with souls floating upward -->
        ${['orange', 'curly', 'navy'].map((v, i) => {
          const rx = 460 + i * 500;
          return `
            ${A.drawRoommate(v, { x: rx, y: 745, scale: 1.34, expr: 'white_eyes', t })}
            <g transform="translate(${rx}, ${(480 + soulY).toFixed(1)})" opacity="${soulOp.toFixed(2)}">
              <path d="M -38 10 C -42 -42 42 -42 38 10 C 32 34 18 22 0 42 C -18 22 -32 34 -38 10 Z" fill="#E0F2FE" stroke="#7DD3FC" stroke-width="4"/>
              <circle cx="-12" cy="-8" r="5" fill="#0F172A"/>
              <circle cx="12" cy="-8" r="5" fill="#0F172A"/>
            </g>
          `;
        }).join('')}

        <!-- Floating silence ellipsis badge -->
        <g transform="translate(960, 210)">
          <rect x="-250" y="-44" width="500" height="88" rx="44" fill="#0F172A" stroke="#64748B" stroke-width="5" opacity="0.9"/>
          <text x="0" y="16" text-anchor="middle" fill="#CBD5E1" font-size="44" font-weight="900" font-family="Microsoft YaHei, sans-serif">空气突然安静 . . .</text>
        </g>
      `;
    } else {
      const lt = t - tW;
      const z = 1 + 0.06 * A.lin(lt, 0, dur - tW);
      const packP = A.prog(t, tR - 0.7, tR + 0.1);
      return `
        <g transform="translate(960,540) scale(${z.toFixed(4)}) translate(-960,-540)">
          ${A.drawNightPlazaBG(t, { clockText: '00:01' })}
          <ellipse cx="1160" cy="600" rx="520" ry="380" fill="url(#spotWarm)"/>
          ${packP > 0.2 ? A.drawSpeedlines(1120, 560, t, '#FFE066', 0.22 * packP) : ''}

          <!-- Protagonist still kneeling, wide-eyed stunned -->
          ${A.drawJiahao({ x: 640, y: 765, scale: 1.38, expr: packP > 0.4 ? 'shock' : 'cry', pose: 'kneel_slide', t })}

          <!-- Uncle smiling warmly & presenting thick glowing red envelope -->
          ${A.drawAuntie({ x: 1600, y: 750, scale: 1.15, expr: 'happy', t })}
          ${A.drawUncle({
            x: 1320, y: 735, scale: 1.45,
            expr: 'happy',
            pose: packP > 0.2 ? 'offer_redpack' : 'stand',
            t, talking
          })}

          ${packP > 0.3 ? `
            ${A.drawSparkle(960, 490, 42 * packP, '#FFE066', t)}
            ${A.drawSparkle(1090, 390, 36 * packP, '#FDE047', t + 0.6)}
            <g transform="translate(1035, 325) scale(${packP.toFixed(3)})">
              <rect x="-120" y="-36" width="240" height="72" rx="36" fill="#DC2626" stroke="#FDE047" stroke-width="5"/>
              <text x="0" y="14" text-anchor="middle" fill="#FEF08A" font-size="36" font-weight="900" font-family="Microsoft YaHei, sans-serif">厚厚压岁钱!</text>
            </g>
          ` : ''}
        </g>
      `;
    }
  }

  function renderSeg05(t, dur, talking, seg) {
    // Punchline Ending:
    // before「亮出」: Protagonist wipes/retracts tears instantly, switches to shameless grin
    // after: Whips out giant WeChat QR phone, Ken Burns slow zoom-in; Uncle gets white eyes + pulsing 💢 vein!
    const tP = A.when(seg, '亮出', 3.2);
    const tE = A.when(seg, '微信转我', 7.2);
    const phoneP = A.prog(t, tP - 0.1, tP + 0.6);
    const zoom = 1 + 0.12 * A.lin(t, tP + 0.7, dur);
    const sh = A.shake(t, tP + 0.05, 0.35, 16);
    const shEnd = A.shake(t, tE + 0.05, 0.45, 18);

    return `
      <g transform="translate(${(960 + sh.x + shEnd.x).toFixed(1)},${(540 + sh.y + shEnd.y).toFixed(1)}) scale(${zoom.toFixed(4)}) translate(-960,-540)">
        ${A.drawNightPlazaBG(t, { clockText: '00:01' })}
        ${A.drawFirework(340, 190, t, 0.2, '#4CC9F0', 150)}
        ${A.drawFirework(1620, 180, t, 3.0, '#FFE066', 170)}
        ${phoneP > 0.2 ? A.drawSpeedlines(960, 520, t, '#22C55E', 0.24 * phoneP) : ''}

        <!-- Uncle on Right turning totally stunned with blank white eyes + pulsing anger vein -->
        ${A.drawUncle({
          x: 1470, y: 745, scale: 1.42,
          expr: phoneP > 0.35 ? 'white_eyes' : 'happy',
          t
        })}
        ${phoneP > 0.35 ? `
          ${A.drawAngerVein(1548, 520, 1.35, t)}
          ${A.drawSweatDrop(1365, 555, t, 1.45)}
          ${A.drawSweatDrop(1582, 590, t + 0.35, 1.25)}
        ` : ''}

        <!-- Protagonist on Left, ultra-smug shameless grin -->
        ${A.drawJiahao({
          x: 520, y: 670, scale: 1.3,
          expr: 'smug',
          pose: phoneP > 0.1 ? 'hold_phone' : 'stand',
          t, talking, horns: true,
          glintP: A.lin(t, 1.1, 1.9)
        })}

        <!-- Giant WeChat QR Phone popping right into the center foreground -->
        ${phoneP > 0.01 ? `
          <g transform="translate(0, ${((1 - phoneP) * 420).toFixed(1)})">
            ${A.drawQRPhone(975, 525, 1.12 * (0.65 + 0.35 * phoneP), -4 + Math.sin(t * 4) * 2, '压岁钱微信转就行')}
            ${A.drawSparkle(770, 310, 42, '#FFE066', t)}
            ${A.drawSparkle(1175, 340, 36, '#4ADE80', t + 0.5)}
            ${A.drawSparkle(800, 740, 30, '#9BF6FF', t + 1.0)}
          </g>
        ` : ''}
      </g>
    `;
  }

  // 双版封面：左主角亮收款码，右大叔翻白眼 + 青筋
  function renderCover(ratio, cov) {
    if (ratio === '3x4') {
      return `
        <g transform="translate(-740,0) scale(1.3334)">${A.drawNightPlazaBG(1.2, { hideClock: true })}</g>
        ${A.drawFirework(130, 560, 0.8, 0.1, '#FF6B9D', 120)}
        ${A.drawFirework(950, 540, 0.9, 0.1, '#FFE066', 120)}
        ${A.drawSpeedlines(540, 740, 0.5, '#FFE066', 0.22)}
        ${A.drawUncle({ x: 820, y: 950, scale: 1.48, expr: 'white_eyes', t: 1.2 })}
        ${A.drawAngerVein(895, 710, 1.4, 0.3)}
        ${A.drawJiahao({ x: 280, y: 950, scale: 1.55, expr: 'smug', pose: 'hold_phone', t: 1.2, horns: true, glintP: 0.45 })}
        ${A.drawQRPhone(555, 835, 0.92, -6, '压岁钱微信转就行')}
        ${A.coverTitles(ratio, cov)}`;
    }
    return `
      ${A.drawNightPlazaBG(1.2, { hideClock: true })}
      ${A.drawFirework(340, 210, 0.8, 0.1, '#FF6B9D', 175)}
      ${A.drawFirework(1580, 190, 0.9, 0.1, '#FFE066', 185)}
      ${A.drawSpeedlines(960, 540, 0.5, '#FFE066', 0.22)}
      ${A.drawJiahao({ x: 440, y: 745, scale: 1.5, expr: 'smug', pose: 'hold_phone', t: 1.2, horns: true, glintP: 0.48 })}
      ${A.drawUncle({ x: 1480, y: 745, scale: 1.45, expr: 'white_eyes', t: 1.2 })}
      ${A.drawAngerVein(1565, 515, 1.5, 0.2)}
      ${A.drawSweatDrop(1370, 550, 0.3, 1.5)}
      ${A.drawQRPhone(800, 665, 1.05, -5, '压岁钱微信转就行')}
      ${A.coverTitles(ratio, cov)}`;
  }

  window.StoryScenes = {
    renderCover,
    seg01: renderSeg01,
    seg02: renderSeg02,
    seg03: renderSeg03,
    seg04: renderSeg04,
    seg05: renderSeg05,
  };
})();
