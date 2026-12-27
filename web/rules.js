/* Duel 2048 rules shared by the browser, workers, and Node. */
(() => {
  'use strict';

  const ROWS = 4;
  const COLS = 8;
  const SIZE = ROWS * COLS;
  const ROUNDS = 500;
  const RANGE = 720720;
  const ROW_DELTA = [-1, 1, 0, 0];
  const COLUMN_DELTA = [0, 0, -1, 1];

  function territory(column) {
    return column < 4 ? 1 : -1;
  }

  function move(board, side, dir, trace, probe) {
    const dr = ROW_DELTA[dir];
    const dc = COLUMN_DELTA[dir];
    const forward = dir === 0 || dir === 2;
    const increment = forward ? 1 : -1;
    const end = forward ? SIZE : -1;
    let cells = board;
    let merged = 0;

    // Destinations precede their moving tiles in this traversal.
    for (let start = forward ? 0 : SIZE - 1; start !== end; start += increment) {
      let tile = cells[start];
      if (tile * side <= 0) continue;
      let row = start >> 3;
      let col = start & 7;
      let target = start;
      let merge = false;
      for (;;) {
        row += dr;
        col += dc;
        if (row < 0 || row >= ROWS || col < 0 || col >= COLS) break;
        const next = row * COLS + col;
        const other = cells[next];
        if (other === 0) {
          if (territory(col) !== side) break;
          target = next;
          continue;
        }
        const bit = 1 << next;
        if ((merged & bit) === 0 && Math.abs(other) === Math.abs(tile)) {
          target = next;
          tile += side;
          merged |= bit;
          merge = true;
        }
        break;
      }
      if (target === start) continue;
      if (probe) return true;
      if (cells === board) cells = board.slice();
      cells[start] = 0;
      cells[target] = tile;
      if (trace) trace.push({ from: start, to: target, merge });
    }
    return cells === board ? null : cells;
  }

  function slide(board, side, dir) {
    if ((side !== 1 && side !== -1) || !Number.isInteger(dir) || dir < 0 || dir > 3) {
      throw new RangeError('Expected side 1 or -1 and direction 0 through 3');
    }
    return move(board, side, dir, null, false);
  }

  function trace(board, side, dir) {
    if ((side !== 1 && side !== -1) || !Number.isInteger(dir) || dir < 0 || dir > 3) {
      throw new RangeError('Expected side 1 or -1 and direction 0 through 3');
    }
    const changes = [];
    move(board, side, dir, changes, false);
    return changes;
  }

  function legal(board, ply, seq) {
    if (ply >= ROUNDS * 4) return [];
    const phase = ply & 3;
    const side = (phase & 1) === 0 ? 1 : -1;
    const actions = [];
    if (phase < 2) {
      const own = [];
      for (let i = 0; i < SIZE; i += 1) {
        if (board[i] === 0) {
          (territory(i & 7) === side ? own : actions).push(i);
        }
      }
      if (own.length) {
        const rank = seq[ply >> 2] % own.length;
        const selected = own[side === 1 ? rank : own.length - 1 - rank];
        // Opposing empty cells were collected in index order.
        const next = actions.findIndex(index => index > selected);
        if (next === -1) actions.push(selected);
        else actions.splice(next, 0, selected);
      }
    } else {
      for (let dir = 0; dir < 4; dir += 1) {
        if (move(board, side, dir, null, true)) actions.push(dir);
      }
    }
    return actions.length ? actions : [-1];
  }

  function step(board, ply, seq, action) {
    if (action === -1) return board.slice();
    const phase = ply & 3;
    if (phase < 2) {
      const cells = board.slice();
      cells[action] = territory(action & 7);
      return cells;
    }
    return move(board, phase === 2 ? 1 : -1, action, null, false);
  }

  function outcome(board) {
    const counts = new Map();
    for (const tile of board) {
      if (tile === 0) continue;
      const level = Math.abs(tile);
      counts.set(level, (counts.get(level) ?? 0) + Math.sign(tile));
    }
    let highest = 0;
    let result = 0;
    for (const [level, difference] of counts) {
      if (level > highest && difference !== 0) {
        highest = level;
        result = Math.sign(difference);
      }
    }
    return result;
  }

  // Match CPython Random.seed(int): initialize MT19937 with the absolute
  // seed's little-endian words, then use rejection sampling on 20 high bits.
  function sequence(seed) {
    if (!Number.isSafeInteger(seed)) throw new RangeError('Expected a safe integer seed');
    const absolute = Math.abs(seed);
    const key = [absolute >>> 0];
    const high = Math.floor(absolute / 0x100000000);
    if (high) key.push(high);

    const length = 624;
    const mt = new Uint32Array(length);
    mt[0] = 19650218;
    for (let i = 1; i < length; i += 1) {
      const prev = mt[i - 1];
      mt[i] = Math.imul(prev ^ (prev >>> 30), 1812433253) + i;
    }

    let i = 1;
    let j = 0;
    for (let count = 0; count < length; count += 1) {
      const prev = mt[i - 1];
      mt[i] = (mt[i] ^ Math.imul(prev ^ (prev >>> 30), 1664525)) + key[j] + j;
      i += 1;
      j = (j + 1) % key.length;
      if (i === length) {
        mt[0] = mt[length - 1];
        i = 1;
      }
    }
    for (let count = 0; count < length - 1; count += 1) {
      const prev = mt[i - 1];
      mt[i] = (mt[i] ^ Math.imul(prev ^ (prev >>> 30), 1566083941)) - i;
      i += 1;
      if (i === length) {
        mt[0] = mt[length - 1];
        i = 1;
      }
    }
    mt[0] = 0x80000000;

    let index = length;
    function nextBits() {
      if (index === length) {
        for (let k = 0; k < length; k += 1) {
          const bits = (mt[k] & 0x80000000) | (mt[(k + 1) % length] & 0x7fffffff);
          const magic = (bits & 1) === 0 ? 0 : 0x9908b0df;
          mt[k] = mt[(k + 397) % length] ^ (bits >>> 1) ^ magic;
        }
        index = 0;
      }
      let bits = mt[index++];
      bits ^= bits >>> 11;
      bits ^= (bits << 7) & 0x9d2c5680;
      bits ^= (bits << 15) & 0xefc60000;
      bits ^= bits >>> 18;
      return bits >>> 12;
    }

    const result = new Array(ROUNDS);
    for (let round = 0; round < ROUNDS; round += 1) {
      let candidate;
      do {
        candidate = nextBits();
      } while (candidate >= RANGE);
      result[round] = candidate;
    }
    return result;
  }

  globalThis.Duel = { legal, step, outcome, slide, sequence, trace };
})();
