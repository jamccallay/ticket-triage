Create a new file named README.md and paste this entire block:
markdown# Support Ticket Triage Classifier

A command-line tool that classifies inbound support tickets by priority tier,
issue type, and routing queue using a combination of rule-based emergency
detection and Claude AI classification. Built by a Senior Operations Manager
who served as the operational owner of an AI chatbot integration and defined
this triage logic manually for a property management contact center.

---

## The Problem

In a property management contact center handling inbound contacts across
multiple channels, every ticket needs to be classified and routed within
seconds. The difference between an emergency and a routine request is not
always obvious from raw ticket text — and misrouting an emergency costs time
that directly affects resident safety and property damage outcomes.

At Latchel, this triage logic was defined manually and operationalized through
an AI chatbot integration. This tool formalizes that logic into a transparent,
configurable classifier that applies the same decision rules the chatbot used —
making the routing logic visible, testable, and portable.

---

## What It Does

- Accepts raw inbound ticket text as input
- Accepts contact type (Client, Vendor, Internal) as a user-selected input
- Detects emergency signals using a configurable keyword list
- Detects extreme temperature conditions against configurable thresholds
- Detects ticket language (English or Spanish)
- Determines the correct routing queue based on priority logic
- Sends the ticket to Claude for issue categorization, priority assignment,
  routing rationale, and suggested response approach
- Prints a formatted triage card and saves output as `.txt` and `.json`

---

## Routing Logic

Queues are assigned in strict priority order:

| Priority | Queue | Condition |
|---|---|---|
| P1 | Emergency English | Emergency signals detected, English language |
| P1 | Emergency Spanish | Emergency signals detected, Spanish language |
| P2 | Client | No emergency, contact type is Client |
| P3 | Vendor | No emergency, contact type is Vendor |
| P4 | Non-Emergency English | No emergency, Internal or unmatched, English |
| P4 | Non-Emergency Spanish | No emergency, Internal or unmatched, Spanish |

Contact type (Client vs. Vendor) is provided by the user at runtime. In
production, this was determined by Twilio call routing and passed as a
system field — not inferred from ticket text.

---

## Emergency Detection

Emergency classification triggers on two conditions:

**Keyword detection** — any match from a configurable list including:
- fire, flood, gas leak, lockout, no heat, no AC
- water coming through, ceiling leak, electrical hazard
- active property damage, burst pipe, carbon monoxide
- sewage backup, threat, and Spanish-language equivalents

**Extreme temperature** — any temperature reference exceeding:
- High threshold: 95°F (no AC emergency)
- Low threshold: 40°F (no heat emergency)

Both thresholds and the keyword list are configurable in the source code
and designed to be overridden per client in a production environment.

---

## Sample Output
============================================================
TRIAGE CLASSIFICATION
2026-06-08 18:40:51
TICKET
Hi, I've been trying to reach someone for the past hour. There is water
coming through my ceiling from the unit above me and it's getting worse.
The carpet is soaked and water is now dripping near an electrical outlet.
CLASSIFICATION
Priority:      !!! P1 - Emergency
Queue:         Emergency English
Language:      English
Contact Type:  Client
Issue:         Emergency Maintenance
Summary:       Water leak from unit above causing ceiling damage and
electrical hazard.
ROUTING
Handling:      HUMAN
Reason:        Emergency contacts require immediate human handling.
This ticket contains critical emergency signals including active water
intrusion, property damage, and imminent electrical safety risk.
SUGGESTED APPROACH
Immediately acknowledge the emergency, confirm the tenant's location,
advise them to stay away from the electrical outlet, and dispatch
emergency maintenance without delay.

---

## Setup

**Requirements**
- Python 3.8+
- An Anthropic API key ([get one here](https://console.anthropic.com))

**Installation**

Clone the repository:
```bash
git clone https://github.com/jamccallay/ticket-triage.git
cd ticket-triage
```

Create and activate a virtual environment:
```bash
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Mac/Linux
```

Install dependencies:
```bash
pip install -r requirements.txt
```

Create a `.env` file in the project root:
ANTHROPIC_API_KEY=your-api-key-here

---

## Usage

```bash
python triage.py
```

When prompted, paste the ticket text and type `END` on a new line when
finished. Then select the contact type. The tool will classify the ticket,
print the triage card, and save output to the `/output` folder.

The tool loops — you can classify multiple tickets in a single session.

---

## Output Files

Each run saves two files to `/output`:

- `triage_{timestamp}.txt` — formatted triage card for agent reference
- `triage_{timestamp}.json` — structured classification data for logging
  or integration

The JSON output is designed to feed into downstream systems such as a
ticketing platform, routing engine, or QA audit log.

---

## Why Two Layers

The tool uses rule-based detection and Claude in combination intentionally.

Rule-based keyword and temperature detection fires first — it is fast,
transparent, and auditable. An operations manager can read the keyword list
and understand exactly what triggers an emergency classification.

Claude handles the nuanced layer — issue categorization, routing rationale,
and response guidance — where natural language understanding adds value that
rules alone cannot provide.

This mirrors how the original chatbot integration was designed: hard rules
for safety-critical routing, AI for everything that requires judgment.

---

## Configuring Emergency Keywords

The keyword list and temperature thresholds live at the top of `triage.py`:

```python
EMERGENCY_KEYWORDS = [
    "fire", "flood", "gas leak", ...
]

TEMP_THRESHOLD_HIGH = 95  # degrees F
TEMP_THRESHOLD_LOW = 40   # degrees F
```

In a production environment, these would be loaded from a per-client
configuration file, allowing each property management company to define
their own emergency triggers.

---

## Roadmap

- Per-client configuration file support for keywords and thresholds
- Batch mode — classify a folder of ticket files in a single run
- Confidence scoring — flag low-confidence classifications for human review
- Integration example — sample webhook payload for ticketing system handoff
- Spanish-language response templates for non-emergency routing

---

## About

Built by **Joseph McCallay**, Senior Operations Manager with experience as
the operational owner of an AI chatbot integration in a property management
contact center, including defining triage logic, human-in-the-loop escalation
standards, and routing rules across six queue types.

[LinkedIn](https://www.linkedin.com/in/jamccallay) ·
[GitHub](https://github.com/jamccallay)