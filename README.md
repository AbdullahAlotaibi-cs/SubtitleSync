<div align="center">
  <img src="assets/subtitlesync-logo.png" alt="SubtitleSync logo" width="100" />

# SubtitleSync

**Make subtitles appear when the dialogue begins.**

A free, open-source Windows desktop application for speech-aware subtitle synchronization.

[**Windows Downloads**](https://github.com/AbdullahAlotaibi-cs/SubtitleSync/releases) ·
[User Guide](USER_GUIDE.md) ·
[Report an Issue](https://github.com/AbdullahAlotaibi-cs/SubtitleSync/issues)

![Platform](https://img.shields.io/badge/platform-Windows%20x64-232829?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-9AEED2?style=flat-square)
![License](https://img.shields.io/badge/license-MIT-9AEED2?style=flat-square)

</div>

## Why SubtitleSync?

Subtitles that appear too early can reveal dialogue before a character speaks. Subtitles that appear too late can be frustrating to follow. A single global delay is not always enough to fix either problem.

SubtitleSync analyzes the audio in your video to estimate speech starts, then adjusts timestamps in an existing subtitle file. Choose when matched subtitles should appear using a visual timeline, preview individual cues when needed, and export a corrected subtitle without modifying the original movie or subtitle.

## Features

| Feature | What it does |
| --- | --- |
| **Fast mode** | Detects speech starts with Silero voice activity detection, without transcribing the movie. |
| **Detailed mode** | Uses Faster-Whisper word timestamps for finer timing analysis. |
| **Visual timing controls** | Drag the mint subtitle bar to choose an earlier or later appearance relative to speech. |
| **SRT and ASS support** | Retimes eligible subtitle cues and preserves original text, ASS styles, and protected events. |
| **Cue review** | Compare detected speech with original and corrected timings, and adjust individual subtitle cues. |
| **Repeat adjustments** | Reuse the movie's speech analysis when adjusting timing instead of scanning the audio again. |
| **Non-destructive export** | Create a new corrected subtitle; update that generated file on subsequent exports. |
| **Local processing** | Video and subtitle processing takes place on your computer. Detailed mode may download its selected model on first use. |

## Getting started

### Download for Windows

Go to the [Releases page](https://github.com/AbdullahAlotaibi-cs/SubtitleSync/releases) and download the Windows executable from a published release. If no release is available yet, build from source using the instructions below.

When using the standalone executable, SubtitleSync does not require a separate Python installation or setup script. Launch the EXE directly. Release builds are unsigned unless otherwise stated; use the official repository to obtain downloads.

### Synchronize your subtitles

1. Open SubtitleSync and drop your movie and its `.ass` or `.srt` subtitle into the respective file cards.
2. Set the appearance preference by dragging the mint-green subtitle bar. Select **Match speech** to target the detected speech start.
3. Select **Analyze & sync** and wait for the analysis to complete.
4. Optionally, open **Review cues** to inspect or adjust individual subtitle lines.
5. Select **Export subtitle**.
6. Open the generated `.synced.ass` or `.synced.srt` file in an ASS/SRT-capable player, such as MPC-HC or VLC.

For further adjustments, drag the appearance bar again and choose **Update export**. Reload the updated subtitle in your media player. The original input files stay unchanged.

> SubtitleSync creates a separate subtitle file, not a newly encoded movie. It does not translate dialogue or embed subtitles into the video.

## Analysis modes

| | Fast | Detailed |
| --- | --- | --- |
| Detection | Voice activity / speech intervals | Word-level timestamps |
| Language selection | Not needed | Automatic or specified |
| Model download | No additional Whisper download | First use of selected model |
| Typical use | Quick corrections near existing subtitle timings | Finer review of difficult dialogue |
| Processing | Local | Local |

Fast mode is the recommended starting point. Detailed mode may take longer and require more memory and disk space.

## Build from source

**Requirements:** Windows x64, Python 3.12 or 3.11 (64-bit), and the Python launcher.

Clone the project:

```cmd
git clone https://github.com/AbdullahAlotaibi-cs/SubtitleSync.git
cd SubtitleSync
```

Run the one-time source setup:

```cmd
setup.bat
```

After setup, use the generated `SubtitleSync.lnk` shortcut to launch the windowed application.

To build a standalone Windows executable:

```cmd
build-exe.bat
```

The build script installs the required development dependencies, runs the tests and an interface smoke test, and packages the application into `dist\SubtitleSync.exe` using PyInstaller.

### Tests

Run the automated test suite from the project directory:

```cmd
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests cover subtitle parsing, speech alignment, repeat synchronization, timeline controls, safe export, settings validation and dialog-positioning logic. The Windows build also runs a graphical smoke test. Real media files and the packaged executable should be tested on Windows.

## Project structure

```text
SubtitleSync/
├── assets/                 # Brand assets and executable version metadata
├── subtitle_sync/
│   ├── alignment.py        # Speech-to-subtitle timing alignment
│   ├── recognition.py      # Fast and Detailed speech analysis
│   ├── ass.py              # ASS parsing and loss-conscious retiming
│   ├── srt.py              # SRT parsing and serialization
│   ├── timeline.py         # Individual cue timing controls
│   ├── preference.py       # Global appearance preference
│   ├── workflow.py         # Safe subtitle export
│   ├── gui.py              # Desktop application interface
│   ├── design.py           # Visual design system
│   └── dialogs.py          # Themed, monitor-aware dialogs
├── tests/                  # Automated tests
├── .github/workflows/      # Windows build workflow
├── main.py                 # Application entry point
├── setup.bat               # One-time source setup
├── build-exe.bat           # Windows executable build
├── USER_GUIDE.md           # Full guide to all controls
└── LICENSE
```

## Documentation and limitations

Read the [full user guide](USER_GUIDE.md) or open **Help (F1)** inside the application for every control and setting.

- Use a subtitle that belongs to the same episode or cut as the video. SubtitleSync is a timing corrector, not a translator or semantic subtitle matcher.
- Fast mode may leave lines unchanged during continuous speech. Background music, sound effects and overlapping speakers can affect speech detection.
- The appearance preference targets matched speech, but reading time, nearby cues and original subtitle structure constrain corrections.
- ASS signs, karaoke, some animated events and layered events may be protected from automatic retiming.
- The default audio stream is used. Choose the spoken language in Detailed mode when appropriate.

## Contributing

Bug reports and improvements are welcome. Open an [issue](https://github.com/AbdullahAlotaibi-cs/SubtitleSync/issues) with the app version, Windows version, steps to reproduce, and expected behavior. Include only media or logs you have permission to share; review error logs for personal file paths before posting.

For code contributions, fork the repository, create a branch, run the tests, and open a pull request.

## License

SubtitleSync's original source code is available under the [MIT License](LICENSE). Third-party libraries and models retain their own licenses and notices.

## Acknowledgments

SubtitleSync uses open-source technology including [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper), [Silero VAD](https://github.com/snakers4/silero-vad), [PyAV](https://github.com/PyAV-Org/PyAV), Python/Tkinter, TkinterDnD2 and [PyInstaller](https://github.com/pyinstaller/pyinstaller).

---

<div align="center">
Made by <a href="https://github.com/AbdullahAlotaibi-cs">Abdullah Al Otaibi</a>.
</div>
