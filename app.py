import os
import sqlite3
import streamlit as st
from squad_ai import EFootballSquadAI

DB_PATH = "efootball.db"

st.set_page_config(
    page_title="eFootball AI Squad Builder & Analyst",
    page_icon="⚽",
    layout="wide"
)


@st.cache_data
def load_all_managers():
    if not os.path.exists(DB_PATH):
        return []
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM managers ORDER BY name ASC")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


@st.cache_data
def load_all_players():
    if not os.path.exists(DB_PATH):
        return []
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT id, name, position, ovr, playing_style, team, image_url FROM players ORDER BY ovr DESC, name ASC")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


@st.cache_resource(show_spinner="AI Tactical Engine লোড হচ্ছে...")
def get_ai_engine(api_key: str) -> EFootballSquadAI:
    return EFootballSquadAI(api_key=api_key)


def init_session_state():
    if "selected_player_ids" not in st.session_state:
        st.session_state.selected_player_ids = []
    if "selected_manager_id" not in st.session_state:
        st.session_state.selected_manager_id = None
    if "messages" not in st.session_state:
        st.session_state.messages = []


def add_player_to_squad(pid: str):
    pid = str(pid)
    if pid not in st.session_state.selected_player_ids:
        st.session_state.selected_player_ids.append(pid)


def remove_player_from_squad(pid: str):
    pid = str(pid)
    if pid in st.session_state.selected_player_ids:
        st.session_state.selected_player_ids.remove(pid)


def render_player_image(pid: str, fallback_url: str = ""):
    local_path = f"card_images/players/{pid}.png"
    if os.path.exists(local_path):
        st.image(local_path, width="stretch")
    elif fallback_url:
        st.image(fallback_url, width="stretch")
    else:
        st.caption("No Card Image")


def main():
    init_session_state()

    st.title("⚽ eFootball AI Squad Builder & Tactical Analyst")
    st.caption("বাম পাশে প্লেয়ার সার্চ ও কার্ড দেখুন — ডান পাশের Squad Form-এ প্লেয়ার জমিয়ে AI আউটপুট জেনারেট করুন")

    if not os.path.exists(DB_PATH):
        st.error("`efootball.db` পাওয়া যায়নি! আগে `build_db.py` ও `build_managers.py` রান করে ডেটাবেস তৈরি করো।")
        return

    managers = load_all_managers()
    players = load_all_players()
    player_map = {str(p["id"]): p for p in players}
    manager_map = {str(m["id"]): m for m in managers}

    # --- TOP BAR: API Key & Manager Selector ---
    top_c1, top_c2, top_c3 = st.columns([1.3, 1.5, 1.2])
    with top_c1:
        env_key = os.getenv("GEMINI_API_KEY", "")
        api_key = st.text_input(
            "🔑 Gemini API Key",
            value=env_key,
            type="password",
            help="Google AI Studio থেকে নেওয়া API Key"
        )

    with top_c2:
        if managers:
            mgr_options = {
                f"{m['name']} (LBC:{m['long_ball_counter']} | QC:{m['quick_counter']} | Poss:{m['possession_game']})": str(m["id"])
                for m in managers
            }
            mgr_labels = list(mgr_options.keys())
            default_idx = 0
            if st.session_state.selected_manager_id:
                for idx, lbl in enumerate(mgr_labels):
                    if mgr_options[lbl] == st.session_state.selected_manager_id:
                        default_idx = idx
                        break
            selected_mgr_label = st.selectbox("👔 Select Manager", options=mgr_labels, index=default_idx)
            st.session_state.selected_manager_id = mgr_options[selected_mgr_label]
        else:
            st.warning("Managers টেবিল খালি আছে।")

    with top_c3:
        selected_mgr = manager_map.get(st.session_state.selected_manager_id)
        if selected_mgr:
            mgr_img = f"card_images/managers/{selected_mgr['id']}.png"
            m_col1, m_col2 = st.columns([1, 2.5])
            with m_col1:
                if os.path.exists(mgr_img):
                    st.image(mgr_img, width="stretch")
            with m_col2:
                st.markdown(f"**{selected_mgr['name']}**")
                st.caption(
                    f"LBC: `{selected_mgr['long_ball_counter']}` • "
                    f"QC: `{selected_mgr['quick_counter']}` • "
                    f"Poss: `{selected_mgr['possession_game']}`"
                )

    st.divider()

    # --- SPLIT SCREEN: LEFT (Search & Player Cards) | RIGHT (Squad Form) ---
    left_col, right_col = st.columns([1.1, 1.0], gap="large")

    selected_ids = st.session_state.selected_player_ids
    selected_players_objs = [player_map[pid] for pid in selected_ids if pid in player_map]

    with left_col:
        st.subheader("🔍 Player Search & Cards")
        s_c1, s_c2 = st.columns([2.2, 1])
        with s_c1:
            search_query = st.text_input(
                "Search Player",
                placeholder="নাম, পজিশন বা Playing Style লিখে সার্চ করো (যেমন: Messi, Gullit, CF)..."
            )
        with s_c2:
            pos_filter = st.selectbox(
                "Position",
                ["ALL", "CF", "SS", "LWF", "RWF", "AMF", "CMF", "DMF", "LMF", "RMF", "CB", "LB", "RB", "GK"]
            )

        q = search_query.strip().lower()
        filtered_players = [
            p for p in players
            if ((pos_filter == "ALL") or (p["position"] == pos_filter))
            and (
                (not q)
                or (q in (p["name"] or "").lower())
                or (q in (p["position"] or "").lower())
                or (q in (p["playing_style"] or "").lower())
            )
        ]

        # Search Suggestions
        if q and filtered_players:
            sugg_labels = [f"{p['name']} ({p['position']} • OVR {p['ovr']})" for p in filtered_players[:8]]
            sugg_ids = [str(p["id"]) for p in filtered_players[:8]]
            sugg_map = dict(zip(sugg_labels, sugg_ids))

            sg_col1, sg_col2 = st.columns([3, 1])
            with sg_col1:
                picked_sugg = st.selectbox("💡 Search Suggestions", options=sugg_labels, label_visibility="collapsed")
            with sg_col2:
                picked_pid = sugg_map[picked_sugg]
                already_picked = picked_pid in selected_ids
                if st.button("Add Match" if not already_picked else "In Squad", key="sugg_add_btn", disabled=already_picked, width="stretch"):
                    add_player_to_squad(picked_pid)
                    st.rerun()

        st.caption(f"Showing {min(len(filtered_players), 18)} of {len(filtered_players)} players — কার্ডের নিচে Add চাপলেই ডান পাশের Squad Form-এ যুক্ত হবে")

        # Player Card Grid (ছবি লোড হতে থাকবে)
        if filtered_players:
            grid_items = filtered_players[:18]
            for row_start in range(0, len(grid_items), 3):
                row_cols = st.columns(3)
                for c_idx, p in enumerate(grid_items[row_start:row_start + 3]):
                    pid = str(p["id"])
                    in_squad = pid in selected_ids
                    with row_cols[c_idx]:
                        with st.container(border=True):
                            render_player_image(pid, p.get("image_url") or "")
                            st.markdown(f"**{p['name']}**")
                            st.caption(f"`{p['position']}` • OVR `{p['ovr']}`")
                            st.caption(f"{p['playing_style'] or 'No Style'}")
                            if st.button(
                                "➕ Add to Squad" if not in_squad else "✅ Added",
                                key=f"card_add_{pid}",
                                disabled=in_squad,
                                width="stretch"
                            ):
                                add_player_to_squad(pid)
                                st.rerun()
        else:
            st.info("এই সার্চ বা ফিল্টারে কোনো প্লেয়ার পাওয়া যায়নি।")

    with right_col:
        st.subheader("📋 Squad Builder Form")

        if selected_players_objs:
            avg_ovr = sum((p.get("ovr") or 0) for p in selected_players_objs) / len(selected_players_objs)
            m1, m2, m3 = st.columns(3)
            m1.metric("Total Players", len(selected_players_objs))
            m2.metric("Starting XI", f"{min(11, len(selected_players_objs))}/11")
            m3.metric("Avg OVR", f"{avg_ovr:.1f}")
        else:
            st.info("বাম পাশ থেকে সার্চ করে বা কার্ডের **Add to Squad** চেপে এই Form-এ প্লেয়ার যুক্ত করো।")

        # Squad Form Box
        with st.container(border=True):
            mgr_title = selected_mgr["name"] if selected_mgr else "No Manager Selected"
            st.markdown(f"**👔 Manager:** `{mgr_title}`")
            st.divider()

            # Starting XI Form Slots (1 to 11)
            st.markdown("**🟢 Starting XI Form (1–11)**")
            for slot_idx in range(11):
                if slot_idx < len(selected_players_objs):
                    p = selected_players_objs[slot_idx]
                    pid = str(p["id"])
                    f1, f2, f3 = st.columns([1.2, 4.3, 1.5])
                    with f1:
                        st.markdown(f"**XI #{slot_idx + 1}**")
                    with f2:
                        st.markdown(f"**{p['name']}** — `{p['position']}` • OVR `{p['ovr']}` ({p['playing_style'] or 'No Style'})")
                    with f3:
                        if st.button("Remove", key=f"rm_xi_{pid}", width="stretch"):
                            remove_player_from_squad(pid)
                            st.rerun()
                else:
                    e1, e2 = st.columns([1.2, 5.8])
                    with e1:
                        st.caption(f"**XI #{slot_idx + 1}**")
                    with e2:
                        st.caption("— Empty Slot —")

            # Substitutes / Bench Slots (12+)
            bench_players = selected_players_objs[11:]
            if bench_players:
                st.divider()
                st.markdown("**🟡 Substitutes / Bench Form**")
                for b_idx, p in enumerate(bench_players, 1):
                    pid = str(p["id"])
                    s1, s2, s3 = st.columns([1.2, 4.3, 1.5])
                    with s1:
                        st.markdown(f"**SUB #{b_idx}**")
                    with s2:
                        st.markdown(f"**{p['name']}** — `{p['position']}` • OVR `{p['ovr']}` ({p['playing_style'] or 'No Style'})")
                    with s3:
                        if st.button("Remove", key=f"rm_sub_{pid}", width="stretch"):
                            remove_player_from_squad(pid)
                            st.rerun()

        st.write("")
        act1, act2 = st.columns([2.2, 1])
        with act1:
            generate_btn = st.button(
                "🚀 Generate Best Formation & Training Plan",
                type="primary",
                width="stretch",
                disabled=(len(selected_players_objs) == 0)
            )
        with act2:
            if st.button("🗑️ Clear Squad", width="stretch", disabled=(len(selected_players_objs) == 0)):
                st.session_state.selected_player_ids = []
                st.session_state.messages = []
                st.rerun()

    # --- AI ENGINE INITIALIZATION (CACHED) ---
    ai_engine = None
    if api_key:
        try:
            ai_engine = get_ai_engine(api_key.strip())
        except Exception as e:
            st.error(f"AI Engine Error: {e}")

    # প্রাথমিক Full Squad Analysis জেনারেট করা
    if generate_btn:
        if not ai_engine:
            st.warning("আগে ওপরে **Gemini API Key** দাও।")
        else:
            default_prompt = (
                "আমার সিলেক্ট করা প্লেয়ার ও ম্যানেজারের ভিত্তিতে: "
                "১) সেরা Formation ও Playing Style ঠিক করে দাও, "
                "২) Starting XI এবং Bench/Substitutes সাজিয়ে দাও, "
                "৩) প্লেয়ারদের Player Progression / Training Allocation (যেমন: Shooting, Passing, Dexterity, Lower Body Strength ইত্যাদি) এবং Recommended Additional Skills-এর গাইড দাও, "
                "৪) YouTube ভিডিওর রেফারেন্স ও স্কোয়াড অনুযায়ী প্লেয়ারদের playstyle আরও কার্যকর করার উপায়, Individual Instructions এবং কীভাবে ম্যাচের Attack শুরু (build-up ও attack initiation) করা উচিত তা বিস্তারিত জানাও।"
            )
            st.session_state.messages.append({"role": "user", "content": "Best Formation, Starting XI, Training Plan & Attacking Strategy তৈরি করে দাও।"})
            with st.spinner("AI স্কোয়াড বিশ্লেষণ করছে..."):
                reply = ai_engine.analyze_squad_and_chat(
                    manager_id=st.session_state.selected_manager_id,
                    player_ids=st.session_state.selected_player_ids,
                    user_query=default_prompt,
                    chat_history=st.session_state.messages
                )
            st.session_state.messages.append({"role": "assistant", "content": reply})

    st.divider()
    st.subheader("💬 AI Tactical Output & Squad Chat")

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_input = st.chat_input("স্কোয়াড, ফরমেশন, প্লেয়ার রিভিউ বা ট্যাকটিক্স নিয়ে যেকোনো প্রশ্ন করো...")
    if user_input:
        if not ai_engine:
            st.warning("আগে ওপরে **Gemini API Key** দাও।")
        else:
            st.session_state.messages.append({"role": "user", "content": user_input})
            with st.chat_message("user"):
                st.markdown(user_input)

            with st.chat_message("assistant"):
                with st.spinner("উত্তর তৈরি হচ্ছে..."):
                    reply = ai_engine.analyze_squad_and_chat(
                        manager_id=st.session_state.selected_manager_id,
                        player_ids=st.session_state.selected_player_ids,
                        user_query=user_input,
                        chat_history=st.session_state.messages
                    )
                    st.markdown(reply)
            st.session_state.messages.append({"role": "assistant", "content": reply})


if __name__ == "__main__":
    main()