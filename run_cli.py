#!/usr/bin/env python3
"""CLI runner for the Mastodon Follow Manager."""
import sys
from src.follow_manager.cli import cli


def main():
    """Main entry point."""
    # Pass all command line arguments to the CLI
    cli()


if __name__ == "__main__":
    main()