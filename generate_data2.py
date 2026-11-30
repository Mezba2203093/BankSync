import database as db
import random
from datetime import datetime, timedelta

def generate_normal_transactions(n=300):
    conn = db.get_connection()
    c = conn.cursor()
    c.execute('SELECT account_id FROM "Account"')
    accounts = [row[0] for row in c.fetchall()]

    if len(accounts) < 2:
        print("Need at least 2 accounts.")
        conn.close()
        return

    print(f"Adding {n} human-like normal transactions...")
    for _ in range(n):
        sender = random.choice(accounts)
        receiver = random.choice([a for a in accounts if a != sender])

        chance = random.random()
        if chance < 0.50:
            amount = round(random.uniform(5, 100), 2)       # 50% - Daily coffee/snacks
        elif chance < 0.80:
            amount = round(random.uniform(100, 500), 2)     # 30% - Groceries/gas
        elif chance < 0.95:
            amount = round(random.uniform(500, 5000), 2)    # 15% - Shopping/entertainment
        else:
            amount = round(random.uniform(5000, 10000), 2)  # 5% - Rent/electronics

        days_ago = random.randint(0, 30)
        timestamp = (datetime.now() - timedelta(days=days_ago)).strftime('%Y-%m-%d %H:%M:%S')

        c.execute('''INSERT INTO "Transaction" (sender_account, receiver_account, transaction_type, amount, timestamp, status)
                     VALUES (?, ?, ?, ?, ?, ?)''', (sender, receiver, 'Transfer', amount, timestamp, 'Completed'))
    conn.commit()
    conn.close()
    print(f"Added {n} normal transactions.")

def generate_burst_transactions(bursts=3, tx_per_burst=15):
    conn = db.get_connection()
    c = conn.cursor()
    c.execute('SELECT account_id FROM "Account"')
    accounts = [row[0] for row in c.fetchall()]

    print(f"Adding {bursts} burst anomalies ({tx_per_burst} rapid transactions each)...")
    for _ in range(bursts):
        sender = random.choice(accounts)
        receiver = random.choice([a for a in accounts if a != sender])
        
        burst_time = datetime.now() - timedelta(days=random.randint(0, 10))
        
        for i in range(tx_per_burst):
            amount = round(random.uniform(1, 50), 2)
            # 3 seconds apart
            timestamp = (burst_time + timedelta(seconds=i*3)).strftime('%Y-%m-%d %H:%M:%S')
            
            c.execute('''INSERT INTO "Transaction" (sender_account, receiver_account, transaction_type, amount, timestamp, status)
                         VALUES (?, ?, ?, ?, ?, ?)''', (sender, receiver, 'Transfer', amount, timestamp, 'Completed'))
    conn.commit()
    conn.close()

def generate_extreme_anomalies(n=5):
    conn = db.get_connection()
    c = conn.cursor()
    c.execute('SELECT account_id FROM "Account"')
    accounts = [row[0] for row in c.fetchall()]

    print(f"Adding {n} extreme anomalies...")
    for i in range(n):
        sender = random.choice(accounts)
        receiver = random.choice([a for a in accounts if a != sender])
        amount = round(random.uniform(15000, 50000), 2) if i % 2 == 0 else round(random.uniform(0.01, 0.99), 2)
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        c.execute('''INSERT INTO "Transaction" (sender_account, receiver_account, transaction_type, amount, timestamp, status)
                     VALUES (?, ?, ?, ?, ?, ?)''', (sender, receiver, 'Transfer', amount, timestamp, 'Completed'))
    conn.commit()
    conn.close()

if __name__ == '__main__':
    print("Generating additional dataset without wiping old data...")
    generate_normal_transactions(300)
    generate_extreme_anomalies(10)
    generate_burst_transactions(bursts=3, tx_per_burst=15)
    print("\nDone! Next: Run 'python ai_model.py'")