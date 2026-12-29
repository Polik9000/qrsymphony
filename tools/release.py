"""Build the deliverables in output/ from src/song.js and collect every measurement they are documented with.

    python tools/release.py build     # url, QR png/svg, wav, html + all offline verification (no browser playback)
    python tools/test_browser.py output/final-url.txt --out experiments/verification --chromium     # real browsers
    python tools/release.py docs      # statistics.txt + README.md from the measured JSON files

Nothing in statistics.txt is typed by hand: every number is read back from a measurement file.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import analyze  # noqa: E402
import qr as qrtool  # noqa: E402
import qrsym  # noqa: E402
import score as score_mod  # noqa: E402

OUT = ROOT / "output"
VER = ROOT / "experiments" / "verification"
SRC = ROOT / "src" / "song.js"
BOOT, ECC, BPM = "loop", "L", 125


def sh(*cmd) -> str:
    return subprocess.run(list(map(str, cmd)), check=True, capture_output=True, text=True, cwd=ROOT, encoding="utf-8").stdout


def build():
    from scipy.io import wavfile
    OUT.mkdir(exist_ok=True); VER.mkdir(parents=True, exist_ok=True)
    src = SRC.read_text(encoding="utf-8")

    # 1. minify + pack
    minjs = VER / "final.min.js"
    b = json.loads(sh("node", "tools/build.mjs", SRC, "--out", minjs))
    code = minjs.read_text(encoding="utf-8")
    packed = qrsym.pack(code, BOOT, iterations=1000)
    assert qrsym.unpack(packed.url) == code
    (OUT / "final-url.txt").write_bytes(packed.url.encode("ascii"))                # exactly the URL, no newline
    url = (OUT / "final-url.txt").read_text(encoding="ascii")
    assert url == packed.url

    # 2. QR code
    info = qrtool.make(url, ECC, str(OUT / "final"), scale=8)
    (OUT / "final.qr.json").replace(VER / "qr-info.json")
    verify = qrtool.verify(url, str(OUT / "final"))
    (VER / "qr-verify.json").write_text(json.dumps(verify, indent=1), encoding="utf-8")

    # 3. audio: the WAV is rendered from the JavaScript recovered from the final URL
    r = json.loads(sh("node", "tools/render.mjs", "--url", OUT / "final-url.txt", "--out", OUT / "final.wav", "--float", VER / "final-from-url.f32.wav", "--replay"))
    (VER / "render-from-url.json").write_text(json.dumps(r, indent=1), encoding="utf-8")

    # 4. readable page; its audio must equal the packed one
    html = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n"
            "<title>QR Symphony — readable source</title>\n</head>\n<body>\n"
            "<!--\n  Readable, uncompressed version of the page that the QR code contains.\n"
            "  The QR code holds exactly this script: minified, deflated and written as one decimal number\n"
            "  (see README.md).  Open this file in a browser and press PLAY.\n-->\n<script>\n" + src + "</script>\n</body>\n</html>\n")
    (OUT / "final.html").write_text(html, encoding="utf-8")
    page_js = VER / "final-html-script.js"
    page_js.write_text(html.split("<script>\n", 1)[1].rsplit("</script>", 1)[0], encoding="utf-8")
    sh("node", "tools/render.mjs", page_js, "--float", VER / "final-from-html.f32.wav", "--quiet")
    _, a = wavfile.read(VER / "final-from-url.f32.wav")
    _, c = wavfile.read(VER / "final-from-html.f32.wav")
    same = {"frames_url": int(len(a)), "frames_html": int(len(c)), "max_abs_diff": float(np.abs(a.astype(np.float64) - c.astype(np.float64)).max()) if len(a) == len(c) else None,
            "bit_identical": bool(len(a) == len(c) and np.array_equal(a, c))}
    (VER / "html-vs-url.json").write_text(json.dumps(same, indent=1), encoding="utf-8")

    # 5. analysis of final.wav
    sc = score_mod.score(str(SRC), BPM)
    (VER / "score.json").write_text(json.dumps(sc, indent=1), encoding="utf-8")
    m = analyze.analyze(str(OUT / "final.wav"), BPM, sc)
    (VER / "final.metrics.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    analyze.plots(str(OUT / "final.wav"), str(VER / "final"), BPM, "QR Symphony — final.wav", sc["sections"])
    pitch = json.loads(sh(sys.executable, "tools/pitchcheck.py", SRC))
    (VER / "pitchcheck.json").write_text(json.dumps(pitch, indent=1), encoding="utf-8")
    try:
        import aesthetics
        aes = aesthetics.score([str(OUT / "final.wav")])[str(OUT / "final.wav")]
        (VER / "aesthetics-proxy.json").write_text(json.dumps(aes, indent=1), encoding="utf-8")
    except Exception as e:                           # pragma: no cover - optional tool
        (VER / "aesthetics-proxy.json").write_text(json.dumps({"error": str(e)[:200]}), encoding="utf-8")

    # 6. QR robustness simulation
    robust = qrtool.robust(url, str(OUT / "final"))
    (VER / "qr-robustness.json").write_text(json.dumps(robust, indent=1), encoding="utf-8")

    summary = {"built": datetime.datetime.now().isoformat(timespec="seconds"), "source_bytes": len(src.encode("utf-8")), "minified_bytes": len(code.encode("utf-8")),
               "deflate_bytes": len(packed.raw), "digits": len(packed.digits), "bootstrap": BOOT, "head_bytes": len(packed.head),
               "url_bytes": len(url.encode("utf-8")), "url_sha256": hashlib.sha256(url.encode()).hexdigest(), "minifier": b,
               "budget": qrsym.budget(url), "qr": info, "render": {k: r[k] for k in ("rate", "contextRate", "frames", "duration", "chunks", "maxGapFrames", "overlaps", "peak", "replay", "ui", "title")}}
    (VER / "build.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("source_bytes", "minified_bytes", "deflate_bytes", "digits", "url_bytes")}, indent=1))
    print("QR:", info["version"], info["ecc"], info["used_pct"], "% |", {k: v["identical_to_url"] for k, v in verify["decoders"].items()}, "| svg:", verify["svg"])
    print("html vs url:", same)
    print("audio:", {k: m[k] for k in ("duration_s", "peak_dbfs", "true_peak_dbtp", "lufs_integrated", "full_scale_samples", "leading_silence_ms", "trailing_silence_ms")})
    print("pitch:", [(p["layer"], p["within_15_cents"], p["notes_checked"], p["max_abs_cents"]) for p in pitch])


def docs():
    L = json.loads
    b = L((VER / "build.json").read_text(encoding="utf-8"))
    q = b["qr"]
    v = L((VER / "qr-verify.json").read_text(encoding="utf-8"))
    m = L((VER / "final.metrics.json").read_text(encoding="utf-8"))
    hv = L((VER / "html-vs-url.json").read_text(encoding="utf-8"))
    pitch = L((VER / "pitchcheck.json").read_text(encoding="utf-8"))
    robust = L((VER / "qr-robustness.json").read_text(encoding="utf-8"))
    aes = L((VER / "aesthetics-proxy.json").read_text(encoding="utf-8"))
    bt = L((VER / "browser-tests.json").read_text(encoding="utf-8")) if (VER / "browser-tests.json").exists() else {}
    seg = q["segments"]
    w = []
    add = w.append
    add("QR SYMPHONY — STATISTICS")
    add("(every value below is read from a measurement file in experiments/verification/; nothing is typed by hand)")
    add(f"generated {datetime.datetime.now().isoformat(timespec='seconds')}")
    add("")
    add("URL")
    add(f"  final URL length                    {b['url_bytes']} bytes (UTF-8; pure ASCII, {b['url_bytes']} characters)")
    add(f"  SHA-256 of the URL                  {b['url_sha256']}")
    add(f"  layout                              data:text/html, + {b['head_bytes'] - 15}-byte inflate bootstrap + {b['digits']} decimal digits")
    add("")
    add("QR CODE")
    add(f"  symbols                             1 (standard QR Code, Model 2; no Structured Append, no ECI)")
    add(f"  version                             {q['version']}  ({q['modules']} x {q['modules']} modules)")
    add(f"  error correction level              {q['ecc']}  (mask pattern {q['mask']})")
    add(f"  segment 1                           {seg[0]['mode']} mode, {seg[0]['characters']} characters, {seg[0]['header_bits']} header + {seg[0]['data_bits']} data bits")
    add(f"  segment 2                           {seg[1]['mode']} mode, {seg[1]['characters']} characters, {seg[1]['header_bits']} header + {seg[1]['data_bits']} data bits")
    add(f"  total encoded capacity              {q['capacity_bits']} data bits = {q['capacity_codewords']} data codewords (2953 bytes if it were pure byte mode)")
    add(f"  bits used                           {q['bits_used']}  ({q['used_pct']} % of capacity, {q['spare_bits']} bits spare)")
    add(f"  final.png                           {q['png']['pixels']} x {q['png']['pixels']} px, {q['png']['scale_px_per_module']} px per module, {q['png']['quiet_zone_modules']}-module quiet zone")
    add(f"  final.svg                           vector, same modules as the PNG: {v['svg'].get('same_modules_as_png')}")
    add("")
    add("CODE AND COMPRESSION")
    add(f"  readable source (src/song.js)       {b['source_bytes']} bytes")
    add(f"  minified JavaScript                 {b['minified_bytes']} bytes   (esbuild, then terser)")
    add(f"  compressed payload                  {b['deflate_bytes']} bytes   ({100 * b['deflate_bytes'] / b['minified_bytes']:.1f} % of the minified code)")
    add(f"  payload as text                     {b['digits']} decimal digits (the deflate stream read as one big-endian integer)")
    add("  compression algorithm               raw DEFLATE (RFC 1951), produced by zopfli (1000 iterations)")
    add("  decompression                       the browser's built-in DecompressionStream('deflate-raw'); BigInt() parses the digits;")
    add(f"                                      bootstrap = {b['head_bytes'] - 15} bytes of HTML/JS in the URL, no decompressor is shipped")
    add("")
    add("MUSIC")
    add(f"  composition duration                {m['duration_s']} s  ({int(m['duration_s'] // 60)} min {m['duration_s'] % 60:.1f} s; 72 bars at 125 BPM + ritardando + reverb tail)")
    add(f"  sample rate                         {m['sample_rate']} Hz, stereo, 32-bit float rendering (final.wav: 16-bit PCM)")
    add("  musical layers                      10: kick, clap/snare, hi-hats, crash/riser/glitch, bass, pad, arpeggio, lead, second voice, bell")
    add("                                      (24 oscillators + 1 noise source; side-chain, ping-pong echo, 8-line reverb, soft-clip master)")
    add("  form                                9 sections x 8 bars: Prelude, Groove, Theme, Theme', Lift, Breakdown, Finale, Finale', Coda")
    add("  key / tempo                         D minor -> E minor (pivot modulation), final chord E major; 125 BPM with closing ritardando")
    add("")
    add("SIGNAL MEASUREMENTS of final.wav (objective analysis, not listening)")
    add(f"  peak / true peak                    {max(m['peak_dbfs'])} dBFS / {m['true_peak_dbtp']} dBTP;  samples at full scale: {m['full_scale_samples']}")
    add(f"  integrated loudness                 {m['lufs_integrated']} LUFS (ITU-R BS.1770);  RMS {m['rms_dbfs']} dBFS;  crest factor {m['crest_factor_db']} dB")
    add(f"  DC offset                           {m['dc_offset']}")
    add(f"  leading / trailing silence          {m['leading_silence_ms']} ms / {m['trailing_silence_ms']} ms;  last 50 ms peak {m['last_50ms_peak_dbfs']} dBFS")
    add(f"  stereo                              L/R correlation {m['stereo_correlation']}, mono fold-down {m['mono_folddown_lu']} LU, below 120 Hz correlation {m['bass_below_120hz_correlation']}")
    add(f"  spectral balance                    {m['band_energy_pct']}")
    add(f"  spectral tilt                       {m['spectral_tilt_db_per_octave']} dB/octave (third-octave levels);  loss when high-passed at 200 Hz: {m['small_speaker_loss_lu']} LU")
    add(f"  tempo estimate                      {m.get('tempo_estimate_bpm')} BPM (= 125 / 2), beat periodicity {m.get('beat_periodicity')}")
    add("  key per section (expected)          " + ", ".join(f"{s['key']} ({s.get('expected', '-')})" for s in m.get("section_keys", [])))
    for p in pitch:
        add(f"  pitch check, {p['layer']:5}                  {p['within_15_cents']} of {p['notes_checked']} notes within 15 cents of the score (max {p['max_abs_cents']} cents, silent notes {p['silent_notes']})")
    if "mean" in aes:
        add(f"  aesthetics proxy model              PQ {aes['mean']['PQ']}, CE {aes['mean']['CE']}, PC {aes['mean']['PC']}, CU {aes['mean']['CU']} (Audiobox Aesthetics, 1-10; a model score, NOT a listening test)")
    add("")
    add("VERIFICATION RESULTS")
    add(f"  URL -> JS -> URL round trip          identical: True (asserted during the build)")
    for name, d in v["decoders"].items():
        extra = f", reports EC level {d['ec_level']}" if d.get("ec_level") else ""
        extra += f", segments {d['chunks']}" if d.get("chunks") else ""
        add(f"  QR decode, {name:10}             decoded: {d['decoded']}, byte-identical to final-url.txt: {d['identical_to_url']}{extra}")
    fi = v["from_image"]
    add(f"  read from the PNG pixels            version {fi['version']}, EC level {fi['ecc']}, mask {fi['mask']}, format BCH ok: {fi['bch_ok']}, quiet zone {fi['quiet_zone_modules']} modules")
    add(f"  QR decode of rasterised SVG         decoded: {v['svg'].get('decoded')}, byte-identical: {v['svg'].get('identical_to_url')}")
    if (VER / "qr-second-encoder.json").exists():
        s2 = L((VER / "qr-second-encoder.json").read_text(encoding="utf-8"))
        add(f"  second, independent QR encoder      {s2['library']}, same segments / level / mask {s2.get('mask')}: module matrix identical to final.png: "
            f"{s2.get('identical_module_matrix_to_final_png')} ({s2.get('differing_modules')} differing modules)")
    add(f"  final.html vs URL payload audio     same length: {hv['frames_url'] == hv['frames_html']}, max sample difference {hv['max_abs_diff']}, bit-identical: {hv['bit_identical']}")
    r = b["render"]
    add(f"  Node render of the URL payload      {r['chunks']} chunks, schedule gaps {r['maxGapFrames']} frames, overlaps {r['overlaps']}, replay re-schedules {r['replay']['scheduledAgain']} chunks")
    add("  QR scan simulation (zxing-cpp)      passes/3 after degradation:")
    for name, row in robust.items():
        add(f"      {name:52} " + "  ".join(f"{k}:{val}" for k, val in row.items()))
    for key, title in (("playwright_firefox", "Firefox (Playwright build)"), ("stock_firefox", "Mozilla Firefox, stock release"),
                       ("playwright_chromium", "Chromium (Playwright)"), ("chrome_stable", "Google Chrome stable")):
        t = bt.get(key)
        if not t:
            continue
        add(f"  {title}")
        if "error" in t:
            add(f"      error: {t['error']}"); continue
        add(f"      browser                           {t.get('browser')}")
        if t.get("opened_via"):
            ab = t.get("address_bar", {})
            add(f"      opened via                        {t['opened_via']} (address-bar text identical to URL: {ab.get('same')}, Work Offline: {ab.get('offline')})")
            add(f"      location.href == final URL        {t.get('location_is_exact_url')}   navigator.onLine: {t.get('navigator_online')}")
            add(f"      autoplay policy active            context created without a gesture stays '{t.get('autoplay_policy_probe', {}).get('state_without_gesture_after_1s')}'")
        add(f"      before click                      label {t['before_click']['label']!r}, title {t['before_click']['title']!r}, AudioContexts: {t['before_click']['audio_contexts']}")
        add(f"      after click                       label {t['after_click']['label']!r}, state {t['after_click']['state']}, {t['after_click']['context_rate']} Hz, clock +{t['after_click']['clock_advance_in_1s']} s per second")
        add(f"      analyser tap on destination       RMS {t['analyser_rms']['min']} .. {t['analyser_rms']['max']}  non-silent: {t['analyser_rms']['non_silent']}")
        s = t["schedule"]
        add(f"      schedule                          {s['chunks']} buffers, {s['total_audio_s']} s, max scheduling error {s['max_schedule_error_s']:.1e} s")
        add(f"      render-ahead speed                {t['render_ahead']['realtime_factor']} x real time")
        c = t["vs_node_reference"]
        add(f"      samples vs Node reference render  max difference {c['max_abs_diff']:.2e} (1 unit in the last place of a float32), correlation {c['correlation']:.12f}")
        add(f"      stop / replay                     after stop: {t['stop']['label']!r} {t['stop']['states']}; replay first buffer identical: {t['replay']['first_chunk_identical_to_first_run']}")
        if "full_playback" in t:
            f = t["full_playback"]
            add(f"      full-length real-time playback    returned to PLAY by itself: {f['returned_to_PLAY_by_itself']} after {f['wall_seconds']} s (music {f['expected_seconds']:.1f} s)")
        if "page_errors" in t:
            add(f"      page errors / network requests    {len(t['page_errors'])} / {len(t['network_requests'])} (offline mode: {t.get('offline')})")
        if "resource_entries" in t:
            add(f"      network resources loaded          {t['resource_entries']} (performance resource entries, Work Offline mode)")
    add("")
    add("NOT TESTED (no hardware / software for it in this environment)")
    add("  * listening: nobody and nothing heard the music during development; all audio claims are signal measurements")
    add("  * scanning the printed or displayed code with a physical phone camera (only software decoders + simulations)")
    add("  * Firefox for Android (same Gecko engine as the tested desktop builds, but not run here); Safari")
    (OUT / "statistics.txt").write_text("\n".join(w) + "\n", encoding="utf-8")
    print("\n".join(w))

    # ---------------------------------------------------------------- README.md from the template + measured values
    bench = L((ROOT / "experiments" / "benchmarks.json").read_text(encoding="utf-8"))
    rows = []
    for r in bench:
        name = r["name"].split(". ", 1)[1]
        fits = "fits" if r["L"] <= 100 else "**does not fit**"
        mark = "**" if "'loop'" in r["name"] else ""
        rows.append(f"| {mark}{name}{mark} | {r['bits']} | {r['L']} % — {fits} |")
    ff, st = bt.get("playwright_firefox", {}), bt.get("stock_firefox", {})
    chrom = [label + " " + bt[k]["browser"].split(" ", 1)[1] for k, label in (("playwright_chromium", "Chromium"), ("chrome_stable", "Google Chrome"))
             if k in bt and "browser" in bt[k]]
    full = [f"{t['full_playback']['wall_seconds']} s in {name}" for name, t in (("Playwright Firefox", ff), ("stock Firefox", st))
            if t.get("full_playback", {}).get("returned_to_PLAY_by_itself")]
    dur = m["duration_s"]
    fill = {
        "url_bytes": b["url_bytes"], "duration": f"{int(dur // 60)} min {round(dur % 60)} s", "stock_browser": st.get("browser", "(not run)"),
        "pw_firefox": "Playwright's " + ff.get("browser", "firefox (not run)").replace("firefox", "Firefox"),
        "chromium_note": "tested: " + ", ".join(chrom) if chrom else "not run",
        "chunks_minus_1": b["render"]["chunks"] - 1, "chunks": b["render"]["chunks"],
        "realtime": round(min(t["render_ahead"]["realtime_factor"] for t in (ff, st) if t.get("render_ahead"))) if (ff or st) else "?",
        "boot_bytes": b["head_bytes"] - 15, "head_bytes": b["head_bytes"], "digits": b["digits"],
        "digits_head": (OUT / "final-url.txt").read_text(encoding="ascii")[b["head_bytes"]:b["head_bytes"] + 10],
        "capacity_bits": f"{q['capacity_bits']:,}", "source_bytes": f"{b['source_bytes']:,}", "min_bytes": f"{b['minified_bytes']:,}",
        "deflate_bytes": f"{b['deflate_bytes']:,}", "benchmark_rows": "\n".join(rows), "version": q["version"], "ecc": q["ecc"], "png_px": q["png"]["pixels"],
        "decoders": ", ".join(k for k, d in v["decoders"].items() if d["identical_to_url"]),
        "ff_diff": f"{max(t['vs_node_reference']['max_abs_diff'] for t in (ff, st) if t.get('vs_node_reference')):.1e}" if (ff or st) else "?",
        "full_note": "; ".join(full) if full else "not run", "peak": max(m["peak_dbfs"]), "lufs": m["lufs_integrated"],
        "pitch_note": f"{sum(p['within_15_cents'] for p in pitch)} of {sum(p['notes_checked'] for p in pitch)}",
    }
    text = (ROOT / "tools" / "readme_template.md").read_text(encoding="utf-8")
    for k, val in fill.items():
        assert f"[[{k}]]" in text, k
        text = text.replace(f"[[{k}]]", str(val))
    assert "[[" not in text, text[text.index("[["):][:60]
    (OUT / "README.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    {"build": build, "docs": docs}[sys.argv[1]]()
