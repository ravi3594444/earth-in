"""Deterministic stand-in; never advertised as a live Gemini reply."""
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import PrivateAttr

class Scripted(BaseLlm):
    _step: int=PrivateAttr(default=0)

    async def generate_content_async(self,llm_request,stream=False):
        self._step+=1
        if self._step<=2:
            tool=("get_area_evidence","look_up_purnea_advisory")[self._step-1]
            part=types.Part(function_call=types.FunctionCall(name=tool,args={}))
        else:
            responses={p.function_response.name:p.function_response.response
                for content in llm_request.contents for p in content.parts or [] if p.function_response}
            sat=responses["get_area_evidence"]["vegetation"]
            bulletin=responses["look_up_purnea_advisory"]
            line=(f"In the saved Purnea area example, the {sat['captured_at'][:10]} Sentinel-2 scene "
                  f"had mean NDVI {sat['mean_ndvi']:.3f} across {sat['usable_pct']:.1f}% usable area. "
                  "One scene cannot establish a weekly change. "
                  f"The IMD district bulletin issued {bulletin['issued']} forecast {bulletin['forecast']} "
                  f"for {bulletin['valid_date']}. It is not a field measurement or a current lookup.")
            part=types.Part(text=line)
        yield LlmResponse(content=types.Content(role="model",parts=[part]))
