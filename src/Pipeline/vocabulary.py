# ************************************************************************* #
#                                                                           #
#                                                      :::      ::::::::    #
#  vocabulary.py                                     :+:      :+:    :+:    #
#                                                  +:+ +:+         +:+      #
#  By: fcaval <fcaval@student.42.fr>             +#+  +:+       +#+         #
#                                              +#+#+#+#+#+   +#+            #
#  Created: 2026/05/12 13:50:45 by fcaval          #+#    #+#               #
#  Updated: 2026/05/27 13:19:29 by fcaval          ###   ########.fr        #
#                                                                           #
# ************************************************************************* #

from pathlib import Path
import json


class Vocabulary:
    """Manages the mapping between tokens and their integer IDs.

    Loads a vocabulary file and maintains bidirectional mappings:
    - token_to_id: Maps string tokens to their numeric IDs
    - id_to_token: Maps numeric IDs back to their string tokens

    Attributes:
        token_to_id: Dictionary mapping token strings to integer IDs.
        id_to_token: Dictionary mapping integer IDs to token strings.
    """

    def __init__(self, vocab_path: str) -> None:
        """Initialize the Vocabulary from a JSON file.

        Args:
            vocab_path: Path to the JSON file containing the vocabulary
                mapping (tokens to IDs).
        """
        path = Path(vocab_path)

        with open(path, "r", encoding="utf-8") as file:
            self.token_to_id = json.load(file)

        self.id_to_token = {id: token for token, id in
                            self.token_to_id.items()}
