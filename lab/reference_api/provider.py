"""Stateless deterministic payment double; errors are deliberate test scenarios."""

import hashlib
import time
from typing import Literal
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(title="Guardian — provedor financeiro SIMULADO", version="1.0.0")


class Charge(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    reference: str = Field(pattern=r"^[a-f0-9]{64}$")
    amount_cents: int = Field(gt=0)
    simulation: Literal["approved", "declined", "pending", "unavailable", "timeout"]


@app.get("/health/live")
def live():
    return dict(status="ok", simulation=True)


@app.post("/charge")
def charge(data: Charge):
    if data.simulation == "unavailable":
        raise HTTPException(503, "Simulated outage")
    if data.simulation == "timeout":
        time.sleep(2)
    return dict(
        id="sim_" + hashlib.sha256(data.reference.encode()).hexdigest(),
        amount_cents=data.amount_cents,
        status="approved" if data.simulation == "timeout" else data.simulation,
    )
