"""Orkestrasi workflow. Backend memegang state machine, izin tool, dan kontrol approval."""

import json
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Callable

from sqlalchemy.orm import Session

from app.agents import tools
from app.agents.registry import AGENT_SPECS
from app.core.config import APPROVAL_TTL_HOURS
from app.models.approval import Approval
from app.models.campaign import Campaign
from app.models.dataset import Dataset
from app.models.product import Product
from app.models.user import User
from app.models.workflow import AgentMessage, AgentRun, Workflow
from app.schemas.campaign import CampaignCreate
from app.services.activity_service import record_activity
from app.services.dataset_service import clean_column_names, ensure_dataset_path, read_dataset
from app.services.campaign_service import combine_generators
from app.services.export_service import approval_expiry, build_export_payload, canonical_hash

# Transisi yang diizinkan. Status akhir tidak bisa diubah lagi.
TRANSITIONS: dict[str, set[str]] = {
    "CREATED": {"QUEUED", "FAILED", "CANCELLED"},
    "QUEUED": {"PLANNING", "FAILED", "CANCELLED"},
    "PLANNING": {"RUNNING", "FAILED", "CANCELLED"},
    "RUNNING": {"VERIFYING", "FAILED", "CANCELLED"},
    "VERIFYING": {"AWAITING_APPROVAL", "FAILED", "CANCELLED"},
    "AWAITING_APPROVAL": {"APPROVED", "REJECTED", "EXPIRED", "CANCELLED"},
    "APPROVED": {"EXECUTING", "CANCELLED"},
    "EXECUTING": {"COMPLETED", "FAILED"},
    "REJECTED": set(),
    "EXPIRED": set(),
    "COMPLETED": set(),
    "FAILED": set(),
    "CANCELLED": set(),
}
CANCELLABLE = {"QUEUED", "PLANNING", "RUNNING", "VERIFYING", "AWAITING_APPROVAL", "APPROVED"}


class InvalidTransition(ValueError):
    pass


def transition(workflow: Workflow, new_status: str) -> None:
    if new_status not in TRANSITIONS.get(workflow.status, set()):
        raise InvalidTransition(f"Perubahan status dari {workflow.status} ke {new_status} tidak diizinkan.")
    workflow.status = new_status
    if new_status in {"COMPLETED", "FAILED", "REJECTED", "EXPIRED", "CANCELLED"}:
        workflow.finished_at = datetime.now(timezone.utc)


def build_plan(channels: list[str], objective: str = "") -> list[dict[str, Any]]:
    """Membuat plan dari kemampuan agent, bukan daftar langkah yang tersebar di runner."""
    normalized = objective.lower()
    wants_insight = not any(word in normalized for word in ("langsung konten", "hanya caption", "copywriting saja"))
    plan: list[dict[str, Any]] = [
        {
            "step": 1, "agent": "data_agent", "task": "Hitung ringkasan penjualan dari dataset tervalidasi",
            "depends_on": [], "parallel_group": None,
            "reason": "Semua agent marketing membutuhkan angka dari sumber data yang sama.",
        },
    ]
    next_step = 2
    if wants_insight:
        plan.append({
            "step": next_step, "agent": "insight_agent", "task": "Susun temuan dari hasil data",
            "depends_on": ["data_agent"], "parallel_group": "analysis_branches",
            "reason": "Tujuan campaign membutuhkan konteks performa dan tren.",
        })
        next_step += 1
    plan.extend([
        {
            "step": next_step, "agent": "strategist", "task": "Susun strategi kampanye dari brief",
            "depends_on": ["data_agent"], "parallel_group": "campaign_branches",
            "reason": "Strategi dapat disusun setelah brief analisis tersedia.",
        },
        {
            "step": next_step + 1, "agent": "content_agent", "task": f"Tulis konten untuk {', '.join(channels)}",
            "depends_on": ["data_agent"], "parallel_group": "campaign_branches",
            "reason": "Konten menerima brief yang sama dan tidak perlu menunggu strategist.",
        },
        {
            "step": next_step + 2, "agent": "verification_agent",
            "task": "Periksa angka, channel, nama produk, dan klaim",
            "depends_on": ["strategist", "content_agent"], "parallel_group": None,
            "reason": "Verifier menjadi quality gate sebelum approval.",
        },
        {
            "step": next_step + 3, "agent": "approval_gate",
            "task": "Minta persetujuan manusia sebelum ekspor",
            "depends_on": ["verification_agent"], "parallel_group": None,
            "reason": "Tindakan berisiko tidak boleh dijalankan agent tanpa manusia.",
        },
    ])
    return plan


def _load_context(workflow: Workflow) -> dict[str, Any]:
    return json.loads(workflow.context_json or "{}")


def _save_context(db: Session, workflow: Workflow, context: dict[str, Any]) -> None:
    workflow.context_json = json.dumps(context, ensure_ascii=False, default=str)
    db.commit()


def _send_message(
    db: Session,
    workflow: Workflow,
    sender: str,
    recipient: str,
    message_type: str,
    payload: dict[str, Any],
) -> None:
    db.add(AgentMessage(
        id=str(uuid.uuid4()), workflow_id=workflow.id, sender=sender, recipient=recipient,
        message_type=message_type, payload_json=json.dumps(payload, ensure_ascii=False, default=str),
    ))
    db.commit()


def _run_agent(
    db: Session,
    workflow: Workflow,
    agent_name: str,
    tool_name: str,
    public_inputs: dict[str, Any],
    sequence: int,
    **kwargs: Any,
) -> Any:
    run = AgentRun(
        id=str(uuid.uuid4()),
        workflow_id=workflow.id,
        agent_name=agent_name,
        status="RUNNING",
        input_json=json.dumps(public_inputs, ensure_ascii=False, default=str),
        sequence=sequence,
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    db.commit()
    try:
        result = tools.invoke(
            db,
            owner_id=workflow.owner_id,
            workflow_id=workflow.id,
            agent_name=agent_name,
            tool_name=tool_name,
            public_inputs=public_inputs,
            **kwargs,
        )
    except Exception as exc:
        run.status = "FAILED"
        run.error_json = json.dumps({"error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False)
        run.ended_at = datetime.now(timezone.utc)
        db.commit()
        raise
    run.status = "COMPLETED"
    run.output_json = json.dumps(result, ensure_ascii=False, default=str)
    run.ended_at = datetime.now(timezone.utc)
    db.commit()
    return result


def _run_parallel_agents(
    db: Session,
    workflow: Workflow,
    jobs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Menjalankan tool agent independen bersamaan, lalu menulis audit trail secara aman."""
    def execute(job: dict[str, Any]) -> tuple[dict[str, Any], Any, Exception | None]:
        try:
            tools.ensure_tool_allowed(job["agent"], job["tool"])
            result = tools.TOOLS[job["tool"]](**job["kwargs"])
            return job, result, None
        except Exception as exc:  # hasil error dicatat oleh thread utama
            return job, None, exc

    completed: dict[str, Any] = {}
    with ThreadPoolExecutor(max_workers=len(jobs), thread_name_prefix="nexus-agent") as executor:
        futures = [executor.submit(execute, job) for job in jobs]
        results = [future.result() for future in as_completed(futures)]

    # Persistir sesuai sequence agar UI dan API tetap deterministik walau komputasinya paralel.
    for job, result, error in sorted(results, key=lambda item: item[0]["sequence"]):
        started = datetime.now(timezone.utc)
        run = AgentRun(
            id=str(uuid.uuid4()), workflow_id=workflow.id, agent_name=job["agent"],
            status="FAILED" if error else "COMPLETED",
            input_json=json.dumps(job["public_inputs"], ensure_ascii=False, default=str),
            output_json=json.dumps(result, ensure_ascii=False, default=str) if not error else None,
            error_json=json.dumps({"error": f"{type(error).__name__}: {error}"}, ensure_ascii=False) if error else None,
            sequence=job["sequence"], started_at=started, ended_at=datetime.now(timezone.utc),
        )
        db.add(run)
        db.add(tools.ToolExecution(
            id=str(uuid.uuid4()), owner_id=workflow.owner_id, workflow_id=workflow.id,
            agent_name=job["agent"], tool_name=job["tool"], status="FAILED" if error else "COMPLETED",
            input_hash=tools._hash({"tool": job["tool"], **job["public_inputs"]}),
            result_json=json.dumps({"error": f"{type(error).__name__}: {error}"}, ensure_ascii=False) if error
            else json.dumps(result, ensure_ascii=False, default=str), created_at=started,
        ))
        if error:
            db.commit()
            raise error
        completed[job["agent"]] = result
    db.commit()
    return completed


def _fail(db: Session, workflow: Workflow, exc: Exception) -> None:
    workflow.error_json = json.dumps({"error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False)
    if workflow.status not in {"FAILED"}:
        transition(workflow, "FAILED")
    record_activity(
        db, workflow.owner_id, "NEXUS Orchestrator", "workflow_failed",
        f"Workflow gagal: {exc}", status="failed",
        workflow_id=workflow.id, correlation_id=workflow.correlation_id, target_id=workflow.id,
    )
    db.commit()


def start_workflow(db: Session, user: User, payload: CampaignCreate) -> Workflow:
    dataset = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.owner_id == user.id).first()
    if dataset is None:
        raise LookupError("Dataset tidak ditemukan.")
    if dataset.status != "validated":
        raise ValueError("Dataset harus berhasil divalidasi sebelum workflow dijalankan.")

    workflow = Workflow(
        id=str(uuid.uuid4()),
        owner_id=user.id,
        dataset_id=dataset.id,
        correlation_id=str(uuid.uuid4()),
        objective=payload.goal,
        channels_json=json.dumps(payload.channels, ensure_ascii=False),
        status="CREATED",
        created_at=datetime.now(timezone.utc),
    )
    db.add(workflow)
    record_activity(
        db, user.id, user.name, "workflow_created", f"Workflow dibuat: {payload.goal}",
        workflow_id=workflow.id, correlation_id=workflow.correlation_id, target_id=workflow.id,
    )
    db.commit()

    try:
        transition(workflow, "QUEUED")
        transition(workflow, "PLANNING")
        plan = build_plan(payload.channels, payload.goal)
        workflow.plan_json = json.dumps(plan, ensure_ascii=False)
        _save_context(db, workflow, {
            "objective": payload.goal,
            "channels": payload.channels,
            "decisions": [],
            "artifacts": {},
            "planner": {
                "mode": "dependency_aware_parallel",
                "parallel_groups": sorted({item["parallel_group"] for item in plan if item["parallel_group"]}),
                "selected_agents": [item["agent"] for item in plan if item["agent"] != "approval_gate"],
            },
        })
        _send_message(db, workflow, "orchestrator", "data_agent", "task_assigned", {
            "task": "summarize_sales", "reason": "Analisis angka adalah sumber kebenaran workflow.",
        })
        db.commit()

        transition(workflow, "RUNNING")
        db.commit()
        df = read_dataset(ensure_dataset_path(db, dataset), dataset.file_type)
        df.columns = clean_column_names(list(df.columns))
        mapping = json.loads(dataset.mapping_json)
        dataset_inputs = {"dataset_id": dataset.id}

        summary = _run_agent(
            db, workflow, "data_agent", "summarize_sales", dataset_inputs, 1,
            df=df, mapping=mapping, goal=payload.goal, channels=payload.channels,
        )
        analytics, brief = summary["analytics"], summary["brief"]
        context = _load_context(workflow)
        context["artifacts"]["analytics"] = analytics
        context["artifacts"]["brief"] = brief
        _save_context(db, workflow, context)
        _send_message(db, workflow, "data_agent", "strategist", "artifact_ready", {"artifact": "brief"})
        _send_message(db, workflow, "data_agent", "content_agent", "artifact_ready", {"artifact": "brief"})
        insight_enabled = any(item["agent"] == "insight_agent" for item in plan)
        parallel_jobs = [
            {
                "agent": "strategist", "tool": "generate_strategy", "sequence": 3,
                "public_inputs": {"goal": payload.goal}, "kwargs": {"brief": brief},
            },
            {
                "agent": "content_agent", "tool": "generate_content", "sequence": 4,
                "public_inputs": {"channels": payload.channels}, "kwargs": {"brief": brief},
            },
        ]
        if insight_enabled:
            _send_message(db, workflow, "data_agent", "insight_agent", "artifact_ready", {"artifact": "analytics"})
            parallel_jobs.insert(0, {
                "agent": "insight_agent", "tool": "derive_insights", "sequence": 2,
                "public_inputs": dataset_inputs, "kwargs": {"analytics": analytics},
            })
        parallel_results = _run_parallel_agents(db, workflow, parallel_jobs)
        if insight_enabled:
            insights = parallel_results["insight_agent"]
            context = _load_context(workflow)
            context["artifacts"]["insights"] = insights
            _save_context(db, workflow, context)
        else:
            insights = {"insights": [], "caveats": ["Insight Agent dilewati oleh planner sesuai tujuan campaign."]}
        strategist = parallel_results["strategist"]
        _send_message(db, workflow, "strategist", "content_agent", "artifact_ready", {"artifact": "strategy"})
        writer = parallel_results["content_agent"]
        content = {
            "strategy": strategist["strategy"],
            "channels": writer["channels"],
            "content_calendar": writer["content_calendar"],
        }
        generator = combine_generators(strategist["generator"], writer["generator"])
        campaign = Campaign(
            id=str(uuid.uuid4()),
            owner_id=user.id,
            dataset_id=dataset.id,
            workflow_id=workflow.id,
            goal=payload.goal,
            channels_json=json.dumps(payload.channels, ensure_ascii=False),
            brief_json=json.dumps(brief, ensure_ascii=False, default=str),
            content_json=json.dumps(content, ensure_ascii=False),
            verification_json="{}",
            generator=generator,
        )
        db.add(campaign)
        db.commit()

        transition(workflow, "VERIFYING")
        db.commit()
        catalog = [name for (name,) in db.query(Product.name).filter(Product.owner_id == user.id).all()]
        verification = _run_agent(
            db, workflow, "verification_agent", "verify_content", dataset_inputs, 5,
            content=content, brief=brief, catalog_names=catalog,
        )
        if verification["status"] == "fail" and workflow.revision_count < 1:
            # Revision loop: the failing verifier result is handed back to the writer.
            # The limit prevents an endless agent loop and keeps approval human-controlled.
            workflow.revision_count += 1
            _send_message(db, workflow, "verification_agent", "content_agent", "needs_revision", {
                "findings": verification["findings"], "revision": workflow.revision_count,
            })
            record_activity(
                db, user.id, "Verification Agent", "agent_revision_requested",
                "Verification meminta Content Agent memperbaiki hasil.",
                workflow_id=workflow.id, correlation_id=workflow.correlation_id, target_id=workflow.id,
            )
            revised = _run_agent(
                db, workflow, "content_agent", "revise_content", dataset_inputs, 6,
                brief=brief, content=content, findings=verification["findings"],
            )
            content["channels"] = revised["channels"]
            content["content_calendar"] = revised["content_calendar"]
            campaign.content_json = json.dumps(content, ensure_ascii=False)
            db.commit()
            verification = _run_agent(
                db, workflow, "verification_agent", "verify_content", dataset_inputs, 7,
                content=content, brief=brief, catalog_names=catalog,
            )
        _send_message(db, workflow, "verification_agent", "orchestrator", "verification_complete", {
            "status": verification["status"], "revision": workflow.revision_count,
        })
        context = _load_context(workflow)
        context["artifacts"]["verification"] = verification
        context["decisions"].append({"agent": "verification_agent", "status": verification["status"]})
        _save_context(db, workflow, context)
        verification["generator_notes"] = strategist["notes"] + writer["notes"]
        verification["insights"] = insights["insights"]
        verification["caveats"] = insights["caveats"]
        campaign.verification_json = json.dumps(verification, ensure_ascii=False, default=str)

        has_errors = verification["status"] == "fail"
        title = f"Ekspor kampanye: {payload.goal[:120]}" + (" (verifikasi gagal, perlu tinjauan)" if has_errors else "")
        export_payload = build_export_payload(campaign, "json")
        approval = Approval(
            id=str(uuid.uuid4()),
            code=f"APR-W{uuid.uuid4().hex[:6].upper()}",
            owner_id=user.id,
            workflow_id=workflow.id,
            type="export_campaign",
            title=title,
            requested_by=f"NEXUS Orchestrator ({user.name})",
            status="pending",
            risk="low" if not has_errors else "medium",
            payload_json=json.dumps(export_payload, ensure_ascii=False),
            payload_hash=canonical_hash(export_payload),
            expires_at=approval_expiry(APPROVAL_TTL_HOURS),
            created_at=datetime.now(timezone.utc),
        )
        db.add(approval)
        transition(workflow, "AWAITING_APPROVAL")
        record_activity(
            db, user.id, "NEXUS Orchestrator", "approval_requested",
            f"Approval {approval.code} menunggu keputusan untuk workflow ini.",
            workflow_id=workflow.id, correlation_id=workflow.correlation_id, target_id=approval.id,
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        workflow = db.get(Workflow, workflow.id)
        _fail(db, workflow, exc)
    return workflow


def cancel_workflow(db: Session, workflow: Workflow, user: User) -> Workflow:
    if workflow.status not in CANCELLABLE:
        raise ValueError(f"Workflow berstatus {workflow.status} tidak dapat dibatalkan.")
    transition(workflow, "CANCELLED")
    pending = db.query(Approval).filter(Approval.workflow_id == workflow.id, Approval.status == "pending").all()
    for item in pending:
        item.status = "cancelled"
        item.approved_by = user.name
        item.decided_at = datetime.now(timezone.utc)
    record_activity(
        db, user.id, user.name, "workflow_cancelled", f"Workflow dibatalkan: {workflow.objective[:200]}",
        workflow_id=workflow.id, correlation_id=workflow.correlation_id, target_id=workflow.id,
    )
    db.commit()
    return workflow


def serialize_workflow(db: Session, workflow: Workflow) -> dict[str, Any]:
    runs = (
        db.query(AgentRun).filter(AgentRun.workflow_id == workflow.id).order_by(AgentRun.sequence).all()
    )
    campaign = db.query(Campaign.id).filter(Campaign.workflow_id == workflow.id).first()
    approval = db.query(Approval).filter(Approval.workflow_id == workflow.id).first()
    tool_calls = [
        {"agent": row.agent_name, "tool": row.tool_name, "status": row.status}
        for row in tools_for(db, workflow.id)
    ]
    return {
        "id": workflow.id,
        "correlation_id": workflow.correlation_id,
        "objective": workflow.objective,
        "channels": json.loads(workflow.channels_json),
        "status": workflow.status,
        "plan": json.loads(workflow.plan_json),
        "error": json.loads(workflow.error_json) if workflow.error_json else None,
        "created_at": _iso(workflow.created_at),
        "finished_at": _iso(workflow.finished_at),
        "campaign_id": campaign[0] if campaign else None,
        "approval_id": approval.id if approval else None,
        "approval_status": approval.status if approval else None,
        "agent_runs": [
            {
                "agent": run.agent_name,
                "title": AGENT_SPECS[run.agent_name].title if run.agent_name in AGENT_SPECS else run.agent_name,
                "status": run.status,
                "started_at": _iso(run.started_at),
                "ended_at": _iso(run.ended_at),
                "output": json.loads(run.output_json) if run.output_json else None,
                "error": json.loads(run.error_json) if run.error_json else None,
            }
            for run in runs
        ],
        "tool_calls": tool_calls,
        "context": json.loads(workflow.context_json or "{}"),
        "revision_count": workflow.revision_count,
        "messages": [
            {
                "sender": message.sender,
                "recipient": message.recipient,
                "type": message.message_type,
                "payload": json.loads(message.payload_json),
                "created_at": _iso(message.created_at),
            }
            for message in db.query(AgentMessage).filter(AgentMessage.workflow_id == workflow.id).order_by(AgentMessage.created_at).all()
        ],
    }


def tools_for(db: Session, workflow_id: str):
    from app.models.workflow import ToolExecution

    return db.query(ToolExecution).filter(ToolExecution.workflow_id == workflow_id).order_by(ToolExecution.created_at).all()


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return (value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value).isoformat()
