import streamlit as st
import time
import math
from datetime import datetime

# --- 1. ASETUKSET JA VAKIOT ---
st.set_page_config(page_title="Helsinki Taxi AI v1.0", layout="wide")

AREAS = [
    "Rautatieasema", "Kamppi", "Pasila", "Lentokenttä", "Eteläsatama", 
    "Kallio", "Olympiastadion", "Tikkurila", "Vuosaari", "Katajanokka", 
    "Messukeskus", "Hakaniemi", "Kauppatori", "Erottaja", "Länsisatama"
]

AGENT_DEFS = [
    {"name": "DisruptionAgent", "ttl": 120,  "emoji": "⚠️", "label": "Häiriöt"},
    {"name": "TrainAgent",      "ttl": 120,  "emoji": "🚆", "label": "Junat"},
    {"name": "FlightAgent",     "ttl": 300,  "emoji": "✈️", "label": "Lennot"},
    {"name": "FerryAgent",      "ttl": 480,  "emoji": "⛴️", "label": "Lautat"},
    {"name": "WeatherAgent",    "ttl": 600,  "emoji": "🌤️", "label": "Sää"},
    {"name": "EventsAgent",     "ttl": 1800, "emoji": "📅", "label": "Tapahtumat"},
    {"name": "SocialMediaAgent","ttl": 300,  "emoji": "📰", "label": "Uutiset"},
    {"name": "OCRDispatchAgent","ttl": 1800, "emoji": "📸", "label": "Välitys"},
    {"name": "PreorderTracker", "ttl": 300,  "emoji": "📊", "label": "Ennakot"},
]

SCENARIOS = [
    {"id": 0, "label": "🚇 Metro-lakko",      "desc": "Lakko pysäyttää metron — ruuhka siirtyy takseille"},
    {"id": 1, "label": "✈️  Lentokenttäruuhka", "desc": "Myöhästynyt lento + laiva + juna samaan aikaan"},
    {"id": 2, "label": "🧊 Pääkallokeli",      "desc": "Tihkusade jäällä — sairaalapäivystykset täyttyvät"},
    {"id": 3, "label": "🎵 Festivaali loppuu", "desc": "40 000 ihmistä poistuu Olympiastadionilta"},
]

COLORS = {"red": "#FF4B4B", "gold": "#FFD700", "blue": "#00B4D8"}

# --- 2. TILA JA MUISTI ---
if "scenario" not in st.session_state:
    st.session_state.scenario = 0
if "cards" not in st.session_state:
    st.session_state.cards = []
if "signals" not in st.session_state:
    st.session_state.signals = []
if "slippery" not in st.session_state:
    st.session_state.slippery = 0

# --- 3. LIIKETOIMINTALOGIIKKA ---
def build_signals(scenario_id, sloc=None):
    """Generoi agenttien havaitsemat signaalit valitun skenaarion perusteella."""
    signals = []
    now = int(time.time() * 1000)

    templates = {
        0: [{"area": "Rautatieasema", "score": 35, "urgency": 9, "reason": "🚨 LAKKO: metro seisoo — kaikki vaihtavat taksihin!", "agent": "DisruptionAgent"},
            {"area": "Pasila", "score": 20, "urgency": 7, "reason": "🚆 IC123 myöhässä 28min, 340 matkustajaa saapuu", "agent": "TrainAgent"},
            {"area": "Kamppi", "score": 12, "urgency": 5, "reason": "📊 Historia: LASIPALATSI — 2.8 ennakkoa klo 19:00", "agent": "PreorderTracker"}],
        1: [{"area": "Lentokenttä", "score": 28, "urgency": 8, "reason": "✈️ AY001 Lontoo +65min, 389 matkustajaa saapuu T2", "agent": "FlightAgent"},
            {"area": "Eteläsatama", "score": 18, "urgency": 6, "reason": "⛴️ Viking Grace saapuu 15min, ~1800 matkustajaa", "agent": "FerryAgent"},
            {"area": "Tikkurila", "score": 14, "urgency": 5, "reason": "🚆 S54 saapuu 8min, 210 matkustajaa", "agent": "TrainAgent"}],
        2: [{"area": "Olympiastadion", "score": 32, "urgency": 8, "reason": "🏥 Meilahti: pääkallokeli +1°C, liukkaus 90%, kaatumisia!", "agent": "WeatherAgent"},
            {"area": "Kallio", "score": 22, "urgency": 7, "reason": "🏥 Kalasatama päivystys: tihkusade jäällä, ruuhkautuu", "agent": "WeatherAgent"},
            {"area": "Rautatieasema", "score": 15, "urgency": 6, "reason": "🆘 PÄIVYSTYS RUUHKASSA — 8 osumaa liukkaudesta uutisissa", "agent": "SocialMediaAgent"}],
        3: [{"area": "Olympiastadion", "score": 30, "urgency": 8, "reason": "🎵 Flow Festival loppuu 15min — 40 000 ihmistä poistuu!", "agent": "EventsAgent"},
            {"area": "Pasila", "score": 20, "urgency": 6, "reason": "🕐 +1h ALUE AKTIVOITUU: Ydinkeskusta — 3 tolppaa aktiivisena", "agent": "PreorderTracker"},
            {"area": "Messukeskus", "score": 16, "urgency": 5, "reason": "📊 Historia: MESSUKESKUS — tyypillisesti 3.1 tilausta nyt", "agent": "PreorderTracker"}],
    }

    tmpl = templates.get(scenario_id, templates[0])
    for t in tmpl:
        dist_km = 5
        if sloc:
            dist_km = math.sqrt(((sloc[0]-60.17)*111)**2 + ((sloc[1]-24.94)*65)**2)
        loc_bonus = 15 if dist_km < 1 else (8 if dist_km < 3 else (3 if dist_km < 7 else 0))
        
        new_signal = t.copy()
        new_signal["score"] += loc_bonus
        new_signal["expires"] = now + 30 * 60 * 1000
        signals.append(new_signal)
        
    return signals

def build_cards(signals):
    """Kokoaa signaalit ja priorisoi alueet kojelautaa varten."""
    by_area = {}
    for s in signals:
        area = s["area"]
        if area not in by_area:
            by_area[area] = {"area": area, "score": 0, "urgency": 0, "reasons": [], "signals": []}
        by_area[area]["score"] += s["score"]
        by_area[area]["urgency"] = max(by_area[area]["urgency"], s["urgency"])
        by_area[area]["reasons"].append(s["reason"])
        by_area[area]["signals"].append(s)

    # Lajittelu korkeimpien pisteiden mukaan
    sorted_areas = sorted(by_area.values(), key=lambda x: x["score"], reverse=True)
    override = next((x for x in sorted_areas if x["urgency"] >= 9), None)

    card1 = override if override else (sorted_areas[0] if len(sorted_areas) > 0 else None)
    
    # Etsitään uniikit alueet seuraaviin kortteihin
    card2 = next((x for x in sorted_areas if card1 and x["area"] != card1["area"]), None)
    if not card2 and len(sorted_areas) > 1: 
        card2 = sorted_areas[1]

    card3 = next((x for x in sorted_areas if card1 and card2 and x["area"] != card1["area"] and x["area"] != card2["area"]), None)
    if not card3 and len(sorted_areas) > 2: 
        card3 = sorted_areas[2]

    cards = []
    if card1:
        cards.append({**card1, "rank": 1, "color": "red", "label": "KRIITTISIN", "pred": False})
    if card2:
        cards.append({**card2, "rank": 2, "color": "gold", "label": "KORKEA", "pred": False})
    if card3:
        cards.append({**card3, "rank": 3, "color": "blue", "label": "ENNAKOIVA", "pred": True})

    return cards

def run_simulation(scenario_id):
    """Simuloi agenttien asynkronista ajoa ja kokoaa tulokset."""
    st.session_state.signals = build_signals(scenario_id)
    st.session_state.cards = build_cards(st.session_state.signals)
    st.session_state.slippery = 0.9 if scenario_id == 2 else 0

# --- 4. KÄYTTÖLIITTYMÄ (UI) ---
header_col1, header_col2 = st.columns([1, 1])
with header_col1:
    st.title("Helsinki Taxi AI v1.0")
    st.caption(f"{datetime.now().strftime('%d.%m.%Y %H:%M:%S')} · Helsinki 🇫🇮")

with header_col2:
    if st.session_state.slippery >= 0.6:
        st.error(f"🧊 PÄÄKALLOKELI {int(st.session_state.slippery * 100)}%")

tab1, tab2, tab3 = st.tabs(["🏠 Kojelauta", "📡 Agentit", "🎮 Simulaatio"])

with tab1:
    st.subheader("CEO Kojelauta")
    if not st.session_state.cards:
        st.info("Aja simulaatio nähdäksesi tulokset kojelaudalla.")
    else:
        cols = st.columns(len(st.session_state.cards))
        for idx, card in enumerate(st.session_state.cards):
            with cols[idx]:
                st.markdown(f"**{card['label']}**")
                if card.get('pred'):
                    st.caption("∿ ENNUSTE")
                st.metric(label=card["area"], value=f"{int(card['score'])} p")
                st.write(card["reasons"][0][:90])

with tab2:
    st.markdown("### Agenttien tila")
    st.caption("9 agenttia ajetaan asyncio.gather():lla rinnakkain. Yksi kaatunut ei kaada muita.")
    for agent in AGENT_DEFS:
        agent_signals = [s for s in st.session_state.signals if s["agent"] == agent["name"]]
        st.markdown(f"**{agent['emoji']} {agent['label']}** ({agent['name']}) - TTL: {agent['ttl']}s")
        if len(agent_signals) > 0:
            st.success(f"{len(agent_signals)} signaalia löydetty")
            for sig in agent_signals:
                 st.write(f"- {sig['area']}: {sig['reason'][:80]}")
        st.divider()

with tab3:
    st.markdown("### Valitse Skenaario")
    st.caption("Valitse skenaario ja aja simulaatio — näet kuinka agentit reagoivat eri tilanteisiin.")
    
    selected_scenario = st.selectbox(
        "Skenaariot", 
        options=[s["id"] for s in SCENARIOS], 
        format_func=lambda x: next(s["label"] for s in SCENARIOS if s["id"] == x)
    )
    
    st.write(next(s["desc"] for s in SCENARIOS if s["id"] == selected_scenario))
    
    if st.button("▶ Aja CEO (Simuloi)"):
        with st.spinner("⚙️ Agentit laskevat..."):
            time.sleep(1)
            st.session_state.scenario = selected_scenario
            run_simulation(selected_scenario)
        st.success("Laskenta valmis! Katso tulokset Kojelauta-välilehdeltä.")
