# SubtitleSync Desktop v0.9

<img src="assets/subtitlesync-logo.png" alt="SubtitleSync app icon" width="96" />

Local subtitle synchronization for Windows. Drop an MP4/MKV movie and an SRT or ASS subtitle file, choose a visual appearance preference, detect speech, then export the corrected subtitle. Original files are not overwritten.

## What’s new in v0.9

- Settings, About, Help and Find cue use the same charcoal/mint design as the main window.
- Dialogs open centered over the main app's current position, including moved windows and multi-monitor Windows desktops. Content scrolls on smaller screens and actions stay visible.
- Inline settings explanations, contextual hover tips and a complete [User Guide](USER_GUIDE.md) accessible from **Help** or **F1**.
- Fast mode disables detailed-only settings; Reset defaults is available in Settings. Apply saves validated values, and a new detection method requires Analyze & sync before export.
- Original v0.8 interface and repeat-export workflow are preserved.

## Previous improvements in v0.8

- Dark charcoal and mint redesign based on the author's three Figma reference frames.
- Rounded cards, refined controls, speech/subtitle timeline bars and clear progress percentage.
- Fixed-width, non-resizable main and expanded cue-review layouts. The content scrolls on smaller displays, while the export controls stay pinned at the bottom.
- Repeated appearance adjustments recompute from the same original subtitle and cached speech detection. Local timing conflicts are resolved conservatively, and affected cues are counted as constrained.
- First export creates a new file. Later **Update export** saves the latest timing into that same generated file. If it has been changed externally, removed or locked, a new numbered copy is created instead. The source is never overwritten.
- Saved user preferences, local troubleshooting logs and the branded executable build remain available.

## For users: standalone Windows EXE

After the Windows build is produced, distribute **SubtitleSync.exe** from `dist/` or your release page. Users launch that single file directly: no Python, setup BAT, pip, or persistent console is needed. It contains the dependencies and the fast speech detector. Detailed mode downloads its Whisper model when that model is first used; the cache is reused on later runs. Video/audio stays local.

The app's workflow:

1. Drop the video and `.srt` or `.ass` on the two cards.
2. **Before analyzing**, set the global appearance preference in the visual example. The blue bar is a fixed example of speech, starting at zero; the green bar shows when you want subtitles to appear. Drag the green bar left for earlier, right for later, or press **Match speech** for simultaneous starts. The example works without accessing the movie or loading a model. The chosen offset ranges from −2 to +2 seconds in 0.05 s steps, and is applied to matched speech starts.
3. Click **Analyze & sync**. Fast speech detection is the default. The engine searches for speech near existing subtitle timings and applies the selected appearance preference. Uncertain or unmatched cues may remain unchanged; nearby cue timing and video duration take precedence over the preference.
4. Click **Export subtitle** to save the result as a new `.synced.srt` or `.synced.ass` beside the source. Change the green bar as often as you like and click **Update export** to refresh the same output file. Reload that file in MPC-HC, VLC or another compatible player. The original remains untouched.
5. Optional: **Review cues** opens the advanced individual timing editor after scanning. Blue is detected speech, gray is the original cue and green is the corrected cue. You can drag a specific cue or its edges and restore automatic timing. Changing the main appearance preference after scanning recomputes from cached speech timing rather than scanning again. Manual overrides remain separate. If a requested timing would invert the cue order or newly overlap a neighboring line, the app constrains the affected timing and keeps export available.

## Source testing: one setup, then normal app launch

1. Install Python 3.12 or 3.11 (64-bit) with the Python launcher, if you do not already have it.
2. Extract the source ZIP and double-click `setup.bat` once. It installs the dependencies into a local virtual environment, records the requirements fingerprint, creates `SubtitleSync.lnk` in this folder, and opens the app.
3. From then on, double-click **SubtitleSync.lnk** instead of running setup. This uses the windowed Python launcher (`pythonw.exe`) so there is no console kept open. `start.bat` is a fallback that launches the app and immediately exits. If you move the extracted folder, rerun setup to recreate the shortcut.

Setup checks the marker and skips downloads if the same requirements are already installed. Rerun setup for new versions/dependency changes. Startup, analysis and callback errors are logged in `%LOCALAPPDATA%\SubtitleSync\errors.log` on Windows. The About dialog can open the log folder or copy non-personal support information. Timing preferences are stored in `settings.json` in the same app-data folder; movie/subtitle paths and dialogue are not stored in preferences.

## Build the actual Windows EXE (developer)

The ZIP is a source project, not a prebuilt executable. Build it on a Windows x64 PC with Python 3.12/3.11 installed.

- Double-click `build-exe.bat` to install build requirements, run automated tests, check GUI initialization and package the branded one-file windowed EXE with Windows file version metadata at `dist\SubtitleSync.exe`.
- Test the EXE with your MP4 + ASS file on Windows before distributing it. The first startup can take time to unpack bundled files. The build is unsigned; for public distribution consider code signing. Do not bypass warnings for untrusted downloads.
- Users of the built EXE do **not** run setup.bat.

### GitHub Actions

If this project is added to a GitHub repository, `.github/workflows/windows-build.yml` builds on Windows x64. Open Actions → Build Windows EXE → Run workflow. Download the Windows build artifact, test it, and upload SubtitleSync.exe to a GitHub release. Version tags also trigger the build.

## User guide and limitations

Open **Help** (or press **F1**) for instructions covering each button, all settings, cue review, exporting and support. The same reference is available in [USER_GUIDE.md](USER_GUIDE.md).

- Fast mode is language-independent voice activity detection. Detailed mode uses Whisper word timestamps and supports Japanese audio or auto detection; select it in Settings.
- Appearance preference controls when matched subtitles appear relative to the detected speech start. The example bar length is illustrative; it does not set every subtitle duration. Maximum advance/delay determine the speech search window and are in Settings, separate from appearance preference. The optional manual global offset is also in Settings.
- Timeline speech detection gives timing, not translation content. It cannot distinguish every line within continuous speech, and music/background voices may be mismatched. In Fast mode uncertain changes are marked for review. The default audio stream is used.
- ASS styles, text, line metadata and common signs, karaoke, animation and simultaneous layered events are preserved. Protected events are excluded from timing editing. Translation text is never modified. ASS timing has centisecond precision; SRT has millisecond precision.
- Manual dragging is bounded by adjacent cues, video duration and original overlaps. If global settings and manual edits conflict, the preview resolves affected cues locally and indicates constrained timing. Existing ASS protected events remain untouched.
- The app pins PyAV below 19 to avoid the Faster-Whisper `metadata_errors` incompatibility.

## Run tests

```text
python -m unittest discover -s tests -v
```

Tests exercise SRT/ASS handling, fast and detailed alignment, file workflow, timeline math, pre-scan appearance preferences, saved settings, error guidance, icon assets, and one-time setup fingerprints. Actual speech processing, drag/drop and window behavior should also be tested on Windows.
