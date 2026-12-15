function controls(canvas) {
  var state = { keys: new Set(), dx: 0, held: false };

  function onKeyDown(event) {
    state.keys.add(event.code);
  }

  function onKeyUp(event) {
    state.keys.delete(event.code);
  }

  function onMouseMove(event) {
    if (document.pointerLockElement === canvas) {
      state.dx += event.movementX || 0;
    }
  }

  function onMouseDown(event) {
    if (event.button === 0) {
      state.held = true;
    }
  }

  function onMouseUp() {
    state.held = false;
  }

  function onBlur() {
    state.keys.clear();
    state.dx = 0;
    state.held = false;
  }

  window.addEventListener('keydown', onKeyDown);
  window.addEventListener('keyup', onKeyUp);
  document.addEventListener('mousemove', onMouseMove);
  canvas.addEventListener('mousedown', onMouseDown);
  window.addEventListener('mouseup', onMouseUp);
  window.addEventListener('blur', onBlur);

  return state;
}
