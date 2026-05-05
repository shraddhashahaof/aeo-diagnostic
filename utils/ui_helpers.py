"""
ui_helpers.py — Reusable Streamlit rendering components for AEO Diagnostic.
"""

import streamlit as st


def render_tip_card(tip: dict) -> None:
    """Render a single tip as a styled amber card with bullet-point body."""
    title = tip.get("title", "")
    body  = tip.get("body", "")
    priority = tip.get("priority", "Medium")

    # Colour the left border by priority
    border_colour = {"High": "#EF4444", "Medium": "#F59E0B", "Low": "#10B981"}.get(priority, "#F59E0B")

    # Split body into bullet sentences (period / semicolon delimited)
    import re
    bullets = [b.strip() for b in re.split(r"[.;]", body) if b.strip()][:3]

    st.markdown(
        f"""
<div style="border-left:4px solid {border_colour}; padding:12px 16px;
            margin-bottom:14px; background:#1e1e2e; border-radius:6px;">
  <p style="color:{border_colour}; font-weight:700; font-size:1rem; margin:0 0 8px 0;">
    {title}
  </p>
  <ul style="margin:0; padding-left:18px; color:#CBD5E1; line-height:1.8;">
    {"".join(f"<li>{b}</li>" for b in bullets)}
  </ul>
</div>""",
        unsafe_allow_html=True,
    )


def render_leaderboard(leaderboard: list, product_name: str) -> None:
    """Render the competitor visibility leaderboard with progress bars."""
    for i, item in enumerate(leaderboard):
        name = item["name"]
        pct  = item["visibility_pct"]
        you  = " ← YOU" if name == product_name else ""
        st.write(f"**{i+1}. {name}{you} — {pct}% visibility**")
        st.progress(pct / 100)


def render_score_cards(grade: str, overall_score: int, mention_count: int, best_rank: int) -> None:
    """Render the four top-line metric cards."""
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Grade",      grade)
    c2.metric("Score",      f"{overall_score}/100")
    c3.metric("AI Mentions", f"{mention_count}/3")
    c4.metric("Best Rank",  f"#{best_rank}" if best_rank else "N/A")
