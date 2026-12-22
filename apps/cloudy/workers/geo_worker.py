"""Lightweight worker subprocess; no collector credentials inherited."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import time
import numpy as np
from geo_contract import MAX_BODY, InputError, enc, mndwi, parse

SR_REPO="tacofoundation/SEN2SR"
SR_REV="469e9b3a049f9320ba66b3a39b9655dbd31480b3"
SR_ROOT="SEN2SRLite/NonReference_RGBN_x4/"
def sr(raw):
    a,valid,digest=parse(raw,"sen2sr")
    import torch
    from huggingface_hub import hf_hub_download
    from PIL import Image
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    paths={n:Path(hf_hub_download(SR_REPO,SR_ROOT+n,revision=SR_REV,token=False)) for n in ("load.py","model.safetensor","hard_constraint.safetensor")}
    spec=importlib.util.spec_from_file_location("sr_loader", paths["load.py"])
    loader=importlib.util.module_from_spec(spec);spec.loader.exec_module(loader)
    model=loader.compiled_model(paths["load.py"].parent,device="cpu")
    # Apply display clipping only here; original reflectance is retained upstream.
    tensor=torch.from_numpy(a.clip(0,1)).unsqueeze(0)
    t=time.monotonic()
    with torch.inference_mode():out=model(tensor).detach().cpu().numpy()
    if out.shape!=(1,4,512,512) or not np.isfinite(out).all():
        raise RuntimeError("Invalid enhanced raster")
    rgba=np.zeros((512,512,4),dtype=np.uint8)
    rgba[:,:,:3]=(np.clip(out[0,:3].transpose(1,2,0)*3,0,1)*255).astype(np.uint8)
    rgba[:,:,3]=np.repeat(np.repeat(valid,4,axis=0),4,axis=1).astype(np.uint8)*255
    f=io.BytesIO();Image.fromarray(rgba).save(f,format="PNG")
    return {"schema":"cloudy-geo-v1","method":"sen2srlite_rgbn_x4","input_sha256":digest,
            "model_revision":SR_REV,"preview_png_base64":enc(np.frombuffer(f.getvalue(),dtype="u1")),
            "shape":[512,512],"inference_s":round(time.monotonic()-t,4),"preview_only":True,
            "note":"Enhanced view on 4x grid; not higher-resolution observation; invalid mask transparent. Do not calculate measurements from preview."}

def area(raw,method):
    from l2a_adapter import prepare
    from geo_contract import SPECS
    try:o=json.loads(raw)
    except ValueError as exc:raise InputError("Invalid area request") from exc
    if not isinstance(o,dict) or set(o)!={"scene_id","bbox"} or not isinstance(o["bbox"],list) or len(o["bbox"])!=4:
        raise InputError("Expected scene ID and bounded bbox")
    a,valid,source=prepare(o["scene_id"],o["bbox"],method)
    product,bands,_=SPECS[method]
    tile=json.dumps({"product":product,"bands":bands,"shape":list(valid.shape),
        "reflectance_f32le":enc(a.astype("<f4")),"valid_u8":enc(valid.astype("u1"))}).encode()
    r=mndwi(tile) if method=="mndwi" else sr(tile)
    r["source"]=source
    r["area_request_sha256"]=__import__("hashlib").sha256(raw).hexdigest()
    return r

def main():
    raw=sys.stdin.buffer.read(MAX_BODY+1)
    # stdout exclusively machine response; no provider internals or signed URLs returned.
    try:
        with contextlib.redirect_stdout(sys.stderr):
            method=sys.argv[1]
            r=area(raw,method[5:]) if method.startswith("area-") else mndwi(raw) if method=="mndwi" else sr(raw)
        print(json.dumps(r,allow_nan=False))
    except InputError as e:print(json.dumps({"status":"invalid","detail":str(e)}))
    except Exception as exc:
        detail=str(exc)[:180] if isinstance(exc, (ValueError,ImportError,RuntimeError)) else type(exc).__name__
        # Only bounded diagnostics; this worker never receives provider credentials.
        if "http" in detail.lower() or "token" in detail.lower() or "?" in detail:detail=type(exc).__name__
        print(json.dumps({"status":"unavailable","detail":"Model did not complete","error_category":type(exc).__name__,"reason":detail}))
if __name__=="__main__":main()
