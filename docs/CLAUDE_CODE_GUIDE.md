# Supervising the experiment with Claude Code from the terminal

Claude Code reads `CLAUDE.md` at the repository root automatically, so it knows the layout, where each
command runs, the canonical checks and their expected output, and the rules (never destroy, inject, or
edit the protocol unprompted). Seven slash commands in `.claude/commands/` package the routine checks.
`.claude/settings.json` pre-approves read-only SSH and analysis commands and blocks `terraform destroy`,
`terraform apply` and `ansible-playbook`, so Claude Code can check freely but cannot change the cluster
without you doing it yourself.

## Setup — 5 minutes

```
npm install -g @anthropic-ai/claude-code            # or the installer for your platform
cd sigphi-experiment
infra/ssh-config.sh                                 # after terraform apply: makes `ssh c0`, `ssh n07` work
claude                                              # start inside the repository
```

First message to Claude Code, every session:

> Read CLAUDE.md and docs/RUNBOOK.md. We are on <day/step>. The current campaign id is <id>. Do not
> change anything on the cluster unless I say so.

Claude Code works from your laptop; every cluster command it runs is `ssh c0 '...'` or `ssh nXX '...'`.
It never needs to be installed on the droplets.

## The slash commands and when to use them

| Command | When | What it does |
| --- | --- | --- |
| `/preflight` | after `ansible-playbook site.yml`, before the hand tests, and at the start of every campaign day | the ten checks of RUNBOOK week 1 as a pass/fail table with a verdict |
| `/node-check n07` | a node looks wrong; after a hand-tested fault; a droplet was rebooted | service, agent log line, health/metrics, last trace/event lines, leftover faults, PSI, Cassandra errors |
| `/campaign-status c1-2026-09-22` | every hour or two while a campaign runs | orchestrator alive, progress out of 80, per-cell counts, aborted/failed episodes and where they cluster, time remaining, validity forecast |
| `/episode-explain c1-2026-09-22 17` | an episode looks odd; you want to see one fault end-to-end | ground truth, per-monitor transitions, T_D per detector, SIG-φ components and attribution, a plain-language reading |
| `/collect-and-analyze c1-2026-09-22` | the campaign is finished | rsync from c0, sanity counts, `run_analysis.py --sweeps quick`, summary of RESULTS.md |
| `/agreement-check c1-2026-09-22` | once per campaign, before trusting any number | online vs replayed events per monitor (must be ≥ 99 %), Java vs Python replay |
| `/cost` | whenever you wonder | droplet-hours so far from Terraform state, projected remainder, whether to destroy tonight |

## A day in the experiment, with Claude Code

**Provisioning day.** After `terraform apply` and `ansible-playbook site.yml` (you run these; they are
blocked for Claude Code on purpose), run `/preflight`. If a row fails, ask:

> The chrony check failed on n09. Diagnose it and tell me the exact command to fix it; do not run it.

Claude Code will read the troubleshooting table, run `ssh n09 'chronyc sources -v'`, and hand you a
command. Run it, then `/preflight` again.

**Hand-testing faults.** You inject (`ssh n07 'sudo /opt/sigphi/faults/inject.sh disk high'`), then ask:

> Watch n07 from n03 for 60 seconds: every 5 s print the sigphi level, its components, and the
> phi-cassandra level for n07 from n03's /status endpoint. Then tell me whether disk was attributed.

You revert. Then `/node-check n07` to confirm nothing is left behind.

**During a campaign.** Start it yourself on c0 (`nohup ... run ...`), then let Claude Code watch:

> Every 30 minutes for the next 7 hours run /campaign-status c1-2026-09-22 and message me only if an
> episode fails, the clock gate trips, or the orchestrator dies. Otherwise stay quiet.

(In a long-running session Claude Code can loop with a sleep; if you prefer not to leave it running, just
run `/campaign-status` when you come back.) If it reports failures clustering on one node:

> Three aborted episodes all target n11. Run /node-check n11 and tell me if the quiescence gate is timing
> out because of leftover state, without changing anything.

**After a campaign.** On c0 you run `collect` and `overhead`; then `/collect-and-analyze c1-…` and
`/agreement-check c1-…`. Ask follow-ups against the numbers:

> In results/c1-…-analysis/tables, compare median T_D of sigphi and phi-cassandra per cell and list the
> cells where phi-cassandra is censored. Which severities did timing alone catch?

**Before the paper.** With three campaigns collected:

> Run the final analysis (--sweeps full, --jobs 8) into results/final, then summarise RESULTS.md as the
> four hypothesis verdicts and the quantified sentence, and list every flagged cell.

Then, for the writing:

> Draft the "Experimental setup" subsection from docs/PROTOCOL.md §3–§5 and results/final/manifest
> values, in the style of the executive summary, 350 words, no bullet points.

## Prompts that get good answers

* Name the campaign id and the node; Claude Code otherwise has to guess paths.
* Ask for the raw output when something fails ("quote the exact output"), so you can judge it yourself.
* "Do not run anything that changes state" is already in CLAUDE.md, but repeating it when you are in a
  hurry costs nothing.
* For anything statistical, ask it to show the code it used (`python3 - <<'PY' ... PY`) so the number is
  reproducible and can go into the paper's supplementary material.
* If it proposes a change to `detector/` or `analysis/detectors.py`, insist on
  `python3 -m pytest analysis/tests/test_replay_equivalence.py` passing before accepting — the two
  implementations must stay identical.

## What Claude Code must not do (and is configured not to)

`terraform apply/destroy`, `ansible-playbook`, `inject.sh`, `revert.sh`, `systemctl`, editing
`docs/PROTOCOL.md` rules or `orchestration/matrix.yaml` mid-matrix, deleting anything under `results/`.
The settings file denies the first three outright; the rest is a rule in CLAUDE.md that it will follow
unless you explicitly ask in the conversation. If you do want it to act (for example run `revert.sh all`
on a node after a crash), say so in one sentence and it will.

## If Claude Code is not available on the laptop

Everything the slash commands do is plain `ssh` and `python3`; the command files in `.claude/commands/`
are readable checklists and can be followed by hand or pasted into any assistant.
