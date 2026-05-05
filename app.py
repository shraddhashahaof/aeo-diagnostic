import streamlit as st
import asyncio

from utils.ai_clients import query_all_models, generate_ai_tips
from utils.scorer import score_responses, build_report, build_text_report, build_json_report, build_static_tips
from utils.ui_helpers import render_score_cards, render_leaderboard, render_tip_card

st.set_page_config(page_title="AEO Diagnostic", layout="wide")

st.markdown("""
<style>
  .block-container { padding-top: 1.5rem !important; padding-bottom: 1rem !important; }
</style>
""", unsafe_allow_html=True)


# ── HERO ─────────────────────────────────────────────────────
st.title("🔍 AEO Diagnostic")
st.caption("See if AI recommends your product when shoppers ask ChatGPT, Gemini & more")
st.markdown("💡 **If AI doesn't recommend your product, you don't exist for the next generation of shoppers.**")
st.divider()

# ── INPUTS ───────────────────────────────────────────────────
col1, col2 = st.columns(2)

with col1:
    product = st.text_input("Your Product / Brand", placeholder="e.g. CeraVe Moisturizing Cream")
    category = st.text_input("Product Category", placeholder="e.g. face moisturizer")

with col2:
    query = st.text_input("Shopper Query", placeholder="e.g. best moisturizer for dry sensitive skin")
    competitors = st.text_input("Competitors (comma separated)", placeholder="e.g. Neutrogena, La Roche-Posay")

run = st.button("🚀 Analyze My AI Visibility", use_container_width=True)

# ── RUN ──────────────────────────────────────────────────────
if run:
    if not product or not query:
        st.warning("Please fill in Product Name and Shopper Query.")
        st.stop()

    competitor_list = [c.strip() for c in competitors.split(",") if c.strip()] if competitors else []

    # STEP 1 → MULTI RUN QUERY
    with st.spinner("⚡ Running 3 AI engines × 3 times each (~10s)..."):
        responses = asyncio.run(query_all_models(query))

    # STEP 2 → SCORING
    scored = score_responses(responses, product, competitor_list)
    report = build_report(scored, product, query, competitor_list)
    
    # STEP 3 → STATIC TIPS
    static_tips = build_static_tips(
        mention_count=report["mention_count"],
        best_rank=report["best_rank"],
        overall_score=report["overall_score"],
        product_name=product,
        query=query,
        competitors=competitor_list,
        leaderboard=report["leaderboard"],
    )

    # STEP 4 → LLM TIPS
    with st.spinner("🧠 Generating smart suggestions..."):
        llm_tips = asyncio.run(generate_ai_tips(
            product_name=product,
            category=category,
            query=query,
            overall_score=report["overall_score"],
            mention_count=report["mention_count"],
            best_rank=report["best_rank"],
            leaderboard=report["leaderboard"],
            competitors=competitor_list,
            static_tips=static_tips,
        ))

    # Store in session state so it survives download-button rerun
    st.session_state.scored = scored
    st.session_state.responses = responses # Restore this
    st.session_state.report = report
    st.session_state.tips = llm_tips if llm_tips else static_tips
    st.session_state.product_info = {"product": product, "query": query, "competitors": competitor_list}

# ── RENDER RESULTS ──────────────────────────────────────────
if "report" in st.session_state:
    res = st.session_state.report
    scored = st.session_state.scored
    responses = st.session_state.responses # Restore this
    tips = st.session_state.tips
    p_info = st.session_state.product_info
    
    overall_score = res["overall_score"]
    leaderboard = res["leaderboard"]
    mention_count = res["mention_count"]
    best_rank = res["best_rank"]
    grade = res["grade"]

    st.divider()

    # ── SCORE CARDS ───────────────────────────────────────────
    render_score_cards(grade, overall_score, mention_count, best_rank)

    st.divider()

    # ── HOW SCORING WORKS ─────────────────────────────────────
    with st.expander("ℹ️ How is this score calculated?", expanded=False):
        st.markdown("""
**Methodology: 3 AI engines × 3 runs each = 9 total queries**

| What | How |
|---|---|
| **AI Mentions** | How many of the 3 engines named your product (at least once across 3 runs) |
| **Best Rank** | The highest position your product achieved in any numbered list across all runs |
| **Score per engine** | Averaged across 3 runs: **+30** if mentioned · **+50/35/20/10/5** for rank #1–5 · up to **+20** context bonus |
| **Overall Score** | Average of all engine scores (0–100) |
| **Grade** | A ≥ 85 · B ≥ 70 · C ≥ 50 · D ≥ 30 · F < 30 |

> ⚠️ **Rank is only assigned when your product is explicitly named.** If a response lists "Cold Brew Coffee" without mentioning your brand, no rank is claimed.
        """)

    st.divider()

    # ── ENGINE BREAKDOWN ──────────────────────────────────────
    st.subheader("🤖 AI Engine Breakdown")

    display_labels = {
        "llama70b": "🟠 Llama 3.3 70B (Groq)",
        "qwen":     "🔵 Qwen 3 32B (Groq)",
        "llama8b":  "🟢 Llama 3.1 8B (Groq)",
    }

    for model_key, label in display_labels.items():
        data = scored.get(model_key, {})
        rank = data.get("rank", 0)
        score = data.get("score", 0)
        run_scores = data.get("run_scores", [])
        all_runs = responses.get(model_key, [])
        
        if data.get("error"):
            header = f"{label} — ⚠️ Engine Unavailable"
        else:
            status = f"🏆 Rank #{rank}" if rank else ("✅ Mentioned" if data.get("mentioned") else "❌ Not mentioned")
            header = f"{label} — {status} | {score}/100"
            if run_scores:
                header += f" _(runs: {' → '.join(map(str, run_scores))})_"

        with st.expander(header):
            if data.get("error"):
                st.error("This AI engine was unavailable or timed out during the scan.")
            else:
                best_run = next((r for r in all_runs if not r.startswith("[ERROR]")), "No response.")
                st.caption(f"Average Score: {score}/100")
                st.markdown(best_run)
                if p_info.get("competitors"):
                    st.markdown("**Competitors mentioned:**")
                    for comp, found in data.get("competitor_mentions", {}).items():
                        st.write(f"{'✅' if found else '❌'} {comp}")

    st.divider()

    # ── LEADERBOARD ───────────────────────────────────────────
    if leaderboard:
        st.subheader("🏆 Competitor Ranking")
        render_leaderboard(leaderboard, p_info["product"])
        st.divider()

    # ── TIPS UI ───────────────────────────────────────────────
    st.subheader("💡 How to Improve")
    for tip in tips:
        render_tip_card(tip)

    st.divider()

    # ── DOWNLOAD ──────────────────────────────────────────────
    text_report = build_text_report(scored, res, p_info["product"], p_info["query"], p_info["competitors"], tips=tips)

    st.download_button(
        "📥 Download Report card (.txt)",
        data=text_report,
        file_name=f"aeo_{p_info['product'][:20].replace(' ','_')}.txt",
        mime="text/plain",
        use_container_width=True,
    )

else:
    st.info("Enter your product + shopper query above and click Analyze 🚀")
