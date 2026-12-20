"""Run Cloudy's ADK entry point with a single conversation turn."""
from argparse import ArgumentParser
import asyncio
import json
import os
from uuid import uuid4
from google.adk.agents.run_config import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types
from .agent import DEFAULT_BBOX, MODEL, make_agent

async def run_turn(question, *, model=MODEL, bbox=DEFAULT_BBOX, fixture=False, allow_browser=True):
    runner=InMemoryRunner(agent=make_agent(model=model,bbox=bbox,fixture=fixture,allow_browser=allow_browser))
    try:
        user="public-demo"
        session=await runner.session_service.create_session(app_name=runner.app_name,user_id=user,session_id=str(uuid4()))
        tools=[]
        answer=""
        async for event in runner.run_async(
                user_id=user,session_id=session.id,
                new_message=types.Content(role="user",parts=[types.Part(text=question)]),
                run_config=RunConfig(max_llm_calls=6)):
            tools.extend({"tool":r.name,"evidence":r.response} for r in event.get_function_responses())
            if event.is_final_response() and event.content:
                answer="".join(p.text or "" for p in event.content.parts or [] if not p.thought) or answer
        return {"mode":"fixture" if fixture else "live","answer":answer,"tool_results":tools}
    finally:
        await runner.close()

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
    except Exception as exc:
        p.exit(1,"Cloudy run failed ("+type(exc).__name__+"). See local configuration.\n")
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
