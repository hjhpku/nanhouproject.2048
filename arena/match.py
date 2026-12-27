"""Run Zero and the 2020 finalist in both seats for each sequence."""

from pathlib import Path

if not __package__:
    import shared  # Add the repository root for direct script execution.

from arena.contest import parser, run


def main():
    args = parser(__doc__).parse_args()
    run(args, Path(__file__))


if __name__ == "__main__":
    main()
