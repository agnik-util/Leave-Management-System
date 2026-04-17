# 🗓️ Leave Management System API

A lightweight, high-performance RESTful API for managing employee leave requests, balances, and records — built with **FastAPI** and a flat-file JSON database.

---

## 🚀 Tech Stack

| Layer       | Choice                          |
|-------------|---------------------------------|
| Language    | Python 3.10+                    |
| Framework   | FastAPI                         |
| Database    | `database.json` (flat-file)     |
| Concurrency | `filelock` for thread safety    |
| Docs        | Swagger UI at `/docs`           |

---

## 📁 Project Structure

```
leave_management/
├── main.py          # Application entry point
├── database.json    # Flat-file database (pre-populated)
├── requirements.txt # Python dependencies
└── README.md        # This file
```

---

## ⚙️ Local Setup

### 1. Clone the repository
```bash
git clone https://github.com/YOUR_USERNAME/leave-management-api.git
cd leave-management-api
```

### 2. Create and activate a virtual environment
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Run the API
```bash
uvicorn main:app --reload
```

The API will be available at **http://127.0.0.1:8000**

---

## 📖 Interactive Documentation

| URL                          | Description                  |
|------------------------------|------------------------------|
| `http://localhost:8000/docs` | Swagger UI (interactive)     |
| `http://localhost:8000/redoc`| ReDoc documentation          |
| `http://localhost:8000/openapi.json` | Raw OpenAPI JSON    |

---

## 🔗 API Endpoints

### Employees
| Method | Endpoint                        | Description               |
|--------|---------------------------------|---------------------------|
| GET    | `/api/employees`                | List all employees        |
| GET    | `/api/employees/{id}`           | Get employee by ID        |
| POST   | `/api/employees`                | Create a new employee     |
| PUT    | `/api/employees/{id}`           | Update employee details   |

### Leave Requests
| Method | Endpoint                          | Description                     |
|--------|-----------------------------------|---------------------------------|
| GET    | `/api/leaves`                     | List all leaves (with filters)  |
| GET    | `/api/leaves/employee/{id}`       | Get leaves for an employee      |
| POST   | `/api/leaves`                     | Submit a leave request          |
| PATCH  | `/api/leaves/{id}/status`         | Approve / Reject a leave        |

### Leave Balances
| Method | Endpoint                                        | Description                        |
|--------|-------------------------------------------------|------------------------------------|
| GET    | `/api/leavebalances/employee/{id}/year/{year}`  | Get balances for employee and year |
| GET    | `/api/leavebalances/employee/{id}/year/{year}/validate` | Validate balance sufficiency |
| POST   | `/api/leavebalances/employee/{id}/year/{year}`  | Create a balance record            |

---

## 📦 Response Format

All responses follow a consistent wrapper:

```json
{
  "success": true,
  "message": "Descriptive action message",
  "data": { }
}
```

---

## 🌐 Deployment (Render)

1. Push your code to a public GitHub repository.
2. Go to [render.com](https://render.com) → **New Web Service**.
3. Connect your GitHub repo.
4. Set the following:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port 10000`
5. Click **Deploy** — your API will be live in minutes!

---

## 🌐 Deployment (Railway)

1. Push code to GitHub.
2. Go to [railway.app](https://railway.app) → **New Project** → **Deploy from GitHub**.
3. Set start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
4. Railway auto-detects Python and deploys.

---

## 📊 Pre-populated Data

The `database.json` comes with:
- ✅ **5 sample employees** across Engineering, HR, Finance, Marketing, and Operations
- ✅ **15 leave balance records** (3 per employee — Annual, Sick, Casual for 2026)

---

## 🔑 Leave Types

| Type    | Default Annual Quota |
|---------|----------------------|
| Annual  | 18 days              |
| Sick    | 10 days              |
| Casual  | 7 days               |

---

## 📝 Sample Requests

### Create an Employee
```bash
curl -X POST http://localhost:8000/api/employees \
  -H "Content-Type: application/json" \
  -d '{
    "firstName": "John",
    "lastName": "Doe",
    "email": "john.doe@company.com",
    "department": "Engineering",
    "joinDate": "2024-01-15"
  }'
```

### Submit a Leave Request
```bash
curl -X POST http://localhost:8000/api/leaves \
  -H "Content-Type: application/json" \
  -d '{
    "employeeId": 1,
    "startDate": "2026-05-01",
    "endDate": "2026-05-05",
    "leaveType": "Annual",
    "reason": "Family vacation"
  }'
```

### Approve a Leave
```bash
curl -X PATCH http://localhost:8000/api/leaves/1/status \
  -H "Content-Type: application/json" \
  -d '{"status": "Approved"}'
```

### Check Leave Balance
```bash
curl "http://localhost:8000/api/leavebalances/employee/1/year/2026"
```

### Validate Sufficient Balance
```bash
curl "http://localhost:8000/api/leavebalances/employee/1/year/2026/validate?leaveType=Annual&days=5"
```
