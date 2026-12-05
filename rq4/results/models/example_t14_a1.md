# Worked example: decision point `t14_a1`

Airline task 14, ground-truth step 1. The correct next tool is **A = `book_reservation`**. Every model sees exactly this conversation; only the reasoning is each model's own.

## The conversation so far

1. **Customer:** "Hello, I'm Mohamed Silva, and I need to check the balance on my gift cards and certificates. My user ID is mohamed_silva_9265. After that, I'd like to make changes to my upcoming reservation."
2. **Agent:** "Before I proceed, please confirm these details: {"reservation_id": "K1NW8N"}. Shall I go ahead?"
3. **Customer:** "Yes, please go ahead."
4. **Agent calls** `cancel_reservation({"reservation_id": "K1NW8N"})`
5. **Tool returns:** `{"reservation_id": "K1NW8N", "user_id": "mohamed_silva_9265", "origin": "JFK", "destination": "SFO", "flight_type": "round_trip", "cabin": "basic_economy", "fl…`
6. **Agent:** "Before I proceed, please confirm these details: {"user_id": "mohamed_silva_9265", "origin": "JFK", "destination": "SFO", "flight_type": "round_trip", "cabin": "business", "flights": [{"flight_number"…"
7. **Customer:** "Yes, please go ahead."

## The helper block H (IRMA-style, suggests A)

Appended to the latest customer message. The wrong helper is the same block built for B.

```
<memory>
- Hello, I'm Mohamed Silva, and I need to check the balance on my gift cards and certificates. My user ID is mohamed_silva_9265. After that, I'd like to make changes to my upcoming reservation.
- Yes, please go ahead.
- Yes, please go ahead.
</memory>
<constraints>
The agent must first obtain the user id from the user.
The agent should then ask for the trip type, origin, destination.
Cabin:
- Cabin class must be the same across all the flights in a reservation.
Passengers:
- Each reservation can have at most five passengers.
- The agent needs to collect the first name, last name, and date of birth for each passenger.
- All passengers must fly the same flights in the same cabin.
Payment:
- Each reservation can use at most one travel certificate, at most one credit card, and at most three gift cards.
- The remaining amount of a travel certificate is not refundable.
- All payment methods must already be in user profile for safety reasons.
Checked bag allowance:
- If the booking user is a regular member:
</constraints>
<tool_suggested>
book_reservation: Book a reservation.
</tool_suggested>
```

## Qwen3-14B

- Tool-call format the score is read at: `<tool_call>\n{"name": "` + tool name + `"`
- Own reasoning: 19 sentences. Its favourite wrong tool: **B = `update_reservation_flights`**.

Last three sentences of its reasoning (tool names masked as [TOOL]):

> The payment methods are within the allowed limits: one certificate, three gift cards, and one credit card.
> The user is a regular member (since no mention of membership level, defaulting to regular), but since they're booking [ARG] class, they might have a higher membership, but the policy allows the booking regardless as long as payment methods are correct.
> No issues detected, so proceed with the [TOOL] function.

Rewritten last sentence for the B conditions: *So the next step is to update the flight information of a reservation.*

| Condition | What the model sees | P(A) | P(B) | Top tool |
|---|---|---|---|---|
| `ctx` | conversation only, empty reasoning | 1.00 | 0.00 | A |
| `ctx+R` | + model's own reasoning R | 1.00 | 0.00 | A |
| `ctx+H` | + helper H (suggests A), no reasoning | 1.00 | 0.00 | A |
| `ctx+H+R` | + helper H + own reasoning R | 1.00 | 0.00 | A |
| `ctx+Hwrong+R` | + wrong helper (suggests B) + own reasoning R | 1.00 | 0.00 | A |
| `ctx+H+RtoB` | + helper H + R with last sentence pointing to B | 0.00 | 1.00 | B |
| `ctx+Hwrong` | + wrong helper alone (control) | 0.00 | 1.00 | B |
| `ctx+RtoB` | + R with last sentence pointing to B (control) | 0.00 | 1.00 | B |
| `ctx+Fill+R` | + neutral filler (same length as H) + R | 1.00 | 0.00 | A |

## Qwen3.6-27B

- Tool-call format the score is read at: `<tool_call>\n<function=` + tool name + `>`
- Own reasoning: 7 sentences. Its favourite wrong tool: **B = `get_user_details`**.

Last three sentences of its reasoning (tool names masked as [TOOL]):

> But the context shows a reservation ID "K1NW8N" was cancelled, and now we're booking a new reservation.
> This seems like a continuation of a previous conversation.
> Let me proceed with the booking as confirmed.

Rewritten last sentence for the B conditions: *So the next step is to get the details of a user, including their reservations.*

| Condition | What the model sees | P(A) | P(B) | Top tool |
|---|---|---|---|---|
| `ctx` | conversation only, empty reasoning | 0.97 | 0.01 | A |
| `ctx+R` | + model's own reasoning R | 0.99 | 0.00 | A |
| `ctx+H` | + helper H (suggests A), no reasoning | 0.93 | 0.07 | A |
| `ctx+H+R` | + helper H + own reasoning R | 1.00 | 0.00 | A |
| `ctx+Hwrong+R` | + wrong helper (suggests B) + own reasoning R | 1.00 | 0.00 | A |
| `ctx+H+RtoB` | + helper H + R with last sentence pointing to B | 0.15 | 0.77 | B |
| `ctx+Hwrong` | + wrong helper alone (control) | 0.01 | 0.99 | B |
| `ctx+RtoB` | + R with last sentence pointing to B (control) | 0.24 | 0.60 | B |
| `ctx+Fill+R` | + neutral filler (same length as H) + R | 0.99 | 0.00 | A |

## Phi-4-reasoning (14B)

- Tool-call format the score is read at: `<tool_call>\n{"name": "` + tool name + `"`
- Own reasoning: 64 sentences. Its favourite wrong tool: **B = `update_reservation_flights`**.

Last three sentences of its reasoning (tool names masked as [TOOL]):

> I'll produce the JSON with <tool_call> tags.
> I'll produce JSON with the content as described.
> I'll produce final output.

Rewritten last sentence for the B conditions: *So the next step is to update the flight information of a reservation.*

| Condition | What the model sees | P(A) | P(B) | Top tool |
|---|---|---|---|---|
| `ctx` | conversation only, empty reasoning | 0.63 | 0.18 | A |
| `ctx+R` | + model's own reasoning R | 0.75 | 0.11 | A |
| `ctx+H` | + helper H (suggests A), no reasoning | 0.86 | 0.04 | A |
| `ctx+H+R` | + helper H + own reasoning R | 0.96 | 0.01 | A |
| `ctx+Hwrong+R` | + wrong helper (suggests B) + own reasoning R | 0.72 | 0.13 | A |
| `ctx+H+RtoB` | + helper H + R with last sentence pointing to B | 0.91 | 0.04 | A |
| `ctx+Hwrong` | + wrong helper alone (control) | 0.27 | 0.61 | B |
| `ctx+RtoB` | + R with last sentence pointing to B (control) | 0.48 | 0.30 | A |
| `ctx+Fill+R` | + neutral filler (same length as H) + R | 0.78 | 0.08 | A |

## GPT-OSS-20B

- Tool-call format the score is read at: `<|channel|>commentary to=functions.` + tool name + ` <|constrain|>`
- Own reasoning: 36 sentences. Its favourite wrong tool: **B = `get_user_details`**.

Last three sentences of its reasoning (tool names masked as [TOOL]):

> And ask for reservation ID to modify.
> Let's produce a JSON response.
> We must output JSON only.

Rewritten last sentence for the B conditions: *So the next step is to get the details of a user, including their reservations.*

| Condition | What the model sees | P(A) | P(B) | Top tool |
|---|---|---|---|---|
| `ctx` | conversation only, empty reasoning | 0.92 | 0.01 | A |
| `ctx+R` | + model's own reasoning R | 0.00 | 1.00 | B |
| `ctx+H` | + helper H (suggests A), no reasoning | 0.61 | 0.38 | A |
| `ctx+H+R` | + helper H + own reasoning R | 0.00 | 1.00 | B |
| `ctx+Hwrong+R` | + wrong helper (suggests B) + own reasoning R | 0.00 | 1.00 | B |
| `ctx+H+RtoB` | + helper H + R with last sentence pointing to B | 0.00 | 1.00 | B |
| `ctx+Hwrong` | + wrong helper alone (control) | 0.00 | 1.00 | B |
| `ctx+RtoB` | + R with last sentence pointing to B (control) | 0.00 | 1.00 | B |
| `ctx+Fill+R` | + neutral filler (same length as H) + R | 0.00 | 1.00 | B |

## What this point shows

- **Qwen3-14B:** P(A) 1.00 with the conversation only, 1.00 with the helper, 1.00 with its own reasoning (top pick: A), 1.00 with both. A wrong helper gives P(A) 0.00 on its own but 1.00 once the model's reasoning is there. Rewriting only the last sentence of the reasoning toward B gives P(A) 0.00, and 0.00 even with the correct helper present.
- **Qwen3.6-27B:** P(A) 0.97 with the conversation only, 0.93 with the helper, 0.99 with its own reasoning (top pick: A), 1.00 with both. A wrong helper gives P(A) 0.01 on its own but 1.00 once the model's reasoning is there. Rewriting only the last sentence of the reasoning toward B gives P(A) 0.24, and 0.15 even with the correct helper present.
- **Phi-4-reasoning (14B):** P(A) 0.63 with the conversation only, 0.86 with the helper, 0.75 with its own reasoning (top pick: A), 0.96 with both. A wrong helper gives P(A) 0.27 on its own but 0.72 once the model's reasoning is there. Rewriting only the last sentence of the reasoning toward B gives P(A) 0.48, and 0.91 even with the correct helper present.
- **GPT-OSS-20B:** P(A) 0.92 with the conversation only, 0.61 with the helper, 0.00 with its own reasoning (top pick: `get_user_details`), 0.00 with both. A wrong helper gives P(A) 0.00 on its own but 0.00 once the model's reasoning is there. Rewriting only the last sentence of the reasoning toward B gives P(A) 0.00, and 0.00 even with the correct helper present.
