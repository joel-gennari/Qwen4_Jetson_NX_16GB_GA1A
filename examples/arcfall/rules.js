function fresh() {
  return {
    x: 8.5,
    y: 10.5,
    angle: -Math.PI / 2,
    hp: 100,
    score: 0,
    cooldown: 0,
    hurt: 0,
    time: 0,
    state: "play"
  };
}

function resolveRound(p) {
  if (p.score >= 12) {
    p.state = "won";
  } else if (p.hp <= 0) {
    p.state = "lost";
  }
}
