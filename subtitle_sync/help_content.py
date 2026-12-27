"""The same user documentation powers the in-app Help and GitHub guide."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Topic:
    title:str
    intro:str
    entries:tuple[tuple[str,str],...]

TOPICS=(
    Topic('Quick start','Synchronize an existing subtitle in four steps.',(
        ('1. Select your files','Drop a video (MP4, MKV, AVI, MOV or another supported format) and its SRT or ASS subtitle on the two cards, or use Browse. The video and subtitle should belong to the same cut or episode.'),
        ('2. Set your appearance preference','Drag the mint-green Subtitle bar relative to the fixed Actor speaks bar. For fewer spoilers, start at Match speech (0 s), or choose a small positive delay such as +0.10 s.'),
        ('3. Analyze & sync','Fast mode detects when speech starts without transcribing the whole video. Wait for the scan to finish. The corrected timing is previewed, not written to disk yet.'),
        ('4. Export and watch','Export subtitle creates a new subtitle file next to your input. Open output folder, load that generated file in MPC-HC, VLC or another compatible player, and test a dialogue scene.'),
        ('Adjust again without scanning','Move the green appearance bar again, wait for the preview to update, then click Update export. Reload the subtitle in the player. The same scan is reused for timing-only changes.'),
        ('Important limits','SubtitleSync modifies timestamps, not the translation. It cannot reliably match every line in a continuous conversation, background voices, music, or a subtitle for a different cut. Uncertain cues can remain at their original times.'),
    )),
    Topic('Main controls','What each main-window control does.',(
        ('Browse / Change','Select or replace the input movie or subtitle. You can also drag and drop either file, or both at once. Changing inputs clears the old preview.'),
        ('Fast mode / Detailed mode badge','Shows the current analysis method; change it in Settings.'),
        ('Settings','Open analysis options, speech model, audio language and numerical timing limits.'),
        ('Help / F1','Open this guide. Select a topic to learn how each control works.'),
        ('About','Show the application version, processing/privacy information and support tools.'),
        ('Speech / sound bar','The gray-blue bar is a fixed example of speech starting at zero; it is not a waveform from your movie.'),
        ('Subtitle appears bar','Drag the mint-green bar left to show matched subtitles earlier, or right to show them later. Range: −2 to +2 seconds, in 0.05 s steps. Left/Right arrow keys also adjust the bar when it has focus.'),
        ('Match speech','Reset appearance preference to 0 seconds, so matching lines target the detected speech start.'),
        ('Appearance preference badge','Shows the selected time relative to speech, not a video timestamp. The example bar length does not set actual reading duration.'),
        ('Analyze & sync','Read the input subtitle, detect speech and calculate new timestamps. The current movie speech scan is reused when possible. Reanalyzing replaces manual cue edits after confirmation.'),
        ('Cancel','Request cancellation. Audio decoding or the current processing block may finish before the scan stops.'),
        ('Progress and status','Shows analysis progress, completion time or cache use, plus the number of editable cues. Indeterminate progress means the duration of the current step is unknown.'),
        ('Review cues / Hide cues','Expand or collapse the actual individual-cue editor after analysis.'),
        ('Export subtitle / Update export','Create a new corrected subtitle or update your previously generated output during this session. The original input is never overwritten.'),
        ('Open output folder','Open the folder containing the most recent generated subtitle. On Windows the output is selected in File Explorer.'),
        ('Close (×)','Exit the app. If there are unsaved timing edits or an active scan, a confirmation appears.'),
    )),
    Topic('Settings','Choose a detection method and control how speech matching searches for dialogue.',(
        ('Fast (speech starts)','Default and recommended starting point for anime and films. Uses Silero voice activity detection to identify speech intervals in any language, without word transcription. It is faster but may miss the start of a new line inside continuous speech.'),
        ('Detailed (word timing)','Uses Faster-Whisper word timestamps to find finer speech boundaries. It runs on the CPU and is slower. The selected model is downloaded on first use and reused afterward; video/audio remains local.'),
        ('Speech model','Detailed mode only. Tiny is the smallest and fastest; Base is a balanced default; Small and Medium can improve recognition but generally need more time, memory and disk space. Larger models are not guaranteed to be more accurate for every clip.'),
        ('Audio language','Detailed mode only. Choose the spoken audio language (Japanese for Japanese anime), or Auto detect. This is not the target subtitle language; the app does not translate text.'),
        ('Manual offset (s) · −3600 to +3600','Shifts the original expected subtitle timing before speech matching. Positive values move the baseline later, negative values earlier. Useful for a consistent global mismatch; leave at 0 for a subtitle already close to the video. Unmatched eligible cues may receive this offset.'),
        ('Max search advance (s) · 0 to 15','How far before an expected subtitle start the detector may search for matching speech. Default 1.25 s. Set 0 to prevent searching backward; this is separate from the appearance preference.'),
        ('Max search delay (s) · 0 to 15','How far after an expected subtitle start the detector may search for matching speech. Default 3 s. Increase only if the subtitle is consistently early; too wide a window may select the wrong speaker.'),
        ('Reset defaults','Restore default values in this dialog without saving. The main appearance preference is separate and is not reset here.'),
        ('Cancel / Close / Esc','Discard changes in this dialog and keep the previously saved settings.'),
        ('Apply','Validate and save the settings locally. Timing-only changes can reuse an existing speech scan. When the detection method, active speech model or audio language changes, analyze again to use it.'),
    )),
    Topic('Review cues','Inspect individual subtitle lines instead of guessing from the global example.',(
        ('Speech track','Gray-blue bars show actual detected speech intervals or word timings around the selected subtitle.'),
        ('Original track','Gray bar shows the selected cue’s original start and end.'),
        ('Corrected track','Mint bar shows the current exported timing. Drag its body to move it; drag the left or right edge to adjust start or end. Nearby cues and video bounds constrain movement.'),
        ('Cue text and counter','Shows the selected original subtitle text and its position in the list of eligible spoken cues. ASS signs, some effects, karaoke and layered events may be protected and excluded.'),
        ('Previous / Next','Move to the preceding or following editable cue.'),
        ('Find cue','Open a searchable list of cues. Search by text or cue number, then filter All cues, Changed cues or Manual edits. Double-click a row or use Edit selected cue to return to its timeline.'),
        ('Keep original timing','In Find cue, restore the selected line to its source timestamps and keep it there when recalculating.'),
        ('Restore auto timing','Remove the selected cue’s manual edit or original-timing override and return it to automatic alignment.'),
        ('Timing summary and constrained cues','The shift and duration explain the selected result. If requested changes would reverse cue order or introduce a neighboring overlap, affected cues may be trimmed or returned to original timing; the footer reports constrained cues.'),
        ('Hide cues','Close the individual timeline view without losing the current preview or manual edits.'),
    )),
    Topic('Files & support','Keep your source files safe, understand the output, and troubleshoot.',(
        ('Export / Update export','The first export creates a new movie-name.synced.ass or .synced.srt beside the original subtitle (a numbered suffix avoids existing files). Later updates write to that generated file. If it is locked, removed or edited outside the app, a fresh numbered output is used where possible.'),
        ('Media player playback','The resulting file is a separate subtitle, not a modified movie. Open or reload the generated subtitle in MPC-HC, VLC, or another player that supports its format. For ASS, use an ASS-aware player so styles render correctly.'),
        ('Original files and privacy','Original movie and subtitle files stay unchanged. Audio and subtitle processing are local; Detailed mode may download a model. Preferences are saved locally without input paths or dialogue. Error logs may contain file paths or technical details; inspect them before sharing.'),
        ('Copy support info','Copy the app version, operating system, architecture and current analysis mode to your clipboard for a bug report. It does not copy the movie or subtitle content.'),
        ('Open local logs','Open the application-data directory, containing settings.json and any errors.log file. Use logs for diagnosing errors; review them before sharing.'),
        ('User guide / Close','Open Help from About, or close the dialog to return to the main app.'),
        ('If synchronization is inaccurate','Start with matching movie/subtitle editions, Match speech and the default search limits. Preview actual cues, try a small appearance shift, or use Detailed mode with the correct spoken language.'),
        ('Progress seems stuck','The first Detailed scan may download a model. Fast mode may take time to decode audio. Wait for the current step, or cancel. If the app fails, check the local logs and inputs.'),
        ('Setup vs. release','For the source ZIP, run setup.bat once, then launch SubtitleSync.lnk. The final packaged Windows executable is designed to launch by itself without Python setup or a persistent command window.'),
    )),
)

def markdown()->str:
    lines=['# SubtitleSync — User Guide','','You can open the same guide inside SubtitleSync with **Help** or **F1**.','']
    for topic in TOPICS:
        lines.extend((f'## {topic.title}','',topic.intro,''))
        for name,description in topic.entries:
            lines.extend((f'### {name}','',description,''))
    return '\n'.join(lines).rstrip()+'\n'
