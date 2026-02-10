# VisionTrack

Real-time video analytics platform built with YOLOv8 object detection and multi-object tracking. VisionTrack processes live RTSP streams, webcam feeds, and video files to deliver actionable intelligence through counting, speed estimation, heatmaps, anomaly detection, and event-driven alerting.

## Features

- **YOLOv8 Object Detection** -- 80-class COCO detection with configurable confidence and IoU thresholds, class filtering, and batch inference support
- **Multi-Object Tracking** -- DeepSORT (appearance + motion) and ByteTrack (two-stage association) trackers with Kalman filter state estimation
- **Line Crossing Counter** -- Directional counting across user-defined line segments with per-class breakdowns
- **Zone Monitoring** -- Polygon ROI zones for occupancy counting, dwell time tracking, and intrusion detection
- **Speed Estimation** -- Pixel-to-world calibrated speed measurement with perspective correction and temporal smoothing
- **Heatmap Generation** -- Gaussian-kernel accumulation heatmaps with configurable temporal decay
- **Anomaly Detection** -- Crowd density alerts, loitering detection, speed violations, unusual motion patterns, and rapid dispersal warnings
- **Event System** -- Central event bus with sync/async subscribers, rate limiting, zone intrusion alerts, and webhook/email notifications
- **Real-Time WebSocket Streaming** -- Live detection overlays and analytics pushed to the frontend over WebSocket
- **Multi-Camera Dashboard** -- Manage and monitor multiple camera feeds simultaneously with a responsive React UI

## Tech Stack

### Backend
- **Framework:** FastAPI 0.109 with async support, Pydantic v2 schemas
- **Database:** PostgreSQL 15 via SQLAlchemy 2.0 async (asyncpg driver), Alembic migrations
- **Cache / Broker:** Redis 7 for caching and Celery task queue
- **Detection:** Ultralytics YOLOv8 with PyTorch, OpenCV headless
- **Tracking:** Custom DeepSORT and ByteTrack implementations with SciPy linear assignment
- **Auth:** JWT access/refresh tokens (python-jose), bcrypt password hashing (passlib)
- **Task Queue:** Celery with Redis broker for background processing

### Frontend
- **Framework:** React 18 with Vite build tooling
- **State Management:** Zustand lightweight stores
- **Routing:** React Router v6
- **Styling:** Tailwind CSS 3 with PostCSS
- **Data Fetching:** Axios HTTP client
- **Visualization:** Recharts for time-series charts, HTML5 Canvas for detection overlays
- **Real-Time:** Native WebSocket API for live video and detection streaming

### Infrastructure
- **Containerization:** Docker Compose with PostgreSQL, Redis, backend, Celery worker/beat, and frontend services
- **CI/CD:** GitHub Actions workflow

## Architecture

```
┌─────────────┐    ┌──────────────┐    ┌──────────────┐
│   Frontend   │◄──►│   FastAPI     │◄──►│  PostgreSQL  │
│  React/Vite  │    │   Backend     │    │              │
└──────┬───────┘    └──────┬───────┘    └──────────────┘
       │ WebSocket         │
       └───────────────────┤
                           ▼
                   ┌───────────────┐
                   │ Video Pipeline │
                   │  Decode ──►    │
                   │  Preprocess ──►│
                   │  YOLOv8 ──►   │
                   │  Tracker ──►  │
                   │  Analytics    │
                   └───────┬───────┘
                           │
                    ┌──────▼──────┐    ┌──────────────┐
                    │   Celery     │◄──►│    Redis      │
                    │   Workers    │    │              │
                    └─────────────┘    └──────────────┘
```

## Setup

### Prerequisites
- Docker and Docker Compose
- Node.js 18+ (for local frontend development)
- Python 3.11+ (for local backend development)

### Quick Start with Docker

```bash
cp .env.example .env
# Edit .env to set JWT_SECRET_KEY and POSTGRES_PASSWORD
docker compose up --build
```

The application will be available at:
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs

### Local Development

**Backend:**
```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

**Run Tests:**
```bash
cd backend
pytest --cov=app tests/ -v
```

## Environment Variables

See `.env.example` for all configuration options including database credentials, JWT secrets, YOLO model paths, tracking parameters, analytics thresholds, and notification settings.

## License

MIT
