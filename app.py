"""
backend/app.py
──────────────────────────────────────────────────────────────────────────────
AI Startup Idea Generator – Flask Backend
Serves all API endpoints consumed by the frontend.
Calls the Anthropic claude-sonnet API for generative responses and uses
the pre-trained Random Forest model for success prediction.
──────────────────────────────────────────────────────────────────────────────
"""

import os
import sys
import json
import pickle
import random
import re
import textwrap
from pathlib import Path
from flask import Flask, request, jsonify, send_from_directory

# ── Optional Anthropic client (graceful degradation) ─────────────────────────
try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

# ── Flask app setup ───────────────────────────────────────────────────────────
BASE_DIR     = Path(__file__).parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
MODELS_DIR   = BASE_DIR / "models"

app = Flask(__name__, static_folder=str(FRONTEND_DIR), static_url_path="")

# ── Manual CORS (no flask-cors dependency) ───────────────────────────────────
@app.after_request
def add_cors(response):
    response.headers["Access-Control-Allow-Origin"]  = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type,Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
    return response

@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    """Serve frontend static files."""
    target = FRONTEND_DIR / path
    if path and target.exists():
        return send_from_directory(str(FRONTEND_DIR), path)
    return send_from_directory(str(FRONTEND_DIR), "index.html")

# ── Load ML model ─────────────────────────────────────────────────────────────
MODEL_PATH = MODELS_DIR / "startup_model.pkl"
ml_pipeline = None
if MODEL_PATH.exists():
    with open(MODEL_PATH, "rb") as f:
        ml_pipeline = pickle.load(f)
    print(f"✅  ML model loaded from {MODEL_PATH}")
else:
    print("⚠️   ML model not found – run  python models/train_model.py  first")

# ── Anthropic helper ──────────────────────────────────────────────────────────
def call_claude(system_prompt: str, user_prompt: str) -> str:
    """
    Call Claude claude-sonnet-4.  Falls back to deterministic mock data
    if the API key is absent or the package is not installed.
    """
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if ANTHROPIC_AVAILABLE and api_key:
        client = anthropic.Anthropic(api_key=api_key)
        msg = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1500,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}]
        )
        return msg.content[0].text
    # ── Deterministic fallback so the app works without an API key ────────────
    return None   # signals caller to use mock data


def parse_json_response(raw: str) -> dict:
    """Strip markdown fences and parse JSON safely."""
    cleaned = re.sub(r"```(?:json)?|```", "", raw or "").strip()
    try:
        return json.loads(cleaned)
    except Exception:
        return {}


# ════════════════════════════════════════════════════════════════════════════
#  ENDPOINT 1 – Generate Startup Idea
# ════════════════════════════════════════════════════════════════════════════
@app.route("/api/generate", methods=["POST", "OPTIONS"])
def generate_idea():
    if request.method == "OPTIONS":
        return jsonify({}), 200

    body      = request.get_json(force=True) or {}
    interests = body.get("interests", "technology")
    budget    = body.get("budget", "seed")
    skills    = body.get("skills", "programming")
    market    = body.get("market", "B2C")

    system = textwrap.dedent("""
        You are an expert startup advisor with 20 years of experience.
        Always respond ONLY with valid JSON – no markdown, no explanation.
        Use this exact schema:
        {
          "name": "Startup Name",
          "tagline": "One-sentence tagline",
          "description": "2-3 sentence compelling description",
          "targetAudience": "Specific audience description",
          "revenueModel": "How the startup makes money",
          "mvpSteps": ["step 1", "step 2", "step 3", "step 4", "step 5"],
          "techStack": ["Tech1", "Tech2", "Tech3", "Tech4", "Tech5"],
          "marketSize": "$XB global market",
          "timeToMarket": "X months"
        }
    """)
    prompt = (
        f"Generate a creative, viable startup idea for someone with:\n"
        f"- Interests: {interests}\n"
        f"- Budget: {budget}\n"
        f"- Skills: {skills}\n"
        f"- Target market: {market}\n"
        f"Make it specific, innovative and realistic for the given budget."
    )

    raw = call_claude(system, prompt)
    if raw:
        data = parse_json_response(raw)
        if data:
            return jsonify({"success": True, "data": data})

    # ── Mock fallback ─────────────────────────────────────────────────────────
    mock = {
        "name": f"{interests.split()[0].title()}Connect",
        "tagline": f"The smarter way to experience {interests}",
        "description": (
            f"A platform that leverages {skills} to solve real problems in the "
            f"{interests} space. Designed for {market} customers on a {budget} budget, "
            "it bridges the gap between demand and access."
        ),
        "targetAudience": f"Young professionals and enthusiasts interested in {interests}, ages 22–40",
        "revenueModel": "Freemium SaaS – free tier + $19/month Pro + enterprise licensing",
        "mvpSteps": [
            "Conduct 20 customer discovery interviews",
            "Build a no-code landing page and collect signups",
            "Develop core feature prototype (4-6 weeks)",
            "Launch beta to first 50 users and iterate",
            "Onboard first 10 paying customers"
        ],
        "techStack": ["React", "Python/FastAPI", "PostgreSQL", "Redis", "AWS"],
        "marketSize": "$4.5B global market",
        "timeToMarket": "4-6 months"
    }
    return jsonify({"success": True, "data": mock})


# ════════════════════════════════════════════════════════════════════════════
#  ENDPOINT 2 – Idea Analysis (NLP / SWOT)
# ════════════════════════════════════════════════════════════════════════════
@app.route("/api/analyze", methods=["POST", "OPTIONS"])
def analyze_idea():
    if request.method == "OPTIONS":
        return jsonify({}), 200

    body     = request.get_json(force=True) or {}
    idea     = body.get("idea", "")
    industry = body.get("industry", "Technology")
    stage    = body.get("stage", "Idea")

    system = textwrap.dedent("""
        You are a sharp startup analyst performing NLP-based business analysis.
        Respond ONLY with valid JSON – no markdown:
        {
          "strengths":    ["point1", "point2", "point3", "point4"],
          "weaknesses":   ["point1", "point2", "point3", "point4"],
          "marketDemand": ["insight1", "insight2", "insight3"],
          "competitors":  ["name: detail", "name: detail", "name: detail"],
          "suggestions":  ["action1", "action2", "action3", "action4"],
          "overallScore": 72
        }
    """)
    prompt = (
        f"Analyze this startup idea:\n\"{idea}\"\n"
        f"Industry: {industry}  |  Stage: {stage}\n"
        "Be specific, honest and actionable."
    )

    raw = call_claude(system, prompt)
    if raw:
        data = parse_json_response(raw)
        if data:
            return jsonify({"success": True, "data": data})

    # ── Mock fallback ─────────────────────────────────────────────────────────
    mock = {
        "strengths":    [
            "Clear problem definition with measurable pain point",
            "Growing TAM with strong tailwinds",
            "Low technical barrier to MVP",
            "Recurring revenue potential"
        ],
        "weaknesses":   [
            "Market may be crowded with well-funded incumbents",
            "Customer acquisition cost could be high",
            "Dependency on third-party APIs adds risk",
            "Requires network effects to reach critical mass"
        ],
        "marketDemand": [
            "Search volume for related terms up 40% YoY",
            "Venture funding in this sector tripled since 2021",
            "Enterprise buyers increasingly seeking solutions"
        ],
        "competitors":  [
            "CompetitorA: Market leader, $50M raised, strong brand",
            "CompetitorB: Growing challenger, niche focus",
            "CompetitorC: Open-source alternative, limited support"
        ],
        "suggestions":  [
            "Focus on a narrow niche first to build traction",
            "Build a community before launching the product",
            "Partner with complementary tools for distribution",
            "Launch a freemium tier to lower acquisition friction"
        ],
        "overallScore": random.randint(55, 82)
    }
    return jsonify({"success": True, "data": mock})


# ════════════════════════════════════════════════════════════════════════════
#  ENDPOINT 3 – Location Risk Analysis
# ════════════════════════════════════════════════════════════════════════════

# Simulated city data – realistic proxies for Indian metros + global cities
CITY_DB = {
    # city_lower: {population_m, gdp_per_capita_k_usd, internet_pct, startup_density, competition_idx}
    "mumbai":    {"pop": 20.7, "gdp": 2.9,  "internet": 72, "startup": 88, "comp": 82},
    "bangalore": {"pop": 12.3, "gdp": 3.8,  "internet": 81, "startup": 95, "comp": 88},
    "delhi":     {"pop": 31.0, "gdp": 2.5,  "internet": 68, "startup": 80, "comp": 75},
    "hyderabad": {"pop": 10.0, "gdp": 3.2,  "internet": 75, "startup": 84, "comp": 70},
    "pune":      {"pop":  6.8, "gdp": 2.8,  "internet": 78, "startup": 76, "comp": 65},
    "chennai":   {"pop":  7.5, "gdp": 2.6,  "internet": 70, "startup": 72, "comp": 60},
    "kolkata":   {"pop": 14.0, "gdp": 1.8,  "internet": 55, "startup": 58, "comp": 48},
    "ahmedabad": {"pop":  8.4, "gdp": 2.4,  "internet": 65, "startup": 66, "comp": 55},
    "new york":  {"pop": 19.0, "gdp": 72.0, "internet": 95, "startup": 97, "comp": 96},
    "san francisco": {"pop": 4.7, "gdp": 110.0,"internet": 98,"startup": 99, "comp": 98},
    "london":    {"pop":  9.5, "gdp": 62.0, "internet": 96, "startup": 94, "comp": 92},
    "singapore": {"pop":  5.9, "gdp": 65.0, "internet": 98, "startup": 92, "comp": 88},
    "dubai":     {"pop":  3.5, "gdp": 40.0, "internet": 96, "startup": 85, "comp": 82},
    "tokyo":     {"pop": 13.9, "gdp": 50.0, "internet": 97, "startup": 88, "comp": 85},
    "berlin":    {"pop":  3.7, "gdp": 45.0, "internet": 95, "startup": 90, "comp": 80},
    "jakarta":   {"pop": 10.5, "gdp": 4.2,  "internet": 60, "startup": 68, "comp": 58},
    "nairobi":   {"pop":  4.4, "gdp": 2.1,  "internet": 52, "startup": 65, "comp": 42},
    "lagos":     {"pop": 15.0, "gdp": 1.5,  "internet": 42, "startup": 58, "comp": 38},
}

def get_city_data(city: str) -> dict:
    """Return city stats, falling back to generic estimates."""
    key = city.strip().lower()
    if key in CITY_DB:
        return CITY_DB[key]
    # Generic moderate-city defaults with slight randomness
    return {
        "pop": round(random.uniform(1.5, 8.0), 1),
        "gdp": round(random.uniform(1.5, 10.0), 1),
        "internet": random.randint(45, 80),
        "startup": random.randint(45, 75),
        "comp": random.randint(40, 70),
    }

@app.route("/api/location", methods=["POST", "OPTIONS"])
def location_risk():
    if request.method == "OPTIONS":
        return jsonify({}), 200

    body     = request.get_json(force=True) or {}
    idea     = body.get("idea", "")
    city     = body.get("city", "Mumbai")
    industry = body.get("industry", "Consumer Services")
    model    = body.get("model", "B2C App")

    cd = get_city_data(city)

    # ── Compute composite scores ──────────────────────────────────────────────
    market_size_score    = min(100, int(cd["pop"] * 3.5 + cd["gdp"] * 0.4))
    infrastructure_score = min(100, int(cd["internet"] * 0.7 + cd["startup"] * 0.3))
    demand_fit_score     = min(100, int(cd["startup"] * 0.6 + cd["internet"] * 0.4))
    competition_score    = max(10, 100 - cd["comp"])          # lower competition = higher score
    regulatory_score     = random.randint(50, 85)
    talent_score         = min(100, int(cd["startup"] * 0.8 + random.randint(0, 20)))

    overall = int(
        market_size_score    * 0.20 +
        infrastructure_score * 0.18 +
        demand_fit_score     * 0.22 +
        competition_score    * 0.18 +
        regulatory_score     * 0.12 +
        talent_score         * 0.10
    )

    if overall >= 65:
        risk_level = "Low"
        risk_color = "green"
        risk_reason = f"Strong market fundamentals in {city} favour this idea."
    elif overall >= 42:
        risk_level = "Medium"
        risk_color = "orange"
        risk_reason = f"{city} shows mixed signals – targeted go-to-market needed."
    else:
        risk_level = "High"
        risk_color = "red"
        risk_reason = f"{city} presents significant headwinds for this business model."

    data = {
        "riskLevel":   risk_level,
        "riskColor":   risk_color,
        "riskReason":  risk_reason,
        "overallScore": overall,
        "scores": {
            "marketSize":    market_size_score,
            "infrastructure":infrastructure_score,
            "demandFit":     demand_fit_score,
            "competition":   competition_score,
            "regulatory":    regulatory_score,
            "talentPool":    talent_score,
        },
        "cityStats": {
            "population":   f"{cd['pop']}M",
            "gdpPerCapita": f"${cd['gdp']}k USD",
            "internetPen":  f"{cd['internet']}%",
            "startupIndex": cd["startup"],
        },
        "competitors": [
            {"name": "Established Player A",  "score": min(100, cd["comp"] - 5)},
            {"name": "Growing Challenger B",  "score": min(100, cd["comp"] - 15)},
            {"name": "Your Startup",          "score": min(100, demand_fit_score)},
            {"name": "Niche Operator C",      "score": max(10,  cd["comp"] - 30)},
        ]
    }
    return jsonify({"success": True, "data": data})


# ════════════════════════════════════════════════════════════════════════════
#  ENDPOINT 4 – Success Prediction (ML)
# ════════════════════════════════════════════════════════════════════════════
@app.route("/api/predict", methods=["POST", "OPTIONS"])
def predict_success():
    if request.method == "OPTIONS":
        return jsonify({}), 200

    body = request.get_json(force=True) or {}

    # Extract and clamp features
    def clamp(v, lo=1, hi=10):
        try: return max(lo, min(hi, float(v)))
        except: return 5.0

    features = {
        "problem_clarity":    clamp(body.get("problem_clarity", 5)),
        "product_uniqueness": clamp(body.get("product_uniqueness", 5)),
        "market_size":        clamp(body.get("market_size", 5)),
        "team_experience":    clamp(body.get("team_experience", 5)),
        "funding_access":     clamp(body.get("funding_access", 5)),
        "competition_level":  clamp(body.get("competition_level", 5)),
        "execution_speed":    clamp(body.get("execution_speed", 5)),
        "customer_traction":  clamp(body.get("customer_traction", 5)),
    }
    idea = body.get("idea", "")

    # ── ML prediction ─────────────────────────────────────────────────────────
    if ml_pipeline:
        import pandas as pd
        feature_order = [
            "problem_clarity","product_uniqueness","market_size","team_experience",
            "funding_access","competition_level","execution_speed","customer_traction"
        ]
        # Use DataFrame to preserve feature names and silence sklearn warnings
        X = pd.DataFrame([[features[k] for k in feature_order]], columns=feature_order)
        prob = float(ml_pipeline.predict_proba(X)[0][1])   # P(success)
        success_prob = round(prob * 100, 1)
    else:
        # Weighted formula fallback
        w = dict(problem_clarity=0.18, product_uniqueness=0.15, market_size=0.17,
                 team_experience=0.20, funding_access=0.08, execution_speed=0.07,
                 customer_traction=0.12)
        comp_penalty = (features["competition_level"] - 5.5) * 0.03
        raw = sum(features[k] * v for k, v in w.items()) - comp_penalty
        success_prob = round(min(97, max(5, (raw / (sum(w.values()) * 10)) * 100)), 1)

    # ── Growth projection ──────────────────────────────────────────────────────
    gr = success_prob / 100
    base_proj = [round(10_000 * (1 + gr * 0.7) ** i) for i in range(6)]
    opt_proj  = [round(10_000 * (1 + gr * 1.3) ** i) for i in range(6)]
    cons_proj = [round(10_000 * (1 + gr * 0.35) ** i) for i in range(6)]

    # ── Risk flags ────────────────────────────────────────────────────────────
    risks = []
    if features["team_experience"]    < 5: risks.append("Inexperienced team – consider advisors or co-founders")
    if features["funding_access"]     < 4: risks.append("Limited funding access may throttle growth")
    if features["competition_level"]  > 7: risks.append("Intense competition – sharp differentiation is critical")
    if features["product_uniqueness"] < 5: risks.append("Low uniqueness – risk of commoditisation")
    if features["market_size"]        < 4: risks.append("Small TAM – validate niche viability before scaling")
    if features["customer_traction"]  < 4: risks.append("No traction yet – customer discovery is urgent")
    if not risks:
        risks.append("No major red flags – focus on execution speed")

    verdict = (
        "🚀 Strong foundations – push forward aggressively"   if success_prob >= 75 else
        "⚡ Solid potential – address key gaps before scaling" if success_prob >= 50 else
        "⚠️  Challenging outlook – pivot or de-risk first"
    )

    # ── AI commentary ─────────────────────────────────────────────────────────
    commentary = ""
    if idea:
        raw_text = call_claude(
            "You are a top-tier startup investor. Give sharp, honest 3-sentence commentary.",
            f'Startup: "{idea}". Scores: {json.dumps(features)}. Success probability: {success_prob}%.'
        )
        commentary = raw_text or (
            f"At {success_prob}% probability, the most critical lever is "
            f"{'team quality' if features['team_experience'] < 6 else 'product differentiation'}. "
            "Validate ruthlessly before committing capital."
        )

    data = {
        "successProb":  success_prob,
        "verdict":       verdict,
        "features":      features,
        "risks":         risks,
        "commentary":    commentary,
        "growthProjection": {
            "labels":       ["Now", "Yr 1", "Yr 2", "Yr 3", "Yr 4", "Yr 5"],
            "base":         base_proj,
            "optimistic":   opt_proj,
            "conservative": cons_proj,
        }
    }
    return jsonify({"success": True, "data": data})


# ════════════════════════════════════════════════════════════════════════════
#  ENDPOINT 5 – Chat Assistant
# ════════════════════════════════════════════════════════════════════════════
@app.route("/api/chat", methods=["POST", "OPTIONS"])
def chat():
    if request.method == "OPTIONS":
        return jsonify({}), 200

    body = request.get_json(force=True) or {}
    message = body.get("message", "")

    system = (
        "You are LaunchBot, a concise startup advisor. "
        "Answer in 2-4 sentences. Be direct and actionable. No bullet lists."
    )
    raw = call_claude(system, message)
    reply = raw or random.choice([
        "Great question! Focus on customer validation before writing a single line of code.",
        "The best startups solve a specific problem for a specific person. Who is yours?",
        "MVP = minimum viable product. Ship the smallest thing that proves your hypothesis.",
        "Fundraising follows traction. Build something people want first.",
        "Distribution eats product for breakfast. Who will sell this and how?",
    ])
    return jsonify({"success": True, "reply": reply})


# ════════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "1") == "1"
    print(f"\n🚀  LaunchLab backend running on http://127.0.0.1:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=debug)
