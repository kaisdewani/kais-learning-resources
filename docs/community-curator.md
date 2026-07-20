# Community curator operations

The curator turns public resource suggestions into reviewed, attributed README changes without putting a ChatGPT subscription credential in GitHub Actions.

## Architecture

1. A local Codex scheduled task reads `.codex/community-curator.md` every 15 minutes.
2. Codex performs the factual review and then the editorial review. It edits only an ignored candidate README.
3. `scripts/community_curator.py` validates both JSON documents and the proposed README.
4. Accepted issues become README-only PRs. Contributor PRs are reviewed exactly as submitted.
5. One private Telegram message is sent after both reviews. Only an exact-SHA, README-only PR with successful checks can be squash-merged from Telegram.
6. A deterministic LaunchAgent listens for Telegram callbacks. It does not invoke a model.

The bot token is stored in macOS Keychain under service `kais-learning-curator` and account `telegram-bot-token`. Review state and one-time callback nonces live in `~/Library/Application Support/Kais Learning Curator/state.sqlite3`.

## Activation after the setup PR is merged

Run these steps from the canonical checkout on `/Volumes/MacMiniData`:

```shell
python3 scripts/community_curator.py configure-telegram
python3 scripts/community_curator.py install-listener
python3 scripts/community_curator.py doctor --require-activation
python3 scripts/community_curator.py test-telegram
```

`configure-telegram` asks macOS Keychain to prompt for the BotFather token without placing it in command arguments or repository files. Send `/start` to the bot in a private chat when prompted. That exact Telegram user and chat become the only authorized approval identity.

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
python3 scripts/community_curator.py validate-readme --base README.md --candidate README.md
python3 scripts/community_curator.py doctor
```

The validation workflow repeats the unit tests and README structure check on GitHub without secrets.

## Disable or remove

Pause the Codex scheduled task first, then remove the callback listener:

```shell
python3 scripts/community_curator.py uninstall-listener
```

The uninstall command preserves Keychain credentials and review history. Delete those separately only when permanent removal is intended.
