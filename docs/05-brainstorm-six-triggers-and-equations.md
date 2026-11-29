# Automated Portfolio Rebalancing Checker: Brainstorm (v4)

For Claire's Wharton Global High School Investment Competition final report and case study (volatile portfolio section).
**v3:** now based on the case study (Laura Gao) and the team's Investment Policy Statement (IPS). Section A's numbers fill in Trigger 5. Trigger 6 is tied to the 2031 co-sponsor deadline, and a new Section 3 shows how the checker can produce the facility contribution range the case asks for.
**v4:** Section A and Section B are kept strictly separate throughout. The triggers apply to Section B only.

> **Scope rule: two separate portfolios, never merged.**
> - **Section A (Yin)** is funded by the **\$300,000 deposit at the start of 2027**. It has its own holdings and targets, and it rebalances quarterly under the IPS.
> - **Section B (Yang)** is funded by the **\$150,000 deposit at the start of 2028**. It has its own holdings and targets.
> - **The six triggers and the rebalancing checker apply to Section B only**, unless a trigger explicitly says otherwise. Weights, drift, and optimizations are always calculated within one section, never on a combined A plus B portfolio.
> - **Trigger 5 is the only exception.** It reads Section A's value to decide whether Section B should support it. Any support **moves money from one section to the other but does not combine them**: each section keeps its own accounting, holdings, and targets after the move.

All numbers marked *example* are made up to illustrate the math. They aren't market data.

---

## 0. Case and portfolio setup

**Client and goals (from the case study and IPS):**
- Laura invests **\$300,000 at the start of 2027** (Section A, "Yin") and **\$150,000 at the start of 2028** (Section B, "Yang"). There are no other additions or withdrawals before 2033.
- **Operating commitment:** ten payments of **\$50,000**, at the start of each year from 2033 to 2042, fixed (not adjusted for inflation). They must be funded with a high degree of certainty, from the portfolio only.
- **Facility contribution:** whatever can responsibly be contributed in 2033 after the operating reserve is set aside.
- **Co-sponsors:** in **2031**, Laura has to tell co-sponsors a credible dollar *range* for her 2033 contribution, with a stated confidence level.
- Taxes are ignored, and gains or losses from the WInS trading period don't count toward the long-term projections.
- **IPS rule:** rebalance both sections quarterly, and Section B also rebalances when broad-market events trigger it. The six triggers below are that event layer.

**Section A (Yin):** large-cap, dividend-growing, low-beta ETFs and stocks. The IPS projects about \$450,000 by 2033, which then moves into T-bills yielding 2–3% to pay the \$50,000 a year.

**Section A (Yin), as given:** funded by the \$300,000 deposit at the start of 2027.

| Holding | Role | Target weight | Dollars at \$300k |
|---|---|---|---|
| NVDA (Nvidia) | Large-cap growth stock | 5% | \$15,000 |
| V (Visa) | Large-cap, dividend-growing stock | 5% | \$15,000 |
| KO (Coca-Cola) | Large-cap, low-beta dividend stock | 5% | \$15,000 |
| SCHD | Schwab US Dividend Equity ETF | 25% | \$75,000 |
| SCHY | Schwab International Dividend Equity ETF | 10% | \$30,000 |
| VIG | Vanguard Dividend Appreciation ETF | 15% | \$45,000 |
| VO | Vanguard Mid-Cap ETF | 30% | \$90,000 |
| SGOV | 0–3 month Treasury bill ETF (liquidity) | 5% | \$15,000 |
| **Total** | | **100%** | **\$300,000** |

*Notes:* Section A is rebalanced quarterly to these weights under the IPS. It is **not** covered by the six triggers. The checker only reads Section A's total value $A_t$, for Trigger 5. Two holdings fit the "large-cap, low-beta" description less well, which is worth noting in the IPS review: VO (30%) is a mid-cap fund, and NVDA has a much higher beta than the rest.

**Section A goal narrative (for the final report):**

> Section A (Yin) is funded by Laura's \$300,000 deposit at the start of 2027 and is built to grow to about **\$450,000 by the start of 2033** through large-cap, dividend-growing, low-beta holdings. That target comes directly from the operating commitment. From 2033 through 2042, Laura makes ten \$50,000 payments, one at the start of each year, from a dedicated operating reserve. To secure those payments, the reserve moves entirely into SGOV (short-term U.S. Treasury bills) at the start of 2033, earning about 2–3% a year. At the midpoint of that range, 2.5%, the amount needed in 2033 to fund all ten payments is about \$450,000. Any value in Section A above that \$450,000 goes toward Laura's facility contribution. This matches the IPS, which says Section A moves into short-term T-bills yielding 2–3% to make the payments.

Supporting math (an annuity due, since each payment comes at the start of the year):
$$
R_{2033} = \sum_{k=0}^{9}\frac{50{,}000}{(1.025)^k} \approx \$448{,}543 \approx \$450{,}000, \qquad \text{required growth} = \left(\tfrac{450{,}000}{300{,}000}\right)^{1/6} - 1 \approx 7.0\%\ \text{a year}
$$
$$
\text{Facility contribution from Section A} = \max\left(0,\ A_{2033} - 450{,}000\right)
$$
*Sensitivity, useful for the "high degree of certainty" discussion:* if T-bill yields average 2% instead, the reserve needed is about \$458,112. At 3%, it's about \$439,305. Treasury bills carry essentially no default risk, so the remaining uncertainty is what yield the reserve earns as the bills roll over.

**Section B (Yang), as given:**

| Holding | Role | Target weight $w^*$ |
|---|---|---|
| SPMO | S&P 500 Momentum ETF | 35% |
| QUAL | MSCI USA Quality ETF | 40% |
| Growth basket ($G$) | Targeted growth stocks matched to the client's goals and fields | 20% |
| SGOV | 0–3 month Treasury bill ETF (liquidity) | 5% |

Investment horizon: 2028 to 2033 (about five years), with a move toward a more conservative allocation starting around 2031.
Section B's job: growth from 2028 to 2033 that funds the facility contribution, and a backup for Section A if it falls short.

**Notation:** $V_t$ is Section B's value at time $t$, $w_{i,t}$ is holding $i$'s current weight, $P_t$ is a price or index level, $r$ is a return, $\Sigma$ is the covariance matrix, and $\mu$ is the vector of expected returns.

---

## 1. What the checker does

*Scope: Section B only. Section A appears only as an input to Trigger 5.*

1. **Load** holdings, cash, and price history (from the competition's stock simulator, WInS, plus a free price source such as `yfinance`), and fundamentals (EPS, ROE, debt, P/E) where available.
2. **Compute** the inputs for each trigger: drawdown, relative performance, fundamental scores, valuation multiples, the funding gap, and time left to the horizon.
3. **Test** the six decision rules below. Each returns *Hold*, *Watch*, or *Act*.
4. **Optimize** the new weights for any trigger that fires, using the math paired with that trigger.
5. **Check** the result against competition trading rules and the Investment Policy Statement (IPS) limits, and round to whole shares.
6. **Report and log** each trade, its reason, and the timestamp as evidence for the final report.

---

## 2. Claire's six triggers: rule, action, optimization

### Trigger 1: Market correction
> *If the S&P declines 10 to 15% from its recent peak, review equity valuations and consider deploying SGOV across the entire portfolio.*

*Scope:* "the entire portfolio" here means all of **Section B's** holdings (SPMO, QUAL, and the growth basket), using Section B's own SGOV. Section A's SGOV is not touched.

**Decision rule (drawdown from the 252-trading-day peak):**
$$
DD_t = 1 - \frac{P^{SPX}_t}{\max_{t-252 \le s \le t} P^{SPX}_s}
$$
$$
\text{Signal}_1 =
\begin{cases}
\text{Hold} & DD_t < 0.10 \\
\text{Act (scaled)} & 0.10 \le DD_t \le 0.15 \\
\text{Act (full) + review} & DD_t > 0.15
\end{cases}
$$
Valuation check before deploying, using the forward P/E z-score against its own history:
$$
z^{PE}_t = \frac{PE_t - \overline{PE}_{10y}}{\sigma_{PE,10y}} \quad\Rightarrow\quad \text{deploy only if } z^{PE}_t \le 0.5 \ \text{(equities not still expensive)}
$$

**Action:** use the SGOV reserve to buy equities at lower prices, scaled to the size of the decline and keeping a liquidity floor $w_{floor}$:
$$
f_t = \min\!\left(1,\ \frac{DD_t - 0.10}{0.05}\right), \qquad D_t = f_t\,(w_{SGOV,t} - w_{floor})\,V_t
$$
*Example:* if $DD_t = 12.5\%$, then $f_t = 0.5$, so half of the SGOV above the floor gets deployed.

**Sample optimization (how to split $D_t$):** tilt toward whatever got cheapest compared with its own history:
$$
d_i = D_t \cdot \frac{w^*_i \cdot \left(PE_i^{hist}/PE_i^{now}\right)}{\sum_{j \in \{SPMO,QUAL,G\}} w^*_j \cdot \left(PE_j^{hist}/PE_j^{now}\right)}
$$
*Other reading:* if "deploying SGOV across the entire portfolio" instead means moving the whole portfolio into SGOV for protection, the same $f_t$ sets how much equity to *sell into* SGOV: $w_{SGOV}' = w_{SGOV} + f_t\,(w_{SGOV}^{max} - w_{SGOV})$, with the other weights scaled down proportionally, $w_i' = w_i \cdot \frac{1 - w_{SGOV}'}{1 - w_{SGOV}}$. (See open question 1.)

---

### Trigger 2: Momentum reversal
> *If SPMO underperforms its S&P 500 benchmark for three consecutive months, evaluate reducing momentum exposure and shifting toward quality.*

**Decision rule (monthly excess return):**
$$
x_m = r^{SPMO}_m - r^{SPX}_m
$$
$$
\text{Signal}_2 = \text{Act} \iff x_m < 0 \ \wedge\ x_{m-1} < 0 \ \wedge\ x_{m-2} < 0
$$
Optional filter to ignore tiny misses: also require $\sum_{k=0}^{2} x_{m-k} < -\delta$ (for example $\delta = 1.5\%$).

**Action:** move weight from SPMO to QUAL, keeping the combined momentum-plus-quality sleeve fixed at $c = w_{SPMO} + w_{QUAL} = 75\%$.

**Sample optimization (mean-variance within the sleeve).** Choose $w_M$ (SPMO), with $w_Q = c - w_M$, to maximize
$$
U(w_M) = w_M\mu_M + (c - w_M)\mu_Q - \frac{\lambda}{2}\left[w_M^2\sigma_M^2 + (c-w_M)^2\sigma_Q^2 + 2w_M(c-w_M)\sigma_{MQ}\right]
$$
Setting $dU/dw_M = 0$ gives the closed form
$$
w_M^{*} = \frac{\dfrac{\mu_M - \mu_Q}{\lambda} + c\left(\sigma_Q^2 - \sigma_{MQ}\right)}{\sigma_M^2 + \sigma_Q^2 - 2\sigma_{MQ}}, \qquad w_Q^{*} = c - w_M^{*}
$$
clipped to the bounds $w_M^{min} \le w_M^* \le w_M^{max}$. The momentum signal enters through $\mu_M$: after a reversal, lower SPMO's expected return, $\mu_M' = \mu_M - k\,\left|\sum x\right|$.

*Worked example (made-up inputs):* $\sigma_M = 18\%$, $\sigma_Q = 15\%$, $\rho = 0.9$, so $\sigma_{MQ} = 0.0243$. With $\lambda = 4$, $\mu_M - \mu_Q = 1\%$ after the haircut, and $c = 0.75$:
$$
w_M^* = \frac{0.0025 + 0.75(0.0225 - 0.0243)}{0.0324 + 0.0225 - 0.0486} = \frac{0.00115}{0.0063} \approx 18.3\%
$$
So SPMO goes from 35% to about 18% and QUAL from 40% to about 57%. To avoid a single large jump, the move can be staged: shift $\Delta = \min(\Delta_{max},\ w_M - w_M^*)$ per month (for example $\Delta_{max} = 5$ points) and stop if $x_m$ turns positive.

---

### Trigger 3: Fundamental deterioration
> *If there is significant deterioration in earnings, profitability, or leverage, reassess the quality holdings.*

**Decision rule.** For each quality holding $i$ (QUAL's top holdings, or QUAL's aggregate figures), compare against a year ago:
$$
\Delta EPS_i = \frac{EPS_{i,t}}{EPS_{i,t-4q}} - 1,\quad \Delta ROE_i = ROE_{i,t} - ROE_{i,t-4q},\quad \Delta Lev_i = \frac{Debt}{EBITDA}\Big|_{t} - \frac{Debt}{EBITDA}\Big|_{t-4q}
$$
Count how many conditions fail:
$$
n_i = \mathbb{1}[\Delta EPS_i < -10\%] + \mathbb{1}[\Delta ROE_i < -3\text{ pts}] + \mathbb{1}[\Delta Lev_i > +0.5\times]
$$
$$
\text{Signal}_3 = \begin{cases}\text{Watch} & n_i = 1\\ \text{Act} & n_i \ge 2\end{cases}
$$
Composite alternative (z-scored against peers): $F_i = a_1 z(\Delta EPS_i) + a_2 z(\Delta ROE_i) - a_3 z(\Delta Lev_i)$, with Act when $F_i < -1$.

**Action:** cut or replace deteriorating names, and move the freed weight to the strongest quality names (or keep it in QUAL if holding the ETF).

**Sample optimization (score-tilted weights):**
$$
w_i' = \frac{w_i \, e^{\kappa F_i}}{\sum_j w_j \, e^{\kappa F_j}} \cdot w_{QUAL}
$$
$\kappa$ controls how hard to tilt ($\kappa = 0$ means no change). A holding with $n_i = 3$ can be forced to $w_i' = 0$.

---

### Trigger 4: Technology valuation excess
> *For thematic holdings aligned with client goals, if technology holdings experience substantial valuation expansion unsupported by earnings, consider trimming part of those stocks.*

**Decision rule.** Split each holding's price return into earnings growth plus multiple expansion:
$$
\ln\frac{P_{i,t}}{P_{i,t-12m}} = \underbrace{\ln\frac{EPS_{i,t}}{EPS_{i,t-12m}}}_{\text{earnings}} + \underbrace{\ln\frac{PE_{i,t}}{PE_{i,t-12m}}}_{\text{multiple expansion}}
$$
Multiple-expansion share: $s_i = \dfrac{\ln(PE_{i,t}/PE_{i,t-12m})}{\ln(P_{i,t}/P_{i,t-12m})}$.
$$
\text{Signal}_4 = \text{Act} \iff \ln\frac{PE_{i,t}}{PE_{i,t-12m}} > 0.25 \ \wedge\ s_i > 0.5 \quad \text{or} \quad z^{PE}_{i} > 2
$$
That is, the multiple grew more than about 28% and more than half the gain came from the multiple rather than earnings, or the P/E is more than two standard deviations above its own 5-year average.

**Action:** trim part of the position. Don't exit, because the theme still matches the client's goals.

**Sample optimization (valuation-scaled trim):**
$$
w_i' = w_i \cdot \min\!\left(1,\ \left(\frac{PE_i^{fair}}{PE_{i,t}}\right)^{\gamma}\right), \qquad \text{trim}_i \le \tau_{max}\,w_i
$$
Here $PE_i^{fair}$ is the 5-year median P/E (or a PEG-based fair P/E, $g_i \times PEG^{target}$), $\gamma \in [0.5, 1]$, and $\tau_{max} = 50\%$ so at most half is trimmed per trigger.
Proceeds go back to the growth basket's less-stretched names, or to QUAL if the whole basket is stretched.
*Risk check:* cap each name's share of portfolio risk, $RC_i = \dfrac{w_i(\Sigma w)_i}{w^\top \Sigma w} \le 10\%$.

---

### Trigger 5: Liquidity / retirement funding (Section A and Section B)
> *If Section A falls behind its operating-funding trajectory, evaluate whether Section B should provide additional support.*

*Scope:* this is the only trigger that reaches across both sections. It **reads** Section A's value and can **move money** from Section B to Section A. Moving money between the sections does not combine them: after any transfer, each section keeps its own holdings, targets, and value.

**Where the trajectory comes from.** The operating reserve Laura needs at the start of 2033 is the present value of ten \$50,000 payments made at the start of each year (an annuity due), discounted at the T-bill yield $y$:
$$
R_{2033} = \sum_{k=0}^{9} \frac{50{,}000}{(1+y)^k}
$$
At $y = 2\%$ that's \$458,112, at $2.5\%$ it's \$448,543, and at $3\%$ it's \$439,305. So the IPS's \$450,000 target matches a yield of about 2.5%. A careful choice is to target the 2% figure, about \$458k.

Growing \$300,000 (start of 2027) to about \$450,000 (start of 2033) takes about 7.0% a year: $(450/300)^{1/6} - 1 \approx 6.99\%$. That gives Section A's trajectory:
$$
L_t = 300{,}000 \times 1.07^{\,t-2027}
$$

| Start of year | 2027 | 2028 | 2029 | 2030 | 2031 | 2032 | 2033 |
|---|---|---|---|---|---|---|---|
| $L_t$ (Section A on track) | \$300,000 | \$321,000 | \$343,470 | \$367,513 | \$393,239 | \$420,766 | \$450,219 |

**Decision rule:**
$$
FR_t = \frac{A_t}{L_t}, \qquad G_t = \max(0,\ L_t - A_t)
$$
Because Section A still has time to recover, a more useful test asks whether it can *still reach* the target at a realistic return $g$ (for example 5% a year, below the 7% plan):
$$
\hat{A}_{2033} = A_t\,(1+g)^{\,2033-t}, \qquad \text{Shortfall}_{2033} = \max\left(0,\ R_{2033} - \hat{A}_{2033}\right)
$$
$$
\text{Signal}_5 = \begin{cases}\text{Hold} & FR_t \ge 1\\ \text{Watch} & 0.95 \le FR_t < 1 \ \text{ or } \ \text{Shortfall}_{2033} > 0\\ \text{Act} & FR_t < 0.95 \ \text{ and } \ \text{Shortfall}_{2033} > 0\end{cases}
$$
*Example:* at the start of 2030, Section A is at \$340,000. Then $FR = 340{,}000 / 367{,}513 = 0.925$, so it's in Act territory. At 5% growth it projects to about \$394,000 in 2033, about \$64,000 short of the \$458k reserve.

**Action.** Section B covers the gap, but not necessarily as one immediate transfer. Because nobody withdraws money until 2033, Section B can *earmark* part of its value as a backup to Section A. The earmark stays inside Section B, held in safer assets, until it's needed:
$$
E_t = \frac{\text{Shortfall}_{2033}}{(1+y)^{\,2033-t}} \quad \text{(present value of the projected shortfall, held in SGOV within Section B)}
$$
*Example:* \$64,000 three years out at 2.5% is about \$59,900 earmarked now. The opposite case follows the IPS too: if $A_t$ is well above $L_t$, the excess is available for the facility.

**Sample optimization (which Section B holdings fund the earmark).** Choose sale amounts $s_i \ge 0$ that keep the rest of Section B's mix as close to target as possible:
$$
\min_{s}\ (w' - w^*)^\top \Sigma\,(w' - w^*) \quad \text{s.t.} \quad \sum_i s_i = E_t,\ \ w'_i = \frac{w_i V_t - s_i}{V_t - E_t}
$$
Funding order: Section B's existing SGOV first, then whatever in Section B is most overweight against target.

**How a transfer works if one is made.** If the earmark is actually moved (for example when the reserve is set up in 2033), the amount $T$ leaves Section B as cash and is added to Section A, where it's invested under Section A's own targets:
$$
B_t' = B_t - T, \qquad A_t' = A_t + T
$$
The two sections stay separate afterward. Section B rebalances to *its* targets with $B_t'$, and Section A to *its* targets with $A_t'$.

---

### Trigger 6: Investment horizon transition
> *The investment period runs 2028 to 2033. As the 2031 mark approaches, begin transitioning toward more conservative allocations, likely heavier in quality.*

**Why 2031 matters even more:** 2031 is when Laura tells co-sponsors her contribution range. Cutting Section B's risk from that point narrows the range of possible 2033 outcomes, so the range she announces is more likely to hold. (Separately, and outside this checker, the IPS has Section A move into T-bills by 2033 under its own plan.)

**Decision rule (time to horizon):**
$$
\tau_t = T_{end} - t, \quad T_{end} = 2033, \qquad \text{Signal}_6 = \text{Act} \iff t \ge 2031 \ \ (\text{review starts at } t \ge 2030.75)
$$

**Action:** a glide path that moves from the base weights to conservative weights between 2031 and 2033, rebalanced quarterly:
$$
\alpha_t = \min\!\left(1,\ \max\!\left(0,\ \frac{t - 2031}{2033 - 2031}\right)\right), \qquad w_t = (1-\alpha_t)\,w^{base} + \alpha_t\,w^{cons}
$$
*Example* conservative end point (to confirm with Claire):

| | SPMO | QUAL | Growth | SGOV |
|---|---|---|---|---|
| $w^{base}$ (2028–2030) | 35% | 40% | 20% | 5% |
| $w^{cons}$ (2033, *example*) | 15% | 55% | 10% | 20% |
| Mid-2032 ($\alpha = 0.75$) | 20% | 51.25% | 12.5% | 16.25% |

**Sample optimization (risk-based glide path).** Instead of fixed end weights, lower a target volatility over time and solve for the weights each quarter:
$$
\sigma^{target}_t = \sigma_{base} - \alpha_t(\sigma_{base} - \sigma_{cons}), \qquad \max_w\ w^\top\mu \ \ \text{s.t.}\ \ \sqrt{w^\top\Sigma w} \le \sigma^{target}_t,\ \ \sum w_i = 1,\ \ w_i \ge 0
$$

---

## 3. From the checker to the facility contribution range

The case asks for a dollar range Laura can announce in 2031, a confidence level for it, and proof that the range doesn't put the \$50,000 payments at risk. The checker's simulation engine can produce all three:

1. **Simulate** many paths (for example 10,000) of Sections A and B from 2027 to 2033, using the expected returns and volatilities assumed for each holding, *with the six trigger rules applied along the way*. Include a stress path that repeats the 2008 crash (S&P down about 38.5%).
2. **Set aside the reserve first, keeping each section's books separate.** On each path $k$, Section A's result against the reserve $R_{2033}$ is split into a shortfall and a surplus:
$$
H^{(k)} = \max\left(0,\ R_{2033} - A^{(k)}_{2033}\right) \ \ \text{(shortfall)}, \qquad S^{(k)}_A = \max\left(0,\ A^{(k)}_{2033} - R_{2033}\right) \ \ \text{(surplus)}
$$
Section B first sends any shortfall to Section A under Trigger 5, keeps a flexibility buffer $F$, and contributes the rest. Section A's surplus can also go to the facility, per the IPS:
$$
C^{(k)}_{2033} = \underbrace{\max\left(0,\ B^{(k)}_{2033} - H^{(k)} - F\right)}_{\text{from Section B}} + \underbrace{S^{(k)}_A}_{\text{from Section A}}
$$
Each section's share is tracked on its own, and the two only appear together as separate amounts going to the facility.
3. **Turn the outcomes into a range.** For example, announce the 25th to 75th percentile, $[\,P_{25}(C),\ P_{75}(C)\,]$, or promise the bottom of the range with 80% confidence, $P(C \ge \text{low end}) = 0.80$.
4. **Define funding certainty.** Report it two ways: Section A on its own, $P\left(A_{2033} \ge R_{2033}\right)$, and Section A with Section B's support, $P\left(A_{2033} + \min(H, B_{2033}) \ge R_{2033}\right)$. A target could be at least 95% for the second measure, including the stress path.
5. **Show the effect of the triggers:** compare the range and its width with and without the trigger rules, especially the 2031 glide path, which should narrow the range.

*(The checker produces these numbers once the return and volatility assumptions are set; none are calculated yet.)*

---

## 4. When several triggers fire at once

Suggested priority order, so trades don't conflict:
1. **Trigger 5 (funding)** comes first, since meeting operating needs is a hard requirement.
2. **Trigger 6 (glide path)** sets the overall target mix for the current date.
3. **Trigger 1 (correction)** decides SGOV versus equity within that mix.
4. **Triggers 2, 3, and 4** adjust which equities are held (momentum versus quality, deteriorating quality names, stretched tech).

Optional single-optimizer version (Section B's weights only): fold every trigger into constraints and penalties in one problem,
$$
\max_w\ w^\top\mu - \frac{\lambda}{2}w^\top\Sigma w - \eta\,\|w - w_t\|_1 \quad \text{s.t.}\quad \sum w_i = 1,\ \ w_{SGOV} \ge w_{floor},\ \ \ell_i \le w_i \le u_i
$$
Each trigger changes the bounds $\ell_i, u_i$ or the expected returns $\mu_i$, and the $\eta$ term discourages excess trading.
Risk-parity benchmark for comparison: pick $w$ so each holding's risk contribution $w_i(\Sigma w)_i$ is equal, then compare it with the trigger-based portfolio in the report.

---

## 5. How the checker reports

- **Tiers.** Act now, Watch, or Hold, for each trigger.
- **Trades.** Ticker, buy or sell, share count, dollar amount, the trigger behind it, and the equation values (for example "DD = 12.4%, f = 0.48").
- **Guardrails.** Competition trading rules, IPS limits, the SGOV floor, minimum trade size, and a one-period confirmation rule to avoid overreacting.
- **Report output.** A trigger log table, weight-over-time charts, and a backtest comparing each trigger rule against a buy-and-hold baseline.

Example output:
```
REBALANCE CHECK  2031-01-02  (example, Section B)
T1 Correction:   DD=6.1%                -> HOLD
T2 Momentum:     x = -0.8%, -1.2%, -0.4% -> ACT: SPMO 35% -> 30% (stage 1 of 4), QUAL 40% -> 45%
T3 Fundamentals: 1 holding n=1          -> WATCH
T4 Tech val.:    Growth name #1 PE z=2.3, s=0.62 -> ACT: trim 20% of position into QUAL
T5 Funding:      Sec A $398,000 vs L=$393,239 (FR=1.01) -> HOLD   [example]
T6 Horizon:      t = 2031.0 -> ACT: glide path step 1 (alpha = 0)
```

---

## 6. Open questions for Claire

1. **Trigger 1.** Does "deploying SGOV across the entire portfolio" mean spending the SGOV reserve to buy equities in the dip, or moving the portfolio *into* SGOV for safety? What is the minimum SGOV floor?
2. **Trigger 2.** Is the benchmark the S&P 500 (SPY or ^GSPC)? Is there a minimum SPMO weight, and should the shift be all at once or staged?
3. **Trigger 3.** Do we analyze QUAL's top holdings individually or treat QUAL as one unit? What counts as "significant" deterioration?
4. **Trigger 4.** Which specific growth or tech stocks are in the 20% basket, and which client goals or fields do they map to?
5. **Trigger 5.** Section A's holdings are now recorded (see Section 0). Should the target be the IPS's \$450k (a 2.5% yield) or the more careful \$458k (2%)? Should Section B earmark money as a backup early, or only transfer it in 2033?
6. **Trigger 6.** What should the 2033 conservative mix be? Should the glide path be fixed weights or a target volatility? Should it start in late 2030, so the range is already tighter when she approaches co-sponsors in 2031?
7. **Contribution range.** What confidence level do we want to state (for example 80%)? How big should the flexibility buffer $F$ be?
8. **Inputs.** What expected returns, risk-aversion level ($\lambda$), and data source should we use (simulator versus Yahoo Finance)?
9. **Deliverable.** The final report is due December 4 at 5 p.m. Eastern (the detailed final report requirements are released in Week 7). Should the code go in an appendix, in a notebook, or only as results and charts?
