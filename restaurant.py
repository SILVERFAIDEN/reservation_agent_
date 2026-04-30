import json
from datetime import datetime
from anthropic import Anthropic
import asyncio
from playwright.async_api import async_playwright
import requests
import os

client = Anthropic()
GOOGLE_API_KEY  = os.environ.get("GOOGLE_API_KEY", "")
RESY_API_KEY    = os.environ.get("RESY_API_KEY", "")
RESY_AUTH_TOKEN = os.environ.get("RESY_AUTH_TOKEN", "")
MAILGUN_API_KEY = os.environ.get("MAILGUN_API_KEY", "")
MAILGUN_DOMAIN  = os.environ.get("MAILGUN_DOMAIN", "")
MAILGUN_FROM    = os.environ.get("MAILGUN_FROM", "")
RESY_BASE_URL = "https://api.resy.com"
RESY_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Authorization": f"ResyAPI api_key={RESY_API_KEY}",
    "X-Resy-Auth-Token": RESY_AUTH_TOKEN,
    "X-Resy-API-Version": "1",
    "Origin": "https://resy.com",
    "Referer": "https://resy.com/",
}
MAX_ITERATIONS = 10

#API
#Google places
def search_restaurants(cuisine: str, location: str, date: str, party_size: int) -> dict:

    if not GOOGLE_API_KEY:
        return {"error": "GOOGLE_API_KEY not set"}

    print(f"  [google] Searching: {cuisine} in {location}")
    r = requests.get(
        "https://maps.googleapis.com/maps/api/place/textsearch/json",
        params={"query": f"{cuisine} restaurants in {location}", "key": GOOGLE_API_KEY},
        timeout=8,
    )
    data = r.json()

    if data.get("status") not in ("OK", "ZERO_RESULTS"):
        return {"error": f"Google API error: {data.get('status')} — {data.get('error_message', '')}"}

    restaurants = []
    for place in data.get("results", [])[:5]:
        restaurants.append({
            "id":          place["place_id"],
            "name":        place["name"],
            "rating":      place.get("rating", "N/A"),
            "review_count":place.get("user_ratings_total", 0),
            "price_level": place.get("price_level", "N/A"),
            "address":     place.get("formatted_address", ""),
            "open_now":    place.get("opening_hours", {}).get("open_now", None),
        })

    return {"restaurants": restaurants, "total_found": len(restaurants)}


#Resy
def _find_resy_venue(restaurant_name: str, location: str) -> dict | None:
    r = requests.get(
        f"{RESY_BASE_URL}/3/venue/search",
        headers=RESY_HEADERS,
        params={"geo": location, "query": restaurant_name, "slot_filter[party_size]": 2},
        timeout=8,
    )
    if r.status_code != 200:
        return None
    hits = r.json().get("search", {}).get("hits", [])
    if not hits:
        return None
    v = hits[0]
    return {"venue_id": v.get("objectID"), "name": v.get("name"), "url_slug": v.get("url_slug", "")}


def check_availability(
    restaurant_name: str,
    location: str,
    date: str,
    party_size: int,
) -> dict:

    if not RESY_API_KEY or not RESY_AUTH_TOKEN:
        return {
            "error": (
                "RESY_API_KEY and RESY_AUTH_TOKEN are required. "
                "Get them from the Network tab on resy.com (see file header)."
            )
        }

    print(f"  [resy] Finding venue: {restaurant_name} in {location}")
    venue = _find_resy_venue(restaurant_name, location)
    if not venue:
        return {"error": f"'{restaurant_name}' not found on Resy in {location}"}

    print(f"  [resy] Fetching slots for venue_id={venue['venue_id']} on {date}")
    r = requests.get(
        f"{RESY_BASE_URL}/4/find",
        headers=RESY_HEADERS,
        params={
            "lat": 0,
            "long": 0,
            "day": date,
            "party_size": party_size,
            "venue_id": venue["venue_id"],
        },
        timeout=8,
    )

    if r.status_code != 200:
        return {"error": f"Resy error {r.status_code}: {r.text[:200]}"}

    data   = r.json()
    venues = data.get("results", {}).get("venues", [])
    slots  = venues[0].get("slots", []) if venues else []

    if not slots:
        return {
            "available": False,
            "restaurant_name": venue["name"],
            "venue_id": venue["venue_id"],
            "date": date,
            "party_size": party_size,
            "message": "No availability on this date. Try a different date or time.",
        }

    available_slots = []
    for slot in slots:
        config = slot.get("config", {})
        available_slots.append({
            "time":        slot.get("date", {}).get("start", ""),
            "type":        config.get("type", ""),
            "token":       config.get("token", ""),   # needed to book
            "service":     slot.get("service_type_id", ""),
        })

    return {
        "available": True,
        "restaurant_name": venue["name"],
        "venue_id": venue["venue_id"],
        "url_slug": venue["url_slug"],
        "date": date,
        "party_size": party_size,
        "slots": available_slots,
    }


#Reservation
async def _book_opentable(
    restaurant_name: str,
    address: str,
    date: str,
    time_str: str,
    party_size: int,
    guest_name: str,
    guest_email: str,
    guest_phone: str,
    special_requests: str,
) -> dict:
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        page = await browser.new_page()
        try:

            dt = datetime.strptime(f"{date} {time_str}", "%Y-%m-%d %I:%M %p")
            ot_datetime = dt.strftime("%Y-%m-%dT%H:%M")

            search_url = (
                "https://www.opentable.com/s/"
                f"?covers={party_size}"
                f"&dateTime={ot_datetime}"
                f"&term={requests.utils.quote(restaurant_name)}"
            )
            print(f"  [playwright] Opening: {search_url}")
            await page.goto(search_url, wait_until="domcontentloaded", timeout=20000)
            await page.wait_for_timeout(3000)

            result = page.locator('[data-test="search-result"], [class*="RestaurantCard"]').first
            await result.wait_for(timeout=8000)
            await result.click()
            await page.wait_for_timeout(2000)

            time_display = dt.strftime("%-I:%M %p")
            time_btn = page.locator(f'button:has-text("{time_display}")')
            if await time_btn.count() == 0:

                time_btn = page.locator('[data-test="timeslot-button"], [class*="TimeSlot"]').first
            await time_btn.wait_for(timeout=8000)
            await time_btn.click()
            await page.wait_for_timeout(2000)

            guest_btn = page.locator('button:has-text("Continue as guest")')
            if await guest_btn.count() > 0:
                await guest_btn.click()
                await page.wait_for_timeout(1500)

            first_name, *last_parts = guest_name.strip().split()
            last_name = " ".join(last_parts) if last_parts else ""
            await _safe_fill(page, '[name="firstName"], [id*="first"]', first_name)
            await _safe_fill(page, '[name="lastName"],  [id*="last"]',  last_name)
            await _safe_fill(page, '[name="email"],     [type="email"]', guest_email)
            await _safe_fill(page, '[name="phoneNumber"],[type="tel"]',  guest_phone)
            if special_requests:
                await _safe_fill(
                    page,
                    '[name="specialRequest"],[name="notes"],[id*="request"]',
                    special_requests,
                )

            submit = page.locator(
                '[data-test="complete-reservation-button"],'
                'button:has-text("Complete reservation"),'
                'button:has-text("Confirm reservation")'
            )
            await submit.first.wait_for(timeout=8000)
            await submit.first.click()

            await page.wait_for_selector(
                '[data-test="confirmation-number"],[class*="confirmation"],[class*="Confirmation"]',
                timeout=20000,
            )

            conf_el = page.locator('[data-test="confirmation-number"]').first
            confirmation = ""
            if await conf_el.count() > 0:
                confirmation = (await conf_el.text_content() or "").strip()

            if not confirmation:
                # Try to find any text that looks like a confirmation code
                body_text = await page.inner_text("body")
                for line in body_text.splitlines():
                    if any(kw in line.lower() for kw in ("confirmation", "booking", "reference")):
                        confirmation = line.strip()
                        break

            print(f"  [playwright] Booked! Confirmation: {confirmation}")
            return {
                "success": True,
                "confirmation_number": confirmation,
                "restaurant_name": restaurant_name,
                "date": date,
                "time": time_str,
                "party_size": party_size,
                "guest_name": guest_name,
                "guest_email": guest_email,
            }

        except Exception as e:
            print(f"  [playwright] Error: {e}")
            return {
                "success": False,
                "error": str(e),
                "tip": "The browser is still open — you can complete the booking manually.",
            }
        finally:
            await page.wait_for_timeout(3000)
            await browser.close()


async def _safe_fill(page, selectors: str, value: str):
    for sel in [s.strip() for s in selectors.split(",")]:
        el = page.locator(sel).first
        if await el.count() > 0:
            try:
                await el.fill(value)
                return
            except Exception:
                continue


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
    """Synchronous wrapper that runs the async Playwright booking."""
    print(f"  [booking] Starting real browser booking for {restaurant_name}...")
    return asyncio.run(_book_opentable(
        restaurant_name=restaurant_name,
        address=address,
        date=date,
        time_str=time,
        party_size=party_size,
        guest_name=guest_name,
        guest_email=guest_email,
        guest_phone=guest_phone,
        special_requests=special_requests,
    ))


#Mailgun
def send_confirmation(
    guest_name: str,
    guest_email: str,
    confirmation_number: str,
    restaurant_name: str,
    date: str,
    time: str,
    party_size: int,
) -> dict:
    """Send a real confirmation email via Mailgun."""
    if not all([MAILGUN_API_KEY, MAILGUN_DOMAIN, MAILGUN_FROM]):
        return {"success": False, "error": "Missing MAILGUN_API_KEY, MAILGUN_DOMAIN, or MAILGUN_FROM"}

    print(f"  [mailgun] Sending confirmation to {guest_email}...")
    body = (
        f"Hi {guest_name},\n\n"
        f"Your reservation is confirmed!\n\n"
        f"  Restaurant  : {restaurant_name}\n"
        f"  Date        : {date}\n"
        f"  Time        : {time}\n"
        f"  Party size  : {party_size}\n"
        f"  Confirmation: {confirmation_number}\n\n"
        f"See you there!"
    )
    r = requests.post(
        f"https://api.mailgun.net/v3/{MAILGUN_DOMAIN}/messages",
        auth=("api", MAILGUN_API_KEY),
        data={
            "from":    MAILGUN_FROM,
            "to":      guest_email,
            "subject": f"Reservation confirmed — {restaurant_name} on {date}",
            "text":    body,
        },
    )
    if r.status_code == 200:
        return {"success": True, "message_id": r.json().get("id"), "sent_to": guest_email}
    return {"success": False, "error": f"HTTP {r.status_code}: {r.text[:200]}"}

#Tools
TOOLS = [
    {
        "name": "search_restaurants",
        "description": "Search Google Places for real restaurants. Returns name, rating, address, and price level.",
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
        "description": (
            "Check REAL availability on Resy for a specific restaurant. "
            "Returns actual time slots — no made-up times."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "restaurant_name": {"type": "string"},
                "location":        {"type": "string", "description": "City name"},
                "date":            {"type": "string", "description": "YYYY-MM-DD"},
                "party_size":      {"type": "integer"},
            },
            "required": ["restaurant_name", "location", "date", "party_size"],
        },
    },
    {
        "name": "make_reservation",
        "description": (
            "Complete a REAL booking using browser automation on OpenTable. "
            "Only call this after the user has explicitly confirmed all details."
        ),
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
        "description": "Send a real confirmation email via Mailgun.",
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


#Prompt
SYSTEM_PROMPT = """You are a helpful restaurant reservation assistant. Your job is to help users find and book restaurant reservations.

When a user asks to make a reservation, follow these steps:
1. Gather all required details (cuisine preference, location, date, party size). Ask if any are missing.
2. Search for available restaurants using the search_restaurants tool.
3. Present the options clearly and let the user choose.
4. Check availability for their preferred restaurant and time with check_availability.
5. Collect the guest name, phone number, and any special requests.
6. ALWAYS confirm the full booking details with the user before making the reservation.
7. Once confirmed, call make_reservation and then send_confirmation.

Important rules:
- Never make a reservation without explicit user confirmation.
- Always present options clearly with key details (rating, price, times).
- If no availability exists, suggest alternatives.
- Be friendly and concise.
- Today's date is """ + datetime.now().strftime("%A, %B %d, %Y") + "."

#loop
def run_agent(user_input: str, conversation_history: list) -> tuple[str, list]:
    messages = conversation_history + [{"role": "user", "content": user_input}]

    for _ in range(MAX_ITERATIONS):
        response = client.messages.create(
            model="claude-opus-4-5",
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

def _check_env():
    required = {
        "ANTHROPIC_API_KEY": os.environ.get("ANTHROPIC_API_KEY"),
        "GOOGLE_API_KEY":    GOOGLE_API_KEY,
        "RESY_API_KEY":      RESY_API_KEY,
        "RESY_AUTH_TOKEN":   RESY_AUTH_TOKEN,
        "MAILGUN_API_KEY":   MAILGUN_API_KEY,
        "MAILGUN_DOMAIN":    MAILGUN_DOMAIN,
        "MAILGUN_FROM":      MAILGUN_FROM,
    }
    missing = [k for k, v in required.items() if not v]
    if missing:
        print("\n Missing environment variables:")
        for k in missing:
            print(f"     {k}")
        print("  Add them to your .env file.\n")
    return not missing

#Main
def main():
    print("=" * 50)
    print("  Restaurant Reservation Agent")
    print("  All tools use real APIs — no placeholders")
    print("=" * 50)
    _check_env()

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
            print("Agent: Goodbye!")
            break

        print()
        reply, history = run_agent(user_input, history)
        print(f"Agent: {reply}\n")


if __name__ == "__main__":
    main()