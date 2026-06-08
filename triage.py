import os
import json
import re
from datetime import datetime
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()
client = Anthropic()

# ── Emergency configuration ──────────────────────────────────────────────────

EMERGENCY_KEYWORDS = [
    "fire", "flood", "gas leak", "gas smell", "smoke",
    "lockout", "locked out", "no heat", "no hot water",
    "no ac", "no air conditioning", "active damage",
    "property damage", "burst pipe", "water damage",
    "electrical hazard", "power outage", "break in",
    "break-in", "broken in", "intruder", "unsafe",
    "emergency", "urgente", "emergencia", "fuego",
    "inundacion", "inundación", "fuga de gas", "sin calefaccion",
    "sin calefacción", "sin agua caliente",  "water coming through", "ceiling leak", "ceiling is leaking",
    "electrical outlet", "electrical hazard", "sparks",
    "no electricity", "carbon monoxide", "sewage", "sewer backup",
    "roof leak", "roof is leaking", "someone broke", "door won't lock",
    "window won't lock", "threatening", "threat"
]

TEMP_THRESHOLD_HIGH = 95  # degrees F
TEMP_THRESHOLD_LOW = 40   # degrees F

CONTACT_TYPES = {
    "1": "Client",
    "2": "Vendor",
    "3": "Internal"
}

# ── Emergency detection ───────────────────────────────────────────────────────

def detect_emergency_keywords(text):
    """Check if any emergency keywords appear in the ticket text."""
    text_lower = text.lower()
    triggered = [kw for kw in EMERGENCY_KEYWORDS if kw in text_lower]
    return triggered


def detect_extreme_temperature(text):
    """
    Look for temperature mentions that exceed thresholds.
    Returns (is_extreme, temp_value, direction) or (False, None, None).
    """
    pattern = r'(\d+)\s*(?:degrees?|°|f\b)'
    matches = re.findall(pattern, text.lower())
    for match in matches:
        temp = int(match)
        if temp >= TEMP_THRESHOLD_HIGH:
            return True, temp, "high"
        if temp <= TEMP_THRESHOLD_LOW:
            return True, temp, "low"
    return False, None, None


def is_emergency(text, triggered_keywords, temp_flag):
    return len(triggered_keywords) > 0 or temp_flag


# ── Language detection ────────────────────────────────────────────────────────

def detect_language(text):
    """Detect language using Spanish-specific markers unlikely to appear in English."""
    spanish_markers = [
        "está", "están", "tengo", "tienes", "ayuda",
        "urgente", "emergencia", "puerta", "llave", "agua",
        "calor", "frío", "frio", "inundacion", "inundación",
        "fuego", "fuga de gas", "sin calefaccion", "sin agua",
        "por favor", "gracias", "buenos", "necesito", "problema",
        "no funciona", "no enciende", "me pueden", "pueden ayudar"
    ]
    text_lower = text.lower()
    spanish_hits = sum(1 for marker in spanish_markers if marker in text_lower)
    if spanish_hits >= 2:
        return "Spanish"
    try:
        from langdetect import detect
        lang = detect(text)
        if lang == "es":
            return "Spanish"
    except Exception:
        pass
    return "English"


# ── Routing logic ─────────────────────────────────────────────────────────────

def determine_queue(contact_type, language, emergency):
    """
    Apply routing logic in priority order.
    Priority: Emergency > Client > Vendor > Non-Emergency
    """
    if emergency:
        if language == "Spanish":
            return "Emergency Spanish"
        return "Emergency English"

    if contact_type == "Client":
        return "Client"

    if contact_type == "Vendor":
        return "Vendor"

    if language == "Spanish":
        return "Non-Emergency Spanish"

    return "Non-Emergency English"


def bot_or_human(queue, emergency):
    """Determine whether automation can handle initial contact."""
    if emergency:
        return "HUMAN", "Emergency contacts require immediate human handling."
    if queue in ("Client", "Vendor"):
        return "HUMAN", "Client and vendor contacts require human agent handling."
    return "BOT", "Non-emergency contact — automation can provide initial response and information."


# ── Claude classification ─────────────────────────────────────────────────────

def classify_with_claude(ticket_text, contact_type, language, queue,
                         triggered_keywords, temp_flag, temp_value, temp_direction):

    emergency_context = ""
    if triggered_keywords:
        emergency_context += f"Emergency keywords detected: {', '.join(triggered_keywords)}. "
    if temp_flag:
        direction_word = "high" if temp_direction == "high" else "low"
        emergency_context += (f"Extreme temperature detected: {temp_value}°F "
                              f"(threshold: {'95' if temp_direction == 'high' else '40'}°F {direction_word}). ")

    prompt = f"""You are a support ticket triage classifier for a property management contact center.

Ticket text:
\"\"\"{ticket_text}\"\"\"

Pre-classification context:
- Contact type: {contact_type}
- Detected language: {language}
- Assigned queue: {queue}
- Emergency signals: {emergency_context if emergency_context else "None detected"}

Based on the ticket text and context above, provide a triage classification in this exact JSON format
with no additional text:

{{
  "issue_category": "<one of: Maintenance Request, Emergency Maintenance, Billing Dispute, Lease Question, Access Issue, Vendor Invoice, Vendor Coordination, General Inquiry, Complaint, Other>",
  "issue_summary": "<one sentence describing what the contact is about>",
  "priority_tier": "<one of: P1 - Emergency, P2 - Client, P3 - Vendor, P4 - Non-Emergency>",
  "routing_reason": "<2-3 sentences explaining why this ticket was routed to this queue, referencing specific language or signals from the ticket>",
  "suggested_response_approach": "<one sentence on how the agent or bot should open the interaction>"
}}"""

    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
        timeout=30.0
    )

    raw = message.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1]
    if raw.endswith("```"):
        raw = raw.rsplit("```", 1)[0]
    raw = raw.strip()

    return json.loads(raw)


# ── Display ───────────────────────────────────────────────────────────────────

PRIORITY_COLORS = {
    "P1 - Emergency":    "!!! ",
    "P2 - Client":       ">>  ",
    "P3 - Vendor":       ">   ",
    "P4 - Non-Emergency": "    ",
}


def print_triage_card(ticket_text, contact_type, queue, handling,
                      handling_reason, result, timestamp):
    lines = []
    lines.append("=" * 60)
    lines.append("  TRIAGE CLASSIFICATION")
    lines.append(f"  {timestamp}")
    lines.append("=" * 60)

    lines.append("")
    lines.append("TICKET")
    lines.append("─" * 60)
    # Truncate long tickets for display
    display_text = ticket_text if len(ticket_text) <= 300 else ticket_text[:297] + "..."
    lines.append(f"  {display_text}")

    lines.append("")
    lines.append("CLASSIFICATION")
    lines.append("─" * 60)
    priority_prefix = PRIORITY_COLORS.get(result["priority_tier"], "    ")
    lines.append(f"  Priority:      {priority_prefix}{result['priority_tier']}")
    lines.append(f"  Queue:         {queue}")
    lines.append(f"  Language:      {result.get('detected_language', 'English')}")
    lines.append(f"  Contact Type:  {contact_type}")
    lines.append(f"  Issue:         {result['issue_category']}")
    lines.append(f"  Summary:       {result['issue_summary']}")

    lines.append("")
    lines.append("ROUTING")
    lines.append("─" * 60)
    lines.append(f"  Handling:      {handling}")
    lines.append(f"  Reason:        {handling_reason}")
    lines.append("")
    lines.append(f"  {result['routing_reason']}")

    lines.append("")
    lines.append("SUGGESTED APPROACH")
    lines.append("─" * 60)
    lines.append(f"  {result['suggested_response_approach']}")

    lines.append("")
    lines.append("=" * 60)

    output = "\n".join(lines)
    print("\n" + output)
    return output


# ── Input helpers ─────────────────────────────────────────────────────────────

def get_contact_type():
    print("\nContact type:")
    for k, v in CONTACT_TYPES.items():
        print(f"  {k}. {v}")
    while True:
        choice = input("  Select (1/2/3): ").strip()
        if choice in CONTACT_TYPES:
            return CONTACT_TYPES[choice]
        print("  Please enter 1, 2, or 3.")


def get_ticket_text():
    print("\nPaste ticket text below.")
    print("When finished, type END on a new line and press Enter.\n")
    lines = []
    while True:
        line = input()
        if line.strip().upper() == "END":
            break
        lines.append(line)
    return "\n".join(lines).strip().rstrip("END").strip()


# ── Save outputs ──────────────────────────────────────────────────────────────

def save_outputs(report, data, timestamp):
    os.makedirs("output", exist_ok=True)
    safe_ts = timestamp.replace(":", "").replace(" ", "_").replace("-", "")
    txt_path = f"output/triage_{safe_ts}.txt"
    json_path = f"output/triage_{safe_ts}.json"

    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(report)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    print(f"\nFiles saved:")
    print(f"  {txt_path}")
    print(f"  {json_path}")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("\n" + "=" * 60)
    print("  SUPPORT TICKET TRIAGE CLASSIFIER")
    print("  Property Management Contact Center")
    print("=" * 60)

    while True:
        ticket_text = get_ticket_text()

        if not ticket_text:
            print("No ticket text entered. Please try again.")
            continue

        contact_type = get_contact_type()

        print("\nClassifying ticket...")

        # Run detection
        triggered_keywords = detect_emergency_keywords(ticket_text)
        temp_flag, temp_value, temp_direction = detect_extreme_temperature(ticket_text)
        emergency = is_emergency(ticket_text, triggered_keywords, temp_flag)
        language = detect_language(ticket_text)
        queue = determine_queue(contact_type, language, emergency)
        handling, handling_reason = bot_or_human(queue, emergency)

        # Claude classification
        result = classify_with_claude(
            ticket_text, contact_type, language, queue,
            triggered_keywords, temp_flag, temp_value, temp_direction
        )
        result["detected_language"] = language

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        report = print_triage_card(
            ticket_text, contact_type, queue,
            handling, handling_reason, result, timestamp
        )

        data = {
            "timestamp": timestamp,
            "ticket_text": ticket_text,
            "contact_type": contact_type,
            "language": language,
            "emergency": emergency,
            "triggered_keywords": triggered_keywords,
            "extreme_temp": {
                "detected": temp_flag,
                "value": temp_value,
                "direction": temp_direction
            },
            "queue": queue,
            "handling": handling,
            "classification": result
        }

        save_outputs(report, data, timestamp)

        again = input("\nClassify another ticket? (yes/no) [no]: ").strip().lower()
        if again not in ("yes", "y"):
            break


if __name__ == "__main__":
    main()