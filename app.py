import streamlit as st
import pandas as pd
import numpy as np
from databento import Live, Dataset
from threading import Thread
import time

API_KEY = st.secrets["DATABENTO_API_KEY"]
SYMBOL = "MNQZ5"  # Replace with current contract

VOLUME_BUCKET = 10000
ROLLING_BUCKETS = 50
vpins = []
bucket_imbalances = []
current_bucket = {"volume": 0, "buy": 0, "sell": 0}
last_price = None

def classify_trade(price, last_price):
    if last_price is None:
        return 0
    return 1 if price > last_price else -1 if price < last_price else 0

def start_stream():
    global last_price
    client = Live(key=API_KEY)
    client.subscribe(
        dataset=Dataset.GLBX_MDP3,
        symbols=[SYMBOL],
        schema="trades",
        stype_in="instrument_id",
        stype_out="product_id"
    )
    for msg in client:
        price = msg["price"] / 1e2
        size = msg["size"]
        direction = classify_trade(price, last_price)
        last_price = price
        if direction == 1:
            current_bucket["buy"] += size
        elif direction == -1:
            current_bucket["sell"] += size
        current_bucket["volume"] += size
        if current_bucket["volume"] >= VOLUME_BUCKET:
            imbalance = abs(current_bucket["buy"] - current_bucket["sell"])
            bucket_imbalances.append(imbalance)
            if len(bucket_imbalances) > ROLLING_BUCKETS:
                bucket_imbalances.pop(0)
            if len(bucket_imbalances) == ROLLING_BUCKETS:
                vpin = sum(bucket_imbalances) / (ROLLING_BUCKETS * VOLUME_BUCKET)
                vpins.append(vpin)
            current_bucket["volume"] = 0
            current_bucket["buy"] = 0
            current_bucket["sell"] = 0

st.title("📉 Real-Time VPIN (Toxicity) Monitor")
st.subheader(f"Symbol: {SYMBOL}")
st.caption("Live chart updates every 5 seconds")

if 'thread_started' not in st.session_state:
    thread = Thread(target=start_stream, daemon=True)
    thread.start()
    st.session_state.thread_started = True

chart = st.line_chart()

while True:
    if len(vpins) >= 2:
        chart_data = pd.DataFrame(vpins[-100:], columns=["VPIN"])
        chart.line_chart(chart_data)
    time.sleep(5)