# ************************************************************************* #
#                                                                           #
#                                                      :::      ::::::::    #
#  pydantic_class.py                                 :+:      :+:    :+:    #
#                                                  +:+ +:+         +:+      #
#  By: fcaval <fcaval@student.42.fr>             +#+  +:+       +#+         #
#                                              +#+#+#+#+#+   +#+            #
#  Created: 2026/05/07 15:39:08 by fcaval          #+#    #+#               #
#  Updated: 2026/05/27 13:21:42 by fcaval          ###   ########.fr        #
#                                                                           #
# ************************************************************************* #

from pydantic import BaseModel, field_validator
from typing import Any


JSON_TYPE_TO_PYTHON: dict[str, type] = {
    "number": float,
    "string": str,
    "boolean": bool,
    "integer": int,
}


class ParameterDefinition(BaseModel):
    """Schema for function parameter definitions.

    Attributes:
        type: The JSON type of the parameter (number, string, boolean,
        or integer).
    """
    type: str

    @field_validator("type")
    @classmethod
    def validator_type(cls, value: str) -> str:
        """Validate that the parameter type is one of the supported types.

        Args:
            value: The type value to validate.

        Returns:
            str: The validated type value.

        Raises:
            ValueError: If the type is not in JSON_TYPE_TO_PYTHON.
        """
        if value not in JSON_TYPE_TO_PYTHON:
            raise ValueError(f"Unknown type: '{value}'. "
                             "Accepted types: "
                             f"{list(JSON_TYPE_TO_PYTHON.keys())}")
        return value


class FunctionDefinition(BaseModel):
    """Schema for function definitions that can be called by the LLM.

    Attributes:
        name: The name of the function.
        description: A human-readable description of what the function does.
        parameters: A dictionary mapping parameter names to
        ParameterDefinition objects.
        returns: The return type of the function.
    """
    name: str
    description: str
    parameters: dict[str, ParameterDefinition]
    returns: ParameterDefinition


class InputPrompt(BaseModel):
    """Schema for user input prompts.

    Attributes:
        prompt: The user's natural language request.
    """
    prompt: str


class FunctionCallResult(BaseModel):
    """Schema for the result of constrained function calling.

    Attributes:
        prompt: The original user prompt.
        name: The name of the selected function.
        parameters: A dictionary of the function parameters extracted from
        the prompt.
    """
    prompt: str
    name: str
    parameters: dict[str, Any]
