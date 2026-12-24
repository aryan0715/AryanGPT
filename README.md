# AryanGPT

Local coding, reasoning, conversation and image editing for Apple Silicon. A React interface streams from one FastAPI process. Ollama and MLX run inference on the Mac. No account, API key, payment or cloud inference service is required.

![AryanGPT in light mode](docs/workspace.png)

## Sample results

AryanGPT generated these examples locally on a MacBook Air with an Apple M5 and 16 GiB of unified memory. [See the full benchmark results](#measured-results).

### Image generation and editing

> Generate an image of a blue ceramic teapot on a walnut table, warm sunlight, studio photograph

| Z-Image Turbo 6B · 768×768 | FLUX.2 Klein 4B · 512×512 | FLUX.2 Klein edit · 512×512 |
| --- | --- | --- |
| ![Blue ceramic teapot in warm sunlight on a walnut table](docs/zimage.png) | ![Blue teapot with a long spout on a sunlit wooden table](docs/generated.png) | ![The FLUX teapot recolored red with the same framing and shadows](docs/edited.png) |
| 31.54 seconds | 6.85 seconds | 10.66 seconds |

The two generators used similar prompts at different resolutions. For the edit, AryanGPT sent the middle image back to FLUX with the instruction “Change the teapot to red and keep the wooden table”.

### Python code generation

GPT-OSS 20B returned this function in 44.17 seconds when asked to compute the greatest common divisor using Euclid’s algorithm.

```python
def gcd(a, b):
    """Return the greatest common divisor of a and b using Euclid's algorithm."""
    while b:
        a, b = b, a % b
    return abs(a)
```

## Run on this Mac

Open the **AryanGPT** folder in VS Code. Press **F5** and select **AryanGPT • Launch locally**. VS Code builds the frontend and starts the Python debugger. Open [127.0.0.1:8765](http://127.0.0.1:8765). Stop the debugger before starting another copy.

From a terminal, use the following commands instead.

```bash
cd "$HOME/Documents/ChatGPT/AryanGPT"
./scripts/start.sh
```

Use Ctrl+C to stop. The server binds to IPv4 loopback. It starts its own Ollama instance on port 11439 if needed and stops only the instance it owns. Keep this port dedicated to AryanGPT.

## Install on another Apple Silicon Mac

Use a native arm64 shell and install Apple's Command Line Tools with `xcode-select --install` if needed. The bootstrap uses the Apple-provided Python and pip, curl, tar and shasum. Allow at least 30 GB of free space for dependencies, model files and temporary caches. Run from the repository root.

```bash
./scripts/setup.sh
./scripts/models.sh
./scripts/start.sh
```

The setup script installs a local uv executable, Python 3.11 virtual environment, Node.js 24 and Ollama CLI. It resolves no new application dependency versions during normal installation. Python dependencies are pinned in `requirements.txt` and npm uses `web/package-lock.json`. The model installer uses the normal Ollama and Hugging Face caches. Repeat a download to resume interrupted weights. For a smaller installation run `./scripts/models.sh small general zimage flux`. Add GPT-OSS later with `./scripts/models.sh gpt`.

Your original MiniGPT architecture is in `backend/mini.py`. To enable it on a new installation, copy your trusted checkpoint into `data/mini_gpt.pt`. This Mac already has a copy. Weights and conversation data are excluded from Git.

```bash
mkdir -p data
cp "$HOME/Downloads/Mini GPT/mini_gpt.pt" data/mini_gpt.pt
```

## Use the assistant

- **Auto** uses Z-Image Turbo for new images and FLUX for attached image edits. Start with `/image` to force image intent in Auto. Select a specific model in the header to override routing.
- **Code** prompts can request complete Python, Java, C++, JavaScript and other source files. Copy or download individual fenced code blocks. Review generated code before running it. The app never executes model output.
- **Attachments** accept one UTF-8 code or text file up to 64 KB, or a PNG, JPEG or WebP up to 8 MiB and 20 megapixels. Text must also fit the context budget. Images are normalized to RGB and scaled to at most 1024 pixels on their longest edge. Image attachments are for editing. The text models have no vision input.
- **Edit image** reuses a generated PNG as input. **Regenerate** replaces the last completed answer only after a successful new response. A fresh random seed gives a new image. **Stop** cancels inference and restores the draft.
- **Settings** offers 2048, 4096 or 8192 context tokens and 384, 512, 768 or 1024 square pixels. GPT-OSS accepts low, medium or high reasoning effort. Qwen3 uses thinking for medium and high. These settings do not change MiniGPT or Qwen Coder reasoning.
- **History** is per conversation. Newest complete text exchanges and their text attachments are included up to a conservative byte estimate. Oldest turns drop out as the window fills. The configured context is enforced by Ollama. A new chat starts with no prior turns. MiniGPT samples 300 characters from a 128-character context and is experimental prose completion.

## Architecture

```mermaid
flowchart TD
  UI[React + Tailwind] -->|same-origin HTTP| API[FastAPI on 127.0.0.1]
  API --> DB[(SQLite + local files)]
  API --> Gate[One inference job and memory checks]
  Gate --> Router{Model and intent}
  Router -->|Text| O[Ollama / Metal]
  Router -->|Generate or edit| F[MFLUX / MLX subprocess]
  Router -->|Experimental| M[MiniGPT / PyTorch CPU subprocess]
  O -->|NDJSON| API
  F -->|PNG| API
  M -->|Characters| API
  API -->|Stream| UI
```

| Component | Purpose |
| --- | --- |
| [GPT-OSS 20B](https://ollama.com/library/gpt-oss:20b) | Primary text model, native MXFP4 |
| [Qwen2.5 Coder 1.5B](https://ollama.com/library/qwen2.5-coder:1.5b) | Lightweight programming fallback |
| [Qwen3 1.7B](https://ollama.com/library/qwen3:1.7b) | Lightweight conversation and math fallback |
| [Z-Image Turbo 6B](https://huggingface.co/Tongyi-MAI/Z-Image-Turbo) | Default image generator, 4-bit, nine steps. Install separately with `./scripts/models.sh zimage`. |
| [FLUX.2 Klein 4B](https://huggingface.co/mflux-community/flux2-klein-4b-mflux-q4) | Four-step, 4-bit generation and editing via [MFLUX](https://github.com/filipstrand/mflux) |
| MiniGPT | User-trained character transformer loaded with PyTorch weights-only deserialization |

### Memory management

One server process handles one generation at a time. Another request gets HTTP 409. Ollama runs with one model slot, one parallel request, Flash Attention requested, Q8 KV cache requested and zero keep-alive. The router checks the dedicated Ollama instance for loaded models before starting another job. Each image model runs in low-RAM mode with a 0.5 GB MLX cache limit. Worker exit releases model allocations. Worker lifetime is bounded to ten minutes.

GPT-OSS uses memory-mapped weights with eight layers on Metal, a batch size of 64 and CPU weight repacking disabled. The default Ollama loader reached critical memory pressure in testing. Mapping weights alone still caused more than 2 GiB of additional swap. Disabling repacking removed a 6.9 GB CPU allocation and let the 20B model complete a Python request. This trades speed for lower resident memory. The UI and API expose reasoning effort, and stream only visible answer tokens.

| Context | Minimum available for manual GPT-OSS | Minimum for Auto to prefer GPT-OSS |
| --- | ---: | ---: |
| 2048 | 7 GiB | 8 GiB |
| 4096 | 7.5 GiB | 8.5 GiB |
| 8192 | 9 GiB | 10 GiB |

These thresholds are conservative routing heuristics. Under a macOS memory warning the router limits new requests to small models. For the largest model start at 2048 tokens with low effort. If the Mac is busy, Auto chooses the coding or general fallback. The name above each response shows what ran.

The monitor estimates system use as total minus available RAM. The watchdog stops a job at critical macOS memory pressure, less than 0.45 GiB available, or over 2 GiB of additional swap where counters are available. This reduces risk. No userspace monitor can guarantee protection from an abrupt OS termination. Close memory-heavy programs, shorten context or use a lightweight model if a job is refused.

### Privacy and scope

This is a local single-user app. Keep it on loopback. There is no user authentication or transport encryption. The app checks Host and write origins, restricts content sources and validates file identifiers. Other software running locally may access the API. Chats, uploaded files and results are stored unencrypted in `data/`. Use FileVault for disk protection. Deleting a conversation removes its unreferenced attachments and outputs. Cancelled uploads can leave unreferenced files. Logs and model caches are separate from the database. No prompt is sent to a paid API. After setup the launcher disables Ollama cloud features and sets Hugging Face offline mode. External Markdown images are suppressed. Links open only when clicked.

## Measured results

Apple M5 MacBook Air, 16 GiB unified memory, macOS 27.3.1, Python 3.11.18, Ollama 0.40.25 and MFLUX 0.25.0. These are individual runs with other apps open. Downloads are excluded. First output includes connection and model loading. The sampled peak covers the **whole Mac**, measured every 100 ms. Ollama throughput uses its final evaluation counter. Live values approximate streamed chunks per second.

| Workload | First output | Total | Throughput | Peak system use |
| --- | ---: | ---: | ---: | ---: |
| GPT-OSS 20B, Python GCD, 2048 context | 31.19 s | 44.17 s | 3.77 tok/s | 12.76 GiB |
| Qwen Coder, Python GCD | 1.34 s | 4.28 s | 94.56 tok/s | 11.74 GiB |
| Qwen3, LCM of 12 and 18 | 1.21 s | 3.63 s | 78.85 tok/s | 12.00 GiB |
| MiniGPT, 300 characters | 0.44 s | 0.92 s | 368.64 char/s | 11.74 GiB |
| [Z-Image Turbo, 768×768 generation](docs/zimage.png) | 31.54 s | 31.54 s | 1 image | Unmeasured |
| Klein, 512×512 generation | 6.87 s | 6.85 s | 1 image | 12.60 GiB |
| Klein, 512×512 edit | 10.66 s | 10.66 s | 1 image | 12.60 GiB |

The GPT-OSS test used low effort. System swap peaked at 3.06 GiB including pre-existing swap. The Qwen runs used a 4096-token context. MiniGPT throughput counts characters.

The Python benchmark parses the first fenced function with the AST module without executing generated code. Qwen Coder produced valid syntax but gave an incorrect explanation about divisibility by zero. A passing parse does not establish correctness. The first image time includes HTTP overhead while total is measured inside the backend.

## Development and tests

On this Mac, 15 Python tests and four Chrome tests passed. The Chrome suite covers real file-based chat, history, regeneration, cancellation, concurrency, switching models, image editing and math rendering. It also checks the dark theme and mobile layout. The dependency audit reported zero npm vulnerabilities on the tested lockfile. The Python test client currently emits a Starlette deprecation warning about httpx.


```bash
./scripts/check.sh
./scripts/check.sh --browser
.venv/bin/python scripts/benchmark.py
```

The first command lints, checks formatting, runs pytest and builds the UI. The browser option requires Chrome, Qwen Coder, Qwen3, Z-Image and FLUX weights and a running AryanGPT Ollama instance. Run it in a second terminal while the app is idle. Browser tests use their own data directory and port 8766. Backend tests use temporary storage. The MiniGPT integration test skips when the private checkpoint is unavailable. Benchmarks call the running server on port 8765 and create real conversations. Choose workloads with arguments such as `small general zimage flux`.

For live frontend editing, leave the API running and execute the following in a second terminal.

```bash
export PATH="$PWD/.tools/node/bin:$PATH"
cd web
npm run dev
```

| Path | Responsibility |
| --- | --- |
| `backend/__main__.py` | Runtime configuration, downloads and server lifecycle |
| `backend/app.py` | HTTP validation, streaming, cancellation, SQLite and attachments |
| `backend/engine.py` | Routing, prompt history, Ollama and MFLUX adapters |
| `backend/pressure.py` | macOS VM pressure signal |
| `backend/mini.py`, `backend/sampler.py` | MiniGPT architecture and isolated sampling |
| `web/src/App.jsx` | Conversation state, composer, settings and sidebar |
| `web/src/Turn.jsx`, `Controls.jsx`, `api.js` | Markdown, code actions, shared controls and HTTP |
| `tests/test_app.py`, `web/app.spec.js` | Backend and real browser coverage |
| `.vscode/` | Python interpreter, F5 launch, build and test tasks |

For startup failures inspect the terminal and `.tools/ollama.log`. If a model is missing, run the corresponding download command while online. After changing frontend code, rebuild with **Cmd+Shift+B**. Run a single API worker to preserve the inference lock.
