"""
Restaurant Reservation Agent — Mock Mode
=========================================
No API keys needed. Everything is simulated with realistic mock data.
Just install the dependencies and run.

Setup:
    pip install anthropic
    set ANTHROPIC_API_KEY=your_key   (Windows)
    export ANTHROPIC_API_KEY=your_key  (Mac/Linux)

Run:
    python restaurant_agent.py
"""

import json
import random
import time
from datetime import datetime
from anthropic import Anthropic
import os

client = Anthropic()
MAX_ITERATIONS = 10

os.environ["ANTHROPIC_API_KEY"] = "sk-ant-api03-YOUR-ACTUAL-KEY-HERE"

#THIS IS ALL MOCK

# Realistic restaurant database keyed by cuisine
MOCK_RESTAURANTS = {
    "italian": [
        {"id": "r001", "name": "Osteria Francescana",  "rating": 4.9, "review_count": 2341, "price_level": 4, "address": "123 Via Roma, New York, NY", "open_now": True},
        {"id": "r002", "name": "Carbone",               "rating": 4.7, "review_count": 5820, "price_level": 4, "address": "181 Thompson St, New York, NY", "open_now": True},
        {"id": "r003", "name": "Lilia",                  "rating": 4.6, "review_count": 3102, "price_level": 3, "address": "567 Union Ave, Brooklyn, NY", "open_now": True},
        {"id": "r004", "name": "Don Angie",              "rating": 4.5, "review_count": 1897, "price_level": 3, "address": "103 Greenwich Ave, New York, NY", "open_now": False},
        {"id": "r005", "name": "Via Carota",             "rating": 4.4, "review_count": 4210, "price_level": 2, "address": "51 Grove St, New York, NY", "open_now": True},
    ],
    "japanese": [
        {"id": "r010", "name": "Masa",                  "rating": 4.9, "review_count": 1203, "price_level": 4, "address": "10 Columbus Cir, New York, NY", "open_now": True},
        {"id": "r011", "name": "Nobu",                  "rating": 4.7, "review_count": 6741, "price_level": 4, "address": "105 Hudson St, New York, NY", "open_now": True},
        {"id": "r012", "name": "Sushi Nakazawa",        "rating": 4.8, "review_count": 2089, "price_level": 4, "address": "23 Commerce St, New York, NY", "open_now": True},
        {"id": "r013", "name": "Momofuku Noodle Bar",   "rating": 4.5, "review_count": 8920, "price_level": 2, "address": "171 1st Ave, New York, NY", "open_now": True},
        {"id": "r014", "name": "Izakaya Tanuki",        "rating": 4.3, "review_count": 1540, "price_level": 2, "address": "88 7th Ave S, New York, NY", "open_now": False},
    ],
    "mexican": [
        {"id": "r020", "name": "Cosme",                 "rating": 4.7, "review_count": 3450, "price_level": 4, "address": "35 E 21st St, New York, NY", "open_now": True},
        {"id": "r021", "name": "Empellón",               "rating": 4.5, "review_count": 2100, "price_level": 3, "address": "230 W 4th St, New York, NY", "open_now": True},
        {"id": "r022", "name": "Los Tacos No. 1",        "rating": 4.6, "review_count": 9870, "price_level": 1, "address": "75 9th Ave, New York, NY", "open_now": True},
        {"id": "r023", "name": "Oxomoco",               "rating": 4.4, "review_count": 1230, "price_level": 3, "address": "128 Greenpoint Ave, Brooklyn, NY", "open_now": True},
        {"id": "r024", "name": "Claro",                 "rating": 4.3, "review_count": 980,  "price_level": 3, "address": "284 3rd Ave, Brooklyn, NY", "open_now": False},
    ],
    "french": [
        {"id": "r030", "name": "Le Bernardin",          "rating": 4.9, "review_count": 4201, "price_level": 4, "address": "155 W 51st St, New York, NY", "open_now": True},
        {"id": "r031", "name": "Balthazar",             "rating": 4.6, "review_count": 7820, "price_level": 3, "address": "80 Spring St, New York, NY", "open_now": True},
        {"id": "r032", "name": "Buvette",               "rating": 4.5, "review_count": 3410, "price_level": 2, "address": "42 Grove St, New York, NY", "open_now": True},
        {"id": "r033", "name": "Claudette",             "rating": 4.3, "review_count": 1750, "price_level": 2, "address": "24 5th Ave, New York, NY", "open_now": True},
        {"id": "r034", "name": "Daniel",                "rating": 4.8, "review_count": 2930, "price_level": 4, "address": "60 E 65th St, New York, NY", "open_now": False},
    ],
    "american": [
        {"id": "r040", "name": "Gramercy Tavern",       "rating": 4.7, "review_count": 5670, "price_level": 4, "address": "42 E 20th St, New York, NY", "open_now": True},
        {"id": "r041", "name": "The NoMad",             "rating": 4.6, "review_count": 3200, "price_level": 4, "address": "1170 Broadway, New York, NY", "open_now": True},
        {"id": "r042", "name": "Shake Shack",           "rating": 4.4, "review_count": 15300,"price_level": 1, "address": "Madison Ave & E 23rd St, NY", "open_now": True},
        {"id": "r043", "name": "The River Café",        "rating": 4.5, "review_count": 2890, "price_level": 4, "address": "1 Water St, Brooklyn, NY", "open_now": True},
        {"id": "r044", "name": "J.G. Melon",            "rating": 4.3, "review_count": 4100, "price_level": 2, "address": "1291 3rd Ave, New York, NY", "open_now": True},
    ],
}

# Realistic time slots with varying availability
ALL_TIME_SLOTS = [
    "5:30 PM", "6:00 PM", "6:30 PM", "7:00 PM",
    "7:30 PM", "8:00 PM", "8:30 PM", "9:00 PM", "9:30 PM",
]

# Confirmation number prefixes per platform
CONFIRMATION_PREFIXES = ["OT", "RSY", "RES", "BKG"]


def _get_mock_restaurants(cuisine: str) -> list:
    """Return mock restaurants for a given cuisine, with a fallback."""
    key = cuisine.lower()
    for k in MOCK_RESTAURANTS:
        if k in key or key in k:
            return MOCK_RESTAURANTS[k]
    # Default: return american if cuisine not in our DB
    return MOCK_RESTAURANTS["american"]


def _make_confirmation_number() -> str:
    prefix = random.choice(CONFIRMATION_PREFIXES)
    return f"{prefix}-{datetime.now().strftime('%Y%m%d')}-{random.randint(10000, 99999)}"


# 1. SEARCH — mock Google Places results

def search_restaurants(cuisine: str, location: str, date: str, party_size: int) -> dict:
    print(f"  [mock:google] Searching for {cuisine} in {location}...")
    time.sleep(0.5)

    restaurants = _get_mock_restaurants(cuisine)

    results = []
    for r in restaurants:
        entry = r.copy()
        if location.lower() not in entry["address"].lower():
            entry["address"] = entry["address"].rsplit(",", 2)[0] + f", {location}"
        results.append(entry)

    return {"restaurants": results, "total_found": len(results)}


# 2. AVAILABILITY — mock Resy slots

def check_availability(
    restaurant_name: str,
    location: str,
    date: str,
    party_size: int,
) -> dict:
    print(f"  [mock:resy] Checking availability for {restaurant_name} on {date}...")
    time.sleep(0.5)

    if random.random() < 0.15:
        return {
            "available": False,
            "restaurant_name": restaurant_name,
            "date": date,
            "party_size": party_size,
            "message": "No availability on this date. Try a different date.",
        }

    num_slots = random.randint(3, 6)
    chosen_times = sorted(random.sample(ALL_TIME_SLOTS, num_slots))

    slots = []
    for t in chosen_times:
        slots.append({
            "time": t,
            "type": random.choice(["Standard", "Bar Seating", "Chef's Table", "Patio"]),
            "token": f"tok_{random.randint(100000, 999999)}",
        })

    return {
        "available": True,
        "restaurant_name": restaurant_name,
        "date": date,
        "party_size": party_size,
        "slots": slots,
    }

# 3. BOOKING — mock OpenTable reservation
def make_reservation(
    restaurant_name: str,
    address: str,
    date: str,
    time: str,
    party_size: int,
    guest_name: str,
    guest_email: str,
    guest_phone: str,
    special_requests: str = "",
) -> dict:
    print(f"  [mock:opentable] Booking {restaurant_name} for {guest_name}...")
    time.sleep(1.0)

    if random.random() < 0.05:
        return {
            "success": False,
            "error": "This time slot was just taken. Please choose another time.",
        }

    confirmation = _make_confirmation_number()

    print(f"  [mock:opentable] Confirmed! #{confirmation}")
    return {
        "success": True,
        "confirmation_number": confirmation,
        "restaurant_name": restaurant_name,
        "address": address,
        "date": date,
        "time": time,
        "party_size": party_size,
        "guest_name": guest_name,
        "guest_email": guest_email,
        "cancellation_policy": "Cancel up to 2 hours before your reservation for a full refund.",
    }

# 4. CONFIRMATION — mock Mailgun email
def send_confirmation(
    guest_name: str,
    guest_email: str,
    confirmation_number: str,
    restaurant_name: str,
    date: str,
    time: str,
    party_size: int,
) -> dict:
    print(f"  [mock:mailgun] Sending confirmation email to {guest_email}...")
    time.sleep(0.3)

    print()
    print("  ┌─────────────────────────────────────────┐")
    print(f"  │  To: {guest_email:<35}│")
    print(f"  │  Subject: Reservation confirmed — {restaurant_name[:15]:<15}│")
    print("  │                                         │")
    print(f"  │  Hi {guest_name}!                      ")
    print(f"  │  Restaurant : {restaurant_name}         ")
    print(f"  │  Date       : {date}                    ")
    print(f"  │  Time       : {time}                    ")
    print(f"  │  Party size : {party_size}              ")
    print(f"  │  Conf #     : {confirmation_number}     ")
    print("  └─────────────────────────────────────────┘")
    print()

    return {
        "success": True,
        "message_id": f"mock-msg-{random.randint(100000, 999999)}",
        "sent_to": guest_email,
        "note": "[MOCK] No real email was sent — add Mailgun keys to send real emails.",
    }


# TOOLS
TOOLS = [
    {
        "name": "search_restaurants",
        "description": "Search for restaurants by cuisine, location, date, and party size. Returns name, rating, address, and price level.",
        "input_schema": {
            "type": "object",
            "properties": {
                "cuisine":    {"type": "string"},
                "location":   {"type": "string"},
                "date":       {"type": "string", "description": "YYYY-MM-DD"},
                "party_size": {"type": "integer"},
            },
            "required": ["cuisine", "location", "date", "party_size"],
        },
    },
    {
        "name": "check_availability",
        "description": "Check availability for a specific restaurant. Returns real time slots.",
        "input_schema": {
            "type": "object",
            "properties": {
                "restaurant_name": {"type": "string"},
                "location":        {"type": "string"},
                "date":            {"type": "string", "description": "YYYY-MM-DD"},
                "party_size":      {"type": "integer"},
            },
            "required": ["restaurant_name", "location", "date", "party_size"],
        },
    },
    {
        "name": "make_reservation",
        "description": "Book a table. Only call this after the user has explicitly confirmed all details.",
        "input_schema": {
            "type": "object",
            "properties": {
                "restaurant_name":  {"type": "string"},
                "address":          {"type": "string"},
                "date":             {"type": "string", "description": "YYYY-MM-DD"},
                "time":             {"type": "string", "description": "e.g. '7:00 PM'"},
                "party_size":       {"type": "integer"},
                "guest_name":       {"type": "string"},
                "guest_email":      {"type": "string"},
                "guest_phone":      {"type": "string"},
                "special_requests": {"type": "string", "default": ""},
            },
            "required": [
                "restaurant_name", "address", "date", "time",
                "party_size", "guest_name", "guest_email", "guest_phone",
            ],
        },
    },
    {
        "name": "send_confirmation",
        "description": "Send a confirmation email to the guest.",
        "input_schema": {
            "type": "object",
            "properties": {
                "guest_name":          {"type": "string"},
                "guest_email":         {"type": "string"},
                "confirmation_number": {"type": "string"},
                "restaurant_name":     {"type": "string"},
                "date":                {"type": "string"},
                "time":                {"type": "string"},
                "party_size":          {"type": "integer"},
            },
            "required": [
                "guest_name", "guest_email", "confirmation_number",
                "restaurant_name", "date", "time", "party_size",
            ],
        },
    },
]

TOOL_FUNCTIONS = {
    "search_restaurants": search_restaurants,
    "check_availability": check_availability,
    "make_reservation":   make_reservation,
    "send_confirmation":  send_confirmation,
}


def execute_tool(tool_name: str, tool_input: dict) -> str:
    fn = TOOL_FUNCTIONS.get(tool_name)
    if not fn:
        return json.dumps({"error": f"Unknown tool: {tool_name}"})
    try:
        return json.dumps(fn(**tool_input))
    except Exception as e:
        return json.dumps({"error": str(e)})


# SYSTEM PROMPT
SYSTEM_PROMPT = (
    "You are a helpful restaurant reservation assistant.\n\n"
    "Steps for every booking:\n"
    "1. Ask for any missing details: cuisine, location, date, party size.\n"
    "2. Call search_restaurants and present the top options (name, rating, price, address).\n"
    "3. Once the user picks a restaurant, call check_availability.\n"
    "4. Show the available time slots and let the user choose one.\n"
    "5. Collect guest name, email, phone, and any special requests.\n"
    "6. Summarise all details and ask 'Shall I go ahead and book this?'\n"
    "7. Only after an explicit yes → call make_reservation, then send_confirmation.\n\n"
    "Rules:\n"
    "- Never book without explicit confirmation.\n"
    "- If no slots are available, suggest trying a different date.\n"
    "- If booking fails, apologise and offer to try again.\n"
    "- Be friendly and concise.\n"
    "- Today's date is " + datetime.now().strftime("%A, %B %d, %Y") + "."
)

# AGENTIC LOOP
def run_agent(user_input: str, conversation_history: list) -> tuple[str, list]:
    messages = conversation_history + [{"role": "user", "content": user_input}]

    for _ in range(MAX_ITERATIONS):
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
        )

        text = next(
            (block.text for block in response.content if hasattr(block, "text")), ""
        )
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            return text, messages

        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            print(f"\n  → {block.name}({json.dumps(block.input)})")
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": execute_tool(block.name, block.input),
            })
        messages.append({"role": "user", "content": tool_results})

    return "Something went wrong — please try again.", messages


# MAIN
def main():
    print("=" * 50)
    print("  Restaurant Reservation Agent")
    print("  Running in mock mode — no API keys needed")
    print("  (Only ANTHROPIC_API_KEY is required)")
    print("=" * 50)
    print()

    history = []
    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "bye"):
            print("Agent: Goodbye! Enjoy your meal!")
            break

        print()
        reply, history = run_agent(user_input, history)
        print(f"Agent: {reply}\n")


if __name__ == "__main__":
    main()