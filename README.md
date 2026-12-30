# V2V · Local voice translator

V2V listens on your Mac, translates each phrase and optionally reads the translation aloud. Choose the spoken and listening languages independently. Available directions and voices depend on the models installed.

## Run the app

On a prepared Mac, run this from the project root. For a fresh checkout, follow the [setup guide](docs/setup.md).

```sh
.venv/bin/python -m v2v.product
```

1. Open the printed local address in Chrome. Choose both languages and check the voice label. Turn off spoken output for text only.
2. Press **Start microphone** and allow access. Pause between phrases. Listening pauses during spoken replies.
3. Compare **What I heard** with what you said. **Check meaning** estimates the reply in your original language. It can miss mistakes. [How verification works](reports/phase-18/check-meaning.md)
4. **Stop** releases the microphone and cancels queued speech. Use **Clear result** to remove the last result. Press Ctrl-C in the terminal to stop the server.

If a [meaning check](reports/phase-19/README.md) flags a possible mistake, the app shows a warning and skips readback. A repeat request means the app could not get a reliable transcript. Check important details even when no warning appears.

Audio stays local. Pasting copied text into an external service such as Google Translate shares that text with the service.

## Which version am I using?

The default uses Whisper Small for recognition, M2M100 for translation and eSpeak NG for speech. The [neural preview](reports/phase-18/neural-upgrade.md#local-preview) has a separate launch command for six neural voices and two macOS voices. The Urdu voice is for research pending speaker clearance. Turbo recognition is a separate opt-in experiment. The prerecorded research demo requires `--replay`.

On a prepared Mac, add `--madlad-for en:ur,ur:en` to try [MADLAD translation](reports/phase-19/madlad.md) in those two directions. Replace the example codes with exact supported pairs. Other pairs and reverse checks keep using M2M100.

## Where things live

| Folder | Contents |
| --- | --- |
| [v2v/](v2v/) | [App entry point](v2v/product.py), [microphone pipeline](v2v/microphone.py) and [browser interface](v2v/web/) |
| [tests/](tests/) | Unit tests. Run `.venv/bin/python -m pytest -q` |
| [integrations/](integrations/) | Explicit real-model checks, browser tests and comparisons |
| [requirements/](requirements/) | Pinned environments. Root `requirements.txt` lists the basic packages only |
| [docs/](docs/) | [Context](docs/PROJECT_CONTEXT.md), [roadmap](docs/ROADMAP.md), [progress](docs/PROGRESS.md) and [decisions](docs/DECISIONS.md) |
| [reports/](reports/) | Dated results, limitations and reproduction commands |
| [legacy/](legacy/) | Original scripted demo and Windows benchmark |

Local-only folders include `.venv/`, `models/`, `data/` and `private/`. Keep prompts in `private/prompts/`. Keep recordings, models and private notes out of Git.
