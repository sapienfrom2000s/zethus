"""Entry point for `just run`. Wires the pipeline steps in order.

Steps are added one by one (see docs/mvp.md, Build section):
webhook -> context -> queries -> LLM call -> Slack -> job table.
"""

from zethus import __version__


def main() -> None:
    """Print status until the pipeline steps are built."""
    steps = [
        "webhook receiver: built (runs in just serve)",
        "context fetch: not built",
        "live queries: not built",
        "LLM call: not built",
        "Slack post: not built",
        "job table: not built",
    ]
    print(f"zethus {__version__} — pipeline not wired yet.")
    print("Planned steps (docs/mvp.md):")
    for step in steps:
        print(f"  - {step}")


if __name__ == "__main__":
    main()
