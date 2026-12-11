"""Long documents: a translation runs as a background job, and a call waits for it only so long (RFC-0018 §5).

`start` begins a job; `wait` returns its result once done, or its progress when the wait runs out, so a chat tool
call never outlasts the harness's tool timeout. Jobs live in memory for an hour: a restart of the service loses the
ones still running.
"""

import asyncio
import time
import uuid
from dataclasses import dataclass, field

from .glossary import Entry
from .service import Report, Translator

KEEP_SECONDS = 3600


@dataclass
class Job:
    id: str
    task: asyncio.Task
    report: Report
    started: float = field(default_factory=time.monotonic)
    words: int = 0


class Jobs:
    def __init__(self, translator: Translator):
        self.translator = translator
        self.jobs: dict[str, Job] = {}

    def start(
        self,
        text: str,
        target: str,
        source: str | None,
        fmt: str,
        glossary: list[Entry] | None = None,
        consistency: bool = False,
    ) -> Job:
        self._expire()
        report = Report()
        task = asyncio.create_task(
            self.translator.translate(
                text, target, source, fmt, report=report, glossary=glossary, consistency=consistency
            )
        )
        job = Job(uuid.uuid4().hex[:12], task, report, words=len(text.split()))
        self.jobs[job.id] = job
        return job

    async def wait(self, job_id: str, seconds: float) -> dict:
        job = self.jobs.get(job_id)
        if job is None:
            raise KeyError(f"no job {job_id!r} (jobs are kept for an hour, and a restart loses them)")
        done, _ = await asyncio.wait({job.task}, timeout=seconds)
        if not done:
            r = job.report
            return {
                "job_id": job.id,
                "status": "running",
                "units_done": r.units_done,
                "units": r.units,
                "seconds": round(time.monotonic() - job.started, 1),
                "next": "call translation_result with this job_id to keep waiting",
            }
        translation, report = job.task.result()
        return {"job_id": job.id, "status": "done", "translation": translation, "report": report.as_dict()}

    def _expire(self) -> None:
        now = time.monotonic()
        for jid in [j for j, job in self.jobs.items() if job.task.done() and now - job.started > KEEP_SECONDS]:
            del self.jobs[jid]
