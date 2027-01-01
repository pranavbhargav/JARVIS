# JARVIS — Daily Improvement Streak

One real improvement batch per day: code change + tests passing + commit
and push on the same day. This file is updated in the same commit as the
change it describes (no empty/streak-only commits).

**Current streak: 1 day** (starts 2027-01-01)

| Day | Date | Change | Tests |
|-----|------|--------|-------|
| 1 | 2027-01-01 | Applied the previously unapplied `jarvis-fixes.patch` (search/reminder trigger extraction, `quote_plus` search URLs, `shlex.split` app launching, duplicate joke removed) and deleted the patch file. Implemented the documented-but-missing `VoiceAgent.add_custom_command()` (with optional custom `handler=`), per-instance command tables for recognizer/executor (global `config.COMMANDS` is never mutated), per-instance `APP_COMMANDS` (no class-level leak), `register_custom_handler` / `register_action_handler` on `ActionExecutor`, and rewrote `example3_custom_commands.py` / `example4_advanced.py` so they actually run. Added daily CI workflow. | 22 tests pass; examples 3/4 smoke-tested (previously crashed with `AttributeError`) |

## How the streak is maintained

- Each day: implement the next backlog item below, run
  `python -m unittest test_agent`, smoke-test affected examples, update
  this log, commit, and push to the working branch.
- `.github/workflows/daily-ci.yml` also runs the test suite on a daily
  schedule (03:23 UTC) and on every push/PR — scheduled runs only apply
  once this work lands on the default branch (`main`).

## Backlog (from the 2027-01-01 code review, highest value first)

- [ ] **Day 2 — Intent scoring:** stop single generic keywords (`today`,
  `time`, `start` in `config.py`) from hijacking any sentence containing
  them; phrase-weighted scoring; negative recognition tests.
- [ ] **Day 3 — Reminders end-to-end:** `show/clear reminders` as real
  intents (no phantom “Reminder set: Reminder set”), unique reminder IDs
  (counter, not `len+1`), reachable clear path.
- [ ] **Day 4 — Honest execution results:** handlers return success/failure
  so `execute()` stops reporting `True` (and incrementing stats) for
  failed actions; check `webbrowser.open()` result; fix exception-masking
  in `_handle_open_app` (possibly unbound `app`) and `_handle_get_weather`
  (lazy `requests` import inside `try`).
- [ ] **Day 5 — App entities:** word-boundary app matching in
  `nlp_engine._extract_app_names` (“github” ≠ “git”), align extractor and
  executor app lists, utterance-order selection, fix email regex `[A-Z|a-z]`.
- [ ] **Day 6 — Voice I/O:** catch `sr.WaitTimeoutError` quietly, adjust
  for ambient noise once instead of per-listen, make `speak_async`
  actually speak, add TTS shutdown, don't initialize TTS in `--text-mode`.
- [ ] **Day 7 — Packaging/deps:** trim unused `nltk`/`python-dotenv` pins,
  declare actually-used deps (`pyaudio` reality, `psutil`/`flask` examples),
  add `pyproject.toml`, rename the interactive `setup.py` wizard so it
  stops shadowing packaging, decide on dead `utils.py`.
- [ ] **Day 8 — Docs:** consolidate the 7 overlapping guides, fix
  `INTEGRATION_GUIDE.md` (currently raw Python in a `.md`, unsafe Flask
  example), correct false claims in `REFINEMENT_SUMMARY.md`/`DEPLOYMENT.md`,
  document privacy/data flows (Google STT, wttr.in, raw-speech logging),
  add the missing `LICENSE` file the README references.
