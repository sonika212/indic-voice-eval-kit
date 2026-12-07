# Indic Voice-Agent Reliability & Evaluation Kit

A lightweight, human-calibrated evaluation harness for auditing **Hindi, Hinglish, and Tanglish voice AI agents**. Built to catch silent production regressions across Indian code-switching, regional currency/number ASR errors (*lakhs/crores*), and mid-sentence barge-in loops.

## Sample Calibration Results

Deterministic assertions (`assertions.py`) calibrated against human-labeled Indic call traces (`score_vs_labels.py`):

| Failure Mode | Precision | Recall | Breakdown |
| :--- | :--- | :--- | :--- |
| `number_currency_error` *(Lakh/Crore ASR & Western unit drift)* | **1.00** | **1.00** | `tp=3, fp=0, fn=0, tn=12` |
| `barge_in_loop` *(Greeting restart loops after interruption)* | **1.00** | **1.00** | `tp=2, fp=0, fn=0, tn=13` |
| `code_switch_break` *(Abrupt drop from Hindi/Hinglish to English)* | **1.00** | **1.00** | Caught `call_007` language drop deterministically |

## Repository Structure

```text
indic-voice-eval-kit/
├── make_sample.py          # Generates 100 synthetic Indic voice-agent call traces
├── sample_calls.json       # Sample dataset of call transcripts & metadata
├── label_app.py            # Streamlit UI for rapid open-coding & binary Pass/Fail labeling
├── assertions.py           # Deterministic Python checks (Hinglish, lakh/crore, barge-in loops)
├── test_assertions.py      # Unit tests verifying assertion logic
├── promptfoo.yaml          # Promptfoo evaluation config wired to assertions.py
├── promptfoo_tests.json    # Exported test cases for automated CI regression runs
├── score_vs_labels.py      # Computes precision/recall alignment between automated checks & human labels
├── .env.example            # Environment variable template (synthetic vs. client keys)
└── .gitignore              # Blocks raw audio, client transcripts, and secrets from version control
```

## Quickstart (Windows PowerShell)

```powershell
# 1. Clone and create virtual environment
git clone https://github.com
cd indic-voice-eval-kit
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies & run unit tests
pip install -r requirements.txt
python test_assertions.py

# 3. Generate sample traces & launch the Streamlit open-coding app
python make_sample.py
streamlit run label_app.py

# 4. Score automated assertions against exported human labels
python score_vs_labels.py golden_dataset.jsonl
```

## Data Privacy & DPDP Guardrails

* **Zero Raw Audio:** Audits operate strictly on PII-redacted text transcripts (`[NAME_1]`, `[PHONE_1]`).
* **Local-First Inspection:** Open-coding and trace clustering run locally on the reviewer's machine without sending client logs to third-party consumer interfaces.
* **Client-Owned API Keys:** Automated CI evaluations execute using the client's own enterprise API keys via `.env`.
* **Git Isolation:** `.gitignore` explicitly excludes `*client*`, `*redacted*`, `golden_dataset.*`, `.csv`, and audio formats.
