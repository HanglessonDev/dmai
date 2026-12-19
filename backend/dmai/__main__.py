"""Ponto de entrada: reúne os módulos do dmai como subcomandos."""

import argparse

from dmai import adventure, cleaning

COMMANDS = {
    "extract": (adventure, "extrai o texto de um PDF de aventura"),
    "clean": (cleaning, "limpeza mecânica do texto extraído"),
}


def main() -> int:
    parser = argparse.ArgumentParser(description="dmai: mestre de RPG com IA")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command_name, (module, help_text) in COMMANDS.items():
        subparser = subparsers.add_parser(command_name, help=help_text)
        module.add_arguments(subparser)
        subparser.set_defaults(run=module.run)
    args = parser.parse_args()
    return args.run(args)


if __name__ == "__main__":
    raise SystemExit(main())
