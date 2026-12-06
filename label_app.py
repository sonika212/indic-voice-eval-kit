"""Trace-Labeling & Open-Coding App for voice-agent call transcripts.

Run:  streamlit run label_app.py
Input JSON (list), each item either:
  {"call_id": "c001", "turns": [{"speaker": "agent"|"user", "text": "...", "interrupted": false}]}
  {"call_id": "c001", "transcript": "AGENT: ...\nUSER: ..."}
Labels autosave to labels_autosave.json next to this file (your machine only).
Nothing is sent to any server or API.
"""
import json, io, csv, re
from pathlib import Path
import streamlit as st

AUTOSAVE = Path(__file__).with_name("labels_autosave.json")
DEFAULT_MODES = {
    "code_switch_break": "Language switch / mirroring / script mixing wrong",
    "number_currency_error": "Lakh/crore or amount wrong or misread",
    "barge_in_loop": "Restarts or repeats after interruption",
    "wrong_or_hallucinated_fact": "Invented or wrong facts/policy",
    "missed_intent": "Did not understand what caller wanted",
    "compliance_slip": "Calling hours / tone / disclosure issue",
    "no_resolution": "Call ended without outcome or handoff",
}

st.set_page_config(page_title="Trace Labeler", layout="wide")


def to_text(call: dict) -> str:
    if call.get("transcript"):
        return call["transcript"]
    lines = []
    for t in call.get("turns", []):
        role = "AGENT" if str(t.get("speaker", t.get("role", ""))).lower() in ("agent", "assistant", "bot") else "USER"
        mark = " [INTERRUPTED]" if t.get("interrupted") else ""
        lines.append(f"{role}: {t.get('text', '')}{mark}")
    return "\n".join(lines)


def load_autosave() -> dict:
    try:
        return json.loads(AUTOSAVE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_autosave():
    AUTOSAVE.write_text(json.dumps(st.session_state.labels, ensure_ascii=False, indent=1), encoding="utf-8")


def ss_init():
    st.session_state.setdefault("calls", [])
    st.session_state.setdefault("labels", load_autosave())
    st.session_state.setdefault("idx", 0)
    st.session_state.setdefault("modes", dict(DEFAULT_MODES))


ss_init()
S = st.session_state

with st.sidebar:
    st.header("1. Load calls")
    up = st.file_uploader("JSON of call transcripts", type=["json"])
    if up is not None and st.button("Load file"):
        try:
            data = json.load(up)
            if isinstance(data, dict):
                data = data.get("calls", [])
            for i, c in enumerate(data):
                c.setdefault("call_id", f"call_{i + 1:03d}")
            S.calls, S.idx = data, 0
            st.success(f"Loaded {len(data)} calls")
        except Exception as e:
            st.error(f"Bad JSON: {e}")
    st.header("2. Failure taxonomy")
    new = st.text_input("Add a failure mode (snake_case)")
    if st.button("Add") and re.fullmatch(r"[a-z][a-z0-9_]{2,40}", new or ""):
        S.modes[new] = "custom"
    st.caption("Open-code first: write notes, then promote repeated notes to modes.")
    done = sum(1 for c in S.calls if c["call_id"] in S.labels and S.labels[c["call_id"]].get("verdict"))
    st.progress(done / len(S.calls) if S.calls else 0.0, text=f"{done}/{len(S.calls)} labelled")

st.title("Voice-agent trace labeler")
if not S.calls:
    st.info("Upload a JSON file in the sidebar (see sample_calls.json).")
    st.stop()

n = len(S.calls)
c1, c2, c3 = st.columns([1, 1, 6])
if c1.button("◀ Prev") and S.idx > 0:
    S.idx -= 1
    st.rerun()
if c2.button("Next ▶") and S.idx < n - 1:
    S.idx += 1
    st.rerun()
call = S.calls[S.idx]
cid = call["call_id"]
lab = S.labels.get(cid, {})
c3.markdown(f"**{cid}** · call {S.idx + 1} of {n}")

left, right = st.columns([3, 2])
with left:
    for line in to_text(call).splitlines():
        role, _, body = line.partition(":")
        icon = "🤖" if role.strip().upper() == "AGENT" else "👤"
        st.markdown(f"{icon} **{role.strip().title()}:** {body.strip()}")

with right:
    with st.form(key=f"form_{cid}"):
        verdict = st.radio("Overall", ["Pass", "Fail"], horizontal=True,
                           index=0 if lab.get("verdict") == "Pass" else (1 if lab.get("verdict") == "Fail" else None))
        note = st.text_input("Failure note (max 10 words)", value=lab.get("note", ""))
        st.write("Failure modes (tick = this mode FAILED in this call)")
        flags = {m: st.checkbox(f"{m} — {d}", value=bool(lab.get("modes", {}).get(m)), key=f"{cid}_{m}")
                 for m, d in S.modes.items()}
        submitted = st.form_submit_button("Save label")
    if submitted:
        words = note.split()
        if verdict is None:
            st.error("Pick Pass or Fail.")
        elif len(words) > 10:
            st.error(f"Note has {len(words)} words; keep it to 10.")
        elif verdict == "Pass" and any(flags.values()):
            st.error("Overall is Pass but a failure mode is ticked.")
        elif verdict == "Fail" and not any(flags.values()) and not note.strip():
            st.error("Fail needs a note or a ticked mode.")
        else:
            S.labels[cid] = {"verdict": verdict, "note": note.strip(), "modes": flags}
            save_autosave()
            st.success("Saved")

st.divider()
st.subheader("3. Export Golden Dataset")
labelled = [c for c in S.calls if S.labels.get(c["call_id"], {}).get("verdict")]
st.write(f"{len(labelled)} labelled calls")


def build_rows():
    rows = []
    for c in labelled:
        l = S.labels[c["call_id"]]
        rows.append({
            "call_id": c["call_id"], "transcript": to_text(c), "verdict": l["verdict"],
            "note": l["note"], "failure_modes": [m for m, v in l["modes"].items() if v],
            "expected_amounts": c.get("expected_amounts", []),
        })
    return rows


if labelled:
    rows = build_rows()
    jsonl = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["call_id", "verdict", "note", "failure_modes", "transcript"])
    for r in rows:
        w.writerow([r["call_id"], r["verdict"], r["note"], ";".join(r["failure_modes"]), r["transcript"]])
    # promptfoo tests file: one test per call with human label stored as metadata
    tests = [{"description": r["call_id"],
              "vars": {"transcript": r["transcript"], "expected_amounts": r["expected_amounts"]},
              "metadata": {"human_verdict": r["verdict"], "human_modes": r["failure_modes"]}} for r in rows]
    a, b, c = st.columns(3)
    a.download_button("golden_dataset.jsonl", jsonl, "golden_dataset.jsonl", "application/jsonl")
    b.download_button("golden_dataset.csv", buf.getvalue(), "golden_dataset.csv", "text/csv")
    c.download_button("promptfoo_tests.json", json.dumps(tests, ensure_ascii=False, indent=1),
                      "promptfoo_tests.json", "application/json")
    from collections import Counter
    cnt = Counter(m for r in rows for m in r["failure_modes"])
    if cnt:
        st.bar_chart(dict(cnt))
