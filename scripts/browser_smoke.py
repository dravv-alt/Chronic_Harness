"""Exercise the Compose UI in isolated headless Chrome. Requires websocket-client."""

import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen
from uuid import uuid4

import websocket


def until(fn, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = fn()
        if value:
            return value
        time.sleep(0.1)
    raise RuntimeError("Browser check timed out")


def compose(*args):
    return subprocess.check_output(
        [
            "docker",
            "compose",
            "-f",
            "careledger/compose.yaml",
            "exec",
            "-T",
            "api",
            "python",
            "-m",
            "harness",
            *args,
        ],
        text=True,
    ).strip()


def main():
    patient = "browser-" + uuid4().hex[:8]
    compose("init", "--patient", patient)
    secret = compose("key", "--patient", patient)
    chrome = (
        os.getenv("CHROME_BIN")
        or shutil.which("google-chrome")
        or "C:/Program Files/Google/Chrome/Application/chrome.exe"
    )
    passed = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        process = subprocess.Popen(
            [
                chrome,
                "--headless=new",
                "--disable-gpu",
                "--disable-extensions",
                "--no-first-run",
                "--no-default-browser-check",
                "--remote-debugging-port=0",
                "--user-data-dir=" + tmp,
                "http://127.0.0.1:5173",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            portfile = Path(tmp) / "DevToolsActivePort"
            until(lambda: portfile.exists() and portfile.read_text().strip())
            port = portfile.read_text().splitlines()[0]

            def target():
                with urlopen(f"http://127.0.0.1:{port}/json/list") as resp:
                    return next(
                        (
                            x
                            for x in json.load(resp)
                            if x["url"].startswith("http://127.0.0.1:5173")
                        ),
                        None,
                    )

            ws = websocket.create_connection(
                until(target)["webSocketDebuggerUrl"], suppress_origin=True, timeout=10
            )
            serial = 0

            def js(expr):
                nonlocal serial
                serial += 1
                ws.send(
                    json.dumps(
                        {
                            "id": serial,
                            "method": "Runtime.evaluate",
                            "params": {"expression": expr, "returnByValue": True},
                        }
                    )
                )
                while True:
                    msg = json.loads(ws.recv())
                    if msg.get("id") == serial:
                        if "exceptionDetails" in msg["result"]:
                            raise RuntimeError(
                                msg["result"]["exceptionDetails"]["text"]
                            )
                        return msg["result"]["result"].get("value")

            def click(label):
                return until(
                    lambda: js(
                        "Array.from(document.querySelectorAll('button')).some(b=>{if(b.textContent.trim()!=="
                        + json.dumps(label)
                        + "||b.disabled)return false;b.click();return true})"
                    )
                )

            def contains(label):
                return until(
                    lambda: js(
                        "document.body.innerText.includes(" + json.dumps(label) + ")"
                    )
                )

            def input(selector, value):
                js(
                    "(()=>{let e=document.querySelector("
                    + json.dumps(selector)
                    + ");Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,"
                    + json.dumps(value)
                    + ");e.dispatchEvent(new Event('input',{bubbles:true}))})()"
                )

            contains("Access key")
            input(".login input", patient)
            input("input[type=password]", secret)
            click("Open workspace")
            contains("Documented instructions")
            contains("Superseded")
            passed.append(
                "Reviewer authenticated and current and superseded instructions rendered"
            )
            click("Query memory")
            contains("Decision ")
            contains("Pause while specialist review is pending.")
            passed.append("Historical context rendered with a decision receipt")
            click("Comparison")
            click("Compare")
            contains("BM25 retrieval")
            panels = js(
                "Array.from(document.querySelectorAll('.pair>div')).map(e=>e.innerText)"
            )
            assert "six-week interval" in panels[0] and "Pause while" not in panels[0]
            assert "six-week interval" in panels[1] and "Pause while" in panels[1]
            passed.append(
                "Matched comparison visibly detaches the condition only in the BM25 baseline"
            )
            click("Work queue")
            click("Confirm documented version")
            contains("resolved")
            click("Advance clock")
            contains("Day 96")

            def worker_done():
                click("Refresh")
                return js(
                    "document.body.innerText.includes('cancelled') && document.body.innerText.includes('waiting')"
                )

            until(worker_done)
            passed.append(
                "Live worker cancelled stale work and held the revised follow-up"
            )
            click("Reviewer")
            contains("reviewer inspection")
            js(
                "let el=document.querySelector('select');el.value='triage';el.dispatchEvent(new Event('change',{bubbles:true}))"
            )
            until(
                lambda: js(
                    "document.querySelector('.identity strong')?.textContent==='triage'"
                )
            )
            assert js(
                "document.querySelector('.identity').textContent.includes('intake')"
            )
            assert not js("document.body.innerText.includes('cobalt marigold')")
            passed.append("Server-issued triage preview withheld restricted evidence")
            ws.close()
        finally:
            process.terminate()
            process.wait(timeout=10)
    out_dir = Path("careledger/evidence")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "browser.json").write_text(
        json.dumps({"browser": "headless Chrome", "checks": passed}, indent=2),
        encoding="utf8",
    )
    print(f"{len(passed)} browser checks passed")


if __name__ == "__main__":
    main()
