function cast(x,y,dx,dy) {
  let cellX = Math.floor(x);
  let cellY = Math.floor(y);

  // A zero-length direction can never reach a boundary.
  if (dx === 0 && dy === 0) return {t: 99, side: 0, cellX: cellX, cellY: cellY};

  const stepX = dx < 0 ? -1 : 1;
  const stepY = dy < 0 ? -1 : 1;

  // Reciprocal deltas are absolute so west and north crossings stay positive.
  const invDx = dx === 0 ? Infinity : Math.abs(1 / dx);
  const invDy = dy === 0 ? Infinity : Math.abs(1 / dy);

  let nextX;
  let nextY;
  if (dx === 0) {
    nextX = Infinity;
  } else if (dx > 0) {
    nextX = (cellX + 1 - x) * invDx;
  } else {
    nextX = (x - cellX) * invDx;
  }

  if (dy === 0) {
    nextY = Infinity;
  } else if (dy > 0) {
    nextY = (cellY + 1 - y) * invDy;
  } else {
    nextY = (y - cellY) * invDy;
  }

  let t = 99;
  let side = 0;
  for (let i = 0; i < 64; i++) {
    if (nextX < nextY) {
      cellX += stepX;
      t = nextX;
      nextX += invDx;
      side = 0;
    } else {
      cellY += stepY;
      t = nextY;
      nextY += invDy;
      side = 1;
    }
    if (solid(cellX, cellY)) return {t: t, side: side, cellX: cellX, cellY: cellY};
  }
  return {t: 99, side: side, cellX: cellX, cellY: cellY};
}
