# SmartQueue — Office Token & Queue Management System

A lightweight Python/Flask web app for QR-based attendance marking and priority-based ticket queue management.

---

## Setup (takes ~2 minutes)

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the app
```bash
python app.py
```

### 3. Open in browser
```
http://localhost:5000
```

The SQLite database (`smart_queue.db`) is created automatically on first run.

---

## Features

| Feature | Description |
|---|---|
| QR Attendance | Each employee gets a unique QR code. Scan → auto check-in/check-out |
| Priority Queue | 3-tier system: VIP/Manager → Senior Staff → Regular |
| Wait Time | Estimated wait time calculated from queue position × avg service time |
| Ticket System | Raise IT, HR, Facility, or Other tickets with descriptions |
| Admin Dashboard | View & manage all tickets, attendance, and employees |
| Live Queue Board | Public board showing current queue with auto-refresh |

---

## How to Demo

1. **Register employees** at `/register` — try at least one of each priority tier
2. **View ID card** — shows the QR code; copy the attendance URL
3. **Mark attendance** — visit the QR URL to simulate a scan (or use phone camera)
4. **Raise tickets** — go to `/ticket/new`, enter employee code
5. **Admin panel** — go to `/admin` to change ticket statuses
6. **Live queue** — `/queue` shows real-time queue with priority ordering

---

## Project Structure

```
smart_queue/
├── app.py              # Flask routes + SQLAlchemy models + queue logic
├── requirements.txt
├── smart_queue.db      # SQLite DB (auto-created)
└── templates/
    ├── base.html           # Shared navbar/layout (Bootstrap 5)
    ├── index.html          # Home dashboard
    ├── register.html       # Employee registration
    ├── employee_card.html  # ID card + QR code
    ├── attend_confirm.html # Post-scan confirmation
    ├── new_ticket.html     # Raise a complaint/request
    ├── ticket_status.html  # Ticket tracking page
    ├── queue.html          # Live queue board
    └── admin.html          # Admin dashboard
```

---

## Queue Algorithm

Tickets are sorted by:
1. **Priority level** (Tier 1 first, then Tier 2, then Tier 3)
2. **Arrival time** (FIFO within same priority)

Wait time formula:
```
Estimated Wait = Queue Position × AVG_SERVICE_MINUTES (default: 5 min)
```

---

## Tech Stack
- **Backend**: Flask 3 + SQLAlchemy
- **Database**: SQLite (zero setup)
- **QR Codes**: `qrcode` + `Pillow`
- **Frontend**: Bootstrap 5 + Bootstrap Icons (CDN)
