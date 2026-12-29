"""Real-browser verification of the exact final URL.

    python tools/test_browser.py <url.txt> [--out dir] [--skip-stock] [--skip-full] [--chromium]

Engines
  playwright-firefox : Playwright's Firefox build (Gecko), navigated to the URL.
  stock-firefox      : unmodified Mozilla Firefox release driven through geckodriver/Marionette; the URL is
                       pasted into the real address bar and submitted with Enter (browser-chrome context).
  chromium / chrome  : compatibility note only.

Checks (per engine)
  * page loads from the data: URL with networking disabled and without a single network request
  * PLAY button is shown; nothing touches Web Audio before the click
  * click -> AudioContext 'running', clock advances, analyser tap on the destination is non-silent
  * every scheduled AudioBuffer is captured and compared sample-by-sample with the Node reference render
  * schedule is gapless
  * stop / replay
  * one full-length real-time playback: the page returns to PLAY by itself at the right time
All audio is muted via preferences so the tests never play out loud.
"""
from __future__ import annotations

import base64
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

HOOK = r"""
(() => {
  if (window.__qrs) return;
  const q = window.__qrs = { chunks: [], ctxs: [], t0: performance.now() };
  const start0 = AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start = function (t) {
    q.chunks.push({ t: t, wall: performance.now(), ctxTime: this.context.currentTime, buf: this.buffer, ctx: q.ctxs.indexOf(this.context) });
    return start0.apply(this, arguments);
  };
  const AC = window.AudioContext;
  const Wrapped = function (o) {
    const c = new AC(o);
    c.__an = c.createAnalyser(); c.__an.fftSize = 2048;
    c.__born = performance.now(); c.__opts = o || null;
    q.ctxs.push(c);
    return c;
  };
  Wrapped.prototype = AC.prototype;
  window.AudioContext = Wrapped;
  const connect0 = AudioNode.prototype.connect;
  AudioNode.prototype.connect = function (dest, ...rest) {
    if (dest === this.context.destination && this.context.__an) connect0.call(this, this.context.__an);
    return connect0.call(this, dest, ...rest);
  };
  q.level = () => { const c = q.ctxs[q.ctxs.length - 1]; if (!c) return -1; const d = new Float32Array(2048); c.__an.getFloatTimeDomainData(d); let s = 0; for (const x of d) s += x * x; return Math.sqrt(s / d.length); };
  q.state = () => q.ctxs.map(c => c.state);
  q.info = () => ({ n: q.chunks.length, ctxs: q.ctxs.length, states: q.state(), rate: q.ctxs.length ? q.ctxs[q.ctxs.length - 1].sampleRate : 0,
                    time: q.ctxs.length ? q.ctxs[q.ctxs.length - 1].currentTime : 0, label: document.body.innerText.trim(), title: document.title });
  q.sched = () => q.chunks.map(c => [c.t, c.buf.duration, c.ctx, c.wall - q.t0, c.buf.sampleRate, c.buf.numberOfChannels]);
  q.b64 = (i) => { const b = q.chunks[i].buf, n = b.length, f = new Float32Array(2 * n); f.set(b.getChannelData(0)); f.set(b.getChannelData(1), n);
                   const u = new Uint8Array(f.buffer); let s = ''; for (let k = 0; k < u.length; k += 32768) s += String.fromCharCode.apply(null, u.subarray(k, k + 32768)); return btoa(s); };
})();
"""


def reference(url_file: Path, work: Path) -> tuple[np.ndarray, int]:
    from scipy.io import wavfile
    out = work / "reference-node.f32.wav"
    subprocess.run(["node", str(ROOT / "tools" / "render.mjs"), "--url", str(url_file), "--float", str(out), "--quiet"], check=True, cwd=ROOT)
    sr, x = wavfile.read(out)
    return x.astype(np.float32), sr


def compare(chunks: list[np.ndarray], ref: np.ndarray) -> dict:
    got = np.concatenate(chunks, axis=0)
    n = min(len(got), len(ref))
    d = np.abs(got[:n].astype(np.float64) - ref[:n].astype(np.float64))
    corr = float(np.corrcoef(got[:n].ravel(), ref[:n].ravel())[0, 1])
    return {"frames_browser": int(len(got)), "frames_reference": int(len(ref)), "max_abs_diff": float(d.max()), "mean_abs_diff": float(d.mean()),
            "correlation": corr, "bit_identical": bool(len(got) == len(ref) and np.array_equal(got, ref[:n]))}


def decode_chunk(b64: str) -> np.ndarray:
    f = np.frombuffer(base64.b64decode(b64), dtype=np.float32)
    n = len(f) // 2
    return np.stack([f[:n], f[n:]], axis=1)


def gapless(sched: list, ctx_index: int) -> dict:
    s = [c for c in sched if c[2] == ctx_index]
    gaps = [abs((b[0] - a[0]) - a[1]) for a, b in zip(s, s[1:])]
    return {"chunks": len(s), "max_schedule_error_s": max(gaps) if gaps else 0.0, "first_start_s": s[0][0] if s else None,
            "total_audio_s": round(sum(c[1] for c in s), 4), "buffer_rate": s[0][4] if s else None, "channels": s[0][5] if s else None}


# ----------------------------------------------------------------------------- generic driver-independent scenario
def scenario(ev, click, sleep, ref: np.ndarray, label: str, full: bool, expected_duration: float) -> dict:
    """ev(js) evaluates an expression in the page, click() performs a real user click on the button."""
    r: dict = {"engine": label}
    info = ev("__qrs.info()")
    r["before_click"] = {"label": info["label"], "title": info["title"], "audio_contexts": info["ctxs"], "scheduled": info["n"]}

    click()
    t_click = time.time()
    for _ in range(100):
        info = ev("__qrs.info()")
        if info["states"] and info["states"][-1] == "running" and info["time"] > 0.3:
            break
        sleep(0.1)
    r["after_click"] = {"label": info["label"], "state": info["states"][-1] if info["states"] else None, "context_rate": info["rate"],
                        "seconds_until_running": round(time.time() - t_click, 2)}
    c0 = ev("__qrs.info().time"); sleep(1.0); c1 = ev("__qrs.info().time")
    r["after_click"]["clock_advance_in_1s"] = round(c1 - c0, 3)
    levels = []
    for _ in range(12):
        levels.append(ev("__qrs.level()")); sleep(0.25)
    r["analyser_rms"] = {"min": round(min(levels), 5), "max": round(max(levels), 5), "non_silent": max(levels) > 1e-3}

    # wait until the engine has rendered everything ahead, then pull every buffer
    last = -1
    for _ in range(600):
        n = ev("__qrs.info().n")
        if n == last and n > 0:
            break
        last = n; sleep(0.5)
    sched = ev("__qrs.sched()")
    r["schedule"] = gapless(sched, 0)
    r["render_ahead"] = {"wall_ms_to_render_all": round(sched[-1][3] - sched[0][3] + 0, 1) if sched else None,
                         "realtime_factor": round(sum(c[1] for c in sched) / max(1e-9, (sched[-1][3] - sched[0][3]) / 1000), 1) if len(sched) > 1 else None}
    chunks = [decode_chunk(ev(f"__qrs.b64({i})")) for i in range(len(sched))]
    r["vs_node_reference"] = compare(chunks, ref)

    # stop
    click(); sleep(0.5)
    info = ev("__qrs.info()")
    r["stop"] = {"label": info["label"], "states": info["states"], "scheduled_after_stop": info["n"] - len(sched)}
    # replay
    click()
    for _ in range(100):
        info = ev("__qrs.info()")
        if len(info["states"]) > 1 and info["states"][-1] == "running" and info["n"] > len(sched):
            break
        sleep(0.1)
    first_again = decode_chunk(ev(f"__qrs.b64({len(sched)})"))
    r["replay"] = {"label": info["label"], "states": info["states"], "first_chunk_identical_to_first_run": bool(np.array_equal(first_again, chunks[0]))}

    if full:                                             # let this second playback run to its natural end
        t0 = time.time()
        deadline = t0 + expected_duration + 40
        ended = False
        while time.time() < deadline:
            info = ev("__qrs.info()")
            if "PLAY" in info["label"]:
                ended = True
                break
            sleep(1.0)
        wall = time.time() - t0
        sched2 = [c for c in ev("__qrs.sched()") if c[2] == 1]
        r["full_playback"] = {"returned_to_PLAY_by_itself": ended, "wall_seconds": round(wall, 1), "expected_seconds": expected_duration,
                              "chunks_second_run": len(sched2), "final_states": info["states"], "final_label": info["label"]}
    else:
        click()
    return r


# ----------------------------------------------------------------------------- Playwright engines
def run_playwright(url: str, ref: np.ndarray, out: Path, engine: str, full: bool, expected: float, channel: str | None = None) -> dict:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        if engine == "firefox":
            br = pw.firefox.launch(headless=True, firefox_user_prefs={"media.volume_scale": "0.0"})
        else:
            br = pw.chromium.launch(headless=True, args=["--mute-audio"], **({"channel": channel} if channel else {}))
        ctx = br.new_context(viewport={"width": 900, "height": 600})
        page = ctx.new_page()
        errors, requests = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type in ("error", "warning") else None)
        page.on("request", lambda rq: requests.append(rq.url[:80]))
        ctx.set_offline(True)
        page.add_init_script(HOOK)
        t0 = time.time()
        page.goto(url)
        page.wait_for_selector("button", timeout=20000)
        load_ms = (time.time() - t0) * 1000
        name = f"{engine}{'-' + channel if channel else ''}"
        page.screenshot(path=str(out / f"screenshot-{name}-play.png"))
        res = {"browser": f"{br.browser_type.name} {br.version}", "load_ms": round(load_ms), "offline": True}

        def click():
            page.click("button")

        def shot_after():
            page.screenshot(path=str(out / f"screenshot-{name}-stop.png"))

        first = {"done": False}

        def click_and_shot():
            click()
            if not first["done"]:
                first["done"] = True
                page.wait_for_timeout(300); shot_after()

        res.update(scenario(lambda js: page.evaluate(js), click_and_shot, lambda s: page.wait_for_timeout(int(s * 1000)), ref,
                            f"playwright-{name}", full, expected))
        res["page_errors"] = errors
        res["network_requests"] = [r for r in requests if not r.startswith("data:")]
        res["all_requests_seen"] = len(requests)
        br.close()
    return res


# ----------------------------------------------------------------------------- stock Firefox via Marionette
def run_stock(url: str, ref: np.ndarray, out: Path, full: bool, expected: float) -> dict:
    import stock_firefox
    from selenium.webdriver.common.by import By
    drv = stock_firefox.launch(headless=True, system_access=True)
    res: dict = {}
    try:
        caps = drv.capabilities
        res["browser"] = f"Mozilla Firefox {caps.get('browserVersion')} (build {caps.get('moz:buildID')}), geckodriver {caps.get('moz:geckodriverVersion')}"
        # ---- 1. the real address bar: paste + Enter
        how = "address bar: clipboard paste + Enter"
        try:
            drv.set_context("chrome")
            pasted = drv.execute_script("""
                const url = arguments[0];
                Services.io.offline = true;                      // Firefox "Work Offline": no network for this test
                Cc["@mozilla.org/widget/clipboardhelper;1"].getService(Ci.nsIClipboardHelper).copyString(url);
                gURLBar.focus(); gURLBar.select();
                goDoCommand("cmd_paste");
                const v = gURLBar.value;
                gURLBar.handleCommand();
                return {len: v.length, same: v === url, head: v.slice(0, 40), offline: Services.io.offline};
            """, url)
            res["address_bar"] = pasted
        except Exception as e:                           # pragma: no cover - environment dependent
            how = f"navigation (address-bar path unavailable: {type(e).__name__}: {str(e)[:120]})"
            drv.set_context("content")
            drv.get(url)
        finally:
            drv.set_context("content")
        res["opened_via"] = how
        t0 = time.time()
        while time.time() - t0 < 20:
            try:
                if drv.execute_script("return location.protocol") == "data:" and drv.find_elements(By.TAG_NAME, "button"):
                    break
            except Exception:
                pass
            time.sleep(0.2)
        res["location_is_exact_url"] = drv.execute_script("return location.href === arguments[0]", url)
        res["location_length"] = drv.execute_script("return location.href.length")
        res["secure_context"] = drv.execute_script("return isSecureContext")
        res["navigator_online"] = drv.execute_script("return navigator.onLine")
        # ---- 2. is the default autoplay policy active here?  (a context created without a gesture must stay suspended)
        res["autoplay_policy_probe"] = drv.execute_async_script("""
            const done = arguments[arguments.length - 1];
            const c = new AudioContext(); const o = c.createOscillator(); o.connect(c.destination); o.start();
            setTimeout(() => { const s = c.state; c.close(); done({state_without_gesture_after_1s: s}); }, 1000);
        """)
        drv.execute_script(HOOK)
        drv.save_screenshot(str(out / "screenshot-stock-firefox-play.png"))
        button = lambda: drv.find_element(By.TAG_NAME, "button")
        first = {"done": False}

        def click():
            button().click()
            if not first["done"]:
                first["done"] = True
                time.sleep(0.3)
                drv.save_screenshot(str(out / "screenshot-stock-firefox-stop.png"))

        res.update(scenario(lambda js: drv.execute_script("return " + js), click, time.sleep, ref, "stock-firefox", full, expected))
        res["resource_entries"] = drv.execute_script("return performance.getEntriesByType('resource').length")
    finally:
        drv.quit()
    return res


def main():
    args = sys.argv[1:]
    url_file = Path(next(a for a in args if not a.startswith("--")))
    out = Path(args[args.index("--out") + 1]) if "--out" in args else ROOT / "experiments" / "verification"
    out.mkdir(parents=True, exist_ok=True)
    url = url_file.read_text(encoding="ascii").strip()
    ref, sr = reference(url_file, out)
    expected = len(ref) / sr
    full = "--skip-full" not in args
    results = {"url_bytes": len(url), "reference_frames": int(len(ref)), "reference_seconds": expected}
    results["playwright_firefox"] = run_playwright(url, ref, out, "firefox", full, expected)
    (out / "browser-tests.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    if "--skip-stock" not in args:
        results["stock_firefox"] = run_stock(url, ref, out, full, expected)
        (out / "browser-tests.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    if "--chromium" in args:
        results["playwright_chromium"] = run_playwright(url, ref, out, "chromium", False, expected)
        try:
            results["chrome_stable"] = run_playwright(url, ref, out, "chromium", False, expected, channel="chrome")
        except Exception as e:                           # pragma: no cover
            results["chrome_stable"] = {"error": str(e)[:200]}
    (out / "browser-tests.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
