# ************************************************************************* #
#                                                                           #
#                                                      :::      ::::::::    #
#  constrained.py                                    :+:      :+:    :+:    #
#                                                  +:+ +:+         +:+      #
#  By: fcaval <fcaval@student.42.fr>             +#+  +:+       +#+         #
#                                              +#+#+#+#+#+   +#+            #
#  Created: 2026/05/19 10:54:59 by fcaval          #+#    #+#               #
#  Updated: 2026/05/27 13:21:12 by fcaval          ###   ########.fr        #
#                                                                           #
# ************************************************************************* #

from src.Constrained.state import State
from typing import Any
import numpy as np
import math
import json
import time
from src.Pipeline.vocabulary import Vocabulary
from src.Parsing.pydantic_class import FunctionDefinition
from collections import defaultdict


class ConstrainedDecoder:
    """Implements constrained decoding for function calling with an LLM.

    Uses a state machine to ensure generated JSON follows the correct format
    for function calls while allowing the LLM to choose function names and
    parameters. Maintains validity constraints at each decoding step.

    Attributes:
        model: The LLM model instance for generating logits.
        vocab: The vocabulary mapping tokens to IDs.
        functions: List of available function definitions.
        max_tokens: Maximum number of tokens to generate.
        functions_name: Dictionary mapping function names to definitions.
        cleaned_vocab_items: List of (token, cleaned_token, token_id) tuples.
        fixed_ids: Precomputed token IDs for fixed JSON characters.
    """

    def __init__(self, model: Any, vocab: Vocabulary, functions: list[
            FunctionDefinition], max_tokens: int = 100) -> None:
        """Initialize the ConstrainedDecoder.

        Args:
            model: The LLM model instance providing logits.
            vocab: The Vocabulary instance for token-ID mapping.
            functions: List of FunctionDefinition objects that can be called.
            max_tokens: Maximum tokens to generate (default: 100).
        """
        self.model = model
        self.vocab = vocab
        self.functions = functions
        self.max_tokens = max_tokens

        self.functions_name = {function.name:
                               function for function in functions}
        self.cleaned_vocab_items = [
            (token, self._clean_token(token), token_id)
            for token, token_id in self.vocab.token_to_id.items()
        ]

        self._clean_to_ids: dict[str, list[int]] = defaultdict(list)
        for _, clean, token_id in self.cleaned_vocab_items:
            if clean:
                self._clean_to_ids[clean].append(token_id)

        self._name_token_ids = [
            (clean, token_id)
            for _, clean, token_id in self.cleaned_vocab_items if clean
        ]

        self._function_names = [f.name for f in self.functions]
        self.fixed_ids = self._add_fixed_ids()

# ── Pré_calcul des ids des tokens fixes ─────────────────────────────────────

    def _add_fixed_ids(self) -> dict[str, list[int]]:
        """Precompute and cache token IDs for fixed JSON structural elements.
        Returns:
            dict[str, list[int]]: Dictionary mapping JSON tokens to their
            valid IDs.
        """
        fixed = ["{", "}", ":", ",", "name", "parameters"]
        return {token: list(self._clean_to_ids.get(token, []))
                for token in fixed}

# ── Nettoie token en supprimant caractères spéciaux ─────────────────────────

    def _clean_token(self, token: str) -> str:
        """Remove tokenizer-specific prefix characters from a token.

        Removes Ġ (space indicator in some tokenizers) and ▁ (BPE space).

        Args:
            token: The raw token string.

        Returns:
            str: The cleaned token without prefix characters.
        """
        return token.lstrip("Ġ").lstrip("▁")

# ── Trouve ids qui correspond à la cible ────────────────────────────────────

    def _add_ids(self, target: str) -> list[int]:
        """Get all token IDs that match a target string.

        Args:
            target: The target string to find tokens for.

        Returns:
            list[int]: List of token IDs matching the target.
        """
        return list(self._clean_to_ids.get(target, []))

# ── Retourne IDS tokens valides selon type ──────────────────────────────────

    def _value_ids(self, param_type: str, tmp: str = "",
                   string_candidates: list[str] | None = None,
                   number_candidates: list[str] | None = None) -> list[int]:
        """Get valid token IDs for completing a parameter value.

        Determines which tokens can validly continue a parameter value based on
        its type (boolean, string, number, integer) and existing content.

        Args:
            param_type: The JSON schema type of the parameter.
            tmp: The already-generated content for this value.
            string_candidates: Possible string values from user request.
            number_candidates: Possible numeric values from user request.

        Returns:
            list[int]: Token IDs that can validly continue this parameter.
        """
        ids = []

        for token, clean, token_id in self.cleaned_vocab_items:

            if param_type == "boolean":
                if clean in ("true", "false"):
                    ids.append(token_id)

            if param_type in ("number", "integer"):
                if number_candidates is None:
                    continue
                if clean == "":
                    continue
                candidate_value = tmp + clean
                for value in number_candidates:
                    if value.startswith(candidate_value):
                        ids.append(token_id)
                        break

            elif param_type == "string":
                if string_candidates is None:
                    continue
                clean_with_space = token.replace("Ġ", " ").replace("▁", " ")
                candidate_value = tmp + clean_with_space
                for value in string_candidates:
                    full_string = json.dumps(value)
                    if full_string.startswith(candidate_value):
                        ids.append(token_id)
                        break

        return ids

# ── Sélectionne meilleur token parmi IDS valides + -inf tokens invalides ────

    def _select_best_token(self, logits: np.ndarray[Any, Any], valid_ids: list[
            int]) -> int:
        """Select the token with highest logit among valid candidates.

        Masks invalid token logits to negative infinity and returns the ID
        of the token with the maximum logit value.

        Args:
            logits: Array of logit values from the model.
            valid_ids: List of token IDs that are valid at this step.

        Returns:
            int: The token ID with the highest logit among valid options.
        """
        arr = np.array(valid_ids)
        masked = np.full(len(logits), -math.inf)
        masked[arr] = logits[arr]
        return int(np.argmax(masked))

# ── Parse valeur accumulée dans le buffer selon son type ────────────────────

    def _parse_value(self, tmp: str, param_type: str,
                     number_candidates: list[str] |
                     None = None) -> tuple[Any, bool]:
        """Parse and validate a parameter value based on its type.

        Attempts to parse the accumulated buffer as the specified type,
        returning both the parsed value and a success flag.

        Args:
            tmp: The accumulated string to parse.
            param_type: The expected JSON type (boolean, integer,
            number, string).
            number_candidates: Valid numeric values (for validation).

        Returns:
            tuple[Any, bool]: The parsed value and success flag.
        """
        try:
            if param_type == "boolean":
                if tmp == "true":
                    return True, True
                if tmp == "false":
                    return False, True

            if param_type == "integer":
                if number_candidates is not None and tmp not\
                        in number_candidates:
                    return None, False
                return int(tmp), True

            if param_type == "number":
                if number_candidates is not None and\
                        tmp not in number_candidates:
                    return None, False
                return float(tmp), True

            if param_type == "string":
                return json.loads(tmp), True

        except (ValueError, json.JSONDecodeError):
            return None, False

        return None, False

# ── MAJ machine à état et accumule les infos après le choix du token ────────

    def _advance(self, state: State, token: str,
                 selected_function: FunctionDefinition | None,
                 current_param: str | None,
                 filled_params: dict[str, Any],
                 tmp: str,
                 name_tmp: str,
                 param_tmp: str,
                 number_candidates: list[str] | None = None) -> tuple[
                     State, FunctionDefinition | None, str | None,
                     dict[str, Any], str, str, str]:
        """Update the state machine based on the next generated token.

        Implements the deterministic transitions of the state machine for JSON
        structure and also accumulates data (function names, parameter values).

        Args:
            state: Current state of the machine.
            token: The next generated token.
            selected_function: The currently selected function (if any).
            current_param: The parameter being filled (if any).
            filled_params: Dictionary of already-filled parameters.
            tmp: Temporary buffer for accumulating values.
            name_tmp: Temporary buffer for accumulating function name.
            param_tmp: Temporary buffer for accumulating parameter name.
            number_candidates: Valid numeric values from the user request.

        Returns:
            tuple: New (state, selected_function, current_param, filled_params,
                   tmp, name_tmp, param_tmp).
        """
        clean = token.lstrip("Ġ").lstrip("▁")

        if state == State.START:
            return (State.AFTER_OPEN, selected_function, current_param,
                    filled_params, tmp, name_tmp, param_tmp)

        if state == State.AFTER_OPEN:
            return (State.AFTER_NAME_KEY, selected_function, current_param,
                    filled_params, tmp, name_tmp, param_tmp)

        if state == State.AFTER_NAME_KEY:
            return (State.AFTER_NAME_COLON, selected_function, current_param,
                    filled_params, tmp, name_tmp, param_tmp)

        if state == State.AFTER_NAME_COLON:
            name_tmp += clean

            candidates = [function for function in self.functions
                          if function.name.startswith(name_tmp)]

            if not candidates:
                raise ValueError("No function matches the "
                                 f"prefix: {name_tmp}")

            selected_function = self.functions_name.get(name_tmp)
            if selected_function is not None:
                return (State.AFTER_NAME_VALUE, selected_function,
                        current_param, filled_params, tmp, "", param_tmp)

            return (State.AFTER_NAME_COLON, selected_function, current_param,
                    filled_params, tmp, name_tmp, param_tmp)

        if state == State.AFTER_NAME_VALUE:
            return (State.AFTER_COMMA, selected_function, current_param,
                    filled_params, tmp, name_tmp, param_tmp)

        if state == State.AFTER_COMMA:
            return (State.AFTER_PARAMS_KEY, selected_function, current_param,
                    filled_params, tmp, name_tmp, param_tmp)

        if state == State.AFTER_PARAMS_KEY:
            return (State.AFTER_PARAMS_COLON, selected_function,
                    current_param, filled_params, tmp, name_tmp, param_tmp)

        if state == State.AFTER_PARAMS_COLON:
            return (State.IN_PARAMS, selected_function, current_param,
                    filled_params, tmp, name_tmp, param_tmp)

        if state == State.IN_PARAMS:
            if selected_function is None:
                raise ValueError("No selected function in IN_PARAMS")

            if clean == "}":
                return (State.AFTER_PARAM_CLOSE, selected_function,
                        current_param, filled_params, tmp, name_tmp,
                        param_tmp)

            param_tmp += clean

            params = [param_name for param_name in
                      selected_function.parameters
                      if param_name not in filled_params]

            for param_name in params:
                if param_name == param_tmp:
                    current_param = param_name
                    return (State.AFTER_PARAM_KEY, selected_function,
                            current_param, filled_params, tmp, name_tmp, "")

            return (State.IN_PARAMS, selected_function, current_param,
                    filled_params, tmp, name_tmp, param_tmp)

        if state == State.AFTER_PARAM_KEY:
            return (State.AFTER_PARAM_COLON, selected_function, current_param,
                    filled_params, "", name_tmp, param_tmp)

        if state == State.AFTER_PARAM_COLON:
            if selected_function is None or current_param is None:
                raise ValueError("Invalid state while filling in a parameter")

            param_type = selected_function.parameters[current_param].type
            if param_type == "string":
                clean_with_space = token.replace("Ġ", " ").replace("▁", " ")
                tmp += clean_with_space
            else:
                tmp += clean
            parsed_value, is_complete = self._parse_value(tmp, param_type,
                                                          number_candidates)

            if is_complete:
                filled_params[current_param] = parsed_value
                return (State.AFTER_PARAM_VALUE, selected_function,
                        current_param, filled_params, tmp, name_tmp,
                        param_tmp)

            return (State.AFTER_PARAM_COLON, selected_function, current_param,
                    filled_params, tmp, name_tmp, param_tmp)

        if state == State.AFTER_PARAM_VALUE:
            if clean == ",":
                return (State.IN_PARAMS, selected_function, None,
                        filled_params, "", name_tmp, param_tmp)
            return (State.AFTER_PARAM_CLOSE, selected_function, current_param,
                    filled_params, "", name_tmp, param_tmp)

        if state == State.AFTER_PARAM_CLOSE:
            return (State.DONE, selected_function, None, filled_params, "",
                    name_tmp, param_tmp)

        return state, selected_function, None, filled_params, tmp, name_tmp, \
            param_tmp

# ── En fonction de l'état la machine, détermine quels tokens autorisés ──────

    def _add_valid_ids(self, state: State, select_function:
                       FunctionDefinition | None, current_param: str | None,
                       filled_params: dict[str, Any],
                       name_tmp: str, param_tmp: str, tmp: str,
                       string_candidates: list[str],
                       number_candidates: list[str]) -> list[int]:
        """Determine valid token IDs for the current state.

        Based on the current parsing state and context, returns the list of
        token IDs that can be generated next while maintaining JSON validity.

        Args:
            state: Current state of the state machine.
            select_function: The currently selected function (if any).
            current_param: The parameter being filled (if any).
            filled_params: Already-filled parameter dictionary.
            name_tmp: Partial function name accumulated so far.
            param_tmp: Partial parameter name accumulated so far.
            tmp: Partial parameter value accumulated so far.
            string_candidates: Valid string values from user request.
            number_candidates: Valid numeric values from user request.

        Returns:
            list[int]: Token IDs valid at this state.
        """
        if state == State.START:
            return self.fixed_ids["{"]

        if state == State.AFTER_OPEN:
            return self.fixed_ids["name"]

        if state == State.AFTER_NAME_KEY:
            return self.fixed_ids[":"]

        if state == State.AFTER_NAME_COLON:
            ids = []
            for clean, token_id in self._name_token_ids:
                candidate = name_tmp + clean
                if any(fn.startswith(candidate)
                       for fn in self._function_names):
                    ids.append(token_id)
            return ids

        if state == State.AFTER_NAME_VALUE:
            return self.fixed_ids[","]

        if state == State.AFTER_COMMA:
            return self.fixed_ids["parameters"]

        if state == State.AFTER_PARAMS_KEY:
            return self.fixed_ids[":"]

        if state == State.AFTER_PARAMS_COLON:
            return self.fixed_ids["{"]

        if state == State.IN_PARAMS:
            if select_function is None:
                return []

            params = [param_name for param_name in select_function.parameters
                      if param_name not in filled_params]
            if not params:
                return self.fixed_ids["}"]

            ids = []
            for clean, token_id in self._name_token_ids:
                whynot = param_tmp + clean
                for param_name in params:
                    if param_name.startswith(whynot):
                        ids.append(token_id)
                        break
            return ids

        if state == State.AFTER_PARAM_KEY:
            return self.fixed_ids[":"]

        if state == State.AFTER_PARAM_COLON:
            if select_function is None or current_param is None:
                return []
            param_type = select_function.parameters[current_param].type
            return self._value_ids(param_type, tmp, string_candidates,
                                   number_candidates)

        if state == State.AFTER_PARAM_VALUE:
            if select_function is None:
                return []
            params = [param_name for param_name in select_function.parameters
                      if param_name not in filled_params]
            if params:
                return self.fixed_ids[","]
            return self.fixed_ids["}"]

        if state == State.AFTER_PARAM_CLOSE:
            return self.fixed_ids["}"]

        return []

# ── États déterministes : on pousse le token sans appeler le modèle ──────────

    def _is_deterministic(self, state: State, select_function:
                          FunctionDefinition | None,
                          filled_params: dict[str, Any]) -> bool:
        """Check if the current state transition is deterministic.

        Some states always transition to a single next state regardless of
        LLM logits, so we can skip calling the model for those states.

        Args:
            state: Current state of the state machine.
            select_function: The currently selected function (if any).
            filled_params: Already-filled parameters.

        Returns:
            bool: True if the transition is deterministic (no LLM call needed).
        """
        deterministic = {
            State.START, State.AFTER_OPEN, State.AFTER_NAME_KEY,
            State.AFTER_NAME_VALUE, State.AFTER_COMMA, State.AFTER_PARAMS_KEY,
            State.AFTER_PARAMS_COLON, State.AFTER_PARAM_KEY,
            State.AFTER_PARAM_CLOSE,
        }
        if state in deterministic:
            return True
        # AFTER_PARAM_VALUE : déterministe car on sait s'il reste des params
        if state == State.AFTER_PARAM_VALUE and select_function is not None:
            return True
        # IN_PARAMS : déterministe quand il n'y a plus de params (→ "}")
        if state == State.IN_PARAMS and select_function is not None:
            params = [p for p in select_function.parameters
                      if p not in filled_params]
            if not params:
                return True
        return False

# ── Entrée du code et de la classe ──────────────────────────────────────────

    def generate(self, base_ids: list[int],
                 string_candidates: list[str],
                 number_candidates: list[str]) -> dict[str, Any]:

        generated_ids: list[int] = []

        state = State.START
        select_function: FunctionDefinition | None = None
        current_param: str | None = None
        filled_params: dict[str, Any] = {}
        param_tmp = ""
        name_tmp = ""
        tmp = ""

        start_time = time.time()
        print("\u001b[1m\u001b[34m▶ Constrained decoding started\u001b[0m")

        logits = np.array(
            self.model.get_logits_from_input_ids(base_ids + generated_ids)
        )

        for _ in range(self.max_tokens):

            valid_ids = self._add_valid_ids(state, select_function,
                                            current_param, filled_params,
                                            name_tmp, param_tmp, tmp,
                                            string_candidates,
                                            number_candidates)
            if not valid_ids:
                raise ValueError("No valid token for the "
                                 f"state {state.name}")

            # Appel LLM uniquement si l'état n'est pas déterministe
            if not self._is_deterministic(state, select_function,
                                          filled_params):
                logits = np.array(
                    self.model.get_logits_from_input_ids(
                        base_ids + generated_ids)
                )

            next_id = self._select_best_token(logits, valid_ids)
            generated_ids.append(next_id)

            print("\u001b[97m.\u001b[0m", end="", flush=True)

            next_token = self.vocab.id_to_token[next_id]

            state, select_function, current_param, filled_params, tmp, \
                name_tmp, param_tmp = self._advance(state, next_token,
                                                    select_function,
                                                    current_param,
                                                    filled_params,
                                                    tmp,
                                                    name_tmp,
                                                    param_tmp,
                                                    number_candidates)

            if state == State.AFTER_NAME_VALUE and select_function is \
                    not None:
                print(f"\n\u001b[1m\u001b[35m✔ Selected function:"
                      f"\u001b[0m {select_function.name}")

            if state == State.DONE:
                break

        if state != State.DONE:
            raise ValueError("Incomplete generation")

        if select_function is None:
            raise ValueError("No function selected")

        duration = time.time() - start_time
        print(f"\n\u001b[1m\u001b[32m✅ Processed promptly — duration: "
              f"{duration:.2f}s\u001b[0m")

        return {
            "name": select_function.name,
            "parameters": filled_params,
        }
