from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from bson import ObjectId
from pymongo import MongoClient, ReturnDocument

from app.core.models import ActivityEvent, ExtractionResult


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(value: datetime | str | None) -> datetime:
    if value is None:
        return _now()
    if isinstance(value, str):
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return _ensure_utc(parsed)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _oid(value: str | ObjectId) -> ObjectId:
    return value if isinstance(value, ObjectId) else ObjectId(value)


def _serialize(doc: dict[str, Any]) -> dict[str, Any]:
    out = dict(doc)
    if "_id" in out:
        out["id"] = str(out.pop("_id"))
    for key, val in list(out.items()):
        if isinstance(val, ObjectId):
            out[key] = str(val)
        elif isinstance(val, datetime):
            out[key] = val.isoformat()
    return out


class MongoMemoryStore:
    _slack_indexes_cleaned = False

    def __init__(self, uri: str):
        self._client = MongoClient(uri)
        self._db = self._client.get_default_database()

    def _users(self):
        return self._db["users"]

    def _teams(self):
        return self._db["teams"]

    def _projects(self):
        return self._db["projects"]

    def _updates(self):
        return self._db["work_updates"]

    def _tasks(self):
        return self._db["tasks"]

    def _blockers(self):
        return self._db["blockers"]

    def _dependencies(self):
        return self._db["dependencies"]

    def _graph(self):
        return self._db["company_graph"]

    def _activity(self):
        return self._db["activity"]

    def _findings(self):
        return self._db["findings"]

    def _conversations(self):
        return self._db["pod_conversations"]

    def _agent_memories(self):
        return self._db["agent_memories"]

    def _channel_events(self):
        return self._db["channel_events"]

    def _routing_traces(self):
        return self._db["routing_traces"]

    def get_user(self, user_id: str) -> dict[str, Any] | None:
        doc = self._users().find_one({"_id": _oid(user_id)})
        return _serialize(doc) if doc else None

    def get_user_by_slack_id(self, slack_user_id: str) -> dict[str, Any] | None:
        doc = self._users().find_one({"slack_user_id": slack_user_id})
        return _serialize(doc) if doc else None

    def list_users(self) -> list[dict[str, Any]]:
        return [_serialize(u) for u in self._users().find()]

    def list_projects(self) -> list[dict[str, Any]]:
        return [_serialize(p) for p in self._projects().find()]

    def _resolve_user_by_name(self, name: str | None) -> ObjectId | None:
        if not name:
            return None
        doc = self._users().find_one({"name": {"$regex": f"^{name}$", "$options": "i"}})
        return doc["_id"] if doc else None

    def _resolve_project_by_name(self, name: str | None) -> ObjectId | None:
        if not name:
            return None
        doc = self._projects().find_one({"name": {"$regex": name, "$options": "i"}})
        return doc["_id"] if doc else None

    def _resolve_blockers_for_completion(
        self,
        owner_id: ObjectId,
        project_id: ObjectId | None,
        task_title: str,
        now: datetime,
    ) -> int:
        """Resolve open blockers when a task is marked done (e.g. Sara finished specs)."""
        query: dict[str, Any] = {
            "status": "open",
            "$or": [
                {"blocking_user_id": owner_id},
                {"blocked_user_id": owner_id},
            ],
        }
        if project_id:
            query["project_id"] = project_id
        result = self._blockers().update_many(
            query,
            {"$set": {"status": "resolved", "updated_at": now, "resolved_at": now}},
        )
        return result.modified_count

    def create_work_update(self, doc: dict[str, Any]) -> str:
        now = _now()
        payload = {
            **doc,
            "user_id": _oid(doc["user_id"]),
            "status": "received",
            "created_at": now,
            "updated_at": now,
        }
        result = self._updates().insert_one(payload)
        return str(result.inserted_id)

    def _completion_signals(self, raw_text: str) -> bool:
        lower = raw_text.lower()
        return any(
            s in lower
            for s in (
                "finished",
                "completed",
                "done with",
                "shipped",
                "just finished",
                "wrapped up",
                "finalized",
            )
        )

    def save_extraction(
        self,
        update_id: str,
        user_id: str,
        project_id: str | None,
        extraction: ExtractionResult,
        raw_text: str = "",
    ) -> dict[str, int]:
        now = _now()
        uid = _oid(user_id)
        counts = {
            "tasks": 0,
            "tasks_updated": 0,
            "blockers": 0,
            "blockers_resolved": 0,
            "dependencies": 0,
            "graph_edges": 0,
        }

        inferred_project = project_id or None
        if not inferred_project and extraction.tasks:
            inferred_project = self._resolve_project_by_name(extraction.tasks[0].project)
        inferred_project_id = str(inferred_project) if inferred_project else None
        if isinstance(inferred_project, ObjectId):
            inferred_project_id = str(inferred_project)

        self._updates().update_one(
            {"_id": _oid(update_id)},
            {
                "$set": {
                    "extracted_summary": extraction.summary,
                    "status": "processed",
                    "project_id": _oid(inferred_project_id) if inferred_project_id else None,
                    "updated_at": now,
                }
            },
        )

        completion = self._completion_signals(raw_text)
        task_ids: dict[str, ObjectId] = {}
        for task in extraction.tasks:
            status = "done" if completion else task.status
            pid = self._resolve_project_by_name(task.project) or (
                _oid(inferred_project_id) if inferred_project_id else None
            )
            existing = self._tasks().find_one(
                {
                    "owner_id": uid,
                    "title": {"$regex": f"^{re.escape(task.title)}$", "$options": "i"},
                    "status": {"$in": ["todo", "in_progress", "blocked"]},
                }
            )
            if existing:
                self._tasks().update_one(
                    {"_id": existing["_id"]},
                    {
                        "$set": {
                            "status": status,
                            "description": extraction.summary,
                            "project_id": pid or existing.get("project_id"),
                            "source_update_id": _oid(update_id),
                            "updated_at": now,
                        }
                    },
                )
                task_ids[task.title] = existing["_id"]
                counts["tasks_updated"] += 1
                if status == "done":
                    resolved = self._resolve_blockers_for_completion(uid, pid, task.title, now)
                    counts["blockers_resolved"] += resolved
            else:
                doc = {
                    "title": task.title,
                    "description": extraction.summary,
                    "owner_id": uid,
                    "project_id": pid,
                    "status": status,
                    "deadline": None,
                    "source_update_id": _oid(update_id),
                    "source": "gemini_extraction",
                    "confidence": 0.9,
                    "created_at": now,
                    "updated_at": now,
                }
                inserted = self._tasks().insert_one(doc)
                task_ids[task.title] = inserted.inserted_id
                counts["tasks"] += 1
                self._graph().insert_one(
                    {
                        "from": {"type": "person", "id": uid},
                        "to": {"type": "task", "id": inserted.inserted_id},
                        "relationship": "works_on",
                        "confidence": 0.9,
                        "source": "gemini_extraction",
                        "created_at": now,
                        "updated_at": now,
                    }
                )
                counts["graph_edges"] += 1
                if status == "done":
                    resolved = self._resolve_blockers_for_completion(uid, pid, task.title, now)
                    counts["blockers_resolved"] += resolved

        if completion and not extraction.tasks:
            resolved = self._resolve_blockers_for_completion(uid, None, "", now)
            counts["blockers_resolved"] += resolved
            open_tasks = list(
                self._tasks().find(
                    {
                        "owner_id": uid,
                        "status": {"$in": ["todo", "in_progress", "blocked"]},
                    }
                )
            )
            for doc in open_tasks[:1]:
                self._tasks().update_one(
                    {"_id": doc["_id"]},
                    {"$set": {"status": "done", "updated_at": now}},
                )
                counts["tasks_updated"] += 1

        for blocker in extraction.blockers:
            blocking_id = self._resolve_user_by_name(blocker.blocking_person)
            pid = self._resolve_project_by_name(
                extraction.tasks[0].project if extraction.tasks else None
            ) or (_oid(inferred_project_id) if inferred_project_id else None)
            task_id = next(iter(task_ids.values()), None)
            doc = {
                "title": blocker.title,
                "description": blocker.description or blocker.title,
                "blocked_user_id": uid,
                "blocking_user_id": blocking_id,
                "project_id": pid,
                "task_id": task_id,
                "status": "open",
                "severity": blocker.severity,
                "expected_resolution": blocker.expected_resolution,
                "suggested_action": f"Follow up with {blocker.blocking_person}" if blocker.blocking_person else None,
                "source_update_id": _oid(update_id),
                "source": "gemini_extraction",
                "confidence": 0.9,
                "created_at": now,
                "updated_at": now,
            }
            inserted = self._blockers().insert_one(doc)
            counts["blockers"] += 1
            if blocking_id:
                self._graph().insert_one(
                    {
                        "from": {"type": "person", "id": uid},
                        "to": {"type": "person", "id": blocking_id},
                        "relationship": "blocked_by",
                        "confidence": 0.9,
                        "source": "gemini_extraction",
                        "created_at": now,
                        "updated_at": now,
                    }
                )
                counts["graph_edges"] += 1

        for dep in extraction.dependencies:
            target_id = self._resolve_user_by_name(dep.on_person)
            doc = {
                "source_type": "person",
                "source_id": uid,
                "target_type": "person" if target_id else "external",
                "target_id": target_id or dep.on_person,
                "dependency_type": "waiting_on",
                "status": "active",
                "reason": dep.reason,
                "created_at": now,
                "updated_at": now,
            }
            self._dependencies().insert_one(doc)
            counts["dependencies"] += 1

        return counts

    def get_context_for_question(self, question: str) -> dict[str, Any]:
        q = question.lower()
        project_filter = {}
        if "login" in q:
            project = self._projects().find_one({"name": {"$regex": "login", "$options": "i"}})
            if project:
                project_filter = {"project_id": project["_id"]}

        blockers = list(self._blockers().find({**project_filter, "status": "open"}).limit(20))
        tasks = list(self._tasks().find(project_filter or {}).sort("updated_at", -1).limit(20))
        updates = list(self._updates().find(project_filter or {}).sort("created_at", -1).limit(20))
        deps = list(self._dependencies().find().sort("created_at", -1).limit(20))
        users = {str(u["_id"]): u["name"] for u in self._users().find()}

        def enrich_blocker(b: dict) -> dict:
            s = _serialize(b)
            s["blocked_user"] = users.get(str(b.get("blocked_user_id")), "")
            s["blocking_user"] = users.get(str(b.get("blocking_user_id")), "")
            return s

        enriched_updates = []
        for u in updates:
            s = _serialize(u)
            s["user"] = users.get(str(u.get("user_id")), "")
            enriched_updates.append(s)

        return {
            "blockers": [enrich_blocker(b) for b in blockers],
            "tasks": [_serialize(t) for t in tasks],
            "work_updates": enriched_updates,
            "dependencies": [_serialize(d) for d in deps],
            "users": users,
        }

    def get_blocker(self, blocker_id: str) -> dict[str, Any] | None:
        doc = self._blockers().find_one({"_id": _oid(blocker_id)})
        return _serialize(doc) if doc else None

    def get_dashboard(self) -> dict[str, Any]:
        users = list(self._users().find())
        user_map = {str(u["_id"]): u for u in users}
        projects = [_serialize(p) for p in self._projects().find()]
        open_blockers = []
        for b in self._blockers().find({"status": "open"}):
            s = _serialize(b)
            blocked = user_map.get(str(b.get("blocked_user_id")))
            blocking = user_map.get(str(b.get("blocking_user_id")))
            s["blocked_user"] = blocked["name"] if blocked else ""
            s["blocking_user"] = blocking["name"] if blocking else ""
            created = _ensure_utc(b.get("created_at"))
            age = _now() - created
            s["age_hours"] = max(1, int(age.total_seconds() // 3600))
            open_blockers.append(s)

        latest_updates = []
        for u in self._updates().find().sort("created_at", -1).limit(10):
            s = _serialize(u)
            owner = user_map.get(str(u.get("user_id")))
            s["user"] = owner["name"] if owner else "Unknown"
            s["summary"] = u.get("extracted_summary") or u.get("raw_message", "")[:120]
            s["date"] = u.get("date")
            latest_updates.append(s)

        people = []
        for u in users:
            uid = u["_id"]
            task = self._tasks().find_one(
                {"owner_id": uid, "status": {"$in": ["todo", "in_progress", "blocked"]}},
                sort=[("updated_at", -1)],
            )
            blocked = self._blockers().find_one({"blocked_user_id": uid, "status": "open"})
            people.append(
                {
                    "id": str(uid),
                    "name": u["name"],
                    "role": u.get("role", ""),
                    "current_task": task["title"] if task else None,
                    "blocked": blocked is not None,
                }
            )

        findings = [_serialize(f) for f in self._findings().find().sort("created_at", -1).limit(10)]
        return {
            "projects": projects,
            "open_blockers": open_blockers,
            "latest_updates": latest_updates,
            "people": people,
            "findings": findings,
        }

    def append_activity(self, event: ActivityEvent) -> None:
        self._activity().insert_one(
            {
                "type": event.type,
                "message": event.message,
                "actor": event.actor,
                "metadata": event.metadata,
                "created_at": _now(),
            }
        )

    def list_activity(self, limit: int = 50) -> list[dict[str, Any]]:
        return [
            _serialize(a)
            for a in self._activity().find().sort("created_at", -1).limit(limit)
        ]

    def collection_counts(self, names: list[str]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for name in names:
            try:
                counts[name] = self._db[name].estimated_document_count()
            except Exception:
                counts[name] = -1
        return counts

    def save_pod_message(
        self,
        user_id: str,
        role: str,
        content: str,
        metadata: dict[str, Any] | None = None,
        *,
        channel: str | None = None,
        thread_ref: str | None = None,
        external_id: str | None = None,
    ) -> str:
        now = _now()
        doc: dict[str, Any] = {
            "user_id": _oid(user_id),
            "role": role,
            "content": content,
            "metadata": metadata or {},
            "created_at": now,
        }
        if channel:
            doc["channel"] = channel
        if thread_ref:
            doc["thread_ref"] = thread_ref
        if external_id:
            doc["external_id"] = external_id
        result = self._conversations().insert_one(doc)
        return str(result.inserted_id)

    def is_channel_event_processed(self, event_id: str) -> bool:
        return self._channel_events().find_one({"event_id": event_id}) is not None

    def _clean_broken_slack_indexes(self) -> None:
        """Drop unique message_key index if a prior deploy created it over legacy null rows."""
        if MongoMemoryStore._slack_indexes_cleaned:
            return
        MongoMemoryStore._slack_indexes_cleaned = True
        col = self._channel_events()
        for index in col.list_indexes():
            name = index.get("name", "")
            key = index.get("key", {})
            if name == "message_key_1" and key.get("message_key") == 1 and index.get("unique"):
                col.drop_index(name)
                break

    def _find_slack_claim(self, message_key: str) -> dict[str, Any] | None:
        col = self._channel_events()
        doc = col.find_one({"_id": message_key})
        if doc:
            return doc
        return col.find_one({"message_key": message_key})

    def claim_slack_inbound(
        self,
        *,
        event_id: str | None,
        message_key: str,
        content_fingerprint: str,
        inbound_text: str,
    ) -> str:
        from app.channels.slack.dedup import (
            CONTENT_DEDUP_SECONDS,
            IN_FLIGHT_SECONDS,
            SlackClaimDecision,
            content_dedup_cutoff,
            evaluate_slack_claim,
        )

        now = _now()
        col = self._channel_events()
        self._clean_broken_slack_indexes()
        stale_cutoff = now - timedelta(seconds=IN_FLIGHT_SECONDS)

        existing_by_message = self._find_slack_claim(message_key)
        existing_by_event = col.find_one({"event_id": event_id}) if event_id else None
        recent_content = col.find_one(
            {
                "content_fingerprint": content_fingerprint,
                "status": "ok",
                "reply_posted": True,
                "processed_at": {"$gte": content_dedup_cutoff(now, seconds=CONTENT_DEDUP_SECONDS)},
            }
        )

        decision = evaluate_slack_claim(
            existing_by_message,
            existing_by_event,
            recent_content,
            message_key=message_key,
            now=now,
        )
        if decision != SlackClaimDecision.CLAIMED:
            return decision.value

        claim_doc = {
            "message_key": message_key,
            "event_id": event_id,
            "content_fingerprint": content_fingerprint,
            "inbound_text": inbound_text,
            "status": "processing",
            "reply_posted": False,
            "claimed_at": now,
        }

        before = col.find_one_and_update(
            {"_id": message_key},
            {"$setOnInsert": {**claim_doc, "created_at": now}},
            upsert=True,
            return_document=ReturnDocument.BEFORE,
        )
        if before is None:
            return SlackClaimDecision.CLAIMED.value

        status = before.get("status")
        if status == "ok":
            return SlackClaimDecision.SKIP_ALREADY_REPLIED.value
        if status == "processing":
            claimed_at = _ensure_utc(before.get("claimed_at") or before.get("created_at"))
            if claimed_at and claimed_at >= stale_cutoff:
                return SlackClaimDecision.SKIP_IN_FLIGHT.value

        col.update_one({"_id": message_key}, {"$set": claim_doc})
        return SlackClaimDecision.CLAIMED.value

    def try_claim_slack_delivery(self, message_key: str, *, event_id: str | None = None) -> bool:
        """Legacy slash-command dedup."""
        decision = self.claim_slack_inbound(
            event_id=event_id,
            message_key=message_key,
            content_fingerprint=message_key,
            inbound_text="",
        )
        return decision == "claimed"

    def mark_channel_event_processed(
        self,
        event_id: str,
        *,
        channel: str,
        external_id: str | None = None,
        message_key: str | None = None,
        status: str = "ok",
        content_fingerprint: str | None = None,
        inbound_text: str | None = None,
        reply_text: str | None = None,
        reply_posted: bool | None = None,
    ) -> None:
        now = _now()
        fields: dict[str, Any] = {
            "event_id": event_id,
            "channel": channel,
            "external_id": external_id,
            "message_key": message_key,
            "status": status,
            "processed_at": now,
        }
        if content_fingerprint is not None:
            fields["content_fingerprint"] = content_fingerprint
        if inbound_text is not None:
            fields["inbound_text"] = inbound_text
        if reply_text is not None:
            fields["reply_text"] = reply_text
        if reply_posted is not None:
            fields["reply_posted"] = reply_posted

        col = self._channel_events()
        if message_key:
            col.update_one(
                {"_id": message_key},
                {
                    "$set": fields,
                    "$setOnInsert": {"created_at": now},
                },
                upsert=True,
            )
            return

        col.update_one(
            {"event_id": event_id},
            {
                "$set": fields,
                "$setOnInsert": {"created_at": now},
            },
            upsert=True,
        )

    def list_pod_messages(self, user_id: str, limit: int = 100) -> list[dict[str, Any]]:
        return [
            _serialize(m)
            for m in self._conversations()
            .find({"user_id": _oid(user_id)})
            .sort("created_at", 1)
            .limit(limit)
        ]

    def list_agent_memories(
        self, user_id: str, scope: str | None = None
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"user_id": _oid(user_id)}
        if scope:
            query["scope"] = scope
        return [_serialize(m) for m in self._agent_memories().find(query).sort("updated_at", -1)]

    def get_agent_memory(
        self, user_id: str, scope: str, kind: str
    ) -> dict[str, Any] | None:
        doc = self._agent_memories().find_one(
            {"user_id": _oid(user_id), "scope": scope, "kind": kind}
        )
        return _serialize(doc) if doc else None

    def upsert_agent_memory(
        self,
        user_id: str,
        scope: str,
        kind: str,
        content: dict[str, Any],
    ) -> str:
        now = _now()
        uid = _oid(user_id)
        result = self._agent_memories().update_one(
            {"user_id": uid, "scope": scope, "kind": kind},
            {
                "$set": {"content": content, "updated_at": now},
                "$setOnInsert": {"user_id": uid, "scope": scope, "kind": kind, "created_at": now},
            },
            upsert=True,
        )
        if result.upserted_id:
            return str(result.upserted_id)
        doc = self._agent_memories().find_one({"user_id": uid, "scope": scope, "kind": kind})
        return str(doc["_id"]) if doc else ""

    def save_findings(self, findings: list[dict[str, Any]]) -> int:
        now = _now()
        count = 0
        for f in findings:
            self._findings().insert_one({**f, "status": "open", "created_at": now})
            count += 1
        return count

    def upsert_routing_trace(self, trace: dict[str, Any]) -> None:
        trace_id = trace["id"]
        self._routing_traces().replace_one(
            {"_id": trace_id},
            {**trace, "_id": trace_id},
            upsert=True,
        )

    def get_routing_trace(self, trace_id: str) -> dict[str, Any] | None:
        doc = self._routing_traces().find_one({"_id": trace_id})
        return _serialize(doc) if doc else None

    def list_routing_traces(
        self, limit: int = 10, *, since: str | None = None
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if since:
            query["started_at"] = {"$gte": since}
        cursor = self._routing_traces().find(query).sort("started_at", -1).limit(limit)
        return [_serialize(d) for d in cursor]

    def detect_blocker_issues(self, since_hours: int = 48) -> list[dict[str, Any]]:
        cutoff = _now() - timedelta(hours=since_hours)
        issues = []
        for b in self._blockers().find({"status": "open"}):
            created = _ensure_utc(b.get("created_at"))
            if created > cutoff:
                continue
            issues.append(
                {
                    "kind": "unresolved_blocker",
                    "subject": {"type": "blocker", "id": str(b["_id"])},
                    "summary": f"Blocker open >{since_hours}h: {b.get('title')}",
                    "risk": b.get("severity", "moderate"),
                    "suggested_action": b.get("suggested_action"),
                    "worker": "blocker_monitor",
                }
            )
        soon = _now() + timedelta(days=7)
        for p in self._projects().find({"deadline": {"$lte": soon.isoformat()[:10]}, "status": "active"}):
            open_count = self._blockers().count_documents(
                {"project_id": p["_id"], "status": "open"}
            )
            if open_count:
                issues.append(
                    {
                        "kind": "deadline_risk",
                        "subject": {"type": "project", "id": str(p["_id"])},
                        "summary": f"Project {p['name']} deadline soon with {open_count} open blocker(s)",
                        "risk": p.get("risk_level", "moderate"),
                        "suggested_action": "Review blockers before deadline",
                        "worker": "blocker_monitor",
                    }
                )
        return issues
