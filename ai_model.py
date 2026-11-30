import pandas as pd
import numpy as np
import pickle
import os
import database as db
from sklearn.ensemble import IsolationForest

MODEL_PATH = 'model.pkl'


def load_transactions():
    conn = db.get_connection()
    df = pd.read_sql_query('SELECT * FROM "Transaction"', conn)
    conn.close()
    return df


def engineer_features(df):
    df = df.copy()
    df['amount'] = df['amount'].astype(float)
    df['log_amount'] = np.log1p(df['amount'])
    df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')
    df['hour'] = df['timestamp'].dt.hour.fillna(12)

    # 1. Velocity (Time since last transaction)
    df = df.sort_values(by=['sender_account', 'timestamp'])
    df['time_diff'] = df.groupby('sender_account')[
        'timestamp'].diff().dt.total_seconds().fillna(999999)
    df['time_diff'] = df['time_diff'].clip(upper=86400)

    # 2. USER-SPECIFIC FEATURES (The magic!)
    # Calculate the average amount this specific user usually sends
    user_avg = df.groupby('sender_account')['amount'].transform('mean')
    # Calculate how much this transaction deviates from the USER'S average (not the global average)
    df['user_amount_deviation'] = (df['amount'] - user_avg).abs()

    # 3. Frequency
    freq = df.groupby('sender_account').size()
    df['sender_freq'] = df['sender_account'].map(freq).fillna(0)

    return df


def train_model():
    print("Loading transactions...")
    df = load_transactions()
    if len(df) < 20:
        print("Need at least 20 transactions.")
        return False

    print(f"Training on {len(df)} transactions...")
    df = engineer_features(df)

    # Notice we replaced 'amount_deviation' with 'user_amount_deviation'
    features = ['log_amount', 'hour', 'sender_freq',
                'user_amount_deviation', 'time_diff']
    X = df[features].values

    # We lower contamination slightly so it only catches the top ~2% of weirdness
    model = IsolationForest(
        n_estimators=100, contamination=0.02, random_state=42)
    model.fit(X)

    with open(MODEL_PATH, 'wb') as f:
        pickle.dump((model, features), f)

    print(f"OK: Model trained and saved!")
    return True


def score_transaction(amount, sender_account, timestamp=None):
    if not os.path.exists(MODEL_PATH):
        return 0.0, 'Normal', 'Model not trained'

    with open(MODEL_PATH, 'rb') as f:
        model, features = pickle.load(f)

    # 1. Standardize timestamp safely
    if timestamp is None:
        timestamp = pd.Timestamp.now()
    else:
        timestamp = pd.to_datetime(timestamp, errors='coerce')
        if pd.isna(timestamp):
            timestamp = pd.Timestamp.now()

    hour = timestamp.hour

    df = load_transactions()
    df = engineer_features(df)

    freq = df.groupby('sender_account').size().get(sender_account, 1)

    # 2. User-Specific Average
    user_txs = df[df['sender_account'] == sender_account]
    if len(user_txs) > 0:
        user_avg = user_txs['amount'].mean()
    else:
        user_avg = df['amount'].median()
    user_deviation = abs(amount - user_avg)

    # 3. Time Diff (ONLY look at transactions BEFORE this one)
    previous_txs = user_txs[user_txs['timestamp'] < timestamp]
    if len(previous_txs) > 0:
        last_tx_time = previous_txs['timestamp'].max()
        time_diff = (timestamp - last_tx_time).total_seconds()
        time_diff = max(0, min(time_diff, 86400))
    else:
        time_diff = 999999

    row = pd.DataFrame([{
        'log_amount': np.log1p(amount), 'hour': hour, 'sender_freq': freq,
        'user_amount_deviation': user_deviation, 'time_diff': time_diff
    }])[features]

    pred = model.predict(row.values)[0]
    raw = model.decision_function(row.values)[0]

    # --- 1. DAILY STRUCTURING CHECK ---
    tx_date = timestamp.date()
    user_txs_today = df[(df['sender_account'] == sender_account) &
                        (df['timestamp'].dt.date == tx_date) &
                        (df['amount'] >= 5000)]
    previous_large_txs_today = user_txs_today[user_txs_today['timestamp'] < timestamp]

    if amount >= 5000:
        if len(previous_large_txs_today) >= 2:
            return 0.99, 'High', f"Daily Structuring Alert: {len(previous_large_txs_today)} prior large transfers today."
        elif len(previous_large_txs_today) == 1:
            return 0.80, 'High', f"Second large transfer today. Daily limit approaching."

    # --- 2. STRICT RULES ---
    if amount < 1.00:
        return 0.75, 'Medium', f"Micro-transaction detected (${amount:,.2f})"
    elif time_diff < 60:
        return 0.90, 'High', f"Burst velocity detected! Only {int(time_diff)}s since last transaction."

    # --- 3. AI MODEL PREDICTION ---
    if pred == -1:
        score = float(np.clip(0.5 - raw, 0.5, 1.0))
        if score >= 0.6:
            return score, 'High', f"Abnormal behavior for this user (score={score:.2f})"

    return 0.0, 'Normal', 'Within normal behavior'


if __name__ == '__main__':
    train_model()
