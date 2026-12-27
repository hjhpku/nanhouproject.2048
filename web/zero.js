'use strict';

(() => {
    const BOARD_SIZE = 32;
    const LAST_PLY = 2000;
    const SIDE_FEATURES = 608;
    const SHAPES = [[608, 192], [192, 96], [192, 128], [128, 64], [64, 8]];
    const GAIN = Float32Array.of(.34, .42, .42, .16, .08, .04, .05, .06, .049, .006);
    const LINES = [];
    for (const [start, step, direction] of [[0, 8, 1], [0, 1, 8], [2, 8, 1]]) {
        for (let index = 0; index < 4; index++) {
            LINES.push(Array.from({length: 4}, (_, j) => start + index * step + j * direction));
        }
    }

    const round = Math.fround;
    const clip = n => Math.max(-1, Math.min(1, n));
    const massOf = level => level === 0 ? 0 : 1 << (level - 1);
    const isAHome = cell => cell % 8 < 4;

    function decode(entry, expected) {
        if (!entry || !Array.isArray(entry.shape) || entry.shape.length !== expected.length ||
            !expected.every((dim, i) => dim === entry.shape[i]) || typeof entry.data !== 'string') {
            throw new Error('Invalid Zero weight shape or encoding');
        }
        const count = expected.reduce((product, dim) => product * dim, 1);
        const buffer = new Uint8Array(count * 4);
        if (typeof globalThis.atob === 'function') {
            const decoded = globalThis.atob(entry.data);
            if (decoded.length !== buffer.length) throw new Error('Invalid Zero weight byte length');
            for (let i = 0; i < decoded.length; i++) buffer[i] = decoded.charCodeAt(i);
        } else if (typeof globalThis.Buffer !== 'undefined') {
            const decoded = globalThis.Buffer.from(entry.data, 'base64');
            if (decoded.length !== buffer.length) throw new Error('Invalid Zero weight byte length');
            buffer.set(decoded);
        } else {
            throw new Error('Base64 decoding is unavailable');
        }
        const view = new DataView(buffer.buffer);
        const values = new Float32Array(count);
        for (let i = 0; i < count; i++) {
            values[i] = view.getFloat32(i * 4, true);
            if (!Number.isFinite(values[i])) throw new Error('Invalid Zero weight value');
        }
        return values;
    }

    let loadedWeights;
    let model;
    function getModel() {
        const weights = globalThis.ZERO_WEIGHTS;
        if (!weights) throw new Error('Zero model weights are unavailable');
        if (weights === loadedWeights) return model;
        model = SHAPES.map(([inputs, outputs], layer) => {
            let weightsForLayer = decode(weights['w' + layer], [inputs, outputs]);
            if (layer !== 0) {
                // Dense layers use contiguous input weights for each output.
                const transposed = new Float32Array(weightsForLayer.length);
                for (let i = 0; i < inputs; i++) {
                    for (let j = 0; j < outputs; j++) {
                        transposed[j * inputs + i] = weightsForLayer[i * outputs + j];
                    }
                }
                weightsForLayer = transposed;
            }
            return {weights: weightsForLayer, bias: decode(weights['b' + layer], [outputs])};
        });
        loadedWeights = weights;
        return model;
    }

    function encode(board, ply, values, totals) {
        values.fill(0);
        let mass = 0;
        let vacancies = 0;
        for (let i = 0; i < BOARD_SIZE; i++) {
            const value = board[i];
            if (value === 0) vacancies += isAHome(i) ? 1 : -1;
            else mass += Math.sign(value) * massOf(Math.abs(value));
        }
        const outcome = globalThis.Duel.outcome(board);
        totals[0] = mass;
        totals[1] = vacancies;
        totals[2] = outcome;
        const scaledMass = round(mass / 128);
        const scaledVacancies = round(vacancies * round(1 / 6));
        const left = LAST_PLY - ply;
        const lane = [0, 0, 0, 0];
        const magnitude = [0, 0, 0, 0];
        for (let side = 0; side < 2; side++) {
            const start = SIDE_FEATURES * side;
            const polarity = side === 0 ? 1 : -1;
            const aggregate = start + 576;
            for (let line = 0; line < LINES.length; line++) {
                const offset = start + 48 * line;
                const cells = LINES[line];
                const sumLine = line < 4;
                if (sumLine) values[aggregate + 10] -= .25;

                for (let i = 0; i < 4; i++) {
                    const tile = board[side === 0 ? cells[i] : 31 - cells[i]] * polarity;
                    const abs = Math.abs(tile);
                    lane[i] = tile;
                    magnitude[i] = abs;
                    values[offset + i] = tile * .25;
                    values[offset + 4 + i] = abs * .25;
                    values[offset + 8 + i] = Number(tile === 0);
                    values[offset + 12 + i] = Number(tile < 0);
                    values[offset + 16 + i] = Number(tile === 1);
                    values[offset + 20 + i] = Number(tile === 2);
                    values[offset + 24 + i] = Number(tile === 3);
                    values[offset + 28 + i] = Number(abs >= 5);

                    if (sumLine) {
                        if (tile > 0) {
                            values[aggregate + Math.min(tile, 9) - 1] += .5;
                            values[aggregate + 11] += massOf(abs) / 128;
                        } else if (tile === 0) {
                            values[aggregate + 10] += .25;
                        } else {
                            values[aggregate + 9] += .5;
                            values[aggregate + 12] += massOf(abs) / 64;
                            values[aggregate + 14] += abs * .25;
                        }
                    }
                }

                let equals = 0;
                let decreases = 0;
                let increases = 0;
                for (let i = 0; i < 3; i++) {
                    const lo = magnitude[i];
                    const hi = magnitude[i + 1];
                    const contact = lo !== 0 && hi !== 0;
                    const diff = lo - hi;
                    const equal = contact && diff === 0;
                    values[offset + 32 + i] = Number(equal);
                    values[offset + 35 + i] = Number(contact && diff === 1);
                    values[offset + 38 + i] = Number(contact && diff === -1);
                    values[offset + 41 + i] = Math.min(Math.abs(diff), 5) * .25;
                    equals += Number(equal);
                    decreases += Math.max(diff, 0);
                    increases += Math.max(-diff, 0);
                    if (sumLine && equal && lane[i] * lane[i + 1] < 0) values[aggregate + 15] += .5;
                }
                const [a, b, c, d] = magnitude;
                const reach = Number(a > 0 && a === c && b === 0) +
                    Number(b > 0 && b === d && c === 0) +
                    Number(a > 0 && a === d && b === 0 && c === 0);
                values[offset + 44] = reach;
                values[offset + 45] = equals * .5;
                values[offset + 46] = decreases * .125;
                values[offset + 47] = increases * .125;
                if (sumLine) values[aggregate + 13] += (equals + reach) * .25;
            }

            values[start + 592 + (ply % 4)] = 1;
            values[start + 596] = left / LAST_PLY;
            values[start + 597] = Math.min(1, left / 256);
            values[start + 598] = Math.min(1, left / 48);
            values[start + 599] = Math.min(1, left / 8);
            values[start + 600] = polarity * scaledMass;
            values[start + 601] = polarity * scaledVacancies;
            values[start + 602] = polarity * outcome;
            values[start + 603] = polarity * clip(5 * scaledMass);
            values[start + 604] = polarity * clip(2 * scaledVacancies);
            values[start + 605] = polarity * outcome;
            values[start + 606] = polarity;
            values[start + 607] = polarity * Math.sign(scaledMass);
        }
    }

    const features = new Float32Array(2 * SIDE_FEATURES);
    const totals = new Int32Array(3);
    const firstLayerSum = new Float64Array(192);
    const firstLayer = new Float32Array(192);
    const encodedSides = new Float32Array(192);
    const combined = new Float32Array(128);
    const hidden = new Float32Array(64);
    const heads = new Float32Array(8);

    function encodeSide(inputStart, layer) {
        const {weights, bias} = layer;
        const width = bias.length;
        firstLayerSum.fill(0);
        // Zero inputs are common in the line features.
        for (let i = 0; i < SIDE_FEATURES; i++) {
            const value = features[inputStart + i];
            if (value === 0) continue;
            const offset = i * width;
            for (let j = 0; j < width; j++) firstLayerSum[j] += value * weights[offset + j];
        }
        for (let j = 0; j < width; j++) {
            firstLayer[j] = Math.max(0, round(firstLayerSum[j]) + bias[j]);
        }
    }

    function dense(input, layer, output, outputStart = 0, relu = true) {
        const {weights, bias} = layer;
        for (let i = 0; i < bias.length; i++) {
            let sum = 0;
            const offset = i * input.length;
            for (let j = 0; j < input.length; j++) sum += input[j] * weights[offset + j];
            const activated = round(sum) + bias[i];
            output[outputStart + i] = relu ? Math.max(0, activated) : activated;
        }
    }

    function value(board, ply) {
        if (ply >= LAST_PLY) return 20 * globalThis.Duel.outcome(board);
        const layers = getModel();
        encode(board, ply, features, totals);
        encodeSide(0, layers[0]);
        dense(firstLayer, layers[1], encodedSides, 0);
        encodeSide(SIDE_FEATURES, layers[0]);
        dense(firstLayer, layers[1], encodedSides, layers[1].bias.length);
        dense(encodedSides, layers[2], combined);
        dense(combined, layers[3], hidden);
        dense(hidden, layers[4], heads, 0, false);

        const fade = Math.min(1, (LAST_PLY - ply) / 120);
        const factor = round(fade);
        const winWeight = round(GAIN[0] + round(1 - fade));
        let forecast = heads[0] * winWeight;
        for (let i = 1; i < heads.length; i++) forecast += heads[i] * round(GAIN[i] * factor);
        const current = totals[0] * round(GAIN[8] * factor) + totals[1] * round(GAIN[9] * factor);
        return round(round(forecast) + round(current));
    }

    function choose(board, ply, seq) {
        if (!Number.isInteger(ply) || ply < 0 || ply >= LAST_PLY) {
            throw new RangeError('No action outside the game');
        }
        const duel = globalThis.Duel;
        const actions = duel.legal(board, ply, seq).slice().sort((a, b) => a - b);
        if (actions.length === 1) return actions[0];
        let boards = actions.map(action => duel.step(board, ply, seq, action));
        // Use the NumPy player's full-clock node allowance without a wall-clock cutoff.
        const allowance = (5 - .08) / Math.floor((LAST_PLY + 1 - ply) / 2);
        const maxNodes = Math.min(400, Math.max(28, Math.floor(allowance * 50000)));
        const layers = [];
        const maxDepth = Math.min(3, LAST_PLY - ply);
        for (let depth = 1; depth < maxDepth && boards.length <= 96; depth++) {
            const nextPly = ply + depth;
            const nextBoards = [];
            const offsets = [];
            for (const candidate of boards) {
                const replies = duel.legal(candidate, nextPly, seq);
                if (nextBoards.length + replies.length > maxNodes) break;
                offsets.push(nextBoards.length);
                for (const reply of replies) nextBoards.push(duel.step(candidate, nextPly, seq, reply));
            }
            // Score the previous complete layer if this expansion would leave out replies.
            if (offsets.length !== boards.length) break;
            offsets.push(nextBoards.length);
            layers.push({ply: nextPly, offsets});
            boards = nextBoards;
        }
        let scores = boards.map(candidate => value(candidate, ply + 1 + layers.length));
        for (let depth = layers.length - 1; depth >= 0; depth--) {
            const layer = layers[depth];
            const better = layer.ply % 2 ? (a, b) => a < b : (a, b) => a > b;
            const parentScores = [];
            for (let i = 0; i + 1 < layer.offsets.length; i++) {
                const start = layer.offsets[i];
                const end = layer.offsets[i + 1];
                let best = scores[start];
                for (let j = start + 1; j < end; j++) {
                    if (better(scores[j], best)) best = scores[j];
                }
                parentScores.push(best);
            }
            scores = parentScores;
        }
        let best = 0;
        for (let i = 1; i < actions.length; i++) {
            if (ply % 2 ? scores[i] < scores[best] : scores[i] > scores[best]) best = i;
        }
        return actions[best];
    }

    function inputFeatures(board, ply) {
        const output = new Float32Array(2 * SIDE_FEATURES);
        encode(board, ply, output, new Int32Array(3));
        return output;
    }

    globalThis.ZeroAI = Object.freeze({choose, value, inputFeatures});
})();
