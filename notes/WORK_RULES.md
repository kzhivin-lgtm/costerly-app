# Costerly AI Work Rules

These are operating rules for changing the project without repeating avoidable mistakes.

## Task Lifecycle and Records

Owner decision, 29 November 2026. Maintain three distinct records:

- `notes/TODO.md` is the single unfinished-task backlog. Group by product area;
  record outcome, status, priority, source (owner request or agent proposal),
  existing work number and relevant dependency/acceptance criteria.
- Keep the nearest owner-selected plan inside that same ToDo. Pending priority
  is not approval; an agent recommendation is not a selected task. Deferred work
  is not reactivated without its trigger or an owner decision.
- When the specified outcome is verified and accepted where required, move it
  from ToDo to `notes/DONE_LOG.md`, with date, release/work reference, result,
  verification and evidence. Do not leave a second active copy in ToDo.
- Work completed directly in conversation may go straight to Done, without
  inventing a prior ToDo entry. Record the actual completed outcome.
- If implementation is verified but a separate manual acceptance is outstanding,
  state that limit in Done and keep the specific acceptance task open in ToDo.
  Neither publication nor code alone proves the whole task accepted.
- Every runtime publication updates `notes/RELEASE_HISTORY.md`: exact version,
  date, published SHA, user-visible change, checks and acceptance limits, linked
  to its detailed release receipt. Do not copy that journal into README/handoff.
- Preserve assigned work numbers and original evidence. Merge only duplicates
  with the same outcome. Cancelled/rejected options stay in historical records,
  outside the actionable queue. Unknown old acceptance stays explicitly unknown.
- README, Project Map and handoff point to these authoritative records. Detailed
  specifications/releases may retain dated scope, but must not become competing
  current backlogs. Documentation-only maintenance does not bump deploy versions.

## Debugging Rule

When something breaks, first identify the source of the behavior.

Do:
- compare what changed before and after the regression;
- find the function, state flag, CSS rule, or integration that creates the behavior;
- explain the source in plain language before applying a fix;
- fix the source when possible.

Avoid:
- masking symptoms before understanding the cause;
- adding CSS overlays or extra guards as the first reaction;
- changing unrelated layout, footer, or theme code while the issue is elsewhere.

Short version: source first, symptom second.

## UI Scenario Contract Rule

Before changing the layout or interaction behavior of any screen, write the
complete user-visible scenario matrix and agree it with the product owner. This
is a required design input, not a test document created after implementation.

The matrix must cover:
- initial, empty, partially completed, valid, and invalid input combinations;
- local validation, field highlighting, message placement, dismissal, and
  recovery after editing;
- press, loading, success, expected rejection, provider failure, timeout, and
  retry states for every action;
- Enter, keyboard focus, visibility controls, double click, refresh, back, and
  narrow/mobile behavior when applicable;
- navigation after success and failure, including the state shown on the next
  screen;
- protected behavior that the revision must not change.

After approval, give every meaningful row either an automated regression test
or an explicit production acceptance step. If a new scenario appears during
testing, update and re-agree the matrix before stacking another patch. A passing
test suite does not replace the production pass through the agreed matrix.

Short version: enumerate, agree, implement, test, and accept the same matrix.

## Real Interaction Rule

No product element may be decorative if it implies interaction or database state changes.

Do:
- use real Streamlit/application controls for editable values, actions, approvals, ignores, and navigation;
- persist user edits to the intended state layer or database before downstream flows rely on them;
- clearly explain any temporary non-functional placeholder before adding it.

Avoid:
- rendering fake inputs, fake buttons, or fake toggles for anything the user expects to change;
- replacing implemented functionality with visual imitation to solve a layout or transition problem;
- using decorative HTML controls as a workaround without explicit user approval.

Short version: if it looks editable or actionable, it must actually work.

## Dependency Reuse Rule

If the project already has a suitable dependency, or a mature open implementation exists on GitHub/npm/PyPI, prefer using it directly instead of rebuilding the same behavior from scratch.

Do:
- check existing project dependencies and local helpers before writing custom implementations;
- consider mature open-source libraries for established UI behavior, parsing, exports, rules engines, math, and integrations;
- before adding a new dependency, briefly check maintenance, license, package size, and compatibility with the project.

Avoid:
- hand-rolling established behavior when a supported library fits the job;
- adding a dependency without checking whether the project already has an equivalent tool;
- choosing a library only because it is convenient if its license, bundle/runtime cost, or maintenance status is unclear.

Short version: reuse mature tools first, but verify fit before adding dependencies.

## Streamlit Transition Rule

Screen-to-screen overlays must account for Streamlit keeping old DOM alive during reruns.

Do:
- replace stale browser event handlers on every rendered screen;
- let the newly rendered current-screen marker clear the overlay after a short stable delay;
- prepare slow data before rendering the new screen header when possible.

Avoid:
- relying on one-time `window` flags for click handlers that must survive repeated navigation;
- using target-screen markers inside the old DOM as proof that the new screen is ready;
- rendering a new header before the data needed for that screen is available.

Short version: repeated navigation must reinstall guards and clear from the current screen.

## Accepted Interaction Preservation Rule

When an interaction has been accepted, preserve its visible behavior unless the
user explicitly approves a replacement. A bug fix must reuse the established
component and feedback path before introducing a new overlay, screen, message,
or interaction pattern.

For Sign in specifically, keep the Auth screen visible after submit, show the
existing in-button loading state, and replace the screen only when the target
route is ready. Do not put Sign in behind the outer Cloudflare transition mask.

Short version: fix accepted behavior in place, do not redesign it implicitly.

## Streamlit Navigation Run Rule

A Streamlit widget click already starts a script rerun. Screen navigation from
a button must set the destination in `on_click` through `state.session.set_screen`
before that rerun renders. Do not render the old screen, inspect a returned
button action, change `session_state.screen`, and call another `st.rerun()`.

Every screen transition must report exactly one correlated `app-ready` run in
production. Tests must cover both directions of a reversible transition. The
source regression test must remain project-wide rather than allowlisting known
violations.

Short version: one navigation click, one callback-safe screen change, one run.

## Deployment Naming Rule

Owner instruction, 18 November 2026: begin every new runtime deployment's
human-readable title with the current version, then a colon and a concrete
description of the change, for example `V1.3.4: share the object preview across
Detection and Calculation`. Apply this to commit/release titles used by the
deployment service. The technical build marker remains a separate identifier.
Do not rewrite published history just to rename an older deployment. A
documentation-only handoff does not allocate a new runtime version.

Owner clarification30November2026: every new runtime deployment advances the
public release number, including a rollback of product behavior. The return
from V4.6 to the V4.5 interface is published as V4.7. Distinguish the new public
release from the behavior/source baseline; preserve published history.

## Deployed Build Coherence Rule

Cloudflare and Streamlit deploy independently, so equality in Git does not
prove equality in an open browser. Every `app-ready` message must carry the
server build. The wrapper compares that value with its own build, records a
build-mismatch event, and may perform only one session-guarded top-level reload
for a mismatched pair. A mismatch invalidates performance and visual acceptance
for that trace.

Short version: measure and accept only matching wrapper and server builds.

## Production-Only Interaction Verification Rule

Costerly AI UI and interaction acceptance is performed only on production. Do not
ask the user to validate a localhost or direct Streamlit URL, because it does not
exercise the deployed Cloudflare wrapper and is not the accepted test surface.

Required sequence:
- implement the smallest scoped change;
- run automated tests and syntax checks;
- create a backup, commit, and push the candidate;
- confirm matching Cloudflare and Streamlit build versions;
- ask the user to verify the requested behavior and protected surrounding flow
  on `app.costerly.ai`;
- establish a checkpoint only after explicit production acceptance.

Automated tests, compilation, and code inspection do not replace production
browser verification for interactive behavior. A pushed candidate is not an
accepted checkpoint until the production cycle passes.

Short version: deploy a tested candidate, accept it only on production.

## Backup Rule

Before a commit, create a local backup archive in `backups/`.

Do:
- create the backup before `git commit`;
- create backups only with `.venv/bin/python tools/create_backup.py VERSION SLUG`;
- let the backup helper validate exclusions and archive size before accepting the backup;
- keep backup archives local only because `backups/` is ignored by git;
- do not ask the user conversationally before routine backup creation; only use a tool approval request if sandbox permissions require it.

Avoid:
- hand-writing `zip -r` backup commands;
- accepting a backup that has not passed helper validation;
- deleting and recreating an invalid backup without explaining the validation failure.

Short version: backup first, helper only, validation required.

## Production Observability Rule

Every new production workflow must ship with diagnostic boundaries in the same
change. Instrument the earliest useful start, meaningful dependency waits,
completion, and failure. Reuse the shared runtime event contract and correlation
IDs instead of creating feature-specific log formats.

For an important interactive journey, use a minimal marker sequence that can
separate: action accepted, pending feedback visible, material server work or
dependency wait, durable success or failure, and result rendered. Carry one
action correlation ID across the sequence. Add a boundary only when it answers
a real latency, correctness, or recovery question. Do not instrument ordinary
renders or add requests, reruns, polls, or visible UI solely to collect a
marker.

Do:
- emit start, completion, and error events for user-visible actions and external calls;
- include durations and bounded technical metadata needed to distinguish causes;
- preserve `trace_id`, `session_id`, and `run_id` through reruns and transitions;
- keep browser and server telemetry asynchronous and best-effort;
- verify persisted production rows as part of feature acceptance.

Avoid:
- adding visible debug panels, spinners, or layout changes only for telemetry;
- logging tokens, secrets, passwords, emails, file names, uploaded content,
  prompts, OCR output, or exception messages;
- blocking product work on a telemetry request or retry;
- treating local console output as proof that production telemetry was stored.

Short version: observable by default, correlated, private, and never UI-blocking.

V2.9 deployment identity, 19 November 2026: the technical BUILD_VERSION in Core
and wrapper includes a new UTC -bYYYYMMDDhhmmss- stamp for each runtime release.
The browser reacts once to a newer Core announcement over its existing
connection, not a periodic HTTP check. Keep the stamp synchronized with the
human V<version> release title. Persist any rotated auth session before ready
announces the new build; browser data retention alone is not login acceptance.
