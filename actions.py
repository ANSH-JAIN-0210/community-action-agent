import json
import urllib.parse
import urllib.request


def action(case):
    area, amount = case["area"], case["amount"]
    if area == "Food" and case["details"].lower().startswith("food scraps:"):
        return (
            "Composting only. Confirm hours and accepted materials before visiting "
            + case["details"][12:].strip()
            + ". Keep edible surplus separate."
        )
    if case["action"] == 3:
        if area == "Research":
            return (
                "Primary study search: https://scholar.google.com/scholar?q="
                + urllib.parse.quote_plus(case["details"][:200])
            )
        prompts = {
            "Food": f"Kitchen planning request: review demand before reducing the next batch by up to {amount:g} servings. Record the next surplus.",
            "Employment": "Placement request: please identify a verified opening matching the listed skills and confirm application requirements.",
            "Civic": f"Escalation after {amount:g} days: please assign a facilities owner and provide a repair date.",
            "Energy": f"Record the meter at closing and opening. Compare the difference with the {amount:g} kWh daily baseline.",
            "Accessibility": "Please offer an alternative way to complete this task and confirm it works with the user.",
            "Education": "Worked example practice: find a solved example of "
            + case["details"][:120]
            + ". Hide each step and predict it. Score a fresh attempt against "
            + str(amount)
            + "%.",
            "Scams": "Placement office verification request: please check the recruiter against your employer directory and confirm the vacancy independently.",
        }
        return prompts[area]
    if area == "Research":
        query = urllib.parse.urlencode(
            {"search": case["details"][:250], "per-page": 3, "select": "title,doi"}
        )
        with urllib.request.urlopen(
            "https://api.openalex.org/works?" + query, timeout=6
        ) as response:
            papers = json.load(response)["results"]
        return (
            "\n".join(p["title"] + " " + (p["doi"] or "") for p in papers)
            or "No matching papers found."
        )
    if area == "Scams":
        terms = [
            "otp",
            "upi pin",
            "advance payment",
            "deposit",
            "registration fee",
            "urgent",
            "processing fee",
        ]
        hits = [term for term in terms if term in case["details"].lower()]
        return (
            "Flagged phrases: "
            + (", ".join(hits) or "none found")
            + ". Verify independently."
        )
    if area == "Food":
        return f"Pickup request draft: Can you collect {amount:g} surplus meals? Please confirm time and location."
    if area == "Energy":
        return (
            f"Baseline recorded. Compare the next comparable day with {amount:g} kWh."
        )
    if area == "Education":
        return (
            "Practice: explain "
            + case["details"][:180]
            + " from memory, then write an example and check it against your notes."
        )
    return {
        "Employment": "Draft: Could you confirm the vacancy and the skills required for an interview?",
        "Civic": "Repair request draft: Please inspect this issue and provide a ticket number. ",
        "Accessibility": "Support request draft: Please provide an accessible way to complete this task. ",
    }[area] + case["details"]
