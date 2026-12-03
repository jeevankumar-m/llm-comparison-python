# LLM Comparison: Free APIs vs Local Models

One OpenAI-style Python client sends the same questions to four providers and compares their speed, token counts and answer quality. The results are saved as a CSV file and a PDF report.

| Provider | Model | Type |
|---|---|---|
| Gemini | gemini-3.5-flash-lite | Free API |
| Groq | openai/gpt-oss-120b | Free API |
| NVIDIA | nemotron-3.5-super-vl-120b-a12b | Free API |
| Ollama | gemma3:4b | Local (runs on your machine) |

## What it measures

- **first(s)**: seconds until the first word arrives
- **total(s)**: seconds until the full answer is done
- **in / out**: input and output tokens (each provider counts in its own way)
- **tok/s**: output tokens per second
- **verdict**: Correct or Wrong, marked by the person testing

Every model gets the same settings: `temperature=0`, `max_tokens=600`, `stream=True`, one run each.

It asks 10 questions, one each on explanation, math, logic, coding, a fact, science, summarizing, translation, a trick question and JSON output.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env      # then paste your keys into .env
```

Get the keys here (all free):

- **Groq**: https://console.groq.com/keys
- **NVIDIA**: https://build.nvidia.com (open a model, then click Get API Key)
- **Gemini**: https://aistudio.google.com/apikey
- **Ollama**: install from https://ollama.com, then run `ollama pull gemma3:4b`. It needs no key.

A provider with an empty key in `.env` is skipped.

## Run

```bash
python compare.py "Your question"   # one question, prints the table
python compare.py                   # all 10 questions, saves results.csv and report.pdf
python compare.py --report          # rebuilds report.pdf after you fill the verdict column
```

To mark the answers, open `results.csv`, write `Correct` or `Wrong` in the `verdict` column, save it, then run `python compare.py --report`.

## Example output

```
provider model                                     first(s)  total(s)   in   out
gemini   gemini-3.5-flash-lite                         0.85      1.04   13    57
groq     openai/gpt-oss-120b                           0.52      0.64   83    93
nvidia   nvidia/nemotron-3.5-super-vl-120b-a12b        1.77      2.16   28   219
ollama   gemma3:4b                                     2.71      3.80   21    50
```

## Findings

- Groq and Gemini were the fastest, at about 0.5 s to the first word.
- NVIDIA's Nemotron thinks before it answers. That hidden thinking counts toward the token limit, so it gave a cut-off answer on the coding question.
- The local gemma3:4b was the slowest and made up facts on the Thirukkural question.
- Being fast doesn't mean being right, so read the answers as well as the numbers.

See `report.pdf` for the full results.
