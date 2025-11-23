import os

# --- 1. CLEAN REQUIREMENTS (No Firebase) ---
REQUIREMENTS_TXT = """fastapi
uvicorn
yfinance
pandas
numpy
feedparser
google-generativeai
python-multipart
pydantic
scikit-learn
httpx
beautifulsoup4"""

# --- 2. CLEAN MAIN CODE (No Database Logic + Numpy Fixes) ---
MAIN_PY = """
import os
import uvicorn
import yfinance as yf
import pandas as pd
import numpy as np
import feedparser
import google.generativeai as genai
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List
from concurrent.futures import ThreadPoolExecutor

app = FastAPI(title="JJKAB Corp Momentum Engine (Lite)")

# Enable CORS so Frontend can talk to Backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# AI KEY SETUP
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
if GOOGLE_API_KEY:
    genai.configure(api_key=GOOGLE_API_KEY)

class TickerList(BaseModel):
    tickers: List[str]

def fetch_stock(ticker: str):
    try:
        ticker = ticker.strip().upper()
        if not ticker: return None

        # Auto-append NSE suffix
        full_ticker = ticker if ticker.endswith(".NS") else f"{ticker}.NS"
        stock = yf.Ticker(full_ticker)

        # Get 6 months of data
        hist = stock.history(period="6mo")
        if hist.empty: return None

        # --- CRITICAL FIXES FOR CRASHES ---
        # Convert numpy numbers to standard python numbers
        current = float(hist['Close'].iloc[-1])

        def calc_mom(days):
            if len(hist) > days:
                prev = float(hist['Close'].iloc[-(days+1)])
                return round(((current - prev) / prev) * 100, 2)
            return 0.0

        mom = { "1D": calc_mom(1), "1M": calc_mom(21), "6M": calc_mom(120) }

        # Score Calculation
        score = int(min(max(50 + (mom['1M']*0.5 + mom['6M']*0.5), 0), 100))

        # Volume Spike Check (Converted to standard bool)
        vol_spike = bool(hist['Volume'].iloc[-1] > (hist['Volume'].mean() * 1.5))

        info = stock.info
        return {
            "ticker": ticker.replace(".NS",""),
            "sector": info.get("sector", "Unknown"),
            "price": round(current, 2),
            "momentum": mom,
            "score": score,
            "volume_spike": vol_spike
        }
    except:
        return None

def get_ai_insight(sector, news):
    if not GOOGLE_API_KEY: return "AI Key Missing."
    try:
        titles = [n['title'] for n in news[:3]]
        model = genai.GenerativeModel('gemini-pro')
        p = f"Summarize Indian {sector} sector based on: {titles}. Max 15 words."
        return model.generate_content(p).text
    except:
        return "Insight Unavailable."

@app.get("/")
def home():
    return {"status": "JJKAB Engine Online"}

@app.post("/api/analyze")
def analyze(payload: TickerList):
    # 1. Fetch Stocks in Parallel
    results = []
    with ThreadPoolExecutor(max_workers=10) as exe:
        futures = [exe.submit(fetch_stock, t) for t in payload.tickers]
        for f in futures:
            if f.result(): results.append(f.result())

    if not results: 
        return {"market_sentiment": "Neutral", "sectors": [], "stocks": []}

    # 2. Group Data by Sector
    df = pd.DataFrame(results)
    sectors = []
    for sector, grp in df.groupby("sector"):
        # Convert numpy float to python float
        avg_mom = float(grp['momentum'].apply(lambda x: x['1M']).mean())

        # Fetch News
        news = []
        try:
            feed = feedparser.parse(f"https://news.google.com/rss/search?q={sector}+India+Stocks")
            news = [{"title": e.title, "link": e.link} for e in feed.entries[:2]]
        except: pass

        # Find Top Gainer
        try:
            top = grp.loc[grp['momentum'].apply(lambda x: x['1M']).idxmax()]['ticker']
        except: top = "N/A"

        sectors.append({
            "name": sector,
            "count": int(len(grp)),
            "avg_momentum_1m": round(avg_mom, 2),
            "ai_insight": get_ai_insight(sector, news),
            "news": news,
            "top_gainer": top
        })

    sectors.sort(key=lambda x: x['avg_momentum_1m'], reverse=True)

    return {
        "market_sentiment": "Bullish" if df['score'].mean() > 60 else "Bearish",
        "sectors": sectors,
        "stocks": results
    }

if __name__ == "__main__":
    print("--- JJKAB ENGINE LISTENING ---")
    uvicorn.run(app, host="0.0.0.0", port=8000)
"""


# --- FILE GENERATOR ---
def create_files():
    if not os.path.exists("backend"): os.makedirs("backend")

    with open("backend/requirements.txt", "w") as f:
        f.write(REQUIREMENTS_TXT)

    with open("backend/main.py", "w") as f:
        f.write(MAIN_PY)

    print("✅ FRESH Backend Created (No Database).")


if __name__ == "__main__":
    create_files()