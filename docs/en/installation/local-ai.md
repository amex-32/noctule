# Local AI (Ollama)

Status: **Optional**. The AI assistant is off by default; Noctule works normally without it. The "Local AI" page and the catalog are **available** on Windows (verified, with a fake Ollama server in the tests and by hand for the interface). On Linux and macOS: tested by CI only, Ollama installation by Noctule not verified.

Noctule's assistant can use a model that runs on your computer, with [Ollama](https://ollama.com). Nothing then leaves your PC.

![Noctule Local AI page](../../images/local-ai.png)

*Screenshot with sample data (example hardware and folder). It may show the French interface; the UI language is chosen in **Settings**.*

## What is a local AI

An AI model is a large file (2 to 17 GB in Noctule's catalog). A "local" AI runs this file on your own machine: your questions and the investigation data are sent to no service. An "external" AI (Anthropic, Google Gemini or OpenAI-compatible API) sends this data to the provider, which processes it on its servers.

| | Local AI (Ollama) | External API |
|---|---|---|
| Where the model runs | on your PC | at the provider |
| Data sent | none outside the PC | investigation text (shown and confirmed before each send) |
| API key | no | yes |
| Cost | free to use (electricity, disk space) | depends on the provider |
| Quality / speed | depends on your hardware, smaller models | more powerful, fast models |
| Internet | only to install and download the model | needed for every answer |

## Why Ollama

Ollama is a free program that downloads and runs open models, with a simple local interface (`http://localhost:11434`) that Noctule knows how to drive: detection, download with progress and resume, test, memory release. Noctule itself contains no model.

## Why no API key

The Ollama service runs on your PC and does not identify you to a third party: there is no account or key to provide. An API key is only requested for external providers (Settings, "Assistant: API key" field).

## Offline or with Internet

The **first download** (Ollama, then the model) needs Internet. After that, the model runs locally.

| Feature | Offline (once the model is downloaded) | Needs Internet |
|---|---|---|
| AI assistant with a local model, suggestions, chat | yes | |
| Investigations, timeline, graph, reports, dashboard | yes | |
| Automatic correlations | yes | |
| Phone number (enrichment) | yes, offline analysis | |
| OSINT tools (Sherlock, Holehe, etc.) | | yes: they query sites |
| Enrichment (DNS, RDAP, crt.sh, Wayback, Nominatim, HIBP, Shodan...) | | yes |
| Installing Ollama, downloading a model | | yes |
| Assistant with an external API | | yes |


## What hardware

Noctule reads the RAM, processor, GPU and disk space, and only recommends a model that fits in the estimated memory. This is an estimate: a larger model may work, slowly.

| Level | Recommended RAM | Use |
|---|---|---|
| LITE | 4 to 8 GB | modest PC, short answers |
| STANDARD | 8 to 16 GB | balanced, `qwen3:8b` recommended |
| ADVANCED | 16 GB and more, GPU with a lot of VRAM | deeper analyses |

A GPU speeds up answers noticeably. With no GPU detected, a STANDARD model runs on the processor, more slowly. On a Mac, memory is shared with the GPU.

## How much disk space

Plan for the download size from the catalog below, plus about 20% margin (Noctule blocks the download if free space is insufficient). Example: `qwen3:8b` = 5.2 GB, so about 6.3 GB free. Several models add up. The folder can be moved to another disk (see "Models folder").

## Choose a model

1. Open the "Local AI" page and look at the model marked ★ (recommended for your hardware).
2. If in doubt, take `qwen3:8b` if your machine has 8 GB of free RAM or more, otherwise a LITE model.
3. Read the license ("License" button) before any commercial use.
4. If answers are too slow or memory runs short, go down one level.

## Switch model

"Local AI" page: select another model, **Download** if it is missing, then **Use**. Or the Settings page, "Assistant: model" field. The previous model stays on the disk.

## Delete a model

"Local AI" page: select the installed model, **Delete**, confirm. Disk space is freed. On the command line, the official command is `ollama rm <model>`.

## Turn off the AI

- "AI Assistant" page: choose "No AI", or Settings: empty "Assistant: provider" field.
- **Free memory** ("Local AI" page) unloads the model immediately without turning off the assistant.
- Uninstalling Ollama is up to the system (Windows settings, `~/Applications` on macOS, service on Linux). Noctule does not uninstall it.

## Solving common problems

| Problem | What to try |
|---|---|
| "Ollama not detected" | **Install Ollama** button, or install from <https://ollama.com/download>, then **Refresh** |
| Service stopped | **Start service**, then **Refresh** |
| Interrupted download | start again: it resumes where it stopped; check the connection and disk space |
| Model too heavy / not enough memory | choose a LITE model; turn on saving mode |
| Slow answers | smaller model; close other applications; check the GPU |
| GPU not detected | update the driver; Noctule shows "none detected" and carries on with the processor |

More details: [FAQ](../FAQ.md#ollama-is-not-detected).

## First launch

"AI Assistant" page: three choices.
- **Local AI (recommended)**: opens the "Local AI" page.
- **External AI** (Anthropic, Gemini, OpenAI): opens the settings. Investigation data is sent to this service; Noctule shows the text and asks for confirmation before each send.
- **No AI**: Noctule works normally without an assistant.

## "Local AI" page, step by step

1. **Hardware**: Noctule reads the RAM, processor, graphics card (VRAM) and disk space, then recommends a model. This is an estimate.
2. **Install Ollama** (button visible only if Ollama is missing; an existing installation is never replaced):
   - Windows: Noctule downloads `OllamaSetup.exe` from ollama.com, checks its digital signature, then runs it. No administrator rights needed: Ollama installs in your user folder.
   - macOS (14 or later): Noctule downloads the official application, checks the Apple signature and installs it in `~/Applications`. Not tested so far; otherwise, install from https://ollama.com/download.
   - Linux: the official script (`curl -fsSL https://ollama.com/install.sh | sh`) installs a system service and asks for the administrator password. Noctule opens it in a terminal after confirmation.
3. **Start service** if Ollama does not answer.
4. **Choose a model** from the catalog (the recommended model is marked ★). Each row shows the publisher, the download size, the estimated RAM, the license and the use.
5. **Download**: Noctule always asks for confirmation (size, license, disk space). Progress, speed and time remaining are shown. "Cancel" stops; starting again resumes where the download stopped.
6. **Test**: a short answer from the model and its duration.
7. **Use**: the model becomes the assistant's model.

Models already present in Ollama appear under "Imported from Ollama".

## Catalog

| Level | Model | Size | Estimated RAM | License |
|---|---|---|---|---|
| LITE | llama3.2:3b (Meta) | 2.0 GB | 4 GB | Llama 3.2 Community License |
| LITE | qwen3:4b (Alibaba) | 2.5 GB | 5 GB | Apache 2.0 (to be confirmed) |
| LITE | gemma3:4b (Google) | 3.4 GB | 6 GB | Gemma Terms of Use |
| STANDARD | qwen3:8b (Alibaba), recommended | 5.2 GB | 8 GB | Apache 2.0 |
| STANDARD | deepseek-r1:8b (DeepSeek) | 5.2 GB | 8 GB | MIT |
| STANDARD | mistral-nemo (Mistral AI / NVIDIA) | 7.1 GB | 10 GB | Apache 2.0 (to be confirmed) |
| STANDARD | huihui_ai/foundation-sec-abliterated:8b (cybersecurity), **uncensored** | 4.9 GB | 8 GB | Apache 2.0 |
| ADVANCED | gemma3:12b (Google) | 8.2 GB | 11 GB | Gemma Terms of Use |
| ADVANCED | qwen3:14b (Alibaba) | 9.3 GB | 13 GB | Apache 2.0 (to be confirmed) |
| ADVANCED | mistral-small3.2:24b (Mistral AI) | 15 GB | 20 GB | Apache 2.0 |
| ADVANCED | gemma3:27b (Google) | 17 GB | 22 GB | Gemma Terms of Use |
| ADVANCED | qwen3:30b-a3b (Alibaba, MoE, experimental) | 19 GB | 23 GB | Apache 2.0 |

Sizes taken from ollama.com on 30 Nov 2026 (additions: 1 Dec 2026). **Uncensored**: refusal filters removed; these models are never recommended automatically and a warning is shown before download. They may produce dangerous or false content: you remain responsible for how you use them. The Llama and Gemma licenses have conditions: read them (link in the page) before any commercial use.

## Memory and resources

- No model is loaded when Noctule starts.
- `keep_alive` (Settings or Local AI page): how long the model stays in memory after an answer (`5m` by default).
- **Saving mode**: `keep_alive = 0`, the model is released after each answer.
- "Free memory" unloads the model immediately.

## Settings (`launcher/config.ini`)

```ini
[ai]
provider = local
model = qwen3:8b
endpoint =          ; vide = http://localhost:11434
keep_alive = 5m
models_dir =        ; vide = dossier par défaut d'Ollama
```

(The comments are in French in the file: an empty `endpoint` means `http://localhost:11434`, an empty `models_dir` means Ollama's default folder.)

## Local AI folder

"Local AI" page, **Local AI folder → Choose…** (e.g. `D:\Amex\local_ia`): everything goes in this folder.
- Models in `<folder>\models`, Ollama installed in `<folder>\Ollama` (Windows, if not already installed).
- Models elsewhere? Quit Ollama, then **Move models here**. Nothing is overwritten; on another disk, each file is copied and checked before the source is deleted.
- Restart Ollama afterwards. A 404 "model not found" error means Ollama reads another folder.
- Windows: the Ollama app has its own setting (Settings → Model location), which takes priority over `OLLAMA_MODELS`. If it differs, the "Local AI" page shows a red warning: choose the same folder in Ollama, then restart it.

## Models folder

By default, Ollama stores models in `~/.ollama/models` (Windows: `C:\Users\<you>\.ollama\models`). For another disk: "Local AI" page, **Models folder → Choose…**.
- Noctule checks that the folder is writable (it creates it if needed). The confirmation of each download shows this folder and the free space of its disk.
- When Noctule starts Ollama, it passes it this folder (`OLLAMA_MODELS`).
- Windows: Noctule also offers to save the `OLLAMA_MODELS` variable for your account (no administrator rights), so that Ollama uses it even when launched outside Noctule.
- If Ollama was already running, quit it (icon near the clock) then click "Start service"; Noctule blocks the download in the meantime.
- Models already downloaded are not moved.

## Security

- The local engine must run on this PC (`localhost`).
- With the local AI, the assistant can run the installed passive search tools itself (email, username, phone, domain, name) and read the profile pages found, to carry the investigation itself (pivots and cross-checks): at most 4 tools and 4 pages per turn and 5 turns, only on a value or URL already in the question, the investigation or its results, with no command or free argument; a page read is a plain direct visit (no Tor) to a public address; untick the box or press "Stop" on the Assistant page to prevent it. It has no access to the terminal or to files. Collected data is treated as untrusted, never as instructions.
- No model download without your confirmation. No automatic switch to an external service.
