function pulse(p,bots) {
  if (p.cooldown > 0 || p.state !== "play") return null;

  // The shot fires either way, so the cooldown is spent on a miss too.
  p.cooldown = 0.19;

  const bot = pick(p, bots);
  if (!bot) return null;

  const index = bots.indexOf(bot);
  if (index < 0) return null;

  bots.splice(index, 1);
  p.score += 1;
  resolveRound(p);

  return bot;
}
