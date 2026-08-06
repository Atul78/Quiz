"""
Analytics APIs.

All three metrics are computed via MongoDB aggregation pipelines over the
`question_events` collection (the event-tracking log), then lightly
post-processed in Python for min-max normalization, which Mongo's
aggregation framework doesn't do natively in one pass.

--------------------------------------------------------------------------
1) Learning Velocity Index (LVI)
--------------------------------------------------------------------------
For each user we compute three raw signals from their events:
  - accuracy            = correct_attempts / total_attempts
  - avg_response_time   = mean(response_duration_ms)
  - consistency         = population stddev(response_duration_ms)
                           (lower stddev = more consistent)

Raw avg_response_time and consistency are cost signals (lower is better),
so we min-max normalize them across all users and invert:
  speed_score       = 1 - normalize(avg_response_time)
  consistency_score = 1 - normalize(consistency)

Final index (weights are tunable, documented as an assumption in README):
  LVI = 0.5 * accuracy + 0.3 * speed_score + 0.2 * consistency_score

Users are ranked descending by LVI.

--------------------------------------------------------------------------
2) Fatigue Analysis
--------------------------------------------------------------------------
Events are grouped by `question_index` (0-based position within the quiz)
into buckets of 5 (1-5, 6-10, 11-15, ...). For each bucket we compute
accuracy and average response time, either for a single user or
aggregated across all users, to see whether performance degrades as a
quiz progresses.

--------------------------------------------------------------------------
3) Question Difficulty Index (QDI)
--------------------------------------------------------------------------
For each question we compute:
  - total_attempts
  - accuracy_percentage
  - avg_response_time

Difficulty is inversely related to accuracy and directly related to
response time, so after min-max normalizing avg_response_time across
questions:
  difficulty_score = 0.7 * (1 - accuracy) + 0.3 * normalize(avg_response_time)

Questions are ranked descending by difficulty_score (hardest first).
"""

from fastapi import APIRouter, HTTPException, Query
from bson import ObjectId

from app.db.connection import events_col, users_col, questions_col

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _normalize(values):
    """Min-max normalize a list of numbers to [0, 1]. Flat lists map to 0."""
    if not values:
        return []
    lo, hi = min(values), max(values)
    if hi == lo:
        return [0.0 for _ in values]
    return [(v - lo) / (hi - lo) for v in values]


@router.get("/learning-velocity")
async def learning_velocity_index():
    pipeline = [
        {
            "$group": {
                "_id": "$user_id",
                "total_attempts": {"$sum": 1},
                "correct_attempts": {"$sum": {"$cond": ["$is_correct", 1, 0]}},
                "avg_response_time": {"$avg": "$response_duration_ms"},
                "consistency": {"$stdDevPop": "$response_duration_ms"},
            }
        },
    ]
    rows = await events_col.aggregate(pipeline).to_list(length=10000)
    if not rows:
        return []

    avg_times = [r["avg_response_time"] or 0 for r in rows]
    consistencies = [r["consistency"] or 0 for r in rows]
    norm_times = _normalize(avg_times)
    norm_consistency = _normalize(consistencies)

    user_ids = [r["_id"] for r in rows]
    users = await users_col.find({"_id": {"$in": [ObjectId(u) for u in user_ids]}}).to_list(length=10000)
    user_map = {str(u["_id"]): u["name"] for u in users}

    results = []
    for r, nt, nc in zip(rows, norm_times, norm_consistency):
        accuracy = r["correct_attempts"] / r["total_attempts"] if r["total_attempts"] else 0
        speed_score = 1 - nt
        consistency_score = 1 - nc
        lvi = round(0.5 * accuracy + 0.3 * speed_score + 0.2 * consistency_score, 4)
        results.append(
            {
                "user_id": r["_id"],
                "user_name": user_map.get(r["_id"], "Unknown"),
                "total_attempts": r["total_attempts"],
                "accuracy": round(accuracy, 4),
                "avg_response_time_ms": round(r["avg_response_time"] or 0, 2),
                "consistency_score": round(r["consistency"] or 0, 2),
                "learning_velocity_index": lvi,
            }
        )

    results.sort(key=lambda x: x["learning_velocity_index"], reverse=True)
    for i, r in enumerate(results, start=1):
        r["rank"] = i
    return results


@router.get("/fatigue/{user_id}")
async def fatigue_analysis(user_id: str, bucket_size: int = Query(default=5, ge=1, le=20)):
    pipeline = [
        {"$match": {"user_id": user_id}},
        {
            "$addFields": {
                "bucket": {
                    "$floor": {"$divide": ["$question_index", bucket_size]}
                }
            }
        },
        {
            "$group": {
                "_id": "$bucket",
                "total_attempts": {"$sum": 1},
                "correct_attempts": {"$sum": {"$cond": ["$is_correct", 1, 0]}},
                "avg_response_time": {"$avg": "$response_duration_ms"},
            }
        },
        {"$sort": {"_id": 1}},
    ]
    rows = await events_col.aggregate(pipeline).to_list(length=1000)
    if not rows:
        raise HTTPException(status_code=404, detail="No events found for this user")

    buckets = []
    for r in rows:
        start = int(r["_id"]) * bucket_size + 1
        end = start + bucket_size - 1
        accuracy = r["correct_attempts"] / r["total_attempts"] if r["total_attempts"] else 0
        buckets.append(
            {
                "question_range": f"{start}-{end}",
                "total_attempts": r["total_attempts"],
                "accuracy": round(accuracy, 4),
                "avg_response_time_ms": round(r["avg_response_time"] or 0, 2),
            }
        )

    # simple trend signal: compare first vs last bucket
    trend = None
    if len(buckets) >= 2:
        first, last = buckets[0], buckets[-1]
        acc_delta = last["accuracy"] - first["accuracy"]
        time_delta = last["avg_response_time_ms"] - first["avg_response_time_ms"]
        trend = {
            "accuracy_change": round(acc_delta, 4),
            "response_time_change_ms": round(time_delta, 2),
            "shows_fatigue": bool(acc_delta < 0 and time_delta > 0),
        }

    return {"user_id": user_id, "bucket_size": bucket_size, "buckets": buckets, "trend": trend}


@router.get("/fatigue")
async def fatigue_analysis_all_users(bucket_size: int = Query(default=5, ge=1, le=20)):
    """Fatigue pattern aggregated across all users, useful for a cohort-level view."""
    pipeline = [
        {
            "$addFields": {
                "bucket": {"$floor": {"$divide": ["$question_index", bucket_size]}}
            }
        },
        {
            "$group": {
                "_id": "$bucket",
                "total_attempts": {"$sum": 1},
                "correct_attempts": {"$sum": {"$cond": ["$is_correct", 1, 0]}},
                "avg_response_time": {"$avg": "$response_duration_ms"},
            }
        },
        {"$sort": {"_id": 1}},
    ]
    rows = await events_col.aggregate(pipeline).to_list(length=1000)
    buckets = []
    for r in rows:
        start = int(r["_id"]) * bucket_size + 1
        end = start + bucket_size - 1
        accuracy = r["correct_attempts"] / r["total_attempts"] if r["total_attempts"] else 0
        buckets.append(
            {
                "question_range": f"{start}-{end}",
                "total_attempts": r["total_attempts"],
                "accuracy": round(accuracy, 4),
                "avg_response_time_ms": round(r["avg_response_time"] or 0, 2),
            }
        )
    return {"bucket_size": bucket_size, "buckets": buckets}


@router.get("/question-difficulty")
async def question_difficulty_index(limit: int = Query(default=500, ge=1, le=2000)):
    pipeline = [
        {
            "$group": {
                "_id": "$question_id",
                "total_attempts": {"$sum": 1},
                "correct_attempts": {"$sum": {"$cond": ["$is_correct", 1, 0]}},
                "avg_response_time": {"$avg": "$response_duration_ms"},
            }
        },
    ]
    rows = await events_col.aggregate(pipeline).to_list(length=10000)
    if not rows:
        return []

    avg_times = [r["avg_response_time"] or 0 for r in rows]
    norm_times = _normalize(avg_times)

    q_ids = [r["_id"] for r in rows]
    questions = await questions_col.find({"_id": {"$in": [ObjectId(q) for q in q_ids]}}).to_list(length=10000)
    q_map = {str(q["_id"]): q["text"] for q in questions}

    results = []
    for r, nt in zip(rows, norm_times):
        accuracy = r["correct_attempts"] / r["total_attempts"] if r["total_attempts"] else 0
        difficulty = round(0.7 * (1 - accuracy) + 0.3 * nt, 4)
        results.append(
            {
                "question_id": r["_id"],
                "question_text": q_map.get(r["_id"], ""),
                "total_attempts": r["total_attempts"],
                "accuracy_percentage": round(accuracy * 100, 2),
                "avg_response_time_ms": round(r["avg_response_time"] or 0, 2),
                "difficulty_score": difficulty,
            }
        )

    results.sort(key=lambda x: x["difficulty_score"], reverse=True)
    for i, r in enumerate(results, start=1):
        r["rank"] = i
    return results[:limit]
