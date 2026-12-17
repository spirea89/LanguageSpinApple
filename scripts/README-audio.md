# German question recordings

Audio is generated during development, committed to Git, and copied into the iOS
app as the `Audio/de` resource folder. No API key, ElevenLabs SDK, network request,
or runtime generation is used by the app. Questions with identical text share
one recording. Example answers are not voiced.

## GitHub setup

1. Add the repository Actions secret `ELEVENLABS_API_KEY` at
   https://github.com/spirea89/LanguageSpinApple/settings/secrets/actions/new.
   Use an ElevenLabs key permitted to create text-to-speech. Never paste the key
   into code, a workflow input, an issue, a commit, or a chat.
2. Open Actions → **Generate German question audio** → **Run workflow** on `main`.
3. Use voice ID `5KvpaGteYkNayiswuX2h`. Leave dry run enabled to count work without
   using credits. A 3-clip run is useful to audition the selected voice.
4. Disable dry run and set `limit` to `0` to generate all missing questions.
   The initial corpus contains 358 distinct prompts (11,906 characters).
   The 15,000-character cap stops unexpectedly large batches before any request.
   This counts text characters, not a quoted ElevenLabs credit cost.

The model is `eleven_multilingual_v2`, using German source text and MP3 44.1 kHz
128 kbps. Voice settings are explicit in `generate_question_audio.py`. Only use a
voice and plan whose license permits distribution of the audio in your app and
repository. Public repository recordings are publicly downloadable.

## Caching and recovery

The filename fingerprints the exact prompt, voice, model, format, and settings.
`manifest.json` maps prompt text to an audio filename and stores its SHA-256.
Each new MP3 is checked with ffprobe and the manifest is saved after every clip.
Unchanged recordings are reused; a changed prompt or voice produces a new file.
Old files remain until deliberately removed, allowing voice changes to be undone.

The manually triggered workflow commits completed audio even when a later request
fails, and saves an Actions artifact as a backup if Git push fails. Restore that
artifact before rerunning a run whose push failed, to avoid regenerating audio.
Concurrent generation runs are serialized. Generation requests are not retried
automatically because a timeout may occur after credits have been charged; inspect
ElevenLabs generation history before rerunning an uncertain request.

GitHub provides the workflow's `GITHUB_TOKEN` automatically. No GitHub PAT is
needed. Branch protection may prevent direct bot commits; in that case use the
saved artifact to commit the recordings through your normal review process.

## Local commands

Install Python 3 and ffmpeg. Set `ELEVENLABS_API_KEY` in your environment without
committing it (local `.env` files are ignored, and are not loaded automatically).

```sh
python3 scripts/generate_question_audio.py --voice-id 5KvpaGteYkNayiswuX2h --limit 0 --dry-run
python3 scripts/generate_question_audio.py --voice-id 5KvpaGteYkNayiswuX2h --limit 0
python3 -m unittest discover -s scripts -p 'test_*.py'
```

Before archiving, ensure every bundled question has a recording and test on a
physical device. Release builds use recordings only; Debug builds can preview
new local questions with installed Apple Anna when no recording exists. Update
App Store review notes and descriptions for the new build before resubmitting.
