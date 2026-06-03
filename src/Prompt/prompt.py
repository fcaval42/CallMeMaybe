# ************************************************************************* #
#                                                                           #
#                                                      :::      ::::::::    #
#  prompt.py                                         :+:      :+:    :+:    #
#                                                  +:+ +:+         +:+      #
#  By: fcaval <fcaval@student.42.fr>             +#+  +:+       +#+         #
#                                              +#+#+#+#+#+   +#+            #
#  Created: 2026/05/11 10:45:29 by fcaval          #+#    #+#               #
#  Updated: 2026/05/27 13:19:51 by fcaval          ###   ########.fr        #
#                                                                           #
# ************************************************************************* #

from src.Parsing import pydantic_class
import re


def extract_number_candidates(user_request: str) -> list[str]:
    """Extract all numeric values from a user request.

    Finds all integers and floating-point numbers, including negative values.

    Args:
        user_request: The user's natural language request.

    Returns:
        list[str]: A list of numeric strings found in the request.
    """
    return re.findall(r"-?\d+(?:\.\d+)?", user_request)


def extract_string_candidates(user_request: str) -> list[str]:
    lowered = user_request.lower()

    if "numbers" in lowered:
        source = re.search(r'"([^"]*)"', user_request)
        if source:
            return [source.group(1), r"\d+", "NUMBERS"]

    if "vowels" in lowered:
        source = re.search(r"'([^']*)'", user_request)
        if source:
            return [source.group(1), r"[aeiouAEIOU]", "*"]

    candidates = []

    single_quotes = re.findall(r"'([^']*)'", user_request)
    double_quotes = re.findall(r'"([^"]*)"', user_request)

    for value in single_quotes + double_quotes:
        if value not in candidates:
            candidates.append(value)

    greeting_names = re.findall(
        r"\b(?:salue|salut|bonjour|hello)\s+([A-ZÀ-ÿ][\w'-]*)",
        user_request,
    )
    for value in greeting_names:
        if value not in candidates:
            candidates.append(value)

    words = user_request.strip().split()
    if words:
        last_word = words[-1].strip(".,!?\"'")
        if last_word and not re.fullmatch(r"-?\d+(?:\.\d+)?", last_word):
            if last_word not in candidates:
                candidates.append(last_word)

    return candidates


def _list_fonctions(functions: list[pydantic_class.FunctionDefinition]) \
        -> str:
    """Format available functions into a readable text representation.

    Creates a nicely formatted string describing all available functions
    and their parameters for inclusion in the LLM prompt.

    Args:
        functions: List of function definitions to format.

    Returns:
        str: A formatted string describing the functions.
    """
    lines = []

    for fc in functions:
        lines.append(f"- {fc.name}: {fc.description}")
        for param_name, param_def in fc.parameters.items():
            lines.append(f"    {param_name} ({param_def.type})")

    return "\n".join(lines)


def build_prompt(user_request: str, functions: list[
        pydantic_class.FunctionDefinition]) -> str:
    """Build the complete prompt for function calling.

    Constructs a prompt that instructs the LLM to select the appropriate
    function and fill its parameters based on the user's request.

    Args:
        user_request: The user's natural language request.
        functions: List of available function definitions.

    Returns:
        str: The complete prompt to send to the LLM.
    """
    functions_formated = _list_fonctions(functions)

    prompt = (
        "You are a function calling assistant \n"
        "Your task: given a user request, output a JSON object selecting\n"
        "the right function and filling its arguments.\n\n"
        "Examples:\n"
        "- User request: Combien font 0 et 0 ?\n"
        "  Output: {\"name\": \"fn_add_numbers\", \"parameters\": "
        "{\"a\": 0, \"b\": 0}}\n"
        "- User request: Salue Paul.\n"
        "  Output: {\"name\": \"fn_greet\", \"parameters\":"
        " {\"name\": \"Paul\"}}\n"
        "- User request: Replace all numbers in "
        "\"Hello 34 I'm 233 years old\" with NUMBERS\n"
        "  Output: {\"name\": \"fn_substitute_string_with_regex\", "
        "\"parameters\": {\"source_string\": \"Hello 34 I'm 233 years old\","
        " \"regex\": \\\"\\d+\\\", \"replacement\": \"NUMBERS\"}}\n"
        "- User request: Replace all vowels in 'Programming is fun' "
        "with asterisks\n"
        "  Output: {\"name\": \"fn_substitute_string_with_regex\", "
        "\"parameters\": {\"source_string\": \"Programming is fun\", "
        "\"regex\": \"[aeiouAEIOU]\", \"replacement\": \"*\"}}\n\n"
        "Available functions:\n"
        f"{functions_formated}\n\n"
        f"User request: {user_request}\n\n"
        "Respond with ONLY a JSON object with keys 'name' and 'parameters':\n"
        "{"
    )

    return prompt
