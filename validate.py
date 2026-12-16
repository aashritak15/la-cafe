import json
import re
import sys

ALLOWED = {
    "noise_level": {"quiet", "moderate", "loud"},
    "outlets": {"none", "few", "some", "plenty"},
    "wifi": {"none", "slow", "good"},
    "seating": {"small", "medium", "large"},
    "laptop_friendly": {"yes", "limited", "no"},
    "crowdedness": {"low", "medium", "high"},
    "coffee_focus": {"specialty", "standard", "not_focus"},
    "price": {1, 2, 3},
}
SOURCE_TYPES = {"own_visit", "friend", "official_site"}
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


HOURS_PATTERN = re.compile(r"^([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d$")
ID_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")  # like "blue-bottle-westwood"


def check_cafe(cafe, problems):
    """Add a message to `problems` for every mistake in one cafe."""
    label = cafe.get("id", "<no id>")

    # 1. Text fields that must exist and not be empty.
    for field in ["id", "name", "neighborhood", "address", "description"]:
        if not cafe.get(field):
            problems.append(f"{label}: missing {field}")
    if cafe.get("id") and not ID_PATTERN.match(cafe["id"]):
        problems.append(f"{label}: id should be lowercase-with-dashes")

    # 2. Fields with a fixed list of choices.
    for field, choices in ALLOWED.items():
        value = cafe.get(field)
        if value is None:
            problems.append(f"{label}: missing {field} (allowed: {sorted(choices, key=str)})")
        elif value not in choices:
            problems.append(f"{label}: {field}={value!r} is not one of {sorted(choices, key=str)}")

    # 3. Hours: one entry per day, either "HH:MM-HH:MM" or null (closed).
    hours = cafe.get("hours")
    if not isinstance(hours, dict):
        problems.append(f"{label}: hours should be an object with mon..sun")
    else:
        for day in DAYS:
            if day not in hours:
                problems.append(f"{label}: hours missing {day} (use null if closed)")
            elif hours[day] is not None and not HOURS_PATTERN.match(hours[day]):
                problems.append(f"{label}: hours.{day}={hours[day]!r} should look like 07:00-22:00")

    # 4. Vibe tags: a list of short lowercase words.
    tags = cafe.get("vibe_tags")
    if not isinstance(tags, list) or not tags:
        problems.append(f"{label}: vibe_tags should be a non-empty list")
    else:
        for tag in tags:
            if not isinstance(tag, str) or not ID_PATTERN.match(tag):
                problems.append(f"{label}: vibe tag {tag!r} should be lowercase-with-dashes")

    # 5. Every cafe needs at least one source, so you know where facts came from.
    sources = cafe.get("sources")
    if not isinstance(sources, list) or not sources:
        problems.append(f"{label}: needs at least one source")
    else:
        for s in sources:
            if s.get("type") not in SOURCE_TYPES:
                problems.append(f"{label}: source type {s.get('type')!r} not in {sorted(SOURCE_TYPES)}")
            if not s.get("date"):
                problems.append(f"{label}: every source needs a date")


def check_queries(queries, cafe_ids, problems):
    """Make sure every test query points at real cafes."""
    seen = set()
    for q in queries:
        qid = q.get("id", "<no id>")
        if qid in seen:
            problems.append(f"{qid}: duplicate query id")
        seen.add(qid)
        if not q.get("query"):
            problems.append(f"{qid}: missing query text")

        relevant = q.get("relevant", {})
        # relevant looks like {"cafe-id": 2, "other-cafe": 1}
        # 2 = a great answer, 1 = an okay answer. Cafes not listed count as 0.
        for cafe_id, grade in relevant.items():
            if cafe_id not in cafe_ids:
                problems.append(f"{qid}: {cafe_id!r} is not an id in the cafe file")
            if grade not in (1, 2):
                problems.append(f"{qid}: grade for {cafe_id} should be 1 or 2, got {grade!r}")

        if not relevant and not q.get("allow_empty"):
            problems.append(f"{qid}: no correct answers labeled yet")


def main():
    cafe_path = sys.argv[1] if len(sys.argv) > 1 else "cafes.json"
    query_path = sys.argv[2] if len(sys.argv) > 2 else "test_queries.json"

    with open(cafe_path) as f:
        cafes = json.load(f)
    with open(query_path) as f:
        queries = json.load(f)

    problems = []
    ids = [c.get("id") for c in cafes]
    for cafe_id in {i for i in ids if ids.count(i) > 1}:
        problems.append(f"{cafe_id}: duplicate cafe id")
    for cafe in cafes:
        check_cafe(cafe, problems)
    check_queries(queries, set(ids), problems)

    labeled = sum(1 for q in queries if q.get("relevant"))
    print(f"{len(cafes)} cafes in {cafe_path}")
    print(f"{len(queries)} test queries, {labeled} labeled")
    if problems:
        print(f"\n{len(problems)} problem(s):")
        for p in problems:
            print("  -", p)
        sys.exit(1)
    print("\nAll good.")


if __name__ == "__main__":
    main()
