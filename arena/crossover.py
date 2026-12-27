"""Run the old-to-Zero handoff at rounds 151 and 251, against both frozen players."""

from pathlib import Path

if not __package__:
    import shared  # Add the repository root for direct script execution.

from arena.contest import parser, run


def main():
    args = parser(__doc__).parse_args()
    run(args, Path(__file__), crossover=True)


if __name__ == "__main__":
    main()
