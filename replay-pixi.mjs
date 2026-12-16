// Node v24.24.0: node --experimental-transform-types replay-pixi.mjs /path/to/pixi.js 30 [--trace] [--alternate-grid] [--origin-study]
// Offline. Only these three production files are needed, under src/ticker/ in the given checkout.
// https://github.com/pixijs/pixijs/issues/12440
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { originStudy } from './replay-origin.mjs';

const commit = '1e707686d00a2a8cd6432b047e56034fc7e7a909'; // v8.23.0
const [root, cap = '30', ...flags] = process.argv.slice(2);
if (!root || !['30', '24'].includes(cap) ||
    flags.some(flag => !['--trace', '--alternate-grid', '--origin-study'].includes(flag)) ||
    new Set(flags).size !== flags.length ||
    (flags.includes('--origin-study') && (cap !== '30' || flags.length !== 1))) {
    throw new Error('Expected a checkout path, 30 or 24, and optional --trace and --alternate-grid, or 30 --origin-study on its own.');
}
const sha256 = {
    'Ticker.ts': 'a032a08ee56cc0762ab56ae52ad19a0dc0837a5a3cfaa947b59f0cbfc0fca30a',
    'TickerListener.ts': 'ff921944582fd418cacf79d5eb41269ec9cd4a5854d4f5e6b5583e2e56819d34',
    'const.ts': '15ea2c9c61aa878b6488a017b9a5c01ebd931e62f40a51ecf188d72512a96e5b',
};
const folder = resolve(root, 'src/ticker');
for (const [name, expected] of Object.entries(sha256)) {
    const bytes = readFileSync(resolve(folder, name));
    if (createHash('sha256').update(bytes).digest('hex') !== expected) {
        throw new Error(name + ' differs from v8.23.0 (use original LF line endings).');
    }
}
// Resolve the two extensionless imports without editing Pixi's code.
registerHooks({
    resolve(spec, ctx, next) {
        return next(['./const', './TickerListener'].includes(spec) ? spec + '.ts' : spec, ctx);
    },
});
const { Ticker } = await import(pathToFileURL(resolve(folder, 'Ticker.ts')).href);
if (flags.includes('--origin-study')) {
    console.log(JSON.stringify(originStudy(Ticker), null, 2));
    process.exit(0);
}
const ticker = new Ticker();
const frames = [], step = 1000 / 60;
// Pin the evaluation order. The alternate expression is equal over real
// numbers, but not necessarily after JavaScript Number rounding.
const alternate = flags.includes('--alternate-grid');
const grid_formula = alternate ? '(60 + i) * 1000 / 60' : '1000 + i * (1000 / 60)';
const gridTime = alternate ? i => (60 + i) * 1000 / 60 : i => 1000 + i * step;
let i;
ticker.maxFPS = Number(cap);
ticker.add(() => frames.push(i));
for (i = 1; i <= 3600; i++) ticker.update(gridTime(i));

function gaps(series) {
    const hist = {};
    for (let k = 1; k < series.length; k++) {
        const gap = series[k] - series[k - 1];
        hist[gap] = (hist[gap] ?? 0) + 1;
    }
    return hist;
}
const rounded_ms = frames.map(index => Math.round(gridTime(index)));
const traceHash = createHash('sha256').update('cadencewitness-trace-v1\n', 'ascii');
for (let k = 0; k < frames.length; k++) {
    traceHash.update(`${frames[k]},${rounded_ms[k]}\n`, 'ascii');
}
console.log(JSON.stringify({
    commit, grid_formula, max_fps: Number(cap), synthetic_hz: 60, updates: 3600,
    callbacks: frames.length, gap_frames: gaps(frames), gap_rounded_ms: gaps(rounded_ms),
    ordered_trace_sha256: traceHash.digest('hex'),
    ...(flags.includes('--trace') ? {frames, rounded_ms} : {}),
}));
