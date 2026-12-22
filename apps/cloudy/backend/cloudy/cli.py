"""Run Cloudy's ADK entry point with a single conversation turn."""
import asyncio
import json
import os
from argparse import ArgumentParser
from time import monotonic
from uuid import uuid4

from google.adk.agents.run_config import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

from .agent import DEFAULT_BBOX, MODEL, make_agent

# The Vercel proxy aborts at 230s; leave headroom for transport and cleanup.
REPORT_TIMEOUT_SECONDS = 210

def deadline_summary(tools):
    """Deterministic partial output, never presented as the model's completed answer."""
    for tool in tools:
        if tool["tool"] != "get_area_evidence":
            continue
        evidence = tool.get("evidence") or {}
        sat = evidence.get("vegetation") or {}
        if sat.get("status") == "ok":
            return (
                "Partial report: the agent reached its time limit. "
                f"Sentinel-2 observed this public area on {sat['captured_at'][:10]}: "
                f"mean NDVI {sat['mean_ndvi']:.3f}, {sat['usable_pct']:.1f}% usable area. "
                "One observation cannot establish a trend or confirm new flooding. "
                "Further analysis was not completed; see the returned source evidence."
            )
    return ""

async def run_turn(question, *, model=MODEL, bbox=DEFAULT_BBOX, fixture=False,
                   allow_browser=True, timeout_seconds=REPORT_TIMEOUT_SECONDS):
    deadline=monotonic()+timeout_seconds
    runner=InMemoryRunner(agent=make_agent(model=model,bbox=bbox,fixture=fixture,
                                         allow_browser=allow_browser,deadline=deadline))
    tools=[]
    answer=""
    partial=False
    try:
        async with asyncio.timeout(timeout_seconds):
            user="public-demo"
            session=await runner.session_service.create_session(app_name=runner.app_name,user_id=user,session_id=str(uuid4()))
            async for event in runner.run_async(
                    user_id=user,session_id=session.id,
                    new_message=types.Content(role="user",parts=[types.Part(text=question)]),
                    run_config=RunConfig(max_llm_calls=6)):
                tools.extend({"tool":r.name,"evidence":r.response} for r in event.get_function_responses())
                if event.is_final_response() and event.content:
                    answer="".join(p.text or "" for p in event.content.parts or [] if not p.thought) or answer
    except TimeoutError:
        answer=deadline_summary(tools)
        partial=True
    finally:
        try:
            await asyncio.wait_for(runner.close(), timeout=3)
        except TimeoutError:
            pass
    unavailable_water=any(t["tool"]=="get_optical_water_index"
                          and (t.get("evidence") or {}).get("status")!="ok" for t in tools)
    if unavailable_water and answer:
        answer += "\n\nPartial water evidence: optional MNDWI was unavailable. New flooding is not confirmed."
        partial=True
    return {"mode":"fixture" if fixture else "live","answer":answer,"tool_results":tools,
            "partial":partial}

def main():
    p=ArgumentParser()
    p.add_argument("question")
    p.add_argument("--bbox",type=float,nargs=4,default=DEFAULT_BBOX,metavar=("W","S","E","N"))
    p.add_argument("--demo",action="store_true",help="Scripted ADK run with verified, saved public evidence; no model calls.")
    args=p.parse_args()
    if not (1<=len(args.question)<=2500):
        p.error("Question must contain 1–2500 characters.")
    if args.demo:
        if tuple(args.bbox)!=DEFAULT_BBOX:
            p.error("The saved demo is only available for the Purnea bbox.")
        from .scripted import Scripted
        model=Scripted(model="fixture-only")
    else:
        if not (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or (
            os.getenv("GOOGLE_GENAI_USE_VERTEXAI","").lower()=="true" and os.getenv("GOOGLE_CLOUD_PROJECT"))):
            p.exit(2,"Live Helium is not configured. Use an authorized Google project or use --demo.\n")
        model=MODEL
    try:
        result=asyncio.run(run_turn(args.question,model=model,bbox=args.bbox,fixture=args.demo))
    except Exception as exc:  # noqa: BLE001 - never emit provider details or credentials
        p.exit(1,"Cloudy run failed ("+type(exc).__name__+"). See local configuration.\n")
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
