"""
Public Transport Data Analyzer - Improved Version

Important:
- Generated data is FICTIONAL SIMULATED DATA.
- It is not actual transportation statistics.
- This app uses CSV, datetime, statistics, and matplotlib only.

Column meanings used in this app:
- Departure Time: actual departure time. Used for peak-hour analysis.
- Arrival Time: actual arrival time. Used for journey duration.
- Scheduled Arrival: timetable arrival time. Used for delay calculation.
- Actual Arrival: actual arrival time. Used with Scheduled Arrival for delay.
- In generated simulated data, Arrival Time and Actual Arrival are the same.
"""

import csv
import os
import random
from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import mean

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
except ImportError:
    plt = None


# -----------------------------
# Configuration
# -----------------------------

CSV_FILE = "simulated_transport_data.csv"
NOTICE_FILE = "SIMULATED_DATA_NOTICE.txt"

FIELDNAMES = [
    "Bus ID",
    "Route",
    "Departure Time",
    "Arrival Time",
    "Passenger Count",
    "Scheduled Arrival",
    "Actual Arrival"
]

REFERENCE_DATE = date(2024, 1, 1)

ON_TIME_LIMIT = 5

MAX_JOURNEY_MINUTES = 24 * 60
MAX_DELAY_MINUTES = 180
MIN_DELAY_MINUTES = -30

# A time is rolled to the next day only if it is more than 12 hours
# before the reference/departure time.
ROLLOVER_THRESHOLD_HOURS = 12

# Fixed seed makes the generated dataset reproducible.
# Change this number if you want a different simulated dataset.
RANDOM_SEED = 20240101

SIMULATED_LABEL = "SIMULATED / FICTIONAL DATA - not real transportation statistics"

ROUTES = [
    {
        "name": "R01 City Center",
        "weight": 10,
        "base_duration": 25,
        "base_passengers": 58,
        "delay_risk": 0.12,
        "extra_delay": 1.0,
        "bus_ids": ["BUS-101", "BUS-102", "BUS-103", "BUS-104"]
    },
    {
        "name": "R02 Riverside",
        "weight": 6,
        "base_duration": 35,
        "base_passengers": 36,
        "delay_risk": 0.16,
        "extra_delay": 1.2,
        "bus_ids": ["BUS-201", "BUS-202", "BUS-203"]
    },
    {
        "name": "R03 University",
        "weight": 8,
        "base_duration": 30,
        "base_passengers": 50,
        "delay_risk": 0.14,
        "extra_delay": 1.1,
        "bus_ids": ["BUS-301", "BUS-302", "BUS-303", "BUS-304"]
    },
    {
        "name": "R04 Airport",
        "weight": 5,
        "base_duration": 45,
        "base_passengers": 32,
        "delay_risk": 0.20,
        "extra_delay": 1.4,
        "bus_ids": ["BUS-401", "BUS-402", "BUS-403"]
    },
    {
        "name": "R05 Market Street",
        "weight": 7,
        "base_duration": 20,
        "base_passengers": 45,
        "delay_risk": 0.11,
        "extra_delay": 0.9,
        "bus_ids": ["BUS-501", "BUS-502", "BUS-503", "BUS-504"]
    },
    {
        "name": "R06 Hilltop",
        "weight": 4,
        "base_duration": 40,
        "base_passengers": 27,
        "delay_risk": 0.18,
        "extra_delay": 1.3,
        "bus_ids": ["BUS-601", "BUS-602", "BUS-603"]
    }
]

HOUR_WEIGHTS = {
    5: 1,
    6: 2,
    7: 5,
    8: 6,
    9: 4,
    10: 2,
    11: 2,
    12: 3,
    13: 2,
    14: 2,
    15: 3,
    16: 4,
    17: 6,
    18: 5,
    19: 3,
    20: 2,
    21: 2,
    22: 1
}


# -----------------------------
# Input and table helpers
# -----------------------------

def safe_input(prompt):
    """Read input safely and handle Ctrl + C."""
    try:
        return input(prompt).strip()
    except (KeyboardInterrupt, EOFError):
        print()
        raise KeyboardInterrupt


def ask_int(prompt, minimum, maximum):
    """Ask the user for an integer inside a range."""
    while True:
        text = safe_input(prompt)

        try:
            value = int(text)
        except ValueError:
            print("Please enter a whole number.")
            continue

        if minimum <= value <= maximum:
            return value

        print(f"Please enter a number from {minimum} to {maximum}.")


def make_table(headers, rows):
    """Create a simple text table."""
    if not rows:
        return "No data."

    rows_as_strings = [[str(cell) for cell in row] for row in rows]

    widths = []
    for index, header in enumerate(headers):
        width = len(str(header))

        for row in rows_as_strings:
            width = max(width, len(row[index]))

        widths.append(width)

    lines = []

    header_line = "  ".join(
        str(header).ljust(widths[index])
        for index, header in enumerate(headers)
    )

    separator_line = "  ".join("-" * width for width in widths)

    lines.append(header_line)
    lines.append(separator_line)

    for row in rows_as_strings:
        lines.append(
            "  ".join(
                cell.ljust(widths[index])
                for index, cell in enumerate(row)
            )
        )

    return "\n".join(lines)


# -----------------------------
# Datetime helpers
# -----------------------------

def parse_datetime(value):
    """
    Convert a string into a datetime object.

    Supports:
    - YYYY-MM-DD HH:MM
    - YYYY-MM-DD HH:MM:SS
    - YYYY-MM-DDTHH:MM
    - YYYY-MM-DD
    - HH:MM
    - HH:MM:SS
    """
    text = str(value).strip()

    if not text:
        raise ValueError("empty date/time value")

    text = text.replace("T", " ")

    full_formats = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d %H",
        "%Y-%m-%d"
    ]

    for date_format in full_formats:
        try:
            return datetime.strptime(text, date_format)
        except ValueError:
            continue

    time_formats = [
        "%H:%M:%S",
        "%H:%M"
    ]

    for time_format in time_formats:
        try:
            clock_time = datetime.strptime(text, time_format).time()
            return datetime.combine(REFERENCE_DATE, clock_time)
        except ValueError:
            continue

    raise ValueError(f"invalid date/time value '{value}'")


def roll_forward(value, reference):
    """
    Threshold version of roll_forward.

    Only roll the value to the next day if it is far before the reference time.
    This avoids rolling small earlier times incorrectly.

    Example:
    departure = 23:50
    arrival = 00:20

    arrival is more than 12 hours before departure, so it becomes next day.
    """
    threshold = timedelta(hours=ROLLOVER_THRESHOLD_HOURS)
    cutoff = reference - threshold

    if value < cutoff:
        return value + timedelta(days=1)

    return value


def format_datetime(value):
    return value.strftime("%Y-%m-%d %H:%M")


# -----------------------------
# Outlier helpers
# -----------------------------

def find_route_config(route_name):
    """Find route settings by route name."""
    for route in ROUTES:
        if route["name"] == route_name:
            return route
    return None


def duration_limits_for_route(route):
    """
    Return minimum and maximum acceptable journey duration for a route.

    If the route is unknown, use simple general limits.
    """
    if route is None:
        return 5, 180

    base = route["base_duration"]

    minimum = max(5, int(base * 0.5))
    maximum = int(base * 2.5 + 20)

    return minimum, maximum


def flag_record_outlier(record):
    """
    Check one record for suspicious duration or delay.

    Outliers are not treated as invalid rows.
    They are flagged and excluded from analysis.
    """
    reasons = []

    route = find_route_config(record["route"])
    min_duration, max_duration = duration_limits_for_route(route)

    duration = record["duration_minutes"]
    delay = record["delay_minutes"]

    if duration < min_duration or duration > max_duration:
        reasons.append(
            f"duration {duration} min outside {min_duration}-{max_duration} min"
        )

    if delay < MIN_DELAY_MINUTES or delay > MAX_DELAY_MINUTES:
        reasons.append(
            f"delay {delay} min outside "
            f"{MIN_DELAY_MINUTES}-{MAX_DELAY_MINUTES} min"
        )

    record["is_outlier"] = bool(reasons)
    record["outlier_reason"] = "; ".join(reasons)

    return record


def clamp(value, minimum, maximum):
    """Keep a value inside a range."""
    return max(minimum, min(maximum, value))


# -----------------------------
# Simulated data generation
# -----------------------------

def congestion_factor(hour):
    """Estimate traffic level based on hour."""
    if hour in (7, 8, 17, 18):
        return 1.8
    if hour in (6, 9, 16, 19):
        return 1.35
    if hour in (10, 11, 12, 13, 14, 15, 20):
        return 1.1
    return 0.8


def generate_simulated_data(number_of_records, filename=CSV_FILE, seed=RANDOM_SEED):
    """
    Generate more realistic fictional bus journey records.

    These records are not real transportation statistics.
    """
    rng = random.Random(seed)

    print("\nGenerating FICTIONAL SIMULATED DATA only.")
    print("Do not treat these results as real transportation statistics.")
    print(f"Random seed used: {seed}")

    rows = []
    outlier_adjustments = 0

    hours = list(HOUR_WEIGHTS.keys())
    hour_weights = list(HOUR_WEIGHTS.values())
    route_weights = [route["weight"] for route in ROUTES]

    for _ in range(number_of_records):
        route = rng.choices(ROUTES, weights=route_weights, k=1)[0]
        hour = rng.choices(hours, weights=hour_weights, k=1)[0]

        day = rng.randint(1, 28)

        # Fixed datetime call #1:
        # date() uses year, month, day.
        # Old version used datetime(2024, day, 1), which treated day as month.
        is_weekday = date(2024, 1, day).weekday() < 5

        minute = rng.randrange(0, 60, 5)

        # Fixed datetime call #2:
        # datetime() uses year, month, day, hour, minute.
        # Old version used datetime(2024, day, hour, minute), which was wrong.
        departure = datetime(2024, 1, day, hour, minute)

        traffic = congestion_factor(hour)

        weather_factor = rng.choice([
            1.00,
            1.00,
            1.00,
            1.08,
            1.15
        ])

        scheduled_duration = (
            route["base_duration"]
            + int(round((traffic - 1) * 6))
            + rng.randint(-2, 3)
        )

        scheduled_duration = max(8, scheduled_duration)

        # Outlier check for generated duration.
        min_duration, max_duration = duration_limits_for_route(route)

        if scheduled_duration < min_duration or scheduled_duration > max_duration:
            scheduled_duration = clamp(
                scheduled_duration,
                min_duration,
                max_duration
            )
            outlier_adjustments += 1

        passenger_hour_factor = 0.65 + HOUR_WEIGHTS[hour] * 0.20
        weekday_factor = 1.0 if is_weekday else 0.78

        passengers = (
            route["base_passengers"]
            * passenger_hour_factor
            * weekday_factor
            * rng.uniform(0.75, 1.20)
        )

        passengers = max(1, min(120, round(passengers)))

        delay_risk = route["delay_risk"] * traffic * weather_factor

        if not is_weekday:
            delay_risk *= 0.85

        delay_risk = min(0.85, delay_risk)

        if rng.random() < delay_risk:
            delay = rng.randint(5, 12)
            delay += int(route["extra_delay"] * rng.randint(0, 5))

            if rng.random() < 0.15:
                delay += rng.randint(10, 25)
        else:
            delay = rng.randint(-2, 4)

        # Outlier check for generated delay.
        if delay < MIN_DELAY_MINUTES or delay > MAX_DELAY_MINUTES:
            delay = clamp(delay, MIN_DELAY_MINUTES, MAX_DELAY_MINUTES)
            outlier_adjustments += 1

        scheduled_arrival = departure + timedelta(minutes=scheduled_duration)
        actual_arrival = scheduled_arrival + timedelta(minutes=delay)

        rows.append({
            "Bus ID": rng.choice(route["bus_ids"]),
            "Route": route["name"],
            "Departure Time": format_datetime(departure),
            "Arrival Time": format_datetime(actual_arrival),
            "Passenger Count": passengers,
            "Scheduled Arrival": format_datetime(scheduled_arrival),
            "Actual Arrival": format_datetime(actual_arrival)
        })

    rows.sort(key=lambda row: row["Departure Time"])

    try:
        with open(filename, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)

        with open(NOTICE_FILE, "w", encoding="utf-8") as file:
            file.write("SIMULATED DATA NOTICE\n")
            file.write("=====================\n\n")
            file.write(
                f"The file '{os.path.basename(filename)}' contains fictional data.\n"
            )
            file.write(
                "It was generated for learning and testing purposes only.\n"
            )
            file.write(
                "It does not represent real buses, real routes, "
                "or real passenger statistics.\n\n"
            )
            file.write(f"Random seed used: {seed}\n")
            file.write(
                "Bus IDs are route-specific. Each route uses its own bus pool.\n"
            )
            file.write(
                "Generated duration and delay values are checked for "
                "simple outliers.\n\n"
            )
            file.write("Column meanings used:\n")
            file.write("- Departure Time: actual departure time.\n")
            file.write("- Arrival Time: actual arrival time.\n")
            file.write("- Scheduled Arrival: timetable arrival time.\n")
            file.write("- Actual Arrival: actual arrival time.\n")
            file.write(
                "- In generated data, Arrival Time and Actual Arrival match.\n"
            )

        print(f"Created {number_of_records} fictional records in: {filename}")
        print(f"Created notice file: {NOTICE_FILE}")

        if outlier_adjustments:
            print(
                f"Outlier check adjusted {outlier_adjustments} "
                f"generated value(s)."
            )

    except OSError as error:
        print(f"Could not write files. Error: {error}")


# -----------------------------
# Loading and cleaning data
# -----------------------------

def load_records(filename):
    """
    Load and clean records from CSV.

    Invalid rows are skipped instead of crashing the program.
    """
    if not os.path.exists(filename):
        print(f"CSV file not found: {filename}")
        return []

    records = []
    errors = []

    try:
        with open(filename, "r", newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)

            if not reader.fieldnames:
                print("CSV file is empty.")
                return []

            reader.fieldnames = [name.strip() for name in reader.fieldnames]

            missing_columns = [
                field for field in FIELDNAMES
                if field not in reader.fieldnames
            ]

            if missing_columns:
                print("CSV is missing required columns:")
                print(" - " + ", ".join(missing_columns))
                return []

            for line_number, row in enumerate(reader, start=2):
                try:
                    route = (row.get("Route") or "").strip()
                    if not route:
                        raise ValueError("missing Route")

                    bus_id = (row.get("Bus ID") or "").strip()
                    if not bus_id:
                        bus_id = f"UNKNOWN-{line_number}"

                    passengers = int((row.get("Passenger Count") or "").strip())

                    if passengers < 0:
                        raise ValueError("Passenger Count cannot be negative")

                    departure = parse_datetime(row.get("Departure Time"))
                    arrival = parse_datetime(row.get("Arrival Time"))
                    scheduled = parse_datetime(row.get("Scheduled Arrival"))
                    actual = parse_datetime(row.get("Actual Arrival"))

                    arrival = roll_forward(arrival, departure)
                    scheduled = roll_forward(scheduled, departure)
                    actual = roll_forward(actual, departure)

                    duration = int((arrival - departure).total_seconds() // 60)
                    delay = int((actual - scheduled).total_seconds() // 60)

                    if duration <= 0:
                        raise ValueError(
                            "journey duration must be greater than 0 minutes"
                        )

                    if duration > MAX_JOURNEY_MINUTES:
                        raise ValueError(
                            "journey duration is longer than 24 hours"
                        )

                    if abs(delay) > MAX_JOURNEY_MINUTES:
                        raise ValueError("delay value is too large")

                    record = {
                        "bus_id": bus_id,
                        "route": route,
                        "departure": departure,
                        "arrival": arrival,
                        "scheduled": scheduled,
                        "actual": actual,
                        "passengers": passengers,
                        "duration_minutes": duration,
                        "delay_minutes": delay
                    }

                    flag_record_outlier(record)
                    records.append(record)

                except (ValueError, TypeError) as error:
                    errors.append(f"Line {line_number}: {error}")

    except OSError as error:
        print(f"Could not read CSV file. Error: {error}")
        return []

    if errors:
        print(f"Skipped {len(errors)} invalid row(s).")

        for error in errors[:5]:
            print(" -", error)

        if len(errors) > 5:
            print(f" - ... and {len(errors) - 5} more error(s)")

    outlier_count = sum(1 for record in records if record["is_outlier"])

    if outlier_count:
        print(f"Flagged {outlier_count} possible outlier record(s).")
        print("They will be excluded from the analysis.")

    return records


def data_label_for_file(filename):
    """Create a clear label for reports and exports."""
    name = os.path.basename(filename).lower()

    if "simulated" in name or "fiction" in name:
        return SIMULATED_LABEL

    return "USER-PROVIDED DATA - check your source before sharing results"


# -----------------------------
# Analysis functions
# -----------------------------

def aggregate_by_route(records):
    """Calculate combined statistics for each route."""
    summary = {}

    for record in records:
        route = record["route"]

        if route not in summary:
            summary[route] = {
                "route": route,
                "journeys": 0,
                "passengers": 0,
                "duration_total": 0,
                "delay_total": 0,
                "on_time": 0
            }

        item = summary[route]
        item["journeys"] += 1
        item["passengers"] += record["passengers"]
        item["duration_total"] += record["duration_minutes"]
        item["delay_total"] += record["delay_minutes"]

        if record["delay_minutes"] <= ON_TIME_LIMIT:
            item["on_time"] += 1

    for item in summary.values():
        item["avg_passengers"] = item["passengers"] / item["journeys"]
        item["avg_duration"] = item["duration_total"] / item["journeys"]
        item["avg_delay"] = item["delay_total"] / item["journeys"]
        item["on_time_percent"] = item["on_time"] * 100 / item["journeys"]

    return summary


def sort_routes_by_demand(route_summary):
    return sorted(
        route_summary.values(),
        key=lambda item: (-item["passengers"], item["route"])
    )


def sort_routes_by_duration(route_summary):
    return sorted(
        route_summary.values(),
        key=lambda item: (-item["avg_duration"], item["route"])
    )


def sort_routes_by_delay(route_summary):
    return sorted(
        route_summary.values(),
        key=lambda item: (-item["avg_delay"], item["route"])
    )


def hourly_demand_rows(records):
    """Group passenger demand by departure hour."""
    grouped = defaultdict(lambda: {"journeys": 0, "passengers": 0})

    for record in records:
        hour = record["departure"].hour
        grouped[hour]["journeys"] += 1
        grouped[hour]["passengers"] += record["passengers"]

    result = []

    for hour in sorted(grouped):
        item = grouped[hour]
        result.append({
            "hour": hour,
            "journeys": item["journeys"],
            "passengers": item["passengers"],
            "avg_passengers": item["passengers"] / item["journeys"]
        })

    return result


def hourly_delay_rows(records):
    """Group delay statistics by departure hour."""
    grouped = defaultdict(lambda: {
        "journeys": 0,
        "delay_total": 0,
        "on_time": 0
    })

    for record in records:
        hour = record["departure"].hour
        grouped[hour]["journeys"] += 1
        grouped[hour]["delay_total"] += record["delay_minutes"]

        if record["delay_minutes"] <= ON_TIME_LIMIT:
            grouped[hour]["on_time"] += 1

    result = []

    for hour in sorted(grouped):
        item = grouped[hour]
        result.append({
            "hour": hour,
            "journeys": item["journeys"],
            "avg_delay": item["delay_total"] / item["journeys"],
            "on_time_percent": item["on_time"] * 100 / item["journeys"]
        })

    return result


def calculate_overall_stats(records):
    """Calculate overall numbers used in the report."""
    if not records:
        return None

    total_passengers = sum(record["passengers"] for record in records)
    avg_passengers = mean(record["passengers"] for record in records)

    average_duration = mean(
        record["duration_minutes"] for record in records
    )

    shortest = min(
        records,
        key=lambda record: (
            record["duration_minutes"],
            record["departure"],
            record["bus_id"]
        )
    )

    longest = max(
        records,
        key=lambda record: (
            record["duration_minutes"],
            record["departure"],
            record["bus_id"]
        )
    )

    delays = [record["delay_minutes"] for record in records]
    average_delay = mean(delays)

    on_time_count = sum(
        1 for delay in delays
        if delay <= ON_TIME_LIMIT
    )

    on_time_percent = on_time_count * 100 / len(delays)

    return {
        "total_passengers": total_passengers,
        "avg_passengers": avg_passengers,
        "average_duration": average_duration,
        "shortest": shortest,
        "longest": longest,
        "average_delay": average_delay,
        "on_time_count": on_time_count,
        "on_time_percent": on_time_percent
    }


# -----------------------------
# Report generation
# -----------------------------

def build_report_lines(analysis):
    """Build the full report as a list of text lines."""
    records = analysis["records"]
    loaded_records = analysis.get("loaded_records", records)
    outliers = analysis.get("outliers", [])
    label = analysis["label"]

    lines = []

    lines.append("PUBLIC TRANSPORT DATA ANALYSIS REPORT")
    lines.append("=" * 60)
    lines.append(f"Data label: {label}")
    lines.append(f"Valid records loaded: {len(loaded_records)}")
    lines.append(f"Outlier records excluded: {len(outliers)}")
    lines.append(f"Records analyzed: {len(records)}")

    if "SIMULATED" in label.upper():
        lines.append("NOTICE: This report uses fictional simulated data only.")

    lines.append("")
    lines.append("COLUMN MEANINGS USED")
    lines.append("-" * 60)
    lines.append("- Departure Time: actual departure time.")
    lines.append("- Arrival Time: actual arrival time.")
    lines.append("- Scheduled Arrival: timetable arrival time.")
    lines.append("- Actual Arrival: actual arrival time.")
    lines.append("- Journey duration uses Arrival Time - Departure Time.")
    lines.append("- Delay uses Actual Arrival - Scheduled Arrival.")
    lines.append("- In generated data, Arrival Time and Actual Arrival match.")

    if not records:
        lines.append("")

        if loaded_records:
            lines.append(
                "All loaded records were flagged as outliers, "
                "so there is nothing to analyze."
            )
        else:
            lines.append("No valid records to analyze.")

        return lines

    overall = analysis["overall"]
    route_stats = analysis["route_stats"]
    hourly_stats = analysis["hourly_stats"]
    duration_by_route = analysis["duration_stats"]
    delay_stats = analysis["delay_stats"]

    busiest_route = route_stats[0]
    least_busy_route = route_stats[-1]

    peak_hour = max(
        hourly_stats,
        key=lambda item: (item["passengers"], -item["hour"])
    )

    # 1. Passenger demand
    lines.append("")
    lines.append("1. PASSENGER DEMAND")
    lines.append("-" * 60)
    lines.append(
        f"Total passengers transported: {overall['total_passengers']}"
    )
    lines.append(
        f"Average passengers per journey: {overall['avg_passengers']:.2f}"
    )
    lines.append(
        f"Busiest route: {busiest_route['route']} "
        f"with {busiest_route['passengers']} passengers"
    )
    lines.append(
        f"Least busy route: {least_busy_route['route']} "
        f"with {least_busy_route['passengers']} passengers"
    )

    # 2. Route popularity
    lines.append("")
    lines.append("2. ROUTE POPULARITY / RANKING")
    lines.append("-" * 60)

    route_table = []

    for rank, item in enumerate(route_stats, start=1):
        route_table.append([
            rank,
            item["route"],
            item["journeys"],
            item["passengers"],
            f"{item['avg_passengers']:.2f}"
        ])

    lines.append(make_table(
        ["Rank", "Route", "Journeys", "Total Passengers", "Avg/Journey"],
        route_table
    ))

    # 3. Peak hour
    lines.append("")
    lines.append("3. PEAK-HOUR ANALYSIS")
    lines.append("-" * 60)
    lines.append(
        f"Busiest departure hour: "
        f"{peak_hour['hour']:02d}:00-{peak_hour['hour']:02d}:59 "
        f"with {peak_hour['passengers']} passengers"
    )

    hourly_table = []

    for item in hourly_stats:
        hourly_table.append([
            f"{item['hour']:02d}:00-{item['hour']:02d}:59",
            item["journeys"],
            item["passengers"],
            f"{item['avg_passengers']:.2f}"
        ])

    lines.append(make_table(
        ["Hour", "Journeys", "Passengers", "Avg/Journey"],
        hourly_table
    ))

    # 4. Journey duration
    lines.append("")
    lines.append("4. JOURNEY DURATION ANALYSIS")
    lines.append("-" * 60)
    lines.append(
        f"Average journey duration: {overall['average_duration']:.2f} minutes"
    )

    shortest = overall["shortest"]
    longest = overall["longest"]

    lines.append(
        f"Shortest journey: {shortest['bus_id']} on {shortest['route']} "
        f"({shortest['duration_minutes']} minutes)"
    )

    lines.append(
        f"Longest journey: {longest['bus_id']} on {longest['route']} "
        f"({longest['duration_minutes']} minutes)"
    )

    lines.append("")
    lines.append("Average journey duration by route:")
    lines.append(make_table(
        ["Route", "Journeys", "Avg Duration (min)"],
        [
            [
                item["route"],
                item["journeys"],
                f"{item['avg_duration']:.2f}"
            ]
            for item in duration_by_route
        ]
    ))

    # 5. Delay analysis
    lines.append("")
    lines.append("5. DELAY ANALYSIS")
    lines.append("-" * 60)
    lines.append(f"On-time rule: delay <= {ON_TIME_LIMIT} minutes")
    lines.append("Negative delay means the bus arrived earlier than scheduled.")
    lines.append(
        f"Average arrival delay: {overall['average_delay']:+.2f} minutes"
    )
    lines.append(
        f"On-time journeys: {overall['on_time_count']} / {len(records)}"
    )
    lines.append(
        f"On-time percentage: {overall['on_time_percent']:.1f}%"
    )

    lines.append("")
    lines.append("Most delayed routes:")
    lines.append(make_table(
        ["Route", "Avg Delay (min)", "On-time %"],
        [
            [
                item["route"],
                f"{item['avg_delay']:+.2f}",
                f"{item['on_time_percent']:.1f}%"
            ]
            for item in delay_stats
        ]
    ))

    return lines


# -----------------------------
# Caching
# -----------------------------

def file_signature(filename):
    """Create a signature that changes when the CSV file changes."""
    if not os.path.exists(filename):
        return ("missing", os.path.abspath(filename))

    stat = os.stat(filename)

    return (
        "file",
        os.path.abspath(filename),
        stat.st_size,
        stat.st_mtime_ns
    )


class AnalysisCache:
    """
    Store analysis results so repeated menu actions do not reload CSV every time.

    Empty results are NOT cached.
    """

    def __init__(self):
        self.signature = None
        self.analysis = None

    def clear(self):
        self.signature = None
        self.analysis = None

    def get(self, filename):
        current_signature = file_signature(filename)

        if self.analysis is not None and self.signature == current_signature:
            print("Using cached analysis results.")
            return self.analysis

        print("Analyzing CSV file...")
        analysis = build_analysis(filename)

        # Stop caching empty results.
        if analysis["records"]:
            self.analysis = analysis
            self.signature = current_signature
        else:
            self.clear()

        return analysis


def build_analysis(filename):
    """Load data and calculate all analysis results once."""
    loaded_records = load_records(filename)

    outliers = [
        record for record in loaded_records
        if record["is_outlier"]
    ]

    records = [
        record for record in loaded_records
        if not record["is_outlier"]
    ]

    label = data_label_for_file(filename)
    route_summary = aggregate_by_route(records)

    analysis = {
        "filename": filename,
        "loaded_records": loaded_records,
        "records": records,
        "outliers": outliers,
        "label": label,
        "route_summary": route_summary,
        "route_stats": sort_routes_by_demand(route_summary),
        "hourly_stats": hourly_demand_rows(records),
        "hourly_delay_stats": hourly_delay_rows(records),
        "duration_stats": sort_routes_by_duration(route_summary),
        "delay_stats": sort_routes_by_delay(route_summary),
        "overall": calculate_overall_stats(records)
    }

    analysis["report_lines"] = build_report_lines(analysis)

    return analysis


# -----------------------------
# Export helpers
# -----------------------------

def write_csv_report(filename, headers, rows, label):
    """
    Export a CSV report.

    Every exported CSV gets a Data Label column so simulated data is clearly marked.
    """
    try:
        with open(filename, "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)

            writer.writerow(["Data Label"] + list(headers))

            for row in rows:
                writer.writerow([label] + list(row))

        return True

    except OSError as error:
        print(f"Could not write {filename}. Error: {error}")
        return False


def export_reports(analysis):
    """Export all analytical results to TXT and CSV files."""
    records = analysis["records"]
    label = analysis["label"]

    if not records:
        print("No valid non-outlier records to export.")
        return

    prefix = "simulated_" if "SIMULATED" in label.upper() else ""

    summary_file = prefix + "summary_report.txt"
    route_file = prefix + "route_demand_report.csv"
    hourly_file = prefix + "hourly_demand_report.csv"
    duration_file = prefix + "route_duration_report.csv"
    delay_file = prefix + "route_delay_report.csv"
    hourly_delay_file = prefix + "hourly_delay_report.csv"
    outlier_file = prefix + "outlier_report.csv"

    created = []

    try:
        with open(summary_file, "w", encoding="utf-8") as file:
            file.write("\n".join(analysis["report_lines"]))
            file.write("\n")

        created.append(summary_file)

    except OSError as error:
        print(f"Could not write {summary_file}. Error: {error}")

    route_rows = []

    for rank, item in enumerate(analysis["route_stats"], start=1):
        route_rows.append([
            rank,
            item["route"],
            item["journeys"],
            item["passengers"],
            f"{item['avg_passengers']:.2f}"
        ])

    if write_csv_report(
        route_file,
        [
            "Rank",
            "Route",
            "Journeys",
            "Total Passengers",
            "Avg Passengers per Journey"
        ],
        route_rows,
        label
    ):
        created.append(route_file)

    hourly_rows = []

    for item in analysis["hourly_stats"]:
        hourly_rows.append([
            f"{item['hour']:02d}:00-{item['hour']:02d}:59",
            item["journeys"],
            item["passengers"],
            f"{item['avg_passengers']:.2f}"
        ])

    if write_csv_report(
        hourly_file,
        [
            "Hour",
            "Journeys",
            "Total Passengers",
            "Avg Passengers per Journey"
        ],
        hourly_rows,
        label
    ):
        created.append(hourly_file)

    duration_rows = []

    for item in analysis["duration_stats"]:
        duration_rows.append([
            item["route"],
            item["journeys"],
            f"{item['avg_duration']:.2f}"
        ])

    if write_csv_report(
        duration_file,
        [
            "Route",
            "Journeys",
            "Avg Duration Minutes"
        ],
        duration_rows,
        label
    ):
        created.append(duration_file)

    delay_rows = []

    for item in analysis["delay_stats"]:
        delay_rows.append([
            item["route"],
            item["journeys"],
            f"{item['avg_delay']:.2f}",
            f"{item['on_time_percent']:.1f}"
        ])

    if write_csv_report(
        delay_file,
        [
            "Route",
            "Journeys",
            "Avg Delay Minutes",
            "On-time Percent"
        ],
        delay_rows,
        label
    ):
        created.append(delay_file)

    # Renamed to avoid shadowing the function hourly_delay_rows().
    hourly_delay_export_rows = []

    for item in analysis["hourly_delay_stats"]:
        hourly_delay_export_rows.append([
            f"{item['hour']:02d}:00-{item['hour']:02d}:59",
            item["journeys"],
            f"{item['avg_delay']:.2f}",
            f"{item['on_time_percent']:.1f}"
        ])

    if write_csv_report(
        hourly_delay_file,
        [
            "Hour",
            "Journeys",
            "Avg Delay Minutes",
            "On-time Percent"
        ],
        hourly_delay_export_rows,
        label
    ):
        created.append(hourly_delay_file)

    if analysis["outliers"]:
        outlier_rows = []

        for item in analysis["outliers"]:
            outlier_rows.append([
                item["bus_id"],
                item["route"],
                format_datetime(item["departure"]),
                item["duration_minutes"],
                item["delay_minutes"],
                item["outlier_reason"]
            ])

        if write_csv_report(
            outlier_file,
            [
                "Bus ID",
                "Route",
                "Departure Time",
                "Duration Minutes",
                "Delay Minutes",
                "Outlier Reason"
            ],
            outlier_rows,
            label
        ):
            created.append(outlier_file)

    if created:
        print("\nReports exported:")

        for name in created:
            print(" -", name)


# -----------------------------
# Charts
# -----------------------------

def generate_charts(analysis):
    """Generate PNG charts using matplotlib."""
    records = analysis["records"]

    if not records:
        print("No valid non-outlier records for charts.")
        return

    if plt is None:
        print("Matplotlib is not installed.")
        print("Install it with: pip install matplotlib")
        return

    label = analysis["label"]
    chart_label = (
        "SIMULATED FICTIONAL DATA - "
        if "SIMULATED" in label.upper()
        else ""
    )

    # 1. Route popularity bar chart
    route_stats = analysis["route_stats"]

    plt.figure(figsize=(10, 6))
    plt.bar(
        [item["route"] for item in route_stats],
        [item["passengers"] for item in route_stats],
        color="steelblue"
    )
    plt.title(f"{chart_label}Route Popularity by Passenger Count")
    plt.xlabel("Route")
    plt.ylabel("Total passengers")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    plt.savefig("chart_route_popularity.png", dpi=120)
    plt.close()

    # 2. Hourly passenger demand line chart
    hourly_stats = analysis["hourly_stats"]

    plt.figure(figsize=(10, 6))
    plt.plot(
        [item["hour"] for item in hourly_stats],
        [item["passengers"] for item in hourly_stats],
        marker="o",
        color="darkorange"
    )
    plt.title(f"{chart_label}Hourly Passenger Demand")
    plt.xlabel("Hour of departure")
    plt.ylabel("Total passengers")
    plt.xticks([item["hour"] for item in hourly_stats])
    plt.grid(True, axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig("chart_hourly_demand.png", dpi=120)
    plt.close()

    # 3. Average journey duration by route
    duration_stats = analysis["duration_stats"]

    plt.figure(figsize=(10, 6))
    plt.bar(
        [item["route"] for item in duration_stats],
        [item["avg_duration"] for item in duration_stats],
        color="seagreen"
    )
    plt.title(f"{chart_label}Average Journey Duration by Route")
    plt.xlabel("Route")
    plt.ylabel("Average duration in minutes")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    plt.savefig("chart_route_duration.png", dpi=120)
    plt.close()

    # 4. Average delay by route
    delay_stats = analysis["delay_stats"]

    plt.figure(figsize=(10, 6))
    plt.bar(
        [item["route"] for item in delay_stats],
        [item["avg_delay"] for item in delay_stats],
        color="crimson"
    )
    plt.axhline(0, color="gray", linewidth=0.8)
    plt.title(f"{chart_label}Average Arrival Delay by Route")
    plt.xlabel("Route")
    plt.ylabel("Average delay in minutes")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    plt.savefig("chart_route_delay.png", dpi=120)
    plt.close()

    # 5. Average delay by hour
    hourly_delay_stats = analysis["hourly_delay_stats"]

    plt.figure(figsize=(10, 6))
    plt.plot(
        [item["hour"] for item in hourly_delay_stats],
        [item["avg_delay"] for item in hourly_delay_stats],
        marker="o",
        color="purple"
    )
    plt.axhline(0, color="gray", linewidth=0.8)
    plt.title(f"{chart_label}Hourly Average Arrival Delay")
    plt.xlabel("Hour of departure")
    plt.ylabel("Average delay in minutes")
    plt.xticks([item["hour"] for item in hourly_delay_stats])
    plt.grid(True, axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig("chart_hourly_delay.png", dpi=120)
    plt.close()

    print("\nCharts created:")
    print(" - chart_route_popularity.png")
    print(" - chart_hourly_demand.png")
    print(" - chart_route_duration.png")
    print(" - chart_route_delay.png")
    print(" - chart_hourly_delay.png")


# -----------------------------
# Menu
# -----------------------------

def show_menu():
    print()
    print("=" * 45)
    print("PUBLIC TRANSPORT DATA ANALYZER")
    print("=" * 45)
    print("1. Generate simulated CSV data")
    print("2. Show terminal analysis report")
    print("3. Generate charts")
    print("4. Export reports to TXT and CSV")
    print("5. Change CSV file path")
    print("6. Exit")


def main():
    current_file = CSV_FILE
    cache = AnalysisCache()

    print("Public Transport Data Analyzer")
    print("Generated data is fictional simulated data, not real statistics.")
    print(f"Default random seed: {RANDOM_SEED}")

    while True:
        try:
            show_menu()
            choice = safe_input("Choose 1 to 6: ")

            if choice == "1":
                number = ask_int(
                    "How many simulated records? 100-500: ",
                    100,
                    500
                )

                generate_simulated_data(
                    number,
                    CSV_FILE,
                    RANDOM_SEED
                )

                current_file = CSV_FILE
                cache.clear()

            elif choice == "2":
                analysis = cache.get(current_file)
                print()
                print("\n".join(analysis["report_lines"]))

            elif choice == "3":
                analysis = cache.get(current_file)
                generate_charts(analysis)

            elif choice == "4":
                analysis = cache.get(current_file)
                export_reports(analysis)

            elif choice == "5":
                path = safe_input("Enter CSV file path: ").strip().strip('"')

                if path:
                    current_file = path
                    cache.clear()

                    print(f"Current CSV file set to: {current_file}")

                    if not os.path.exists(current_file):
                        print("Warning: this file does not exist yet.")

                else:
                    print("CSV file path was not changed.")

            elif choice == "6":
                print("Goodbye!")
                break

            else:
                print("Please choose 1, 2, 3, 4, 5, or 6.")

        except KeyboardInterrupt:
            print("\nProgram closed.")
            break


if __name__ == "__main__":
    main()
