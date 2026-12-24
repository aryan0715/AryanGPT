"""Local process supervisor, shared by VS Code and the shell launchers."""

import argparse
import os
import signal
import subprocess
import time
from contextlib import contextmanager

import httpx
import uvicorn

from backend.engine import GENERAL, GPT, HOST, ROOT, SMALL

CLI = ROOT / ".tools/ollama/ollama"
MODELS = {"small": SMALL, "general": GENERAL, "gpt": GPT}


@contextmanager
def runtime():
    os.environ.update(
        OLLAMA_HOST=HOST.removeprefix("http://"),
        OLLAMA_NO_CLOUD="1",
        OLLAMA_NUM_PARALLEL="1",
        OLLAMA_MAX_LOADED_MODELS="1",
        OLLAMA_KV_CACHE_TYPE="q8_0",
        OLLAMA_FLASH_ATTENTION="1",
        OLLAMA_KEEP_ALIVE="0",
        LLAMA_ARG_REPACK="0",
        HF_HUB_DISABLE_TELEMETRY="1",
        DO_NOT_TRACK="1",
    )

    def ready():
        try:
            return httpx.get(
                HOST + "/api/version", trust_env=False, timeout=2
            ).is_success
        except httpx.HTTPError:
            return False

    if ready():
        yield
        return
    with (ROOT / ".tools/ollama.log").open("w") as log:
        server = subprocess.Popen([CLI, "serve"], stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(60):
                if server.poll() is not None:
                    break
                if ready():
                    yield
                    return
                time.sleep(1)
            raise SystemExit("Ollama failed to start. Inspect .tools/ollama.log.")
        finally:
            if server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()


def main():
    # Let the runtime context clean up Ollama when Uvicorn re-raises SIGTERM.
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", nargs="*", choices=[*MODELS, "flux", "zimage"])
    args = parser.parse_args()
    if not CLI.exists():
        raise SystemExit("Run ./scripts/setup.sh first.")
    with runtime():
        if args.download is not None:
            for name in args.download or ["small", "general", "zimage", "flux", "gpt"]:
                if name in ("flux", "zimage"):
                    from huggingface_hub import snapshot_download

                    snapshot_download(
                        "mflux-community/z-image-turbo-mflux-q4"
                        if name == "zimage"
                        else "mflux-community/flux2-klein-4b-mflux-q4"
                    )
                else:
                    subprocess.run([CLI, "pull", MODELS[name]], check=True)
            return
        os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
        if not (ROOT / "web/dist/index.html").exists():
            raise SystemExit("Run ./scripts/setup.sh first.")
        uvicorn.run(
            "backend.app:app",
            host="127.0.0.1",
            port=8765,
            access_log=False,
            proxy_headers=False,
        )


if __name__ == "__main__":
    main()
