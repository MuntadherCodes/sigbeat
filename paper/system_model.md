# 3. System Model

*Draft v0.1 for the FGCS manuscript. Numbering assumes Introduction (§1) and Related Work (§2) precede it and that §4 presents SIG-φ. Notation is summarised in Table 1 at the end of the section.*

## 3.1 Processes, communication and time

We consider a distributed system composed of a finite set $\Pi = \{p_1, \dots, p_n\}$ of processes, each running on its own node and communicating by message passing over a network that does not partition permanently. Every process is at once a *monitored* process, which emits heartbeats, and a *monitor*, which observes the heartbeats of every other process and maintains a suspicion value for each of them. This all-to-all monitoring role is the one played by the membership layer of Cassandra, Akka Cluster and similar systems, and it is the setting in which accrual detectors are deployed. We write $m$ for a monitor and $p$ for a monitored process when the roles need distinguishing; the results apply to every ordered pair $(m, p)$ with $m \neq p$.

The timing model is the one under which accrual detectors are defined and analysed: the system is *partially synchronous* in the sense of Chandra and Toueg [ref], with bounds on message delay and relative process speed that exist but are unknown and may hold only after an unknown global stabilisation time. Rather than assuming fixed bounds, we assume, as Hayashibara et al. [ref] do, that heartbeat inter-arrival times at a monitor follow a distribution that is *stationary over windows of the order of minutes* and that may change between windows. Nothing in the model requires the distribution to be normal; where a specific distribution appears in §4 it is a modelling choice of the detector, not an assumption about the system.

Every process has a local clock. Clocks are not assumed to be perfectly synchronised, but we assume a bound $\varepsilon$ on the offset between any two clocks that is small relative to the heartbeat period (Assumption A3 below). All arrival-time computations of a detector use the monitor's local clock only; the offset bound is needed solely to interpret the *sender* timestamps that signatures carry, and we make explicit in §4.3 how the detector degrades if the bound is violated.

Heartbeats are emitted by each process at a nominal period $\Delta_{\mathrm{hb}}$ (one second in the systems we target). They may reach a monitor directly or, as in gossip-based membership, by epidemic dissemination through third processes; the model is agnostic about the path. What matters is the *observation sequence*: for each pair $(m, p)$, monitor $m$ observes arrivals of fresh heartbeats of $p$ at local times $a_1 < a_2 < \dots$, where "fresh" means carrying a heartbeat sequence number higher than any previously seen. Inter-arrival times $\delta_i = a_i - a_{i-1}$ therefore include dissemination delay, and their distribution is what a timing-based detector learns.

**Assumption A1 (channels).** Channels are fair-lossy: a message sent infinitely often is received infinitely often; messages are not corrupted, duplicated messages are detected by sequence number and discarded.

**Assumption A2 (heartbeat generation).** A process that has not crashed emits heartbeats at period $\Delta_{\mathrm{hb}}$ from a task that is scheduled by the operating system like any other task of the process. The heartbeat task shares the node's CPU, memory and network with the application, but it does *not* depend on the storage path or on the application's request-processing path. This is the property that makes fail-slow faults invisible to timing-based detection and is stated here as an assumption because it is, in fact, how every heartbeat implementation we know of is built.

**Assumption A3 (clocks).** For any two processes $p, q$ and any time $t$, $|C_p(t) - C_q(t)| \le \varepsilon$ with $\varepsilon \ll \Delta_{\mathrm{hb}}$. In our testbed $\varepsilon < 5\,\mathrm{ms}$ is enforced by NTP against a local reference and checked before every experiment; the analysis in §7 treats a violation as a threat to validity rather than as a modelling assumption.

## 3.2 Failure model

Processes fail in one of two ways.

**Definition 1 (crash-stop).** A process $p$ *crashes* at time $t_c$ if it executes no step after $t_c$. A crashed process emits no further heartbeats and never recovers under that identity (a restarted process is a new incarnation with a new generation number, as in the systems we target).

**Definition 2 (fail-slow fault).** Let $\mathcal{R} = \{\mathrm{cpu}, \mathrm{mem}, \mathrm{disk}, \mathrm{net}\}$ be the resource classes of a node. A *fail-slow fault* is a tuple $(p, r, [t_s, t_e), \sigma)$ meaning that during the interval $[t_s, t_e)$ the effective capacity of resource $r \in \mathcal{R}$ available to process $p$ is reduced to a fraction determined by the severity $\sigma$, while $p$ continues to execute every step of its protocol. The process is *degraded* on $r$ during the interval; a process that is neither crashed nor degraded is *healthy*.

This definition follows the taxonomy of Gunawi et al. [ref], who characterise fail-slow hardware and software faults precisely by the combination of continued liveness with severe performance loss, and the observation of Huang et al. [ref] that such faults exhibit *differential observability*: the component that the failure detector observes (the heartbeat path, Assumption A2) may be entirely unaffected while the components the application depends on are not. Three consequences of Definition 2 shape the rest of the model. First, a degraded process's heartbeats may keep arriving on schedule, so its inter-arrival distribution at any monitor may be statistically indistinguishable from that of a healthy process; the extent to which this holds depends on $r$ and $\sigma$ and is measured, not assumed, in §7. Second, degradation is a property of a *resource* of a node, so a fault has an identity beyond "this process is slow"; a detector may therefore be asked not only whether $p$ is faulty but *on which resource*. Third, a fail-slow fault may convert into a crash (fault conversion in [ref]); the model allows a process to be degraded and then crash, and requires nothing of a detector across the conversion beyond what Definitions 1 and 2 already require.

We exclude Byzantine behaviour. In particular, the self-reports introduced in §3.3 are *honest*: a process never deliberately misreports its state. What the model does *not* exclude, and what the design must confront, is that a self-report produced by a degraded process may be *late, incomplete or absent* precisely because the process is degraded. We make this explicit:

**Assumption A4 (self-report fidelity).** The collection of a resource measurement on process $p$ takes a latency $\ell_p(t)$ that is a non-decreasing function of the degradation of the resources on the collector's own execution path at time $t$, and may become unbounded (the measurement is never produced). Measurements that are produced are correct for the instant at which they were taken.

Assumption A4 replaces the usual dichotomy of "trusted" versus "untrusted" self-reports with a statement about *timeliness*: a degraded node does not lie about its health, but its report of good health may describe a moment that has since passed. This is the assumption under which the staleness-aware corroboration rule of §4.3 is sound, and it is also the reason that the rule is necessary.

**Assumption A5 (fault sparsity).** At any time at most a minority of processes are crashed or degraded. This is the standard assumption under which membership and quorum protocols remain live; our detector does not require it for its own correctness, but the majority-vote variant of the IASO-style baseline in §6 does, and we state it once so that the comparison is on equal terms.

## 3.3 Heartbeats with resource signatures

A conventional heartbeat carries a sequence number and nothing else. In our model a heartbeat from process $p$ may additionally carry a *resource signature*.

**Definition 3 (resource signature).** A resource signature of process $p$ is a tuple $s = (\tau, (v_f, \alpha_f)_{f \in F})$ where $\tau$ is the sender-clock timestamp at which the signature was assembled, $F$ is a fixed set of *signal fields* partitioned into resource classes by a map $\rho: F \to \mathcal{R}$, $v_f$ is the value of field $f$ (or the distinguished value $\bot$ if the field could not be collected), and $\alpha_f \ge 0$ is the *age* of that value at time $\tau$, i.e. $\tau - \alpha_f$ is the instant at which $v_f$ was measured (or $\bot$ if unknown).

Two aspects of Definition 3 are deliberate. Per-field ages, rather than a single timestamp, allow the collector to assemble a signature from sources with different latencies, so that a stalled source (a disk statistics read that blocks behind a saturated device, say) delays or blanks one field without invalidating the others; this is what Assumption A4 predicts will happen, and the encoding makes it visible to the monitor rather than hiding it. And the field set $F$ is fixed and small, so that the signature has a *bounded* size $|s| \le B$ independent of the cluster size and of the node's state; the concrete encoding in §4.1 has $B = 28$ bytes for nine fields spanning the four resource classes.

The observation sequence of §3.1 is extended accordingly: monitor $m$ observes, for process $p$, a sequence of pairs $(a_i, s_i)$ where $s_i$ is the signature carried by the $i$-th fresh heartbeat, or $\bot$ if the heartbeat carried none (a process running an unmodified membership implementation, or a signature that failed to decode). A detector must be well defined on the sequence of arrival times alone; the signature is additional evidence, never a prerequisite. This is what makes a signature-enriched detector deployable incrementally in a mixed cluster.

**Assumption A6 (signature transport).** A signature rides on the heartbeat that follows its assembly; it is neither reordered relative to heartbeats nor delivered without one. Under gossip dissemination the signature is part of the versioned application state that accompanies the heartbeat version, which satisfies this assumption by construction.

## 3.4 Accrual failure detection and its extension

We adopt the accrual failure-detector abstraction of Hayashibara et al. [ref]. Rather than a boolean verdict, a monitor $m$ maintains for each process $p$ a *suspicion level* $\varphi_m^p(t) \in [0, \infty)$ at every local time $t$, with the semantics that $\varphi_m^p(t) = -\log_{10} P_{\mathrm{later}}(t - a_{\mathrm{last}})$, the negative log-probability, under the model learned from past arrivals, that a heartbeat would still be outstanding at $t$ if $p$ were healthy. The application, not the detector, chooses a threshold $\Phi$; the pair (level, threshold) yields a boolean output $\mathrm{susp}_m^p(t) = [\varphi_m^p(t) \ge \Phi]$, and different consumers of the same detector may use different thresholds. The value of the abstraction is that the suspicion level has a *probabilistic meaning* that is independent of the consumer, and that raising the threshold trades detection time against mistake rate along a curve rather than a point.

The extension we propose keeps the abstraction and changes its domain. A *signature-enriched accrual detector* maintains, for each pair $(m, p)$, a *vector* of suspicion levels

$$\boldsymbol{\varphi}_m^p(t) = \big(\varphi_{\mathrm{time}},\ \varphi_{\mathrm{cpu}},\ \varphi_{\mathrm{mem}},\ \varphi_{\mathrm{disk}},\ \varphi_{\mathrm{net}},\ \varphi_{\mathrm{stale}}\big)(t),$$

in which $\varphi_{\mathrm{time}}$ is the classical timing component, each $\varphi_r$ for $r \in \mathcal{R}$ is the accrued suspicion that the values reported for resource $r$ are inconsistent with $p$'s own healthy baseline, and $\varphi_{\mathrm{stale}}$ is the accrued suspicion that the signature itself is later than $p$'s baseline collection latency (Assumption A4 turned into a signal). Every component keeps the same semantics as the scalar, $-\log_{10}$ of a tail probability under the healthy hypothesis, so a component of value 8 means the same thing whatever the signal. Components may be *absent* at a given $t$ — when no signature has been received, when a field was $\bot$, or when the last value is too old to be trusted (§4.3) — and a detector must be well defined on any subset containing $\varphi_{\mathrm{time}}$.

Two outputs are derived from the vector. A *fused level* $\Phi_m^p(t) = \mathcal{F}(\boldsymbol{\varphi}_m^p(t))$, computed by a fusion rule $\mathcal{F}$ that is required to be monotone in every component and to reduce to $\varphi_{\mathrm{time}}$ when it is the only component present, so that existing consumers of $\varphi$ can consume $\Phi$ unchanged and the detector degrades to the classical one in the absence of signatures. And an *attribution* $\mathrm{attr}_m^p(t) \in \mathcal{R} \cup \{\bot\}$, the resource class whose component dominates when $p$ is suspected, or $\bot$ when no component dominates by a margin. §4 specifies the components, three admissible fusion rules and the attribution rule; the model here fixes only what the outputs mean.

## 3.5 Properties

Failure detectors are conventionally judged by the completeness and accuracy properties of Chandra and Toueg [ref], defined for the crash-stop model, and by the quality-of-service metrics of Chen, Toueg and Aguilera [ref]. Both must be reinterpreted when the fault model includes fail-slow faults, because the ground truth against which a suspicion is "correct" now includes intervals in which the process is alive but degraded. We define the relevant notions for the boolean output at a fixed threshold; the QoS metrics are then reported as functions of the threshold.

**Definition 4 (completeness).** A detector satisfies *crash completeness* if every crashed process is eventually and permanently suspected by every healthy monitor. It satisfies *fail-slow completeness at severity $\sigma_0$* if for every fail-slow fault $(p, r, [t_s, t_e), \sigma)$ with $\sigma \ge \sigma_0$ and $t_e - t_s$ larger than some bound, every healthy monitor suspects $p$ at some time in $[t_s, t_e)$.

**Definition 5 (accuracy).** A detector satisfies *eventual strong accuracy* if there is a time after which no healthy process is suspected by any healthy monitor. Healthy is taken in the sense of Definition 2, so that a process that is degraded and later recovers may be suspected during the degradation without violating accuracy.

Timing-based accrual detectors satisfy crash completeness and eventual strong accuracy under partial synchrony, and they satisfy fail-slow completeness *only* for faults that perturb heartbeat timing, which Assumption A2 says is not guaranteed for any resource other than the network path. The property that the signature-enriched extension must preserve is therefore the crash-stop pair, and the property it must add is fail-slow completeness for cpu, mem and disk at severities that leave timing unperturbed. §4.4 argues that the first is preserved by any monotone fusion with $\mathcal{F}(\boldsymbol{\varphi}) \ge \varphi_{\mathrm{time}}$, since every crash is detected by the timing component and the fused level can only be higher, and that eventual strong accuracy is preserved under the additional condition that for a healthy process every resource component is eventually bounded below the threshold — a condition that is a statement about the learned baseline (that it converges, and that the healthy process's signals stay within it) rather than about the system, and which the window and floor parameters of §4.2 control. Whether that condition holds in practice is exactly what the load-spike control of §7 tests.

**Definition 6 (QoS metrics, extended).** For a monitor $m$, a process $p$ and a threshold $\Phi$, following Chen et al. [ref]: the *detection time* $T_D$ of a fault $(p, r, [t_s, t_e), \sigma)$ is the time from $t_s$ to the first transition of $\mathrm{susp}_m^p$ from false to true in $[t_s, t_e)$, and is right-censored at $t_e - t_s$ if no such transition occurs; for a crash at $t_c$ it is the time from $t_c$ to the first such transition. A *mistake* is a transition to true at a time at which $p$ is healthy; the *mistake rate* $\lambda_M$ is the number of mistakes per unit of healthy time, the *mistake duration* $T_M$ the mean length of a mistaken suspicion, the *mistake recurrence time* $T_{MR}$ the mean time between consecutive mistakes, and the *query accuracy probability* $P_A$ the probability that a query of $\mathrm{susp}_m^p$ at a uniformly random healthy time returns false. The *attribution accuracy* is the probability, over fail-slow faults that are detected, that $\mathrm{attr}_m^p$ at the moment of detection equals the injected resource $r$.

The only change to the original definitions is in the ground truth: healthy time excludes degraded intervals, so that a suspicion raised during a fail-slow fault is a detection, not a mistake, and detection time is defined for fail-slow faults with censoring. Because every detector under comparison is evaluated at a range of thresholds, the primary result of §7 is the curve of $\lambda_M$ against $T_D$ per resource class, on which a detector dominates another where its curve lies below.

## 3.6 Problem statement

Given the model above, the problem is to design a failure detector for the pair $(m, p)$ that (i) is a function of the observation sequence $(a_i, s_i)$ and of the monitor's clock only; (ii) satisfies crash completeness and eventual strong accuracy whenever the classical accrual detector does; (iii) achieves fail-slow completeness for every $r \in \mathcal{R}$ at severities for which the classical detector does not, with no statistically significant increase in $\lambda_M$ under healthy load variation; (iv) reports an attribution in $\mathcal{R}$ that is correct with high probability when it suspects a fail-slow fault; and (v) does so with a signature of bounded size $|s| \le B$, sender-side collection cost that is a small constant fraction of one core, and monitor-side cost per heartbeat that is $O(|F|)$. Requirements (ii)–(v) are the four hypotheses H1–H4 of the pre-registered evaluation in §7, stated here in model terms.

---

**Table 1. Notation.**

| Symbol | Meaning |
| --- | --- |
| $\Pi$, $n$ | set of processes, $n = \lvert\Pi\rvert$ |
| $m$, $p$ | a monitor and a monitored process, $m \neq p$ |
| $\Delta_{\mathrm{hb}}$ | nominal heartbeat period |
| $a_i$, $\delta_i$ | $i$-th fresh heartbeat arrival of $p$ at $m$ (monitor clock); inter-arrival $a_i - a_{i-1}$ |
| $C_p(t)$, $\varepsilon$ | local clock of $p$; bound on pairwise clock offset |
| $\mathcal{R}$ | resource classes $\{\mathrm{cpu}, \mathrm{mem}, \mathrm{disk}, \mathrm{net}\}$ |
| $(p, r, [t_s, t_e), \sigma)$ | a fail-slow fault on resource $r$ of $p$ with severity $\sigma$ |
| $\ell_p(t)$ | self-report collection latency of $p$ (Assumption A4) |
| $s = (\tau, (v_f, \alpha_f)_{f\in F})$ | resource signature: sender timestamp, field values and ages |
| $F$, $\rho$, $B$ | signal fields, their resource class map, signature size bound |
| $\varphi_m^p(t)$, $\Phi$ | scalar accrual suspicion level; application threshold |
| $\boldsymbol{\varphi}_m^p(t)$ | suspicion vector (time, cpu, mem, disk, net, stale) |
| $\mathcal{F}$, $\Phi_m^p(t)$ | fusion rule and fused level |
| $\mathrm{attr}_m^p(t)$ | attributed resource class or $\bot$ |
| $T_D$, $\lambda_M$, $T_M$, $T_{MR}$, $P_A$ | Chen–Toueg QoS metrics, extended to fail-slow ground truth |

---

*Editorial notes for the author (delete before submission).* (1) References to insert: Chandra & Toueg 1996; Hayashibara et al. 2004; Chen, Toueg & Aguilera 2002; Gunawi et al. FAST 2018; Huang et al. SoCC 2017 (gray failure / differential observability); Panda et al. ATC 2019 (IASO) for A5. (2) Assumption A4 is the load-bearing novelty of the model — consider promoting it to the introduction's contribution list, since it is what distinguishes "untrusted self-report" from "stale self-report" and justifies both $\varphi_{\mathrm{stale}}$ and the contradiction rule. (3) The accuracy argument in §3.5 is stated informally; if the reviewers are theory-inclined, §4.4 can carry a short proposition with proof for the max fusion (where $\Phi \ge \varphi_{\mathrm{time}}$ holds trivially) and a remark that the weighted-sum fusion does *not* satisfy $\mathcal{F} \ge \varphi_{\mathrm{time}}$ and therefore preserves crash completeness only at a rescaled threshold — this is a real difference between the three fusion rules and worth one sentence in the paper. (4) The censoring in Definition 6 matches the analysis pipeline (Kaplan–Meier when censoring exceeds 20 % of a cell); keep the two consistent if the fault window changes from 120 s.
