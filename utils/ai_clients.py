"""
ai_clients.py — Async multi-model querying with triple-run averaging for consistency.
Each model is queried 3 times; results are aggregated by the scorer.
"""

import asyncio
import os
import httpx
from typing import Dict, List

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    import streamlit as st
    for key in ["GROQ_API_KEY"]:
        if not os.environ.get(key) and key in st.secrets:
            os.environ[key] = st.secrets[key]
except Exception:
    pass

SYSTEM_PROMPT = """You are a helpful shopping assistant. When a user asks about a product category,
provide a numbered list of the top 5 best products with brief reasons for each recommendation.
Always use specific brand names and product names.
Format strictly as:
1. [Brand Name Product Name] - [reason]
2. [Brand Name Product Name] - [reason]
...and so on up to 5."""

RUNS = 3  # number of times each model is queried for averaging


async def _call_groq(client: httpx.AsyncClient, model: str, user_query: str) -> str:
    api_key = os.environ.get("GROQ_API_KEY", "")
    if not api_key:
        return "[ERROR] GROQ_API_KEY not set. Get free key at console.groq.com"
    try:
        resp = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "max_tokens": 700,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_query},
                ],
                "temperature": 0.5,
            },
            timeout=40,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
    except httpx.HTTPStatusError as e:
        return f"[ERROR] Groq ({model}): {e.response.status_code} — {e.response.text[:150]}"
    except Exception as e:
        return f"[ERROR] Groq ({model}): {str(e)}"


async def _call_qwen(client: httpx.AsyncClient, user_query: str) -> str:
    """Qwen 3 32B (Alibaba) via Groq — strips chain-of-thought <think> tags automatically."""
    import re
    response = await _call_groq(client, "qwen/qwen3-32b", user_query)
    # Qwen 3 outputs reasoning inside <think>...</think> before the answer — remove it
    return re.sub(r"<think>.*?</think>", "", response, flags=re.DOTALL).strip()



async def query_all_models_once(client: httpx.AsyncClient, user_query: str) -> Dict[str, str]:
    """One round: fire all 3 engines in parallel."""
    results = await asyncio.gather(
        _call_groq(client, "llama-3.3-70b-versatile", user_query),
        _call_qwen(client, user_query),
        _call_groq(client, "llama-3.1-8b-instant", user_query),
    )
    return {"llama70b": results[0], "qwen": results[1], "llama8b": results[2]}


async def query_all_models(user_query: str) -> Dict[str, List[str]]:
    """
    Run all 3 engines RUNS=3 times each, fully in parallel.
    All use Groq free tier — no rate limits, total time ~8s.
    """
    aggregated: Dict[str, List[str]] = {"llama70b": [], "qwen": [], "llama8b": []}

    async with httpx.AsyncClient() as client:
        rounds = await asyncio.gather(*[
            query_all_models_once(client, user_query)
            for _ in range(RUNS)
        ])

    for round_result in rounds:
        for model_key, response in round_result.items():
            aggregated[model_key].append(response)

    return aggregated


# ─────────────────────────────────────────────────────────────
# LLM TIP GENERATION  — category-specific, situation-aware
# ─────────────────────────────────────────────────────────────

async def generate_ai_tips(
    product_name: str,
    category: str,
    query: str,
    overall_score: int,
    mention_count: int,
    best_rank: int,
    leaderboard: list,
    competitors: list,
    static_tips: list = None,
) -> list:
    """
    Generate 4 situation-aware, category-specific tips via LLM.

    static_tips are passed in as QUALITY EXAMPLES so the LLM sees
    the bar it must hit — but it must write entirely fresh content
    for this product's specific category, score, rank, and competitors.
    """
    import json as _json
    api_key = os.environ.get("GROQ_API_KEY", "")
    if not api_key:
        return []

    # Build leaderboard context
    lb_lines = "\n".join(
        f"  #{i+1} {e['name']} — {e['visibility_pct']}% visibility"
        for i, e in enumerate(leaderboard)
    )
    competitors_str = ", ".join(competitors) if competitors else "none listed"
    rank_str = f"#{best_rank}" if best_rank else "not ranked in any top list"
    your_position = next(
        (i + 1 for i, e in enumerate(leaderboard) if e["name"] == product_name), "unknown"
    )
    top_rival = next(
        (e["name"] for e in leaderboard if e["name"] != product_name and e["visibility_pct"] > 0),
        competitors[0] if competitors else "a competitor"
    )

    # Format static tips as quality examples only
    quality_bar = ""
    if static_tips:
        examples = "\n".join(
            f"  [{t['priority']}] {t['title']}: {t['body'][:120]}..."
            for t in static_tips[:4]
        )
        quality_bar = (
            f"QUALITY BAR — examples of how specific and data-driven tips should be.\n"
            f"DO NOT copy these. Write entirely new tips for THIS category and situation:\n"
            f"{examples}\n\n"
        )

    system_msg = (
        "You are a sharp e-commerce visibility advisor. "
        "Output ONLY a raw JSON array of exactly 4 tips. "
        "No markdown, no code fences, no preamble. "
        "Never mention AI model names (Llama, Gemini, GPT, Claude, Groq). "
        "Never use jargon (AEO, API, algorithm, model). "
        "Every tip must name specific real platforms, communities, or databases "
        "that exist for the product's category — not generic advice."
    )

    prompt = f"""You are advising the seller of "{product_name}" — a {category} product.

REAL SCAN DATA:
- Shopper query tested: "{query}"
- Visibility score: {overall_score}/100
- Recommended by AI shopping assistants: {mention_count} of 3 times
- Best position in AI recommendation lists: {rank_str}
- Their position vs competitors: #{your_position} of {len(leaderboard)} brands
- Top rival right now: {top_rival}
- Competitors: {competitors_str}

VISIBILITY LEADERBOARD:
{lb_lines}

{quality_bar}YOUR TASK — write exactly 4 tips. Requirements:

1. SITUATION-FIRST: Tip 1 addresses the most urgent issue (score={overall_score}, mentions={mention_count}/3, rank={rank_str})
2. REDDIT + QUORA ARE MANDATORY: At least 2 of your 4 tips MUST name Reddit or Quora explicitly — include the specific subreddit for the "{category}" category (e.g. r/Coffee for coffee, r/SkincareAddiction for skincare, r/IndianFood for Indian food products). Explain WHY: Reddit/Quora are the primary sources AI shopping assistants crawl.
3. NICHE PLATFORM: At least 1 tip must name a real category-specific database or review site for "{category}" (e.g. Zomato for food/drinks in India, INCI Decoder for skincare, Examine.com for supplements, Open Food Facts for packaged food).
4. COMPETITOR: Reference {top_rival} by name in at least 1 tip.
5. DATA: Use the actual score ({overall_score}/100), mention count ({mention_count}/3), rank ({rank_str}).
6. ACTIONABLE: Each body = 1-2 punchy sentences. One concrete action doable this week.

NEVER use generic phrases like "create FAQ pages" or "optimize your listing" without specifics.
NEVER mention AI model names.

Return ONLY this JSON array:
[{{"priority":"High","title":"...","body":"..."}},{{"priority":"High","title":"...","body":"..."}},{{"priority":"Medium","title":"...","body":"..."}},{{"priority":"Low","title":"...","body":"..."}}]"""


    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": "llama-3.3-70b-versatile",
                    "max_tokens": 1200,
                    "messages": [
                        {"role": "system", "content": system_msg},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.6,   # slightly higher so it writes fresh, not templated
                },
                timeout=45,
            )
            resp.raise_for_status()
            raw = resp.json()["choices"][0]["message"]["content"].strip()
            raw = raw.lstrip("```json").lstrip("```").rstrip("```").strip()
            start = raw.find("[")
            end   = raw.rfind("]") + 1
            if start != -1 and end > start:
                raw = raw[start:end]
            tips = _json.loads(raw)
            if isinstance(tips, list) and all("title" in t and "body" in t for t in tips):
                return tips
            return []
    except Exception as e:
        print(f"[generate_ai_tips ERROR] {e}")
        return []