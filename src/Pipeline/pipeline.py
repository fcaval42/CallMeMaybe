# ************************************************************************* #
#                                                                           #
#                                                      :::      ::::::::    #
#  pipeline.py                                       :+:      :+:    :+:    #
#                                                  +:+ +:+         +:+      #
#  By: fcaval <fcaval@student.42.fr>             +#+  +:+       +#+         #
#                                              +#+#+#+#+#+   +#+            #
#  Created: 2026/05/11 14:54:06 by fcaval          #+#    #+#               #
#  Updated: 2026/05/27 14:38:12 by fcaval          ###   ########.fr        #
#                                                                           #
# ************************************************************************* #

from src.Parsing.pydantic_class import FunctionDefinition, InputPrompt, \
    FunctionCallResult
from pathlib import Path
from src.Pipeline.vocabulary import Vocabulary
from src.Constrained.constrained import ConstrainedDecoder
from src.Prompt.prompt import extract_string_candidates, build_prompt, \
    extract_number_candidates
import sys
import json
import time

INFO = "\033[5m\033[36m[INFO]\033[0m"
ERROR = "\033[5m\033[31m[ERROR]\033[0m"
FINISH = "\033[5m\033[33m[FINISH]\033[0m"


def run_pipeline(functions: list[FunctionDefinition],
                 prompts: list[InputPrompt],
                 output_path: Path) -> None:
    """Execute the complete function calling pipeline.

    Orchestrates the entire constrained decoding process:
    1. Loads the LLM model and vocabulary
    2. Initializes the constrained decoder
    3. Processes each prompt to extract function calls
    4. Saves results to the output file

    Args:
        functions: List of available function definitions.
        prompts: List of input prompts to process.
        output_path: Path where results will be saved as JSON.

    Raises:
        SystemExit: If model loading fails or required components are missing.
    """
    try:
        from llm_sdk import Small_LLM_Model

        print("\n" + INFO, " Loading the LLM model ".center(80, "-")
              + "\n")
        model = Small_LLM_Model()
        print("\n" + " Model loaded 🎉​ ".center(90, "-"))

    except ImportError:
        print(ERROR, ": llm_sdk not found."
              "Copy the llm_sdk/ folder to the project root.")
        sys.exit()
    except KeyboardInterrupt:
        print("\n" + "Eh oh doucement")
        sys.exit()

# ── Chargement du vocabulaire ─────────────────────────────────────────────

    try:
        path_vocab = model.get_path_to_vocab_file()
        vocab = Vocabulary(path_vocab)
    except AttributeError:
        print(ERROR, ": get_path_to_vocab_file() not found")
        sys.exit()
    except KeyboardInterrupt:
        print("\n" + "Eh oh doucement")
        sys.exit()

# ── Initialisation du decoder ─────────────────────────────────────────────

    decoder = ConstrainedDecoder(model, vocab, functions)

# ── Boucle principale ─────────────────────────────────────────────────────

    results = []
    total_start = time.time()

    for i, prompt in enumerate(prompts, start=1):
        print("\n" + INFO, f" Treatment {i}/{len(prompts)} 💻​ :"
              f"  {prompt}".center(75, " ") + "\n")

        try:
            if not prompt.prompt or not prompt.prompt.strip():
                print(ERROR, f": Prompt {i} empty or whitespace-only, "
                      "skipping")
                result = FunctionCallResult(
                    prompt=prompt.prompt,
                    name="",
                    parameters={},
                )
                results.append(result.model_dump())
                continue

            prompt_text = build_prompt(prompt.prompt, functions)
            string_candidates = extract_string_candidates(prompt.prompt)
            number_candidates = extract_number_candidates(prompt.prompt)

            # Encodage du prompt une seule fois, hors de la boucle de décodage
            base_ids = model.encode(prompt_text)[0].tolist()

            raw_result = decoder.generate(base_ids, string_candidates,
                                          number_candidates)

            result = FunctionCallResult(
                prompt=prompt.prompt,
                name=raw_result["name"],
                parameters=raw_result["parameters"],
            )
            results.append(result.model_dump())
            print("\n" + f" Prompt {i} OK ​🫡​ ​".center(95, "-") + "\n")

        except Exception as e:
            print(ERROR, f": Prompt {i} failed :{e}")
            sys.exit()
        except KeyboardInterrupt:
            print("\n" + "Eh oh doucement")
            sys.exit()

# ── Sortie output ───────────────────────────────────────────────────────────

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=2, ensure_ascii=False)

    total_duration = time.time() - total_start
    print(f"\n\u001b[1m\u001b[36m⏱  Total processing time : "
          f"{total_duration:.2f}s\u001b[0m")

    print("\n" + FINISH + "That generation is over, "
          "You can find the output in data/output 🕺".center(79, " ") + "\n")
