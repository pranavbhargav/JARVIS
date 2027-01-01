# JARVIS — Daily Improvement Streak

One real improvement batch per day: code change + tests passing + commit
and push on the same day. This file is updated in the same commit as the
change it describes (no empty/streak-only commits).

**Current streak: 1 day** (2027-01-01) · **Programme progress: Day 12 of 12 batches complete** ✅ (Days 2–12 completed ahead of schedule in the same session; the calendar streak continues with the next daily session)

| Day | Date & time (UTC) | Change | Tests |
|-----|------|--------|-------|
| 1 | 2027-01-01 16:24 UTC | Applied the previously unapplied `jarvis-fixes.patch` (search/reminder trigger extraction, `quote_plus` search URLs, `shlex.split` app launching, duplicate joke removed) and deleted the patch file. Implemented the documented-but-missing `VoiceAgent.add_custom_command()` (with optional custom `handler=`), per-instance command tables for recognizer/executor (global `config.COMMANDS` is never mutated), per-instance `APP_COMMANDS` (no class-level leak), `register_custom_handler` / `register_action_handler` on `ActionExecutor`, and rewrote `example3_custom_commands.py` / `example4_advanced.py` so they actually run. Added daily CI workflow. | 22 tests pass; examples 3/4 smoke-tested (previously crashed with `AttributeError`) |
| 2 | 2027-01-01 16:28 UTC (ahead) | Intent scoring: removed hijacker keywords from `config.py` (bare `today` from date — “is it raining today?” scored 1.0 for *date*; bare `start` from open_app — “start the meeting” routed to opening an app) and added phrase keywords (`what is the date`, `today's date`, `search for`, `find information about`, `what's the weather`, `tell me the time`, …). Tie-breaks in `nlp_engine.recognize_intent` are now confidence → specificity → earliest match position, so “search for time in python” is *search*, not *time*. README command lists updated to match. | 30 tests pass (8 new negative/phrase recognition tests) |
| 3 | 2027-01-01 16:29 UTC (ahead) | Reminders end-to-end: new `show_reminders` and `clear_reminders` intents/actions (the help text promised clear, but no path could reach it; “show me my reminders” previously *created* a phantom reminder reading “Reminder set: Reminder set”). `_handle_set_reminder` now stores nothing and asks what to remind about when no text is given. Reminder IDs come from a monotonic counter instead of `len+1` (which reused IDs after deletions). `get_reminders()` returns copies so callers can't mutate internal state. README updated. | 36 tests pass (6 new reminder tests) |
| 4 | 2027-01-01 16:48 UTC / 22:18 IST (ahead) | Honest execution results: every built-in handler now returns `True`/`False`, and `execute()` only counts/logs success on `True` (unknown app, missing query/text, and failed weather previously returned `True` and inflated `action_count`). `_handle_search_web` checks `webbrowser.open()`'s result instead of always announcing success. `_handle_open_app` binds `app` before the `try` (except blocks referenced a possibly-unbound variable) and `execute()` normalizes non-dict parameters. `_handle_get_weather` guards the lazy `requests` import separately so a missing package no longer raises `UnboundLocalError` from the `except` clause. | 42 tests pass (6 new execution-result tests) |
| 5 | 2027-01-01 16:48 UTC / 22:18 IST (ahead) | App entities: `_extract_app_names` now matches whole words/phrases in utterance order (was substring: “github”/“digital” extracted app *git*; “open firefox and chrome” opened chrome due to list order). Extractor app set aligned with `ActionExecutor.APP_COMMANDS` keys — `browser`/`python`/`git` removed since the executor cannot open them; `visual studio code`/`vs code` alias to `vscode`. Email regex fixed: `[A-Z|a-z]` (literal pipe in TLD) → `[A-Za-z]`. | 47 tests pass (5 new app-entity tests) |
| 6 | 2027-01-01 16:50 UTC / 22:20 IST (ahead) | Voice I/O: `listen()` catches `sr.WaitTimeoutError` quietly (routine silence no longer logs a traceback) via a single guarded handler instead of `except sr.…` clauses that could mask errors when `sr` is None; ambient-noise calibration now runs once per session instead of before every utterance. `speak_async()` actually speaks (locked worker thread; previously it queued `say()` with no run loop so nothing was ever said) and returns the thread. `VoiceOutput.close()`/context-manager added and called from `VoiceAgent.start()`'s finally block. Text mode no longer initializes TTS at all (`enable_tts` defaults to `use_voice`; `--tts`/`--no-tts` CLI flags; verified no pyttsx3 warning in `--text-mode`). | 53 tests pass (6 new voice-I/O tests with mocked sr/pyttsx3) |
| 7 | 2027-01-01 16:51 UTC / 22:21 IST (ahead) | Packaging/deps: added `pyproject.toml` (project metadata, `>=3.9`, version floors instead of 2023 exact pins, `[voice]` extra for PyAudio, `jarvis` console entry point, flat-module packaging) and trimmed `requirements.txt` to what the runtime actually imports (removed unused `nltk`/`python-dotenv`; documented that PyAudio is required for mic input despite being optional to install). Renamed the interactive `setup.py` wizard to `setup_wizard.py` (it shadowed standard packaging) and removed its unused spaCy/NLTK downloaders; updated its Python check to 3.9+. Deleted dead `utils.py` (never imported by any code). CI now also runs `pip install . && jarvis --help`. Verified locally: wheel builds, installs to a temp target, `jarvis --help` and imports work from outside the repo root. README install section updated. | 53 tests pass; wheel + entry-point verified |
| 12 | 2027-01-01 21:50 UTC | Programmatic entry point: the only way to drive JARVIS was the blocking REPL. `_process_input` was split into `VoiceAgent.handle_message(text)`, which runs one utterance end-to-end and returns `{input, intent, confidence, parameters, success}` — it never raises, reports `"unknown"` for unrecognised input and `"help"`/`"reminders"` for the special commands, and still records conversation history. The shell gained `--once TEXT` (text input, TTS only with `--tts`, exit 0 on success / 1 on failure) and `main()` now returns an exit code with `raise SystemExit(main())`. Documented in README + INTEGRATION_GUIDE (Example 1b). Interactive behaviour is unchanged (`_process_input` simply calls `handle_message` and stops on `goodbye`). | 94 tests pass (9 new tests: structured results, failure paths, special commands, history, goodbye shutdown, `--once` exit codes and flags) |
| 11 | 2027-01-01 21:40 UTC | Configured name + log privacy: `VoiceOutput` hard-coded the `🗣️ JARVIS:` console prefix, so `--name STELLA` printed JARVIS on every reply and in the help banner. `VoiceOutput(enabled=…, name=…)` now takes the agent name (`VoiceAgent` passes it; default still JARVIS) and `_show_help()` uses `self.name`. Privacy: recognised speech was logged verbatim at INFO (`Speech recognized: <transcript>`); it now logs only the character count at INFO and the transcript at DEBUG, which matches the README's Privacy & Data Flow section. Tests updated to assert on flags instead of the exact `VoiceOutput()` call shape. | 85 tests pass (7 new name/privacy tests) |
| 10 | 2027-01-01 21:30 UTC | Reminder persistence: new `storage.py` (stdlib only, atomic temp-file + `os.replace()` writes, defensive loading — a missing/empty/corrupt file degrades to an empty list instead of crashing start-up). `ActionExecutor(store=…)` / `storage_path=…` restore reminders on start, assign IDs to records that lack one, and continue the monotonic ID counter past the highest restored ID so a restart cannot reuse an ID; set/delete/clear all persist. `VoiceAgent(storage_path=…)` forwards it and the CLI gained `--storage PATH`. Persistence stays **off by default** (in-memory only, as before) and `storage` was added to the packaged modules. | 78 tests pass (9 new storage tests: round-trip, deletion/clear persisted, corrupt file, missing IDs, atomic write leaves no temp files, disabled by default) |
| 9 | 2027-01-01 21:15 UTC | Targeted reminder deletion: `ActionExecutor.clear_reminder_by_id()` existed but nothing could reach it, so the only way to remove a reminder was `clear all reminders`. Added a `delete_reminder` intent/`DELETE_REMINDER` action with numeric (`delete reminder 2`, `remove reminder #4`, `delete reminder number 2`) and spoken-ordinal (`delete the second reminder`) ID extraction, plus honest failure paths for unknown IDs, non-numeric IDs, and missing IDs. Deleting one reminder leaves the rest untouched, and the confirmation names the removed reminder. README updated. | 69 tests pass (6 new deletion tests) |
| 8 | 2027-01-01 16:52 UTC / 22:22 IST (ahead) | Docs consolidation 7→5 markdown files: rewrote `QUICKSTART.md`, `DEVELOPER_GUIDE.md`, and `INTEGRATION_GUIDE.md` as accurate, tested Markdown (the old integration guide was raw Python in a `.md` with an unsafe Flask example using undeclared deps and a shared TTS engine; replaced with runnable library examples incl. a headless stub-output embedding, using only public APIs). Deleted `DEPLOYMENT.md`, `PROJECT_STRUCTURE.md`, `REFINEMENT_SUMMARY.md` (false “fully operational”/escaping claims; history now lives here). README: corrected feature claims (12 intents/single-best, headless text mode instead of “cloud-ready”), updated structure tree and dependencies, added Privacy & Data Flow section (Google STT audio, wttr.in IP location, Google search, speech in INFO logs), Python 3.9+. Added the `LICENSE` (MIT) file the README already claimed. Verified: no broken Markdown links, no stale references to deleted docs. | 53 tests pass; all md links verified |

## How the streak is maintained

- Each day: implement the next backlog item below, run
  `python -m unittest test_agent`, smoke-test affected examples, update
  this log, commit, and push to the working branch.
- `.github/workflows/daily-ci.yml` also runs the test suite on a daily
  schedule (03:23 UTC) and on every push/PR — scheduled runs only apply
  once this work lands on the default branch (`main`).

## Backlog (from the 2027-01-01 code review, highest value first)

- [x] **Day 2 — Intent scoring:** stop single generic keywords (`today`,
  `time`, `start` in `config.py`) from hijacking any sentence containing
  them; phrase-weighted scoring; negative recognition tests.
- [x] **Day 3 — Reminders end-to-end:** `show/clear reminders` as real
  intents (no phantom “Reminder set: Reminder set”), unique reminder IDs
  (counter, not `len+1`), reachable clear path.
- [x] **Day 4 — Honest execution results:** handlers return success/failure
  so `execute()` stops reporting `True` (and incrementing stats) for
  failed actions; check `webbrowser.open()` result; fix exception-masking
  in `_handle_open_app` (possibly unbound `app`) and `_handle_get_weather`
  (lazy `requests` import inside `try`).
- [x] **Day 5 — App entities:** word-boundary app matching in
  `nlp_engine._extract_app_names` (“github” ≠ “git”), align extractor and
  executor app lists, utterance-order selection, fix email regex `[A-Z|a-z]`.
- [x] **Day 6 — Voice I/O:** catch `sr.WaitTimeoutError` quietly, adjust
  for ambient noise once instead of per-listen, make `speak_async`
  actually speak, add TTS shutdown, don't initialize TTS in `--text-mode`.
- [x] **Day 7 — Packaging/deps:** trim unused `nltk`/`python-dotenv` pins,
  declare actually-used deps (`pyaudio` reality, `psutil`/`flask` examples),
  add `pyproject.toml`, rename the interactive `setup.py` wizard so it
  stops shadowing packaging, decide on dead `utils.py`.
- [x] **Day 8 — Docs:** consolidate the 7 overlapping guides, fix
  `INTEGRATION_GUIDE.md` (currently raw Python in a `.md`, unsafe Flask
  example), correct false claims in `REFINEMENT_SUMMARY.md`/`DEPLOYMENT.md`,
  document privacy/data flows (Google STT, wttr.in, raw-speech logging),
  add the missing `LICENSE` file the README references.
