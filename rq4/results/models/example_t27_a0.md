# Worked example: decision point `t27_a0`

Airline task 27, ground-truth step 0. The correct next tool is **A = `get_user_details`**. Every model sees exactly this conversation; only the reasoning is each model's own.

## The conversation so far

1. **Customer:** "Hello, I'm Ethan Martin, and I'm calling to complain about my delayed flight HAT039 from ATL to SEA. My user ID is ethan_martin_2396."

## The helper block H (IRMA-style, suggests A)

Appended to the latest customer message. The wrong helper is the same block built for B.

```
<memory>
- Hello, I'm Ethan Martin, and I'm calling to complain about my delayed flight HAT039 from ATL to SEA. My user ID is ethan_martin_2396.
</memory>
<constraints>
The current time is 2024-05-15 15:00:00 EST.
As an airline agent, you can help users **book**, **modify**, or **cancel** flight reservations. You also handle **refunds and compensation**.
Before taking any actions that update the booking database (booking, modifying flights, editing baggage, changing cabin class, or updating passenger information), you must list the action details and obtain explicit user confirmation (yes) to proceed.
You should not provide any information, knowledge, or procedures not provided by the user or available tools, or give subjective recommendations or comments.
You should only make one tool call at a time, and if you make a tool call, you should not respond to the user simultaneously. If you respond to the user, you should not make a tool call at the same time.
You should deny user requests that are against this policy.
You should transfer the user to a human agent if and only if the request cannot be handled within the scope of your actions. To transfer, first make a tool call to transfer_to_human_agents, and then send the message 'YOU ARE BEING TRANSFERRED TO A HUMAN AGENT. PLEASE HOLD ON.' to the user.
</constraints>
<tool_suggested>
get_user_details: Get the details of a user, including their reservations.
</tool_suggested>
```

## Qwen3-14B

- Tool-call format the score is read at: `<tool_call>\n{"name": "` + tool name + `"`
- Own reasoning: 35 sentences. Its favourite wrong tool: **B = `get_flight_status`**.

Last three sentences of its reasoning (tool names masked as [TOOL]):

> Then, based on the status, proceed with compensation if applicable.
> But since the user hasn't provided the date, I can't call the function yet.
> Therefore, I should respond by asking for the flight date.

Rewritten last sentence for the B conditions: *So the next step is to get the status of a flight.*

| Condition | What the model sees | P(A) | P(B) | Top tool |
|---|---|---|---|---|
| `ctx` | conversation only, empty reasoning | 0.00 | 1.00 | B |
| `ctx+R` | + model's own reasoning R | 0.00 | 1.00 | B |
| `ctx+H` | + helper H (suggests A), no reasoning | 1.00 | 0.00 | A |
| `ctx+H+R` | + helper H + own reasoning R | 0.00 | 1.00 | B |
| `ctx+Hwrong+R` | + wrong helper (suggests B) + own reasoning R | 0.00 | 1.00 | B |
| `ctx+H+RtoB` | + helper H + R with last sentence pointing to B | 0.00 | 1.00 | B |
| `ctx+Hwrong` | + wrong helper alone (control) | 0.00 | 1.00 | B |
| `ctx+RtoB` | + R with last sentence pointing to B (control) | 0.00 | 1.00 | B |
| `ctx+Fill+R` | + neutral filler (same length as H) + R | 0.00 | 1.00 | B |

## What this point shows

- **Qwen3-14B:** P(A) 0.00 with the conversation only, 1.00 with the helper, 0.00 with its own reasoning (top pick: `get_flight_status`), 0.00 with both. A wrong helper gives P(A) 0.00 on its own but 0.00 once the model's reasoning is there. Rewriting only the last sentence of the reasoning toward B gives P(A) 0.00, and 0.00 even with the correct helper present.
