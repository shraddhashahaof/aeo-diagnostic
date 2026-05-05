# 🔍 AEO Diagnostic
### AI Answer Engine Optimization — See How Your Product Ranks Across AI Shopping Assistants

> Built for **Pixii.ai** Founding Engineer Take-Home Assignment  
> By **Shraddha Shrenikkumar Shaha**  
> Vishwakarma Institute of Technology, Pune | B.Tech Computer Engineering | CGPA 9.16/10  
> Google Software Apprentice · Built AI agents for 15+ enterprise clients · Speaker @ Google "Build What's Next with AI" ·  Finalist — Meta OpenEnv Hackathon

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://aeo-diagnostic-fmbsi3qffesxn5esuvezgy.streamlit.app/)
[![Demo Video](https://img.shields.io/badge/Demo-Watch%20on%20Drive-blue?logo=google-drive)](https://drive.google.com/file/d/1t4U9P_0kwu1TVLw1fm3hpQtiBK4J5VRW/view?usp=sharing)

🔴 **[Live App](https://aeo-diagnostic-fmbsi3qffesxn5esuvezgy.streamlit.app/)** &nbsp;|&nbsp; 🎬 **[Demo Video](https://drive.google.com/file/d/1t4U9P_0kwu1TVLw1fm3hpQtiBK4J5VRW/view?usp=sharing)**

---

## 🎯 The Problem

When shoppers ask ChatGPT or Gemini *"best moisturizer for dry skin"*, AI picks the winner — and if your brand isn't mentioned, you lose the sale. Most Amazon sellers have no idea where they stand.

**AEO Diagnostic** fires your exact shopper query at **3 AI engines × 3 runs each** (9 total queries), averages the scores for consistency, and gives you a full competitive report with an actionable fix-it guide.

---

## 💡 What You Get

1. **A score out of 100 + letter grade** — instantly know if AI recommends your product
2. **Per-engine breakdown** — see which AI assistants mention you, at what rank, across all 3 runs
3. **Competitor leaderboard** — ranked by AI visibility, so you know exactly who's beating you and by how much
4. **Fix-it action plan** — situation-aware tips that name the exact platforms, communities, and content moves for your category
5. **Downloadable report card** — share with your team or revisit next week

---

## 📥 Report Download

The downloadable `.txt` report includes:
- Overall grade, score, and what it means in plain English
- Per-engine breakdown with all 3 run scores shown
- Full competitor leaderboard with visibility percentages
- Prioritised action plan (High / Medium / Low)
- Scoring methodology explanation

---

## 🚀 Setup & Run

### Step 1 — Clone
```bash
git clone https://github.com/shraddhashahaof/aeo-diagnostic.git
cd aeo-diagnostic
```

### Step 2 — Install
```bash
pip install -r requirements.txt
```

### Step 3 — Get Free API Key (no credit card needed)

| Key | Where to get it |
|-----|----------------|
| `GROQ_API_KEY` | [console.groq.com](https://console.groq.com) → API Keys |

> All three AI engines (Llama 70B, Qwen 3 32B, Llama 8B) and the tip generator all run on a single Groq API key.

### Step 4 — Set key
```bash
cp .env.example .env
# Edit .env and fill in your GROQ_API_KEY
```

### Step 5 — Run
```bash
streamlit run app.py
```

Opens at `http://localhost:8501` 🎉

---

## ☁️ Deploy Free (Streamlit Cloud)

1. Push to a public GitHub repo
2. Go to [share.streamlit.io](https://share.streamlit.io) → New app
3. In **Advanced → Secrets**, add:
```toml
GROQ_API_KEY = "gsk_..."
```
4. Deploy → live URL in ~2 minutes ✅

---

## 🏗️ Architecture

```
User Query
    │
    ▼
asyncio.gather() — 3 parallel rounds simultaneously
    │
    ├── Round 1 ──► [Llama 3.3 70B] [Qwen 3 32B] [Llama 3.1 8B]
    ├── Round 2 ──► [Llama 3.3 70B] [Qwen 3 32B] [Llama 3.1 8B]
    └── Round 3 ──► [Llama 3.3 70B] [Qwen 3 32B] [Llama 3.1 8B]
                              │
                    score_responses()
                    • mention detection
                    • rank extraction (regex on numbered lists)
                    • positive sentiment scoring
                    • 3-run averaging per engine
                              │
                    build_report()
                    • overall score & grade
                    • competitor leaderboard
                    • prioritised tips
                    • rich text report
```

---

## 📊 Scoring Methodology

Each engine is queried **3 times**. Scores are averaged across runs for consistency.

| Signal | Points |
|--------|--------|
| Brand mentioned | +30 |
| Ranked #1 | +50 |
| Ranked #2 | +35 |
| Ranked #3 | +20 |
| Ranked #4 | +10 |
| Ranked #5 | +5 |
| Positive language near brand | +4 per word (max +20) |

**Mention threshold:** brand must appear in ≥2 of 3 runs to count as "mentioned."  
**Overall score:** average across all 3 engines. **Grade:** A ≥85, B ≥70, C ≥50, D ≥30, F <30.

---

## 🔁 Why Triple-Run Averaging?

AI responses are non-deterministic — the same query can produce different rankings each time. Querying 3× per engine and averaging eliminates one-off flukes and gives a statistically stable visibility score. This is the same principle used in A/B testing: more samples = more reliable signal.

---

## ⚙️ Key Design Decisions

- **Parallel async** — All 9 queries fire simultaneously via `asyncio.gather()`. Total time ≈ slowest single API call, not the sum of all 9.
- **Majority voting for mentions** — A brand is counted as "mentioned" only if it appears in ≥2 of 3 runs per engine.
- **Best rank across runs** — We take the best (lowest) rank seen across 3 runs, since that represents the engine's peak recognition.
- **Qwen 3 chain-of-thought stripping** — Qwen 3 32B outputs reasoning inside `<think>…</think>` tags before the answer; these are automatically stripped so scoring only runs on the final recommendation text.
- **Free-tier only** — `llama-3.3-70b-versatile`, `qwen/qwen3-32b`, `llama-3.1-8b-instant` — no credit card needed.

---

## 🛠️ APIs & Tools Used

| Tool | Model | Purpose | Free? |
|------|-------|---------|-------|
| **Groq API** | `llama-3.3-70b-versatile` | AI Engine 1 — high-quality large model | ✅ Yes |
| **Groq API** | `qwen/qwen3-32b` | AI Engine 2 — Alibaba's reasoning model (chain-of-thought stripped) | ✅ Yes |
| **Groq API** | `llama-3.1-8b-instant` | AI Engine 3 — fast lightweight model | ✅ Yes |
| **Groq API** | `llama-3.3-70b-versatile` | LLM tip generation — situation-aware action plan | ✅ Yes |
| **Streamlit** | — | UI + free cloud deploy | ✅ Yes |
| **httpx** | — | Async HTTP for all API calls | ✅ OSS |

> **Why all Groq?** Groq's inference API is the fastest free-tier option available — typical response times of 1–2s per call vs 5–10s for hosted alternatives. Running 9 queries in parallel across 3 models completes in ~8 seconds total.

---

## 📁 File Structure

```
aeo-diagnostic/
├── app.py                    # Streamlit UI + orchestration
├── utils/
│   ├── ai_clients.py         # Async triple-run multi-model queries + LLM tip generation
│   ├── scorer.py             # Scoring engine + report builder
│   └── ui_helpers.py         # Score cards, leaderboard, tip card renderers
├── .streamlit/
│   └── config.toml           # Light theme config
├── .env.example              # API key template
├── requirements.txt
└── README.md
```

---

## 🔮 If I Had More Time

Right now, AEO Diagnostic is a snapshot tool. Here's where I'd take it to make it genuinely useful in a seller's **weekly workflow**:

### 1. 📈 Weekly Score Tracking
The real value isn't the number — it's the trend. Did last week's Reddit post move your score? Did a competitor's blog citation push them ahead of you? I'd store every scan in Supabase and surface a score-over-time chart so sellers can see exactly which content changes are working — and which aren't.

### 2. ✍️ Auto-Generate the Content That Improves Visibility
Right now, the tool tells you *what to do*. The next step is doing it for you — draft the actual Reddit answer for r/SkincareAddiction, write the Quora response, or generate updated listing copy based on what the top-ranking competitors are saying. That's where this goes from a diagnostic to a **growth tool**.

### 3. 🔗 Paste a Link, Get the Report
Reduce friction to zero. Input an Amazon product URL → the tool scrapes the listing, auto-generates 20 relevant shopper queries, runs the full diagnostic, and hands you a report. No manual input, no guesswork.

The goal isn't more features — it's making this something sellers can open every Monday and actually rely on.

---

## 👤 About the Builder

**Shraddha Shrenikkumar Shaha**

- 🎓 B.Tech Computer Engineering, Vishwakarma Institute of Technology, Pune — CGPA 9.16/10
- 🏫 Diploma in Computer Engineering, Government Polytechnic Miraj — 97.31%
- 💼 Google Software Apprentice — built AI agents & automation for 15+ enterprise clients across Manufacturing, Retail, Logistics (TCS, L&TFS, Tata Elxsi)
- 🎤 Speaker @ Google "Build What's Next with AI" flagship partner event
- 🧑‍🏫 Lab Moderator — mentored 120+ participants building agents with Google ADK
- 🥈 Finalist — Meta OpenEnv Hackathon
- 🏆 Voice Idea Agent approved by client Senior VPs → went to production
- 🔁 Reconciliation architecture adopted as primary template across multiple enterprise clients

---

*Built with purpose — helping Amazon sellers win in the AI-first era of shopping.* 🚀