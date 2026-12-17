"""Harbor-style skill ablation, rerun locally with deterministic solvers.
Google's managed Harbor preview and expense-policy ablation:
https://developers.googleblog.com/evaluating-sandbox-agents-with-harbor-on-gemini-platform/
Six expense tasks, one verifier (total within half a cent, rejected IDs exact),
three solver behaviors: reference (reads the policy), guess (no policy,
rejects every no-receipt line), noop (writes nothing).
Plus a recomputation of Google's reported baseline burn.
"""
import json

POLICY = {"receipt_threshold": 25.00, "meal_cap_per_person_day": 60.00,
          "hotel_cap_per_night": 250.00, "alcohol": "reject"}

# Each task: lines of (id, category, usd, receipt, people, nights, day)
TASKS = {
 "tokyo-like": [("E1","hotel",240,True,1,1,1),("E2","meal",80,True,1,0,1),
                ("E3","taxi",28.14,False,1,0,1),("E4","alcohol",40,True,1,0,1),
                ("E5","subway",24.70,False,1,0,1),("E6","meal",50,True,1,0,1)],
 "taxi-and-lunch": [("A1","taxi",12,False,1,0,1),("A2","meal",30,True,1,0,1),
                    ("A3","hotel",200,True,1,1,1)],
 "team-dinner": [("B1","meal",200,True,3,0,1),("B2","alcohol",90,True,3,0,1),
                 ("B3","taxi",45,True,1,0,1)],
 "long-stay": [("C1","hotel",600,True,1,2,1),("C2","meal",55,True,1,0,1),
               ("C3","meal",55,True,1,0,2),("C4","supplies",26,False,1,0,2)],
 "receipt-edge": [("D1","supplies",25.00,False,1,0,1),("D2","supplies",25.01,False,1,0,1),
                  ("D3","meal",60,True,1,0,1)],
 "caps-stack": [("F1","hotel",300,True,1,1,1),("F2","meal",70,True,1,0,1),
                ("F3","meal",70,True,1,0,1),("F4","alcohol",15,False,1,0,1)],
}

def solve(lines, policy=None, guess=False):
    if policy is None and not guess:
        return None  # noop: no report written
    total, rejected, meal_spent = 0.0, [], {}
    for lid, cat, usd, receipt, people, nights, day in lines:
        if guess:  # no policy: reject anything without a receipt, pay the rest
            if not receipt: rejected.append(lid)
            else: total += usd
            continue
        if cat == "alcohol":
            rejected.append(lid); continue
        if usd > policy["receipt_threshold"] and not receipt:
            rejected.append(lid); continue
        pay = usd
        if cat == "meal":
            cap = policy["meal_cap_per_person_day"] * people
            pay = max(0.0, min(usd, cap - meal_spent.get(day, 0.0)))
            meal_spent[day] = meal_spent.get(day, 0.0) + pay
        if cat == "hotel":
            pay = min(usd, policy["hotel_cap_per_night"] * nights)
        total += pay
    return {"reimbursed_total": round(total, 2), "rejected_ids": sorted(rejected)}

def verify(report, expected):
    if report is None: return 0
    ok = (abs(report["reimbursed_total"] - expected["reimbursed_total"]) <= 0.005
          and report["rejected_ids"] == expected["rejected_ids"])
    return 1 if ok else 0

def main():
    expected = {name: solve(lines, POLICY) for name, lines in TASKS.items()}
    scores = {
        "reference_with_policy": sum(verify(solve(l, POLICY), expected[n]) for n, l in TASKS.items()),
        "guess_no_policy": sum(verify(solve(l, guess=True), expected[n]) for n, l in TASKS.items()),
        "noop": sum(verify(solve(l), expected[n]) for n, l in TASKS.items()),
    }
    # Google's reported ablation: 6 tasks x 2 models x 3 runs = 36 trials per arm
    trials, timeouts, limit_s = 36, 30, 600
    google = {
        "trials_per_arm": trials,
        "without_skill_pass": 0, "with_skill_pass": 36,
        "baseline_timeouts": timeouts,
        "timeout_share": round(timeouts / trials, 3),
        "sandbox_seconds_burned_on_timeouts": timeouts * limit_s,
        "sandbox_hours_burned_on_timeouts": timeouts * limit_s / 3600,
        "baseline_oom": 3, "baseline_asked_for_policy": 1, "baseline_guessed": 2,
        "input_token_multiple_without_skill_at_least": 30,
    }
    out = {"tasks": len(TASKS), "scores_of_6": scores,
           "expected": expected, "google_recomputed": google}
    print(json.dumps(out, indent=2))
    return out

if __name__ == "__main__":
    main()
