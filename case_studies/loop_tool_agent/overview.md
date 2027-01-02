# Loop Tool Agent

Follow how a model can request a calculation, receive tool feedback, and continue toward an answer. The browser runs one question at a time and shows the actions that actually occurred.

## The input and output

- Choose one of the 50 dataset questions or write your own math question.
- Provide an OpenRouter API key to run a live model. The result includes the tool-event log and final answer, if the model produces one.
- For an unchanged dataset question, the final answer is compared with the supplied answer using an exact text match.

## How it works

The browser workflow sends the question to a model and asks for a JSON action. It can request a calculation or return an answer. The calculator accepts numbers, parentheses, and basic arithmetic operators. The model receives the result and may continue for up to four turns.

The calculator is limited: it cannot execute Python, solve symbolic equations, use functions, or handle many advanced dataset questions. A calculation does not prove that the final answer is correct. The log will show when no calculator was used or when the turn limit is reached.

## Engineering patterns

- **Tool-use loop:** The model requests a calculation and receives the result before continuing.
- **Structured action protocol:** JSON actions distinguish calculator requests from final answers.
- **Bounded execution:** The application validates arithmetic and limits expression complexity and model turns.
- **Observable run:** The log records actual calculator actions, errors, and the final answer.
- **Dataset evaluation:** Known answers support an exact-match check for selected dataset questions.

## Sample and original runner

The Sample result tab presents the multi-attempt table supplied in the screenshot. It is an illustrative example from a different run; the browser does not generate voting scores or entropy measurements.

The original `run.py` uses a trusted local Jupyter kernel and can run model-generated Python. The browser uses the separate bounded calculator workflow shown in the Code tab.
