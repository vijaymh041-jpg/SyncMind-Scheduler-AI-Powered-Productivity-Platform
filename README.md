# SyncMind: AI-Powered Productivity Platform

A full-stack, microservices-based productivity platform designed to track tasks, schedule daily routines, map long-term plans, and leverage AI for intelligent scheduling assistance.

## 🏗️ Architecture
This application has been migrated from a legacy monolithic design into a highly scalable, containerized microservices architecture:
* **Frontend:** React.js + Vite, styled with a modern, responsive CSS dashboard.
* **API Gateway:** Nginx reverse proxy handling routing and CORS management.
* **Backend Services:** Three isolated Python Flask containers (Auth, Task, AI).
* **Database:** MongoDB Atlas (NoSQL) for high-availability document storage.
* **Containerization:** Docker & Docker Compose.

## ✨ Core Features
* **Unified Dashboard:** Centralized view of Tasks (CRUD), Daily Routines, and Long-Term Plans.
* **Interactive Calendar:** Visual, chronological mapping of all scheduled events and milestones.
* **Secure Authentication:** JWT-based stateless authentication with Brevo-powered OTP email verification.
* **AI Integration:** Integrated Google Gemini API to query database context and assist with daily planning.

## 🚀 Local Setup

1. **Clone the repository:**
   ```bash
   git clone [https://github.com/vijaymh041-jpg/SyncMind-Scheduler-AI-Powered-Productivity-Platform.git](https://github.com/vijaymh041-jpg/SyncMind-Scheduler-AI-Powered-Productivity-Platform.git)