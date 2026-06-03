# ************************************************************************* #
#                                                                           #
#                                                      :::      ::::::::    #
#  main.py                                           :+:      :+:    :+:    #
#                                                  +:+ +:+         +:+      #
#  By: fcaval <fcaval@student.42.fr>             +#+  +:+       +#+         #
#                                              +#+#+#+#+#+   +#+            #
#  Created: 2026/05/07 13:59:13 by fcaval          #+#    #+#               #
#  Updated: 2026/05/27 13:20:57 by fcaval          ###   ########.fr        #
#                                                                           #
# ************************************************************************* #

from pathlib import Path
import argparse
from src.Parsing import loader
from src.Pipeline.pipeline import run_pipeline

INFO = "\033[5m\033[36m[INFO]\033[0m"
ERROR = "\033[5m\033[31m[ERROR]\033[0m"


DEFAULT_FUNCTIONS_PATH = Path("data/input/functions_definition.json")
DEFAULT_INPUT_PATH = Path("data/input/function_calling_tests.json")
DEFAULT_OUTPUT_PATH = Path("data/output/function_calling_results.json")


def _parse_args() -> argparse.Namespace:
    """Parse command-line arguments.

    Returns the parsed arguments including paths to function definitions,
    input prompts, and output file.

    Returns:
        argparse.Namespace: An object containing the parsed arguments with
            attributes: functions_definition, input, and output.
    """
    parser = argparse.ArgumentParser(
        description="call me maybe - function calling with constrained "
        "decoding."
    )

    parser.add_argument(
        "--functions_definition",
        type=Path,
        default=DEFAULT_FUNCTIONS_PATH,
        help="Path to the JSON file containing the functions "
        f"(default: {DEFAULT_FUNCTIONS_PATH})",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT_PATH,
        help="¨Path to the JSON file containing the prompts "
        f"(default: {DEFAULT_INPUT_PATH})",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help=f"Output file path (default: {DEFAULT_OUTPUT_PATH})",
    )

    return parser.parse_args()


def main() -> None:
    """Main entry point for the CallMeMaybe function calling pipeline.

    Orchestrates the entire workflow including:
    - Parsing command-line arguments
    - Loading function definitions from JSON
    - Loading input prompts from JSON
    - Running the constrained decoding pipeline

    Raises:
        SystemExit: If required files are missing or invalid.
    """
    print("\n")
    print("Before you came into my life, I missed you so bad".center(79, " "))
    print("And you should know that".center(79, " "))
    print("So call me maybe".center(79, " "))

    args = _parse_args()

# ── Chargement des fonctions ────────────────────────────────────────────────

    functions = loader.load_function_definitions(args.functions_definition)

# ── Chargement des inputs ───────────────────────────────────────────────────

    prompts = loader.load_input_prompts(args.input)

# ── Direction vers la boucle ────────────────────────────────────────────────

    run_pipeline(functions, prompts, args.output)


if __name__ == "__main__":
    main()
