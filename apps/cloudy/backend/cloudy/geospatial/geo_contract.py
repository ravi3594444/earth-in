"""Bounded, versioned geospatial inference payload; no remote URLs or credentials."""
import base64
import binascii
import hashlib
import json
import numpy as np

MAX_BODY = 10 * 1024 * 1024

SPECS = {
    "mndwi": ("Sentinel-2-L2A", ["B03", "B11"], 512),
    "sen2sr": ("Sentinel-2-L2A", ["B04", "B03", "B02", "B08"], 128),
    "prithvi": ("Sentinel-2-L1C", ["B02", "B03", "B04", "B8A", "B11", "B12"], 512),
}

class InputError(ValueError):
    pass

def decode(raw, size):
    if not isinstance(raw, str) or len(raw) != 4 * ((size + 2) // 3):
        raise InputError("Incorrect encoded array size")
    try:
        b = base64.b64decode(raw, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise InputError("Invalid base64") from exc
    if len(b) != size:
        raise InputError("Incorrect decoded array size")
    return b

def parse(raw, method):
    if len(raw) > MAX_BODY:
        raise InputError("Request too large")
    try:
        o = json.loads(raw)
    except (UnicodeError, ValueError) as exc:
        raise InputError("Invalid JSON") from exc
    keys = {"product", "bands", "shape", "reflectance_f32le", "valid_u8"}
    if not isinstance(o, dict) or (set(o) != keys and not (method == "prithvi" and set(o) == keys | {"center_lon_lat"})):
        raise InputError("Unexpected payload fields")
    product, bands, bound = SPECS[method]
    if o["product"] != product or o["bands"] != bands:
        raise InputError("Unsupported sensor product or band order")
    shape = o["shape"]
    if not isinstance(shape, list) or len(shape) != 2 or any(type(x) is not int or not 1 <= x <= bound for x in shape):
        raise InputError("Invalid raster shape")
    h, w = shape
    if method != "mndwi" and (h, w) != (bound, bound):
        raise InputError("Model requires fixed tile shape")
    n = h*w
    rb = decode(o["reflectance_f32le"], n*len(bands)*4)
    mb = decode(o["valid_u8"], n)
    a = np.frombuffer(rb, dtype="<f4").reshape(len(bands), h, w).copy()
    m = np.frombuffer(mb, dtype="uint8").reshape(h, w)
    if not np.isin(m, [0,1]).all():
        raise InputError("Validity mask must be binary")
    valid = m.astype(bool)
    if not valid.any():
        raise InputError("Tile contains no assessed pixels")
    if not np.isfinite(a).all() or np.any(a[:,valid]<-0.2) or np.any(a[:,valid]>2):
        raise InputError("Invalid calibrated reflectance")
    a[:,~valid]=0
    return a, valid, hashlib.sha256(raw).hexdigest()

def center(raw):
    o=json.loads(raw)
    value=o.get("center_lon_lat")
    if value is None:
        return None
    if not isinstance(value,list) or len(value)!=2 or any(type(x) not in (int,float) or not np.isfinite(x) for x in value) or not (-180<=value[0]<=180 and -90<=value[1]<=90):
        raise InputError("Invalid tile center")
    return value

def enc(a):
    return base64.b64encode(a.tobytes()).decode("ascii")

def water_result(mask, valid, digest, method):
    valid=np.asarray(valid,dtype=bool)
    mask=np.asarray(mask,dtype=bool)&valid
    out=np.full(valid.shape,-1,dtype=np.int8);out[valid]=mask[valid].astype(np.int8)
    n=int(valid.sum())
    return {"schema":"cloudy-geo-v1","method":method,"input_sha256":digest,"shape":list(valid.shape),
            "assessed_pixels":n,"total_pixels":valid.size,"water_pixels":int(mask.sum()),
            "water_pct_of_assessed":round(100*int(mask.sum())/n,6) if n else None,
            "water_mask_i8":enc(out),"flood_confirmed":None,
            "note":"Optical surface-water candidate; unknown is -1; does not prove new flooding."}

def mndwi(raw):
    a,valid,digest=parse(raw,"mndwi")
    g,s=a;den=g+s
    valid=valid&(g>=0)&(s>=0)&(den>1e-6)
    return water_result(g>s,valid,digest,"mndwi_gt_0")
