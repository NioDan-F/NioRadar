// Static instrument face. Only the CSS sweep and the five article targets move.
function drawRadar(canvas) {
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  ctx.scale(canvas.width / 720, canvas.height / 500);
  ctx.translate(360, 250);
  const turn = 2 * Math.PI;
  const fade = ctx.createRadialGradient(0, 0, 75, 0, 0, 358);
  fade.addColorStop(0, '#a3ffe34a');
  fade.addColorStop(0.7, '#6affea27');
  fade.addColorStop(1, '#55eefa00');
  ctx.fillStyle = fade;
  for (let x = -360; x <= 360; x += 6) {
    for (let y = -252; y <= 252; y += 6) {
      ctx.fillRect(x, y, 1.2, 1.2);
    }
  }
  // Fine contour lines around the range rings.
  ctx.lineWidth = 0.85;
  for (let i = 0; i < 50; i++) {
    ctx.beginPath();
    for (let j = 0; j <= 480; j++) {
      const a = j * turn / 480;
      const offset = Math.sin(4*a + i/17) * 20 + Math.cos(7*a + i/12) * 23
        + 6*Math.sin(15*a + i/7) + 4*Math.cos(31*a + i/5);
      const r = 148 + i * 4 + offset;
      ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r);
    }
    ctx.strokeStyle = 'rgba(72,222,204,' + Math.sin(Math.PI * i / 50) * 0.15 + ')';
    ctx.stroke();
  }
  function ring(r, color, start = 0, end = turn) {
    ctx.strokeStyle = color;
    ctx.beginPath();
    ctx.arc(0, 0, r, start, end);
    ctx.stroke();
  }
  for (let i = 1; i <= 6; i++) {
    ring(i * 40, i === 5 ? '#66ffdfa3' : '#42e2d464');
    ctx.setLineDash([1.2, 4]);
    ring(i * 40 - 20, '#6fefdc6b');
    ctx.setLineDash([]);
  }
  ctx.fillStyle = '#99f4dfaa';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = '10px monospace';
  for (let i = 0; i < 360; i++) {
    const a = i * turn / 360;
    ctx.save();
    ctx.rotate(a);
    if (i % 30 === 0) {
      ctx.fillStyle = '#97fbe548';
      ctx.fillRect(-0.4, -232, .8, 232);
    }
    ctx.fillStyle = i % 10 === 0 ? '#86ffdfca' : '#73eee281';
    ctx.fillRect(-.5, -212, 1, i % 10 === 0 ? 10 : i % 5 === 0 ? 6 : 3);
    ctx.restore();
    if (i % 30 === 0) ctx.fillText(i + '°', 229*Math.sin(a), -229*Math.cos(a));
  }
  ctx.lineWidth = 2;
  ring(214, '#72ffda9c', .25, .68);
  ring(214, '#72ffda9c', 3.5, 3.98);
  ring(156, '#4cd9c39e', 2.85, 3.2);
  // Fade edges to blend with the surrounding panel on smaller displays.
  const mask = ctx.createLinearGradient(-360, 0, 360, 0);
  mask.addColorStop(0, '#0000');
  mask.addColorStop(.16, '#000');
  mask.addColorStop(.85, '#000');
  mask.addColorStop(1, '#0000');
  ctx.globalCompositeOperation = 'destination-in';
  ctx.fillStyle = mask;
  ctx.fillRect(-360,-250,720,500);
}
