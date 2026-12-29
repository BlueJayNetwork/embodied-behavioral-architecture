"""
Reference Implementation & Verification Suite
A Recursive, Experience-Weighted Behavioral Architecture for Lifelike Embodied AI
Specification: Revision v6.3 (Unified Production Release)
License: Free Tier (< $1M Revenue/Funding) | 1% Commercial Gross Revenue Royalty
"""

from dataclasses import dataclass, field
from enum import Enum
import math
import random
from typing import Dict, Optional, Tuple


class MemoryMode(str, Enum):
    EPISODE_GATED = "EPISODE_GATED"
    CONTINUOUS = "CONTINUOUS"


class SocialRole(str, Enum):
    STRANGER = "Stranger"
    ACQUAINTANCE = "Acquaintance"
    CAREGIVER = "Caregiver"
    THREAT = "Threat"


@dataclass(frozen=True)
class ArchetypeConfig:
    """True 5-Knob Archetype Calibration Interface (Section 3)."""
    name: str
    p_max: float                  # Knob 1a: Asymmetric pain floor magnitude (> 0)
    j_max: float                  # Knob 1b: Asymmetric joy ceiling magnitude (> 0)
    eta: float                    # Knob 2: Plasticity rate
    kappa_neg: float              # Knob 3: Negative escalation exponent (> 1.0)
    t_limit: float                # Knob 4: Maximum stillness threshold (seconds)
    dt: float                     # Knob 5: Sampling clock tick interval (seconds)
    mode: MemoryMode = MemoryMode.EPISODE_GATED
    seed: Optional[int] = 42

    def __post_init__(self):
        if self.p_max <= 0.0 or self.j_max <= 0.0:
            raise ValueError("p_max and j_max must be strictly positive.")
        if self.kappa_neg <= 1.0:
            raise ValueError("kappa_neg must be strictly > 1.0.")
        if self.dt <= 0.0:
            raise ValueError("dt must be strictly positive.")


# Locked Standardized Dimensionless Invariants (Section 3 Table)
TAU_REF: float = 1.0
ALPHA_0: float = 0.60
BETA_0: float = 0.25
T_HALF_LIFE: Tuple[float, float, float] = (2.0 * 3600.0, 7.0 * 86400.0, 180.0 * 86400.0)
EPSILON: float = 0.001
TAU_EP_NORM: float = 60.0
THETA_EP_ON: float = 0.20
THETA_EP_OFF: float = 0.05
T_REFRAC: float = 10.0
THETA_DEAD: float = 0.05
KAPPA_H: float = 0.25
T_REC: float = 30.0 * 60.0
T_TILDE_MAX: float = 60.0
THETA_CRIT: float = 0.90

CANONICAL_ROLE_WEIGHTS: Dict[SocialRole, float] = {
    SocialRole.STRANGER: 0.15,
    SocialRole.ACQUAINTANCE: 0.50,
    SocialRole.CAREGIVER: 1.20,
    SocialRole.THREAT: 1.50,
}


def clamp(val: float, low: float, high: float) -> float:
    return max(low, min(high, val))


def sign(val: float) -> float:
    if val > 0.0:
        return 1.0
    if val < 0.0:
        return -1.0
    return 0.0


@dataclass
class BehavioralState:
    """IEEE-754 float64 state accumulators and latches."""
    a_n: float = 0.0                                  # Lossless autobiographical accumulator
    m_k: Tuple[float, float, float] = (0.0, 0.0, 0.0) # K=3 transient memory banks
    p_n: float = 0.0                                  # Character baseline
    b_n: float = 0.0                                  # Current momentary state
    b_prev1: float = 0.0                              # B_{n-1}
    b_prev2: float = 0.0                              # B_{n-2}
    t_n: float = 0.0                                  # Continuous stimulus duration (s)
    s_tilde_prev: float = 0.0                         # Previous deadband-filtered stimulus
    q_n: int = 0                                      # Active episode state {0, 1}
    e_peak: float = 0.0                               # Peak-hold register
    reset_e_peak_next: bool = False                   # Post-commit peak reset flag
    dt_commit: float = T_REFRAC                       # Elapsed time since last episode commit
    t_safe_prev: int = 0                              # Previous T_{safe,n-1}
    habituation: Dict[str, float] = field(default_factory=dict)


class EmbodiedBehavioralEngine:
    """
    Deterministic, clock-invariant O(1) behavioral regulator implementing
    Equations 1 & 2, peak-hold episode gating, and decoupled safety bypass.
    """

    def __init__(self, config: ArchetypeConfig):
        self.cfg = config
        self.state = BehavioralState()
        self.rng = random.Random(config.seed)

        m0 = ALPHA_0 + BETA_0
        if m0 > 0.0:
            m_dt = m0 ** (self.cfg.dt / TAU_REF)
            self.alpha_dt = m_dt * (ALPHA_0 / m0)
            self.beta_dt = m_dt * (BETA_0 / m0)
        else:
            self.alpha_dt = 0.0
            self.beta_dt = 0.0

        self.gamma_k = tuple(
            2.0 ** (-self.cfg.dt / t_half) for t_half in T_HALF_LIFE
        )

    def _c_perm(self, u: float) -> float:
        return 0.25 * self.cfg.j_max if u >= 0.0 else 0.25 * self.cfg.p_max

    def _c_char(self, u: float) -> float:
        return 0.50 * self.cfg.j_max if u >= 0.0 else 0.50 * self.cfg.p_max

    def compute_baseline(self, a_n: float, m_k: Tuple[float, float, float]) -> float:
        """Equation 1 (v6.3): Two-Stage Smoothly Saturated Character Baseline."""
        c_p = self._c_perm(a_n)
        perm_term = c_p * math.tanh((EPSILON * a_n) / c_p)
        u_n = perm_term + (1.0 - EPSILON) * sum(m_k)
        c_c = self._c_char(u_n)
        return c_c * math.tanh(u_n / c_c)

    def step(
        self,
        s_raw: float,
        r_raw: float = 0.15,
        role: SocialRole = SocialRole.STRANGER,
        category: str = "general",
        t_still: float = 0.0,
        is_sleeping: bool = False,
        f_arrest: Optional[int] = None,
    ) -> dict:
        """Advance the behavioral and safety state machine by one tick dt."""
        st = self.state
        dt = self.cfg.dt

        if st.reset_e_peak_next:
            st.e_peak = 0.0
            st.reset_e_peak_next = False

        # 1. Input Clamping & Deadband Perception Filter
        s_n = clamp(float(s_raw), -1.0, 1.0)
        s_tilde = sign(s_n) * max(0.0, abs(s_n) - THETA_DEAD)

        # 2. Dimensionless Duration t_tilde_n
        if s_tilde != 0.0 and sign(s_tilde) == sign(st.s_tilde_prev):
            t_n = st.t_n + dt
        elif s_tilde != 0.0 and sign(s_tilde) != sign(st.s_tilde_prev):
            t_n = dt
        else:
            t_n = 0.0
        t_tilde = t_n / TAU_REF

        # 3. Unified R_k Sanitization & Adversarial Contract
        a_adv = 1 if (r_raw < 0.0 or role == SocialRole.THREAT) else 0
        r_eff = abs(float(r_raw))
        if a_adv == 1:
            r_eff = max(1.0, r_eff)

        # 4. Per-Category Habituation H_{c,n}
        h_prev = st.habituation.get(category, 1.0)
        decay_h = 2.0 ** (-dt / T_REC)
        stim_inc = KAPPA_H * (dt / TAU_REF) if s_tilde > 0.0 else 0.0
        h_cn = 1.0 + (h_prev - 1.0) * decay_h + stim_inc
        st.habituation[category] = h_cn

        # 5. Archetype-Scaled Event Impulse E_n
        if s_tilde > 0.0:
            if a_adv == 0:
                e_n = (
                    self.cfg.j_max
                    * r_eff
                    * ((s_tilde * math.log(1.0 + t_tilde)) / h_cn)
                )
            else:
                e_n = 0.0
        elif s_tilde < 0.0:
            dur_capped = min(t_tilde, T_TILDE_MAX)
            e_n = (
                -self.cfg.p_max
                * r_eff
                * abs(s_tilde)
                * (dur_capped ** self.cfg.kappa_neg)
            )
        else:
            e_n = 0.0

        # 6. Deterministic Safety Trigger T_{safe,n}
        t_safe = 1 if (s_n <= -THETA_CRIT or t_still >= self.cfg.t_limit) else 0
        if f_arrest is None:
            f_arrest_val = 1 if (t_safe == 1 and st.t_safe_prev == 0) else 0
        else:
            f_arrest_val = int(bool(f_arrest))

        # 7. Race-Free Episode Gate & Safety-Commit Latch
        l_safe = 1 if (f_arrest_val == 1 and st.dt_commit >= T_REFRAC) else 0
        q_prev = st.q_n
        if t_safe == 1 or l_safe == 1 or abs(s_n) <= THETA_EP_OFF:
            q_n = 0
        elif abs(s_n) >= THETA_EP_ON and st.dt_commit >= T_REFRAC:
            q_n = 1
        else:
            q_n = q_prev

        i_ep = 1 if (l_safe == 1 or (q_prev == 1 and q_n == 0 and t_safe == 0)) else 0

        # 8. Peak-Hold Register E_{peak,n}
        if q_n == 0 and q_prev == 0:
            e_peak = 0.0
        else:
            e_peak = e_n if abs(e_n) >= abs(st.e_peak) else st.e_peak

        # 9. O(1) Memory Update (A_n and K=3 M_{k,n})
        if l_safe == 1:
            e_mem = -self.cfg.p_max
        elif self.cfg.mode == MemoryMode.EPISODE_GATED:
            e_mem = clamp(e_peak, -self.cfg.p_max, self.cfg.j_max)
        else:
            e_mem = clamp(e_n, -self.cfg.p_max, self.cfg.j_max)

        rho_n = (e_mem / self.cfg.j_max) if e_mem >= 0.0 else (abs(e_mem) / self.cfg.p_max)
        rho_n = clamp(rho_n, 0.0, 1.0)

        if self.cfg.mode == MemoryMode.EPISODE_GATED:
            w_int = self.cfg.eta * float(i_ep)
        else:
            w_int = self.cfg.eta * (dt / TAU_EP_NORM)

        a_next = st.a_n + w_int * e_mem

        route_1 = 1.0 if (0.0 < rho_n < 0.25) else 0.0
        route_2 = 1.0 if (0.25 <= rho_n < 0.75) else 0.0
        route_3 = 1.0 if (rho_n >= 0.75) else 0.0
        routes = (route_1, route_2, route_3)

        m_next = tuple(
            self.gamma_k[k] * st.m_k[k] + w_int * e_mem * routes[k]
            for k in range(3)
        )

        # 10. Equation 1: Updated Character Baseline P_n
        p_n = self.compute_baseline(a_next, m_next)

        # 11. Equation 2: Momentary State B_n & Decoupled Safety Hard-Lock
        if is_sleeping:
            xi_n = 0.0
        else:
            sigma_task = 0.02 * min(self.cfg.p_max, self.cfg.j_max) * math.sqrt(dt / TAU_REF)
            xi_n = self.rng.gauss(0.0, sigma_task)

        b_raw = clamp(
            (1.0 - self.alpha_dt - self.beta_dt) * p_n
            + self.alpha_dt * st.b_n
            + self.beta_dt * st.b_prev1
            + e_n
            + xi_n,
            -self.cfg.p_max,
            self.cfg.j_max,
        )
        b_n = -self.cfg.p_max if t_safe == 1 else b_raw

        st.a_n = a_next
        st.m_k = m_next
        st.p_n = p_n
        st.b_prev2 = st.b_prev1
        st.b_prev1 = st.b_n
        st.b_n = b_n
        st.t_n = t_n
        st.s_tilde_prev = s_tilde
        st.q_n = q_n
        st.e_peak = e_peak
        st.t_safe_prev = t_safe
        if i_ep == 1:
            st.dt_commit = 0.0
            st.reset_e_peak_next = True
        else:
            st.dt_commit += dt

        return {
            "P_n": p_n,
            "B_n": b_n,
            "E_n": e_n,
            "E_peak": e_peak,
            "E_mem": e_mem,
            "I_ep": i_ep,
            "L_safe": l_safe,
            "T_safe": t_safe,
            "A_n": a_next,
            "M_k": m_next,
        }


def run_verification_suite() -> None:
    elderly_cfg = ArchetypeConfig(
        name="Elderly Companion",
        p_max=1.5,
        j_max=1.5,
        eta=0.05,
        kappa_neg=1.3,
        t_limit=18.0 * 3600.0,
        dt=1.0,
    )
    k2_cfg = ArchetypeConfig(
        name="K2 Sherpa Bot",
        p_max=5.0,
        j_max=1.1,
        eta=0.04,
        kappa_neg=1.6,
        t_limit=600.0,
        dt=1.0,
    )

    bot = EmbodiedBehavioralEngine(elderly_cfg)

    out = bot.step(s_raw=0.04, r_raw=1.20, role=SocialRole.CAREGIVER)
    assert out["E_n"] == 0.0, "Deadband failed to suppress sub-threshold drift."

    bot.step(s_raw=0.65, r_raw=1.20, role=SocialRole.CAREGIVER, category="greeting")
    peak_step = bot.step(s_raw=0.80, r_raw=1.20, role=SocialRole.CAREGIVER, category="greeting")
    close_step = bot.step(s_raw=0.0, r_raw=1.20, role=SocialRole.CAREGIVER, category="greeting")
    assert close_step["I_ep"] == 1, "Episode gate failed to commit on threshold drop."
    assert math.isclose(close_step["E_mem"], peak_step["E_n"]), "Peak-hold failed to capture peak."

    adv_out = bot.step(s_raw=0.90, r_raw=-2.50, role=SocialRole.STRANGER)
    assert adv_out["E_n"] == 0.0, "Adversarial sign sanitization failed."

    safe_out = bot.step(s_raw=0.0, t_still=18.0 * 3600.0)
    assert safe_out["T_safe"] == 1 and safe_out["B_n"] == -elderly_cfg.p_max

    sherpa = EmbodiedBehavioralEngine(k2_cfg)
    s_out = sherpa.step(s_raw=-0.50, r_raw=1.20, role=SocialRole.CAREGIVER)
    assert -k2_cfg.p_max <= s_out["B_n"] <= k2_cfg.j_max
    print("All v6.3 invariants, latches, and safety hard-locks verified.")


if __name__ == "__main__":
    run_verification_suite()
