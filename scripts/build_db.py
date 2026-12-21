import argparse
import time

from backend.efootball_store import (
    DEFAULT_DB_PATH,
    fetch_player_from_efhub,
    init_db,
    load_players_index,
    upsert_player,
)


def fetch_player_data(player_id: str):
    """Fetch one player's profile from efhub.com."""
    return fetch_player_from_efhub(str(player_id))


def main(limit: int | None = 50, delay: float = 0.5, db_path: str = DEFAULT_DB_PATH):
    conn = init_db(db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM players")
    existing_ids = {row[0] for row in cursor.fetchall()}

    players_index = load_players_index()
    print(f"Total players in index: {len(players_index)}")
    print(f"Already in database: {len(existing_ids)}")

    count = 0
    for item in players_index:
        p_id = str(item["i"])
        if p_id in existing_ids:
            continue

        target_label = limit if limit is not None else "ALL"
        print(f"Fetching [{count + 1}/{target_label}] -> {item.get('e', 'Unknown')} (ID: {p_id})...")
        data = fetch_player_data(p_id)

        if data:
            upsert_player(conn, data)
            print(f"  ✓ Saved: {data['name']} | Pos: {data['position']} | OVR: {data['ovr']} | Style: {data['playing_style']}")
        else:
            print(f"  ✗ Failed to parse ID: {p_id}")

        count += 1
        if delay > 0:
            time.sleep(delay)

        if limit and count >= limit:
            break

    conn.close()
    print(f"\nDone! Check '{db_path}'.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed players into efootball.db")
    parser.add_argument("--limit", type=int, default=50, help="Max new players to fetch (0 for all)")
    parser.add_argument("--delay", type=float, default=0.5, help="Delay between requests in seconds")
    parser.add_argument("--db", default=DEFAULT_DB_PATH, help="SQLite DB path")
    args = parser.parse_args()
    main(limit=(None if args.limit == 0 else args.limit), delay=args.delay, db_path=args.db)
