function move(p, forward, strafe, dt) {
  const R = 0.20;
  const MAX = 4.6;
  let step = dt;
  if (!(step > 0)) return;
  if (step > 0.033) step = 0.033;

  let f = forward < -1 ? -1 : (forward > 1 ? 1 : forward);
  let s = strafe < -1 ? -1 : (strafe > 1 ? 1 : strafe);

  const a = p.angle;
  const cos = Math.cos(a);
  const sin = Math.sin(a);

  let dx = f * cos - s * sin;
  let dy = f * sin + s * cos;

  const len = Math.sqrt(dx * dx + dy * dy);
  if (len > 1) {
    const k = 1 / len;
    dx *= k;
    dy *= k;
  }

  const speed = MAX * step;
  dx *= speed;
  dy *= speed;

  if (dx !== 0) {
    const nx = p.x + dx;
    if (!solid(nx - R, p.y - R) && !solid(nx + R, p.y - R) &&
        !solid(nx - R, p.y + R) && !solid(nx + R, p.y + R)) {
      p.x = nx;
    }
  }

  if (dy !== 0) {
    const ny = p.y + dy;
    if (!solid(p.x - R, ny - R) && !solid(p.x + R, ny - R) &&
        !solid(p.x - R, ny + R) && !solid(p.x + R, ny + R)) {
      p.y = ny;
    }
  }
}
