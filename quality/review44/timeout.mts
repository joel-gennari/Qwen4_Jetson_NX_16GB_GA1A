// Fixed, handwritten comparison. No runtime review code is executed.
import assert from 'node:assert/strict';
function timeout(value?: number): number { return value || 30; }
function corrected(value?: number): number { return value === undefined ? 30 : value; }
assert.deepEqual([undefined, 0, 1].map(timeout), [30, 30, 1]);
assert.deepEqual([undefined, 0, 1].map(corrected), [30, 0, 1]);
console.log('Zero timeout reproduced and corrected.');
