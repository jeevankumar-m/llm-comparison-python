"""One OpenAI-style client, four providers. Times, counts tokens, builds a PDF report.

  python compare.py                      # run the 10 built-in questions -> results.csv + report.pdf
  python compare.py "Your question"      # one question, print the table (like the slide)
  python compare.py --report             # rebuild report.pdf from results.csv (after you fill 'verdict')
"""
import csv, os, sys, time
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

PROVIDERS = {  # name: (base_url, key env var)
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY"),
    "groq":   ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "nvidia": ("https://integrate.api.nvidia.com/v1", "NVIDIA_API_KEY"),
    "ollama": (os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"), None),  # no key
}

QUESTIONS = [
    ("Explanation", "Explain what an LLM is to a Class 10 student in 3 sentences."),
    ("Math", "A train travels 180 km in 2.5 hours. What is its average speed in km/h? Show the steps."),
    ("Logic", "If all bloops are razzies and all razzies are lazzies, are all bloops definitely lazzies? Answer yes or no and explain."),
    ("Coding", "Write a Python function that checks whether a string is a palindrome, ignoring case and spaces."),
    ("Factual", "Who wrote 'Thirukkural' and roughly how many couplets does it contain?"),
    ("Science", "Why is the sky blue? Answer in 2 sentences."),
    ("Summarize", "Summarize in one sentence: 'Photosynthesis is the process by which green plants use sunlight, water and carbon dioxide to make glucose and release oxygen.'"),
    ("Translation", "Translate to Tamil and Hindi: 'Knowledge is power.'"),
    ("Trick", "How many letter r's are in the word 'strawberry'?"),
    ("Format/JSON", 'Return only JSON with keys "name", "capital", "population_millions" for India.'),
]

FIELDS = ["category", "question", "provider", "model", "first_s", "total_s", "in", "out", "tok_per_s", "answer", "error", "verdict"]


def ask(name, question):
    base_url, key_env = PROVIDERS[name]
    client = OpenAI(base_url=base_url, api_key=os.getenv(key_env) if key_env else "ollama", timeout=180)
    model = os.getenv(f"{name.upper()}_MODEL")
    start, first, usage, text = time.perf_counter(), None, None, ""
    stream = client.chat.completions.create(
        model=model,
        stream=True,
        temperature=0,
        max_tokens=600,  # a limit, so a model that rambles cannot run for minutes
        stream_options={"include_usage": True},
        messages=[{"role": "user", "content": question}],
    )
    for chunk in stream:
        if chunk.choices and chunk.choices[0].delta.content:
            first = first or time.perf_counter() - start  # time to first token
            text += chunk.choices[0].delta.content
        usage = chunk.usage or usage  # the last chunk carries the token counts
    total = time.perf_counter() - start
    out = usage.completion_tokens if usage else None
    return {
        "provider": name, "model": model,
        "first_s": round(first or total, 2), "total_s": round(total, 2),
        "in": usage.prompt_tokens if usage else "", "out": out if out is not None else "",
        "tok_per_s": round(out / total, 1) if out else "",
        "answer": text.strip(), "error": "", "verdict": "",
    }


def active_providers():
    # skip any provider whose key / model is not set in .env
    return [n for n, (_, k) in PROVIDERS.items() if os.getenv(f"{n.upper()}_MODEL") and (k is None or os.getenv(k))]


def run(category, question):
    rows = []
    for name in active_providers():
        try:
            r = ask(name, question)
        except Exception as e:  # one provider failing must not stop the others
            r = {"provider": name, "model": os.getenv(f"{name.upper()}_MODEL"), "error": str(e)[:200]}
        rows.append({"category": category, "question": question, **r})
    return rows


def print_table(rows):
    print(f"{'provider':<8} {'model':<45} {'first(s)':>9} {'total(s)':>9} {'in':>6} {'out':>6}")
    for r in rows:
        if r.get("error"):
            print(f"{r['provider']:<8} {str(r['model']):<45} ERROR: {r['error'][:60]}")
        else:
            print(f"{r['provider']:<8} {r['model']:<45} {r['first_s']:>9} {r['total_s']:>9} {r['in']:>6} {r['out']:>6}")


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def build_pdf(rows, path="report.pdf"):
    from fpdf import FPDF

    clean = lambda s: str(s).encode("latin-1", "replace").decode("latin-1")  # ponytail: core font is latin-1; use a TTF font if you need Tamil/emoji in the PDF
    pdf = FPDF(orientation="L")
    pdf.set_auto_page_break(True, 12)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, "Free API / Local LLM Comparison Report", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, clean(f"Tested by: {os.getenv('TESTER_NAME', '')}    Date: {time.strftime('%d %b %Y')}    "
                         f"Settings: temperature=0, max_tokens=600, stream=True, one run each"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # 1. summary per provider
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, "1. Summary (averages over all questions)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    with pdf.table(col_widths=(20, 70, 20, 20, 20, 20, 20, 25, 25)) as t:
        t.row(["Provider", "Model", "Avg first(s)", "Avg total(s)", "Avg in", "Avg out", "Avg tok/s", "Correct", "Errors"])
        for name in dict.fromkeys(r["provider"] for r in rows):
            pr = [r for r in rows if r["provider"] == name]
            ok = [r for r in pr if not r.get("error")]
            avg = lambda k: f"{sum(v for v in (num(r.get(k)) for r in ok) if v is not None) / len(ok):.2f}" if ok else "-"
            judged = [r for r in pr if r.get("verdict")]
            correct = f"{sum(r['verdict'].lower().startswith('c') for r in judged)}/{len(judged)}" if judged else "not judged"
            t.row([name, clean(pr[0]["model"]), avg("first_s"), avg("total_s"), avg("in"), avg("out"), avg("tok_per_s"),
                   correct, str(len(pr) - len(ok))])

    # 2. per-question comparison
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, "2. Per-question comparison", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8)
    with pdf.table(col_widths=(8, 22, 60, 18, 18, 18, 12, 12, 16, 22)) as t:
        t.row(["#", "Category", "Question", "Provider", "First(s)", "Total(s)", "In", "Out", "Tok/s", "Verdict"])
        qs = list(dict.fromkeys(r["question"] for r in rows))
        for r in rows:
            t.row([str(qs.index(r["question"]) + 1), r["category"], clean(r["question"])[:90], r["provider"],
                   *(str(r.get(k) or ("ERR" if r.get("error") else "-")) for k in ("first_s", "total_s", "in", "out", "tok_per_s")),
                   clean(r.get("verdict") or "-")])

    # 3. full answers
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, "3. Answers", new_x="LMARGIN", new_y="NEXT")
    for i, q in enumerate(qs, 1):
        pdf.set_font("Helvetica", "B", 10)
        pdf.multi_cell(0, 6, clean(f"Q{i}. {q}"), new_x="LMARGIN", new_y="NEXT")
        for r in (r for r in rows if r["question"] == q):
            pdf.set_font("Helvetica", "B", 9)
            pdf.cell(0, 5, clean(f"{r['provider']} ({r['model']})  verdict: {r.get('verdict') or '-'}"), new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", "", 8)
            pdf.multi_cell(0, 4, clean(r.get("answer") or f"ERROR: {r.get('error')}"), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
        pdf.ln(2)
    pdf.output(path)
    print(f"PDF saved: {os.path.abspath(path)}")


def main():
    args = sys.argv[1:]
    if args == ["--report"]:
        with open("results.csv", encoding="utf-8-sig") as f:
            return build_pdf(list(csv.DictReader(f)))
    if args:
        return print_table(run("Custom", " ".join(args)))

    print("Providers:", ", ".join(active_providers()) or "NONE - fill in .env")
    rows = []
    for i, (cat, q) in enumerate(QUESTIONS, 1):
        print(f"\nQ{i} [{cat}] {q}")
        res = run(cat, q)
        print_table(res)
        rows += res
    with open("results.csv", "w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig so Excel shows Tamil/Hindi
        w = csv.DictWriter(f, FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print("\nCSV saved: results.csv  -> open it, write Correct/Wrong in the 'verdict' column, then run: python compare.py --report")
    build_pdf(rows)


if __name__ == "__main__":
    main()
