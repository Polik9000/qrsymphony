"""Measure how fast a candidate renders in a real browser (the engine renders ahead of playback,
so this number decides whether slow phones can keep up).

    python tools/perf_browser.py <file.js | url.txt> [firefox|chromium] [--bars N]

Reports milliseconds per rendered bar and the real-time factor. Audio is muted.
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HOOK = """
window.__starts = [];
const _start = AudioBufferSourceNode.prototype.start;
AudioBufferSourceNode.prototype.start = function (t) { window.__starts.push([performance.now(), t, this.buffer.duration]); return _start.apply(this, arguments); };
"""


def measure(src: str, browser: str = "firefox", bars: int | None = None, headless: bool = True) -> dict:
    is_url = src.startswith("data:")
    with sync_playwright() as pw:
        br = (pw.firefox.launch(headless=headless, firefox_user_prefs={"media.volume_scale": "0.0"}) if browser == "firefox"
              else pw.chromium.launch(headless=headless, args=["--mute-audio"]))
        page = br.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.add_init_script(HOOK)
        if is_url:
            page.goto(src)
        else:
            page.goto("data:text/html,<body>")
            page.add_script_tag(content=src)
        page.wait_for_selector("button", timeout=15000)
        page.evaluate("window.__t0 = performance.now()")
        page.click("button")
        target = bars or 10 ** 9
        last = -1
        for _ in range(600):
            page.wait_for_timeout(250)
            n = page.evaluate("window.__starts.length")
            if n >= target or (n == last and n > 0):
                break
            last = n
        starts = page.evaluate("window.__starts")
        t0 = page.evaluate("window.__t0")
        version = br.version
        br.close()
    ts = [s[0] for s in starts]
    per = [b - a for a, b in zip([t0] + ts[:-1], ts)]
    dur = sum(s[2] for s in starts)
    total = ts[-1] - t0
    return {"browser": f"{browser} {version}", "chunks": len(starts), "audio_s": round(dur, 2), "render_ms": round(total, 1),
            "realtime_factor": round(dur / (total / 1000), 1), "first_chunk_ms": round(per[0], 1),
            "ms_per_chunk_median": round(sorted(per)[len(per) // 2], 1), "ms_per_chunk_max": round(max(per), 1),
            "schedule_contiguous": all(abs((b[1] - a[1]) - a[2]) < 1e-6 for a, b in zip(starts, starts[1:])), "errors": errors}


if __name__ == "__main__":
    arg = sys.argv[1]
    browser = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else "firefox"
    bars = int(sys.argv[sys.argv.index("--bars") + 1]) if "--bars" in sys.argv else None
    text = Path(arg).read_text(encoding="utf-8")
    print(json.dumps(measure(text.strip() if text.startswith("data:") else text, browser, bars)))
