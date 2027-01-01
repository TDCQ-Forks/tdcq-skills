// Placeholder scenes — replace with real episode scenes in src/scenes.js
(function () {
  window.StoryScenes = window.StoryScenes || {};
  window.StoryScenes._isPlaceholder = true;

  window.StoryScenes.defaultScene = function (t, dur, talking, seg) {
    const A = window.StoryArt;
    const label = seg ? `${seg.id} (${seg.kind})` : 'placeholder';
    return `
      ${A.drawNightPlazaBG(t, { clockText: '00:00' })}
      <rect x="460" y="340" width="1000" height="320" rx="28" fill="#1E293B" stroke="#FFE066" stroke-width="8"/>
      <text x="960" y="475" text-anchor="middle" fill="#FFE066" font-size="64" font-weight="900" font-family="Microsoft YaHei, sans-serif">PLACEHOLDER: ${label}</text>
      <text x="960" y="565" text-anchor="middle" fill="#CBD5E1" font-size="34" font-family="Microsoft YaHei, sans-serif">请在 src/scenes.js 实现本段动画</text>
    `;
  };
})();
