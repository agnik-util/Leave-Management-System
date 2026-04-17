"""
Leave Management System API
"""

import json
import os
from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional
from contextlib import contextmanager

import filelock
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, field_validator

# ─────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────
DB_PATH   = os.path.join(os.path.dirname(__file__), "database.json")
LOCK_PATH = DB_PATH + ".lock"

app = FastAPI(
    title="Leave Management System",
    description=(
        "A lightweight RESTful API for managing employee leave requests, "
        "balances, and records. Built for internal HR functions."
    ),
    version="1.0.0"
)

# ─────────────────────────────────────────────
#  file I/O with locking
# ─────────────────────────────────────────────
_lock = filelock.FileLock(LOCK_PATH, timeout=10)


def _read_db() -> Dict:
    with open(DB_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _write_db(data: Dict) -> None:
    with open(DB_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)


@contextmanager
def db_transaction():
    """Acquire lock, yield mutable db dict, then persist on exit."""
    with _lock:
        data = _read_db()
        yield data
        _write_db(data)


def _response(success: bool, message: str, data: Any = None) -> Dict:
    return {"success": success, "message": message, "data": data}


# ─────────────────────────────────────────────
# Pydantic schemas
# ─────────────────────────────────────────────

class EmployeeCreate(BaseModel):
    firstName:  str
    lastName:   str
    email:      EmailStr
    department: str
    joinDate:   date

    @field_validator("firstName", "lastName", "department")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Field must not be blank")
        return v.strip()


class EmployeeUpdate(BaseModel):
    firstName:  Optional[str]  = None
    lastName:   Optional[str]  = None
    email:      Optional[EmailStr] = None
    department: Optional[str]  = None
    joinDate:   Optional[date] = None


LeaveType   = Literal["Annual", "Sick", "Casual"]
LeaveStatus = Literal["Pending", "Approved", "Rejected"]


class LeaveCreate(BaseModel):
    employeeId: int
    startDate:  date
    endDate:    date
    leaveType:  LeaveType
    reason:     str

    @field_validator("endDate")
    @classmethod
    def end_after_start(cls, v, info):
        start = info.data.get("startDate")
        if start and v < start:
            raise ValueError("endDate must be on or after startDate")
        return v

    @field_validator("reason")
    @classmethod
    def reason_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Reason must not be blank")
        return v.strip()


class LeaveStatusUpdate(BaseModel):
    status: LeaveStatus


# ─────────────────────────────────────────────
# Utility
# ─────────────────────────────────────────────

def _calc_leave_days(start: date, end: date) -> int:
    return (end - start).days + 1


def _find_employee(data: Dict, employee_id: int) -> Optional[Dict]:
    return next((e for e in data["employees"] if e["employeeId"] == employee_id), None)


def _find_balance(data: Dict, employee_id: int, leave_type: str, year: int) -> Optional[Dict]:
    return next(
        (
            b for b in data["leaveBalances"]
            if b["employeeId"] == employee_id
            and b["leaveType"] == leave_type
            and b["year"] == year
        ),
        None,
    )


# ─────────────────────────────────────────────
# Employee Endpoints
# ─────────────────────────────────────────────

@app.get(
    "/api/employees",
    summary="List all employees",
    tags=["Employees"],
)
def list_employees(department: Optional[str] = Query(None, description="Filter by department")):
    """Retrieve all employees, optionally filtered by department."""
    with _lock:
        data = _read_db()

    employees = data["employees"]
    if department:
        employees = [e for e in employees if e["department"].lower() == department.lower()]

    return _response(True, f"Retrieved {len(employees)} employee(s).", employees)


@app.get(
    "/api/employees/{employee_id}",
    summary="Get a single employee",
    tags=["Employees"],
)
def get_employee(employee_id: int):
    """Fetch a specific employee by their ID."""
    with _lock:
        data = _read_db()

    emp = _find_employee(data, employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail=f"Employee {employee_id} not found.")

    return _response(True, "Employee retrieved successfully.", emp)


@app.post(
    "/api/employees",
    summary="Create a new employee",
    status_code=201,
    tags=["Employees"],
)
def create_employee(payload: EmployeeCreate):
    """Register a new employee in the system."""
    with db_transaction() as data:
        # Duplicate e-mail check
        if any(e["email"].lower() == payload.email.lower() for e in data["employees"]):
            raise HTTPException(status_code=409, detail="An employee with this email already exists.")

        new_id = data["meta"]["nextEmployeeId"]
        data["meta"]["nextEmployeeId"] += 1

        emp = {
            "employeeId": new_id,
            "firstName":  payload.firstName,
            "lastName":   payload.lastName,
            "email":      payload.email,
            "department": payload.department,
            "joinDate":   payload.joinDate.isoformat(),
        }
        data["employees"].append(emp)

    return JSONResponse(
        status_code=201,
        content=_response(True, f"Employee created with ID {new_id}.", emp),
    )


@app.put(
    "/api/employees/{employee_id}",
    summary="Update an existing employee",
    tags=["Employees"],
)
def update_employee(employee_id: int, payload: EmployeeUpdate):
    """Update one or more fields of an existing employee."""
    with db_transaction() as data:
        emp = _find_employee(data, employee_id)
        if not emp:
            raise HTTPException(status_code=404, detail=f"Employee {employee_id} not found.")

        updates = payload.model_dump(exclude_none=True)
        if "joinDate" in updates:
            updates["joinDate"] = updates["joinDate"].isoformat()
        emp.update(updates)

    return _response(True, f"Employee {employee_id} updated successfully.", emp)


# ─────────────────────────────────────────────
# Leave Request Endpoints
# ─────────────────────────────────────────────

@app.get(
    "/api/leaves/employee/{employee_id}",
    summary="Get leaves for an employee",
    tags=["Leaves"],
)
def get_leaves_by_employee(
    employee_id: int,
    status: Optional[LeaveStatus] = Query(None, description="Filter by status"),
):
    """Retrieve all leave requests for a specific employee, optionally filtered by status."""
    with _lock:
        data = _read_db()

    if not _find_employee(data, employee_id):
        raise HTTPException(status_code=404, detail=f"Employee {employee_id} not found.")

    leaves = [lv for lv in data["leaves"] if lv["employeeId"] == employee_id]
    if status:
        leaves = [lv for lv in leaves if lv["status"] == status]

    return _response(True, f"Retrieved {len(leaves)} leave request(s).", leaves)


@app.get(
    "/api/leaves",
    summary="List all leave requests",
    tags=["Leaves"],
)
def list_leaves(
    status:     Optional[LeaveStatus] = Query(None, description="Filter by status"),
    employeeId: Optional[int]         = Query(None, description="Filter by employee ID"),
):
    """List all leave requests with optional filters."""
    with _lock:
        data = _read_db()

    leaves = data["leaves"]
    if status:
        leaves = [lv for lv in leaves if lv["status"] == status]
    if employeeId:
        leaves = [lv for lv in leaves if lv["employeeId"] == employeeId]

    return _response(True, f"Retrieved {len(leaves)} leave request(s).", leaves)


@app.post(
    "/api/leaves",
    summary="Submit a leave request",
    status_code=201,
    tags=["Leaves"],
)
def create_leave(payload: LeaveCreate):
    """
    Submit a new leave request. The system automatically calculates total leave days
    and sets the status to **Pending**.
    """
    with db_transaction() as data:
        emp = _find_employee(data, payload.employeeId)
        if not emp:
            raise HTTPException(status_code=404, detail=f"Employee {payload.employeeId} not found.")

        total_days = _calc_leave_days(payload.startDate, payload.endDate)
        new_id     = data["meta"]["nextLeaveId"]
        data["meta"]["nextLeaveId"] += 1

        leave = {
            "leaveId":    new_id,
            "employeeId": payload.employeeId,
            "startDate":  payload.startDate.isoformat(),
            "endDate":    payload.endDate.isoformat(),
            "leaveType":  payload.leaveType,
            "reason":     payload.reason,
            "totalDays":  total_days,
            "status":     "Pending",
            "createdAt":  datetime.utcnow().isoformat(timespec="seconds") + "Z",
        }
        data["leaves"].append(leave)

    return JSONResponse(
        status_code=201,
        content=_response(
            True,
            f"Leave request submitted. {total_days} day(s) requested. Status: Pending.",
            leave,
        ),
    )


@app.patch(
    "/api/leaves/{leave_id}/status",
    summary="Approve or reject a leave request",
    tags=["Leaves"],
)
def update_leave_status(leave_id: int, payload: LeaveStatusUpdate):
    """
    Update the status of a leave request to **Approved** or **Rejected**.
    When approved, the employee's leave balance is decremented automatically.
    """
    with db_transaction() as data:
        leave = next((lv for lv in data["leaves"] if lv["leaveId"] == leave_id), None)
        if not leave:
            raise HTTPException(status_code=404, detail=f"Leave request {leave_id} not found.")

        if leave["status"] != "Pending":
            raise HTTPException(
                status_code=400,
                detail=f"Cannot update a leave that is already '{leave['status']}'.",
            )

        leave["status"] = payload.status

        if payload.status == "Approved":
            year = int(leave["startDate"][:4])
            bal  = _find_balance(data, leave["employeeId"], leave["leaveType"], year)
            if bal:
                bal["usedDays"] += leave["totalDays"]

    return _response(True, f"Leave request {leave_id} has been {payload.status.lower()}.", leave)


# ─────────────────────────────────────────────
# Leave Balance Endpoints
# ─────────────────────────────────────────────

@app.get(
    "/api/leavebalances/employee/{employee_id}/year/{year}",
    summary="Get leave balances for an employee in a given year",
    tags=["Leave Balances"],
)
def get_leave_balances(employee_id: int, year: int):
    """
    Retrieve all leave balances (Annual, Sick, Casual) for a specific employee
    and year, including available (remaining) days.
    """
    with _lock:
        data = _read_db()

    if not _find_employee(data, employee_id):
        raise HTTPException(status_code=404, detail=f"Employee {employee_id} not found.")

    balances = [
        b for b in data["leaveBalances"]
        if b["employeeId"] == employee_id and b["year"] == year
    ]

    enriched = [
        {**b, "availableDays": b["totalDays"] - b["usedDays"]}
        for b in balances
    ]

    return _response(
        True,
        f"Retrieved {len(enriched)} balance record(s) for employee {employee_id} in {year}.",
        enriched,
    )


@app.get(
    "/api/leavebalances/employee/{employee_id}/year/{year}/validate",
    summary="Validate if an employee has sufficient leave balance",
    tags=["Leave Balances"],
)
def validate_leave_balance(
    employee_id: int,
    year:        int,
    leaveType:   LeaveType = Query(..., description="Type of leave"),
    days:        int        = Query(..., ge=1, description="Number of days requested"),
):
    """Check whether an employee has enough balance for a given leave type and duration."""
    with _lock:
        data = _read_db()

    if not _find_employee(data, employee_id):
        raise HTTPException(status_code=404, detail=f"Employee {employee_id} not found.")

    bal = _find_balance(data, employee_id, leaveType, year)
    if not bal:
        raise HTTPException(
            status_code=404,
            detail=f"No {leaveType} balance record found for employee {employee_id} in {year}.",
        )

    available = bal["totalDays"] - bal["usedDays"]
    sufficient = available >= days

    return _response(
        True,
        f"Employee has {'sufficient' if sufficient else 'insufficient'} {leaveType} balance.",
        {
            "employeeId":   employee_id,
            "leaveType":    leaveType,
            "year":         year,
            "requestedDays": days,
            "availableDays": available,
            "sufficient":   sufficient,
        },
    )


@app.post(
    "/api/leavebalances/employee/{employee_id}/year/{year}",
    summary="Create a leave balance record",
    status_code=201,
    tags=["Leave Balances"],
)
def create_leave_balance(
    employee_id: int,
    year:        int,
    leaveType:   LeaveType = Query(...),
    totalDays:   int        = Query(..., ge=1),
):
    """Create a new yearly leave balance record for an employee."""
    with db_transaction() as data:
        if not _find_employee(data, employee_id):
            raise HTTPException(status_code=404, detail=f"Employee {employee_id} not found.")

        if _find_balance(data, employee_id, leaveType, year):
            raise HTTPException(
                status_code=409,
                detail=f"{leaveType} balance for employee {employee_id} in {year} already exists.",
            )

        new_id = data["meta"]["nextBalanceId"]
        data["meta"]["nextBalanceId"] += 1

        bal = {
            "balanceId":  new_id,
            "employeeId": employee_id,
            "leaveType":  leaveType,
            "year":       year,
            "totalDays":  totalDays,
            "usedDays":   0,
        }
        data["leaveBalances"].append(bal)

    return JSONResponse(
        status_code=201,
        content=_response(True, "Leave balance record created.", {**bal, "availableDays": totalDays}),
    )


# ─────────────────────────────────────────────
# Root / Health
# ─────────────────────────────────────────────

@app.get("/", include_in_schema=False)
def root():
    return _response(True, "Leave Management API is running. Visit /docs for interactive documentation.", None)


@app.get("/health", summary="Health check", tags=["System"])
def health():
    return _response(True, "API is healthy.", {"status": "ok", "timestamp": datetime.utcnow().isoformat() + "Z"})
