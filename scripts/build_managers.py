import argparse
import os
import time

from backend.efootball_store import (
    DEFAULT_DB_PATH,
    MANAGER_IMG_DIR,
    fetch_manager_from_efhub,
    init_db,
    load_managers_index,
    upsert_manager,
)

os.makedirs(MANAGER_IMG_DIR, exist_ok=True)


def init_manager_table(db_path: str = DEFAULT_DB_PATH):
    return init_db(db_path)


def fetch_manager_data(manager_id: str, headers=None):
    """Fetch one manager's profile and card image from efhub.com."""
    return fetch_manager_from_efhub(str(manager_id), download_image=True)


def main(limit: int | None = 30, delay: float = 0.5, db_path: str = DEFAULT_DB_PATH):
    conn = init_manager_table(db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM managers")
    existing_ids = {row[0] for row in cursor.fetchall()}

    managers_index = load_managers_index()
    print(f"Total managers in index: {len(managers_index)}")
    print(f"Already in database: {len(existing_ids)}")

    count = 0
    for item in managers_index:
        m_id = str(item["i"])
        if m_id in existing_ids:
            continue

        target_label = limit if limit is not None else "ALL"
        print(f"Fetching [{count + 1}/{target_label}] -> {item.get('e', 'Unknown')} (ID: {m_id})...")
        data = fetch_manager_data(m_id)

        if data:
            upsert_manager(conn, data)
            print(
                f"  ✓ Saved: {data['name']} | LBC: {data['long_ball_counter']} | "
                f"QC: {data['quick_counter']} | Poss: {data['possession_game']}"
            )
        else:
            print(f"  ✗ Failed to parse ID: {m_id}")

        count += 1
        if delay > 0:
            time.sleep(delay)

        if limit and count >= limit:
            break

    conn.close()
    print("\nDone! Managers & images saved.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed managers into efootball.db")
    parser.add_argument("--limit", type=int, default=30, help="Max new managers to fetch (0 for all)")
    parser.add_argument("--delay", type=float, default=0.5, help="Delay between requests in seconds")
    parser.add_argument("--db", default=DEFAULT_DB_PATH, help="SQLite DB path")
    args = parser.parse_args()
    main(limit=(None if args.limit == 0 else args.limit), delay=args.delay, db_path=args.db)
