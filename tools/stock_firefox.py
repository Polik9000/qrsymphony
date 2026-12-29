"""Helpers to drive a *stock* Mozilla Firefox release (not Playwright's patched build).

Selenium Manager downloads Firefox stable + geckodriver into ~/.cache/selenium on first use;
nothing is installed system-wide.  Audio is muted through a pref so tests never play out loud.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service


def launch(headless: bool = True, system_access: bool = False, extra_prefs: dict | None = None):
    opts = Options()
    if headless:
        opts.add_argument("-headless")
    opts.set_preference("media.volume_scale", "0.0")
    for k, v in (extra_prefs or {}).items():
        opts.set_preference(k, v)
    # The browser-UI ("chrome") context — needed to use the real address bar — must be enabled on geckodriver itself.
    service = Service(log_output=str(Path(__file__).resolve().parent.parent / "experiments" / "geckodriver.log"),
                      service_args=["--allow-system-access"] if system_access else [])
    drv = webdriver.Firefox(options=opts, service=service)
    drv.set_script_timeout(60)
    return drv


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    import qrsym
    import skeleton_check as sk
    drv = launch()
    try:
        caps = drv.capabilities
        p = qrsym.pack(sk.BEEP_JS, "loop")
        drv.get(p.url)
        import time
        time.sleep(1.0)
        info = {"browserName": caps.get("browserName"), "browserVersion": caps.get("browserVersion"),
                "geckodriver": caps.get("moz:geckodriverVersion"), "buildID": caps.get("moz:buildID"),
                "binary": drv.capabilities.get("moz:processID"),
                "button": drv.execute_script("return document.body.innerText"),
                "probe": drv.execute_script("""const r={ua:navigator.userAgent,secure:isSecureContext,fromHex:typeof Uint8Array.fromHex,formats:{}};
                    for(const f of ['deflate-raw','brotli','zstd']){try{new DecompressionStream(f);r.formats[f]=true}catch(e){r.formats[f]=false}} return r""")}
        print(json.dumps(info, indent=2))
    finally:
        drv.quit()
