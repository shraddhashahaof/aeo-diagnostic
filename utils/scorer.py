"""
scorer.py — AEO scoring engine with multi-run averaging and robust mention detection.
"""

import re
from typing import Dict, List, Any
from datetime import datetime


# ─────────────────────────────────────────────────────────────
# TEXT HELPERS
# ─────────────────────────────────────────────────────────────
def _clean(text: str) -> str:
    return text.lower().strip()


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9\s]", "", text.lower())


# ─────────────────────────────────────────────────────────────
# MENTION DETECTION (FIXED)
# ─────────────────────────────────────────────────────────────
def _find_mention(response: str, name: str) -> bool:
    """
    Mention detection:
    - Full name match (always wins)
    - OR brand word + at least one other specific word
      (prevents 'boat' alone matching any boAt product)
    - OR 50%+ keyword match for short names
    """
    resp = _normalize(response)
    name_clean = _normalize(name)

    # Full exact match — always correct
    if name_clean in resp:
        return True

    words = name_clean.split()

    # Ignore generic filler words that appear in any product name
    ignore = {
        "coffee", "cold", "brew", "cream", "gel", "lotion",
        "product", "the", "and", "buds", "air", "pro", "plus",
        "wireless", "earbuds", "headphones", "speaker",
    }
    words = [w for w in words if w not in ignore]

    if not words:
        return False

    if len(words) == 1:
        # Single meaningful word (e.g. "cerave", "neutrogena") — direct match is fine
        return words[0] in resp

    # Multiple meaningful words: require brand word AND at least one other specific word.
    # This prevents "boat" alone matching "boAt Rockers 450" when checking "boAt Airdopes 141".
    brand_word_present = words[0] in resp
    other_words_present = any(w in resp for w in words[1:])

    if brand_word_present and other_words_present:
        return True

    # Fallback: 50%+ keyword match
    hits = sum(1 for w in words if w in resp)
    return hits >= max(2, len(words) // 2)


# ─────────────────────────────────────────────────────────────
# RANK DETECTION
# ─────────────────────────────────────────────────────────────

# Same stopword list used by _find_mention — must stay in sync
_RANK_IGNORE = {
    "coffee", "cold", "brew", "cream", "gel", "lotion",
    "product", "the", "and", "buds", "air", "pro", "plus",
    "wireless", "earbuds", "headphones", "speaker",
}


def _find_rank(response: str, name: str) -> int:
    """
    Return the numbered-list position of *name* in *response*.
    Only matches a line if at least one meaningful brand keyword
    (after stripping generic stopwords) appears on that line.
    Returns 0 if not found or product is not meaningfully mentioned.
    """
    lines = response.split("\n")
    name_clean = _normalize(name)
    words = [w for w in name_clean.split() if w not in _RANK_IGNORE]

    if not words:
        return 0

    for line in lines:
        line_clean = _normalize(line)
        # Require ALL meaningful brand words present on this line
        if all(w in line_clean for w in words):
            match = re.match(r"^\s*(\d+)[\.)]", line.strip())
            if match:
                return int(match.group(1))

    return 0


# ─────────────────────────────────────────────────────────────
# SINGLE RESPONSE SCORING
# ─────────────────────────────────────────────────────────────
def _score_single(response: str, product_name: str, competitors: List[str]) -> Dict[str, Any]:

    if response.startswith("[ERROR]"):
        return {
            "score": 0,
            "mentioned": False,
            "rank": 0,
            "competitor_mentions": {c: False for c in competitors},
            "error": True,
        }

    mentioned = _find_mention(response, product_name)
    # Only look for rank if the product is actually mentioned.
    # This prevents generic words ("cold", "brew") from falsely
    # matching a numbered line and fabricating a rank.
    rank = _find_rank(response, product_name) if mentioned else 0

    score = 0

    if mentioned:
        score += 30

    rank_score = {
        1: 50,
        2: 35,
        3: 20,
        4: 10,
        5: 5,
    }.get(rank, 0)

    score += rank_score

    # Context bonus
    positive_words = [
        "best", "top", "recommended", "great", "excellent",
        "popular", "trusted", "award", "premium", "leading",
        "favorite", "highly rated",
    ]

    context = response.lower()
    bonus = sum(3 for w in positive_words if w in context)
    score += min(bonus, 20)

    score = min(score, 100)

    return {
        "score": score,
        "mentioned": mentioned,
        "rank": rank,
        "competitor_mentions": {
            c: _find_mention(response, c) for c in competitors
        },
        "error": False,
    }


# ─────────────────────────────────────────────────────────────
# MULTI-RUN SCORING
# ─────────────────────────────────────────────────────────────
def score_responses(
    results: Dict[str, List[str]],
    product_name: str,
    competitors: List[str],
) -> Dict[str, Dict]:

    scored = {}

    for model, responses in results.items():

        run_data = [_score_single(r, product_name, competitors) for r in responses]

        valid = [r for r in run_data if not r["error"]]

        if not valid:
            scored[model] = {"error": True}
            continue

        avg_score = int(sum(r["score"] for r in valid) / len(valid))

        mentioned = any(r["mentioned"] for r in valid)

        ranks = [r["rank"] for r in valid if r["rank"] > 0]
        best_rank = min(ranks) if ranks else 0

        comp_mentions = {}
        for c in competitors:
            comp_mentions[c] = any(r["competitor_mentions"][c] for r in valid)

        scored[model] = {
            "score": avg_score,
            "mentioned": mentioned,
            "rank": best_rank,
            "competitor_mentions": comp_mentions,
            "run_scores": [r["score"] for r in valid],
            "error": False,
        }

    return scored


# ─────────────────────────────────────────────────────────────
# REPORT BUILDER (THIS FIXES YOUR IMPORT ERROR)
# ─────────────────────────────────────────────────────────────
def build_report(
    scored: Dict[str, Dict],
    product_name: str,
    query: str,
    competitors: List[str],
) -> Dict[str, Any]:

    valid_models = [v for v in scored.values() if not v.get("error")]

    overall_score = int(sum(v["score"] for v in valid_models) / len(valid_models)) if valid_models else 0

    mention_count = sum(1 for v in valid_models if v["mentioned"])

    best_rank = min(
        [v["rank"] for v in valid_models if v["rank"] > 0],
        default=0
    )

    # Grade
    if overall_score >= 85:
        grade = "A"
    elif overall_score >= 70:
        grade = "B"
    elif overall_score >= 50:
        grade = "C"
    elif overall_score >= 30:
        grade = "D"
    else:
        grade = "F"

    # Leaderboard
    brands = [product_name] + competitors
    leaderboard = []

    for b in brands:
        count = sum(
            1 for v in valid_models
            if (b == product_name and v["mentioned"]) or
               (b != product_name and v["competitor_mentions"].get(b, False))
        )

        # Visibility pct is out of the TOTAL 3 engines, not just responding ones.
        # This keeps it consistent with the "Mention Count (X/3)" on the scorecard.
        pct = int((count / 3) * 100)

        # Best rank this brand achieved across all model runs
        if b == product_name:
            brand_rank = min(
                [v["rank"] for v in valid_models if v["rank"] > 0],
                default=99
            )
        else:
            # Competitors — we don't track their rank, treat as unranked
            brand_rank = 99

        leaderboard.append({
            "name": b,
            "visibility_pct": pct,
            "count": count,
            "best_rank": brand_rank,
        })

    # Sort by visibility %, then by best rank (lower = better) as tiebreaker
    leaderboard.sort(key=lambda x: (-x["visibility_pct"], x["best_rank"]))

    return {
        "overall_score": overall_score,
        "grade": grade,
        "mention_count": mention_count,
        "best_rank": best_rank,
        "leaderboard": leaderboard,
        "tips": [],  # handled separately
    }


# ─────────────────────────────────────────────────────────────
# STATIC TIPS  — situation-aware, fully personalised
# ─────────────────────────────────────────────────────────────
def build_static_tips(
    mention_count: int,
    best_rank: int,
    overall_score: int,
    product_name: str,
    query: str,
    competitors: List[str],
    leaderboard: List[Dict] = None,
) -> List[Dict[str, str]]:
    """
    Produce 4–6 high-quality, data-driven tips shown directly to the user.
    Every tip references real numbers (score, rank, mention_count) and
    real competitor names — no generic boilerplate.
    """
    tips: List[Dict[str, str]] = []
    leaderboard = leaderboard or []

    # Competitors ahead of the product in the leaderboard
    ahead = [
        e["name"] for e in leaderboard
        if e["name"] != product_name and e["visibility_pct"] > 0
    ]
    top_rival = ahead[0] if ahead else (competitors[0] if competitors else "your top competitor")
    rival_str = (
        f"{ahead[0]} and {ahead[1]}" if len(ahead) >= 2
        else (ahead[0] if ahead else top_rival)
    )

    short_query = query[:70]

    # ── TIP 1: Visibility / Mention ───────────────────────────
    if mention_count == 0:
        tips.append({
            "priority": "High",
            "title": "🚨 Zero AI Visibility — You're Invisible Right Now",
            "body": (
                f"Across 9 queries (3 AI engines × 3 runs), {product_name} was never mentioned. "
                f"This week: get listed on at least 2 authoritative comparison sites — "
                f"Wirecutter, Consumer Reports, or category-specific review blogs. "
                f"Then publish a FAQ page on your site that directly answers: \"{short_query}\"."
            ),
        })
    elif mention_count < 3:
        tips.append({
            "priority": "High",
            "title": f"Patchy Visibility — {mention_count} of 3 AI Engines See You",
            "body": (
                f"{product_name} shows up in {mention_count}/3 AI engines even after 3 runs each. "
                f"The missing engines pull from different sources — get your product listed on "
                f"Open Food Facts, iHerb, or category databases AI crawls. "
                f"Also create a dedicated FAQ page on your site answering: \"{short_query}\"."
            ),
        })
    else:
        tips.append({
            "priority": "Low",
            "title": "All 3 Engines See You — Now Win the Top Spot",
            "body": (
                f"All 3 AI engines mention {product_name} consistently — that's strong. "
                f"Your next goal: dominate rank #1 across all engines, not just some. "
                f"Focus on earning 'best for X' labels from review blogs in your category."
            ),
        })

    # ── TIP 2: Rank improvement ────────────────────────────────
    if best_rank == 0 and mention_count > 0:
        tips.append({
            "priority": "High",
            "title": "Mentioned But Never Ranked — AI Treats You as Secondary",
            "body": (
                f"AI engines mention {product_name} but don't rank it in their top 5 lists. "
                f"That means shoppers don't see you. Get 3–5 independent blog reviews that "
                f"specifically name you as 'best' or 'top pick' — AI learns rankings from these citations. "
                f"YouTube reviews and Reddit threads also count."
            ),
        })
    elif best_rank == 1:
        tips.append({
            "priority": "Low",
            "title": "Ranked #1 in Some Engines — Lock It In",
            "body": (
                f"{product_name} has hit rank #1 — now make it consistent across all runs. "
                f"Every time a new blog, Reddit post, or YouTube video names you #1 for "
                f"\"{short_query}\", you reinforce that signal. "
                f"Aim for 2–3 new citations this week."
            ),
        })
    elif best_rank == 2:
        tips.append({
            "priority": "Medium",
            "title": f"Ranked #2 — One Spot Away From #1",
            "body": (
                f"{product_name} is ranked #2, just behind {top_rival}. "
                f"Find 3 review articles or Reddit posts that rank {top_rival} #1 — "
                f"then reach out or answer in those threads to position {product_name} as the alternative. "
                f"One viral Reddit comment citing you as better can flip rankings within weeks."
            ),
        })
    elif best_rank > 2:
        tips.append({
            "priority": "Medium",
            "title": f"Ranked #{best_rank} — Push Into the Top 2",
            "body": (
                f"You're ranked #{best_rank} while {rival_str} lead the pack. "
                f"Target 'best of' blog posts in your category — ask for inclusion or write a guest post. "
                f"Update your product listing with use-case keywords that match \"{short_query}\" exactly."
            ),
        })

    # ── TIP 3: Competitor gap — only if there are rivals ahead ──
    if ahead:
        tips.append({
            "priority": "Medium",
            "title": f"Outrank {top_rival} With Independent Reviews",
            "body": (
                f"{top_rival} has higher AI visibility than {product_name} right now. "
                f"Search Reddit for threads asking about \"{short_query}\" — "
                f"answer authentically, naming {product_name} with a specific reason it's better. "
                f"Do the same on Quora. One well-upvoted answer can cascade into AI citations within days."
            ),
        })

    # ── TIP 4: Listing / structured content ────────────────────
    tips.append({
        "priority": "Medium",
        "title": "Make Your Listing AI-Readable",
        "body": (
            f"AI engines scrape product listings for structured facts. "
            f"Ensure your title contains the exact phrase from: \"{short_query}\". "
            f"Add bullet points that directly answer: 'What makes it different?', "
            f"'Who is it for?', 'How does it compare to {top_rival}?'. "
            f"Comparison tables are especially powerful — AI extracts them as objective facts."
        ),
    })

    # ── TIP 5: Q&A seeding ────────────────────────────────────
    tips.append({
        "priority": "Medium",
        "title": "Seed Q&A Content on Reddit & Quora This Week",
        "body": (
            f"Search Quora and Reddit for any question close to \"{short_query}\" — "
            f"answer it naturally using {product_name}'s name and one specific differentiator. "
            f"A single well-ranked Reddit comment can cascade into AI citations. "
            f"Look for niche subreddits and forums specific to your product category."
        ),
    })


    # ── TIP 6: Scan cadence ────────────────────────────────────
    tips.append({
        "priority": "Low",
        "title": "Run This Scan Weekly — Scores Shift Fast",
        "body": (
            f"Your current score is {overall_score}/100. AI models update frequently and "
            f"citation sources shift. Run this scan weekly across 5–10 different shopper queries. "
            f"A 10-point score improvement typically maps to 5–15% more AI-driven traffic."
        ),
    })

    return tips


# ─────────────────────────────────────────────────────────────
# TEXT REPORT — seller-friendly, no jargon
# ─────────────────────────────────────────────────────────────
def build_text_report(
    scored: Dict[str, Dict],
    report: Dict[str, Any],
    product_name: str,
    query: str,
    competitors: List[str],
    tips: List[Dict] = None,
) -> str:

    grade        = report["grade"]
    score        = report["overall_score"]
    mention_count = report["mention_count"]
    best_rank    = report["best_rank"]
    leaderboard  = report["leaderboard"]
    tips         = tips or []

    # Plain-English grade summary
    grade_summary = {
        "A": "Great news — AI shopping assistants actively recommend your product. Keep it up.",
        "B": "AI knows your product. Focus on getting to the #1 spot consistently.",
        "C": "Your product appears sometimes, but not reliably. Visibility needs work.",
        "D": "AI barely recommends your product. Take action this week.",
        "F": "AI doesn't know your product exists yet. Start from the basics.",
    }.get(grade, "")

    # AI engine results in plain English (no model names)
    ai_labels = {
        "llama70b": "AI Assistant 1",
        "qwen":     "AI Assistant 2",
        "llama8b":  "AI Assistant 3",
    }
    engine_lines = []
    for key, label in ai_labels.items():
        data = scored.get(key, {})
        if data.get("error"):
            engine_lines.append(f"  {label}: unavailable during this scan")
            continue
        mentioned = "✓ Recommended you" if data.get("mentioned") else "✗ Did not recommend you"
        r = data.get("rank", 0)
        rank_str = f"ranked you #{r}" if r else "did not place you in top 5"
        engine_lines.append(f"  {label}: {mentioned} — {rank_str}")

    # Competitor leaderboard
    lb_lines = []
    for i, b in enumerate(leaderboard):
        you = " ← YOU" if b["name"] == product_name else ""
        lb_lines.append(f"  {i+1}. {b['name']}{you}  —  {b['visibility_pct']}% of AI assistants recommend them")

    # Action plan — clean, numbered, no [Priority] brackets
    tips_lines = []
    for i, tip in enumerate(tips, 1):
        title = tip.get("title", "").lstrip("🚨🔸").strip()
        body  = tip.get("body", "")
        tips_lines.append(f"  {i}. {title}\n     {body}")

    action_block = "\n\n".join(tips_lines) if tips_lines else "  No tips generated — please re-run the scan."

    rank_line = f"#{best_rank} in AI recommendation lists" if best_rank else "Not yet ranked in any AI top list"

    return f"""AEO DIAGNOSTIC REPORT
AI Visibility Report Card for {product_name}
Generated: {datetime.now().strftime("%d %b %Y, %I:%M %p")}
─────────────────────────────────────────────────

WHAT AI SHOPPING ASSISTANTS THINK OF YOUR PRODUCT
─────────────────────────────────────────────────

When a shopper searched: "{query}"

  Overall Grade:    {grade}  —  {grade_summary}
  Visibility Score: {score}/100
  Recommended by:   {mention_count} out of 3 AI assistants
  Best position:    {rank_line}

─────────────────────────────────────────────────
HOW EACH AI ASSISTANT RESPONDED
─────────────────────────────────────────────────

{chr(10).join(engine_lines)}

─────────────────────────────────────────────────
HOW YOU COMPARE TO COMPETITORS
─────────────────────────────────────────────────

{chr(10).join(lb_lines)}

─────────────────────────────────────────────────
YOUR ACTION PLAN — WHAT TO DO THIS WEEK
─────────────────────────────────────────────────

{action_block}

─────────────────────────────────────────────────
This report was generated by AEO Diagnostic.
Run weekly to track your AI visibility trend.
─────────────────────────────────────────────────""".strip()


# ─────────────────────────────────────────────────────────────
# JSON REPORT — structured data for developers / teams
# ─────────────────────────────────────────────────────────────
def build_json_report(
    scored: Dict[str, Dict],
    report: Dict[str, Any],
    product_name: str,
    query: str,
    tips: List[Dict] = None,
) -> str:
    import json

    engine_labels = {
        "llama70b": "AI Assistant 1 (Llama 3.3 70B)",
        "qwen":     "AI Assistant 2 (Qwen 3 32B)",
        "llama8b":  "AI Assistant 3 (Llama 3.1 8B)",
    }

    engines = {}
    for key, label in engine_labels.items():
        data = scored.get(key, {})
        if data.get("error"):
            engines[label] = {"status": "unavailable"}
        else:
            engines[label] = {
                "mentioned":   data.get("mentioned", False),
                "best_rank":   data.get("rank", 0) or None,
                "score":       data.get("score", 0),
                "run_scores":  data.get("run_scores", []),
            }

    payload = {
        "generated_at":   datetime.now().isoformat(),
        "product":        product_name,
        "query":          query,
        "overall": {
            "grade":          report["grade"],
            "score":          report["overall_score"],
            "mention_count":  report["mention_count"],
            "best_rank":      report["best_rank"] or None,
        },
        "engines":        engines,
        "leaderboard": [
            {
                "rank":           i + 1,
                "name":           b["name"],
                "is_you":         b["name"] == product_name,
                "visibility_pct": b["visibility_pct"],
            }
            for i, b in enumerate(report["leaderboard"])
        ],
        "action_plan": [
            {
                "priority": t.get("priority"),
                "title":    t.get("title", "").lstrip("🚨🔸").strip(),
                "body":     t.get("body"),
            }
            for t in (tips or [])
        ],
    }

    return json.dumps(payload, indent=2, ensure_ascii=False)
