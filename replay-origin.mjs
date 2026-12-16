function counts(frames) {
    const h = {};
    for (let i = 1; i < frames.length; i++) {
        const gap = frames[i] - frames[i - 1];
        h[gap] = (h[gap] ?? 0) + 1;
    }
    return {callbacks:frames.length,gap_frames:h};
}
function original(Ticker, base, max) {
    const ticker = new Ticker();
    const offset = base - 1000;
    ticker.lastTime = -1 + offset;
    // Shift both time origins, rather than changing the warm-up phase.
    // This accesses pinned class state only in the experimental harness.
    ticker._lastFrame = -1 + offset;
    ticker.maxFPS = max;
    const frames = [];
    const step = 1000 / 60;
    let i;
    ticker.add(() => frames.push(i));
    for (i = 1; i <= 3600; i++) ticker.update(base + i * step);
    return counts(frames);
}
function exact(base, max) {
    let prev = 3n * BigInt(base - 1001), lastFrame = prev;
    const min = 3000n / BigInt(max), frames = [];
    for (let i = 1; i <= 3600; i++) {
        const t = 3n * BigInt(base) + 50n * BigInt(i);
        if (t > prev) {
            const since = ((t - lastFrame) / 3n) * 3n;
            if (since >= min) {
                lastFrame = t - since % min;
                frames.push(i);
            }
            prev = t;
        }
    }
    return counts(frames);
}
export function originStudy(Ticker) {
    return [1000, 16384, 1000000].flatMap(origin =>
        [30, 24].map(cap => ({
            origin, cap,
            number: original(Ticker, origin, cap),
            exact: exact(origin, cap),
        }))
    );
}
