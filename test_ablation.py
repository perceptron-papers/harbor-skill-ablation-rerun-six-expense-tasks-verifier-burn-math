from harbor_ablation import main
out = main()
assert out["scores_of_6"] == {"reference_with_policy": 6, "guess_no_policy": 0, "noop": 0}
assert out["google_recomputed"]["sandbox_hours_burned_on_timeouts"] == 5.0
print("all checks pass")
