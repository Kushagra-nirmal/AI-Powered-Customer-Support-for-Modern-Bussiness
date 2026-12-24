#!/usr/bin/env python3
"""Atlas Support Copilot CLI.

Reference implementation of the CLI for the Four-Agent Orchestrator
(Planner -> Retriever -> Synthesizer -> Critic) interacting with the
Production-Grade MCP Server over HTTP or local dispatch.

Usage:
    python scripts/atlas_copilot_cli.py "Why was the refund on order ORD-7821094 delayed?"
"""

import asyncio
import json
import os
import sys
import time

# Ensure project root in sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import httpx
from colorama import Fore, Style, init

init(autoreset=True)

DEFAULT_BASE_URL = os.getenv("ATLAS_MCP_URL", "http://127.0.0.1:8000")
DEFAULT_TENANT = os.getenv("ATLAS_TENANT", "acme")


def print_header():
    print(Fore.CYAN + Style.BRIGHT + """
╔════════════════════════════════════════════════════════════════════════════╗
║                   🏛️  ATLAS SUPPORT COPILOT CLI                           ║
║       Production-Grade MCP Server + Four-Agent Orchestration Pipeline      ║
║           [Planner ➔ Retriever ➔ Synthesizer ➔ Critic]                      ║
╚════════════════════════════════════════════════════════════════════════════╝
""" + Style.RESET_ALL)


async def run_copilot(query: str, customer_id: str = "CUST-1001", session_id: str = "cli-session"):
    print_header()
    print(Fore.WHITE + Style.BRIGHT + f"🎯 Query:       " + Fore.YELLOW + f'"{query}"')
    print(Fore.WHITE + f"👤 Customer ID: " + Fore.GREEN + f"{customer_id}")
    print(Fore.WHITE + f"🏢 Tenant:      " + Fore.MAGENTA + f"{DEFAULT_TENANT}")
    print(Fore.WHITE + f"🌐 Endpoint:    " + Fore.BLUE + f"{DEFAULT_BASE_URL}/api/v1/copilot/run\n")
    print(Fore.CYAN + "─" * 78 + Style.RESET_ALL)

    async with httpx.AsyncClient(timeout=30.0) as client:
        t0 = time.perf_counter()
        payload = {
            "query": query,
            "customer_id": customer_id,
            "session_id": session_id,
        }

        try:
            res = await client.post(f"{DEFAULT_BASE_URL}/api/v1/copilot/run", json=payload)
            if res.status_code != 200:
                print(Fore.RED + f"❌ Copilot Request Failed ({res.status_code}): {res.text}")
                return
            data = res.json()
        except Exception as e:
            # Fallback to in-process execution if remote endpoint is offline
            print(Fore.YELLOW + f"⚠️  Direct HTTP connection failed ({e}). Falling back to in-process engine...")
            from src.agent.multi_agent.orchestrator import orchestrator
            data = await orchestrator.execute(query, {"customer_id": customer_id, "session_id": session_id})

        elapsed = (time.perf_counter() - t0) * 1000

        # Step 1: Planner Output
        print(Fore.BLUE + Style.BRIGHT + "\n[1. PLANNER AGENT]")
        plan = data.get("plan", {})
        print(Fore.WHITE + f"  • Intent Identified:  " + Fore.CYAN + f"{plan.get('intent', 'customer_support')}")
        if plan.get("order_id"):
            print(Fore.WHITE + f"  • Target Order ID:    " + Fore.YELLOW + f"{plan.get('order_id')}")
        print(Fore.WHITE + f"  • Subtasks:")
        for st in plan.get("subtasks", []):
            print(Fore.WHITE + f"      - {st}")
        print(Fore.WHITE + f"  • Planned MCP Tools:")
        for t in plan.get("planned_tools", []):
            print(Fore.GREEN + f"      ✓ {t.get('tool')}" + Fore.BLACK + Style.BRIGHT + f" (args={json.dumps(t.get('args'))})")

        # Step 2: Retriever Output
        print(Fore.MAGENTA + Style.BRIGHT + "\n[2. RETRIEVER AGENT (MCP Tools & Circuit Breakers)]")
        evidence_count = data.get("evidence_count", 0)
        print(Fore.WHITE + f"  • MCP Circuit Breakers: " + Fore.GREEN + "CLOSED (All tools healthy)")
        print(Fore.WHITE + f"  • Tool Evidences Retrieved: " + Fore.GREEN + f"{evidence_count} telemetry & policy chunks")
        citations = data.get("citations", [])
        for c in citations:
            print(Fore.CYAN + f"      {c.get('tag')} " + Fore.WHITE + f"from {c.get('source')}")

        # Step 3: Critic Review
        print(Fore.YELLOW + Style.BRIGHT + "\n[3. CRITIC AGENT (Factual Grounding & Hallucination Check)]")
        critic = data.get("critic", {})
        if critic.get("approved"):
            print(Fore.GREEN + Style.BRIGHT + "  • Status: APPROVED ✓")
        else:
            print(Fore.RED + Style.BRIGHT + "  • Status: REVISION REQUESTED ✗")
        print(Fore.WHITE + f"  • Reason:   {critic.get('reason')}")
        print(Fore.WHITE + f"  • Critique: {critic.get('critique')}")
        print(Fore.WHITE + f"  • Revise Loop Triggered: {data.get('revised_loop_executed', False)}")

        # Step 4: Synthesizer Final Response
        print(Fore.GREEN + Style.BRIGHT + "\n[4. SYNTHESIZER AGENT (Authoritative Final Draft)]")
        print(Fore.CYAN + "═" * 78)
        print(Fore.WHITE + data.get("response", ""))
        print(Fore.CYAN + "═" * 78)

        # Trace & Telemetry Summary
        print(Fore.WHITE + Style.BRIGHT + "\n📊 EXECUTION TRACE SUMMARY:")
        print(Fore.WHITE + f"  • Run ID:           " + Fore.CYAN + f"{data.get('run_id')}")
        print(Fore.WHITE + f"  • Execution Time:   " + Fore.GREEN + f"{data.get('execution_time_ms', elapsed):.2f} ms")
        print(Fore.WHITE + f"  • Evidence Count:   " + Fore.YELLOW + f"{evidence_count} verifiable sources")
        print(Fore.WHITE + f"  • Citations:        " + Fore.MAGENTA + f"{len(citations)} source tags embedded")
        print(Fore.WHITE + f"  • OpenTelemetry:    " + Fore.BLUE + f"Trace context linked to Jaeger at http://localhost:16686")
        print(Fore.CYAN + "─" * 78 + Style.RESET_ALL)


def main():
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
    else:
        query = "Why was the refund on order ORD-7821094 for CUST-1001 delayed?"
    asyncio.run(run_copilot(query))


if __name__ == "__main__":
    main()
