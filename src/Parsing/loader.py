# ************************************************************************* #
#                                                                           #
#                                                      :::      ::::::::    #
#  loader.py                                         :+:      :+:    :+:    #
#                                                  +:+ +:+         +:+      #
#  By: fcaval <fcaval@student.42.fr>             +#+  +:+       +#+         #
#                                              +#+#+#+#+#+   +#+            #
#  Created: 2026/05/07 15:36:57 by fcaval          #+#    #+#               #
#  Updated: 2026/05/27 13:21:25 by fcaval          ###   ########.fr        #
#                                                                           #
# ************************************************************************* #

from typing import Any
from pathlib import Path
from pydantic import ValidationError
from src.Parsing.pydantic_class import FunctionDefinition, InputPrompt
import json
import sys

ERROR = "\033[5m\033[31m[ERROR]\033[0m"


def _project_root() -> Path:
    """Get the absolute path to the project root directory.
        Returns:
        Path: The project root path (two levels above this file).
    """
    return Path(__file__).resolve().parents[2]


def resolve_input_path(path: Path) -> Path:
    """Resolve the input file path, checking multiple candidate locations.

    If the path is absolute, return it as-is. Otherwise, check current working
    directory, project root, and data/input directory in the project root.

    Args:
        path: The input path to resolve.

    Returns:
        Path: The resolved absolute path to the file.
    """
    if path.is_absolute():
        return path

    root = _project_root()
    candidates = [
        Path.cwd() / path,
        root / path,
    ]

    if not path.parts or path.parts[0] != "data":
        candidates.append(root / "data" / "input" / path)

    for candidate in candidates:
        if candidate.exists():
            return candidate

    return path


def _read_json_file(path: Path) -> Any:
    """Read and parse a JSON file.

    Args:
        path: Path to the JSON file to read.

    Returns:
        Any: The parsed JSON content.

    Raises:
        SystemExit: If the file is not found or contains invalid JSON.
    """
    path = resolve_input_path(path)

    try:
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError as e:
        print(ERROR, f": File not found - {e}")
        sys.exit()
    except ValueError as e:
        print(ERROR, f": invalid JSON - {e}")
        sys.exit()


def load_input_prompts(path: Path) -> Any:
    """Load and validate input prompts from a JSON file.

    Reads a JSON file containing a list of prompt objects and validates
    them against the InputPrompt Pydantic model.

    Args:
        path: Path to the JSON file containing prompts.

    Returns:
        Any: A list of validated InputPrompt objects.

    Raises:
        SystemExit: If validation fails or the file is empty.
    """
    raw = _read_json_file(path)

    if not isinstance(raw, list):
        print(ERROR, ": The JSON file must be a list, "
              f"we have: '{type(raw).__name__}'")
        sys.exit()

    prompts = []
    for prompt in raw:
        try:
            prompt_validate = InputPrompt(**prompt)
            prompts.append(prompt_validate)
        except ValidationError as e:
            print(ERROR, ": In prompt, the dictionaries are not "
                  f"implemented properly - {e.errors}")
            sys.exit()

    if not prompts:
        print(ERROR, f": {path} is empty")
        sys.exit()

    return prompts


def load_function_definitions(path: Path) -> list[FunctionDefinition]:
    """Load and validate function definitions from a JSON file.

    Reads a JSON file containing a list of function definition objects and
    validates them against the FunctionDefinition Pydantic model.

    Args:
        path: Path to the JSON file containing function definitions.

    Returns:
        list[FunctionDefinition]: A list of validated FunctionDefinition
        objects.

    Raises:
        SystemExit: If validation fails or the file is empty.
    """
    raw = _read_json_file(path)

    if not isinstance(raw, list):
        print(ERROR, ": The JSON file must be a list, "
              f"we have: '{type(raw).__name__}'")
        sys.exit()

    definitions = []
    for dico in raw:
        try:
            dico_validate = FunctionDefinition(**dico)
            definitions.append(dico_validate)
        except ValidationError as e:
            print(ERROR, ": In Definition, the dictionaries are not "
                  f"implemented properly - {e.errors}")
            sys.exit()

    if not definitions:
        print(ERROR, f": {path} is empty")
        sys.exit()

    return definitions
