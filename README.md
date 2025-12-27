# Mastodon Follow Manager

A small Mastodon "Follow Manager" CLI app using Python

## Features

1. Connect using instance URL + access token from env, config file, or interactive login. Uses a Mastodon client library. Handles rate limits.

2. **Engagement follow:**
   * Find everyone who has *ever* liked, boosted, or replied to any of my posts.
   * If they follow **< 5000 accounts** and I'm not following them → follow.
   * If follow requires approval → send request and **store locally** (SQLite) so we don't resend if later refused.

3. **Clean up who I follow:**
   * For every account I follow:
     * If they follow **> 5000 accounts** → add to "to-unfollow" list.
     * If they **don't follow me**:
       * Check interaction history:
         * If neither of us has ever interacted with each other → unfollow.
         * If there *was* interaction but last one > 3 months ago → unfollow.
         * Otherwise keep following.

## Stack

* `python` 3.8+
* `uv` for all package management
* `pyproject.toml` to store project config
* `poe the poet` for all command exec via `uv run poe` and scripts in `pyproject.toml`
* `pytest-bdd` for all tests

## Style Guide

* No defensive code, fail organically and preserve tracebacks

## Installation

1. Make sure you have `uv` installed:
   ```bash
   pip install uv
   ```

2. Install project dependencies:
   ```bash
   uv sync
   ```

## Authentication

The application provides multiple ways to authenticate with your Mastodon account:

### Interactive Login (Recommended)
```bash
uv run poe login
```
This will prompt you to enter your instance URL and access token securely.

### Environment Variables
Create a `.env` file in the project root with your Mastodon credentials:
```env
MASTODON_INSTANCE_URL=https://your-instance.com
MASTODON_ACCESS_TOKEN=your_access_token_here
```

Or set the environment variables directly in your shell:
```bash
export MASTODON_INSTANCE_URL=https://your-instance.com
export MASTODON_ACCESS_TOKEN=your_access_token_here
```

### Logout
To clear stored credentials:
```bash
uv run poe logout
```

## Usage

### CLI Commands

The application provides several commands to manage your follows:

1. **Login** - Authenticate with your Mastodon account:
   ```bash
   uv run poe login
   ```

2. **Engagement Follow** - Find and follow users who have engaged with your posts:
   ```bash
   uv run poe engage
   ```

   To see what would be followed without actually following (dry run):
   ```bash
   uv run poe engage --dry-run
   ```

   To skip confirmation prompts and proceed automatically:
   ```bash
   uv run poe engage --force
   ```

3. **Cleanup** - Clean up who you follow based on specified criteria:
   ```bash
   uv run poe cleanup
   ```

   To see what would be unfollowed without actually unfollowing (dry run):
   ```bash
   uv run poe cleanup --dry-run
   ```

   To skip confirmation prompts and proceed automatically:
   ```bash
   uv run poe cleanup --force
   ```

4. **Status** - Show current status and statistics:
   ```bash
   uv run poe status
   ```

5. **Logout** - Clear stored credentials:
   ```bash
   uv run poe logout
   ```

### Interactive Mode

All follow and unfollow actions require confirmation by default. The application will show details about each user and ask for confirmation before proceeding. You can use the `--force` flag to bypass these prompts.

### Alternative Usage

You can also run the CLI directly with Python:

```bash
python -m src.follow_manager.cli --help
```

Or use the installed command if you install in development mode:

```bash
pip install -e .
follow-manager --help
```

## Development

### Running Tests

Run all tests:
```bash
uv run poe test
```

Run BDD tests specifically:
```bash
uv run poe test-bdd
```

Run linting:
```bash
uv run poe lint
```

Format code:
```bash
uv run poe format
```

Type check:
```bash
uv run poe type-check
```

### Project Structure

```
src/follow_manager/
├── __init__.py           # Package initialization
├── mastodon_client.py    # Mastodon API client with rate limit handling
├── storage.py            # SQLite storage for follow requests and interactions
├── engagement_follow_logic.py  # Logic for engagement-based following
├── cleanup_logic.py      # Logic for cleaning up follows
└── cli.py                # Command-line interface
tests/
├── conftest.py           # Pytest configuration
├── features/             # BDD feature files
├── steps/                # BDD step definitions
├── test_storage.py       # Unit tests for storage
└── test_mastodon_client.py  # Unit tests for Mastodon client
```

## Storage

The application uses an SQLite database (`follow_manager.db`) to store:
- Follow requests that require approval
- Interaction history between users (including likes, boosts, and replies)
- Follow/unfollow action history

The database is created automatically in the current working directory when the application runs.

Credentials are stored securely in `~/.mastodon_follow_manager/config.json` after successful login.

