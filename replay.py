"""Replay public inputs through both strategies without sending email or storing private cases."""

import csv
import io
import json
import sys
import zipfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

from actions import action
from planner import crossref, plan

SOURCES = {
    "jobs": "https://data.cityofnewyork.us/resource/kpav-sd4t.json?$limit=100",
    "civic": "https://data.cityofnewyork.us/resource/erm2-nwe9.json?$limit=100&$select=complaint_type,descriptor,borough,created_date,closed_date",
    "food": "https://data.cityofnewyork.us/resource/if26-z6xq.json?$limit=100",
    "education": "https://archive.ics.uci.edu/static/public/320/student+performance.zip",
    "energy": "https://archive.ics.uci.edu/static/public/374/appliances+energy+prediction.zip",
    "access": "https://api.github.com/repos/microsoft/vscode/issues?labels=accessibility&state=closed&per_page=50",
    "sms.zip": "https://archive.ics.uci.edu/static/public/228/sms+spam+collection.zip",
    "research": "https://api.crossref.org/works?query=climate+adaptation&rows=50&select=title,DOI",
}


def samples(root):
    def read(name):
        return json.loads((root / name).read_bytes())

    with zipfile.ZipFile(root / "sms.zip") as z:
        for line in z.read("SMSSpamCollection").decode().splitlines()[:100]:
            yield "Scams", line.split("\t", 1)[1], 0
    for job in read("jobs"):
        yield "Employment", job["business_title"] + " at " + job["agency"], 0
    with (
        zipfile.ZipFile(root / "education") as outer,
        zipfile.ZipFile(io.BytesIO(outer.read("student.zip"))) as z,
    ):
        for row in csv.DictReader(
            io.StringIO(z.read("student-mat.csv").decode()), delimiter=";"
        ):
            yield "Education", "Mathematics", int(row["G1"]) * 5
    for site in read("food"):
        yield (
            "Food",
            "Food scraps: " + site["food_scrap_drop_off_site"] + " " + site["borough"],
            0,
        )
    for row in read("civic"):
        if row.get("closed_date"):
            span = datetime.fromisoformat(row["closed_date"]) - datetime.fromisoformat(
                row["created_date"]
            )
            if span.days >= 0:
                yield (
                    "Civic",
                    row["complaint_type"]
                    + " "
                    + row.get("descriptor", "")
                    + " "
                    + row["borough"],
                    span.days,
                )
    daily = defaultdict(list)
    with zipfile.ZipFile(root / "energy") as z:
        for row in csv.DictReader(
            io.StringIO(z.read("energydata_complete.csv").decode())
        ):
            daily[row["date"][:10]].append(int(row["Appliances"]))
    for date, values in daily.items():
        if len(values) == 144:
            yield "Energy", "Household appliances " + date, sum(values) / 1000
    for issue in read("access"):
        if "pull_request" not in issue:
            yield "Accessibility", issue["title"], 0
    for item in read("research")["message"]["items"]:
        if item.get("title"):
            yield "Research", item["title"][0], 0


def run(root):
    counts = defaultdict(int)
    db = MagicMock()
    db.execute.return_value.fetchall.return_value = []
    for area, details, amount in samples(root):
        for option in (2, 3):
            case = {
                "area": area,
                "details": details,
                "amount": amount,
                "action": option,
                "owner": "test",
                "recipient": None,
                "use_ai": False,
            }
            if area == "Research":
                with (
                    patch("planner.crossref", return_value=""),
                    patch("actions.urllib.request.urlopen", side_effect=OSError),
                ):
                    output = plan(db, case, action)
                assert ("scholar.google" if option == 3 else "manual search") in output
            else:
                output = plan(db, case, action)
                assert output.strip() and "unavailable" not in output
                if area == "Food":
                    assert (
                        "Composting only" in output
                        and "pickup" not in output.lower().split("before visiting")[0]
                    )
                if area == "Scams":
                    assert "SMS model" in output
        counts[area] += 1
    print(dict(counts), sum(counts.values()))
    assert len(counts) == 8
    assert "doi.org/" in crossref("climate adaptation")
    print("Live Crossref lookup passed")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    if "--download" in sys.argv:
        import requests

        root.mkdir(exist_ok=True, parents=True)
        for key, url in SOURCES.items():
            response = requests.get(url, timeout=45)
            response.raise_for_status()
            (root / key).write_bytes(response.content)
    run(root)
