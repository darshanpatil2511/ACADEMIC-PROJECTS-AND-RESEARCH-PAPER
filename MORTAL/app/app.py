"""MORTAL: an interactive look at the mortgage-denial model.

Run locally from the MORTAL folder:  streamlit run app/app.py
"""
import json
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import shap
import streamlit as st

from labels import CODE_LABELS, COUNTY_NAMES, FEATURE_LABELS

warnings.filterwarnings("ignore", message=".*shap values output has changed.*")

ASSETS = Path(__file__).parent / "assets"
REPO = "https://github.com/darshanpatil2511/ACADEMIC-PROJECTS-AND-RESEARCH-PAPER/tree/main/MORTAL"
REPORT = "https://github.com/darshanpatil2511/ACADEMIC-PROJECTS-AND-RESEARCH-PAPER/blob/main/MORTAL/report/Mortal-Final-Report.pdf"

JUMBO_LIMIT = 806_500  # 2025 conforming loan limit for a one-unit home in most of Massachusetts

st.set_page_config(page_title="MORTAL · mortgage denial model", page_icon=":material/home_work:", layout="wide")

# Dark theme (matches app/.streamlit/config.toml). Chart colours are validated for colour-vision deficiency
# and contrast against the #0f1216 background: final model, comparison, toward-denial, neutral.
BLUE, ORANGE, RED, GRAY = "#338ced", "#e76624", "#eb6263", "#6b7280"
INK, INK2, GRID, AXIS, BG = "#e8e9eb", "#9aa0a6", "#232830", "#3a4048", "#0f1216"
VARS = dict(card="#151920", card_hover="#1a1f27", border="rgba(255,255,255,.08)", border_hover="rgba(74,154,240,.45)",
            lede="#c4c7cc", th="#1b2027", cell_border="#2a2f37", shadow="0 8px 24px rgba(0,0,0,.35)")
FONT = "'IBM Plex Sans', system-ui, -apple-system, 'Segoe UI', sans-serif"

st.markdown(f"""<style>:root {{--ink:{INK}; --ink2:{INK2}; --grid:{GRID}; --blue:{BLUE}; --red:{RED};
--card:{VARS['card']}; --card-hover:{VARS['card_hover']}; --border:{VARS['border']}; --border-hover:{VARS['border_hover']};
--lede:{VARS['lede']}; --th:{VARS['th']}; --cell-border:{VARS['cell_border']}; --shadow:{VARS['shadow']};}}</style>""",
            unsafe_allow_html=True)

st.markdown("""
<style>
.block-container {padding-top: 3.6rem; max-width: 1180px;}
h1 {font-weight: 650; letter-spacing: -0.015em;}
.eyebrow {font-size: .76rem; letter-spacing: .09em; text-transform: uppercase; color: var(--ink2); margin-bottom: .1rem;}
.lede {font-size: 1.04rem; color: var(--lede); max-width: 780px; line-height: 1.6;}
.tiles {display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 1.2rem 0 .6rem;}
@media (max-width: 800px) {.tiles {grid-template-columns: repeat(2, 1fr);}}
.tile {border: 1px solid var(--border); border-radius: 12px; padding: 13px 15px; background: var(--card);
       transition: transform .18s ease, border-color .18s ease, box-shadow .18s ease, background .18s ease;
       animation: rise .55s cubic-bezier(.2,.7,.2,1) both;}
.tile:hover {transform: translateY(-2px); border-color: var(--border-hover); box-shadow: var(--shadow); background: var(--card-hover);}
.tiles .tile:nth-child(2) {animation-delay: .07s;} .tiles .tile:nth-child(3) {animation-delay: .14s;}
.tiles .tile:nth-child(4) {animation-delay: .21s;}
.tile .v {font-size: 1.55rem; font-weight: 600; color: var(--ink); font-variant-numeric: proportional-nums;}
.tile .l {font-size: .8rem; color: var(--ink2); line-height: 1.35; margin-top: 2px;}
.score {font-size: 3.4rem; font-weight: 650; line-height: 1; color: var(--ink); font-variant-numeric: tabular-nums; letter-spacing: -0.02em;}
.score-sub {font-size: .85rem; color: var(--ink2); margin-top: .35rem;}
.meter {position: relative; height: 10px; background: var(--grid); border-radius: 5px; margin: 1.1rem 0 .4rem;}
.meter .fill {position: absolute; left: 0; top: 0; bottom: 0; border-radius: 5px; background: var(--accent);
              box-shadow: 0 0 14px color-mix(in srgb, var(--accent) 55%, transparent);}
.meter .cut {position: absolute; top: -5px; width: 2px; height: 20px; background: var(--ink); border-radius: 1px;}
.meter-labels {position: relative; height: 1.1rem; font-size: .74rem; color: var(--ink2);}
.meter-labels span {position: absolute; transform: translateX(-50%); white-space: nowrap;}
.note, [data-testid="stMarkdownContainer"] p.note {font-size: .82rem !important; color: var(--ink2) !important; line-height: 1.55 !important;}
.cm {border-collapse: collapse; font-size: .88rem; margin-top: .3rem;}
.cm td, .cm th {border: 1px solid var(--cell-border); padding: 7px 12px; text-align: right; font-variant-numeric: tabular-nums;}
.cm th {background: var(--th); font-weight: 600; color: var(--ink2); text-align: left;}
.footer {font-size: .8rem; color: var(--ink2); border-top: 1px solid var(--grid); margin-top: 2.5rem; padding-top: .9rem;}
.footer a {color: var(--blue);}
.hero {animation: rise .6s cubic-bezier(.2,.7,.2,1) both;}
[data-testid="stTabs"] button[role="tab"] p {font-size: .95rem;}
@keyframes rise {from {opacity: 0; transform: translateY(8px);} to {opacity: 1; transform: none;}}
@media (prefers-reduced-motion: reduce) {.tile, .hero {animation: none !important; transition: none !important;}}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------- loading
@st.cache_resource
def load_model():
    pipe = joblib.load(ASSETS / "lgbm_final.joblib")
    return pipe, shap.TreeExplainer(pipe[-1])


@st.cache_data
def load_json(name):
    return json.loads((ASSETS / name).read_text())


pipe, explainer = load_model()
meta, summ, res = load_json("app_meta.json"), load_json("test_summary.json"), load_json("model_results.json")
FEATURES = list(pipe.feature_names_in_)
THR = meta["threshold"]
GRID_T = summ["grid"]


def nearest(t):
    return int(np.argmin(np.abs(np.array(GRID_T) - t)))


def style(fig, height=320, **kw):
    layout = dict(height=height, margin=dict(l=8, r=16, t=36, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                  font=dict(family=FONT, size=13, color=INK),
                  hoverlabel=dict(bgcolor=VARS["card"], font=dict(size=12, color=INK, family=FONT), bordercolor=AXIS),
                  showlegend=False)
    fig.update_layout(**{**layout, **kw})
    for upd in (fig.update_xaxes, fig.update_yaxes):
        upd(showgrid=True, gridcolor=GRID, gridwidth=1, zeroline=False, linecolor=AXIS,
            tickfont=dict(color=INK2, size=12), title_font=dict(color=INK2, size=12))
    return fig


CFG = {"displayModeBar": False}


def pct(x, d=0):
    return f"{100 * x:.{d}f}%"


# ---------------------------------------------------------------- header
st.markdown('<div class="eyebrow hero">M.O.R.T.A.L. · Mortgage Outcome Risk & Transparency Analysis through Learning</div>',
            unsafe_allow_html=True)
st.title("Would this mortgage application be denied?")
st.markdown(
    '<p class="lede hero">I trained a LightGBM model on 159,998 Massachusetts mortgage applications from 2024 and tested it once '
    "on 175,994 applications from 2025, using only what the public HMDA data records when an application is submitted. "
    "There is no credit score in that data, and this app shows both what the model gets right and where that gap shows up.</p>",
    unsafe_allow_html=True)

rs = summ["reasons"]
r_dti = rs["Debt-to-income ratio"]["caught"][nearest(THR)] / rs["Debt-to-income ratio"]["n"]
r_ch = rs["Credit history"]["caught"][nearest(THR)] / rs["Credit history"]["n"]
st.markdown(f"""
<div class="tiles">
 <div class="tile"><div class="v">{meta['test_metrics']['roc_auc']:.3f}</div><div class="l">ROC-AUC on the 2025 test year</div></div>
 <div class="tile"><div class="v">{meta['test_metrics']['pr_auc']:.3f}</div><div class="l">PR-AUC, against {meta['base_rate_2025']:.3f} for guessing</div></div>
 <div class="tile"><div class="v">{pct(r_dti)}</div><div class="l">of debt-to-income denials caught</div></div>
 <div class="tile"><div class="v">{pct(r_ch)}</div><div class="l">of credit-history denials caught, the blind spot</div></div>
</div>
""", unsafe_allow_html=True)

tab1, tab2, tab3, tab4 = st.tabs(["Try an application", "How good is it?", "What it can't see", "Who it gets wrong"])

# ================================================================ TAB 1: what-if
DTI_OPTIONS = ([("under 20%", 15.0), ("20–29%", 25.0), ("30–35%", 33.0)] + [(f"{v}%", float(v)) for v in range(36, 50)]
               + [("50–60%", 55.0), ("over 60%", 65.0)])
DTI_LABEL = {v: k for k, v in DTI_OPTIONS}
OCC = CODE_LABELS["occupancy_type"]
LOAN_TYPES = CODE_LABELS["loan_type"]


def build_application(preset, lender, loan_type, income_k, loan, prop, cltv, dti, coapp, occ, county):
    app = dict(meta["presets"][preset]["background"])
    L = meta["lenders"][lender]
    app.update(loan_type=loan_type, lei=L["lei"], log_lender_volume=L["log_lender_volume"], exempt_reporter=0,
               log_income=float(np.log1p(income_k)), miss_income=0, log_loan_amount=float(np.log1p(loan)),
               log_property_value=float(np.log1p(prop)), loan_to_value_ratio=float(cltv), dti_num=float(dti),
               loan_to_income=float(min(loan / (income_k * 1000), meta["loan_to_income_cap"])),
               above_conforming=int(loan > JUMBO_LIMIT), has_coapplicant=int(coapp), occupancy_type=occ,
               county_code=county, miss_tract=0)
    if not coapp:
        app["co_applicant_credit_score_type"] = "10"
    elif app["co_applicant_credit_score_type"] in ("10", "missing"):
        app["co_applicant_credit_score_type"] = app["applicant_credit_score_type"]
    app.update(meta["county_tracts"][county])
    return app


def score(apps):
    return pipe.predict_proba(pd.DataFrame(apps)[FEATURES])[:, 1]


def describe(f, app, lender):
    v = app[f]
    if f == "dti_num":
        return f"Debt-to-income {DTI_LABEL.get(v, f'{v:.0f}%')}"
    if f == "loan_to_value_ratio":
        return f"Combined LTV {v:.0f}%"
    if f == "log_income":
        return f"Income ${np.expm1(v):,.0f}k"
    if f == "log_loan_amount":
        return f"Loan ${np.expm1(v):,.0f}"
    if f == "log_property_value":
        return f"Property ${np.expm1(v):,.0f}"
    if f == "loan_to_income":
        return f"Loan-to-income {v:.1f}×"
    if f == "lei":
        return lender
    if f == "log_lender_volume":
        return f"Lender size ({np.expm1(v):,.0f} apps)"
    if f == "has_coapplicant":
        return "Has a co-applicant" if v else "No co-applicant"
    if f == "county_code":
        return f"{COUNTY_NAMES.get(v, v)} County"
    if f == "above_conforming":
        return "Jumbo loan" if v else "Within conforming limit"
    if f in CODE_LABELS:
        return f"{FEATURE_LABELS[f]}: {CODE_LABELS[f].get(str(v), 'not reported' if v == 'missing' else v)}"
    return FEATURE_LABELS.get(f, f)


with tab1:
    form, out = st.columns([0.92, 1.38], gap="large")
    with form:
        preset = st.selectbox("Start from a typical application", list(meta["presets"]))
        P = meta["presets"][preset]
        B = P["background"]
        st.caption(f"In 2025, {pct(P['denial_rate_2025'])} of the {P['n_2025']:,} applications like this were denied, "
                   "mostly the ones with a stretched budget or little equity. The fields start at the median application, "
                   "which is usually a safe one; push DTI or loan-to-value up to see where the risk is.")
        k = preset  # widget keys depend on the preset, so switching resets the form
        lender = st.radio("Lender", list(meta["lenders"]), index=1, horizontal=True, key=f"lender{k}",
                          format_func=lambda s: s.replace(" lender", ""))
        st.caption(f"A real Massachusetts lender that denied {pct(meta['lenders'][lender]['denial_rate_2024'])} "
                   f"of its {meta['lenders'][lender]['applications_2024']:,} applications in 2024.")
        c1, c2 = st.columns(2)
        loan_type = c1.selectbox("Loan type", list(LOAN_TYPES), format_func=LOAN_TYPES.get,
                                 index=list(LOAN_TYPES).index(B["loan_type"]), key=f"lt{k}")
        occ = c2.selectbox("Occupancy", list(OCC), format_func=OCC.get, index=list(OCC).index(B["occupancy_type"]), key=f"occ{k}")
        income_k = st.slider("Annual income", 20, 600, int(round(P["income_k"], -1)), 5, format="$%dk", key=f"inc{k}")
        c1, c2 = st.columns(2)
        loan = c1.number_input("Loan amount ($)", 10_000, 3_000_000, int(round(P["loan_amount"], -4)), 5_000, key=f"loan{k}")
        prop = c2.number_input("Property value ($)", 50_000, 5_000_000, int(round(P["property_value"], -4)), 5_000, key=f"prop{k}")
        cltv = st.slider("Combined loan-to-value", 10, 130, int(round(B["loan_to_value_ratio"])), 1, format="%d%%", key=f"cltv{k}",
                         help="All loans secured by the property divided by its value. For a second lien this includes the first mortgage.")
        dti_default = min(DTI_OPTIONS, key=lambda o: abs(o[1] - B["dti_num"]))[0]
        dti_lab = st.select_slider("Debt-to-income ratio", [o[0] for o in DTI_OPTIONS], value=dti_default, key=f"dti{k}",
                                   help="HMDA publishes DTI as bands below 36% and above 49%, and as exact values in between. "
                                        "The model sees exactly what the public file shows.")
        dti = dict(DTI_OPTIONS)[dti_lab]
        c1, c2 = st.columns(2)
        coapp = c1.toggle("Co-applicant", value=bool(B["has_coapplicant"]), key=f"co{k}")
        counties = meta["counties"]
        county = c2.selectbox("County", list(counties), format_func=counties.get,
                              index=list(counties).index(B["county_code"]), key=f"cty{k}")

    app = build_application(preset, lender, loan_type, income_k, loan, prop, cltv, dti, coapp, occ, county)
    p = float(score([app])[0])

    with out:
        flagged = p >= THR
        fill = RED if flagged else BLUE
        # The score counts from its previous value to the new one and the bar slides with it.
        # The previous value is kept on window between reruns; reduced-motion users get the final state directly.
        st.html(f"""
<div class="scorebox" style="--accent:{fill};">
 <div class="score" id="mortal-score">{pct(p)}</div>
 <div class="score-sub">denial score: {"above the cut-off, so the model would flag it" if flagged
                                       else "below the cut-off, so the model wouldn't flag it"}</div>
 <div class="meter"><div class="fill" id="mortal-fill" style="width:{100 * p:.1f}%;"></div>
  <div class="cut" style="left:{100 * THR:.1f}%;"></div></div>
 <div class="meter-labels"><span style="left:0; transform:none;">0%</span>
  <span style="left:{100 * THR:.1f}%;">cut-off {pct(THR, 1)}</span>
  <span style="left:100%; transform:translateX(-100%);">100%</span></div>
</div>
<script>
(() => {{
  const to = {p:.4f}, from = window.__mortalPrev ?? 0;
  window.__mortalPrev = to;
  const num = document.getElementById("mortal-score"), bar = document.getElementById("mortal-fill");
  if (!num || !bar || window.matchMedia("(prefers-reduced-motion: reduce)").matches || from === to) return;
  bar.style.transition = "none"; bar.style.width = (from * 100) + "%";
  requestAnimationFrame(() => requestAnimationFrame(() => {{
    bar.style.transition = "width .7s cubic-bezier(.2,.7,.2,1)"; bar.style.width = (to * 100) + "%"; }}));
  const t0 = performance.now(), dur = 700;
  const tick = now => {{
    const k = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - k, 3);
    num.textContent = Math.round((from + (to - from) * e) * 100) + "%";
    if (k < 1) requestAnimationFrame(tick);
  }};
  requestAnimationFrame(tick);
}})();
</script>""", unsafe_allow_javascript=True)
        # SHAP: why this score
        Xt = pipe[:-1].transform(pd.DataFrame([app])[FEATURES])
        sv = explainer.shap_values(Xt)
        sv = np.asarray(sv[1] if isinstance(sv, list) else sv)[0]
        names = list(pipe[:-1].get_feature_names_out())
        contrib = pd.Series(sv, index=names)
        top = contrib.reindex(contrib.abs().sort_values(ascending=False).index)
        shown, rest = top.iloc[:7], top.iloc[7:].sum()
        labels = [describe(f, app, lender) for f in shown.index] + ["Everything else"]
        vals = list(shown.values) + [rest]
        # Bars sit on fixed numeric rows (labels attached as tick text) so they can grow and shrink in place
        rows_y = list(range(len(vals)))
        fig = go.Figure(go.Bar(
            x=vals[::-1], y=rows_y, orientation="h", customdata=labels[::-1],
            marker=dict(color=[RED if v > 0 else BLUE for v in vals[::-1]], cornerradius=4),
            text=[f"{v:+.2f}" for v in vals[::-1]], textposition="outside", cliponaxis=False,
            textfont=dict(color=INK2, size=12),
            hovertemplate="%{customdata}<br>%{x:+.2f} log-odds<extra></extra>"))
        lim = max(abs(np.array(vals))) * 1.3
        style(fig, height=330,
              title=dict(text="Why: what pushed the score up (red) or down (blue)", font=dict(size=14)),
              xaxis=dict(range=[-lim, lim], title="effect on the log-odds of denial"),
              yaxis=dict(tickvals=rows_y, ticktext=labels[::-1], showgrid=False), bargap=0.35)
        fig.add_vline(x=0, line=dict(color=AXIS, width=1))
        st.plotly_chart(fig, config=CFG, width="stretch", key="shap_bars")

        # Sensitivity: change one thing
        st.markdown("**What if only one thing changed?**")
        var = st.segmented_control("Vary", ["Debt-to-income", "Combined LTV", "Income"], default="Debt-to-income",
                                   label_visibility="collapsed", key="vary") or "Debt-to-income"
        fig = go.Figure()
        if var == "Debt-to-income":
            # Plot DTI on its published categories, evenly spaced, so the 36–49 single values don't crowd together
            cats = [lab.replace("under ", "<").replace("over ", ">") for lab, _ in DTI_OPTIONS]
            pos = {v: c for c, (_, v) in zip(cats, DTI_OPTIONS)}
            xs = cats
            ys = score([{**app, "dti_num": v} for _, v in DTI_OPTIONS])
            cur, xtitle = pos[dti], "debt-to-income ratio, as published in HMDA"
            obs = meta["dti_observed"]
            fig.add_trace(go.Scatter(x=[pos[v] for v in obs["dti"] if v in pos], y=[r for v, r in zip(obs["dti"], obs["rate"]) if v in pos],
                                     mode="lines+markers", line=dict(color=ORANGE, width=2), marker=dict(size=7),
                                     name="Share actually denied (all 2025 applications)",
                                     hovertemplate="DTI %{x}: %{y:.0%} of 2025 applications denied<extra></extra>"))
        elif var == "Combined LTV":
            xs = list(np.arange(20, 130.5, 2.5))
            ys = score([{**app, "loan_to_value_ratio": x} for x in xs])
            cur, xtitle = cltv, "combined loan-to-value (%)"
        else:
            xs = list(range(25, 605, 10))
            ys = score([{**app, "log_income": float(np.log1p(x)),
                         "loan_to_income": float(min(loan / (x * 1000), meta["loan_to_income_cap"]))} for x in xs])
            cur, xtitle = income_k, "annual income ($ thousands)"
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines+markers" if var == "Debt-to-income" else "lines",
                                 line=dict(color=BLUE, width=2), marker=dict(size=7), name="This application's score",
                                 hovertemplate="%{x}: score %{y:.0%}<extra></extra>"))
        fig.add_trace(go.Scatter(x=[cur], y=[p], mode="markers", showlegend=False,
                                 marker=dict(size=14, color=BLUE, line=dict(color=BG, width=2)),
                                 hovertemplate="as entered: %{y:.0%}<extra></extra>"))
        fig.add_hline(y=THR, line=dict(color=INK, width=1))
        fig.add_annotation(x=0, xref="paper", y=THR, text=f"cut-off {pct(THR, 1)}", showarrow=False, xanchor="left",
                           yanchor="bottom", font=dict(color=INK2, size=12))
        style(fig, height=310, showlegend=True, margin=dict(l=8, r=16, t=10, b=8),
              legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, font=dict(size=12, color=INK2)),
              yaxis=dict(range=[0, 1.02], tickformat=".0%", title="denial score"),
              xaxis=dict(title=xtitle, tickangle=0, tickfont=dict(size=11),
                         **(dict(type="category", categoryorder="array", categoryarray=xs,
                                tickvals=["<20%", "36%", "40%", "45%", "49%", ">60%"])
                           if var == "Debt-to-income" else {})))
        st.plotly_chart(fig, config=CFG, width="stretch", key=f"sens_{var}")
        if var == "Debt-to-income":
            st.caption("Risk barely moves between 36% and 49%, then jumps once DTI passes 50%. A single linear coefficient "
                       "can't draw that cliff, which is the main reason the tree models beat logistic regression by 0.185 PR-AUC.")
        elif var == "Combined LTV":
            st.caption("CLTV works in steps rather than a slope: the score shifts around 80%, where mortgage insurance usually "
                       "kicks in, and again above 100%, when the loans are worth more than the home.")
        else:
            st.caption("Income acts through affordability: loan-to-income updates with it, while DTI is held where you set it.")

    st.markdown(f'<p class="note">Scores run a little high. The model gives 2025 applications an average score of '
                f'{pct(meta["mean_score_2025"])} while {pct(meta["base_rate_2025"])} were denied, a side effect of the class '
                "weighting used in training. The cut-off was chosen on 2024 data and already absorbs this. Fields not shown "
                "(underwriting system, credit-score model type, census-tract figures, etc.) are held at the typical value for the "
                "chosen application type and county. This is a model of past lender decisions, not advice about any real "
                "application.</p>", unsafe_allow_html=True)

# ================================================================ TAB 2: performance
with tab2:
    st.markdown("Every model was tuned on 2024 only, then scored once on 2025. The ranking metric is PR-AUC, because only "
                "one application in five is denied and a model that approves everyone is still 80% accurate.")
    models = sorted(res["models"], key=lambda m: m["pr"])
    fig = go.Figure()
    for m in models:
        c = BLUE if m.get("final") else GRAY
        fig.add_trace(go.Scatter(
            x=[m["pr_ci"][0], m["pr_ci"][1]], y=[m["name"]] * 2, mode="lines", line=dict(color=c, width=2), hoverinfo="skip"))
        fig.add_trace(go.Scatter(
            x=[m["pr"]], y=[m["name"]], mode="markers+text", marker=dict(size=11, color=c, line=dict(color=BG, width=2)),
            text=[f"  {m['pr']:.3f}"], textposition="middle right", textfont=dict(color=INK2, size=12),
            customdata=[[m["roc"], m["f1"], m["pr_ci"][0], m["pr_ci"][1]]],
            hovertemplate="<b>%{y}</b><br>PR-AUC %{x:.3f} (95% CI %{customdata[2]:.3f}–%{customdata[3]:.3f})"
                          "<br>ROC-AUC %{customdata[0]:.3f} · F1 %{customdata[1]:.3f}<extra></extra>"))
    style(fig, height=300, title=dict(text="PR-AUC on the 2025 test year (95% bootstrap intervals are narrower than the dots; hover for them)",
                                      font=dict(size=14)),
          xaxis=dict(range=[0.15, 0.88], title="PR-AUC"))
    st.plotly_chart(fig, config=CFG, width="stretch")
    with st.expander("Show as a table"):
        st.dataframe(pd.DataFrame([{"Model": m["name"], "ROC-AUC": m["roc"], "PR-AUC": m["pr"], "Precision": m["precision"],
                                    "Recall": m["recall"], "F1": m["f1"], "Brier": m["brier"], "2024 CV PR-AUC": m["cv_pr"]}
                                   for m in models[::-1]]).style.format(precision=3), hide_index=True, width="stretch")

    c1, c2 = st.columns([0.9, 1.1], gap="large")
    with c1:
        lk = res["leakage"]
        st.markdown("##### The 0.9999 trap")
        st.markdown(f"""
<div class="tiles" style="grid-template-columns: 1fr 1fr; margin-top:.4rem;">
 <div class="tile"><div class="v">{lk['with_post_decision']['roc']:.4f}</div><div class="l">ROC-AUC with fields filled in after the decision (interest rate, closing costs…)</div></div>
 <div class="tile"><div class="v">{lk['without']['roc']:.3f}</div><div class="l">the same model with only application-time fields</div></div>
</div>
<p class="note">The interest rate alone carried {pct(lk['interest_rate_gain_share'])} of the leaky model's split gain: it was reading
whether a loan had been priced, not predicting anything. Checking every column against the outcome also turned up two quieter
leaks (pre-approval requests and "initially payable to institution").</p>
""", unsafe_allow_html=True)
    with c2:
        st.markdown("##### Where the accuracy came from")
        lad = res["ladder"]
        fig = go.Figure(go.Bar(x=[s["pr"] for s in lad][::-1], y=[s["step"] for s in lad][::-1], orientation="h",
                               marker=dict(color=BLUE, cornerradius=4), text=[f"{s['pr']:.3f}" for s in lad][::-1],
                               textposition="outside", cliponaxis=False, textfont=dict(color=INK2),
                               hovertemplate="%{y}<br>PR-AUC %{x:.3f}<extra></extra>"))
        style(fig, height=220, margin=dict(l=8, r=40, t=10, b=8), xaxis=dict(range=[0.6, 0.83], title="PR-AUC, same tuned LightGBM"),
              bargap=0.4)
        st.plotly_chart(fig, config=CFG, width="stretch")
        st.caption(f"Decoding DTI from its text bands was worth +0.103 PR-AUC on its own. Hyperparameter tuning added at most "
                   f"{res['tuning_gain_max_pr']}.")

    st.markdown("##### Pick an operating point")
    st.caption("A score becomes a decision at a cut-off. Move it and watch the trade-off between catching denials and "
               f"raising false alarms. {pct(THR, 1)} gave the best F1 on 2024; {pct(meta['threshold_recall80'], 1)} was the "
               "2024 cut-off for catching 80% of denials.")
    t = st.select_slider("Cut-off", GRID_T, value=GRID_T[nearest(THR)], format_func=lambda v: f"{v:.3f}", key="thr_perf",
                         label_visibility="collapsed")
    i = GRID_T.index(t)
    tp, fp = summ["tp"][i], summ["fp"][i]
    fn, tn = summ["n_pos"] - tp, summ["n_neg"] - fp
    prec = tp / max(tp + fp, 1)
    rec = tp / summ["n_pos"]
    f1 = 2 * prec * rec / max(prec + rec, 1e-9)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Applications flagged", pct((tp + fp) / (summ["n_pos"] + summ["n_neg"]), 1))
    m2.metric("Precision", pct(prec, 1), help="Of the flagged applications, the share that really were denied.")
    m3.metric("Recall", pct(rec, 1), help="Of all denied applications, the share the model flagged.")
    m4.metric("F1", f"{f1:.3f}")
    c1, c2 = st.columns([0.85, 1.15], gap="large")
    with c1:
        st.markdown(f"""
<table class="cm">
 <tr><th></th><th>Model flags</th><th>Model passes</th></tr>
 <tr><th>Actually denied</th><td>{tp:,}</td><td>{fn:,}</td></tr>
 <tr><th>Actually approved</th><td>{fp:,}</td><td>{tn:,}</td></tr>
</table>
<p class="note" style="margin-top:.6rem;">2025 test year, {summ['n_pos'] + summ['n_neg']:,} applications.
At this cut-off, {fn:,} denials slip through and {fp:,} approved applicants are flagged.</p>
""", unsafe_allow_html=True)
    with c2:
        pr = summ["pr"]
        fig = go.Figure(go.Scatter(x=pr["recall"], y=pr["precision"], mode="lines", line=dict(color=BLUE, width=2),
                                   hovertemplate="recall %{x:.0%} · precision %{y:.0%}<extra></extra>"))
        fig.add_trace(go.Scatter(x=[rec], y=[prec], mode="markers", marker=dict(size=13, color=BLUE, line=dict(color=BG, width=2)),
                                 hovertemplate="this cut-off<extra></extra>"))
        fig.add_hline(y=meta["base_rate_2025"], line=dict(color=AXIS, width=1))
        fig.add_annotation(x=0.02, y=meta["base_rate_2025"], text="guessing", showarrow=False, xanchor="left", yanchor="bottom",
                           font=dict(color=INK2, size=12))
        style(fig, height=260, margin=dict(l=8, r=16, t=10, b=8),
              xaxis=dict(range=[0, 1], tickformat=".0%", title="recall"), yaxis=dict(range=[0, 1.02], tickformat=".0%", title="precision"))
        st.plotly_chart(fig, config=CFG, width="stretch")

# ================================================================ TAB 3: the credit-score blind spot
with tab3:
    st.markdown("The public HMDA file leaves out the credit score, one of the main things a lender looks at. Lenders do report "
                "*why* they denied an application, though. I never fed those reasons to the model, but they make it possible to "
                "measure which kinds of denials it can see.")
    i = nearest(THR)
    rows = sorted(((name, r["n"], r["caught"][i] / r["n"]) for name, r in rs.items()), key=lambda r: r[2])
    lr = res["lr_single_reason_recall"]
    fig = go.Figure()
    ylab = [f"{name} <span style='color:{INK2}'>({n:,})</span>" for name, n, _ in rows]
    fig.add_trace(go.Bar(x=[lr.get(name, np.nan) for name, _, _ in rows], y=ylab, orientation="h", name="Logistic regression",
                         marker=dict(color=ORANGE, cornerradius=4), hovertemplate="%{y}<br>logistic regression: %{x:.0%}<extra></extra>"))
    fig.add_trace(go.Bar(x=[r for _, _, r in rows], y=ylab, orientation="h", name="LightGBM (final)",
                         marker=dict(color=BLUE, cornerradius=4), text=[pct(r) for _, _, r in rows], textposition="outside",
                         cliponaxis=False, textfont=dict(color=INK2, size=12), hovertemplate="%{y}<br>LightGBM: %{x:.0%}<extra></extra>"))
    style(fig, height=420, barmode="group", bargap=0.25, bargroupgap=0.06, showlegend=True, uniformtext=dict(minsize=11, mode="show"),
          legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, traceorder="reversed"),
          title=dict(text="Share of 2025 denials caught, by the lender's stated reason", font=dict(size=14), y=0.98),
          margin=dict(l=8, r=40, t=70, b=8), xaxis=dict(range=[0, 1.05], tickformat=".0%", title="caught at the chosen cut-off"))
    st.plotly_chart(fig, config=CFG, width="stretch")
    st.caption("Denials with exactly one stated reason, so each one counts once. Number of denials in brackets.")
    with st.expander("Show as a table"):
        st.dataframe(pd.DataFrame([{"Denial reason": name, "Denials": n, "LightGBM caught": r, "Logistic regression caught": lr.get(name)}
                                   for name, n, r in rows[::-1]]).style.format({"LightGBM caught": "{:.1%}",
                                   "Logistic regression caught": "{:.1%}", "Denials": "{:,}"}), hide_index=True, width="stretch")

    n_ch = rs["Credit history"]["n"]
    miss_ch = n_ch - rs["Credit history"]["caught"][i]
    miss_all = summ["n_pos"] - summ["tp"][i]
    rec_now = summ["tp"][i] / summ["n_pos"]
    rec_cf = (summ["tp"][i] + (r_dti - r_ch) * n_ch) / summ["n_pos"]
    st.markdown(f"""
<div class="tiles" style="grid-template-columns: repeat(3, 1fr);">
 <div class="tile"><div class="v">{pct(n_ch / summ['n_pos'], 1)}</div><div class="l">of all 2025 denials were for credit history alone…</div></div>
 <div class="tile"><div class="v">{pct(miss_ch / miss_all, 1)}</div><div class="l">…but they make up this share of the denials the model misses</div></div>
 <div class="tile"><div class="v">{pct(rec_now, 1)} → {pct(rec_cf, 1)}</div><div class="l">overall recall if those were caught as often as DTI denials</div></div>
</div>
<p class="note">Debt-to-income denials are easy because DTI is in the data. Credit-history denials look like approvals on
everything the public file shows, and that gap is the cost of the missing score. Collateral denials are hard for a different
reason: they hinge on the appraisal result, which HMDA does not publish either.</p>
""", unsafe_allow_html=True)

# ================================================================ TAB 4: fairness
with tab4:
    st.markdown("Race, ethnicity, sex and age were never model inputs. Leaving them out doesn't make a model blind to them, "
                "so I audited its mistakes by group instead. A false positive here is an approved applicant the model would "
                "have flagged, which is the error that harms a creditworthy borrower.")
    c1, c2 = st.columns([1, 1.6])
    attr = c1.segmented_control("Group by", ["Race", "Ethnicity", "Sex", "Age"], default="Race", key="attr") or "Race"
    t4 = c2.select_slider("Cut-off", GRID_T, value=GRID_T[nearest(THR)], format_func=lambda v: f"{v:.3f}", key="thr_fair")
    j = GRID_T.index(t4)
    REF = {"Race": "White", "Ethnicity": "Not Hispanic", "Sex": "Male", "Age": "35-44"}
    ORDER = {"Age": ["<25", "25-34", "35-44", "45-54", "55-64", "65-74", ">74", "Not applicable"]}
    G = summ["fairness"][attr]
    rows = []
    for g, d in G.items():
        tp_, fp_ = d["tp"][j], d["fp"][j]
        n = d["n_pos"] + d["n_neg"]
        rows.append({"Group": g, "Applications": n, "Actually denied": d["n_pos"] / n, "Flagged by model": (tp_ + fp_) / n,
                     "False-positive rate": fp_ / d["n_neg"], "False-negative rate": (d["n_pos"] - tp_) / d["n_pos"]})
    T = pd.DataFrame(rows)
    T = (T.set_index("Group").loc[[g for g in ORDER[attr] if g in G]].reset_index() if attr in ORDER
         else T.sort_values("Applications", ascending=True))

    def group_dots(col, title):
        ref = T.loc[T.Group == REF[attr], col].iloc[0]
        f = go.Figure()
        f.add_vline(x=ref, line=dict(color=AXIS, width=1))
        f.add_trace(go.Scatter(
            x=T[col], y=T.Group, mode="markers+text",
            marker=dict(size=12, color=[GRAY if g == REF[attr] else BLUE for g in T.Group], line=dict(color=BG, width=2)),
            text=[f"  {v:.1%}" + ("  (reference)" if g == REF[attr] else "") for g, v in zip(T.Group, T[col])],
            textposition="middle right", textfont=dict(color=INK2, size=12), cliponaxis=False,
            customdata=T[["Applications"]].to_numpy(),
            hovertemplate="<b>%{y}</b><br>%{x:.1%} · %{customdata[0]:,} applications<extra></extra>"))
        style(f, height=60 + 38 * len(T), title=dict(text=title, font=dict(size=14)),
              xaxis=dict(range=[0, max(T[col].max() * 1.45, 0.05)], tickformat=".0%"), margin=dict(l=8, r=8, t=40, b=8))
        return f

    a, b = st.columns(2, gap="large")
    a.plotly_chart(group_dots("False-positive rate", "Approved applicants wrongly flagged"), config=CFG, width="stretch")
    b.plotly_chart(group_dots("False-negative rate", "Denials the model missed"), config=CFG, width="stretch")
    with st.expander("Show as a table"):
        st.dataframe(T.style.format({c: "{:.1%}" for c in T.columns if c not in ("Group", "Applications")} | {"Applications": "{:,}"}),
                     hide_index=True, width="stretch")
    fr, px = res["fairness_ratio_black_white"], res["proxy_auc"]
    st.markdown(f"""
<p class="note">At the chosen cut-off the model flags Black applicants {fr['predicted']:.2f} times as often as White applicants,
while lenders actually denied them {fr['actual']:.2f} times as often. It reproduces the gap in lenders' decisions rather than
widening it, but it doesn't remove it. Error rates can't all be equal across groups when their denial rates differ, so a lender
would have to choose which error to equalise. The biggest gap is by age, even though age isn't an input: older applicants more often
ask for refinances, home-equity loans and reverse mortgages. And the model's own inputs predict whether an applicant belongs to
a minority group with AUC {px['all']:.2f} (geography alone {px['geography']:.2f}). Without credit scores none of this proves
discrimination; it describes how the model behaves.</p>
""", unsafe_allow_html=True)

st.markdown(f"""
<div class="footer">Data: FFIEC / CFPB HMDA Loan/Application Register, Massachusetts, 2024 (training) and 2025 (test),
action taken 1–3. Model: LightGBM on 36 application-time features, refit from the project notebooks.
<a href="{REPO}">Code and notebooks</a> · <a href="{REPORT}">Full report (PDF)</a> · Darshan Patil</div>
""", unsafe_allow_html=True)
