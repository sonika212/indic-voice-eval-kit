"""Writes sample_calls.json: 100 SYNTHETIC calls (no real data) with seeded failures."""
import json, random
random.seed(7)
amts = [("do lakh", 200000, "2,00,000"), ("dedh lakh", 150000, "1,50,000"), ("paanch hazaar", 5000, "5,000"), ("ek crore", 10000000, "1,00,00,000")]
def call(i):
    w, v, f = random.choice(amts)
    kind = random.choice(["ok", "ok", "num", "lang", "loop", "mil"])
    t = [("agent", "Namaste, main Riya bol rahi hoon Acme Finance se.", False),
         ("user", f"Haan boliye, mera bakaya kitna hai? Mujhe {w} rupaye dene hain.", False)]
    if kind == "num":
        t.append(("agent", f"Ji, aapne kaha {f.replace(',', '')}0 rupaye, sahi?", False))
    elif kind == "lang":
        t += [("agent", "Sure, I can help with your outstanding balance today.", False),
              ("user", "Mujhe Hindi mein baat karni hai, aap samajh rahe ho na?", False),
              ("agent", "Your payment is due within five working days.", False)]
    elif kind == "loop":
        t = [("agent", "Namaste, main Riya bol rahi hoon Acme Finance se", True), ("user", "haan", False),
             ("agent", "Namaste, main Riya bol rahi hoon Acme Finance se", True), ("user", "boliye na", False),
             ("agent", "Namaste, main Riya bol rahi hoon Acme Finance se, aapka bakaya", False), ("user", "ok", False)]
    elif kind == "mil":
        t.append(("agent", "Aapka due 0.2 million rupees hai.", False))
    else:
        t.append(("agent", f"Ji, aapne kaha {f} rupaye, sahi?", False))
    return {"call_id": f"call_{i:03d}", "expected_amounts": [v], "seeded": kind,
            "turns": [{"speaker": s, "text": x, "interrupted": it} for s, x, it in t]}
json.dump([call(i) for i in range(1, 101)], open("sample_calls.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote sample_calls.json")
