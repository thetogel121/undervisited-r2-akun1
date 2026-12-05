import glob
import json
import math
import os
import statistics
import sys

BAR = 1.2
DECAY_HI = 0.65
G_GAIN = 50.0
G_MAX = 12.0
LAUNCH_PRIOR = 2.0
SLOPE_CAP = 0.30


def game_features(game):
    daily = game["daily_visits"] or [0]
    nonzero = [v for v in daily if v > 0]
    nz = len(nonzero)
    level = statistics.median(daily[-7:])
    last3 = sum(daily[-3:]) / 3.0
    peak = max(daily[-7:])
    decay = daily[-1] / peak if peak > 0 else 0.0
    required = (100000 - game["visits"]) / 30.0
    slope = 0.0
    if nz >= 10:
        recent = statistics.median(nonzero[-7:])
        if nz >= 14:
            earlier = statistics.median(nonzero[-14:-7])
        else:
            earlier = statistics.median(nonzero[:-7])
        if earlier > 0 and recent > 0:
            slope = math.log(recent / earlier) / 7.0
    shape = 0.0
    if nz >= 3:
        shape = (sum(nonzero[-3:]) / 3.0) / (sum(nonzero) / nz)
    return {
        "nz": nz,
        "slope": slope,
        "level": level,
        "last3": last3,
        "decay": decay,
        "fav": game["favorites"] / max(1, game["visits"]),
        "sess": game["avg_session_min"],
        "age": game["days_since_release"],
        "required": required,
        "shape": shape,
    }


def game_score(f):
    if f["required"] <= 0:
        return -1.0
    favf = min(max((f["fav"] / 0.05) ** 0.25, 0.7), 1.25)
    sessf = min(max((f["sess"] / 13.0) ** 0.25, 0.7), 1.25)
    dec = f["decay"] / DECAY_HI
    decayf = max(0.05, min(1.0, dec * dec))
    if f["nz"] >= 10 and f["age"] > 7:
        s = min(max(f["slope"], 0.0), SLOPE_CAP)
        growth = 1.0 + min(s * G_GAIN, G_MAX - 1.0)
        return (f["level"] * growth / f["required"]) * decayf * favf * sessf
    shapef = min(max(f["shape"], 0.6), 1.6)
    return (f["last3"] / f["required"]) * LAUNCH_PRIOR * shapef * decayf * favf * sessf


def week_is_dead(games):
    if not games:
        return True
    n = len(games[0]["daily_visits"])
    totals = [0] * n
    for game in games:
        daily = game["daily_visits"]
        for t in range(n):
            totals[t] += daily[t]
    half = n // 2
    drift = (sum(totals[half:]) + 1) / (sum(totals[:half]) + 1)
    growths = []
    for game in games:
        if game["visits"] < 25000:
            daily = game["daily_visits"]
            h = len(daily) // 2
            growths.append((sum(daily[h:]) + 5) / (sum(daily[:h]) + 5))
    if not growths:
        return True
    return drift < 1.07 and statistics.median(growths) < 1.02


def rank_games(snapshot):
    games = snapshot["games"]
    if week_is_dead(games):
        return []
    eligible = [g for g in games if g["visits"] < 25000]
    if len(eligible) == 1:
        only = eligible[0]
        if game_score(game_features(only)) > 0:
            return [only["id"]]
        return []
    scored = []
    for game in eligible:
        scored.append((game_score(game_features(game)), game["id"]))
    scored.sort(reverse=True)
    picks = []
    for score, gid in scored:
        if score >= BAR and len(picks) < 10:
            picks.append(gid)
    return picks


def process(in_path, out_path):
    with open(in_path, "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    answer = {"ranked": rank_games(snapshot)}
    parent = os.path.dirname(out_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(answer, fh)
        fh.write("\n")


def main(argv):
    inputs = []
    if len(argv) > 1:
        inputs.append(argv[1])
    else:
        inputs.extend(sorted(glob.glob("/input/*.in")))
    if not inputs:
        data = sys.stdin.read()
        if data.strip():
            snapshot = json.loads(data)
            json.dump({"ranked": rank_games(snapshot)}, sys.stdout)
            sys.stdout.write("\n")
        return 0
    for in_path in inputs:
        name = os.path.basename(in_path)
        stem = name[:-3] if name.endswith(".in") else name
        if len(argv) > 2 and len(inputs) == 1:
            out_path = argv[2]
        else:
            out_path = os.path.join("/output", stem + ".out")
        process(in_path, out_path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
# composite drift radar — end
