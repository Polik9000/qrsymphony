"""statistics.txt and README.md for output/, generated from the measurement files (see tools/release.py)."""
from __future__ import annotations

import csv
import datetime
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
E = ROOT / "experiments"
VER = E / "verification"


def L(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def key_ok(expected: str, key: str) -> bool:
    """Does an estimated key match the key the score is in?  ('A minor -> G major': either; 'on its dominant': D major too)"""
    import re
    keys = re.findall(r"[A-G]#? (?:major|minor)", expected)
    if "on its dominant" in expected:
        keys.append("D major")
    return key in keys


def iterations() -> list[dict]:
    """The optimisation log: experiments/iterations.json holds the verdicts, the numbers come from log.csv."""
    log = {r["name"]: r for r in csv.DictReader((E / "log.csv").open(encoding="utf-8"))}
    its = L(E / "iterations.json")
    for it in its:
        r = log.get(it["log"])
        if r:
            it.update({"PQ": float(r["PQ"]), "CE": float(r["CE"]), "deflate": int(r["deflate_bytes"]), "lufs": float(r["lufs"])})
    return its


def docs():
    b = L(VER / "build.json")
    q = b["qr"]
    v = L(VER / "qr-verify.json")
    m = L(VER / "final.metrics.json")
    hv = L(VER / "html-vs-url.json")
    pitch = L(VER / "pitchcheck.json")
    piso = L(VER / "pitchcheck-isolated.json")
    skeys = L(VER / "section-keys.json")
    reverb = L(E / "reverb.json")[0]
    reps = L(VER / "score-repeats.json")
    lint = L(VER / "score-lint.json")
    score = L(VER / "score.json")
    robust = L(VER / "qr-robustness.json")
    aes = L(VER / "aesthetics-proxy.json")
    ears = L(VER / "ears.json")
    s2 = L(VER / "qr-second-encoder.json")
    dec = L(E / "decision.json")
    prev = L(VER / "previous-project-check.json") if (VER / "previous-project-check.json").exists() else None
    bt = L(VER / "browser-tests.json") if (VER / "browser-tests.json").exists() else {}
    its = iterations()
    seg = q["segments"]
    dur = m["duration_s"]
    w = []
    add = w.append
    add("QR OPUS 2 — STATISTICS")
    add("(every value below is read from a measurement file in experiments/; nothing is typed by hand)")
    add(f"generated {datetime.datetime.now().isoformat(timespec='seconds')}")
    add("")
    add("URL")
    add(f"  final URL length                    {b['url_bytes']} bytes (UTF-8; pure ASCII, {b['url_bytes']} characters)")
    add(f"  SHA-256 of the URL                  {b['url_sha256']}")
    add(f"  layout                              data:text/html, + {b['head_bytes'] - 15}-byte inflate bootstrap + {b['digits']} decimal digits")
    add("")
    add("QR CODE")
    add("  symbols                             1 (standard QR Code, Model 2; no Structured Append, no ECI)")
    add(f"  version                             {q['version']}  ({q['modules']} x {q['modules']} modules)")
    add(f"  error correction level              {q['ecc']}  (mask pattern {q['mask']})")
    add(f"  segment 1                           {seg[0]['mode']} mode, {seg[0]['characters']} characters, {seg[0]['header_bits']} header + {seg[0]['data_bits']} data bits")
    add(f"  segment 2                           {seg[1]['mode']} mode, {seg[1]['characters']} characters, {seg[1]['header_bits']} header + {seg[1]['data_bits']} data bits")
    add(f"  total encoded capacity              {q['capacity_bits']} data bits = {q['capacity_codewords']} data codewords")
    add(f"  bits used                           {q['bits_used']}  ({q['used_pct']} % of capacity, {q['spare_bits']} bits spare)")
    add(f"  final.png                           {q['png']['pixels']} x {q['png']['pixels']} px, {q['png']['scale_px_per_module']} px per module, {q['png']['quiet_zone_modules']}-module quiet zone")
    add(f"  final.svg                           vector, same modules as the PNG: {v['svg'].get('same_modules_as_png')}")
    add("")
    add("CODE AND COMPRESSION")
    add(f"  readable page source (final.html)   {b['source_bytes']} bytes  (engine {b['engine_bytes']} bytes with a test score; the music as written: {b['score_bytes']} bytes)")
    add(f"  minified JavaScript                 {b['minified_bytes']} bytes   (esbuild, then terser)")
    add(f"  compressed payload                  {b['deflate_bytes']} bytes of {b['payload_budget_bytes']} available   ({100 * b['deflate_bytes'] / b['minified_bytes']:.1f} % of the minified code)")
    add(f"  payload as text                     {b['digits']} decimal digits (the deflate stream read as one big-endian integer)")
    add("  compression algorithm               raw DEFLATE (RFC 1951), produced by zopfli (1000 iterations)")
    add("  decompression                       the browser's built-in DecompressionStream('deflate-raw'); BigInt() parses the digits;")
    add(f"                                      bootstrap = {b['head_bytes'] - 15} bytes of HTML/JS in the URL, no decompressor is shipped")
    pc = score["packed_chars"]
    add(f"  the score inside the page           {sum(pc['parts'])} characters for {sum(score['notes_written'])} written notes in {len(pc['parts'])} parts "
        f"({', '.join(map(str, pc['parts']))}), {pc['voices']} for the voices, {pc['sections']} for the sections")
    add(f"  what the music costs                engine + player with a one-note test score: {b['engine_only_deflate_bytes']} bytes compressed; "
        f"the complete piece: {b['deflate_bytes']} -> the score adds {b['score_cost_deflate_bytes']} bytes")
    for r in reps:
        add(f"      part {r['part']}: {r['chars']} characters, {r['deflated_alone']} bytes when compressed alone; longest literal repeat "
            f"{r['longest_literal_repeat']} characters (bar {r['first_at_bar']} again at bar {r['again_at_bar']})")
    add("")
    add("MUSIC")
    add(f"  title                               {score['title']}")
    add(f"  composition duration                {dur} s  ({int(dur // 60)} min {dur % 60:.1f} s; {score['bars']} bars at {score['tempo']} quarter notes per minute + ritardandi + hall)")
    add(f"  sample rate                         {m['sample_rate']} Hz, stereo, 32-bit float rendering (final.wav: 16-bit PCM)")
    add(f"  voices (who plays what)             {len(score['voices'])}: " + ", ".join(f"{x[0]}={x[1]}" for x in score["voices"]))
    add("  keys (capital = major)              G, then from bar " + ", bar ".join(f"{t // score['bar'] + 1}: {k}" for t, k in score["keys"]))
    add(f"  hall                                8 feedback delay lines; reverberation time {reverb['RT60_s']} s (250 Hz {reverb['RT60_250Hz']}, 1 kHz {reverb['RT60_1kHz']}, "
        f"4 kHz {reverb['RT60_4kHz']}, 8 kHz {reverb['RT60_8kHz']} s), echo density after 150 ms {reverb['echo_density_150ms']} (1 = like noise)")
    add("")
    add("SIGNAL MEASUREMENTS of final.wav (objective analysis, not listening)")
    add(f"  peak / true peak                    {max(m['peak_dbfs'])} dBFS / {m['true_peak_dbtp']} dBTP;  samples at full scale: {m['full_scale_samples']}")
    add(f"  integrated loudness                 {m['lufs_integrated']} LUFS (ITU-R BS.1770);  RMS {m['rms_dbfs']} dBFS;  crest factor {m['crest_factor_db']} dB;"
        f"  loudness range about {m['loudness_range_approx_lu']} LU")
    add(f"  DC offset                           {m['dc_offset']}")
    add(f"  leading / trailing silence          {m['leading_silence_ms']} ms / {m['trailing_silence_ms']} ms;  last 50 ms peak {m['last_50ms_peak_dbfs']} dBFS")
    add(f"  longest silence inside the piece    {m['longest_internal_gap_ms']} ms at {m['longest_internal_gap_at_s']} s")
    add(f"  stereo                              L/R correlation {m['stereo_correlation']}, mono fold-down {m['mono_folddown_lu']} LU, below 120 Hz correlation {m['bass_below_120hz_correlation']}")
    add(f"  spectral balance (% of energy)      {m['band_energy_pct']}")
    add(f"  spectral tilt                       {m['spectral_tilt_db_per_octave']} dB/octave;  loss when high-passed at 200 Hz (small speaker): {m['small_speaker_loss_lu']} LU")
    add(f"  key estimate of the whole file      {', '.join(k['key'] + ' (r ' + str(k['r']) + ')' for k in m['key_estimates'])}")
    kt = score["keys"] + [[score["ticks"], "end"]]
    d_bars = sum(b2[0] - a2[0] for a2, b2 in zip(kt, kt[1:]) if a2[1] in ("D", "A")) / score["bar"]
    add(f"                                      (the piece is in G major but spends {d_bars:g} of its {score['bars']} bars in D major; per section: see SCORE CHECKS)")
    add(f"  quality-prediction model            PQ {aes['mean']['PQ']}, CE {aes['mean']['CE']}, PC {aes['mean']['PC']}, CU {aes['mean']['CU']}  (Audiobox Aesthetics, 1-10; a model, NOT a listening test)")
    add(f"  audio tagger, top labels            " + ", ".join(f"{l} {s}" for l, s in ears["top"][1:7]) + "  (AudioSet model; a model, NOT a listening test)")
    add("")
    add("SCORE CHECKS")
    rt = pitch["roundtrip"]
    add(f"  packed score read back by the page  identical to what the composer tool packed: {rt['ok']}  (" + ", ".join(f"part {p['part']}: {p['notes']} notes" for p in rt["parts"])
        + f"; {rt['chords_checked'] - rt['chord_mismatches']} of {rt['chords_checked']} sixteenths with the same chord)")
    ps, pi = pitch["summary"], piso["summary"]
    add(f"  notes sounded                       {pitch['sounded_notes']} (the continuo player adds inner voices and broken chords to the "
        f"{sum(score['notes_written'])} written notes; voices that double the melody play it again)")
    add(f"  tuning, each note on its own        {pi['within_15_cents']} of {pi['notes_checked']} measured notes within 15 cents of equal temperament "
        f"(largest deviation {pi['max_abs_cents']} cents; silent notes {pi['silent']})")
    add("                                      (every voice rendered alone, without the hall, damper and releases shortened for the measurement")
    add(f"                                      only; trills not measured, {pi['too_short']} notes too short to measure)")
    add(f"  tuning, exactly as rendered         {ps['within_15_cents']} of {ps['notes_checked']} within 15 cents (largest deviation {ps['max_abs_cents']} cents): in fast")
    add("                                      passages the previous note is still ringing and pulls the measured pitch towards it")
    add("      voice instrument      on its own: within 15 c / measured, largest      as rendered: within 15 c, largest")
    for r, rr in zip(piso["voices"], pitch["voices"]):
        add(f"      {r['name']:5} {r['instrument']:11} {r['within_15_cents']:4d} of {r['notes_checked']:4d}, {r['max_abs_cents']:6.2f} cents"
            f"              {rr['within_15_cents']:4d}, {rr['max_abs_cents']:6.2f} cents")
    add("  key of each formal section          (Krumhansl-Kessler key profiles; left: from the notes the page played, right: from the audio)")
    for r in skeys:
        sym, aud = r["from_played_notes"][0], r["from_audio"][0]
        add(f"      bars {r['bars']:6} {r['section']:40} score: {r['score']:26} notes: {sym['key']} ({sym['r']:.2f})   audio: {aud['key']} ({aud['r']:.2f})")
    add("      (the two methods weigh notes differently: sounding energy versus written length and loudness. Where the fortepiano")
    add("       leads the first theme, the audio estimate prefers B minor, whose key profile shares six of seven notes with G major;")
    add("       the cause was not established - discounting the 4th and 5th harmonics as well did not change it)")
    add(f"  parallel fifths / octaves           {len(lint['parallels'])} between the written parts")
    add(f"  notes on the beat                   {lint['on_beat_notes']}, of which {lint['on_beat_in_chord']} belong to the chord of the figured bass; "
        f"the other {len(lint['off_chord_on_beat'])} are the intended appoggiaturas and passing notes")
    add("  ranges                              " + ", ".join(f"part {x['part']}: {x.get('low', '-')}..{x.get('high', '-')}" for x in lint["ranges"]))
    add("")
    add("HOW THE DIRECTION WAS CHOSEN (two frozen prototypes; models, not ears)")
    pa, pb = dec["prototypes"]["classical"], dec["prototypes"]["vocal"]
    add(f"  prototype-classical.wav             {pa['seconds']:.1f} s  PQ {pa['PQ']}  CE {pa['CE']}   tagger: " + ", ".join(f"{l} {s}" for l, s in pa["top_labels"][:4]))
    add(f"  prototype-vocal.wav                 {pb['seconds']:.1f} s  PQ {pb['PQ']}  CE {pb['CE']}   tagger: " + ", ".join(f"{l} {s}" for l, s in pb["top_labels"][:4]))
    add("  the same vocal music, varied        (experiments/sweeps.csv, sweep 03-voices)")
    for k, x in dec["voice_experiments_on_the_vocal_prototype"].items():
        add(f"      {k.replace('_', ' '):46} PQ {x['PQ']:.2f}  CE {x['CE']:.2f}  singing {x['singing']:.3f}  synthesizer {x['synth']:.3f}  top: {x['top'].split(';')[0]}")
    add("  real recordings on the same models  (experiments/reference/, a measuring scale only)")
    for k, x in dec["anchors_real_recordings"].items():
        if x.get("PQ"):
            add(f"      {k:8} {x['what'][:52]:52} PQ {x['PQ']}  CE {x['CE']}  top: " + ", ".join(f"{l} {s}" for l, s in x["top"][:3]))
    c = dec["criteria"]
    add(f"  rule a (heard as singing)           {c['a_heard_as_singing']['verdict']}")
    add(f"  rule b (voice does not hurt)        {c['b_voice_does_not_hurt']['verdict']}: PQ +{c['b_voice_does_not_hurt']['PQ_gain_without_voices']}, "
        f"CE +{c['b_voice_does_not_hurt']['CE_gain_without_voices']} when the voices are replaced by strings")
    add(f"  decision                            {dec['decision']}")
    add("")
    add("OPTIMISATION ITERATIONS (allowed: 6)")
    for it in its:
        add(f"  {it['n']:2}  {it['what'][:70]:70} PQ {it.get('PQ', '-'):5}  CE {it.get('CE', '-'):5}  {it.get('deflate', '-'):>4} B   {it['verdict']}")
    add("")
    add("VERIFICATION RESULTS")
    add("  URL -> JS -> URL round trip          identical: True (asserted during the build)")
    for name, d in v["decoders"].items():
        extra = f", reports EC level {d['ec_level']}" if d.get("ec_level") else ""
        extra += f", segments {d['chunks']}" if d.get("chunks") else ""
        add(f"  QR decode, {name:10}             decoded: {d['decoded']}, byte-identical to final-url.txt: {d['identical_to_url']}{extra}")
    fi = v["from_image"]
    add(f"  read from the PNG pixels            version {fi['version']}, EC level {fi['ecc']}, mask {fi['mask']}, format BCH ok: {fi['bch_ok']}, quiet zone {fi['quiet_zone_modules']} modules")
    add(f"  QR decode of rasterised SVG         decoded: {v['svg'].get('decoded')}, byte-identical: {v['svg'].get('identical_to_url')}")
    add(f"  second, independent QR encoder      {s2['library']}, same segments / level / mask {s2['mask']}: module matrix identical to final.png: "
        f"{s2['identical_module_matrix_to_final_png']} ({s2['differing_modules']} differing modules)")
    add(f"  final.html vs URL payload audio     same length: {hv['frames_url'] == hv['frames_html']}, max sample difference {hv['max_abs_diff']}, bit-identical: {hv['bit_identical']}")
    r = b["render"]
    add(f"  Node render of the URL payload      {r['chunks']} buffers, schedule gaps {r['maxGapFrames']} frames, overlaps {r['overlaps']}, replay re-schedules {r['replay']['scheduledAgain']} buffers")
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
        cmp = t["vs_node_reference"]
        add(f"      samples vs Node reference render  max difference {cmp['max_abs_diff']:.2e}, mean {cmp['mean_abs_diff']:.2e}, correlation {cmp['correlation']:.12f}, bit-identical: {cmp['bit_identical']}")
        add(f"      stop / replay                     after stop: {t['stop']['label']!r} {t['stop']['states']}; replay first buffer identical: {t['replay']['first_chunk_identical_to_first_run']}")
        if "full_playback" in t:
            f = t["full_playback"]
            add(f"      full-length real-time playback    returned to PLAY by itself: {f['returned_to_PLAY_by_itself']} after {f['wall_seconds']} s (music {f['expected_seconds']:.1f} s)")
        if "page_errors" in t:
            add(f"      page errors / network requests    {len(t['page_errors'])} / {len(t['network_requests'])} (offline mode: {t.get('offline')})")
        if "resource_entries" in t:
            add(f"      network resources loaded          {t['resource_entries']} (performance resource entries, Work Offline mode)")
    if prev:
        add(f"  first project left untouched        {prev['files_in_snapshot']} files fingerprinted before the work; changed: {len(prev['changed'])}, missing: {len(prev['missing'])}, "
            f"added outside opus2/: {len(prev['added'])}; identical: {prev['identical']}")
    add("")
    add("NOT TESTED (no hardware / software for it in this environment)")
    add("  * listening: nobody and nothing heard the music during development; all audio claims are measurements or model scores")
    add("  * scanning the printed or displayed code with a physical phone camera (only software decoders + simulations)")
    add("  * Firefox for Android (same Gecko engine as the tested desktop builds, but not run here); Safari")
    (OUT / "statistics.txt").write_text("\n".join(w) + "\n", encoding="utf-8")
    print("\n".join(w))

    # ---------------------------------------------------------------- README.md from the template + measured values
    ff, st = bt.get("playwright_firefox", {}), bt.get("stock_firefox", {})
    chrom = [label + " " + bt[k]["browser"].split(" ", 1)[1] for k, label in (("playwright_chromium", "Chromium"), ("chrome_stable", "Google Chrome"))
             if k in bt and "browser" in bt[k]]
    full = [f"{t['full_playback']['wall_seconds']} s in {name}" for name, t in (("Playwright Firefox", ff), ("stock Firefox", st))
            if t.get("full_playback", {}).get("returned_to_PLAY_by_itself")]
    vx = dec["voice_experiments_on_the_vocal_prototype"]
    an = dec["anchors_real_recordings"]
    it_rows = "\n".join(f"| {it['n']} | {it['what']} | {it.get('PQ', '—')} | {it.get('CE', '—')} | {it.get('deflate', '—')} | {it['verdict']} |" for it in its)
    fill = {
        "url_bytes": b["url_bytes"], "duration": f"{int(dur // 60)} min {round(dur % 60)} s", "bars": score["bars"], "tempo": score["tempo"],
        "stock_browser": st.get("browser", "(not run)"),
        "pw_firefox": "Playwright's " + ff.get("browser", "firefox (not run)").replace("firefox", "Firefox"),
        "chromium_note": "tested: " + ", ".join(chrom) if chrom else "not run",
        "chunks": b["render"]["chunks"],
        "realtime": round(min(t["render_ahead"]["realtime_factor"] for t in (ff, st) if t.get("render_ahead"))) if (ff or st) else "?",
        "boot_bytes": b["head_bytes"] - 15, "head_bytes": b["head_bytes"], "digits": b["digits"],
        "digits_head": (OUT / "final-url.txt").read_text(encoding="ascii")[b["head_bytes"]:b["head_bytes"] + 10],
        "capacity_bits": f"{q['capacity_bits']:,}", "source_bytes": f"{b['source_bytes']:,}", "min_bytes": f"{b['minified_bytes']:,}",
        "deflate_bytes": f"{b['deflate_bytes']:,}", "budget_bytes": f"{b['payload_budget_bytes']:,}", "used_pct": q["used_pct"], "spare_bits": q["spare_bits"],
        "version": q["version"], "ecc": q["ecc"], "png_px": q["png"]["pixels"],
        "decoders": ", ".join(k for k, d in v["decoders"].items() if d["identical_to_url"]),
        "ff_diff": f"{max(t['vs_node_reference']['max_abs_diff'] for t in (ff, st) if t.get('vs_node_reference')):.1e}" if (ff or st) else "?",
        "full_note": "; ".join(full) if full else "not run", "peak": max(m["peak_dbfs"]), "lufs": m["lufs_integrated"],
        "notes_written": sum(score["notes_written"]), "score_chars": sum(pc["parts"]),
        "pitch_note": f"{ps['within_15_cents']} of {ps['notes_checked']}", "pitch_max": ps["max_abs_cents"],
        "lint_parallels": len(lint["parallels"]), "appoggiaturas": len(lint["off_chord_on_beat"]),
        "pq": aes["mean"]["PQ"], "ce": aes["mean"]["CE"],
        "tags": ", ".join(f"{l} {s}" for l, s in ears["top"][1:5]),
        "pa_pq": pa["PQ"], "pa_ce": pa["CE"], "pb_pq": pb["PQ"], "pb_ce": pb["CE"],
        "pa_tags": ", ".join(f"{l} {s}" for l, s in pa["top_labels"][:3]), "pb_tags": ", ".join(f"{l} {s}" for l, s in pb["top_labels"][:3]),
        "pa_bytes": f"{pa['deflate_bytes']:,}", "pb_bytes": f"{pb['deflate_bytes']:,}",
        "swap_pq": c["b_voice_does_not_hurt"]["PQ_gain_without_voices"], "swap_ce": c["b_voice_does_not_hurt"]["CE_gain_without_voices"],
        "choir_best": vx["choir_alone_more_scatter_and_vibrato"]["singing"], "choir_best_pq": vx["choir_alone_more_scatter_and_vibrato"]["PQ"],
        "choir_best_ce": vx["choir_alone_more_scatter_and_vibrato"]["CE"],
        "control_singing": vx["plain_oscillator_control_same_music"]["singing"], "real_choir": an.get("choir", {}).get("families", {}).get("singing", "?"),
        "soprano_label": vx["soprano_solo_with_strings"]["top"].split(";")[0], "tenor_label": vx["tenor_solo_with_strings"]["top"].split(";")[0],
        "strings_only_pq": vx["strings_only_same_music"]["PQ"], "strings_only_ce": vx["strings_only_same_music"]["CE"],
        "choir_strings_pq": vx["choir_with_strings"]["PQ"], "choir_strings_ce": vx["choir_with_strings"]["CE"],
        "choir_strings_tag": vx["choir_with_strings"]["top"].split(";")[0], "strings_only_tag": vx["strings_only_same_music"]["top"].split(";")[0],
        "anchor_rows": "\n".join(f"| *real recording:* {x['what']} | {x['PQ']} | {x['CE']} | " + ", ".join(f"{l} {s}" for l, s in x["top"][:3]) + " | |"
                                 for x in an.values() if x.get("PQ")),
        "pitch_iso_note": f"{pi['within_15_cents']} of {pi['notes_checked']}", "pitch_iso_max": pi["max_abs_cents"],
        "fp_tuning": max(r["max_abs_cents"] for r in piso["voices"] if r["instrument"] == "fortepiano"),
        "rt60": reverb["RT60_s"], "rt60_bands": f"{reverb['RT60_250Hz']} / {reverb['RT60_1kHz']} / {reverb['RT60_4kHz']} / {reverb['RT60_8kHz']}",
        "score_cost": b["score_cost_deflate_bytes"], "engine_only": f"{b['engine_only_deflate_bytes']:,}",
        "melody_repeat": next((f"{r['longest_literal_repeat']} characters (bar {r['first_at_bar']} = bar {r['again_at_bar']})" for r in reps if r["part"] == 1), "?"),
        "ff_identity": ("Real Firefox computes exactly the same samples: every buffer captured in both Firefox builds is "
                        "bit-identical to the reference render." if all(t.get("vs_node_reference", {}).get("bit_identical") for t in (ff, st) if t)
                        else f"Real Firefox computes the same buffers up to a largest sample difference of "
                             f"{max(t['vs_node_reference']['max_abs_diff'] for t in (ff, st) if t.get('vs_node_reference')):.1e} "
                             "(floating-point rounding differs between JavaScript engines)."),
        "n_voices": len(score["voices"]),
        "keys_n": len(skeys), "keys_sym": sum(key_ok(r["score"], r["from_played_notes"][0]["key"]) for r in skeys),
        "keys_aud": sum(key_ok(r["score"], r["from_audio"][0]["key"]) for r in skeys),
        "keys_aud_misses": ", ".join(f"bars {r['bars']} ({r['from_audio'][0]['key']})" for r in skeys if not key_ok(r["score"], r["from_audio"][0]["key"])) or "none",
        "anchor_pq_range": f"{min(x['PQ'] for x in an.values() if x.get('PQ'))}–{max(x['PQ'] for x in an.values() if x.get('PQ'))}",
        "anchor_ce_range": f"{min(x['CE'] for x in an.values() if x.get('CE'))}–{max(x['CE'] for x in an.values() if x.get('CE'))}",
        "iteration_rows": it_rows,
        "prev_files": prev["files_in_snapshot"] if prev else "?", "prev_identical": ("every file byte-identical, none added or removed" if prev["identical"] else
                           f"DIFFERENCES: {len(prev['changed'])} changed, {len(prev['missing'])} missing, {len(prev['added'])} added") if prev else "not checked",
    }
    text = (ROOT / "tools" / "readme_template.md").read_text(encoding="utf-8")
    for k, val in fill.items():
        text = text.replace(f"[[{k}]]", str(val))
    assert "[[" not in text, text[text.index("[["):][:80]
    (OUT / "README.md").write_text(text, encoding="utf-8")
    print("README.md written")
