# Community curator operations

The curator turns public resource suggestions into reviewed, attributed README changes without putting a ChatGPT subscription credential in GitHub Actions.

## Architecture

1. A local Codex scheduled task reads `.codex/community-curator.md` every 15 minutes.
2. Codex performs the factual review and then the editorial review. It edits only an ignored candidate README.
3. The protected `.codex/run_curator.py` launcher verifies the deterministic curator before it validates both JSON documents and the proposed README.
4. Accepted issues become README-only PRs. Contributor PRs are reviewed exactly as submitted.
5. One private Telegram message is sent after both reviews. Only an exact-SHA, README-only PR with successful checks can be squash-merged from Telegram.
6. A deterministic LaunchAgent listens for Telegram callbacks. It does not invoke a model.

The bot token is stored in macOS Keychain under service `kais-learning-curator` and account `telegram-bot-token`. Review state and one-time callback nonces live in `~/Library/Application Support/Kais Learning Curator/state.sqlite3`.

No submission content or machine-specific curator state belongs in Git. `.gitignore` excludes `.curation/`, environment files, SQLite state and journals, local logs, and Telegram configuration exports. `audit-tracked-data` runs in CI and before every curation mutation; it fails closed if one of those paths is ever tracked.

## Prompt-injection boundary

Issue text, PR text and patches, linked-page metadata, and extracted page text are always untrusted. Before Codex sees them, the helper removes control, bidirectional, and zero-width characters; detects hidden HTML, role impersonation, instruction overrides, credential requests, tool directives, encoded payloads, and approval bypass language; and labels resource excerpts as tainted evidence.

Linked pages are retrieved without cookies or credentials, with a one-megabyte limit, bounded redirects, HTTP(S)-only destinations, DNS/IP screening, and a pinned public address for each request. Codex is forbidden from opening submission URLs through other tools. A detected indicator deterministically changes a would-be recommendation to manual review, suppresses PR creation, and removes the Telegram approval button. An unavailable or unsupported inspection becomes `needs_information`.

README validation separately scans newly added lines for injection indicators. The Telegram merge path repeats README validation against the reviewed SHA and current `main`, then re-fetches the resource and requires the reviewed content hash with no new security indicators. Model-generated review JSON cannot bypass these checks. These controls reduce indirect prompt-injection risk but do not claim that string detection can identify every future attack; the private Telegram decision remains the final trust boundary.

The protected launcher verifies the curator script hash before every command. Finalization also requires a clean Git checkout, exact canonical work-file paths, the unmodified leased item stored outside the model-writable workspace, and a base README that byte-matches live `main`. If any of those integrity checks fail, no PR or Telegram approval is created and the contribution is queued for recheck.

## Activation after the setup PR is merged

Run these steps from the canonical checkout on `/Volumes/MacMiniData`:

```shell
python3 .codex/run_curator.py configure-telegram
python3 .codex/run_curator.py install-listener
python3 .codex/run_curator.py doctor --require-activation
python3 .codex/run_curator.py test-telegram
python3 .codex/run_curator.py simulate-e2e
```

`configure-telegram` asks macOS Keychain to prompt for the BotFather token without placing it in command arguments or repository files. Send `/start` to the bot in a private chat when prompted. That exact Telegram user and chat become the only authorized approval identity.

`simulate-e2e` sends a production-shaped accepted issue with both review summaries, proposed README placement, attribution, and test-only approval buttons. It runs the same deterministic review gates and single-use callback checks, but its `simulation` source type is hard-blocked from every GitHub operation. The message and its final status both state that no issue, PR, branch, or merge was changed.

After the doctor passes, create the project-scoped Codex scheduled task with:

- Project: `kais-learning-resources`
- Cadence: every 15 minutes
- Execution: local checkout
- Prompt: `Read .codex/community-curator.md and execute one bounded curation cycle.`
- Notification policy: failed runs only; successful decisions arrive through Telegram

Keep the Mac powered on, the external volume mounted, and Codex running. Missed open issues and PRs are discovered on the next run.

## Verification

```shell
python3 -m unittest discover -s tests -v
python3 .codex/run_curator.py audit-tracked-data
python3 .codex/run_curator.py validate-readme --base README.md --candidate README.md
python3 .codex/run_curator.py doctor
```

The validation workflow repeats the unit tests and README structure check on GitHub without secrets.

## Disable or remove

Pause the Codex scheduled task first, then remove the callback listener:

```shell
python3 .codex/run_curator.py uninstall-listener
```

The uninstall command preserves Keychain credentials and review history. Delete those separately only when permanent removal is intended.
