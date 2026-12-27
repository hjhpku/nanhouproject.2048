(function () {
  "use strict";

  const rightFirst = [3, 2, 1, 0];
  const leftFirst = [2, 3, 0, 1];
  const tileValues = [
    1, 2.5, 6.25, 15.625, 39.0625, 97.65625, 244.140625,
    610.3515625, 1525.87890625 * 1.25, 3814.697265625 * 1.5, 1145141919810,
  ];
  const nodeLimit = 24000;
  const limitReached = Symbol("search node limit");

  function actor(ply) {
    return ply % 2 === 0 ? 1 : -1;
  }

  function owner(value, column) {
    return value === 0 ? (column < 4 ? 1 : -1) : Math.sign(value);
  }

  function emptyCells(board, side) {
    const firstColumn = side === 1 ? 0 : 4;
    const cells = [];
    for (let row = 0; row < 32; row += 8) {
      for (let column = firstColumn; column < firstColumn + 4; column++) {
        if (board[row + column] === 0) cells.push(row + column);
      }
    }
    return cells;
  }

  function opposedCells(board, side) {
    const cells = new Set();
    const firstColumn = side === 1 ? 3 : 0;
    const lastColumn = side === 1 ? 7 : 4;
    for (let row = 0; row < 32; row += 8) {
      let previous = 0;
      let previousColumn = -1;
      for (let column = firstColumn; column <= lastColumn; column++) {
        const value = board[row + column];
        if (value === 0) continue;
        if (Math.abs(value) > 3 && previous === -value) {
          for (let between = previousColumn + 1; between < column; between++) {
            cells.add(row + between);
          }
        }
        previous = value;
        previousColumn = column;
      }
    }
    for (let column = side === 1 ? 4 : 0; column < (side === 1 ? 8 : 4); column++) {
      let previous = 0;
      let previousRow = -8;
      for (let row = 0; row < 32; row += 8) {
        const value = board[row + column];
        if (value === 0) continue;
        if (Math.abs(value) > 3 && previous === -value) {
          for (let between = previousRow + 8; between < row; between += 8) {
            cells.add(between + column);
          }
        }
        previous = value;
        previousRow = row;
      }
    }
    // The Python implementation produces these positions from a set.
    return [...cells].sort((a, b) => a - b);
  }

  function nearestHorizontal(board, row, column, side, direction) {
    for (let next = column + direction; next >= 0 && next < 8; next += direction) {
      const value = board[row + next];
      if (value !== 0) return value;
      if (owner(value, next) !== side) break;
    }
    return 0;
  }

  function threatensSpawn(board, cell, side) {
    let up = 0;
    let down = 0;
    for (let next = cell - 8; next >= 0 && up === 0; next -= 8) up = board[next];
    for (let next = cell + 8; next < 32 && down === 0; next += 8) down = board[next];
    if (up !== 0 && up === -down) return true;
    const column = cell % 8;
    const row = cell - column;
    const left = nearestHorizontal(board, row, column, side, -1);
    const right = nearestHorizontal(board, row, column, side, 1);
    return left !== 0 && left === -right;
  }

  function candidates(board, ply, sequence, rootSide = actor(ply)) {
    const side = actor(ply);
    const opposed = opposedCells(board, side);
    if (side === rootSide && opposed.length) return opposed;

    const outside = emptyCells(board, -side);
    if (side === rootSide && outside.length < 6) {
      for (const cell of outside) {
        const column = cell % 8;
        const blockedVertically =
          (cell < 8 || Math.abs(board[cell - 8]) > 4) &&
          (cell >= 24 || Math.abs(board[cell + 8]) > 4);
        const blockedHorizontally =
          (column === 0 || Math.abs(board[cell - 1]) > 4) &&
          (column === 7 || Math.abs(board[cell + 1]) > 4);
        if (blockedVertically || blockedHorizontally) return [cell];
      }
    }

    const inside = emptyCells(board, side);
    if (outside.length && inside.length < 3) return [outside[0]];

    let next;
    if (inside.length) {
      const index = sequence[Math.floor(ply / 4)] % inside.length;
      next = side === 1 ? inside[index] : inside[inside.length - 1 - index];
      opposed.push(next);
    }
    if (side === rootSide && outside.length <= 2) {
      opposed.push(...outside);
    } else if (outside.length &&
      (!opposed.length || inside.length < 6 || (next !== undefined && threatensSpawn(board, next, side)))) {
      opposed.push(outside[0]);
    }
    return opposed;
  }

  function hasNeighbor(board, index, column, value) {
    return (index >= 8 && board[index - 8] === value) ||
      (index < 24 && board[index + 8] === value) ||
      (column > 0 && board[index - 1] === value) ||
      (column < 7 && board[index + 1] === value);
  }

  function evaluate(board, ply, side) {
    const nextSide = ply % 4 === 3 ? -1 : 1;
    const base = ply >= 1964 ? 16 : (Math.floor(ply / 4) <= 150 ? 2.05 : 0);
    let score = 0;
    for (let cell = 0; cell < 32; cell++) {
      const value = board[cell];
      if (value === 0) continue;
      const level = Math.abs(value);
      const own = value * side > 0;
      const column = cell % 8;
      const capturable = own && nextSide !== side && hasNeighbor(board, cell, column, -value);
      if (base) {
        score += (own && !capturable ? 1 : -1) * Math.pow(base, level);
        continue;
      }

      // The historical table ends at level 10. Keep larger tiles evaluable.
      let weight = tileValues[level] ?? tileValues[10] * Math.pow(16, level - 10);
      if (value > 0 ? column >= 4 : column < 4) weight *= 4;
      if (value > 0 ? column >= 5 : column < 3) weight *= 2;
      if (own) {
        if (level >= 2 && hasNeighbor(board, cell, column, value)) weight *= 1.25;
        if (capturable) weight *= -1;
        if (column === 3 || column === 4) {
          const neighbor = board[cell + side];
          if (owner(neighbor, column + side) === -side) {
            const neighborLevel = Math.abs(neighbor);
            if (neighborLevel + 1 === level) weight *= 0.99;
            else if (neighborLevel === level + 1) weight *= 1.01;
          }
        }
        score += weight;
      } else {
        score -= weight;
      }
    }
    return score;
  }

  function search(board, ply, sequence, depth, budget = nodeLimit) {
    const duel = globalThis.Duel;
    const side = actor(ply);
    const end = Math.min(ply + depth, 4 * sequence.length);
    let remaining = budget;
    let bestAction = -1;

    // The 2020 search gives each child the best value so far at its parent.
    // Equal values retain the earlier candidate.
    function visit(position, turn, parentBound) {
      if (--remaining < 0) throw limitReached;
      if (turn === end) return evaluate(position, turn, side);

      const legal = duel.legal(position, turn, sequence);
      if (legal.length === 1 && legal[0] === -1) {
        return visit(position, turn + 1, undefined);
      }
      const turnSide = actor(turn);
      const ordered = turn % 4 < 2
        ? candidates(position, turn, sequence, side)
        : turnSide === 1 ? rightFirst : leftFirst;
      const maximize = turnSide === side;
      let best;
      for (const action of ordered) {
        if (!legal.includes(action)) continue;
        const next = duel.step(position, turn, sequence, action);
        const value = visit(next, turn + 1, best);
        if (best === undefined || (maximize ? value > best : value < best)) {
          best = value;
          if (turn === ply) bestAction = action;
        }
        if (parentBound !== undefined && (maximize ? value >= parentBound : value <= parentBound)) break;
      }
      return best === undefined ? visit(position, turn + 1, undefined) : best;
    }

    try {
      const value = visit(board, ply, undefined);
      return { action: bestAction, value, nodes: budget - remaining };
    } catch (error) {
      if (error !== limitReached) throw error;
      return null;
    }
  }

  function choose(board, ply, sequence) {
    const legal = globalThis.Duel.legal(board, ply, sequence);
    if (legal.length === 1) return legal[0];
    const side = actor(ply);
    const depth = side === 1 ? 6 : 5;
    const shallow = search(board, ply, sequence, depth, nodeLimit / 4);
    if (side === -1 && ply >= 120) {
      const deep = search(board, ply, sequence, 8, nodeLimit - nodeLimit / 4);
      if (deep && legal.includes(deep.action)) return deep.action;
    }
    if (shallow && legal.includes(shallow.action)) return shallow.action;
    const fallback = search(board, ply, sequence, 3, nodeLimit / 4);
    return fallback && legal.includes(fallback.action) ? fallback.action : legal[0];
  }

  globalThis.LegacyAI = { choose, candidates, evaluate, search };
})();
