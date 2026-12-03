"""Entry point for `make run`. Wires the pipeline steps in order.

Steps are added one by one (see docs/mvp.md, Build section):
webhook -> context -> queries -> LLM call -> Slack -> run log.
"""

from zethus import __version__


def main() -> None:
    """Print status until the pipeline steps are built."""
    steps = [
        "webhook receiver",
        "context fetch",
        "live queries",
        "LLM call",
        "Slack post",
        "run log",
    ]
    print(f"zethus {__version__} — pipeline not wired yet.")
    print("Planned steps (docs/mvp.md):")
    for step in steps:
        print(f"  - {step}: not built")


if __name__ == "__main__":
    main()
