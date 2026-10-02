Explain what the detectors did during one episode. Arguments: `<campaign-id> <episode-id>` = $ARGUMENTS.
Work from the collected results on the laptop under `results/<campaign-id>/` if present, otherwise read from c0 (`/opt/sigphi/results/<campaign-id>/`, and the live node logs `/var/log/sigphi/events.jsonl` on the monitors if the campaign has not been collected yet — prefer the collected copy).

1. Find the episode's ground-truth line (last line for that episode_id in ground_truth.jsonl): target, fault, severity, t_start, t_end.
2. For each monitor (every Cassandra node except the target), list the `transition` lines for that target with t_start − 30 s < t < t_end + 90 s, per detector. Use `python3` with the json module; do not eyeball JSONL.
3. Compute per detector: first T→S after t_start (T_D in seconds, or "censored"), and whether it flapped (more than 2 transitions in the fault window).
4. For sigphi, print the component vector at the first transition and the attribution; say whether the attribution matches the injected resource.
5. Print the median over monitors and the first-monitor T_D per detector as a small table.
6. Explain the picture in a paragraph: which detectors saw it, how early, whether timing-based detectors could see it at all (they should not for cpu/mem/disk at low/med severity), and anything odd (a monitor that never detected, a mistake on another target during the window).

If the episode is a control (crash or spike), adapt: for crash, all detectors should transition; for spike, count mistakes (T→S on any healthy target) per detector during the spike window.
