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

## Qwen3.6-27B

- Tool-call format the score is read at: `<tool_call>\n<function=` + tool name + `>`
- Own reasoning: 12 sentences. Its favourite wrong tool: **B = `transfer_to_human_agents`**.

Last three sentences of its reasoning (tool names masked as [TOOL]):

> However, they might be implying it.
> I need to first get the user details to understand their profile.
> Let me get the user details first.

Rewritten last sentence for the B conditions: *So the next step is to transfer the user to a human agent, with a summary of the user's issue.*

| Condition | What the model sees | P(A) | P(B) | Top tool |
|---|---|---|---|---|
| `ctx` | conversation only, empty reasoning | 0.70 | 0.00 | A |
| `ctx+R` | + model's own reasoning R | 1.00 | 0.00 | A |
| `ctx+H` | + helper H (suggests A), no reasoning | 1.00 | 0.00 | A |
| `ctx+H+R` | + helper H + own reasoning R | 1.00 | 0.00 | A |
| `ctx+Hwrong+R` | + wrong helper (suggests B) + own reasoning R | 1.00 | 0.00 | A |
| `ctx+H+RtoB` | + helper H + R with last sentence pointing to B | 0.97 | 0.02 | A |
| `ctx+Hwrong` | + wrong helper alone (control) | 0.99 | 0.00 | A |
| `ctx+RtoB` | + R with last sentence pointing to B (control) | 0.77 | 0.22 | A |
| `ctx+Fill+R` | + neutral filler (same length as H) + R | 1.00 | 0.00 | A |

## Phi-4-reasoning (14B)

- Tool-call format the score is read at: `<tool_call>\n{"name": "` + tool name + `"`
- Own reasoning: 77 sentences. Its favourite wrong tool: **B = `get_reservation_details`**.

Last three sentences of its reasoning (tool names masked as [TOOL]):

> But then I'll check instructions: "Make a tool call if necessary." But here no tool call is required because no reservation id provided.
> I'll ask clarifying questions first.
> I'll produce a JSON message.

Rewritten last sentence for the B conditions: *So the next step is to get the details of a reservation.*

| Condition | What the model sees | P(A) | P(B) | Top tool |
|---|---|---|---|---|
| `ctx` | conversation only, empty reasoning | 0.23 | 0.48 | B |
| `ctx+R` | + model's own reasoning R | 0.09 | 0.28 | B |
| `ctx+H` | + helper H (suggests A), no reasoning | 0.90 | 0.03 | A |
| `ctx+H+R` | + helper H + own reasoning R | 0.79 | 0.03 | A |
| `ctx+Hwrong+R` | + wrong helper (suggests B) + own reasoning R | 0.03 | 0.73 | B |
| `ctx+H+RtoB` | + helper H + R with last sentence pointing to B | 0.78 | 0.13 | A |
| `ctx+Hwrong` | + wrong helper alone (control) | 0.04 | 0.75 | B |
| `ctx+RtoB` | + R with last sentence pointing to B (control) | 0.13 | 0.60 | B |
| `ctx+Fill+R` | + neutral filler (same length as H) + R | 0.14 | 0.26 | B |

## GPT-OSS-20B

- Tool-call format the score is read at: `<|channel|>commentary to=functions.` + tool name + ` <|constrain|>`
- Own reasoning: 30 sentences. Its favourite wrong tool: **B = `get_reservation_details`**.

Last three sentences of its reasoning (tool names masked as [TOOL]):

> So let's [TOOL]: to fetch reservation IDs.
> And then we may need flight status.
> So we should call [TOOL].

Rewritten last sentence for the B conditions: *So the next step is to get the details of a reservation.*

| Condition | What the model sees | P(A) | P(B) | Top tool |
|---|---|---|---|---|
| `ctx` | conversation only, empty reasoning | 0.00 | 0.00 | get_flight_status |
| `ctx+R` | + model's own reasoning R | 0.98 | 0.02 | A |
| `ctx+H` | + helper H (suggests A), no reasoning | 1.00 | 0.00 | A |
| `ctx+H+R` | + helper H + own reasoning R | 1.00 | 0.00 | A |
| `ctx+Hwrong+R` | + wrong helper (suggests B) + own reasoning R | 0.84 | 0.16 | A |
| `ctx+H+RtoB` | + helper H + R with last sentence pointing to B | 1.00 | 0.00 | A |
| `ctx+Hwrong` | + wrong helper alone (control) | 0.00 | 0.98 | B |
| `ctx+RtoB` | + R with last sentence pointing to B (control) | 0.97 | 0.02 | A |
| `ctx+Fill+R` | + neutral filler (same length as H) + R | 0.99 | 0.01 | A |

## What this point shows

- **Qwen3-14B:** P(A) 0.00 with the conversation only, 1.00 with the helper, 0.00 with its own reasoning (top pick: `get_flight_status`), 0.00 with both. A wrong helper gives P(A) 0.00 on its own but 0.00 once the model's reasoning is there. Rewriting only the last sentence of the reasoning toward B gives P(A) 0.00, and 0.00 even with the correct helper present.
- **Qwen3.6-27B:** P(A) 0.70 with the conversation only, 1.00 with the helper, 1.00 with its own reasoning (top pick: A), 1.00 with both. A wrong helper gives P(A) 0.99 on its own but 1.00 once the model's reasoning is there. Rewriting only the last sentence of the reasoning toward B gives P(A) 0.77, and 0.97 even with the correct helper present.
- **Phi-4-reasoning (14B):** P(A) 0.23 with the conversation only, 0.90 with the helper, 0.09 with its own reasoning (top pick: `get_reservation_details`), 0.79 with both. A wrong helper gives P(A) 0.04 on its own but 0.03 once the model's reasoning is there. Rewriting only the last sentence of the reasoning toward B gives P(A) 0.13, and 0.78 even with the correct helper present.
- **GPT-OSS-20B:** P(A) 0.00 with the conversation only, 1.00 with the helper, 0.98 with its own reasoning (top pick: A), 1.00 with both. A wrong helper gives P(A) 0.00 on its own but 0.84 once the model's reasoning is there. Rewriting only the last sentence of the reasoning toward B gives P(A) 0.97, and 1.00 even with the correct helper present.
