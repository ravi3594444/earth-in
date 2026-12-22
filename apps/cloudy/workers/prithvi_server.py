"""Dedicated private CPU worker, bounded POST input, lazy model load."""
import hashlib
import http.server
import importlib.util
import json
from pathlib import Path
import threading
import time
import numpy as np
from geo_contract import MAX_BODY,InputError,center,parse,water_result

REPO="ibm-nasa-geospatial/Prithvi-EO-2.0-300M-TL-Sen1Floods11"
REV="91ce9d38086a80b078a192b374df758b8855b732"
SHA="76eed77d8bd543ae441308b80e8408502243a871cb8a338ddc8220ed96dfc270"
SLOT=threading.Lock()
MODEL=None
def loaded():
    global MODEL
    if MODEL is not None:return MODEL
    import torch
    from huggingface_hub import hf_hub_download
    torch.set_num_threads(2)
    try:torch.set_num_interop_threads(1)
    except RuntimeError:pass
    paths={n:Path(hf_hub_download(REPO,n,revision=REV,token=False)) for n in ("inference.py","config.yaml","Prithvi-EO-V2-300M-TL-Sen1Floods11.pt")}
    with paths["Prithvi-EO-V2-300M-TL-Sen1Floods11.pt"].open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=SHA:raise RuntimeError("Checkpoint mismatch")
    spec=importlib.util.spec_from_file_location("prithvi_inference",paths["inference.py"])
    p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
    model=p.LightningInferenceModel.from_config(str(paths["config.yaml"]),str(paths["Prithvi-EO-V2-300M-TL-Sen1Floods11.pt"]))
    model.model.to("cpu").eval()
    MODEL=p,model
    return MODEL
def infer(raw):
    a,valid,digest=parse(raw,"prithvi")
    coords=center(raw) # check before starting the model
    p,model=loaded()
    import torch
    t=time.monotonic()
    with torch.inference_mode():
        pred=p.run_model(a[None,:,None,:,:],None,[coords] if coords is not None else None,model.model,model.datamodule,512).detach().cpu().numpy().squeeze()
    if pred.shape!=valid.shape or not np.isin(pred,[0,1]).all():raise RuntimeError("Invalid model output")
    result=water_result(pred==1,valid,digest,"prithvi_l1c")
    result.update(model_revision=REV,checkpoint_sha256=SHA,inference_s=round(time.monotonic()-t,4),location_conditioned=coords is not None)
    return result
class Handler(http.server.BaseHTTPRequestHandler):
    def reply(self,code,body):
        b=json.dumps(body,allow_nan=False).encode()
        self.send_response(code);self.send_header("Content-Type","application/json");self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
    def do_GET(self):
        if self.path in ("/","/healthz","/v1/geo/health"):
            self.reply(200,{"ok":True,"schema":"cloudy-geo-v1","methods":["prithvi"],"load":"on_demand","loaded":MODEL is not None})
        else:self.reply(404,{"detail":"Not found"})
    def do_POST(self):
        if self.path!="/v1/geo/prithvi":self.reply(404,{"detail":"Not found"});return
        if self.headers.get("Content-Type","").split(";")[0]!="application/json":
            self.reply(415,{"detail":"Expected JSON"});return
        try:n=int(self.headers.get("Content-Length",""))
        except ValueError:self.reply(411,{"detail":"Content length required"});return
        if not 0<n<=MAX_BODY:self.reply(413,{"detail":"Request too large"});return
        if self.headers.get("Transfer-Encoding"):self.reply(400,{"detail":"Unsupported encoding"});return
        if not SLOT.acquire(blocking=False):self.reply(429,{"detail":"Worker busy"});return
        try:
            self.connection.settimeout(20)
            raw=self.rfile.read(n)
            if len(raw)!=n:raise InputError("Incomplete request")
            self.reply(200,infer(raw))
        except InputError as e:self.reply(422,{"detail":str(e)})
        except (BrokenPipeError,ConnectionResetError,TimeoutError):pass
        except Exception:self.reply(503,{"detail":"Prithvi unavailable"})
        finally:SLOT.release()
if __name__=="__main__":
    http.server.ThreadingHTTPServer(("0.0.0.0",7860),Handler).serve_forever()
