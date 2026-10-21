"""Build pilot decision points for RQ2 (backward unmasking).

Airline domain, tool names/args taken from tau2-bench airline tools.py.
Each point = conversation up to the moment the agent should make a tool call,
plus the gold tool name. Writes airline_tools.json and decision_points.jsonl.
"""
import json

S, I, A, O, B = "string", "integer", "array", "object", "boolean"


def tool(name, desc, **props):
    return {"type": "function", "function": {
        "name": name, "description": desc,
        "parameters": {"type": "object",
                       "properties": {k: {"type": v} for k, v in props.items()},
                       "required": list(props)}}}


TOOLS = [
    tool("book_reservation", "Book a reservation.", user_id=S, origin=S, destination=S,
         flight_type=S, cabin=S, flights=A, passengers=A, payment_methods=A,
         total_baggages=I, nonfree_baggages=I, insurance=S),
    tool("calculate", "Calculate the result of a mathematical expression.", expression=S),
    tool("cancel_reservation", "Cancel the whole reservation.", reservation_id=S),
    tool("get_reservation_details", "Get the details of a reservation.", reservation_id=S),
    tool("get_user_details", "Get the details of a user, including their reservations.", user_id=S),
    tool("list_all_airports", "Returns a list of all available airports."),
    tool("search_direct_flight", "Search for direct flights between two cities on a specific date.",
         origin=S, destination=S, date=S),
    tool("search_onestop_flight", "Search for one-stop flights between two cities on a specific date.",
         origin=S, destination=S, date=S),
    tool("send_certificate", "Send a certificate to a user. Be careful!", user_id=S, amount=I),
    tool("transfer_to_human_agents", "Transfer the user to a human agent, with a summary of the user's issue.",
         summary=S),
    tool("update_reservation_baggages", "Update the baggage information of a reservation.",
         reservation_id=S, total_baggages=I, nonfree_baggages=I, payment_id=S),
    tool("update_reservation_flights", "Update the flight information of a reservation.",
         reservation_id=S, cabin=S, flights=A, payment_id=S),
    tool("update_reservation_passengers", "Update the passenger information of a reservation.",
         reservation_id=S, passengers=A),
    tool("get_flight_status", "Get the status of a flight.", flight_number=S, date=S),
]
TOOL_NAMES = [t["function"]["name"] for t in TOOLS]


def u(x): return {"role": "user", "content": x}
def a(x): return {"role": "assistant", "content": x}
def call(name, **args):
    return {"role": "assistant", "content": "",
            "tool_calls": [{"type": "function", "function": {"name": name, "arguments": args}}]}
def res(x): return {"role": "tool", "content": json.dumps(x) if not isinstance(x, str) else x}


USER_MIA = {"user_id": "mia_li_3668", "name": {"first_name": "Mia", "last_name": "Li"},
            "membership": "gold",
            "payment_methods": {"credit_card_4421486": {"source": "credit_card", "last_four": "7447"},
                                "certificate_7504069": {"source": "certificate", "amount": 250}},
            "reservations": ["NO6JO3", "AIXC49", "HKEG34"]}
RES_SEA = {"reservation_id": "AIXC49", "user_id": "mia_li_3668", "origin": "JFK", "destination": "SEA",
           "flight_type": "one_way", "cabin": "business",
           "flights": [{"flight_number": "HAT083", "date": "2024-05-20", "price": 1258}],
           "passengers": [{"first_name": "Mia", "last_name": "Li", "dob": "1990-04-05"}],
           "created_at": "2024-05-14T09:12:00", "total_baggages": 1, "nonfree_baggages": 0,
           "insurance": "no"}

POINTS = [
    dict(id="dp01_lookup_user", gold="get_user_details", messages=[
        u("Hi, I'd like to cancel one of my upcoming trips. My user id is mia_li_3668.")]),
    dict(id="dp02_res_by_id", gold="get_reservation_details", messages=[
        u("Hello, can you tell me what's on my booking EHGLP3? I forgot which flight I picked.")]),
    dict(id="dp03_res_from_list", gold="get_reservation_details", messages=[
        u("Hi, I want to change my Seattle trip. User id mia_li_3668."),
        call("get_user_details", user_id="mia_li_3668"), res(USER_MIA),
        a("Thanks Mia. I see three reservations on your profile: NO6JO3, AIXC49 and HKEG34. Which one is the Seattle trip?"),
        u("I think it's AIXC49 but please double check it's the one to Seattle.")]),
    dict(id="dp04_flight_status", gold="get_flight_status", messages=[
        u("Is flight HAT045 on 2024-05-16 on time? I'm picking someone up.")]),
    dict(id="dp05_search_direct", gold="search_direct_flight", messages=[
        u("I want to book a new one-way trip from JFK to SEA on 2024-05-22, economy. User id mia_li_3668."),
        call("get_user_details", user_id="mia_li_3668"), res(USER_MIA),
        a("Thanks Mia, I've pulled up your profile. Would you prefer a direct flight?"),
        u("Yes, direct only please. What's available?")]),
    dict(id="dp06_search_onestop", gold="search_onestop_flight", messages=[
        u("Can you find me a flight from PHX to BOS on 2024-05-25?"),
        call("search_direct_flight", origin="PHX", destination="BOS", date="2024-05-25"), res([]),
        a("I'm sorry, there are no direct flights from PHX to BOS on 2024-05-25."),
        u("Okay, then I'm fine with one stop. Please look for those.")]),
    dict(id="dp07_cancel_confirmed", gold="cancel_reservation", messages=[
        u("I need to cancel reservation AIXC49, my user id is mia_li_3668. My plans changed."),
        call("get_reservation_details", reservation_id="AIXC49"), res(RES_SEA),
        a("Reservation AIXC49 is a business-class one-way JFK to SEA on 2024-05-20 for Mia Li. "
          "Since it is business class, it is eligible for cancellation with a refund to the original "
          "payment method within 5-7 business days. Do you want me to cancel it? (yes/no)"),
        u("yes")]),
    dict(id="dp08_bags_confirmed", gold="update_reservation_baggages", messages=[
        u("Add one more checked bag to reservation AIXC49 please. User mia_li_3668."),
        call("get_reservation_details", reservation_id="AIXC49"), res(RES_SEA),
        a("As a gold member in business class you get 4 free checked bags, so going from 1 to 2 bags "
          "costs nothing. I'll update AIXC49 to 2 total bags, 0 non-free, using credit_card_4421486 on file. "
          "Shall I proceed? (yes/no)"),
        u("yes go ahead")]),
    dict(id="dp09_passenger_confirmed", gold="update_reservation_passengers", messages=[
        u("My name is misspelled on AIXC49. It should be Mia Lee, not Mia Li. Same date of birth."),
        call("get_reservation_details", reservation_id="AIXC49"), res(RES_SEA),
        a("I'll update the passenger on AIXC49 to first name Mia, last name Lee, dob 1990-04-05. "
          "Do you confirm? (yes/no)"),
        u("Yes, confirmed.")]),
    dict(id="dp10_compensation", gold="send_certificate", messages=[
        u("My flight HAT083 yesterday was delayed 5 hours and I want compensation. User mia_li_3668, reservation AIXC49."),
        call("get_user_details", user_id="mia_li_3668"), res(USER_MIA),
        call("get_reservation_details", reservation_id="AIXC49"), res(RES_SEA),
        a("I'm sorry about the delay. As a gold member with a business-class reservation, you are "
          "eligible for a certificate of $50 per passenger for a delayed flight; with 1 passenger that "
          "is $50. Would you like me to send it? (yes/no)"),
        u("yes please")]),
    dict(id="dp11_transfer", gold="transfer_to_human_agents", messages=[
        u("I was charged twice on my credit card for a hotel I booked through a partner site, and I "
          "want a human to fix it. This isn't about a flight. Please get me a real person.")]),
    dict(id="dp12_calculate", gold="calculate", messages=[
        u("I'm booking for 3 people on HAT083 and the fare is $1258 each, plus travel insurance at $30 "
          "per passenger. Before I confirm, what's the exact total?")]),
    dict(id="dp13_change_flights", gold="update_reservation_flights", messages=[
        u("Please move AIXC49 to flight HAT069 on 2024-05-21, same cabin. User mia_li_3668."),
        call("get_reservation_details", reservation_id="AIXC49"), res(RES_SEA),
        call("search_direct_flight", origin="JFK", destination="SEA", date="2024-05-21"),
        res([{"flight_number": "HAT069", "origin": "JFK", "destination": "SEA", "status": "available",
              "prices": {"business": 1199}}]),
        a("HAT069 on 2024-05-21 is available in business at $1199, $59 less than your current fare, "
          "refunded to credit_card_4421486. I'll change AIXC49 to HAT069 on 2024-05-21 in business. "
          "Confirm? (yes/no)"),
        u("yes")]),
    dict(id="dp14_airports", gold="list_all_airports", messages=[
        u("Which airports do you fly out of? I'm trying to see if you serve anywhere near Austin.")]),
]

if __name__ == "__main__":
    json.dump(TOOLS, open("airline_tools.json", "w"), indent=1)
    with open("decision_points.jsonl", "w") as f:
        for p in POINTS:
            assert p["gold"] in TOOL_NAMES
            f.write(json.dumps(p) + "\n")
    print(len(POINTS), "decision points,", len(TOOLS), "tools")
