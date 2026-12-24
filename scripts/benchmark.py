"""Run real requests without executing generated code."""

import ast
import json
import re
import sys
import threading
import time
import uuid

import httpx
import psutil


def measure(model, prompt, file=None):
    peak = [0, 0]
    stop = threading.Event()

    def sample():
        while not stop.is_set():
            m = psutil.virtual_memory()
            peak[0] = max(peak[0], m.total - m.available)
            peak[1] = max(peak[1], psutil.swap_memory().used)
            stop.wait(0.1)

    thread = threading.Thread(target=sample, daemon=True)
    thread.start()
    chat = str(uuid.uuid4())
    start = time.monotonic()
    first = None
    answer = ""
    stats = {}
    try:
        with httpx.stream(
            "POST",
            "http://127.0.0.1:8765/api/chat",
            headers={"x-aryan": "1"},
            json=dict(
                model=model,
                prompt=prompt,
                file=file,
                chat=chat,
                context=2048 if model == "gpt" else 4096,
            ),
            timeout=620,
            trust_env=False,
        ) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                part = json.loads(line)
                answer += part.pop("text", "")
                if not first and (answer or part.get("image")):
                    first = round(time.monotonic() - start, 2)
                stats.update(part)
        if model in ("small", "gpt", "auto") and answer:
            try:
                source = re.search(r"```(?:python|py)?\s*([\s\S]+?)```", answer)
                ast.parse(source[1] if source else answer)
                stats["parses"] = True
            except SyntaxError:
                stats["parses"] = False
    finally:
        stop.set()
        thread.join()
    print(
        json.dumps(
            dict(
                request=model,
                first=first,
                peak_system_gib=round(peak[0] / 2**30, 2),
                peak_swap_gib=round(peak[1] / 2**30, 2),
                **stats,
            )
        ),
        flush=True,
    )
    return stats


if __name__ == "__main__":
    for m in sys.argv[1:] or ["small", "general", "gpt", "mini", "flux"]:
        if m == "general":
            measure(
                m, "What is the least common multiple of 12 and 18? Explain briefly."
            )
        elif m in ("flux", "zimage"):
            img = measure(
                m,
                "A studio photograph of a blue ceramic teapot on a walnut table, warm sunlight",
            ).get("image")
            if img and m == "flux":
                measure(m, "Change the teapot to red and keep the wooden table", img)
        else:
            measure(
                m,
                "Write only a short fenced Python function to compute gcd using Euclid's algorithm.",
            )
