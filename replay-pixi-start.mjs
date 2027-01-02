// Node 24: actual pinned Ticker classes; synthetic clock and RAF only.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [release, candidate] = process.argv.slice(2);
if (!release || !candidate || process.argv.length !== 4) throw Error('Expected release and candidate source roots');
const pins = [
  ['release', release, 'faa85b9db4656c4cfcca7ad21a2d0049b18ff85b', 'a032a08ee56cc0762ab56ae52ad19a0dc0837a5a3cfaa947b59f0cbfc0fca30a'],
  ['candidate', candidate, '0494d95c451c64094aa901f3b43631c4d37b64b0', 'f0b9c0fb42ec5e1234ab0bc031d3ce06e1bc80d75993e403ae947c71249cc974'],
];
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
registerHooks({resolve(spec, ctx, next) {
    return next(['./const', './TickerListener'].includes(spec) ? spec + '.ts' : spec, ctx);
}});
function simulate(Ticker, mode, seed, digits) {
  const saved = Object.fromEntries(['performance','requestAnimationFrame','cancelAnimationFrame'].map(k => [k,Object.getOwnPropertyDescriptor(globalThis,k)]));
  let clock = seed, id = 0, index = 0;
  const queued = new Map(), trace = [];
  const globals = {
    performance: {now: () => clock},
    requestAnimationFrame: fn => {queued.set(++id, fn); return id;},
    cancelAnimationFrame: id => queued.delete(id),
  };
  for (const [k, value] of Object.entries(globals)) Object.defineProperty(globalThis,k,{configurable:true,writable:true,value});
  const ticker = new Ticker();
  try {
    ticker.maxFPS = 30;
    ticker.add(t => trace.push([index, t.deltaMS, t.elapsedMS]));
    if (mode === 'started') ticker.start();
    else ticker.update(seed);
    const bootstrap = trace.splice(0);
    const step = 1000 / 60;
    for (index = 1; index <= 600; index++) {
      const ideal = 1000 + index * step;
      clock = digits === null ? ideal : Math.round(ideal * 10**digits) / 10**digits;
      if (mode === 'manual') ticker.update(clock);
      else {
        if (queued.size !== 1) throw Error('Expected one queued frame');
        const [key, fn] = queued.entries().next().value;
        queued.delete(key);
        fn(clock);
      }
    }
    ticker.stop();
    if (queued.size !== 0) throw Error('Pending frame after stop');
    let prev = 0;
    const gaps = {};
    for(const [frame, delta, elapsed] of trace) {
      if (frame <= prev || !Number.isFinite(delta) || !Number.isFinite(elapsed)) throw Error('Invalid trace');
      const gap = frame - prev;
      gaps[gap] = (gaps[gap] ?? 0) + 1; prev = frame;
    }
    return {mode, seed, digits, bootstrap_callbacks:bootstrap.length, callbacks:trace.length, gaps_from_anchor:gaps,
      first_indices:trace.slice(0,12).map(r=>r[0]), first_delta_ms:trace.slice(0,6).map(r=>r[1]), ordered_trace_sha256:sha(JSON.stringify(trace))};
  } finally {
    ticker.destroy();
    for (const [k, desc] of Object.entries(saved)) {
      if (desc) Object.defineProperty(globalThis,k,desc); else delete globalThis[k];
    }
  }
}
const results=[];
for (const [name,root,commit,tickerHash] of pins) {
  const folder=resolve(root,'src/ticker');
  for(const [file, hash] of Object.entries({'Ticker.ts':tickerHash,
    'TickerListener.ts':'ff921944582fd418cacf79d5eb41269ec9cd4a5854d4f5e6b5583e2e56819d34',
    'const.ts':'15ea2c9c61aa878b6488a017b9a5c01ebd931e62f40a51ecf188d72512a96e5b'})) {
    if (sha(readFileSync(resolve(folder,file))) !== hash) throw Error('Source mismatch: '+file);
  }
  const {Ticker}=await import(pathToFileURL(resolve(folder,'Ticker.ts')).href);
  const cases=[];
  for(const mode of ['manual','started'])
    for(const seed of [999.95,999.999,1000])
      for(const digits of [null,1,3]) cases.push(simulate(Ticker,mode,seed,digits));
  results.push({name,commit,cases});
}
console.log(JSON.stringify({method:'actual Ticker; synthetic queued animation frames; 600 post-bootstrap updates at 60 Hz; 30 cap', results},null,2));
