# SupportAI React + Vite Frontend

Modern, component-based dashboard interface for the **Production-Grade Agentic Support System**.

## Features

- 🔐 **Authentication & Sessions**: Registration, login, and multi-session management using dual-tier JWT tokens.
- 💬 **AI Copilot Chat**:
  - SSE real-time token streaming (`/api/v1/chatbot/chat/stream`)
  - Markdown message rendering with syntax code blocks
  - JARVIS neural text-to-speech audio playback
  - One-click Tier-2 live human agent escalation
- 🎫 **Support Tickets Dashboard**:
  - Live ticket listing with status/priority filtering and keyword search
  - Ticket creation modal (Subject, Description, Category, Priority)
  - Ticket detail drawer with internal notes appending and status updates
  - Manager approval/rejection actions for high-value requests
- 📦 **Commerce & Logistics Tracking**:
  - Simulated merchant order creation (Domino's, Swiggy, Amazon, Flipkart)
  - Live GPS coordinates & telemetry telemetry status
  - Interactive Courier Stage advancement simulator
  - Order cancellation and special delivery instructions
- 📊 **System Overview**: API health monitoring & architectural layer indicators.

## Running Locally

```bash
# 1. Install dependencies (already completed)
cd frontend
npm install

# 2. Start the Vite development server (proxies /api and /health to http://localhost:8000)
npm run dev

# 3. Or launch via the root script:
..\launch_frontend.bat
```

The frontend will start at **http://localhost:3000**.
Ensure your FastAPI backend is running on **http://localhost:8000**.
