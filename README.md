# India News Today Hindi | इंडिया न्यूज़ टुडे

Daily Hindi India news briefing, hosted by Nisha (an AI-voiced newsreader). Free, self-hosted podcast feed on GitHub Pages.

- Feed: https://tiwarishashank.github.io/india-news-today-hindi/feed.xml
- Repo: https://github.com/tiwarishashank/india-news-today-hindi
- Sister show (English): https://tiwarishashank.github.io/india-news-now/feed.xml

## Daily run: exact command
```
cd /workspace/india-news-today-hindi && python3 publish.py scripts/YYYY-MM-DD.txt --date YYYY-MM-DD --headline "<Hindi headline, no colons>"
```
Example (the first episode):
```
cd /workspace/india-news-today-hindi && python3 publish.py scripts/2026-12-06.txt --date 2026-12-06 --headline "लद्दाख में कांग्रेस की जीत, मदुरै में मोदी का डीएमके को धन्यवाद"
```
`AZURE_SPEECH_KEY` must be in the environment, or in `/home/box/.config/india-news-now/azure-speech-key` (the same key file the English show uses). Never print or commit the key. Add `--no-push` to build without publishing. Re-running a date replaces that episode. The last 60 episodes are kept.

## Where things go
- Script: `scripts/YYYY-MM-DD.txt`, plain Hindi text in Devanagari, paragraphs separated by blank lines, no markdown or lists. Write it before running the command.
- Sources: `sources/YYYY-MM-DD.txt`, the article URLs behind each story (Indian Express, Hindustan Times, Business Standard, Times of India, BCCI, The Hindu, The Economic Times, Deccan Herald only).
- Output: `episodes/YYYY-MM-DD.mp3`, `episodes/YYYY-MM-DD.html`, `episodes.json`, `feed.xml` (all written by `publish.py`).
- Speech-to-text report for each episode: `python3 tools/stt_check.py episodes/DATE.mp3 scripts/DATE.txt --json qa/stt-DATE.json`, saved in `qa/`.

## Script rules
- First line: `ये है इंडिया न्यूज़ टुडे, निशा के साथ। आज <वार>, <तारीख> है।`
- Last line: `शो को फॉलो कीजिए, ताकि आप अपनी रोज़ की इंडिया ब्रीफिंग न चूकें। ये था इंडिया न्यूज़ टुडे। मैं निशा।`
- 400 to 460 words on a normal day. `publish.py` stops above 620 words and warns above 4:00 of audio. Do not use the word for morning (most listeners are not on Indian morning time).
- 4 to 7 stories from the last 24 hours: politics, business and markets, entertainment, cricket. No exact Sensex or Nifty levels. The rupee rate is exact, written like `93 रुपये 3 पैसे`. Write large amounts as `28 करोड़ 90 लाख`.
- Write `टी-ट्वेंटी` (not T20). Write the headline with no colons.

## Voice, speed and checking
- Voice: Azure `en-IN-Aarti:DragonHDLatestNeural` speaking Hindi (`xml:lang="hi-IN"`), region westus2. Picked by Shashank on Dec 6, 2026 after listening to six candidates.
- Speed: one config value, `SPEED` near the top of `publish.py` (1.10 = 10% faster, applied with ffmpeg atempo to the 44.1 kHz voice track, pitch unchanged). `--speed 1.0` overrides for one run. SSML `<prosody rate>` is not used because the Dragon HD voice only partly honors it.
- Pronunciation: `pronunciations-hi.json` (exact word to IPA or respelling). Add a rule when a word is misread.
- Verification: after voicing, `publish.py` transcribes the MP3 with Azure speech-to-text (`tools/stt_check.py`) and re-voices up to `VERIFY_TRIES` times if the word error rate is above `WER_ACCEPT`, keeping the best take. Run it by hand with `python3 tools/stt_check.py episodes/DATE.mp3 scripts/DATE.txt`. Names such as ज़ांस्कर and numbers can be misrecognized by the recognizer even when spoken correctly, so a human listen is still the final check.
- Cover: `python3 tools/make_cover.py` regenerates `cover-hindi-v2.jpg` (3000x3000, Noto Sans Devanagari title, Archivo SemiBold "HINDI EDITION"). Its layout mirrors the English India News Today cover: nothing above the title, the English waveform, and "HINDI EDITION" below the waveform between the two gold lines (no "WITH NISHA"). Background, waveform and side lines come from `tools/cover-base.png` (the English cover with its text removed).
- Feed author: `AUTHOR="India News Today Hindi"` in `publish.py` fills channel and item `itunes:author`, `managingEditor` and `itunes:owner/itunes:name` (owner email unchanged), matching how the English feed uses "India News Today".
- Audio: 44.1 kHz mono MP3 with the same intro and outro jingle as the English show, loudness-normalized to -16 LUFS.
- Narration is AI-generated using Microsoft Azure text-to-speech. The feed description and each episode page say so in Hindi and English.
