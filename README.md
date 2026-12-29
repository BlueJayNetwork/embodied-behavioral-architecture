# A Recursive, Experience-Weighted Behavioral Architecture for Lifelike Embodied AI (v6.3)

**Unified Production Specification, Mathematical Errata, and IEEE-754 `float64` Reference Implementation**

[![Version](https://img.shields.io/badge/Specification-v6.3_Unified_Release-blue.svg)](#)
[![Precision](https://img.shields.io/badge/Precision-IEEE--754_float64-green.svg)](#)
[![License](https://img.shields.io/badge/License-Free_Tier_%2B_1%25_Commercial-orange.svg)](LICENSE.md)

---

## Overview

Most robotics teams treat personality as a cosmetic layer—a set of pre-scripted voice lines or static LLM system prompts. When placed in real homes or high-stakes environments alongside humans, static prompt wrappers suffer from "light-switch moods," memory amnesia, and mood-dependent safety latency.

This repository provides the **Revision 6.3 Unified Production Specification** and a zero-dependency **Python reference engine** implementing a deterministic, $O(1)$ recursive behavioral regulator and decoupled safety supervisor for embodied AI.

### Core Design Principles
1. **Path Dependency (History Matters):** Identical robots diverge into distinct individuals based on lived experience without erasing history.
2. **Bell-Curve Normalcy (Homeostatic Center):** Emotional states cluster naturally around a dynamic center peak ($\mu = P_n$) rather than sitting on a rigid flatline.
3. **Emotional Momentum:** Gradual transitions governed by clock-invariant damping ($\alpha(\Delta\tau), \beta(\Delta\tau)$) eliminate abrupt mood flips.
4. **Social Calibration & Adversarial Sanitization:** Weighs interactions by relationship ($R_{\text{stranger}} = 0.15$ vs. $R_{\text{caregiver}} = 1.20$) while neutralizing negative API manipulation ($R_{\text{raw}} < 0 \Rightarrow E_n = 0$).
5. **Outward Quiet Respect + Deterministic Silent Vigilance:** Mirrors household sleep cycles ($\xi_n = 0$ at night) while running an isolated background safety monitor ($T_{\text{safe},n} = 1$) whose emergency reflex latency never depends on prior mood.
6. **True 5-Knob Calibration Interface:** Internal ratios are locked via dimensionless invariants; deploying a new robot archetype requires tuning strictly five top-level parameters.

---

## True 5-Knob Archetype Calibration Interface

Keep Equations 1–2, the deterministic safety bypass, and all dimensionless invariants locked in firmware. Instantiating a new archetype requires specifying only five parameters:

| Knob | Parameter | Symbol | Elderly Companion | K2 Sherpa Bot | House Companion |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | **Tolerance Bounds** | $[-P_{\max}, +J_{\max}]$ | `[-1.5, +1.5]` | `[-5.0, +1.1]` | `[-1.3, +1.6]` |
| **2** | **Plasticity Rate** | $\eta$ | `0.05` | `0.04` | `0.05` |
| **3** | **Negative Escalation** | $\kappa_{\text{neg}} > 1$ | `1.30` | `1.60` | `1.35` |
| **4** | **Stillness / Blueprint Window** | $T_{\text{limit}}$ | `64800 s` (18 hr) | `600 s` (10 min) | `64800 s` (18 hr) |
| **5** | **Sampling Clock** | $\Delta\tau$ | `1.0 s` | `1.0 s` | `1.0 s` |

---

## Repository Structure

```text
├── README.md                                  # Project overview, 5-knob table & quickstart
├── LICENSE.md                                 # Free Tier + 1% Commercial Royalty License
├── behavioral_engine_v63.py                   # Standalone float64 Python reference engine & tests
└── docs/
    ├── whitepaper_v63.pdf                     # Technical Whitepaper & Errata (Revision 6.3)
    └── behavioral_architecture_v63_python.pdf # Formatted Code & Verification Document
```

---

## Quickstart

Requires **Python 3.10+** (standard library only, zero external dependencies):

```bash
python behavioral_engine_v63.py
```

### Example Usage

```python
from behavioral_engine_v63 import ArchetypeConfig, EmbodiedBehavioralEngine, SocialRole

elderly_cfg = ArchetypeConfig(
    name="Elderly Companion",
    p_max=1.5,
    j_max=1.5,
    eta=0.05,
    kappa_neg=1.3,
    t_limit=18.0 * 3600.0,
    dt=1.0,
)

engine = EmbodiedBehavioralEngine(elderly_cfg)
state = engine.step(s_raw=0.75, r_raw=1.20, role=SocialRole.CAREGIVER, category="greeting")
print(f"Baseline P_n: {state['P_n']:.4f} | Momentary B_n: {state['B_n']:.4f}")
```

---

## Licensing & Commercial Terms

* **Free Tier:** Free for academic research, personal/hobbyist experimentation, non-profits, and commercial entities under **$1,000,000 USD** in annual gross revenue/funding.
* **Commercial Tier (1% Rule):** Commercial deployments by organizations exceeding **$1,000,000 USD** require a commercial license with a **1.0% gross revenue royalty** (or negotiated enterprise flat fee). See [`LICENSE.md`](LICENSE.md) for full terms.
