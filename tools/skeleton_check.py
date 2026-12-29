"""Phase A walking skeleton: push a 2-second beep through the whole delivery chain.

    JS -> zopfli -> digits -> data: URL -> QR (byte + numeric segments) -> decode -> real Firefox -> audio

Also probes the browser features the final design depends on.
Usage:  python tools/skeleton_check.py [firefox|chromium] [loop|hex]
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import qrsym  # noqa: E402

BEEP_JS = (
    "document.body.innerHTML='<button id=p style=font-size:9vw>PLAY</button>';"
    "onclick=_=>{A=new AudioContext({sampleRate:48e3});b=A.createBuffer(2,96e3,48e3);"
    "for(c=0;c<2;c++)for(d=b.getChannelData(c),i=0;i<96e3;i++)d[i]=Math.sin(i*.0576)*.3*Math.exp(-i/3e4);"
    "s=A.createBufferSource();s.buffer=b;s.connect(A.destination);s.start();window.started=1}"
)

PROBE = r"""async () => {
  const r = {ua: navigator.userAgent, secure: isSecureContext, origin: origin, proto: location.protocol,
             fromHex: typeof Uint8Array.fromHex, worklet: typeof AudioWorkletNode, formats: {}};
  for (const f of ['deflate-raw', 'deflate', 'gzip', 'brotli', 'zstd']) {
    try { new DecompressionStream(f); r.formats[f] = true; } catch (e) { r.formats[f] = false; }
  }
  return r;
}"""


def main():
    browser_name = sys.argv[1] if len(sys.argv) > 1 else "firefox"
    boot = sys.argv[2] if len(sys.argv) > 2 else "loop"
    out = Path(__file__).resolve().parent.parent / "experiments" / "000-skeleton"
    out.mkdir(parents=True, exist_ok=True)

    p = qrsym.pack(BEEP_JS, boot)
    assert qrsym.unpack(p.url) == BEEP_JS
    report = {"boot": boot, "js_bytes": len(BEEP_JS), "deflate_bytes": len(p.raw), "digits": len(p.digits),
              "url_bytes": len(p.url), "head_bytes": len(p.head)}

    # --- QR round trip (smallest version that fits, level M)
    sym = qrsym.encode(p.url, "M")
    m = sym.matrix()
    img = qrsym.to_image(m, 8, 4)
    img.save(out / f"beep-{boot}.png")
    (out / f"beep-{boot}.svg").write_text(qrsym.to_svg(m), encoding="utf-8")
    zx = qrsym.decode_zxing(img)
    cv = qrsym.decode_opencv(img)
    report["qr"] = {"version": sym.version, "format": qrsym.read_format_info(m),
                    "segments": [(s.get_mode()._modebits, s.get_num_chars()) for s in sym.segments],
                    "zxing_match": bool(zx) and zx[0]["text"] == p.url, "zxing_ec": zx[0]["ec_level"] if zx else None,
                    "zxing_extra": str(zx[0]["extra"]) if zx else None,
                    "opencv_match": cv == p.url}

    # --- real browser
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        if browser_name == "firefox":
            br = pw.firefox.launch(headless=True, firefox_user_prefs={"media.volume_scale": "0.0"})
        else:
            br = pw.chromium.launch(headless=True, args=["--mute-audio"])
        ctx = br.new_context()
        page = ctx.new_page()
        errors, requests = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        page.on("request", lambda r: requests.append(r.url[:60]))
        ctx.set_offline(True)
        page.goto(p.url)
        page.wait_for_selector("#p", timeout=10000)
        report["browser"] = {"version": br.version, "probe": page.evaluate(PROBE),
                             "button": page.inner_text("#p"),
                             "started_before_click": page.evaluate("window.started||0")}
        page.click("#p")
        page.wait_for_function("window.started===1", timeout=5000)
        # Firefox needs ~0.3 s (first start in a fresh process: up to ~1.1 s) to open the audio device.
        page.wait_for_function("A.state==='running'", timeout=8000)
        t0 = page.evaluate("A.currentTime")
        page.wait_for_timeout(700)
        report["browser"].update({"state": page.evaluate("A.state"), "sampleRate": page.evaluate("A.sampleRate"),
                                  "currentTime_advance": round(page.evaluate("A.currentTime") - t0, 3),
                                  "peak": page.evaluate("Math.max(...b.getChannelData(0).slice(0,2000))"),
                                  "errors": errors, "requests": requests})
        br.close()

    (out / f"report-{browser_name}-{boot}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
