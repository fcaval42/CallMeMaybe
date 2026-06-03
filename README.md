*This project has been created as part of the 42 curriculum by fcaval.*

# ☎️ Call Me Maybe

> Make the model pick the right function before it improvises the wrong JSON.

## ✨ Description

Call Me Maybe is a Python project about **function calling with constrained decoding**.
Its goal is to take a natural-language user request, choose the correct function from a
known catalog, and generate a valid JSON object containing the function name and its
arguments.

The project combines three ideas:

- a small LLM used for token-by-token generation
- a finite-state constrained decoder that restricts which tokens may be produced
- lightweight prompt and candidate extraction logic to keep arguments grounded in the user input

In practice, the program reads:

- a JSON file describing available functions
- a JSON file containing test prompts

It then writes a JSON result file shaped like:

```json
{
  "prompt": "What is the sum of 2 and 3?",
  "name": "fn_add_numbers",
  "parameters": {
    "a": 2.0,
    "b": 3.0
  }
}
```

## 🎯 Goal

The main objective is not only to "get an answer", but to produce an answer that is:

- structurally valid
- limited to known functions
- consistent with the selected function signature
- grounded in values that can be recovered from the prompt

## 🧠 Project Overview

The current dataset covers five function families:

- `fn_add_numbers`
- `fn_greet`
- `fn_reverse_string`
- `fn_get_square_root`
- `fn_substitute_string_with_regex`

The execution flow is:

```text
load function schemas + load prompts
            |
            v
build an instruction prompt for the model
            |
            v
run constrained decoding token by token
            |
            v
validate and serialize results to JSON
```

## 🚀 Instructions

### Requirements

- `python3`
- `uv`
- the bundled `llm_sdk/` directory

### Installation

```bash
make install
```

### Run

```bash
make
```

or directly:

```bash
python3 main.py
```

### Command-Line Options

```bash
python3 main.py \
  --functions_definition data/input/functions_definition.json \
  --input data/input/function_calling_tests.json \
  --output data/output/function_calling_results.json
```

Arguments:

- `--functions_definition`: JSON file describing available functions
- `--input`: JSON file containing prompts to process
- `--output`: destination JSON file for generated function calls

### Development Helpers

```bash
make lint
make lint-strict
make debug
make clean
```

## 📦 Input And Output Format

### Function Definition Format

Each function definition contains:

- `name`
- `description`
- `parameters`
- `returns`

Each parameter currently supports these JSON types:

- `string`
- `number`
- `integer`
- `boolean`

### Prompt Format

The input prompt file must be a JSON list of objects like:

```json
[
  { "prompt": "Greet shrek" },
  { "prompt": "What is the square root of 16?" }
]
```

### Result Format

The output is a JSON list where each item contains:

- the original `prompt`
- the selected function `name`
- the generated `parameters`

## 🔒 Algorithm Explanation

### Constrained Decoding Approach

The core of the project lives in [`src/Constrained/constrained.py`](/sgoinfre/goinfre/Perso/fcaval/GCallMeMaybe/src/Constrained/constrained.py) and uses a
**finite-state machine** to force generation into a very specific JSON shape:

```json
{
  "name": "...",
  "parameters": {
    "...": ...
  }
}
```

The decoder does not let the model generate arbitrary text. At every step it:

1. encodes the full prompt
2. gets logits from the model for the next token
3. computes the list of valid token IDs for the current state
4. masks every invalid token with `-inf`
5. selects the best remaining token with `argmax`
6. advances the state machine

### State Machine

The decoder moves through explicit states defined in [`src/Constrained/state.py`](/sgoinfre/goinfre/Perso/fcaval/GCallMeMaybe/src/Constrained/state.py):

- `START`
- `AFTER_OPEN`
- `AFTER_NAME_KEY`
- `AFTER_NAME_COLON`
- `AFTER_NAME_VALUE`
- `AFTER_COMMA`
- `AFTER_PARAMS_KEY`
- `AFTER_PARAMS_COLON`
- `IN_PARAMS`
- `AFTER_PARAM_KEY`
- `AFTER_PARAM_COLON`
- `AFTER_PARAM_VALUE`
- `AFTER_PARAM_CLOSE`
- `DONE`

Each state defines what kind of token is legal next. Example:

- after `{`, only the token for `name` is accepted
- inside the function name, only tokens that keep matching at least one known function prefix are accepted
- inside parameters, only parameter names from the selected function are accepted
- for values, allowed tokens depend on the parameter type

### Function Name Selection

Function names are generated incrementally. The decoder keeps a temporary buffer and
only accepts tokens whose cleaned text still matches a prefix of at least one available
function name. Once the buffer matches a full function name, that function becomes the
selected schema for the rest of decoding.

This means the model cannot invent:

- an unknown function
- a misspelled function
- a function not present in `functions_definition.json`

### Parameter Constraints

Once a function is selected, only its own parameters may appear.

The decoder also prevents:

- parameters from another function
- duplicate parameters
- premature closing when required parameters are still missing

### Value Constraints By Type

For each parameter, valid tokens are computed differently:

- `boolean`: only tokens matching `true` or `false`
- `integer` / `number`: only tokens that keep matching a numeric candidate extracted from the user prompt
- `string`: only tokens that keep matching a string candidate extracted from the user prompt

The temporary value buffer is parsed after each token:

- numbers are checked against extracted numeric candidates
- strings are parsed with `json.loads`
- booleans are accepted only when the full literal is complete

### Candidate Extraction

The helper functions in [`src/Prompt/prompt.py`](/sgoinfre/goinfre/Perso/fcaval/GCallMeMaybe/src/Prompt/prompt.py) extract likely argument values from the
user request before decoding starts.

Current heuristics include:

- numbers found with regex
- quoted strings in single or double quotes
- greeting names after words like `hello` or `bonjour`
- the final word of the prompt as a fallback
- special handling for the provided regex-substitution prompts

This candidate list acts as a second safety rail: even if the model "wants" another
value, it may only generate tokens that remain compatible with extracted candidates.

## 🧱 Design Decisions

### Why a Finite-State Decoder?

A state machine makes the JSON contract explicit. Instead of asking the model to "please
behave", the code enforces behavior at every generated token.

### Why Token Masking With `argmax`?

The implementation favors determinism and simplicity over sampling. Once invalid tokens
are masked, greedy decoding is enough for this project and makes debugging easier.

### Why Use Prompt Heuristics Too?

Constraining only the outer JSON shape is not enough. The project also constrains
argument values so the model stays close to the source prompt, especially for strings
and numbers.

### Why Pydantic?

[`src/Parsing/pydantic_class.py`](/sgoinfre/goinfre/Perso/fcaval/GCallMeMaybe/src/Parsing/pydantic_class.py) validates the JSON inputs early and gives the
project a clear schema for:

- function definitions
- test prompts
- output objects

### Why Precompute Vocabulary Mappings?

The decoder repeatedly checks token IDs against fixed JSON keywords and partial prefixes.
Precomputing cleaned vocabulary items and fixed token IDs avoids repeating the same work
on every generation step.

## ⚙️ Performance Analysis

### Accuracy

The approach is strong on **structural accuracy**:

- output keys are forced
- function names must come from the declared catalog
- parameter names must belong to the chosen function
- many value errors are avoided by candidate filtering

It is weaker on **semantic generalization** because the current extraction strategy is
heuristic-driven. If a prompt expresses a value in an unexpected way, the correct value
may never become a valid candidate.

### Speed

The implementation is lightweight for small inputs, but decoding is still iterative:

- one model logit call per generated token
- repeated scans over the cleaned vocabulary to build valid token lists

For the small dataset in this repository, that cost is acceptable. For larger workloads,
the main bottlenecks would be:

- repeated vocabulary scans
- Python-level loops during token filtering

### Reliability

Reliability is good when:

- prompts resemble the covered patterns
- values are explicitly present in the input
- the function set stays relatively small and well-defined

Reliability drops when:

- the prompt requires inference rather than extraction
- multiple candidate strings are ambiguous
- a parameter value is implied but never written in the request

## 🧗 Challenges Faced

Key difficulties in this kind of project include:

- aligning token-level constraints with human-readable JSON fields
- dealing with subword tokenization such as leading `Ġ` or `▁`
- deciding when a partial value is complete and parseable
- constraining strings without blocking legitimate multi-token values
- keeping the decoder strict without making it unusable

The implementation answers these challenges by:

- cleaning tokens before prefix comparisons
- storing temporary buffers for function names, parameter names, and values
- parsing values incrementally after each accepted token
- using prompt-derived candidate lists to reduce impossible continuations

## 🧪 Testing Strategy

The project validates behavior at several levels:

- input validation through Pydantic models
- static checks with `flake8` and `mypy`
- integration-style runs on a curated prompt dataset
- manual inspection of the generated output file

The bundled test set checks representative cases for:

- number addition
- square root selection
- greeting by name
- string reversal
- regex-based substitution

This is mainly an **end-to-end functional test strategy**: provide a prompt, run the
pipeline, and verify that the selected function and parameters match expectations.

## 📌 Example Usage

### Default Run

```bash
python3 main.py
```

Expected output file:

```text
data/output/function_calling_results.json
```

### Custom Files

```bash
python3 main.py \
  --functions_definition ./data/input/functions_definition.json \
  --input ./data/input/function_calling_tests.json \
  --output ./data/output/my_results.json
```

### Example Prompts

```text
What is the sum of 265 and 345?
Greet john
Reverse the string 'hello'
Replace all vowels in 'Programming is fun' with asterisks
```

### Example Result

```json
{
  "prompt": "Greet john",
  "name": "fn_greet",
  "parameters": {
    "name": "john"
  }
}
```

## 📚 Resources

Classic references related to the topic:

- OpenAI, function calling and structured output documentation
- Hugging Face documentation on tokenization and autoregressive generation
- Pydantic documentation for schema validation
- Articles and tutorials about constrained decoding, finite-state decoding, and grammar-guided generation
- Python `json`, `argparse`, and regular expression documentation

### How AI Was Used

AI was used as a development assistant for:

- clarifying the project requirements
- discussing the constrained decoding approach
- reviewing explanations and README structure
- improving English phrasing and documentation quality

AI was not used as a substitute for the implementation itself. The project logic,
state machine, prompt handling, and Python code structure were implemented and adapted
inside this repository, then documented with AI assistance.

## 🔎 Where To Look In The Code

- entry point: [`main.py`](/sgoinfre/goinfre/Perso/fcaval/GCallMeMaybe/main.py)
- pipeline orchestration: [`src/Pipeline/pipeline.py`](/sgoinfre/goinfre/Perso/fcaval/GCallMeMaybe/src/Pipeline/pipeline.py)
- constrained decoder: [`src/Constrained/constrained.py`](/sgoinfre/goinfre/Perso/fcaval/GCallMeMaybe/src/Constrained/constrained.py)
- state machine: [`src/Constrained/state.py`](/sgoinfre/goinfre/Perso/fcaval/GCallMeMaybe/src/Constrained/state.py)
- prompt building and candidate extraction: [`src/Prompt/prompt.py`](/sgoinfre/goinfre/Perso/fcaval/GCallMeMaybe/src/Prompt/prompt.py)
- schema validation and loaders: [`src/Parsing/loader.py`](/sgoinfre/goinfre/Perso/fcaval/GCallMeMaybe/src/Parsing/loader.py), [`src/Parsing/pydantic_class.py`](/sgoinfre/goinfre/Perso/fcaval/GCallMeMaybe/src/Parsing/pydantic_class.py)
