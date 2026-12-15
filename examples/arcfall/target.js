function pick(p,bots) {
  const dx = Math.cos(p.angle);
  const dy = Math.sin(p.angle);
  let best = null;
  let bestDist = Infinity;

  for (let i = 0; i < bots.length; i++) {
    const b = bots[i];
    if (!b) continue;

    const vx = b.x - p.x;
    const vy = b.y - p.y;
    const dist = Math.hypot(vx, vy);
    if (dist === 0) continue;

    // Strictly in front of the player along the forward ray.
    const forward = vx * dx + vy * dy;
    if (forward <= 0) continue;

    // Within 0.33 tiles perpendicular to the forward ray.
    const perp = Math.abs(vx * -dy + vy * dx);
    if (perp > 0.33) continue;

    // Line of sight toward the bot's center, never through a wall.
    const hit = cast(p.x, p.y, vx / dist, vy / dist);
    if (hit.t < dist - 1e-6) continue;

    if (dist < bestDist) {
      bestDist = dist;
      best = b;
    }
  }

  return best;
}
