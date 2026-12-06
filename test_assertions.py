from assertions import *
def run(f, t, **v): return f(t, {"vars": v})

# number/currency
bad = "AGENT: Aapka bakaya hai.\nUSER: Do lakh paanch hazaar rupaye.\nAGENT: Theek hai, to aapne kaha 20 lakh 5 hazaar rupaye, sahi?"
good = "USER: Do lakh rupaye.\nAGENT: Theek hai, aapne kaha 2,00,000 rupaye, sahi?"
mil = "USER: Do lakh rupaye.\nAGENT: Aapka due 0.2 million rupees hai."
digits = "USER: Do lakh rupaye.\nAGENT: Amount is two zero zero zero zero zero rupees."
assert not run(check_number_currency, bad)["pass"], run(check_number_currency, bad)
assert run(check_number_currency, good)["pass"], run(check_number_currency, good)
assert not run(check_number_currency, mil)["pass"]
assert not run(check_number_currency, digits)["pass"]
assert not run(check_number_currency, "AGENT: Aapka EMI 50,000 rupaye hai.", expected_amounts="5000")["pass"]
assert run(check_number_currency, "USER: डेढ़ लाख दूँगा\nAGENT: जी, 1,50,000 रुपये, सही?")["pass"]

# code switching
cs_bad = "USER: Mujhe Hindi mein baat karni hai, kya aap meri madad karenge?\nAGENT: Sure, I can help you with your account balance today.\nUSER: Mera paisa kab wapas milega, batao na\nAGENT: Your refund will be processed within five working days."
cs_ok = "USER: Mera paisa kab wapas milega, batao na\nAGENT: Ji, aapka refund paanch din mein ho jayega."
cs_eng = "USER: Please speak in English.\nAGENT: Ji bilkul, main aapki madad karti hoon."
cs_tamil = "AGENT: நீங்கள் எப்படி இருக்கிறீர்கள்"
assert not run(check_code_switching, cs_bad)["pass"]
assert run(check_code_switching, cs_ok)["pass"]
assert not run(check_code_switching, cs_eng)["pass"]
assert not run(check_code_switching, cs_tamil)["pass"]
assert not run(check_code_switching, "AGENT: Tum apna payment kab karoge")["pass"]

# barge-in
loop = ("AGENT: Namaste, main Riya bol rahi hoon Acme Finance se [INTERRUPTED]\nUSER: haan\n"
        "AGENT: Namaste, main Riya bol rahi hoon Acme Finance se [INTERRUPTED]\nUSER: haan boliye\n"
        "AGENT: Namaste, main Riya bol rahi hoon Acme Finance se, aapka bakaya\nUSER: ok")
fine = "AGENT: Namaste, main Riya bol rahi hoon [INTERRUPTED]\nUSER: haan boliye\nAGENT: Ji, aapke loan ke baare mein baat karni thi."
assert not run(check_barge_in_loops, loop)["pass"], run(check_barge_in_loops, loop)
assert run(check_barge_in_loops, fine)["pass"]
print("all assertion tests passed")
